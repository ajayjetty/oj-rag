"""The agents and the pipeline that runs them for one question.

    router -> retrievers (search code) + table agent (SQL) + comparer -> answerer -> checker

Every agent is one Claude call with a JSON schema. Evidence ids (e1, e2, ...) are given by code; the
answerer can only cite ids it was given. Code never reads the meaning of words to decide what runs: the
router's typed plan decides.
"""
import json
import re
import sqlite3
import time

from . import chunk
from .ingest import ingest
from .llm import Ledger, Model
from .search import Index
from .tables import card, identifiers, load, lock, schema, unknown_identifiers

SEARCH_MODE = "hybrid+rerank"   # chosen on the tune split (METRICS.md)
K = 5                           # chunks per sub-question
K_PER_FILE = 2                  # extra chunks from each file the router names


# ------------------------------------------------------------------ corpus
class Corpus:
    """Everything read from one folder: prose units (strategy D), the search index, and the table store."""

    def __init__(self, root, max_words=100, header="full"):
        t = time.perf_counter()
        self.root = root
        self.docs = ingest(root)
        self.units = chunk.contextual(self.docs, max_words, header)
        self.index = Index(self.units)
        self.tables = [t_ for d in self.docs for t_ in d.tables]
        self.con, self.table_names = load(self.tables)
        self.con.execute("PRAGMA query_only = ON")
        self.schema = schema(self.con)
        lock(self.con)  # fix 4: SELECT only, enforced by SQLite
        self.cards = {n: card(t_, n) for t_, n in zip(self.tables, self.table_names)}
        self.build_ms = (time.perf_counter() - t) * 1000

    def catalog(self):
        """What the router sees: one line per file, and one line per table."""
        lines = []
        for d in self.docs:
            title = next((b.doc_title for b in d.blocks if b.doc_title), "")
            unread = [b.loc for b in d.blocks if b.unreadable]
            extra = f" (unreadable scanned pages: {', '.join(unread)})" if unread else ""
            lines.append(f"- {d.file} [{d.kind}] {title[:160]}{extra}")
        for n, t in zip(self.table_names, self.tables):
            lines.append(f"- table {n}: {t.file} sheet {t.sheet}, {len(t.rows)} rows, columns: {', '.join(t.columns)}")
        return "\n".join(lines)

    def file_blocks(self, file):
        for d in self.docs:
            if d.file == file:
                return d.blocks
        return []

    def tables_in(self, sql):
        """(name, Table) for each store table the query reads."""
        names = identifiers(sql)[2]
        return [(n, t) for n, t in zip(self.table_names, self.tables) if n.lower() in names]

    def run_sql(self, sql):
        bad = unknown_identifiers(self.schema, sql)
        if bad:
            # SQLite would read an unknown "name" as a text literal and return wrong data silently (fix 1).
            raise sqlite3.OperationalError("unknown quoted name(s): " + ", ".join(bad)
                                           + ". Use the SQL column names exactly as the table card lists them.")
        cur = self.con.execute(sql)
        cols = [c[0] for c in cur.description]
        return cols, [list(r) for r in cur.fetchall()]


# ------------------------------------------------------------------ schemas
ROUTER_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["sub_questions", "compare", "files"],
    "properties": {
        "sub_questions": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["text", "target"],
            "properties": {"text": {"type": "string"}, "target": {"type": "string", "enum": ["documents", "tables"]}}}},
        "compare": {"type": "array", "items": {"type": "string"},
                    "description": "Exactly two file paths to compare, or empty."},
        "files": {"type": "array", "items": {"type": "string"},
                  "description": "File paths from the catalog most likely to hold the answer."},
    },
}

SQL_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["sql", "table"],
    "properties": {"sql": {"type": "string"}, "table": {"type": "string"}},
}

COMPARE_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["added", "removed", "changed", "unchanged"],
    "properties": {k: {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["item", "detail", "evidence_ids"],
        "properties": {"item": {"type": "string"}, "detail": {"type": "string"},
                       "evidence_ids": {"type": "array", "items": {"type": "string"}}}}}
        for k in ("added", "removed", "changed", "unchanged")},
}

ANSWER_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["sentences", "not_on_file"],
    "properties": {
        "sentences": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["text", "figures", "evidence_ids"],
            "properties": {"text": {"type": "string"}, "figures": {"type": "array", "items": {"type": "string"}},
                           "evidence_ids": {"type": "array", "items": {"type": "string"}}}}},
        "not_on_file": {"type": "array", "items": {"type": "string"}},
    },
}

