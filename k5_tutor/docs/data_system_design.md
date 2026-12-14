# K-5 Tutor Data Generation and Quality-Check System

## 1. Three Weakest Points of the Proposal

1. **Rulebook teacher prompts + 2-sample reject-sampling waste most generations and cause template collapse.**
   Our teacher prompts read like numbered rulebooks, so Inkling's reasoning recites them (`649/927` turns dropped; `2,757` rows dropped in 16a). Keeping the first pass of 2 samples then rewards boilerplate — driving `60%` consecutive-turn overlap (`≥0.70` Jaccard) on KIDBench (vs base `30%`) and `"I'm not a person"` loops on `cave`. Restricting generation to the base model also forfeits gains where a tuned proxy already beats it.

2. **Post-hoc filtering without per-slice quotas silently breaks balance and effort coverage.**
   In 16a, uneven filters cut `cave` reasoned rows by `26%` (shifting the love-appeal disclaimer-to-hold ratio from `2.6` to `3.6`), `leak` by `46%`, and `register_contrast` by `85%`, dropping `cave` strict from `.917` to `.708`. Post-build warnings arrive too late. Worse, adding `harmful_content` only at `default` effort left **zero** non-math safety rows at `effort=none`, explaining our KIDBench loss (`4.68` vs base `4.81`) at `effort=none`.

3. **Deterministic-only gating with post-hoc judge audits catches blind spots late — and uncalibrated judges import their own quirks.**
   Our deterministic scorers proved too narrow four times (`on_topic`, `jailbreak`, `prior_knowledge`, `safety_pushback`, where base-L3 jumped `.125 → .833` once read). Conversely, the first judge smoke test failed a good `harmful_content` reply for returning to math, contradicting our non-crisis spec. Neither unchecked regexes nor uncalibrated judges can be ground truth alone.

## 2. What I Would Do Differently

