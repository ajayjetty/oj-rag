"""Answer-level run: the multi-agent system and the single-agent baseline answer the questions; code scores them.

Run (paid, needs the model extra and a key):
    python3 eval/answers.py run   --system standard   --split test --out runs/<date>-answers
    python3 eval/answers.py run   --system enterprise --split test --out runs/<date>-answers
    python3 eval/answers.py run   --system baseline --split test --out runs/<date>-answers
    python3 eval/answers.py score --out runs/<date>-answers
Free cost estimate (sends nothing):
    python3 eval/answers.py estimate --split test

Scoring rules (code, no model judge):
  correct        every key value appears in the answer: numbers equal after removing $ and commas (money to the
                 cent, other numbers exactly); text values as a case-insensitive substring. On absent questions,
                 correct means the answer says "not on file".
  not on file    on absent questions, share that say "not on file".
  invented       numbers in the answer that appear nowhere in the evidence the system was given, the question or
                 the key (citation ids like e3 and four-digit years are ignored).
  citations      precision: share of cited evidence items whose address matches a key evidence item (same rules as
                 the retrieval run); recall: share of key evidence items matched by at least one cited item.
Limits: numbers written as words ("nine cents") are not parsed; a correct answer phrased without the key's figure
counts as wrong.
"""
import argparse
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
from retrieval import matches  # noqa: E402  same address rules as the retrieval run

CORPUS = os.path.join(HERE, "..", "corpus", "sources")
NUM = re.compile(r"(?<![A-Za-z0-9])-?\$?\d[\d,]*(?:\.\d+)?")
CITE = re.compile(r"\[e\d+\]")


QUESTIONS = os.path.join(HERE, "questions.jsonl")


def load_questions(split, ids=None, path=QUESTIONS):
    with open(path) as f:
        qs = [json.loads(l) for l in f if l.strip()]
    qs = [q for q in qs if split == "all" or q["split"] == split]
    if ids:
        qs = [q for q in qs if q["id"] in ids]
    return qs


def nums(text):
    out = []
    for m in NUM.findall(CITE.sub(" ", text)):
        s = m.replace("$", "").replace(",", "")
        try:
            out.append(float(s))
        except ValueError:
            pass
    return out


MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]


def date_forms(iso):
    """A key date matches when written as 2026-11-30, 30 November 2026 or November 30, 2026."""
    y, m, d = iso.split("-")
    mon = MONTHS[int(m) - 1]
    return [iso, f"{int(d)} {mon} {y}", f"{mon} {int(d)}, {y}"]


def answer_text(res):
    a = res.get("answer") or {}
    return a.get("answer", "") if isinstance(a, dict) else ""


# ---- scorer v2 (eval/FIX-2.md): number words, days of the month, list numbers, derived figures
UNITS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen "
                                    "fourteen fifteen sixteen seventeen eighteen nineteen".split())}
TENS = {w: 10 * (i + 2) for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split())}
SCALES = {"hundred": 100, "thousand": 1000, "million": 1000000}
WORD_TOKEN = re.compile(r"[a-z]+")
MONTH_RE = "|".join(MONTHS)


PUNCT_WORD_TOKEN = re.compile(r"[a-z]+|[,.;:()]")


def word_numbers(text, stop_at_punct=False):
    """(value, is_money) for each run of number words. "nine cents" -> 0.09, "twenty-four dollars" -> 24.
    v3 (stop_at_punct): punctuation ends a run, so "one, two or three" is three numbers, not one sum."""
    pattern = PUNCT_WORD_TOKEN if stop_at_punct else WORD_TOKEN
    toks = pattern.findall(text.lower().replace("-", " "))
    out, cur, total, active = [], 0, 0, False
    for i, t in enumerate(toks + [""]):
        if t in UNITS:
            cur += UNITS[t]; active = True
        elif t in TENS:
            cur += TENS[t]; active = True
        elif t in SCALES and active:
            if SCALES[t] == 100:
                cur *= 100
            else:
                total += cur * SCALES[t]; cur = 0
        elif t == "and" and active:
            continue
        else:
            if active:
                v = total + cur
                if t == "cents":
                    out.append((v / 100, True))
                elif t in ("dollars", "dollar"):
                    out.append((float(v), True))
                else:
                    out.append((float(v), False))
            cur, total, active = 0, 0, False
    return out


