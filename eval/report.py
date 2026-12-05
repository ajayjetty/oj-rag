"""Writes the measured tables of METRICS.md from a run's results.json, so no figure is typed by hand.

Run: python3 eval/report.py runs/<run>/results.json > runs/<run>/tables.md
"""
import json
import sys

r = json.load(open(sys.argv[1]))
pct = lambda x: f"{round(x * 100)}%"

print(f"Ingest: {r['files']} files, {r['blocks']} prose blocks, {r['tables']} tables, {r['ingest_ms']} ms.")
print("Pages with no text layer, stored as unreadable: " + "; ".join(r["unreadable_pages"]) + ".")
q = r["questions"]
print(f"Questions: tune {q['tune']} ({q['tune_with_evidence']} with evidence), test {q['test']} ({q['test_with_evidence']} with evidence).\n")

print("### Tuning sweep (tune split, hybrid + rerank)\n")
print("| Setting | Units | Words per unit | Recall@5 | All evidence @5 | Precision@5 | Words read @5 |")
print("|---|---|---|---|---|---|---|")
for n, s in r["sweep"].items():
    mark = " (chosen)" if n in r["chosen"].values() else ""
    print(f"| {n}{mark} | {s['units']} | {s['words_per_unit']} | {pct(s['recall@5'])} | {pct(s['all_found@5'])} | {pct(s['precision@5'])} | {s['words_read@5']} |")

print("\n### Search mode on the tune split (chosen setting per strategy)\n")
print("| Strategy, search | Recall@3 | Recall@5 | All evidence @5 |")
print("|---|---|---|---|")
for n, s in r["tune_modes"].items():
    print(f"| {n.replace(' | ', ', ')} | {pct(s['recall@3'])} | {pct(s['recall@5'])} | {pct(s['all_found@5'])} |")

print("\n### Held-out test split\n")
print("| Strategy, search | Recall@3 | Recall@5 | Recall@10 | All evidence @5 | Precision@5 | Words read @5 | ms per query | Index build ms |")
print("|---|---|---|---|---|---|---|---|---|")
for n, s in r["test"].items():
    print(f"| {n.replace(' | ', ', ')} | {pct(s['recall@3'])} | {pct(s['recall@5'])} | {pct(s['recall@10'])} | {pct(s['all_found@5'])} | {pct(s['precision@5'])} | {s['words_read@5']} | {s['ms_per_query']} | {s['index_build_ms']} |")

print("\n### Test split by question type (recall@5, hybrid + rerank; baseline is vector only)\n")
types = sorted({t for d in r["test_by_type"].values() for t in d})
print("| Strategy | " + " | ".join(f"{t} (n={next(iter(r['test_by_type'].values()))[t]['n']})" for t in types) + " |")
print("|---|" + "---|" * len(types))
for fam, d in r["test_by_type"].items():
    print(f"| {fam} | " + " | ".join(pct(d[t]["recall@5"]) for t in types) + " |")
