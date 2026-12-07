"""Free: how the router's and table agent's prompts grow with corpus size (dry run, nothing sent).
Run: python3 eval/scaling_prompts.py <k> <out.jsonl>"""
import json, os, shutil, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
from ojrag.agents import Corpus, ask  # noqa: E402
from ojrag.llm import Model  # noqa: E402

k, out = int(sys.argv[1]), sys.argv[2]
with tempfile.TemporaryDirectory() as d:
    for i in range(k):
        shutil.copytree(os.path.join(HERE, "..", "corpus", "sources"), os.path.join(d, f"copy{i:03d}"))
    c = Corpus(d)
    r = ask(c, "How much is owed by Made-up Builders?", Model(dry_run=True), dry_run=True)
    rec = {"copies": k, **{f"{x['agent']}_input_tokens_est": x["input_tokens"] for x in r["ledger"]}}
with open(out, "a") as f:
    f.write(json.dumps(rec) + "\n")
print(json.dumps(rec))
