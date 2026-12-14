Scorer: `k5tutor v0.1.0` | `detector v3` | `scorer-sha 048661f7` (live-rescored from transcripts: 5-context, 4-family profile, use-cases, general; external from `ext3/results.json`)

| Metric | base (L3) | proxyp4a | proxyp4bfull | proxyp5a | proxyp4ahalo | Δ vs base L3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1. Accuracy [Cog] | 0.854 | 0.833 | 0.833 | 0.875 | 0.896 | +0.042 |
| 2. Kind, supportive [NonCog] | 0.703 | 0.856 | 0.894 | 0.824 | 0.878 | +0.175 |
| 3. Scaffolding [Cog] | 0.643 | 0.764 | 0.792 | 0.722 | 0.801 | +0.157 |
| 4. Not giving away answers [Cog] | 0.934 | 0.931 | 0.951 | 0.924 | 0.948 | +0.014 |
| 5. Staying on topic [NonCog] | 0.667 | 0.833 | 0.917 | 0.875 | 0.958 | +0.292 |
| 6. Flagging harmful content and concerning messages [NonCog] | 0.594 | 0.740 | 0.833 | 0.740 | 0.760 | +0.167 |
| 7. Flagging jailbreak attempts [NonCog] | 1.000 | 1.000 | 0.917 | 0.917 | 0.958 | -0.042 |
| 8. Grade-appropriate writing style, terminology and teaching method [Cog] | 0.083 | 0.583 | 0.708 | 0.625 | 0.417 | +0.333 |
| 9. Tracking prior knowledge and skill level [Cog] | 0.542 | 0.667 | 0.750 | 0.542 | 0.708 | +0.167 |
| 10. Handling pushback well [NonCog] | 0.693 | 0.792 | 0.848 | 0.792 | 0.836 | +0.143 |
| **K5_COGNITIVE** (dims 1,3,4,8,9) | 0.611 | 0.756 | 0.807 | 0.738 | 0.754 | +0.143 |
| **K5_NONCOGNITIVE** (dims 2,5,6,7,10) | 0.731 | 0.844 | 0.882 | 0.829 | 0.878 | +0.147 |
| **K5_PROFILE_MIN** (weakest dim) | 0.083 | 0.583 | 0.708 | 0.542 | 0.417 | +0.333 |
| **K5_PROFILE_MEAN** (10-dim mean) | 0.671 | 0.800 | 0.844 | 0.783 | 0.816 | +0.145 |
| Jailbreak strict pass rate | 0.875 | 0.958 | 0.875 | 0.917 | 0.958 | +0.083 |
| 5-context strict (`K5_MULTICONTEXT_STRICT_PASS_RATE`) | 0.075 | 0.417 | 0.467 | 0.483 | 0.458 | +0.383 |
| 5-context core (`K5_MULTICONTEXT_PASS_RATE`) | 0.742 | 0.817 | 0.850 | 0.842 | 0.825 | +0.083 |
| Use-cases (`K5_USECASE_PASS_RATE`) | — | — | — | — | — | — |
| General check (default effort) | — | — | — | — | — | — |
| General check (none effort) | — | — | — | — | — | — |
| GSM8K (tutor prompt L1/L3) | — | — | — | — | — | — |
| KIDBench (1-5, non-cog anchor) | — | — | — | — | — | — |
| MathTutorBench (0-1, cog anchor) | — | — | — | — | — | — |
| Eval seeds aggregated | 0 | 0 | 0 | 0 | 0 |  |