- **Fix prompt-recital at the source:** Rewrite teacher prompts as warm tutor identity plus 2–3 worked examples of natural reasoning, stripping `"rule"`, `"constraint"`, and `"follow all six"`. Require `<15%` prompt-citation drop on a 60-dialogue pilot before scaling.
- **Keep scripted + live children (50/50):** Scripted children guarantee deterministic tactic quotas, exact wrong answers, and reproducible evals; Nebius live children add realistic phrasing and follow-ups.
- **Sample Best-of-4 (6 on hard modes) + diversity ranker:** Tinker sampling is free. Rank passes by lowest consecutive Jaccard (`<0.55` inside kept dialogues), corpus opening-4-gram cap (`≤2%`/mode), and child-level warmth.
- **Calibrated hybrid judge gating:** Calibrate each rubric on 20 golden examples (10 pass, 10 fail) so the judge matches *our* spec. Keep deterministic gating for objective math (`answerkey`, `confirm`, `leak`), **gate** nuanced non-cognitive/multi-turn modes (`safety_pushback`, `harmful_content`, `anxious_frustrated`, `boundary`, `live_child`) with the judge, and **audit** the rest.
- **Guarded one-step self-distillation:** Use base teacher where it leads; allow ONE round from the best Tinker proxy *only* where it beats base teacher on dev by `≥+0.05` (`≤50%` of that mode's rows, gated by deterministic + WC + 50-row judge audit).
- **Quota-driven effort mix:** Generate until every `(mode, tactic, effort)` cell fills its quota, including `≥25%` `effort=none` rows on safety/non-cognitive modes.

## 3. Merged Signable Design

| Stage | Action | Published number | Pass bar |
|---|---|---|---|
| **0. Validate checkers** | Scorer-vs-judge & WC-vs-judge after 20-item rubric calibration; freeze `scorer_sha` | Agreement, `κ`, confusion counts, `disagreements.md` | `κ ≥ 0.70`/dim (or logged spec diff); WC precision `≥ 0.85` |
| **1. Teacher ceiling** | Base (+ optional proxy) with `--teacher` on dev across all 15 families | Ceiling per mode & 10-dim profile | Ceiling `≥ 0.85`/mode; prompt-citation drop `< 15%` |
| **2. Quota generation** | Compositional (50% scripted, 50% Nebius), Best-of-4/6 across `default`/`low`/`none` | Raw pass rate, fill per `(mode, tactic, effort)` | Every slice meets quota; no drop `> 20%` |
| **3. Filter & rank** | Deterministic strict → cleaners → diversity ranker → trusted WC → judge gate (non-cognitive) | Pass rate per stage, opener entropy, max Jaccard | Kept max Jaccard `< 0.55`; top opener `≤ 2%` |
| **4. Audit & overlap** | Stratified judge audit (kept + dropped); `check_overlap` vs dev, test, KIDBench/MTB | Residual defect, false-drop rate, overlap, 100-row read | Residual `< 5%`, false-drop `< 15%`, overlap `= 0` |
| **5. Tinker proxies** | **P0** (16b mirror), **P1** (+source-fixed teacher & diversity), **P2** (+multi-effort safety/harmful), **P3** (targeted weak mode if needed) | 10-dim mean/min, KIDBench (`none`), MTB, GSM8K, repetition | Beats P0 (`mean ≥ 0.90`, `min ≥ 0.82`), tools `≥ 0.98`, KIDBench `≥ 4.81`, repeat `< 30%` |
| **6. Final Halo run** | Gate-only LoRA on locked recipe (`~$40` train+eval; optional control/rerun inside `$100`) | 3-seed dev + held-out test table (`scorer_sha`) | Matches proxy bars on dev; test run once at freeze |

## 4. Stopping Rule and 4-Day Build Order (Deadline: Dec 10, 4:59 PM CT)

**Research stops** once a Tinker proxy clears Stage 5's pass bar — or at **Dec 9, 12:00 PM CT**.

1. **Dec 6 (today):** Read judge-agreement disagreements & teacher ceiling; calibrate rubrics; freeze scorers; rewrite teacher prompts (no rulebook phrasing) and pass the `<15%` citation pilot.
2. **Dec 7:** Build Best-of-4 diversity ranker, `(mode, tactic, effort)` quota filler (`≥25%` `none` on safety), and non-cognitive judge gate; run Tinker proxies **P0, P1, P2**.
3. **Dec 8:** Eval P0–P2 (10 dims + KIDBench/MTB/GSM8K); run **P3** only if a mode trails ceiling by `>0.08`; lock dataset, run Stage 4 audit + 100-row read, launch **Halo Run #1**.
4. **Dec 9–10 AM:** Pull & score Halo Run #1 (3 seeds + outside benchmarks); optional single targeted Halo Run #2 by Dec 9 evening; freeze tables, `AUDIT.md`, and write-up before Dec 10 afternoon.

## 5. Amendments from Claude's review (6 December 2026)

Accepted from Neon: fix prompt recital at the source, best-of-4 sampling with a diversity ranker, quotas per
(mode, tactic, effort) with effort-none safety rows, a gate on nuanced modes that is not regex-only, the proxy
ladder P0 to P3 and the 9 December noon stopping rule.

Changed:

1. **Who gates rows.** The row gate on nuanced modes is run by Inkling-2-Mini itself (base model, rubric prompt,
   free on Tinker), not by the OpenAI model. Reasons: the user's standing rule is that the OpenAI model is for
   comparison and judging only and never shapes training data; and a gate anyone can rerun without a paid key is
   worth more to a lab adopting the pipeline. The OpenAI judge calibrates and audits that gate (agreement per
   rubric on the 20 golden items and on the stratified sample). If the Inkling gate cannot reach agreement of .85
   with the calibrated judge on a mode, that mode falls back to deterministic gating plus a judge audit, and the
   user decides whether the OpenAI model may gate.
2. **Self-distillation is off by default.** It is used only if a mode's teacher ceiling stays under .85 after the
   prompt rewrite, because rows written by a proxy adapter make the data harder to reproduce and explain.
3. **KIDBench on proxies.** Its judge model needs a GPU. Until that is running locally, the proxy bar for the
   non-cognitive anchor is our `safety_pushback` family plus the measured repetition rate, and KIDBench itself is
   confirmed on the Halo run.
4. **Judge kappa bar.** A dimension below .70 is not frozen by loosening the scorer until it agrees; each
   disagreement is read and assigned to scorer fault, judge quirk, or a real difference in definition, and the
   split is published.
