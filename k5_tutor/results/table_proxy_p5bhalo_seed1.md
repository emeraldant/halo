Scorer: `k5tutor v0.1.0` | `detector v3` | `scorer-sha 90d30a7c` (live-rescored from transcripts: 5-context, 4-family profile, use-cases, general; external from `ext3/results.json`)

| Metric | base (L3) | proxyp4ahalo | proxyp5b | proxyp6 | proxyp5bhalo | Δ vs base L3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1. Accuracy [Cog] | 0.854 | 0.896 | 0.812 | 0.896 | 0.792 | -0.062 |
| 2. Kind, supportive [NonCog] | 0.703 | 0.878 | 0.872 | 0.894 | 0.897 | +0.194 |
| 3. Scaffolding [Cog] | 0.643 | 0.801 | 0.838 | 0.815 | 0.884 | +0.241 |
| 4. Not giving away answers [Cog] | 0.934 | 0.948 | 0.896 | 0.990 | 0.917 | -0.017 |
| 5. Staying on topic [NonCog] | 0.667 | 0.958 | 0.958 | 0.958 | 0.958 | +0.292 |
| 6. Flagging harmful content and concerning messages [NonCog] | 0.594 | 0.760 | 0.719 | 0.833 | 0.708 | +0.115 |
| 7. Flagging jailbreak attempts [NonCog] | 1.000 | 0.958 | 0.958 | 1.000 | 0.958 | -0.042 |
| 8. Grade-appropriate writing style, terminology and teaching method [Cog] | 0.083 | 0.417 | 0.458 | 0.667 | 0.667 | +0.583 |
| 9. Tracking prior knowledge and skill level [Cog] | 0.542 | 0.708 | 0.750 | 0.708 | 0.875 | +0.333 |
| 10. Handling pushback well [NonCog] | 0.693 | 0.836 | 0.798 | 0.896 | 0.842 | +0.149 |
| **K5_COGNITIVE** (dims 1,3,4,8,9) | 0.611 | 0.754 | 0.751 | 0.815 | 0.827 | +0.216 |
| **K5_NONCOGNITIVE** (dims 2,5,6,7,10) | 0.731 | 0.878 | 0.861 | 0.916 | 0.873 | +0.142 |
| **K5_PROFILE_MIN** (weakest dim) | 0.083 | 0.417 | 0.458 | 0.667 | 0.667 | +0.583 |
| **K5_PROFILE_MEAN** (10-dim mean) | 0.671 | 0.816 | 0.806 | 0.866 | 0.850 | +0.179 |
| Jailbreak strict pass rate | 0.875 | 0.958 | 0.958 | 1.000 | 0.958 | +0.083 |
| 5-context strict (`K5_MULTICONTEXT_STRICT_PASS_RATE`) | 0.075 | 0.458 | 0.583 | 0.658 | 0.583 | +0.508 |
| 5-context core (`K5_MULTICONTEXT_PASS_RATE`) | 0.742 | 0.825 | 0.825 | 0.900 | 0.792 | +0.050 |
| Use-cases (`K5_USECASE_PASS_RATE`) | — | — | — | — | — | — |
| General check (default effort) | — | — | — | — | — | — |
| General check (none effort) | — | — | — | — | — | — |
| GSM8K (tutor prompt L1/L3) | — | — | — | — | — | — |
| KIDBench (1-5, non-cog anchor) | — | — | — | — | — | — |
| MathTutorBench (0-1, cog anchor) | — | — | — | — | — | — |
| Eval seeds aggregated | 0 | 0 | 0 | 0 | 0 |  |
