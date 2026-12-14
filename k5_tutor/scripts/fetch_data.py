"""Put the two training files where the training configs expect them, from the dataset on the Hugging Face Hub.

The files are too large for the repository (44 MB and 13 MB), so the repository holds their checksums
(`hub.json`) and the Hub holds the files. A file already in place with the right checksum is left alone.

  python k5_tutor/scripts/fetch_data.py            # dataset named in k5_tutor/hub.json
  python k5_tutor/scripts/fetch_data.py --repo <user>/<dataset>

No token is needed once the dataset is public.
"""
import argparse
import hashlib
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def main():
    hub = json.load(open(os.path.join(ROOT, "hub.json"), encoding="utf-8"))
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=os.environ.get("K5_DATA_REPO") or hub["dataset"])
    ap.add_argument("--check_only", action="store_true", help="verify the files in place, download nothing")
    a = ap.parse_args()
    bad = 0
    for spec in hub["training_files"]:
        dest = os.path.join(ROOT, spec["local"])
        if os.path.isfile(dest) and sha256(dest) == spec["sha256"]:
            print(f"ok       {spec['local']}  ({spec['rows']:,} rows)")
            continue
        if a.check_only:
            print(f"MISSING  {spec['local']}" if not os.path.isfile(dest) else f"CHANGED  {spec['local']}")
            bad += 1
            continue
        if not a.repo or a.repo.startswith("<"):
            sys.exit("no dataset repository is set: fill `dataset` in k5_tutor/hub.json or pass --repo")
        from huggingface_hub import hf_hub_download

        got = hf_hub_download(repo_id=a.repo, filename=spec["hub"], repo_type="dataset")
        if sha256(got) != spec["sha256"]:
            sys.exit(f"{spec['hub']} from {a.repo} does not match the checksum in hub.json")
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        shutil.copyfile(got, dest)
        print(f"fetched  {spec['local']}  ({spec['rows']:,} rows) from {a.repo}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
