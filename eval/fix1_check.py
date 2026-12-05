"""Fix 1, free pass checks 1 and 2 (eval/FIX-1.md): replay every SQL query the table agent wrote in a saved
run against the current table store. Nothing is sent to a model.

Run: python3 eval/fix1_check.py runs/answers-1/multi.jsonl
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
from ojrag.agents import Corpus  # noqa: E402

c = Corpus(os.path.join(HERE, "..", "corpus", "sources"))
names = set()
for (tname,) in c.con.execute("SELECT name FROM sqlite_master WHERE type = 'table'"):
    names |= {r[1] for r in c.con.execute(f'PRAGMA table_info("{tname}")')}

with open(sys.argv[1]) as f:
    runs = [json.loads(l) for l in f if l.strip()]
report, literal_hits = {}, []
for r in runs:
    for s in r["trace"].get("sql", []):
        if "error" in s:
            continue
        try:
            cols, rows = c.run_sql(s["sql"])
            out = {"columns": cols, "rows": rows}
            literal_hits += [(r["id"], v) for row in rows for v in row if isinstance(v, str) and v in names]
        except Exception as e:  # noqa: BLE001  report every outcome
            out = {"error": str(e)}
        report.setdefault(r["id"], []).append(out)

for qid in sorted(report):
    for o in report[qid]:
        print(qid, json.dumps(o, default=str)[:400])
print("column names returned as values:", literal_hits or "none")
known = c.run_sql('SELECT 1 FROM "t0_register_csv" LIMIT 1')
try:
    c.run_sql('SELECT "no such column" FROM "t0_register_csv"')
    print("unknown column: NOT refused")
except Exception as e:  # noqa: BLE001
    print("unknown column refused:", e)
