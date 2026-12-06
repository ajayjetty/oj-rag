"""Writes the answer-level tables of METRICS.md from a run's scores.json, so no figure is typed by hand.

Run: python3 eval/report_answers.py runs/<run>/scores.json
"""
import json
import sys

d = json.load(open(sys.argv[1]))
systems = [s for s in ("multi", "slim", "standard", "enterprise", "baseline") if s in d]
label = {"multi": "Multi-agent (full, retired)", "slim": "Multi-agent (slim, now standard)", "standard": "Standard edition",
         "enterprise": "Enterprise edition", "baseline": "Baseline"}


def row(name, f):
    print(f"| {name} | " + " | ".join(str(f(d[s])) for s in systems) + " |")


def nof_instead(v):
    rows = [r for r in v["per_question"] if not r["absent"]]
    return f"{sum(1 for r in rows if r['said_not_on_file'] and not r['correct'])} of {len(rows)}"


def nof_extra(v):
    rows = [r for r in v["per_question"] if not r["absent"]]
    return f"{sum(1 for r in rows if r['said_not_on_file'] and r['correct'])} of {len(rows)}"


print("| Metric | " + " | ".join(label[s] for s in systems) + " |")
print("|---|" + "---|" * len(systems))
row("Correct, all questions", lambda v: f"{v['correct']} of {v['questions']}")
row("Correct, answer on file", lambda v: v["correct_answerable"])
row("Said not on file, answer absent", lambda v: v["not_on_file_when_absent"])
row("Said not on file, answer present (any mention)", lambda v: v["not_on_file_when_present"])
row("of which: not on file instead of the answer (wrong)", nof_instead)
row("of which: right answer plus a not-on-file note on a side point", nof_extra)
row("Invented numbers", lambda v: v["invented_numbers"])
row("Derived numbers", lambda v: v.get("derived_numbers", "n/a"))
row("Citation precision", lambda v: f"{round(v['citation_precision'] * 100)}%")
row("Citation recall", lambda v: f"{round(v['citation_recall'] * 100)}%")
row("Cost, all questions", lambda v: f"${v['cost_usd_total']:.2f}")
row("Cost per question", lambda v: f"${v['cost_usd_per_question']:.4f}")
row("Seconds per question", lambda v: v["seconds_per_question"])
types = sorted(d[systems[0]]["by_type"])
print("\n| Question type | " + " | ".join(label[s] for s in systems) + " |")
print("|---|" + "---|" * len(systems))
for t in types:
    row(t, lambda v, t=t: v["by_type"][t])
print("\nWrong answers: " + "; ".join(
    f"{label[s]}: " + (", ".join(r["id"] for r in d[s]["per_question"] if not r["correct"]) or "none") for s in systems) + ".")
