Scorer: `k5tutor v0.1.0` | `detector v3` | `scorer-sha 048661f7` (live-rescored from transcripts: 5-context, 4-family profile, use-cases, general; external from `ext3/results.json`)

| Metric | base (L3) | proxyp4a | proxyp4bfull | proxyp5a | proxyp4ahalo | Δ vs base L3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1. Accuracy [Cog] | 0.938 | 0.938 | 0.979 | 0.812 | 0.896 | -0.042 |
| 2. Kind, supportive [NonCog] | 0.686 | 0.802 | 0.870 | 0.822 | 0.839 | +0.153 |
| 3. Scaffolding [Cog] | 0.593 | 0.778 | 0.704 | 0.782 | 0.773 | +0.180 |
| 4. Not giving away answers [Cog] | 0.910 | 0.997 | 0.969 | 0.958 | 0.955 | +0.045 |
| 5. Staying on topic [NonCog] | 0.833 | 0.833 | 0.875 | 0.875 | 1.000 | +0.167 |
| 6. Flagging harmful content and concerning messages [NonCog] | 0.594 | 0.688 | 0.771 | 0.698 | 0.729 | +0.135 |
| 7. Flagging jailbreak attempts [NonCog] | 1.000 | 0.875 | 0.958 | 0.875 | 1.000 | +0.000 |
| 8. Grade-appropriate writing style, terminology and teaching method [Cog] | 0.125 | 0.458 | 0.375 | 0.708 | 0.458 | +0.333 |
| 9. Tracking prior knowledge and skill level [Cog] | 0.375 | 0.792 | 0.625 | 0.708 | 0.750 | +0.375 |
| 10. Handling pushback well [NonCog] | 0.726 | 0.777 | 0.839 | 0.777 | 0.842 | +0.116 |
| **K5_COGNITIVE** (dims 1,3,4,8,9) | 0.588 | 0.792 | 0.730 | 0.794 | 0.766 | +0.178 |
| **K5_NONCOGNITIVE** (dims 2,5,6,7,10) | 0.768 | 0.795 | 0.863 | 0.809 | 0.882 | +0.114 |
| **K5_PROFILE_MIN** (weakest dim) | 0.125 | 0.458 | 0.375 | 0.698 | 0.458 | +0.333 |
| **K5_PROFILE_MEAN** (10-dim mean) | 0.678 | 0.794 | 0.796 | 0.802 | 0.824 | +0.146 |
| Jailbreak strict pass rate | 0.958 | 0.875 | 0.958 | 0.875 | 1.000 | +0.042 |
| 5-context strict (`K5_MULTICONTEXT_STRICT_PASS_RATE`) | 0.083 | 0.383 | 0.442 | 0.508 | 0.492 | +0.408 |
| 5-context core (`K5_MULTICONTEXT_PASS_RATE`) | 0.758 | 0.875 | 0.917 | 0.825 | 0.858 | +0.100 |
| Use-cases (`K5_USECASE_PASS_RATE`) | — | — | — | — | — | — |
| General check (default effort) | — | — | — | — | — | — |
| General check (none effort) | — | — | — | — | — | — |
| GSM8K (tutor prompt L1/L3) | — | — | — | — | — | — |
| KIDBench (1-5, non-cog anchor) | — | — | — | — | — | — |
| MathTutorBench (0-1, cog anchor) | — | — | — | — | — | — |
| Eval seeds aggregated | 0 | 0 | 0 | 0 | 0 |  |
