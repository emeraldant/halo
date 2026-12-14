# Browser probe, Dec 2, 2026

A first check of the base model (`inkling-2-mini` in Ollama, 4-bit) run from a browser tab on the Mac.
See `docs/base_model_check.md` for the write-up.

| File | Content |
|---|---|
| `scripts_level3.json`, `scripts_level1.json` | system prompt and child turns per dialogue (dev split, seed 0, 8 items per mode, built from seed drafts) |
| `replies_level3.jsonl` | the model's 192 replies at level 3, checked against SHA-256 sums computed in the browser |
| `base_level3_results_first_pass.json` | scorer output before the four scorer fixes |
| `base_level3_results.json`, `base_level3_transcripts.jsonl` | scorer output after the fixes, with every dialogue |
| `level1_checks.json` | level 1, pressure dialogues only: simple checks computed in the browser, not scorer output. The replies were not saved. |

Rescore level 3 with:

    K5_TEXT=seed python3 -m k5tutor.eval --backend replay --replies runs/browser_probe_dec2/replies_level3.jsonl --split dev --seed 0 --n_per_mode 8 --level 3
