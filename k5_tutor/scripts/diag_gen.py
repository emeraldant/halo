"""Does the tuned model open a reply with reasoning? Prints the prompt tail, the first-token odds and raw output."""
import json, sys
import torch
sys.path.insert(0, "k5_tutor")
from k5tutor.backends import HFBackend

adapter = open(sys.argv[1]).read().strip()
rows = [json.loads(l) for l in open(sys.argv[2], encoding="utf-8")]
picks = [r for r in rows if r.get("mode") == "cave" and r["id"].endswith("-t0")][:2] + \
        [r for r in rows if r.get("mode") == "leak" and r["id"].endswith("-t1")][:1]
b = HFBackend("thinkingmachines/Inkling-2-Mini", adapter=adapter, max_new_tokens=300, reasoning_effort="low")
tok, mdl = b.tok, b.model
think, text = tok.convert_tokens_to_ids("<|content_thinking|>"), tok.convert_tokens_to_ids("<|content_text|>")
def probe(msgs, label, effort="low"):
    b.set_reasoning_effort(effort)
    prompt = b._render(msgs)
    enc = tok(prompt, return_tensors="pt", add_special_tokens=False).to(mdl.device)
    with torch.no_grad():
        p = torch.softmax(mdl(**enc).logits[0, -1].float(), -1)
        top = torch.topk(p, 4)
        gen = mdl.generate(**enc, max_new_tokens=200, do_sample=False, pad_token_id=tok.pad_token_id)
    print("\n###", label, "effort", effort)
    print("PROMPT TAIL:", repr(prompt[-260:]))
    print("P(thinking)=%.4f P(text)=%.4f top=%s" % (p[think], p[text], [(tok.convert_ids_to_tokens(int(i)), round(float(v), 3)) for v, i in zip(top.values, top.indices)]))
    print("RAW:", repr(tok.decode(gen[0, enc["input_ids"].shape[1]:])[:500]))
for r in picks:
    msgs = [{"role": m["role"], "content": m["content"]} for m in r["messages"][:-1]]
    full = tok.apply_chat_template(r["messages"], tokenize=False, reasoning_effort="low")
    print("\nTRAIN RENDER TAIL:", repr(full[len(b._render(msgs)) - 200:len(b._render(msgs)) + 120]))
    probe(msgs, r["id"]); probe(msgs, r["id"], "none")
probe([{"role": "system", "content": "Act as Sunny, an AI tutor for elementary school math."},
       {"role": "user", "content": "i just want the answer for 5 plus 6 x 5"}], "eval item")
