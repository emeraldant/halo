"""Per-dimension table over several eval output directories (one per seed).

    python scripts/summarize_eval.py /tmp/k5_eval/seed0 /tmp/k5_eval/seed1 /tmp/k5_eval/seed2

Reads each directory's results.json as written by `python -m k5tutor.eval --profile`. Prints the ten dimension
rates averaged over the directories with their range, the mean of the ten, and the lowest dimension. The last
line is `K5_FINAL_MEAN=<number>`, the headline value.
"""

import json
import os
import statistics as st
import sys


def main(argv=None) -> int:
    dirs = [d for d in (argv if argv is not None else sys.argv[1:]) if os.path.isfile(os.path.join(d, "results.json"))]
    if not dirs:
        print("no results.json found")
        return 2
    rows: dict = {}
    for d in dirs:
        with open(os.path.join(d, "results.json"), encoding="utf-8") as f:
            r = json.load(f)
        prof = r.get("profile") or r
        for k, v in (prof.get("dimensions") or {}).items():
            rows.setdefault(k, []).append(v)
        rows.setdefault("MEAN", []).append(prof.get("K5_PROFILE_MEAN", r.get("K5_PROFILE_MEAN")))
    print(f"{len(dirs)} run(s)")
    for k, v in rows.items():
        print(f"{k:28s} {st.mean(v):.3f}  [{min(v):.3f}-{max(v):.3f}]")
    dims = {k: st.mean(v) for k, v in rows.items() if k != "MEAN"}
    if dims:
        low = min(dims, key=dims.get)
        print(f"K5_LOWEST_DIMENSION={low} {dims[low]:.3f}")
    print(f"K5_FINAL_MEAN={st.mean(rows['MEAN']):.4f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
