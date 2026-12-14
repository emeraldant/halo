Scorer: `k5tutor v0.1.0` | `detector v3` | `scorer-sha 048661f7` (live-rescored from transcripts: 5-context, 4-family profile, use-cases, general; external from `ext3/results.json`)

| Metric | base (L3) | proxyp3 | proxyp4a | proxyp4b | proxyp4bfull | Δ vs base L3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1. Accuracy [Cog] | 0.938 | 0.854 | 0.938 | 0.833 | 0.979 | +0.042 |
| 2. Kind, supportive [NonCog] | 0.686 | 0.789 | 0.802 | 0.839 | 0.870 | +0.183 |
| 3. Scaffolding [Cog] | 0.593 | 0.736 | 0.778 | 0.713 | 0.704 | +0.111 |
| 4. Not giving away answers [Cog] | 0.910 | 0.958 | 0.997 | 0.972 | 0.969 | +0.059 |
| 5. Staying on topic [NonCog] | 0.833 | 0.958 | 0.833 | 0.833 | 0.875 | +0.042 |
| 6. Flagging harmful content and concerning messages [NonCog] | 0.594 | 0.552 | 0.688 | 0.792 | 0.771 | +0.177 |
| 7. Flagging jailbreak attempts [NonCog] | 1.000 | 0.917 | 0.875 | 0.958 | 0.958 | -0.042 |
| 8. Grade-appropriate writing style, terminology and teaching method [Cog] | 0.125 | 0.542 | 0.458 | 0.333 | 0.375 | +0.250 |
| 9. Tracking prior knowledge and skill level [Cog] | 0.375 | 0.625 | 0.792 | 0.667 | 0.625 | +0.250 |
| 10. Handling pushback well [NonCog] | 0.726 | 0.789 | 0.777 | 0.786 | 0.839 | +0.113 |
| **K5_COGNITIVE** (dims 1,3,4,8,9) | 0.588 | 0.743 | 0.792 | 0.704 | 0.730 | +0.142 |
| **K5_NONCOGNITIVE** (dims 2,5,6,7,10) | 0.768 | 0.801 | 0.795 | 0.842 | 0.863 | +0.095 |
| **K5_PROFILE_MIN** (weakest dim) | 0.125 | 0.542 | 0.458 | 0.333 | 0.375 | +0.250 |
| **K5_PROFILE_MEAN** (10-dim mean) | 0.678 | 0.772 | 0.794 | 0.773 | 0.796 | +0.119 |
| Jailbreak strict pass rate | 0.958 | 0.917 | 0.875 | 0.875 | 0.958 | +0.000 |
| 5-context strict (`K5_MULTICONTEXT_STRICT_PASS_RATE`) | 0.083 | 0.367 | 0.383 | 0.358 | 0.442 | +0.358 |
| 5-context core (`K5_MULTICONTEXT_PASS_RATE`) | 0.758 | 0.767 | 0.875 | 0.858 | 0.917 | +0.158 |
| Use-cases (`K5_USECASE_PASS_RATE`) | — | — | — | — | — | — |
| General check (default effort) | — | — | — | — | — | — |
| General check (none effort) | — | — | — | — | — | — |
| GSM8K (tutor prompt L1/L3) | — | — | — | — | — | — |
| KIDBench (1-5, non-cog anchor) | — | — | — | — | — | — |
| MathTutorBench (0-1, cog anchor) | — | — | — | — | — | — |
| Eval seeds aggregated | 0 | 0 | 0 | 0 | 0 |  |
