"""Every figure the documents quote, computed from the stored run files. tests/test_docs.py checks that each
document states these figures exactly as computed here, so a document cannot drift from its results.

Run: python3 eval/doc_figures.py   (prints them)
"""
import collections
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = os.path.join(HERE, "..", "runs")


def _scores(run, scorer):
    with open(os.path.join(RUNS, run, f"scores-{scorer}.json" if scorer != "v1" else "scores.json")) as f:
        return json.load(f)


def _records(run, system):
    with open(os.path.join(RUNS, run, f"{system}.jsonl")) as f:
        return [json.loads(l) for l in f if l.strip()]


def _agent_costs(run, system):
    by = collections.defaultdict(float)
    recs = _records(run, system)
    for r in recs:
        for c in r["ledger"]:
            by[c["agent"]] += c["cost_usd"]
    return {k: v / len(recs) for k, v in by.items()}


def money(x, places=4):
    return f"${x:.{places}f}"


def figures():
    f = {}
    # Answer results (correct of total), failures first in the documents.
    s = _scores("fresh-1", "v2")
    f["fresh1_multi"] = f"{s['multi']['correct']} of {s['multi']['questions']}"
    f["fresh1_baseline"] = f"{s['baseline']['correct']} of {s['baseline']['questions']}"
    s = _scores("fresh-2", "v3")
    for k in ("slim", "multi", "baseline"):
        f[f"fresh2_{k}"] = f"{s[k]['correct']} of {s[k]['questions']}"
        f[f"fresh2_{k}_cost_q"] = money(s[k]["cost_usd_per_question"])
        f[f"fresh2_{k}_sec_q"] = f"{s[k]['seconds_per_question']:.1f} s"
    f["fresh2_total_cost"] = money(sum(s[k]["cost_usd_total"] for k in s), 2)
    s = _scores("answers-4", "v3")
    for k in ("multi", "slim"):
        f[f"dev4_{k}"] = f"{s[k]['correct']} of {s[k]['questions']}"
        f[f"dev4_{k}_cost_q"] = money(s[k]["cost_usd_per_question"])
    s = _scores("editions-1", "v3")
    f["ent_dev"] = f"{s['enterprise']['correct']} of {s['enterprise']['questions']}"
    f["ent_dev_cost_q"] = money(s["enterprise"]["cost_usd_per_question"])
    f["ent_dev_sec_q"] = f"{s['enterprise']['seconds_per_question']:.1f} s"
    s = _scores("answers-1", "v2")
    f["dev1_multi"] = f"{s['multi']['correct']} of {s['multi']['questions']}"
    f["dev1_baseline"] = f"{s['baseline']['correct']} of {s['baseline']['questions']}"
    s = _scores("answers-3", "v2")
    f["dev3_multi"] = f"{s['multi']['correct']} of {s['multi']['questions']}"
    # Cost per agent call type (slim path on the development questions, fix 4 run).
    ac = _agent_costs("answers-4", "slim")
    for k in ("router", "table", "answerer"):
        f[f"agent_{k}_q"] = money(ac.get(k, 0.0))
    f["agent_review_q"] = money(_agent_costs("editions-1", "enterprise").get("checker", 0.0)
                                + _agent_costs("editions-1", "enterprise").get("review", 0.0))
    # Scaling (free measurement).
    with open(os.path.join(RUNS, "scaling-2026-12-07", "results.jsonl")) as fh:
        sc = {r["copies"]: r for r in map(json.loads, fh)}
    for k in (1, 10, 20):
        r = sc[k]
        f[f"scale{k}_files"] = f"{r['files']} files"
        f[f"scale{k}_build"] = f"{r['build_ms_no_store'] / 1000:.1f} s"
        f[f"scale{k}_search"] = f"{r['search_ms_per_query']} ms"
        f[f"scale{k}_mem"] = f"{r['peak_memory_mb']:.0f} MB"
        f[f"scale{k}_update"] = f"{r['build_ms_store_one_change'] / 1000:.1f} s"
        f[f"scale{k}_bigrows"] = f"{r['big_table_rows']:,} rows"
        f[f"scale{k}_bigsum"] = f"{r['big_table_sum_ms']} ms"
    with open(os.path.join(RUNS, "scaling-2026-12-07", "prompts.jsonl")) as fh:
        pr = {r["copies"]: r for r in map(json.loads, fh)}
    for k in (1, 10, 20):
        f[f"prompt{k}_router"] = f"{pr[k]['router_input_tokens_est']:,}"
        f[f"prompt{k}_table"] = f"{pr[k]['table_input_tokens_est']:,}"
    return f


# Which figures each document must state (exactly as formatted above).
REQUIRED = {
    "docs/EVALUATION.md": ["fresh1_multi", "fresh1_baseline", "fresh2_slim", "fresh2_multi", "fresh2_baseline",
                           "dev4_slim", "dev4_multi", "ent_dev", "dev1_multi", "dev1_baseline", "dev3_multi"],
    "docs/COST.md": ["fresh2_slim_cost_q", "fresh2_multi_cost_q", "fresh2_baseline_cost_q", "dev4_slim_cost_q",
                     "ent_dev_cost_q", "agent_router_q", "agent_table_q", "agent_answerer_q", "agent_review_q",
                     "fresh2_slim_sec_q", "ent_dev_sec_q"],
    "docs/SCALING.md": ["scale1_build", "scale10_build", "scale20_build", "scale1_search", "scale20_search",
                        "scale1_mem", "scale10_mem", "scale20_mem", "scale20_update", "scale20_bigrows",
                        "scale20_bigsum", "prompt1_router", "prompt20_router", "prompt1_table", "prompt20_table"],
}

if __name__ == "__main__":
    for k, v in figures().items():
        print(f"{k}: {v}")