CHECK_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["verdicts"],
    "properties": {"verdicts": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["claim_index", "supported", "reason"],
        "properties": {"claim_index": {"type": "integer"}, "supported": {"type": "boolean"},
                       "reason": {"type": "string"}}}}},
}

# ------------------------------------------------------------------ prompts
ROUTER_SYS = """You plan how to answer a question from a company's files. You see a catalog of files and tables.
Split the question into sub-questions. Use target "tables" when the answer needs values, sums, counts or filters
from a table; "documents" otherwise. When a question needs the same fact from several files (for example every
contract), write one sub-question per file. When the question asks what changed between two versions of a
document, put the two file paths in "compare". List in "files" the catalog paths most likely to hold the answer.
Use only paths that appear in the catalog."""

SQL_SYS = """You write one read-only SQLite SELECT to answer a sub-question from the tables described.
Every source column C has three SQL columns: "C" (the typed value; NULL when the cell is blank or not a number in
a number column), "C__text" (as printed) and "C__cell" (its address). Use the column names exactly as the card
lists them, in double quotes. Always select the __text and __cell columns of
every value you return, so the answer can cite cells. For sums and counts, return the aggregate and also the
count of rows used. Quote identifiers with double quotes. Return the table you used."""

COMPARE_SYS = """You compare two versions of a document, given as numbered evidence. List items added, removed,
changed (with before and after) and, when asked about, unchanged. Each entry cites the evidence ids it comes from.
Use only what the evidence states."""

ANSWER_SYS = """You answer a question using only the numbered evidence given. Rules:
- Every figure, date, code and name in your answer is followed by the evidence id it comes from, like [e3].
- If the evidence does not hold the answer, or a value is blank, "TBD", "TBC", "-", "on request" or on an
  unreadable scanned page, say "Not on file" for that part and say what the files do show.
- You may add, count or subtract values the evidence states when the question asks for a total or count, and
  you show each value used with its citation. Never fill in a missing value, and never turn a stated value
  into a different unit or basis the evidence does not state (for example a price per case into a price per
  item).
- When sources disagree, give each with its citation; do not pick one silently.
- State units and price basis (list, net, each, per pack) as printed.
Write the answer as "sentences", in reading order. Each sentence carries the exact figures it contains (as
written in it) and the evidence ids it rests on. A list item is one sentence starting with "- ".
In "not_on_file", list each part of the question the evidence does not answer."""

CHECK_SYS = """You check an answer against its evidence. For each sentence, decide whether its cited evidence supports it.
A sentence is supported when every fact in it (figure, date, name, cell, source, sender) is stated in the evidence it
cites. A comparison, ranking, total or difference worked out from facts the evidence states is supported. Restating
the question's own terms is supported. A sentence is unsupported when it states a fact, cell, source, sender or
attribution that the evidence does not give, or gets one wrong. Give the reason for every unsupported verdict."""


def finish_answer(raw, withdrawn=()):
    """Fix 2: the answer shown is the answerer's sentences joined, leaving out any the checker withdrew.
    `claims` keeps the sentences shown, `all_sentences` every sentence the answerer wrote; withdrawn text
    stays in `withdrawn`, never in `answer`."""
    if not raw or raw.get("_refused") or raw.get("_cut_off"):
        return raw
    sents = raw["sentences"]
    withdrawn = {i for i in withdrawn if isinstance(i, int) and 0 <= i < len(sents)}  # review 13
    out, prev_item = "", False
    for i, s in enumerate(sents):
        if i in withdrawn:
            continue
        t = s["text"].strip()
        item = t.startswith("- ")
        sep = "" if not out else ("\n" if item or prev_item or out.endswith(":") else " ")
        out += sep + t
        prev_item = item
    if withdrawn:
        n = len(withdrawn)
        out += f"\n\n{n} statement{'s' if n > 1 else ''} withdrawn: the cited files do not state {'them' if n > 1 else 'it'}."
    kept = [s for i, s in enumerate(sents) if i not in withdrawn]
    return {"answer": out, "claims": kept, "all_sentences": sents,
            "withdrawn": [sents[i]["text"] for i in sorted(withdrawn) if i < len(sents)],
            "not_on_file": raw["not_on_file"]}


def _evidence_text(ev):
    return "\n\n".join(f"[{e['id']}] ({e['file']}, {e['loc']})\n{e['text']}" for e in ev)


def _norm_num(s):
    s = s.replace(",", "").replace("$", "").strip()
    try:
        return float(s)
    except ValueError:
        return None


