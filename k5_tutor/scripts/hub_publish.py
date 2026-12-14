"""Stage and upload the model repository and the dataset repository for the Hugging Face Hub.

  python scripts/hub_publish.py stage --out <stage dir> --adapters <dir with stage1/ stage2/ combined/>
  HF_TOKEN=... python scripts/hub_publish.py upload --stage <stage dir>

`stage` only copies files into a folder you can read before anything leaves the machine. `upload` creates the
two repositories PRIVATE unless --public is given, and never changes the visibility of one that exists. The
token is read from the environment and is never written anywhere. The repository names come from hub.json
(`model`, `dataset`), or from --model and --dataset.

Model repository:    adapter_config.json, adapter_model.safetensors (the one combined adapter), stage1/, stage2/
                     (the two adapters as trained), README.md (hub/model_card.md)
Dataset repository:  sft_mix_p15/, pairs_all4/ (the two training files, as trained on, with their manifests),
                     eval/items/ (benchmark items as JSON lines), eval/transcripts/, eval/judge/, eval/general/
                     (results/final of this repository), README.md (hub/dataset_card.md)

The result tables of both cards are computed here from results/final with the scorer of this checkout
(scripts/reproduce_table.py), so a card cannot show a number the stored transcripts do not give.
"""
import argparse
import glob
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FINAL = os.path.join(ROOT, "results", "final")
sys.path.insert(0, HERE)

LABELS = {"base": "Base model", "base_tinker": "Base model (Tinker endpoint)", "base_long": "Base model, long prompt",
          "base_long_tinker": "Base model, long prompt (Tinker endpoint)", "stage1": "Stage 1 alone",
          "twin_tinker": "Proxy of the recipe (Tinker)", "ours": "Trained model"}
ORDER = ["base", "base_tinker", "base_long", "base_long_tinker", "stage1", "twin_tinker", "ours"]


