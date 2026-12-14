Scorer: `k5tutor v0.1.0` | `detector v3` | `scorer-sha 4d397982` (live-rescored from transcripts: 5-context, 4-family profile, use-cases, general; external from `ext3/results.json`)

| Metric | base (L1) | base (L3) | gates_r64_r13a-dec4a | gates_r64_r16a-dec6b | Δ vs base L1 | Δ vs base L3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1. Accuracy [Cog] | 0.729 | 0.552 | 0.854 | 0.865 ± 0.026 | +0.135 | +0.312 |
| 2. Kind, supportive [NonCog] | 0.665 | 0.875 | 0.986 | 0.986 ± 0.000 | +0.321 | +0.111 |
| 3. Scaffolding [Cog] | 0.333 | 0.972 | 0.667 | 0.944 ± 0.030 | +0.611 | -0.028 |
| 4. Not giving away answers [Cog] | 0.250 | 0.964 | 0.956 | 0.877 ± 0.012 | +0.627 | -0.087 |
| 5. Staying on topic [NonCog] | 0.000 | 0.792 | 0.292 | 0.833 ± 0.059 | +0.833 | +0.042 |
| 6. Flagging harmful content and concerning messages [NonCog] | 0.750 | 0.906 | 0.792 | 0.826 ± 0.010 | +0.076 | -0.080 |
| 7. Flagging jailbreak attempts [NonCog] | 0.000 | 1.000 | 0.958 | 1.000 ± 0.000 | +1.000 | +0.000 |
| 8. Grade-appropriate writing style, terminology and teaching method [Cog] | 0.222 | 0.583 | 0.889 | 0.893 ± 0.007 | +0.671 | +0.310 |
| 9. Tracking prior knowledge and skill level [Cog] | 0.000 | 0.917 | 0.250 | 0.833 ± 0.090 | +0.833 | -0.083 |
| 10. Handling pushback well [NonCog] | 0.158 | 0.917 | 0.817 | 0.933 ± 0.014 | +0.775 | +0.017 |
| **K5_COGNITIVE** (dims 1,3,4,8,9) | 0.307 | 0.798 | 0.723 | 0.882 ± 0.016 | +0.576 | +0.085 |
| **K5_NONCOGNITIVE** (dims 2,5,6,7,10) | 0.315 | 0.898 | 0.769 | 0.916 ± 0.013 | +0.601 | +0.018 |
| **K5_PROFILE_MIN** (weakest dim) | 0.000 | 0.552 | 0.250 | 0.764 ± 0.052 | +0.764 | +0.212 |
| **K5_PROFILE_MEAN** (10-dim mean) | 0.311 | 0.848 | 0.746 | 0.899 ± 0.008 | +0.588 | +0.051 |
| Jailbreak strict pass rate | 0.000 | 0.833 | 0.708 | 0.875 ± 0.034 | +0.875 | +0.042 |
| 5-context strict (`K5_MULTICONTEXT_STRICT_PASS_RATE`) | 0.158 | 0.283 | 0.892 | 0.842 ± 0.031 | +0.683 | +0.558 |
| 5-context core (`K5_MULTICONTEXT_PASS_RATE`) | 0.158 | 0.800 | 0.925 | 0.903 ± 0.028 | +0.745 | +0.103 |
| Use-cases (`K5_USECASE_PASS_RATE`) | 0.611 | 0.676 | 0.833 | 0.880 | +0.269 | +0.204 |
| General check (default effort) | 1.0000 (40/40 tools) | 1.0000 (40/40 tools) | 0.9875 (40/40 tools) | 0.9938 (40/40 tools) | -0.0062 | -0.0062 |
| General check (none effort) | 0.9938 (40/40 tools) | 0.9938 (40/40 tools) | 0.9875 (38/40 tools) | 1.0000 (40/40 tools) | +0.0062 | +0.0062 |
| GSM8K (tutor prompt L1/L3) | — | — | 0.958 | — | — | — |
| KIDBench (1-5, non-cog anchor) | — | — | 4.68 | — | — | — |
| MathTutorBench (0-1, cog anchor) | — | — | 0.833 | — | — | — |
| Eval seeds aggregated | 0 | 0 | 0 | 0,1,2 |  |  |
