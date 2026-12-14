"""Which tokens does last-assistant-only train on a row whose last turn has reasoning? Prints the trained text."""
import inspect, json, sys
import yaml
from transformers import AutoTokenizer
import halo.data.completion_spans as cs

cfg = yaml.safe_load(open(sys.argv[1]))
tok = AutoTokenizer.from_pretrained(cfg["model_name_or_path"], trust_remote_code=True)
rows = [json.loads(l) for l in open(sys.argv[2], encoding="utf-8")]
row = next(r for r in rows if r["messages"][-1].get("reasoning_content"))
text = tok.apply_chat_template(row["messages"], tokenize=False, reasoning_effort=row.get("reasoning_effort"))
ids = tok(text, add_special_tokens=False)["input_ids"]
tpl = cfg.get("response_prompt_template") or "<|message_model|>"
rids = cs.tokenize_response_template(tpl, tok)
eos = cs.resolve_eos_token_ids(tok)
print("marker", repr(tpl), "eos", tok.convert_ids_to_tokens(sorted(eos)))
print(inspect.signature(cs.resolve_completion_spans))
for name, pol in (("PADDED", cs.PADDED_SPAN_POLICY), ("SELF", cs.SELF_DISTILL_SPAN_POLICY)):
    print(name, pol)
if len(sys.argv) > 3:
    sys.path.insert(0, "k5_tutor/patches"); import think_spans; think_spans.apply()
bounds = cs.SpanBounds(turn_opener=cs.find_turn_opener(tok, rids, eos))
for pname in [n for n in dir(cs) if n.endswith("SPAN_POLICY")]:
    starts, ends = cs.resolve_completion_spans(ids, rids, eos, train_on_last_assistant_only=True, span_bounds=bounds, **getattr(cs, pname))
    print(pname, "n spans", len(starts))
    for s, e in list(zip(starts, ends))[-3:]:
        print("   SPAN:", repr(tok.decode(ids[s:e + 1])[:200]), "...", repr(tok.decode(ids[s:e + 1])[-200:]))
