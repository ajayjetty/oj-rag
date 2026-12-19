"""Free retrieval run: recall@k for every chunking strategy and search mode, against eval/questions.jsonl.

Run: python3 eval/retrieval.py <out_dir>
Writes <out_dir>/results.json (every number in METRICS.md comes from it) and <out_dir>/per_question.jsonl.

Address match rules (how fine a hit must be):
  - PDF: same file and an overlapping page ("p1", "p1-p2").
  - Excel: same file and same sheet when the key names one ("Stock!D6" needs sheet Stock: the Stock table
    card, or the Notes sheet block for "Notes!A2").
  - Word: same file and same section heading when the key names one ("3. Insurance"); "all sections" is file level.
  - CSV, email, contract text: same file (these files are short, or are tables found by their card).
Questions with no key evidence (asked about something not in the corpus at all) have nothing to recall and
are left out of recall; they are scored later on the answer ("not on file").
"""
import json
import re
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from ojrag import chunk
from ojrag.ingest import ingest
from ojrag.search import Index

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
KS = (3, 5, 10)
MODES = ("bm25", "vector", "hybrid", "hybrid+rerank")


def pages(loc):
    """ "p2" -> {2}, "p1-p2" -> {1, 2}; anything else -> None (file level). Review 11: strict pattern."""
    m = re.fullmatch(r"p(\d+)(?:-p(\d+))?", loc)
    if not m:
        return None
    a = int(m.group(1))
    return set(range(a, int(m.group(2)) + 1)) if m.group(2) else {a}


def matches(addr, ev):
    file, loc, page, heading, sheet = addr
    if file != ev["file"]:
        return False
    eloc = ev["loc"]
    if file.endswith(".pdf"):
        p = pages(eloc)
        return p is None or page in p
    if file.endswith(".xlsx") and "!" in eloc:
        return sheet == eloc.split("!")[0]
    if file.endswith(".docx") and eloc != "all sections":
        want = eloc.split(",")[0].strip()
        return heading == want
    return True


def recall(units, evidence):
    found = [any(matches(a, ev) for u in units for a in u.addrs) for ev in evidence]
    return sum(found) / len(found), all(found)


def strategies(docs, grid):
    """Every candidate setting per strategy. `grid` False gives only the chosen settings."""
    s = {}
    for size in (128, 256, 512):
        for ov in (0.0, 0.15):
            s[f"A fixed size={size} overlap={int(ov*100)}%"] = ("A", lambda size=size, ov=ov: chunk.fixed(docs, size, ov))
    for mw in (100, 200, 400):
        for pre in (False, True):
            s[f"B structure max={mw} heading_prefix={'yes' if pre else 'no'}"] = ("B", lambda mw=mw, pre=pre: chunk.structure(docs, mw, pre))
    for ch in ("line", 25):
        s[f"C parent-child child={ch}"] = ("C", lambda ch=ch: chunk.parent_child(docs, ch))
    for mw in (100, 200, 400):
        for tpl in ("full", "title"):
            s[f"D contextual max={mw} header={tpl}"] = ("D", lambda mw=mw, tpl=tpl: chunk.contextual(docs, mw, tpl))
    return s


def run_one(units, qs, mode, ks=KS):
    idx_t = time.perf_counter()
    idx = Index(units)
    build_ms = (time.perf_counter() - idx_t) * 1000
    per = []
    for q in qs:
        if not q["evidence"]:
            continue
        t = time.perf_counter()
        top = idx.search(q["question"], mode, max(ks))
        ms = (time.perf_counter() - t) * 1000
        row = {"id": q["id"], "type": q["type"], "ms": ms}
        for k in ks:
            r, full = recall(top[:k], q["evidence"])
            row[f"r@{k}"], row[f"full@{k}"] = r, full
        row["top5"] = [u.uid for u in top[:5]]
        for k in ks:
            row[f"words@{k}"] = sum(len(u.read_text.split()) for u in top[:k])
            hits = [u for u in top[:k] if any(matches(a, ev) for a in u.addrs for ev in q["evidence"])]
            row[f"prec@{k}"] = len(hits) / max(1, len(top[:k]))
        per.append(row)
    return build_ms, per


