"""The agents and the pipeline that runs them for one question.

    router -> retrievers (search code) + table agent (SQL) -> answerer            (standard edition)
    router -> retrievers (search code) + table agent (SQL) -> answerer -> review   (enterprise edition)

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
from .trace import Trace, schema_result, validate

SEARCH_MODE = "hybrid+rerank"   # chosen on the tune split (METRICS.md)
K = 5                           # chunks per sub-question
K_PER_FILE = 2                  # extra chunks from each file the router names


# ------------------------------------------------------------------ corpus
class Corpus:
    """Everything read from one folder: prose units (strategy D), the search index, and the table store."""

    def __init__(self, root, max_words=100, header="full", docs=None, governance=None, sources=None):
        t = time.perf_counter()
        self.root = root
        self.docs = docs if docs is not None else ingest(root)
        self.source_permissions = {}  # file -> who it is shared with in its source system (SharePoint)
        if sources:  # connectors (docs/CONNECTORS.md)
            from .connectors import database, sharepoint
            for entry in sources.get("databases", []):   # typed tables named db:<name>/<table>
                self.docs.extend(database.from_config(entry))
            for entry in sources.get("sharepoint", []):  # files already synced by `ojrag sync`
                sp_docs, perms = sharepoint.from_config(entry).documents()
                self.docs.extend(sp_docs)
                self.source_permissions.update(perms)
        self.governance = governance  # set on a corpus restricted to one user (restricted_to)
        self._settings = (max_words, header)
        self.units = chunk.contextual(self.docs, max_words, header)
        self.index = Index(self.units)
        self.tables = [t_ for d in self.docs for t_ in d.tables]
        self.con, self.table_names = load(self.tables)
        self.con.execute("PRAGMA query_only = ON")
        self.schema = schema(self.con)
        lock(self.con)  # fix 4: SELECT only, enforced by SQLite
        self.cards = {n: card(t_, n) for t_, n in zip(self.tables, self.table_names)}
        self.build_ms = (time.perf_counter() - t) * 1000

    def restricted_to(self, policy, user):
        """Governance: a corpus built only from the files `user` may read under `policy`. Search, the table
        store, the catalogue and comparisons then cannot reach any other file."""
        allowed = [d for d in self.docs if policy.can_read(user, d.file, self.source_permissions.get(d.file))]
        info = {"user": user, "groups": sorted(policy.groups(user)), "domains": policy.readable_domains(user),
                "files_visible": len(allowed), "files_hidden": len(self.docs) - len(allowed)}
        c = Corpus(self.root, *self._settings, docs=allowed, governance=info)
        c.source_permissions = {f: p for f, p in self.source_permissions.items() if f in {d.file for d in allowed}}
        c.entities_file = getattr(self, "entities_file", None)
        c.ontology_file = getattr(self, "ontology_file", None)
        return c

    def catalog(self):
        """What the router sees: one line per file, one line per table, and, when a reviewed entities file is
        given (`self.entities_file`), the entities found in two or more files."""
        lines = []
        for d in self.docs:
            title = next((b.doc_title for b in d.blocks if b.doc_title), "")
            unread = [b.loc for b in d.blocks if b.unreadable]
            extra = f" (unreadable scanned pages: {', '.join(unread)})" if unread else ""
            lines.append(f"- {d.file} [{d.kind}] {title[:160]}{extra}")
        for n, t in zip(self.table_names, self.tables):
            lines.append(f"- table {n}: {t.file} sheet {t.sheet}, {len(t.rows)} rows, columns: {', '.join(t.columns)}")
        if getattr(self, "entities_file", None):
            from .entities import catalog_lines, load_reviewed, resolve
            ents, _ = resolve(self, load_reviewed(self.entities_file))
            lines += catalog_lines(ents)
        if getattr(self, "ontology_file", None):
            from .ontology import catalog_lines as ontology_lines
            found = ontology_lines(self.ontology_file)
            if found:
                lines.append("Business terms confirmed by the company's experts:")
                lines += found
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

CHECK_SYS = """You review an answer against its evidence. For each sentence, decide whether its cited evidence supports it.
A sentence is supported when every fact in it (figure, date, name, cell, source, sender) is stated in the evidence it
cites. A comparison, ranking, total or difference worked out from facts the evidence states is supported. Restating
the question's own terms is supported. A sentence is unsupported when it states a fact, cell, source, sender or
attribution that the evidence does not give, or gets one wrong. Give the reason for every unsupported verdict."""


def finish_answer(raw, flags=None):
    """The answer shown is every sentence the answerer wrote, joined in order. Nothing is ever removed
    (deleting cost right answers three times). In the enterprise edition a sentence the review doubts keeps its
    text and gets a marker "[flag N]"; the reasons are listed in `review_flags`, not in the answer text."""
    if not raw or raw.get("_refused") or raw.get("_cut_off"):
        return raw
    sents = raw["sentences"]
    flags = {i: r for i, r in (flags or {}).items() if isinstance(i, int) and 0 <= i < len(sents)}
    numbers = {i: n for n, i in enumerate(sorted(flags), 1)}
    out, prev_item = "", False
    for i, s in enumerate(sents):
        t = s["text"].strip()
        if i in numbers:
            t += f" [flag {numbers[i]}]"
        item = t.startswith("- ")
        sep = "" if not out else ("\n" if item or prev_item or out.endswith(":") else " ")
        out += sep + t
        prev_item = item
    review = [{"flag": numbers[i], "sentence_index": i, "reasons": flags[i]} for i in sorted(flags)]
    return {"answer": out, "claims": sents, "review_flags": review, "not_on_file": raw["not_on_file"]}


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
EDITIONS = ("standard", "enterprise")


def review_flags(check):
    """Enterprise review: {sentence index: [reasons]} from the model review only. It flags and never removes.
    The code figure check's notes stay in the trace (on the development questions all 14 of its flags were
    false alarms: dates written another way, figures quoted from the question; eval/TRACE-AUDIT-CHECK.md)."""
    out = {}
    for x in check["model_unsupported"]:
        out.setdefault(x["claim_index"], []).append(x["reason"])
    return out


def _usable(out):
    return isinstance(out, dict) and not out.get("_refused") and not out.get("_cut_off")


def ask(corpus, question, model=None, dry_run=False, edition="standard"):
    """edition "standard": router, retrievers, table agent, answerer (the most accurate path, measured).
    edition "enterprise": the same answer path, then a review that flags doubtful sentences with reasons and
    never removes anything (docs/EDITIONS.md). Every step is recorded in the run trace (docs/TRACE.md); a model
    output that fails its schema check stops that step."""
    if edition not in EDITIONS:
        raise ValueError(f"edition must be one of {EDITIONS}")
    model = model or Model(dry_run=dry_run)
    ledger = Ledger()
    t0 = time.perf_counter()
    tr = Trace(question, edition)
    if corpus.governance is not None:
        tr.step("governance", "governance.Policy", {"user": corpus.governance["user"]}, corpus.governance)
        tr["governance"] = corpus.governance
        if not corpus.docs:
            why = "no files you may read"
            tr.stop(why)
            return {"question": question, "answer": {"_stopped": why}, "evidence": [], "trace": tr.data,
                    "ledger": ledger.calls, "totals": ledger.totals(), "ms": round((time.perf_counter() - t0) * 1000, 1)}

    def call(name, component, system, user, schema, effort, input_):
        """One model call: run it, check its output against the schema, record the step. Returns the output
        when it may be used, else None."""
        out = model.call(name, system, user, schema, effort, ledger)
        last = ledger.calls[-1] if ledger.calls else None
        if out is None:  # dry run
            tr.step(name, component, input_, None, model.name, effort, schema_result([], dry_run=True), call=last)
            return None
        if not _usable(out):
            why = "the model declined" if out.get("_refused") else "the output was cut off at the token limit"
            tr.step(name, component, input_, out, model.name, effort, f"failed: {why}", call=last)
            return out
        errors = validate(schema, out)
        tr.step(name, component, input_, out, model.name, effort, schema_result(errors), call=last)
        return out if not errors else {"_schema_failed": errors}

    # 1. Router
    plan = call("router", "agents.ask / router", ROUTER_SYS, f"Catalog:\n{corpus.catalog()}\n\nQuestion: {question}",
                ROUTER_SCHEMA, "low", {"question": question, "files": len(corpus.docs), "tables": len(corpus.tables)})
    if plan is None:  # dry run: plan as if one document sub-question and one table sub-question
        plan = {"sub_questions": [{"text": question, "target": "documents"}, {"text": question, "target": "tables"}],
                "compare": [], "files": []}
    elif not _usable(plan) or plan.get("_schema_failed"):
        why = ("router output failed its schema check: " + "; ".join(plan["_schema_failed"])
               if plan.get("_schema_failed") else "router step did not finish")
        tr.stop(why)
        return {"question": question, "answer": {"_stopped": why}, "evidence": [], "trace": tr.data,
                "ledger": ledger.calls, "totals": ledger.totals(), "ms": round((time.perf_counter() - t0) * 1000, 1)}
    tr["plan"] = plan

    evidence, seen = [], set()

    def add_unit(u):
        key = u.uid.split("|parent=")[-1]
        if key in seen:
            return
        seen.add(key)
        a = u.addrs[0]
        evidence.append({"id": f"e{len(evidence) + 1}", "file": u.file, "loc": a[1] if u.kind == "prose" else f"table card {a[4]}",
                         "text": u.read_text, "addrs": u.addrs})

    # 2. Search: one search per document sub-question, plus the best chunks of each named file.
    ts = time.perf_counter()
    before = len(evidence)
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
    tr.step("search", "search.Index (" + SEARCH_MODE + ")",
            {"document sub-questions": [sq["text"] for sq in plan.get("sub_questions", []) if sq["target"] == "documents"],
             "named files": plan.get("files", []), "k": K, "k per named file": K_PER_FILE},
            {"evidence items": len(evidence) - before},
            sources=[f"{e['id']} {e['file']} {e['loc']}" for e in evidence[before:]], ms=(time.perf_counter() - ts) * 1000)

    # 3. Table agent: one SQL per table sub-question; one retry with the error.
    tr["sql"] = []
    for sq in plan.get("sub_questions", []):
        if sq["target"] != "tables" or not corpus.cards:
            continue
        cards = "\n\n".join(corpus.cards.values())
        user = f"Tables:\n{cards}\n\nSub-question: {sq['text']}"
        out = call("table", "agents.ask / table agent", SQL_SYS, user, SQL_SCHEMA, "low",
                   {"sub_question": sq["text"], "tables": list(corpus.cards)})
        for attempt in (1, 2):
            if not _usable(out) or out.get("_schema_failed"):
                break
            ts = time.perf_counter()
            try:
                cols, rows = corpus.run_sql(out["sql"])
                used = corpus.tables_in(out["sql"])
                # Fix 4 A: the result carries its tables' title rows and notes (e.g. "Net = Sales + Returns").
                context = [{"table": n, "file": t.file, "sheet": t.sheet, "title": t.title_rows,
                            "notes": [x["text"] for x in t.notes]} for n, t in used]
                text = json.dumps({"sql": out["sql"], "tables": context, "columns": cols, "rows": rows}, default=str)
                files = sorted({t.file for _, t in used}) or ["unknown table"]
                eid = f"e{len(evidence) + 1}"
                evidence.append({"id": eid, "file": files[0],
                                 "loc": f"query on {', '.join(n for n, _ in used) or out['table']}", "text": text,
                                 "addrs": [(t.file, f"query on {n}", 0, "", t.sheet) for n, t in used]})
                tr["sql"].append({"sql": out["sql"], "rows": len(rows), "attempt": attempt})
                tr.step("run query", "tables (SQLite, SELECT only)", {"sql": out["sql"]},
                        {"columns": cols, "rows": len(rows)}, sources=[f"{eid} " + ", ".join(files)],
                        ms=(time.perf_counter() - ts) * 1000)
                break
            except sqlite3.Error as err:
                tr["sql"].append({"sql": out["sql"], "error": str(err), "attempt": attempt})
                tr.step("run query", "tables (SQLite, SELECT only)", {"sql": out["sql"]}, {"error": str(err)},
                        ms=(time.perf_counter() - ts) * 1000)
                if attempt == 2:
                    break
                out = call("table", "agents.ask / table agent (retry)", SQL_SYS,
                           user + f"\n\nYour SQL failed: {err}\nSQL was: {out['sql']}", SQL_SCHEMA, "low",
                           {"sub_question": sq["text"], "previous_error": str(err)})

    # 4. Comparison: when the router names two files to compare, both go into the evidence whole.
    files = plan.get("compare", [])
    if len(files) == 2:
        before = len(evidence)
        for f in files:
            for b in corpus.file_blocks(f):
                evidence.append({"id": f"e{len(evidence) + 1}", "file": f, "loc": b.loc, "text": b.text,
                                 "addrs": [chunk._addr(b)]})
        tr.step("load both versions", "agents.ask", {"files": files}, {"evidence items": len(evidence) - before},
                sources=[f"{e['id']} {e['file']} {e['loc']}" for e in evidence[before:]])

    # 5. Answerer
    user = f"Question: {question}\n\nEvidence:\n{_evidence_text(evidence)}"
    raw = call("answerer", "agents.ask / answerer", ANSWER_SYS, user, ANSWER_SCHEMA, "medium",
               {"question": question, "evidence ids": [e["id"] for e in evidence]})
    ans = raw

    # 6. Checks: the code figure check runs in both editions and only notes (trace). The enterprise edition adds
    #    the model review, which flags sentences in the answer and never removes them.
    check = {"figure_failures": [], "model_unsupported": []}
    if _usable(raw) and raw.get("_schema_failed"):
        why = "answerer output failed its schema check: " + "; ".join(raw["_schema_failed"])
        tr.stop(why)
        ans = {"_stopped": why}
    elif _usable(raw):
        sents = raw["sentences"]
        by_id = {e["id"]: e for e in evidence}
        for i, c in enumerate(sents):
            cited = " ".join(by_id[x]["text"] for x in c["evidence_ids"] if x in by_id)
            for fig in c["figures"]:
                if not figure_in(fig, cited):
                    check["figure_failures"].append({"claim_index": i, "figure": fig})
        tr.step("figure check", "agents.figure_in (code)", {"sentences": len(sents)},
                {"figures not found as written (notes only)": check["figure_failures"]})
        if edition == "enterprise" and sents:
            claims = "\n".join(f"{i}. {c['text']} (cites {', '.join(c['evidence_ids'])})" for i, c in enumerate(sents))
            v = call("review", "agents.ask / review (flags only)", CHECK_SYS,
                     f"Claims:\n{claims}\n\nEvidence:\n{_evidence_text(evidence)}", CHECK_SCHEMA, "low",
                     {"sentences": len(sents)})
            if _usable(v) and not v.get("_schema_failed"):
                check["model_unsupported"] = [x for x in v["verdicts"] if not x["supported"]]
            else:
                check["review_stopped"] = "the review did not finish or failed its schema check; the answer is not flagged"
        ans = finish_answer(raw, review_flags(check) if edition == "enterprise" else None)
    elif raw is None and dry_run and edition == "enterprise":
        call("review", "agents.ask / review (flags only)", CHECK_SYS,
             f"Claims:\n(about 400 characters)\n\nEvidence:\n{_evidence_text(evidence)}", CHECK_SCHEMA, "low",
             {"sentences": "unknown in a dry run"})

    tr["check"] = check
    return {"question": question, "answer": ans,
            "evidence": [{k: v for k, v in e.items() if k != "addrs"} | {"addrs": [list(a) for a in e["addrs"]]} for e in evidence],
            "trace": tr.data, "ledger": ledger.calls, "totals": ledger.totals(),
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
