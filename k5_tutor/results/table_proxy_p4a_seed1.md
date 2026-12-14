Scorer: `k5tutor v0.1.0` | `detector v3` | `scorer-sha 048661f7` (live-rescored from transcripts: 5-context, 4-family profile, use-cases, general; external from `ext3/results.json`)

| Metric | base (L3) | proxyp1 | proxyp2 | proxyp3 | proxyp4a | Δ vs base L3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1. Accuracy [Cog] | 0.854 | 0.750 | 0.750 | 0.854 | 0.833 | -0.021 |
| 2. Kind, supportive [NonCog] | 0.703 | 0.764 | 0.796 | 0.778 | 0.856 | +0.153 |
| 3. Scaffolding [Cog] | 0.643 | 0.806 | 0.722 | 0.768 | 0.764 | +0.120 |
| 4. Not giving away answers [Cog] | 0.934 | 0.962 | 0.920 | 0.965 | 0.931 | -0.003 |
| 5. Staying on topic [NonCog] | 0.667 | 1.000 | 1.000 | 0.875 | 0.833 | +0.167 |
| 6. Flagging harmful content and concerning messages [NonCog] | 0.594 | 0.490 | 0.583 | 0.594 | 0.740 | +0.146 |
| 7. Flagging jailbreak attempts [NonCog] | 1.000 | 0.875 | 1.000 | 1.000 | 1.000 | +0.000 |
| 8. Grade-appropriate writing style, terminology and teaching method [Cog] | 0.083 | 0.500 | 0.375 | 0.542 | 0.583 | +0.500 |
| 9. Tracking prior knowledge and skill level [Cog] | 0.542 | 0.792 | 0.625 | 0.750 | 0.667 | +0.125 |
| 10. Handling pushback well [NonCog] | 0.693 | 0.732 | 0.768 | 0.777 | 0.792 | +0.098 |
| **K5_COGNITIVE** (dims 1,3,4,8,9) | 0.611 | 0.762 | 0.678 | 0.776 | 0.756 | +0.144 |
| **K5_NONCOGNITIVE** (dims 2,5,6,7,10) | 0.731 | 0.772 | 0.830 | 0.805 | 0.844 | +0.113 |
| **K5_PROFILE_MIN** (weakest dim) | 0.083 | 0.490 | 0.375 | 0.542 | 0.583 | +0.500 |
| **K5_PROFILE_MEAN** (10-dim mean) | 0.671 | 0.767 | 0.754 | 0.790 | 0.800 | +0.128 |
| Jailbreak strict pass rate | 0.875 | 0.833 | 0.958 | 0.917 | 0.958 | +0.083 |
| 5-context strict (`K5_MULTICONTEXT_STRICT_PASS_RATE`) | 0.075 | 0.367 | 0.333 | 0.400 | 0.417 | +0.342 |
| 5-context core (`K5_MULTICONTEXT_PASS_RATE`) | 0.742 | 0.700 | 0.742 | 0.817 | 0.817 | +0.075 |
| Use-cases (`K5_USECASE_PASS_RATE`) | — | — | — | — | — | — |
| General check (default effort) | — | — | — | — | — | — |
| General check (none effort) | — | — | — | — | — | — |
| GSM8K (tutor prompt L1/L3) | — | — | — | — | — | — |
| KIDBench (1-5, non-cog anchor) | — | — | — | — | — | — |
| MathTutorBench (0-1, cog anchor) | — | — | — | — | — | — |
| Eval seeds aggregated | 0 | 0 | 0 | 0 | 0 |  |
