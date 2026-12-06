"""Diagnosis of the fresh run (free, no model call). Re-scores the saved multi-agent answers with scorer v2
under two counterfactuals, to measure what the checker's withdrawals cost:

  as_run         the answers as shown (official result)
  no_withdrawal  every sentence the answerer wrote, nothing withdrawn (what the user would have seen before fix 2)
  model_only     only the model checker's withdrawals applied; the code figure check's withdrawals undone

This is diagnosis only. The fresh set is spent: no fix is tuned or scored on it.

Run: python3 eval/fresh_diagnosis.py runs/fresh-1
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import answers  # noqa: E402


def shown(sents, removed):
    """How the fix 2 code showed an answer: the sentences joined, leaving out removed ones (historical)."""
    return {"answer": " ".join(s["text"].strip() for i, s in enumerate(sents) if i not in removed),
            "claims": [s for i, s in enumerate(sents) if i not in removed]}

run = sys.argv[1]
qs = {q["id"]: q for q in answers.load_questions("all", path=os.path.join(HERE, "fresh", "questions.jsonl"))}
with open(os.path.join(run, "multi.jsonl")) as f:
    res = [json.loads(l) for l in f if l.strip()]

out = {}
for mode in ("as_run", "no_withdrawal", "model_only"):
    rows = []
    for r in res:
        a = r["answer"]
        sents = (a or {}).get("all_sentences", (a or {}).get("claims", []))
        if mode == "as_run":
            view = a
        elif mode == "no_withdrawal":
            view = shown(sents, set())
        else:
            view = shown(sents, {x["claim_index"] for x in r["trace"]["check"]["model_unsupported"]})
        s = answers.score_one(qs[r["id"]], {**r, "answer": view}, v2=True)
        rows.append(s)
    out[mode] = {"correct": sum(x["correct"] for x in rows), "of": len(rows),
                 "invented": sum(len(x["invented"]) for x in rows), "derived": sum(len(x["derived"]) for x in rows),
                 "wrong": [x["id"] for x in rows if not x["correct"]],
                 "by_type": {t: f"{sum(x['correct'] for x in rows if x['type'] == t)} of {sum(1 for x in rows if x['type'] == t)}"
                             for t in sorted({x["type"] for x in rows})}}

fails = {}
for r in res:
    for f in r["trace"]["check"]["figure_failures"]:
        fails.setdefault(r["id"], []).append(f["figure"])
out["code_check_failures"] = fails
print(json.dumps(out, indent=1))
