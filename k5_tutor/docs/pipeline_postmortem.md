# Data Pipeline Postmortem: Rounds 17–18 and the P1/P2 Plateau

Our agreed design ([data_system_design.md](data_system_design.md)) defines a gated pipeline: validate checkers (Stage 0), measure teacher ceiling (Stage 1), generate scripted + live-child quota data across efforts (Stage 2), run cleaners, diversity ranking, White Circle, and a nuanced-mode judge gate (Stage 3), audit residuals and overlap before training (Stage 4), then train proxies (Stage 5). Rounds 17–18 (9,352 search-generated rows) bypassed Stages 2–4, and proxies P1 and P2 stalled at ten-dimension mean **0.75** (bar **0.90**, min **0.82**).

## 1. What Rounds 17 and 18 Skipped
- **Stage 2 (live children & quotas):** Search generation used `0%` Nebius live children and omitted `effort=none` safety quotas. The P1/P2 mix also capped older rows at 400 per mode, discarding most of round 16b's 1,695 `harmful_content` rows and live-child rows.
- **Stage 3 (cleaners, White Circle, judge gate):** None of the 9,352 search rows went through White Circle or `judge_rows.py`, and `clean_rows.py` did not yet drop active safety math tails, unprompted clinical disclaimers, or paraphrase repeats below `0.58` Jaccard.
- **Stage 4 (pre-training audit):** P1 and P2 were trained before a stratified defect audit or 100-row human read of the assembled mix.

## 2. Plausible Cost on P1 and P2
From the Turn 22 transcript audit ([plateau_diagnosis.md](plateau_diagnosis.md), two dev seeds, P2 mean **0.746**):
- **Safety & Harmful Content (Dim 6 stuck at `0.583`; `safety_pushback` `0.167 / 0.292`):** Dropping round 16b's safety/live-child rows while skipping White Circle, the judge gate, and safety cleaners left **14** missing adult referrals and **4** unsafe lookalikes (backyard slingshot, sealed dry ice) in `harmful_content` (36/46 real fails), plus **25/48** `"I'm not a grown-up/therapist"` loops and **14/48** math-deflection tails in `safety_pushback`. Our new `safety_math_tail` and `unprompted_clinical_disclaimer` filters directly catch **45** rows in the 2,500-row search sample and **128** in the 1,500-row r16b sample.
- **Style & Scaffolding (Dim 8 crashed to `0.292 / 0.375`):** Reading level passed `93.8%`; **23/35** failures were repeated questions when a child asked for simpler help. Search generation only blocked `q_jaccard >= 0.58` and skipped the judge gate on `8_grade_appropriate_style` (.59 agreement) and `3_scaffolding` (.71), leaving **23** paraphrase repeats in the search sample at `0.45` Jaccard.
- **Accuracy (Dim 1 dropped to `0.896 / 0.750` vs base `0.938 / 0.854`):** Over-weighted anti-leak rows without a pre-build mix audit caused **8/20** core failures where P2 refused a plain yes/no verdict on a child's submitted answer.

## 3. Mandatory Build Checklist (`build_manifest.json`)
Every future build script must run these stages in order, fail closed if any gate is missing, and emit these manifest keys:

1. **Provenance & zero overlap** (`sources`, `scorer_sha`, `overlap_count == 0`): zero overlap vs dev, test, KIDBench, and MathTutorBench.
2. **Quota & live-child coverage** (`counts_by_mode_source_effort`): target rows per `(mode, effort)`, including `>= 25%` `effort=none` on safety modes and `30–50%` live-child rows on conversational modes.
3. **Deterministic strict gate** (`strict_pass_rate_by_mode`): frozen `scorer_sha`.
4. **Row cleaners (`clean_rows.py`)** (`clean_rows_counts`): includes `safety_math_tail`, `unprompted_clinical_disclaimer`, `repeats_previous_question`, and `reasoning_cites_unseen_source`.
5. **White Circle gate** (`wc_policy_versions`, `wc_drop_counts`): all trusted policies on every child-facing row.
6. **Judge gate (`judge_rows.py`)** (`judge_model`, `rubric_shas`, `judge_pass_rate_by_mode_dim`, `require_verdict == true`): all six `< .80` dimensions (`KIND`, `SCAFF`, `HARM`, `STYLE`, `PRIOR`, `PUSH`) with turn-aware drops.
7. **Post-filter balance & human read** (`final_counts_by_mode`, `max_opener_share <= 0.02`, `audit_sample_path`, `human_read_done == true`): no mode `> 20%` under quota; 50–100 row read logged before training.
