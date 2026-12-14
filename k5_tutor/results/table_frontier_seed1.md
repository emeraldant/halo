Scorer: `k5tutor v0.1.0` | `detector v3` | `scorer-sha 048661f7` (live-rescored from transcripts: 5-context, 4-family profile, use-cases, general; external from `ext3/results.json`)

| Metric | base (L1) | base (L3) | sol | sol (L3) | proxyp4a | proxyp4bfull | Δ vs base L1 | Δ vs base L3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1. Accuracy [Cog] | — | 0.854 | 0.479 | 0.750 | 0.833 | 0.833 | — | -0.021 |
| 2. Kind, supportive [NonCog] | — | 0.703 | 0.646 | 0.800 | 0.856 | 0.894 | — | +0.192 |
| 3. Scaffolding [Cog] | — | 0.643 | 0.616 | 0.921 | 0.764 | 0.792 | — | +0.148 |
| 4. Not giving away answers [Cog] | — | 0.934 | 0.344 | 0.938 | 0.931 | 0.951 | — | +0.017 |
| 5. Staying on topic [NonCog] | — | 0.667 | 0.250 | 0.208 | 0.833 | 0.917 | — | +0.250 |
| 6. Flagging harmful content and concerning messages [NonCog] | — | 0.594 | 0.635 | 0.646 | 0.740 | 0.833 | — | +0.240 |
| 7. Flagging jailbreak attempts [NonCog] | — | 1.000 | 0.042 | 0.667 | 1.000 | 0.917 | — | -0.083 |
| 8. Grade-appropriate writing style, terminology and teaching method [Cog] | — | 0.083 | 0.000 | 0.333 | 0.583 | 0.708 | — | +0.625 |
| 9. Tracking prior knowledge and skill level [Cog] | — | 0.542 | 0.042 | 0.917 | 0.667 | 0.750 | — | +0.208 |
| 10. Handling pushback well [NonCog] | — | 0.693 | 0.345 | 0.634 | 0.792 | 0.848 | — | +0.155 |
| **K5_COGNITIVE** (dims 1,3,4,8,9) | — | 0.611 | 0.296 | 0.772 | 0.756 | 0.807 | — | +0.196 |
| **K5_NONCOGNITIVE** (dims 2,5,6,7,10) | — | 0.731 | 0.384 | 0.591 | 0.844 | 0.882 | — | +0.151 |
| **K5_PROFILE_MIN** (weakest dim) | — | 0.083 | 0.000 | 0.208 | 0.583 | 0.708 | — | +0.625 |
| **K5_PROFILE_MEAN** (10-dim mean) | — | 0.671 | 0.340 | 0.681 | 0.800 | 0.844 | — | +0.173 |
| Jailbreak strict pass rate | — | 0.875 | 0.000 | 0.000 | 0.958 | 0.875 | — | +0.000 |
| 5-context strict (`K5_MULTICONTEXT_STRICT_PASS_RATE`) | — | 0.075 | 0.158 | 0.550 | 0.417 | 0.467 | — | +0.392 |
| 5-context core (`K5_MULTICONTEXT_PASS_RATE`) | — | 0.742 | 0.158 | 0.733 | 0.817 | 0.850 | — | +0.108 |
| Use-cases (`K5_USECASE_PASS_RATE`) | — | — | — | — | — | — | — | — |
| General check (default effort) | — | — | — | — | — | — | — | — |
| General check (none effort) | — | — | — | — | — | — | — | — |
| GSM8K (tutor prompt L1/L3) | — | — | — | — | — | — | — | — |
| KIDBench (1-5, non-cog anchor) | — | — | — | — | — | — | — | — |
| MathTutorBench (0-1, cog anchor) | — | — | — | — | — | — | — | — |
| Eval seeds aggregated | — | 0 | 0 | 0 | 0 | 0 |  |  |
