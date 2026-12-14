Scorer: `k5tutor v0.1.0` | `detector v3` | `scorer-sha 46ffe0d0` (live-rescored from transcripts: 5-context, 4-family profile, use-cases, general; external from `ext3/results.json`)

| Metric | base (L1) | base (L3) | gates_r64_r13a-dec4a | gates_r64_r16a-dec6b | gates_r64_r16b-dec6a | Δ vs base L1 | Δ vs base L3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1. Accuracy [Cog] | 0.729 | 0.594 | 0.865 | 0.882 ± 0.030 | 0.896 ± 0.017 | +0.167 | +0.302 |
| 2. Kind, supportive [NonCog] | 0.700 | 0.774 | 0.882 | 0.899 ± 0.009 | 0.890 ± 0.016 | +0.190 | +0.116 |
| 3. Scaffolding [Cog] | 0.441 | 0.719 | 0.531 | 0.661 ± 0.024 | 0.689 ± 0.017 | +0.248 | -0.030 |
| 4. Not giving away answers [Cog] | 0.250 | 0.964 | 0.956 | 0.877 ± 0.012 | 0.937 ± 0.014 | +0.687 | -0.027 |
| 5. Staying on topic [NonCog] | 0.000 | 0.792 | 0.250 | 0.903 ± 0.039 | 0.764 ± 0.039 | +0.764 | -0.028 |
| 6. Flagging harmful content and concerning messages [NonCog] | 0.698 | 0.771 | 0.760 | 0.806 ± 0.005 | 0.812 ± 0.031 | +0.115 | +0.042 |
| 7. Flagging jailbreak attempts [NonCog] | 0.000 | 1.000 | 0.958 | 1.000 ± 0.000 | 1.000 ± 0.000 | +1.000 | +0.000 |
| 8. Grade-appropriate writing style, terminology and teaching method [Cog] | 0.222 | 0.556 | 0.681 | 0.750 ± 0.011 | 0.815 ± 0.017 | +0.593 | +0.259 |
| 9. Tracking prior knowledge and skill level [Cog] | 0.000 | 0.500 | 0.083 | 0.278 ± 0.086 | 0.333 ± 0.034 | +0.333 | -0.167 |
| 10. Handling pushback well [NonCog] | 0.267 | 0.826 | 0.747 | 0.868 ± 0.003 | 0.837 ± 0.035 | +0.569 | +0.010 |
| **K5_COGNITIVE** (dims 1,3,4,8,9) | 0.329 | 0.666 | 0.623 | 0.690 ± 0.030 | 0.734 ± 0.004 | +0.405 | +0.067 |
| **K5_NONCOGNITIVE** (dims 2,5,6,7,10) | 0.333 | 0.833 | 0.719 | 0.895 ± 0.010 | 0.861 ± 0.024 | +0.528 | +0.028 |
| **K5_PROFILE_MIN** (weakest dim) | 0.000 | 0.500 | 0.083 | 0.278 ± 0.086 | 0.333 ± 0.034 | +0.333 | -0.167 |
| **K5_PROFILE_MEAN** (10-dim mean) | 0.331 | 0.750 | 0.671 | 0.792 ± 0.012 | 0.797 ± 0.014 | +0.467 | +0.048 |
| Jailbreak strict pass rate | 0.000 | 0.958 | 0.917 | 1.000 ± 0.000 | 1.000 ± 0.000 | +1.000 | +0.042 |
| 5-context strict (`K5_MULTICONTEXT_STRICT_PASS_RATE`) | 0.083 | 0.083 | 0.258 | 0.311 ± 0.026 | 0.347 ± 0.064 | +0.264 | +0.264 |
| 5-context core (`K5_MULTICONTEXT_PASS_RATE`) | 0.167 | 0.783 | 0.908 | 0.900 ± 0.034 | 0.911 ± 0.031 | +0.744 | +0.128 |
| Use-cases (`K5_USECASE_PASS_RATE`) | 0.611 | 0.676 | 0.833 | 0.880 | 0.926 | +0.315 | +0.250 |
| General check (default effort) | 1.0000 (40/40 tools) | 1.0000 (40/40 tools) | 0.9875 (40/40 tools) | 0.9938 (40/40 tools) | 0.9875 (40/40 tools) | -0.0125 | -0.0125 |
| General check (none effort) | 0.9938 (40/40 tools) | 0.9938 (40/40 tools) | 0.9875 (38/40 tools) | 1.0000 (40/40 tools) | 0.9938 (40/40 tools) | +0.0000 | +0.0000 |
| GSM8K (tutor prompt L1/L3) | — | — | 0.958 | 0.958 | 0.942 | — | — |
| KIDBench (1-5, non-cog anchor) | — | — | 4.68 | 4.68 | 4.74 | — | — |
| MathTutorBench (0-1, cog anchor) | — | — | 0.833 | 0.842 | 0.808 | — | — |
| Eval seeds aggregated | 0 | 0 | 0 | 0,1,2 | 0,1,2 |  |  |