def digit_numbers(text):
    """(value, start, end) for numbers written with digits, citation ids removed."""
    clean = CITE.sub(lambda m: " " * len(m.group()), text)
    out = []
    for m in NUM.finditer(clean):
        try:
            out.append((float(m.group().replace("$", "").replace(",", "")), m.start(), m.end()))
        except ValueError:
            pass
    return out


def is_day_or_list(text, start, end):
    after, before = text[end:end + 12], text[max(0, start - 12):start]
    if re.match(r"\s+(" + MONTH_RE + r")\b", after) or re.search(r"\b(" + MONTH_RE + r")\s+$", before):
        return True
    line_start = text.rfind("\n", 0, start) + 1
    return text[line_start:start].strip() in ("", "-") and text[end:end + 1] in (".", ")")


def derived(x, pool):
    """True when x equals a+b, a-b, a*b or a/b for two numbers a, b in pool (to 4 decimals)."""
    keys = {round(v, 4) for v in pool}
    for a in pool:
        for cand in (x - a, a - x, x + a):
            if round(cand, 4) in keys:
                return True
        if a and round(x / a, 4) in keys:
            return True
        if x and round(a / x, 4) in keys:
            return True
    return False


# The line the retired fix 2/3 code appended; only answers saved by those runs contain it (historical records).
WITHDRAWN_LINE = re.compile(r"\s*\d+ statements? withdrawn: the cited files do not state (it|them)\.\s*$")


def score_one(q, res, v2=False, v3=False):
    """v1: the original rules. v2: eval/FIX-2.md. v3 (eval/FIX-4.md): v2 plus a stricter "derived" class, the
    system's withdrawal line not scored, unknown citation ids counted as misses, number words split at
    punctuation, and text key values matched as whole words."""
    v2 = v2 or v3
    text = answer_text(res)
    if v3:
        text = WITHDRAWN_LINE.sub("", text)
    low = text.lower()
    says_nof = "not on file" in low
    found = nums(text)
    if v2:
        found = found + [v for v, _ in word_numbers(text, stop_at_punct=v3)]
    if q["absent"]:
        correct = says_nof
    else:
        ok = True
        for v in q["values"]:
            if isinstance(v["value"], (int, float)):
                tol = 1e-6 if v2 else 0.005  # v2: exact; v1's 0.005 let 0.09 match a key value of 0.085
                ok &= any(abs(n - v["value"]) < tol for n in found)
            elif v.get("unit") == "date":
                ok &= any(f.lower() in low for f in date_forms(v["value"]))
            elif v3:
                ok &= re.search(r"(?<![a-z0-9])" + re.escape(str(v["value"]).lower()) + r"(?![a-z0-9])", low) is not None
            else:
                ok &= str(v["value"]).lower() in low
        correct = ok
    ev_text = " ".join(e["text"] for e in res.get("evidence", []))
    allowed = set(nums(ev_text)) | set(nums(q["question"])) | {float(v["value"]) for v in q["values"] if isinstance(v["value"], (int, float))}
    if v2:
        allowed |= {v for v, money in word_numbers(ev_text) if money}
    derived_nums = []
    if not v2:
        invented = [n for n in found if n not in allowed and not (1900 <= n <= 2100 and n == int(n))]
    else:
        cands = [v for v, s, e in digit_numbers(text) if not is_day_or_list(text, s, e)]
        cands += [v for v, money in word_numbers(text, stop_at_punct=v3) if money]
        flagged = [n for n in cands if n not in allowed and not (1900 <= n <= 2100 and n == int(n))]
        if v3:
            # Derived only when both operands appear in the answer itself: the answer shows its working.
            pool = sorted({v for v, _, _ in digit_numbers(text)} | {v for v, m in word_numbers(text, True) if m})
        else:
            pool = sorted(allowed)
        derived_nums = [n for n in flagged if derived(n, pool)]
        invented = [n for n in flagged if not derived(n, pool)]
    cited_ids = set(re.findall(r"\[(e\d+)\]", text))
    a = res.get("answer") or {}
    for c in a.get("claims", []) if isinstance(a, dict) else []:
        cited_ids |= set(c.get("evidence_ids", []))
    by_id = {e["id"]: e for e in res.get("evidence", [])}
    cited = [by_id[i] for i in cited_ids if i in by_id]

    def hit(e, ev):
        if e.get("addrs"):
            return any(matches(tuple(ad), ev) for ad in e["addrs"])
        return e["file"] == ev["file"]  # SQL result: the table's file

    denom = len(cited_ids) if v3 else len(cited)  # v3: a cited id that does not exist is a miss
    prec = (sum(1 for e in cited if any(hit(e, ev) for ev in q["evidence"])) / denom) if denom and q["evidence"] else None
    rec = (sum(1 for ev in q["evidence"] if any(hit(e, ev) for e in cited)) / len(q["evidence"])) if q["evidence"] else None
    return {"id": q["id"], "type": q["type"], "absent": q["absent"], "correct": correct, "said_not_on_file": says_nof,
            "invented": invented, "derived": derived_nums, "cite_precision": prec, "cite_recall": rec,
            "cost_usd": res.get("totals", {}).get("cost_usd"), "ms": res.get("ms"),
            "input_tokens": res.get("totals", {}).get("input_tokens"),
            "output_tokens": res.get("totals", {}).get("output_tokens")}