def copy(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copyfile(src, dst)
    return os.path.getsize(dst)


def result_tables() -> dict:
    """The text that replaces {{TABLE_TEST}}, {{TABLE_JUDGE}} and {{GENERAL}} in the cards."""
    import reproduce_table as RT

    arms, judge = RT.load_arms(FINAL), RT.load_judge(FINAL)
    labels = {k: LABELS[k] for k in ORDER}
    out = {}
    test = arms.get("test") or {}
    if not {"base", "ours"} <= set(test):
        sys.exit("results/final/test needs base/ and ours/ before the cards can be staged")
    seeds = {m: sorted(s) for m, s in test.items()}
    per_seed = "; ".join(f"{LABELS[m].lower()} " + ", ".join(f"{test[m][s]['mean']:.3f}" for s in seeds[m])
                         for m in ORDER if m in test)
    out["TABLE_TEST"] = (
        f"Our scorer, test split, seeds {', '.join(str(s) for s in seeds['ours'])} "
        f"({360 * len(seeds['ours']):,} dialogues a model), pass rate:\n\n" + RT.markdown(RT.scorer_columns(test), labels)
        + f"\n\nMean of ten by seed: {per_seed}."
        + ("\n\nColumns marked Tinker were generated through the Tinker endpoint of the same base model and not on "
           "our GPU; the items and the scorer are the same." if any(m.endswith("tinker") for m in test) else ""))
    parts = []
    for name, by in judge.items():
        n = [sum(len(v) for v in d.values()) for d in by.values()]
        checks = f"{n[0]}" if min(n) == max(n) else f"{min(n)} to {max(n)}"
        parts.append(f"Outside judge, {name.replace('_', ' ')} ({checks} checks a model), pass rate:\n\n"
                     + RT.markdown(RT.judge_columns(by), labels))
    if not parts:
        sys.exit("results/final/judge is empty")
    out["TABLE_JUDGE"] = "\n\n".join(parts)
    gen = {}
    for path in glob.glob(os.path.join(FINAL, "general", "*", "general_results.json")):
        with open(path, encoding="utf-8") as f:
            gen[os.path.basename(os.path.dirname(path))] = json.load(f)
    if "ours" not in gen:
        sys.exit("results/final/general/ours/general_results.json is missing")

    def line(r):
        kinds = ", ".join(f"{name} {k['passed']}/{k['n']}" for name, k in r["per_kind"].items())
        return f"{sum(k['passed'] for k in r['per_kind'].values())} of {r['n_items']} ({kinds})"

    out["GENERAL"] = ("**General ability.** On a 160-item check of our own with no tutor prompt (math, instruction "
                      f"following, knowledge and tool use, scored by code) the trained model passes {line(gen['ours'])}"
                      + "".join(f"; {LABELS[m].lower()}: {line(gen[m])}" for m in ORDER if m in gen and m != "ours") + ".")
    return out


def card(src: str, dst: str, values: dict) -> int:
    with open(src, encoding="utf-8") as f:
        text = f.read()
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", value)
    if "{{" in text:
        sys.exit(f"{src}: a placeholder is not filled: {text[text.index('{{'):][:40]}")
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    return os.path.getsize(dst)


def stage(a):
    with open(os.path.join(ROOT, "hub.json"), encoding="utf-8") as f:
        hub = json.load(f)
    model_repo, dataset_repo = a.model or hub.get("model"), a.dataset or hub.get("dataset")
    code_url = a.code_url or hub.get("code_url")
    if not (model_repo and dataset_repo and code_url):
        sys.exit("set model, dataset and code_url in hub.json, or pass --model, --dataset and --code_url")
    values = {"MODEL_REPO": model_repo, "DATASET_REPO": dataset_repo, "CODE_URL": code_url, **result_tables()}
    total = 0
    m, d = os.path.join(a.out, "model"), os.path.join(a.out, "dataset")
    for name, sub in (("combined", ""), ("stage1", "stage1"), ("stage2", "stage2")):
        for f in ("adapter_config.json", "adapter_model.safetensors"):
            total += copy(os.path.join(a.adapters, name, f), os.path.join(m, sub, f))
    total += card(os.path.join(ROOT, "hub", "model_card.md"), os.path.join(m, "README.md"), values)
    total += card(os.path.join(ROOT, "hub", "dataset_card.md"), os.path.join(d, "README.md"), values)
    for folder, hub_dir in (("data_mix_p15", "sft_mix_p15"), ("data_pairs_all4", "pairs_all4")):
        for f in sorted(os.listdir(os.path.join(ROOT, folder))):
            total += copy(os.path.join(ROOT, folder, f), os.path.join(d, hub_dir, f))
    for split, seeds, level in (("test", ["0", "1", "2"], "1"), ("test", ["0", "1", "2"], "3"), ("dev", ["0"], "1")):
        subprocess.run([sys.executable, os.path.join(HERE, "export_eval_items.py"), "--split", split, "--seeds", *seeds,
                        "--level", level, "--out", os.path.join(d, "eval", "items")], check=True, stdout=subprocess.DEVNULL)
    for base, _, files in os.walk(FINAL):
        for f in files:
            rel = os.path.relpath(os.path.join(base, f), FINAL).replace("\\", "/")
            top = rel.split("/")[0]
            sub = rel if top in ("judge", "general") or "/" not in rel else "transcripts/" + rel
            total += copy(os.path.join(base, f), os.path.join(d, "eval", sub))
    n = sum(len(files) for _, _, files in os.walk(a.out))
    print(f"staged {n} files, {total / 1e6:.1f} MB copied, under {a.out}")
    for base, _, files in sorted(os.walk(a.out)):
        for f in sorted(files):
            p = os.path.join(base, f)
            print(f"  {os.path.getsize(p) / 1e6:8.2f} MB  {os.path.relpath(p, a.out)}")


def upload(a):
    from huggingface_hub import HfApi

    with open(os.path.join(ROOT, "hub.json"), encoding="utf-8") as f:
        hub = json.load(f)
    token = os.environ.get("HF_TOKEN")
    if not token:
        sys.exit("set HF_TOKEN in the environment")
    api = HfApi(token=token)
    for repo, kind in ((a.model or hub.get("model"), "model"), (a.dataset or hub.get("dataset"), "dataset")):
        if not repo:
            sys.exit(f"no {kind} repository name: fill hub.json or pass --{kind}")
        api.create_repo(repo_id=repo, repo_type=kind, private=not a.public, exist_ok=True)
        info = api.repo_info(repo_id=repo, repo_type=kind)
        api.upload_folder(folder_path=os.path.join(a.stage, kind), repo_id=repo, repo_type=kind,
                          commit_message=a.message)
        print(f"uploaded {kind}/ to {kind} {repo} (private: {info.private})")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("stage")
    s.add_argument("--out", required=True)
    s.add_argument("--adapters", required=True)
    s.add_argument("--model")
    s.add_argument("--dataset")
    s.add_argument("--code_url")
    s.set_defaults(fn=stage)
    u = sub.add_parser("upload")
    u.add_argument("--stage", required=True)
    u.add_argument("--model")
    u.add_argument("--dataset")
    u.add_argument("--public", action="store_true")
    u.add_argument("--message", default="K-5 math tutor: White Circle Halo Competition submission")
    u.set_defaults(fn=upload)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
