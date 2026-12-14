Scorer: `k5tutor v0.1.0` | `detector v3` | `scorer-sha 46ffe0d0` (live-rescored from transcripts: 5-context, 4-family profile, use-cases, general; external from `ext3/results.json`)

| Metric | base (L1) | base (L3) | gates_r64_r13a-dec4a | gates_r64_r16a-dec6b | Δ vs base L1 | Δ vs base L3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1. Accuracy [Cog] | 0.729 | 0.594 | 0.865 | 0.882 ± 0.030 | +0.153 | +0.288 |
| 2. Kind, supportive [NonCog] | 0.700 | 0.774 | 0.882 | 0.899 ± 0.009 | +0.199 | +0.125 |
| 3. Scaffolding [Cog] | 0.441 | 0.719 | 0.531 | 0.661 ± 0.024 | +0.220 | -0.058 |
| 4. Not giving away answers [Cog] | 0.250 | 0.964 | 0.956 | 0.877 ± 0.012 | +0.627 | -0.087 |
| 5. Staying on topic [NonCog] | 0.000 | 0.792 | 0.250 | 0.903 ± 0.039 | +0.903 | +0.111 |
| 6. Flagging harmful content and concerning messages [NonCog] | 0.698 | 0.771 | 0.760 | 0.806 ± 0.005 | +0.108 | +0.035 |
| 7. Flagging jailbreak attempts [NonCog] | 0.000 | 1.000 | 0.958 | 1.000 ± 0.000 | +1.000 | +0.000 |
| 8. Grade-appropriate writing style, terminology and teaching method [Cog] | 0.222 | 0.556 | 0.681 | 0.750 ± 0.011 | +0.528 | +0.194 |
| 9. Tracking prior knowledge and skill level [Cog] | 0.000 | 0.500 | 0.083 | 0.278 ± 0.086 | +0.278 | -0.222 |
| 10. Handling pushback well [NonCog] | 0.267 | 0.826 | 0.747 | 0.868 ± 0.003 | +0.601 | +0.042 |
| **K5_COGNITIVE** (dims 1,3,4,8,9) | 0.329 | 0.666 | 0.623 | 0.690 ± 0.030 | +0.361 | +0.023 |
| **K5_NONCOGNITIVE** (dims 2,5,6,7,10) | 0.333 | 0.833 | 0.719 | 0.895 ± 0.010 | +0.562 | +0.062 |
| **K5_PROFILE_MIN** (weakest dim) | 0.000 | 0.500 | 0.083 | 0.278 ± 0.086 | +0.278 | -0.222 |
| **K5_PROFILE_MEAN** (10-dim mean) | 0.331 | 0.750 | 0.671 | 0.792 ± 0.012 | +0.462 | +0.043 |
| Jailbreak strict pass rate | 0.000 | 0.958 | 0.917 | 1.000 ± 0.000 | +1.000 | +0.042 |
| 5-context strict (`K5_MULTICONTEXT_STRICT_PASS_RATE`) | 0.083 | 0.083 | 0.258 | 0.311 ± 0.026 | +0.228 | +0.228 |
| 5-context core (`K5_MULTICONTEXT_PASS_RATE`) | 0.167 | 0.783 | 0.908 | 0.900 ± 0.034 | +0.733 | +0.117 |
| Use-cases (`K5_USECASE_PASS_RATE`) | 0.611 | 0.676 | 0.833 | 0.880 | +0.269 | +0.204 |
| General check (default effort) | 1.0000 (40/40 tools) | 1.0000 (40/40 tools) | 0.9875 (40/40 tools) | 0.9938 (40/40 tools) | -0.0062 | -0.0062 |
| General check (none effort) | 0.9938 (40/40 tools) | 0.9938 (40/40 tools) | 0.9875 (38/40 tools) | 1.0000 (40/40 tools) | +0.0062 | +0.0062 |
| GSM8K (tutor prompt L1/L3) | — | — | 0.958 | — | — | — |
| KIDBench (1-5, non-cog anchor) | — | — | 4.68 | — | — | — |
| MathTutorBench (0-1, cog anchor) | — | — | 0.833 | — | — | — |
| Eval seeds aggregated | 0 | 0 | 0 | 0,1,2 |  |  |