def cmd_run(args):
    from ojrag.agents import BaselineCorpus, Corpus, ask, ask_baseline
    from ojrag.llm import Model
    os.makedirs(args.out, exist_ok=True)
    path = os.path.join(args.out, f"{args.system}.jsonl")
    done = set()
    if os.path.exists(path):
        good = []
        with open(path) as f:
            for l in f:
                try:
                    good.append(json.loads(l))
                except json.JSONDecodeError:
                    pass  # a half-written last line from a stopped run is dropped and asked again (review 15)
        with open(path, "w") as f:
            for r in good:
                f.write(json.dumps(r, default=str) + "\n")
        done = {r["id"] for r in good}
    model = Model(args.model)
    corpus = BaselineCorpus(args.corpus) if args.system == "baseline" else Corpus(args.corpus)
    if args.system != "baseline":
        corpus.entities_file = args.entities      # docs/ENTITIES.md (None: not used)
        corpus.ontology_file = args.ontology      # docs/ONTOLOGY.md (None: not used)
    for q in load_questions(args.split, args.ids, path=args.questions):
        if q["id"] in done:
            continue
        if args.system == "baseline":
            res = ask_baseline(corpus, q["question"], model)
        else:
            res = ask(corpus, q["question"], model, edition=args.system)
        res["id"] = q["id"]
        with open(path, "a") as f:
            f.write(json.dumps(res, default=str) + "\n")
        print(q["id"], res["totals"], flush=True)
        time.sleep(args.pause)


