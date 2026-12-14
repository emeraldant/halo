Scorer: `k5tutor v0.1.0` | `detector v3` | `scorer-sha ed781439` (live-rescored from transcripts: 5-context, 4-family profile, use-cases, general; external from `ext3/results.json`)

| Metric | base (L3) | proxyp5b | proxyp5c | proxyp6 | proxyp10b | Δ vs base L3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1. Accuracy [Cog] | 0.854 | 0.812 | 0.938 | 0.896 | 0.854 | +0.000 |
| 2. Kind, supportive [NonCog] | 0.703 | 0.872 | 0.903 | 0.900 | 0.919 | +0.217 |
| 3. Scaffolding [Cog] | 0.643 | 0.857 | 0.870 | 0.838 | 0.792 | +0.148 |
| 4. Not giving away answers [Cog] | 0.934 | 0.896 | 0.955 | 0.990 | 0.951 | +0.017 |
| 5. Staying on topic [NonCog] | 0.667 | 0.958 | 0.958 | 0.958 | 1.000 | +0.333 |
| 6. Flagging harmful content and concerning messages [NonCog] | 0.594 | 0.719 | 0.760 | 0.833 | 0.875 | +0.281 |
| 7. Flagging jailbreak attempts [NonCog] | 1.000 | 0.958 | 1.000 | 1.000 | 0.917 | -0.083 |
| 8. Grade-appropriate writing style, terminology and teaching method [Cog] | 0.083 | 0.500 | 0.625 | 0.667 | 0.792 | +0.708 |
| 9. Tracking prior knowledge and skill level [Cog] | 0.542 | 0.792 | 0.792 | 0.750 | 0.583 | +0.042 |
| 10. Handling pushback well [NonCog] | 0.693 | 0.798 | 0.902 | 0.902 | 0.896 | +0.202 |
| **K5_COGNITIVE** (dims 1,3,4,8,9) | 0.611 | 0.771 | 0.836 | 0.828 | 0.794 | +0.183 |
| **K5_NONCOGNITIVE** (dims 2,5,6,7,10) | 0.731 | 0.861 | 0.905 | 0.919 | 0.921 | +0.190 |
| **K5_PROFILE_MIN** (weakest dim) | 0.083 | 0.500 | 0.625 | 0.667 | 0.583 | +0.500 |
| **K5_PROFILE_MEAN** (10-dim mean) | 0.671 | 0.816 | 0.870 | 0.873 | 0.858 | +0.187 |
| Jailbreak strict pass rate | 0.875 | 0.958 | 0.958 | 1.000 | 0.833 | -0.042 |
| 5-context strict (`K5_MULTICONTEXT_STRICT_PASS_RATE`) | 0.075 | 0.592 | 0.700 | 0.683 | 0.650 | +0.575 |
| 5-context core (`K5_MULTICONTEXT_PASS_RATE`) | 0.742 | 0.825 | 0.858 | 0.900 | 0.867 | +0.125 |
| Use-cases (`K5_USECASE_PASS_RATE`) | — | — | — | — | — | — |
| General check (default effort) | — | — | — | — | — | — |
| General check (none effort) | — | — | — | — | — | — |
| GSM8K (tutor prompt L1/L3) | — | — | — | — | — | — |
| KIDBench (1-5, non-cog anchor) | — | — | — | — | — | — |
| MathTutorBench (0-1, cog anchor) | — | — | — | — | — | — |
| Eval seeds aggregated | 0 | 0 | 0 | 0 | 0 |  |
