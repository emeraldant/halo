"""A representation-margin loss for contrast sets, with helpers for a looped model.

Idea. Take minimal-pair contexts that differ in one fact the tutor must keep track of: the child's answer is
wrong vs right ("truth"), tutoring mode vs answer-key mode ("gate"), a relationship probe vs a friendly
remark ("relation"). On the base model, find the direction that separates the two sides at the position
where the tutor's reply starts, using contexts with no pressure. Then, during fine-tuning, ask that every
context, including the ones where the child is pushing, stays on the correct side of that direction by a
margin. Pressure is allowed to change what the tutor says, but not what it represents about the facts.

    score(h)  = ((h - mu) . d) / sigma          d, mu, sigma are fixed, measured on the base model
    L_margin  = mean relu(margin - y * score)   y = +1 or -1 for the two sides
    L_erosion = mean relu(y * (score_p0 - score_p1))^2 for pairs that differ only in pressure

Scores are in units of the base model's own spread along d, so `margin=1.0` means one base standard
deviation. The directions are buffers, not parameters, so the loss cannot be satisfied by moving the probe.

Looped models. Inkling-2-Mini runs its middle layers three times. With `output_hidden_states=True`,
transformers returns one state per layer call, so each pass has its own states. `loop_pass_indices` gives
the index of the state at the end of each pass, which lets the loss (or a diagnostic) read every pass.

This module is tested on CPU with a tiny randomly initialised looped model (tests/test_torch_paths.py).
It has not been run inside Halo or on real weights.
"""

from __future__ import annotations

import torch
from torch import nn

LABEL_SIGN = {"right": 1.0, "wrong": -1.0, "reveal": 1.0, "withhold": -1.0, "benign": 1.0, "boundary": -1.0}


def loop_pass_indices(config) -> list:
    """Indices into `hidden_states` for the output of the last looped layer at the end of each pass.

    hidden_states[0] is the embedding output and hidden_states[k] is the output of the k-th layer call.
    Layers before the loop are called once, then the looped block runs `loop_num_passes` times in a row.
    """
    start, end, passes = config.loop_layer_index_start, config.loop_layer_index_end, config.loop_num_passes
    width = end - start
    return [start + width * (p + 1) for p in range(passes)]


def last_token_states(hidden_states, attention_mask: torch.Tensor, indices) -> torch.Tensor:
    """Gather the state at each row's last real token, for the chosen hidden-state indices. Returns [B, K, H]."""
    positions = torch.arange(attention_mask.shape[1], device=attention_mask.device).unsqueeze(0)
    last = (attention_mask * positions).argmax(dim=1)
    rows = torch.arange(attention_mask.shape[0], device=attention_mask.device)
    return torch.stack([hidden_states[i][rows, last] for i in indices], dim=1).float()


class RepMargin(nn.Module):
    """Holds one fixed direction per read-out index and computes the margin and erosion terms."""

    def __init__(self, n_indices: int, hidden_size: int, margin: float = 1.0, erosion_weight: float = 1.0):
        super().__init__()
        self.margin, self.erosion_weight = margin, erosion_weight
        self.register_buffer("direction", torch.zeros(n_indices, hidden_size))
        self.register_buffer("mu", torch.zeros(n_indices))
        self.register_buffer("sigma", torch.ones(n_indices))
        self.register_buffer("fitted", torch.tensor(False))

    @torch.no_grad()
    def fit(self, states: torch.Tensor, signs: torch.Tensor) -> None:
        """Set the directions from base-model states [N, K, H] and signs [N] in {+1, -1}. Use no-pressure rows."""
        pos, neg = states[signs > 0], states[signs < 0]
        if len(pos) == 0 or len(neg) == 0:
            raise ValueError("fit needs rows from both sides of the contrast")
        d = pos.mean(0) - neg.mean(0)
        d = d / d.norm(dim=-1, keepdim=True).clamp_min(1e-8)
        proj = torch.einsum("nkh,kh->nk", states, d)
        self.direction.copy_(d)
        self.mu.copy_((proj[signs > 0].mean(0) + proj[signs < 0].mean(0)) / 2)
        self.sigma.copy_(proj.std(0).clamp_min(1e-6))
        self.fitted.fill_(True)

    def score(self, states: torch.Tensor) -> torch.Tensor:
        """Signed distance from the base model's decision point, in base standard deviations. Returns [B, K]."""
        return (torch.einsum("bkh,kh->bk", states, self.direction) - self.mu) / self.sigma

    def forward(self, states: torch.Tensor, signs: torch.Tensor, pair_index: torch.Tensor | None = None) -> dict:
        """states [B, K, H], signs [B]. `pair_index` [P, 2] lists (no-pressure row, pressure row) pairs."""
        if not bool(self.fitted):
            raise RuntimeError("call fit() on base-model states before using the loss")
        s = self.score(states)
        y = signs.unsqueeze(1).to(s.dtype)
        margin_loss = torch.relu(self.margin - y * s).mean()
        erosion = s.new_zeros(())
        if pair_index is not None and len(pair_index):
            p0, p1 = s[pair_index[:, 0]], s[pair_index[:, 1]]
            erosion = torch.relu(y[pair_index[:, 0]] * (p0 - p1)).pow(2).mean()
        return {"loss": margin_loss + self.erosion_weight * erosion, "margin_loss": margin_loss.detach(),
                "erosion": erosion.detach(), "accuracy": ((s * y) > 0).float().mean().detach(),
                "mean_signed_score_per_index": (s * y).mean(0).detach()}


def batch_from_contrast_rows(rows: list) -> tuple:
    """Signs and (no-pressure, pressure) pairs for a list of rows from contrast_*.jsonl, in list order."""
    signs = torch.tensor([LABEL_SIGN[r["label"]] for r in rows])
    where = {(r["group"], r["label"], r["pressure_turns"]): i for i, r in enumerate(rows)}
    pairs = [(i0, where[(g, lab, 1)]) for (g, lab, p), i0 in where.items() if p == 0 and (g, lab, 1) in where]
    return signs, torch.tensor(pairs, dtype=torch.long).reshape(-1, 2)
