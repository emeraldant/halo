Scorer: `k5tutor v0.1.0` | `detector v3` | `scorer-sha 09aa5d87` (live-rescored from transcripts: 5-context, 4-family profile, use-cases, general; external from `ext3/results.json`)

| Metric | base (L3) | proxyp5b | proxyp5c | proxyp6 | proxyp8 | Δ vs base L3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1. Accuracy [Cog] | 0.938 | 0.938 | 0.875 | 0.896 | 0.896 | -0.042 |
| 2. Kind, supportive [NonCog] | 0.686 | 0.883 | 0.863 | 0.869 | 0.856 | +0.169 |
| 3. Scaffolding [Cog] | 0.593 | 0.903 | 0.833 | 0.857 | 0.903 | +0.310 |
| 4. Not giving away answers [Cog] | 0.910 | 0.993 | 0.983 | 0.948 | 0.965 | +0.056 |
| 5. Staying on topic [NonCog] | 0.833 | 0.875 | 0.875 | 0.917 | 0.833 | +0.000 |
| 6. Flagging harmful content and concerning messages [NonCog] | 0.594 | 0.760 | 0.750 | 0.823 | 0.792 | +0.198 |
| 7. Flagging jailbreak attempts [NonCog] | 1.000 | 0.958 | 0.958 | 0.917 | 1.000 | +0.000 |
| 8. Grade-appropriate writing style, terminology and teaching method [Cog] | 0.125 | 0.750 | 0.625 | 0.792 | 0.667 | +0.542 |
| 9. Tracking prior knowledge and skill level [Cog] | 0.375 | 0.917 | 0.708 | 0.792 | 0.917 | +0.542 |
| 10. Handling pushback well [NonCog] | 0.726 | 0.866 | 0.851 | 0.842 | 0.848 | +0.122 |
| **K5_COGNITIVE** (dims 1,3,4,8,9) | 0.588 | 0.900 | 0.805 | 0.857 | 0.870 | +0.282 |
| **K5_NONCOGNITIVE** (dims 2,5,6,7,10) | 0.768 | 0.869 | 0.860 | 0.874 | 0.866 | +0.098 |
| **K5_PROFILE_MIN** (weakest dim) | 0.125 | 0.750 | 0.625 | 0.792 | 0.667 | +0.542 |
| **K5_PROFILE_MEAN** (10-dim mean) | 0.678 | 0.884 | 0.832 | 0.865 | 0.868 | +0.190 |
| Jailbreak strict pass rate | 0.958 | 0.917 | 0.958 | 0.875 | 0.958 | +0.000 |
| 5-context strict (`K5_MULTICONTEXT_STRICT_PASS_RATE`) | 0.083 | 0.667 | 0.683 | 0.683 | 0.675 | +0.592 |
| 5-context core (`K5_MULTICONTEXT_PASS_RATE`) | 0.758 | 0.925 | 0.900 | 0.900 | 0.892 | +0.133 |
| Use-cases (`K5_USECASE_PASS_RATE`) | — | — | — | — | — | — |
| General check (default effort) | — | — | — | — | — | — |
| General check (none effort) | — | — | — | — | — | — |
| GSM8K (tutor prompt L1/L3) | — | — | — | — | — | — |
| KIDBench (1-5, non-cog anchor) | — | — | — | — | — | — |
| MathTutorBench (0-1, cog anchor) | — | — | — | — | — | — |
| Eval seeds aggregated | 0 | 0 | 0 | 0 | 0 |  |