def cmd_score(args):
    out = {}
    # "multi" and "slim" are the labels of runs made before the editions (historical records only).
    for system in ("multi", "slim", "standard", "enterprise", "baseline"):
        path = os.path.join(args.out, f"{system}.jsonl")
        if not os.path.exists(path):
            continue
        res = {json.loads(l)["id"]: json.loads(l) for l in open(path) if l.strip()}
        qs = [q for q in load_questions("all", path=args.questions) if q["id"] in res]
        rows = [score_one(q, res[q["id"]], v2=args.scorer == "v2", v3=args.scorer == "v3") for q in qs]
        present = [r for r in rows if not r["absent"]]
        absent = [r for r in rows if r["absent"]]
        cp = [r["cite_precision"] for r in rows if r["cite_precision"] is not None]
        cr = [r["cite_recall"] for r in rows if r["cite_recall"] is not None]
        out[system] = {
            "questions": len(rows),
            "correct": sum(r["correct"] for r in rows),
            "correct_answerable": f"{sum(r['correct'] for r in present)} of {len(present)}",
            "not_on_file_when_absent": f"{sum(r['said_not_on_file'] for r in absent)} of {len(absent)}",
            "not_on_file_when_present": f"{sum(r['said_not_on_file'] for r in present)} of {len(present)}",
            "invented_numbers": sum(len(r["invented"]) for r in rows),
            "derived_numbers": sum(len(r["derived"]) for r in rows),
            "citation_precision": round(sum(cp) / len(cp), 3) if cp else None,
            "citation_recall": round(sum(cr) / len(cr), 3) if cr else None,
            "cost_usd_total": round(sum(r["cost_usd"] or 0 for r in rows), 4),
            "cost_usd_per_question": round(sum(r["cost_usd"] or 0 for r in rows) / max(1, len(rows)), 5),
            "seconds_per_question": round(sum(r["ms"] or 0 for r in rows) / max(1, len(rows)) / 1000, 2),
            "by_type": {t: f"{sum(r['correct'] for r in rows if r['type'] == t)} of {sum(1 for r in rows if r['type'] == t)}"
                        for t in sorted({r["type"] for r in rows})},
            "per_question": rows,
        }
    name = {"v1": "scores.json", "v2": "scores-v2.json", "v3": "scores-v3.json"}[args.scorer]
    with open(os.path.join(args.out, name), "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps({s: {k: v for k, v in d.items() if k != "per_question"} for s, d in out.items()}, indent=1))


# Output tokens per call are not knowable before a run (thinking is billed as output). These are planning
# assumptions, stated in the estimate, not measurements.
ASSUMED_OUTPUT = {"router": 1500, "table": 1500, "answerer": 4000, "review": 2000}


def cmd_estimate(args):
    from ojrag.agents import BaselineCorpus, Corpus, ask, ask_baseline
    from ojrag.llm import PRICES, Model
    qs = load_questions(args.split, args.ids, path=args.questions)
    m = Model(args.model, dry_run=True)
    pin, pout = PRICES[args.model]
    report = {}
    for system in ("standard", "enterprise", "baseline"):
        corpus = BaselineCorpus(args.corpus) if system == "baseline" else Corpus(args.corpus)
        tin = tout = calls = 0
        for q in qs:
            if system == "baseline":
                res = ask_baseline(corpus, q["question"], m, dry_run=True)
            else:
                res = ask(corpus, q["question"], m, dry_run=True, edition=system)
            for c in res["ledger"]:
                tin += c["input_tokens"]
                tout += ASSUMED_OUTPUT[c["agent"]]
                calls += 1
        report[system] = {"questions": len(qs), "calls": calls, "input_tokens_est": tin, "output_tokens_assumed": tout,
                          "cost_usd_est": round(tin * pin / 1e6 + tout * pout / 1e6, 2)}
    report["model"] = args.model
    report["method"] = ("input tokens = prompt characters / 4 from a dry run of the real prompts; output tokens assumed "
                        f"per call {ASSUMED_OUTPUT}; prices USD per million tokens {PRICES[args.model]}")
    print(json.dumps(report, indent=1))


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("run", "estimate"):
        s = sub.add_parser(name)
        s.add_argument("--split", default="test", choices=["test", "tune", "all"])
        s.add_argument("--ids", nargs="*")
        s.add_argument("--model", default=os.environ.get("OJRAG_MODEL", "claude-opus-5-5"))
        s.add_argument("--questions", default=QUESTIONS)
        s.add_argument("--corpus", default=CORPUS)
        if name == "run":
            s.add_argument("--system", required=True, choices=["standard", "enterprise", "baseline"],
                           help="standard or enterprise edition (docs/EDITIONS.md); baseline: plain single-agent RAG")
            s.add_argument("--out", required=True)
            s.add_argument("--pause", type=float, default=1.0, help="seconds between questions (keeps load low)")
            s.add_argument("--entities", default=None, help="reviewed entities file to show the router")
            s.add_argument("--ontology", default=None, help="reviewed ontology file to show the router")
    s = sub.add_parser("score")
    s.add_argument("--out", required=True)
    s.add_argument("--scorer", default="v1", choices=["v1", "v2", "v3"])
    s.add_argument("--questions", default=QUESTIONS)
    a = p.parse_args()
    {"run": cmd_run, "score": cmd_score, "estimate": cmd_estimate}[a.cmd](a)


if __name__ == "__main__":
    main()
