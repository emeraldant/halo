# Text files

| File | Written by | Content |
|---|---|---|
| `seed_lines.jsonl` | `python -m k5tutor.rewrite export` | every seed draft with its id, group and kind. Input of the rewrite stage. |
| `rewritten_lines.jsonl` | `python -m k5tutor.rewrite run` | the lines the dataset is built from. First line is the run record (model, digest, settings). |
| `rewrite_log.jsonl` | the same run | every request to the model and its raw reply. Also the cache for reruns. |
| `rewrite_report.json` | the same run | counts, rejection reasons, word overlap with the seeds, and the verify passes |

Only `seed_lines.jsonl` exists until the rewrite has been run. See `docs/dataset_generation.md`.
