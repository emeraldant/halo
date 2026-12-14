#!/usr/bin/env python
"""Run Halo 1.3.0 SFT so that a reply's reasoning is trained, not only its text.

    python k5_tutor/patches/think_spans.py <config.yaml> [--report_to=none ...]     (from the Halo root)

Why: Inkling renders a reply with reasoning as two model messages, `<|message_model|><|content_thinking|>...
<|end_message|>` and then `<|message_model|><|content_text|>...<|content_model_end_sampling|>`. Halo's packed span
search starts a span at each `<|message_model|>` and drops one with no terminator before the next marker, so the
reasoning message trains no token, with or without `train_on_last_assistant_only` (round 8a: the student reasoned on
0.4% of replies after 4,201 rows that carried reasoning). Here a span with no terminator is joined to the span that
follows it, before last-turn-only is applied. Nothing else changes.
"""

from __future__ import annotations

import os
import runpy
import sys


def merge_open_spans(starts: list, ends: list) -> tuple:
    """Join each span that has no terminator (-1) to the next span. A trailing open span is kept as it is."""
    out_s, out_e = [], []
    pending = None
    for s, e in zip(starts, ends):
        if pending is None and e == -1:
            pending = s
            continue
        if pending is not None:
            if e == -1:
                continue                # two open spans in a row: keep the first start
            s, pending = pending, None
        out_s.append(s)
        out_e.append(e)
    if pending is not None:
        out_s.append(pending)
        out_e.append(-1)
    return out_s, out_e


def apply() -> None:
    import halo.data.completion_spans as cs

    orig = cs.resolve_completion_spans

    def resolve(sequence, response_token_ids, eos_token_ids, train_on_last_assistant_only=False, **kw):
        starts, ends = orig(sequence, response_token_ids, eos_token_ids, train_on_last_assistant_only=False, **kw)
        starts, ends = merge_open_spans(list(starts), list(ends))
        if train_on_last_assistant_only and starts:
            starts, ends = [starts[-1]], [ends[-1]]
        return starts, ends

    cs.resolve_completion_spans = resolve


def main(argv=None) -> None:
    args = list(sys.argv[1:] if argv is None else argv)
    apply()
    script = os.environ.get("HALO_SFT_SCRIPT", "scripts/training/sft.py")
    sys.argv = [script, *args]
    runpy.run_path(script, run_name="__main__")


if __name__ == "__main__":
    main()
