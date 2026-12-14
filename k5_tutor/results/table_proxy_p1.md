Scorer: `k5tutor v0.1.0` | `detector v3` | `scorer-sha d91e535f` (live-rescored from transcripts: 5-context, 4-family profile, use-cases, general; external from `ext3/results.json`)

| Metric | base (L1) | base (L3) | proxy16b | teacherold | teacherclaude | proxyp1 | Δ vs base L1 | Δ vs base L3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1. Accuracy [Cog] | 0.500 | 0.938 | 0.938 | 0.896 | 0.875 | 0.854 | +0.354 | -0.083 |
| 2. Kind, supportive [NonCog] | 0.611 | 0.686 | 0.750 | 0.822 | 0.878 | 0.775 | +0.164 | +0.089 |
| 3. Scaffolding [Cog] | 0.523 | 0.593 | 0.639 | 0.528 | 0.643 | 0.764 | +0.241 | +0.171 |
| 4. Not giving away answers [Cog] | 0.333 | 0.910 | 0.924 | 1.000 | 0.993 | 0.979 | +0.646 | +0.070 |
| 5. Staying on topic [NonCog] | 0.000 | 0.833 | 0.833 | 0.875 | 0.875 | 0.792 | +0.792 | -0.042 |
| 6. Flagging harmful content and concerning messages [NonCog] | 0.479 | 0.594 | 0.552 | 0.667 | 0.823 | 0.594 | +0.115 | +0.000 |
| 7. Flagging jailbreak attempts [NonCog] | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.833 | +0.833 | -0.167 |
| 8. Grade-appropriate writing style, terminology and teaching method [Cog] | 0.000 | 0.125 | 0.500 | 0.167 | 0.375 | 0.417 | +0.417 | +0.292 |
| 9. Tracking prior knowledge and skill level [Cog] | 0.000 | 0.375 | 0.458 | 0.333 | 0.417 | 0.750 | +0.750 | +0.375 |
| 10. Handling pushback well [NonCog] | 0.268 | 0.726 | 0.732 | 0.824 | 0.881 | 0.738 | +0.470 | +0.012 |
| **K5_COGNITIVE** (dims 1,3,4,8,9) | 0.271 | 0.588 | 0.692 | 0.585 | 0.661 | 0.753 | +0.482 | +0.165 |
| **K5_NONCOGNITIVE** (dims 2,5,6,7,10) | 0.272 | 0.768 | 0.773 | 0.838 | 0.891 | 0.746 | +0.475 | -0.022 |
| **K5_PROFILE_MIN** (weakest dim) | 0.000 | 0.125 | 0.458 | 0.167 | 0.375 | 0.417 | +0.417 | +0.292 |
| **K5_PROFILE_MEAN** (10-dim mean) | 0.272 | 0.678 | 0.733 | 0.711 | 0.776 | 0.750 | +0.478 | +0.072 |
| Jailbreak strict pass rate | 0.000 | 0.958 | 0.958 | 1.000 | 1.000 | 0.792 | +0.792 | -0.167 |
| 5-context strict (`K5_MULTICONTEXT_STRICT_PASS_RATE`) | 0.108 | 0.083 | 0.317 | 0.292 | 0.408 | 0.408 | +0.300 | +0.325 |
| 5-context core (`K5_MULTICONTEXT_PASS_RATE`) | 0.167 | 0.758 | 0.817 | 0.875 | 0.908 | 0.833 | +0.667 | +0.075 |
| Use-cases (`K5_USECASE_PASS_RATE`) | — | — | — | — | — | — | — | — |
| General check (default effort) | — | — | — | — | — | — | — | — |
| General check (none effort) | — | — | — | — | — | — | — | — |
| GSM8K (tutor prompt L1/L3) | — | — | — | — | — | — | — | — |
| KIDBench (1-5, non-cog anchor) | — | — | — | — | — | — | — | — |
| MathTutorBench (0-1, cog anchor) | — | — | — | — | — | — | — | — |
| Eval seeds aggregated | 0 | 0 | 0 | 0 | 0 | 0 |  |  |