def summarize(per, ks=KS):
    out = {"n": len(per)}
    for k in ks:
        out[f"recall@{k}"] = round(sum(p[f"r@{k}"] for p in per) / len(per), 3)
        out[f"all_found@{k}"] = round(sum(p[f"full@{k}"] for p in per) / len(per), 3)
        out[f"precision@{k}"] = round(sum(p[f"prec@{k}"] for p in per) / len(per), 3)
        out[f"words_read@{k}"] = round(sum(p[f"words@{k}"] for p in per) / len(per), 1)
    out["ms_per_query"] = round(sum(p["ms"] for p in per) / len(per), 2)
    return out


def main():
    out_dir = sys.argv[1]
    os.makedirs(out_dir, exist_ok=True)
    t0 = time.perf_counter()
    docs, _skipped = ingest(os.path.join(ROOT, "corpus", "sources"))
    ingest_ms = (time.perf_counter() - t0) * 1000
    qs = [json.loads(l) for l in open(os.path.join(ROOT, "eval", "questions.jsonl")) if l.strip()]
    tune = [q for q in qs if q["split"] == "tune"]
    test = [q for q in qs if q["split"] == "test"]
    res = {"ingest_ms": round(ingest_ms, 1), "files": len(docs),
           "blocks": sum(len(d.blocks) for d in docs), "tables": sum(len(d.tables) for d in docs),
           "unreadable_pages": [f"{b.file} {b.loc}" for d in docs for b in d.blocks if b.unreadable],
           "questions": {"tune": len(tune), "test": len(test),
                         "tune_with_evidence": sum(1 for q in tune if q["evidence"]),
                         "test_with_evidence": sum(1 for q in test if q["evidence"])},
           "sweep": {}, "chosen": {}, "test": {}, "test_by_type": {}}

    # 1. Tune: every setting, hybrid+rerank, recall@5 on the tune split. Ties go to the smaller setting
    #    (listed first), so a bigger chunk must earn its cost.
    cands = strategies(docs, True)
    built = {}
    for name, (fam, make) in cands.items():
        units = make()
        built[name] = units
        _, per = run_one(units, tune, "hybrid+rerank")
        s = summarize(per)
        s["units"] = len(units)
        s["words_per_unit"] = round(sum(len(u.read_text.split()) for u in units) / len(units), 1)
        res["sweep"][name] = s
        best = res["chosen"].get(fam)
        if best is None or s["recall@5"] > res["sweep"][best]["recall@5"]:
            res["chosen"][fam] = name

    # 1b. On the tune split, every search mode for each chosen setting (this is what picks the default mode).
    res["tune_modes"] = {}
    for fam, name in sorted(res["chosen"].items()):
        for mode in MODES:
            _, per = run_one(built[name], tune, mode)
            res["tune_modes"][f"{fam} | {mode}"] = summarize(per)

    # 2. Test: chosen setting per strategy, every search mode; plus the baseline.
    per_q = []
    for fam, name in sorted(res["chosen"].items()):
        for mode in MODES:
            build_ms, per = run_one(built[name], test, mode)
            key = f"{fam} | {mode}"
            res["test"][key] = {**summarize(per), "setting": name, "index_build_ms": round(build_ms, 1),
                                "units": len(built[name])}
            for p in per:
                per_q.append({"run": key, **p})
            if mode == "hybrid+rerank":
                by = {}
                for p in per:
                    by.setdefault(p["type"], []).append(p)
                res["test_by_type"][fam] = {t: summarize(v) for t, v in sorted(by.items())}
    base = chunk.baseline(docs)
    build_ms, per = run_one(base, test, "vector")
    res["test"]["Baseline | vector"] = {**summarize(per), "setting": "fixed 512 words, no overlap, tables as text, vector only",
                                        "index_build_ms": round(build_ms, 1), "units": len(base)}
    by = {}
    for p in per:
        by.setdefault(p["type"], []).append(p)
        per_q.append({"run": "Baseline | vector", **p})
    res["test_by_type"]["Baseline"] = {t: summarize(v) for t, v in sorted(by.items())}

    json.dump(res, open(os.path.join(out_dir, "results.json"), "w"), indent=1)
    with open(os.path.join(out_dir, "per_question.jsonl"), "w") as f:
        for p in per_q:
            f.write(json.dumps(p) + "\n")
    print(json.dumps({k: res[k] for k in ("chosen", "test")}, indent=1))


if __name__ == "__main__":
    main()