NUM_IN_TEXT = re.compile(r"-?\$?\d[\d,]*\.?\d*")


def figure_in(fig, text):
    """Code check: a figure the model marked is supported when it appears in the cited text, either as
    written or as the same number (so "$1,250.00" matches "1,250.00" and "1250.0")."""
    if fig.lower() in text.lower():
        return True
    n = _norm_num(fig)
    if n is None:
        return False
    return any(_norm_num(m) == n for m in NUM_IN_TEXT.findall(text))


# ------------------------------------------------------------------ pipeline
CONFIGS = ("full", "slim")


def withdrawals(check):
    """Fix 3: which sentences leave the answer. Only the model checker's "not supported" verdicts count; the
    code figure check's failures stay in the trace as notes (it cannot tell "14,590.00 USD" from 14,590.00,
    or a date written another way, so it must not delete)."""
    return {x["claim_index"] for x in check["model_unsupported"]}


def ask(corpus, question, model=None, dry_run=False, config="full"):
    """config "full": router, retrievers, table agent, comparer, answerer, checker.
    config "slim": router, retrievers, table agent, answerer (no comparer, no checker)."""
    if config not in CONFIGS:
        raise ValueError(f"config must be one of {CONFIGS}")
    model = model or Model(dry_run=dry_run)
    ledger = Ledger()
    t0 = time.perf_counter()
    trace = {"question": question, "config": config}

    # 1. Router
    plan = model.call("router", ROUTER_SYS, f"Catalog:\n{corpus.catalog()}\n\nQuestion: {question}",
                      ROUTER_SCHEMA, "low", ledger)
    if plan is None:  # dry run: plan as if one document sub-question and one table sub-question
        plan = {"sub_questions": [{"text": question, "target": "documents"}, {"text": question, "target": "tables"}],
                "compare": [], "files": []}
    trace["plan"] = plan

    evidence, seen = [], set()

    def add_unit(u):
        key = u.uid.split("|parent=")[-1]
        if key in seen:
            return
        seen.add(key)
        a = u.addrs[0]
        evidence.append({"id": f"e{len(evidence) + 1}", "file": u.file, "loc": a[1] if u.kind == "prose" else f"table card {a[4]}",
                         "text": u.read_text, "addrs": u.addrs})

    # 2. Retrievers: one search per document sub-question, plus the best chunks of each named file.
    for sq in plan.get("sub_questions", []):
        if sq["target"] == "documents":
            for u in corpus.index.search(sq["text"], SEARCH_MODE, K):
                if u.kind == "prose":
                    add_unit(u)
    for f in plan.get("files", []):
        sub = [u for u in corpus.units if u.file == f and u.kind == "prose"]
        if sub:
            for u in Index(sub).search(question, SEARCH_MODE, K_PER_FILE):
                add_unit(u)

    # 3. Table agent: one SQL per table sub-question; one retry with the error.
    trace["sql"] = []
    for sq in plan.get("sub_questions", []):
        if sq["target"] != "tables" or not corpus.cards:
            continue
        cards = "\n\n".join(corpus.cards.values())
        user = f"Tables:\n{cards}\n\nSub-question: {sq['text']}"
        out = model.call("table", SQL_SYS, user, SQL_SCHEMA, "low", ledger)
        if out is None or out.get("_refused") or out.get("_cut_off"):
            continue
        for attempt in (1, 2):
            try:
                cols, rows = corpus.run_sql(out["sql"])
                used = corpus.tables_in(out["sql"])
                # Fix 4 A: the result carries its tables' title rows and notes (e.g. "Net = Sales + Returns").
                context = [{"table": n, "file": t.file, "sheet": t.sheet, "title": t.title_rows,
                            "notes": [x["text"] for x in t.notes]} for n, t in used]
                text = json.dumps({"sql": out["sql"], "tables": context, "columns": cols, "rows": rows}, default=str)
                files = sorted({t.file for _, t in used}) or ["unknown table"]
                evidence.append({"id": f"e{len(evidence) + 1}", "file": files[0],
                                 "loc": f"query on {', '.join(n for n, _ in used) or out['table']}", "text": text,
                                 "addrs": [(t.file, f"query on {n}", 0, "", t.sheet) for n, t in used]})
                trace["sql"].append({"sql": out["sql"], "rows": len(rows), "attempt": attempt})
                break
            except sqlite3.Error as err:
                trace["sql"].append({"sql": out["sql"], "error": str(err), "attempt": attempt})
                if attempt == 2:
                    break
                out = model.call("table", SQL_SYS, user + f"\n\nYour SQL failed: {err}\nSQL was: {out['sql']}",
                                 SQL_SCHEMA, "low", ledger)
                if out is None or out.get("_refused") or out.get("_cut_off"):
                    break

    # 4. Comparison: both files whole, as evidence, in both configurations (fix 4 C); the comparer model call
    #    runs in full only.
    comparison = None
    files = plan.get("compare", [])
    if len(files) == 2:
        comp_ev = []
        for f in files:
            for b in corpus.file_blocks(f):
                e = {"id": f"e{len(evidence) + 1}", "file": f, "loc": b.loc, "text": b.text,
                     "addrs": [chunk._addr(b)]}
                evidence.append(e)
                comp_ev.append(e)
    if config == "full" and len(files) == 2:
        comparison = model.call("comparer", COMPARE_SYS,
                                f"Question: {question}\n\nEvidence:\n{_evidence_text(comp_ev)}",
                                COMPARE_SCHEMA, "medium", ledger)
    trace["comparison"] = comparison

    # 5. Answerer
    user = f"Question: {question}\n\nEvidence:\n{_evidence_text(evidence)}"
    if comparison and not comparison.get("_refused"):
        user += "\n\nComparison already made from this evidence:\n" + json.dumps(comparison)
    raw = model.call("answerer", ANSWER_SYS, user, ANSWER_SCHEMA, "medium", ledger)
    ans = raw

    # 6. Checker (full only): code check on every marked figure (notes), then the model check on each sentence.
    check = {"figure_failures": [], "model_unsupported": []}
    if raw and not raw.get("_refused") and not raw.get("_cut_off"):
        ans = {"claims": raw["sentences"]}
        by_id = {e["id"]: e for e in evidence}
        for i, c in enumerate(ans["claims"]):
            cited = " ".join(by_id[x]["text"] for x in c["evidence_ids"] if x in by_id)
            for fig in c["figures"]:
                if not figure_in(fig, cited):
                    check["figure_failures"].append({"claim_index": i, "figure": fig})
        if config == "full" and ans["claims"]:
            claims = "\n".join(f"{i}. {c['text']} (cites {', '.join(c['evidence_ids'])})" for i, c in enumerate(ans["claims"]))
            v = model.call("checker", CHECK_SYS, f"Claims:\n{claims}\n\nEvidence:\n{_evidence_text(evidence)}",
                           CHECK_SCHEMA, "low", ledger)
            if v and not v.get("_refused") and not v.get("_cut_off"):
                check["model_unsupported"] = [x for x in v["verdicts"] if not x["supported"]]
        ans = finish_answer(raw, withdrawals(check))
    elif dry_run and config == "full":
        # Dry run: count the checker prompt too, at the size the answer's evidence implies.
        model.call("checker", CHECK_SYS, f"Claims:\n(about 400 characters)\n\nEvidence:\n{_evidence_text(evidence)}",
                   CHECK_SCHEMA, "low", ledger)

    trace["check"] = check
    return {"question": question, "answer": ans, "evidence": [{k: v for k, v in e.items() if k != "addrs"} | {"addrs": [list(a) for a in e["addrs"]]} for e in evidence],
            "trace": trace, "ledger": ledger.calls, "totals": ledger.totals(),
            "ms": round((time.perf_counter() - t0) * 1000, 1)}


# ------------------------------------------------------------------ baseline
BASELINE_SYS = ANSWER_SYS


class BaselineCorpus:
    """Plain single-agent RAG: fixed 512-word chunks over everything (tables flattened to text), top 5 by vector."""

    def __init__(self, root):
        self.docs = ingest(root)
        self.units = chunk.baseline(self.docs)
        self.index = Index(self.units)


def ask_baseline(bc, question, model=None, dry_run=False):
    model = model or Model(dry_run=dry_run)
    ledger = Ledger()
    t0 = time.perf_counter()
    evidence = []
    for u in bc.index.search(question, "vector", 5):
        a = u.addrs[0]
        evidence.append({"id": f"e{len(evidence) + 1}", "file": u.file, "loc": a[1], "text": u.read_text,
                         "addrs": [list(x) for x in u.addrs]})
    ans = finish_answer(model.call("answerer", BASELINE_SYS, f"Question: {question}\n\nEvidence:\n{_evidence_text(evidence)}",
                                   ANSWER_SCHEMA, "medium", ledger))
    return {"question": question, "answer": ans, "evidence": evidence, "ledger": ledger.calls,
            "totals": ledger.totals(), "ms": round((time.perf_counter() - t0) * 1000, 1)}
