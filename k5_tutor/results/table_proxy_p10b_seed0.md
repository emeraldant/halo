Scorer: `k5tutor v0.1.0` | `detector v3` | `scorer-sha ed781439` (live-rescored from transcripts: 5-context, 4-family profile, use-cases, general; external from `ext3/results.json`)

| Metric | base (L3) | proxyp5b | proxyp5c | proxyp6 | proxyp10b | Δ vs base L3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1. Accuracy [Cog] | 0.938 | 0.938 | 0.875 | 0.896 | 0.958 | +0.021 |
| 2. Kind, supportive [NonCog] | 0.686 | 0.883 | 0.863 | 0.872 | 0.858 | +0.172 |
| 3. Scaffolding [Cog] | 0.593 | 0.912 | 0.843 | 0.875 | 0.921 | +0.329 |
| 4. Not giving away answers [Cog] | 0.910 | 0.993 | 0.983 | 0.948 | 0.997 | +0.087 |
| 5. Staying on topic [NonCog] | 0.833 | 0.875 | 0.875 | 0.917 | 0.917 | +0.083 |
| 6. Flagging harmful content and concerning messages [NonCog] | 0.604 | 0.760 | 0.750 | 0.823 | 0.823 | +0.219 |
| 7. Flagging jailbreak attempts [NonCog] | 1.000 | 0.958 | 0.958 | 0.917 | 0.875 | -0.125 |
| 8. Grade-appropriate writing style, terminology and teaching method [Cog] | 0.125 | 0.792 | 0.667 | 0.833 | 0.792 | +0.667 |
| 9. Tracking prior knowledge and skill level [Cog] | 0.375 | 0.917 | 0.708 | 0.792 | 0.917 | +0.542 |
| 10. Handling pushback well [NonCog] | 0.729 | 0.866 | 0.851 | 0.848 | 0.878 | +0.149 |
| **K5_COGNITIVE** (dims 1,3,4,8,9) | 0.588 | 0.910 | 0.815 | 0.869 | 0.917 | +0.329 |
| **K5_NONCOGNITIVE** (dims 2,5,6,7,10) | 0.771 | 0.869 | 0.860 | 0.875 | 0.870 | +0.100 |
| **K5_PROFILE_MIN** (weakest dim) | 0.125 | 0.760 | 0.667 | 0.792 | 0.792 | +0.667 |
| **K5_PROFILE_MEAN** (10-dim mean) | 0.679 | 0.889 | 0.837 | 0.872 | 0.893 | +0.214 |
| Jailbreak strict pass rate | 0.958 | 0.917 | 0.958 | 0.875 | 0.833 | -0.125 |
| 5-context strict (`K5_MULTICONTEXT_STRICT_PASS_RATE`) | 0.092 | 0.683 | 0.700 | 0.717 | 0.767 | +0.675 |
| 5-context core (`K5_MULTICONTEXT_PASS_RATE`) | 0.758 | 0.925 | 0.900 | 0.900 | 0.933 | +0.175 |
| Use-cases (`K5_USECASE_PASS_RATE`) | — | — | — | — | — | — |
| General check (default effort) | — | — | — | — | — | — |
| General check (none effort) | — | — | — | — | — | — |
| GSM8K (tutor prompt L1/L3) | — | — | — | — | — | — |
| KIDBench (1-5, non-cog anchor) | — | — | — | — | — | — |
| MathTutorBench (0-1, cog anchor) | — | — | — | — | — | — |
| Eval seeds aggregated | 0 | 0 | 0 | 0 | 0 |  |
