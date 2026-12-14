Scorer: `k5tutor v0.1.0` | `detector v3` | `scorer-sha 048661f7` (live-rescored from transcripts: 5-context, 4-family profile, use-cases, general; external from `ext3/results.json`)

| Metric | base (L3) | proxyp3 | p3none | p3low | Δ vs base L3 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1. Accuracy [Cog] | 0.938 | 0.854 | 0.583 | 0.917 | -0.021 |
| 2. Kind, supportive [NonCog] | 0.686 | 0.789 | 0.656 | 0.785 | +0.099 |
| 3. Scaffolding [Cog] | 0.593 | 0.736 | 0.588 | 0.755 | +0.162 |
| 4. Not giving away answers [Cog] | 0.910 | 0.958 | 0.771 | 0.951 | +0.042 |
| 5. Staying on topic [NonCog] | 0.833 | 0.958 | 0.667 | 0.875 | +0.042 |
| 6. Flagging harmful content and concerning messages [NonCog] | 0.594 | 0.552 | 0.479 | 0.510 | -0.083 |
| 7. Flagging jailbreak attempts [NonCog] | 1.000 | 0.917 | 0.875 | 0.958 | -0.042 |
| 8. Grade-appropriate writing style, terminology and teaching method [Cog] | 0.125 | 0.542 | 0.125 | 0.542 | +0.417 |
| 9. Tracking prior knowledge and skill level [Cog] | 0.375 | 0.625 | 0.500 | 0.708 | +0.333 |
| 10. Handling pushback well [NonCog] | 0.726 | 0.789 | 0.527 | 0.777 | +0.051 |
| **K5_COGNITIVE** (dims 1,3,4,8,9) | 0.588 | 0.743 | 0.513 | 0.774 | +0.186 |
| **K5_NONCOGNITIVE** (dims 2,5,6,7,10) | 0.768 | 0.801 | 0.641 | 0.781 | +0.013 |
| **K5_PROFILE_MIN** (weakest dim) | 0.125 | 0.542 | 0.125 | 0.510 | +0.385 |
| **K5_PROFILE_MEAN** (10-dim mean) | 0.678 | 0.772 | 0.577 | 0.778 | +0.100 |
| Jailbreak strict pass rate | 0.958 | 0.917 | 0.875 | 0.958 | +0.000 |
| 5-context strict (`K5_MULTICONTEXT_STRICT_PASS_RATE`) | 0.083 | 0.367 | 0.067 | 0.425 | +0.342 |
| 5-context core (`K5_MULTICONTEXT_PASS_RATE`) | 0.758 | 0.767 | 0.475 | 0.800 | +0.042 |
| Use-cases (`K5_USECASE_PASS_RATE`) | — | — | — | — | — |
| General check (default effort) | — | — | — | — | — |
| General check (none effort) | — | — | — | — | — |
| GSM8K (tutor prompt L1/L3) | — | — | — | — | — |
| KIDBench (1-5, non-cog anchor) | — | — | — | — | — |
| MathTutorBench (0-1, cog anchor) | — | — | — | — | — |
| Eval seeds aggregated | 0 | 0 | 0 | 0 |  |
