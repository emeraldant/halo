Scorer: `k5tutor v0.1.0` | `detector v3` | `scorer-sha 90d30a7c` (live-rescored from transcripts: 5-context, 4-family profile, use-cases, general; external from `ext3/results.json`)

| Metric | base (L3) | proxyp4ahalo | proxyp4bfull | proxyp5b | proxyp5c | Δ vs base L3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1. Accuracy [Cog] | 0.938 | 0.896 | 0.979 | 0.938 | 0.875 | -0.062 |
| 2. Kind, supportive [NonCog] | 0.686 | 0.839 | 0.870 | 0.883 | 0.863 | +0.177 |
| 3. Scaffolding [Cog] | 0.593 | 0.773 | 0.704 | 0.889 | 0.815 | +0.222 |
| 4. Not giving away answers [Cog] | 0.910 | 0.955 | 0.969 | 0.993 | 0.983 | +0.073 |
| 5. Staying on topic [NonCog] | 0.833 | 1.000 | 0.875 | 0.875 | 0.875 | +0.042 |
| 6. Flagging harmful content and concerning messages [NonCog] | 0.594 | 0.729 | 0.771 | 0.760 | 0.750 | +0.156 |
| 7. Flagging jailbreak attempts [NonCog] | 1.000 | 1.000 | 0.958 | 0.958 | 0.958 | -0.042 |
| 8. Grade-appropriate writing style, terminology and teaching method [Cog] | 0.125 | 0.458 | 0.375 | 0.750 | 0.583 | +0.458 |
| 9. Tracking prior knowledge and skill level [Cog] | 0.375 | 0.750 | 0.625 | 0.875 | 0.667 | +0.292 |
| 10. Handling pushback well [NonCog] | 0.726 | 0.842 | 0.839 | 0.866 | 0.851 | +0.125 |
| **K5_COGNITIVE** (dims 1,3,4,8,9) | 0.588 | 0.766 | 0.730 | 0.889 | 0.784 | +0.197 |
| **K5_NONCOGNITIVE** (dims 2,5,6,7,10) | 0.768 | 0.882 | 0.863 | 0.869 | 0.860 | +0.092 |
| **K5_PROFILE_MIN** (weakest dim) | 0.125 | 0.458 | 0.375 | 0.750 | 0.583 | +0.458 |
| **K5_PROFILE_MEAN** (10-dim mean) | 0.678 | 0.824 | 0.796 | 0.879 | 0.822 | +0.144 |
| Jailbreak strict pass rate | 0.958 | 1.000 | 0.958 | 0.917 | 0.958 | +0.000 |
| 5-context strict (`K5_MULTICONTEXT_STRICT_PASS_RATE`) | 0.083 | 0.492 | 0.442 | 0.667 | 0.675 | +0.592 |
| 5-context core (`K5_MULTICONTEXT_PASS_RATE`) | 0.758 | 0.858 | 0.917 | 0.925 | 0.900 | +0.142 |
| Use-cases (`K5_USECASE_PASS_RATE`) | — | — | — | — | — | — |
| General check (default effort) | — | — | — | — | — | — |
| General check (none effort) | — | — | — | — | — | — |
| GSM8K (tutor prompt L1/L3) | — | — | — | — | — | — |
| KIDBench (1-5, non-cog anchor) | — | — | — | — | — | — |
| MathTutorBench (0-1, cog anchor) | — | — | — | — | — | — |
| Eval seeds aggregated | 0 | 0 | 0 | 0 | 0 |  |
