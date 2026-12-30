"""Free checks: no model, no network. Run: python3 -m unittest discover -s tests"""
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "eval"))

from ojrag.agents import Corpus, ask, figure_in, finish_answer, review_flags  # noqa: E402
from ojrag.llm import Model  # noqa: E402
import answers  # noqa: E402

CORPUS = os.path.join(ROOT, "corpus", "sources")


class Free(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = Corpus(CORPUS)

    def test_reads_every_file(self):
        self.assertEqual(len(self.c.docs), 20)
        self.assertEqual(len(self.c.tables), 8)

    def test_scans_flagged(self):
        unread = {f"{b.file} {b.loc}" for d in self.c.docs for b in d.blocks if b.unreadable}
        self.assertEqual(unread, {"scans/5-scanned-price-list.pdf p1", "supplier-portal/6-half-scanned-price-list.pdf p2"})

    def test_merged_header_joined(self):
        cols = next(t.columns for t in self.c.tables if t.sheet == "Quote")
        self.assertIn("Price / Each (USD)", cols)

    def test_tbd_is_not_a_number(self):
        name = next(n for n, t in zip(self.c.table_names, self.c.tables) if t.sheet == "Stock")
        _, rows = self.c.run_sql(f'SELECT "Net $", "Net $__text", "Net $__cell" FROM "{name}" WHERE "Item No." = \'QH-0104\'')
        self.assertEqual(rows, [[None, "TBD", "Stock!D9"]])

    def test_sum_is_exact(self):
        name = next(n for n, t in zip(self.c.table_names, self.c.tables) if t.file.startswith("erp/"))
        _, rows = self.c.run_sql(f'SELECT ROUND(SUM("Quantity" * "Price"), 2) FROM "{name}" WHERE "Country" = \'France\'')
        self.assertEqual(rows[0][0], 1024.29)

    def test_store_is_read_only(self):
        name = self.c.table_names[0]
        with self.assertRaises(Exception):
            self.c.run_sql(f'DELETE FROM "{name}"')

    def test_unknown_column_refused(self):
        name = self.c.table_names[0]
        with self.assertRaises(Exception):
            self.c.run_sql(f'SELECT "no such column" FROM "{name}"')
        cols, _ = self.c.run_sql(f'SELECT COUNT(*) AS "n" FROM "{name}" ORDER BY "n"')
        self.assertEqual(cols, ["n"])

    def test_figure_check(self):
        self.assertTrue(figure_in("$1,250.00", "Owed 1,250.00"))
        self.assertFalse(figure_in("$20.08", "$1,204.50 per case of 60"))

    def test_review_flags_never_remove(self):
        """Editions: a doubtful sentence keeps its text and gets a marker; the reasons are listed apart."""
        check = {"figure_failures": [{"claim_index": 0, "figure": "14,590.00 USD"}],
                 "model_unsupported": [{"claim_index": 1, "supported": False, "reason": "not stated"}]}
        flags = review_flags(check)
        self.assertEqual(sorted(flags), [1])  # code figure-check notes stay in the trace, not in the answer
        raw = {"sentences": [{"text": "Paid 14,590.00 USD [e1].", "figures": ["14,590.00 USD"], "evidence_ids": ["e1"]},
                             {"text": "It was paid late [e1].", "figures": [], "evidence_ids": ["e1"]},
                             {"text": "Three invoices [e1].", "figures": [], "evidence_ids": ["e1"]}],
               "not_on_file": []}
        a = finish_answer(raw, flags)
        self.assertEqual(a["answer"], "Paid 14,590.00 USD [e1]. It was paid late [e1]. [flag 1] Three invoices [e1].")
        self.assertEqual([f["reasons"] for f in a["review_flags"]], [["not stated"]])
        plain = finish_answer(raw)
        self.assertEqual(plain["review_flags"], [])
        self.assertEqual(len(plain["claims"]), 3)

    def test_editions(self):
        for q in ("What changed in Brindlewick's price for the hex bolt M6 x 30 between October and November?",
                  "What is the price of QH-0104?"):
            std = {c["agent"] for c in ask(self.c, q, Model(dry_run=True), dry_run=True)["ledger"]}
            self.assertFalse(std & {"comparer", "checker", "review"}, std)
            ent = {c["agent"] for c in ask(self.c, q, Model(dry_run=True), dry_run=True, edition="enterprise")["ledger"]}
            self.assertIn("review", ent)
            self.assertNotIn("comparer", ent)
        with self.assertRaises(ValueError):
            ask(self.c, "x", Model(dry_run=True), dry_run=True, edition="full")

    def test_dry_run_sends_nothing(self):
        res = ask(self.c, "What is the price of QH-0104?", Model(dry_run=True), dry_run=True)
        self.assertTrue(all(call["estimated"] for call in res["ledger"]))
        self.assertGreater(len(res["evidence"]), 0)

    def test_key_answers_score_correct(self):
        """The scorer must give full marks to the key's own answers (with the key's evidence as context)."""
        for q in answers.load_questions("all"):
            res = {"answer": {"answer": q["answer"], "claims": []},
                   "evidence": [{"id": "e1", "file": "", "loc": "", "text": q["answer"], "addrs": []}]}
            s = answers.score_one(q, res)
            self.assertTrue(s["correct"], q["id"])
            self.assertEqual(s["invented"], [], q["id"])


class Fix4(unittest.TestCase):
    """Fix 4 and the code-review fixes (eval/FIX-4.md)."""

    @classmethod
    def setUpClass(cls):
        cls.c = Corpus(CORPUS)

    def test_only_select_runs(self):
        name = self.c.table_names[0]
        for sql in ("PRAGMA query_only = OFF", "CREATE TABLE x(a)", "ATTACH DATABASE ':memory:' AS o",
                    f'DELETE FROM "{name}"', f'INSERT INTO "{name}" ("_row") VALUES (1)'):
            with self.assertRaises(Exception, msg=sql):
                self.c.run_sql(sql)

    def test_column_from_other_table_refused(self):
        reg = next(n for n, t in zip(self.c.table_names, self.c.tables) if t.file == "accounts/register.csv")
        with self.assertRaises(Exception):
            self.c.run_sql(f'SELECT "Price" FROM "{reg}"')  # "Price" exists only in other tables
        with self.assertRaises(Exception):
            self.c.run_sql(f"SELECT /* it's */ \"Nope\" FROM \"{reg}\"")

    def test_bad_files_do_not_stop_the_corpus(self):
        import docx
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "corrupt.pdf"), "wb") as f:
                f.write(b"%PDF-1.4 not really a pdf")
            with open(os.path.join(d, "html.eml"), "w") as f:
                f.write("From: a@x.example\nTo: b@x.example\nSubject: s\nContent-Type: text/html; charset=utf-8\n\n"
                        "<p>Price is <b>$5.00</b></p>\n")
            with open(os.path.join(d, "cp.csv"), "wb") as f:
                f.write("Item,Price\nCaf\u00e9,2.50\nTh\u00e9,1.25\n".encode("cp1252"))
            with open(os.path.join(d, "names.csv"), "w") as f:
                f.write("Name,Email\nAnn,a@x.example\nBo,b@x.example\n")
            with open(os.path.join(d, "bom.csv"), "wb") as f:
                f.write(b"\xef\xbb\xbfItem,Price,Qty\nA,1.5,2\nB,2.5,3\n")
            doc = docx.Document()
            t = doc.add_table(rows=2, cols=3)
            for j, v in enumerate(["Item", "", ""]):
                t.cell(0, j).text = v
            for j, v in enumerate(["A", "1", "2"]):
                t.cell(1, j).text = v
            doc.save(os.path.join(d, "dup.docx"))
            c = Corpus(d)
            by = {x.file: x for x in c.docs}
            self.assertEqual(len(by), 6)
            self.assertTrue(any(b.unreadable for b in by["corrupt.pdf"].blocks))
            self.assertIn("$5.00", by["html.eml"].blocks[0].text)
            self.assertEqual([r["Item"]["text"] for r in by["cp.csv"].tables[0].rows], ["Caf\u00e9", "Th\u00e9"])
            self.assertEqual(by["names.csv"].tables, [])
            self.assertIn("Ann", by["names.csv"].blocks[0].text)
            self.assertEqual(by["bom.csv"].tables[0].columns[0], "Item")
            row = by["dup.docx"].tables[0].rows[0]
            self.assertEqual(sorted(v["text"] for k, v in row.items() if not k.startswith("_")), ["1", "2", "A"])

    def test_query_result_carries_table_notes(self):
        res = ask(self.c, "What were total net sales to France on 1 December 2009?", Model(dry_run=True), dry_run=True)
        self.assertIsNotNone(res)  # dry run makes no SQL; check the context builder directly
        name = next(n for n, t in zip(self.c.table_names, self.c.tables) if t.sheet == "By country")
        used = self.c.tables_in(f'SELECT "Country" FROM "{name}"')
        self.assertEqual([n for n, _ in used], [name])
        self.assertIn("Returns are invoices whose number starts with C. Net = Sales + Returns.",
                      [x["text"] for x in used[0][1].notes])

    def test_standard_loads_both_files_for_a_comparison(self):
        class Planner(Model):
            def __init__(self):
                super().__init__(dry_run=True)

            def call(self, agent, system, user, schema, effort, ledger, max_tokens=16000):
                super().call(agent, system, user, schema, effort, ledger, max_tokens)
                if agent == "router":
                    return {"sub_questions": [{"text": "what changed", "target": "documents"}],
                            "compare": ["supplier-portal/1-price-list-brindlewick.pdf",
                                        "supplier-portal/4-price-list-brindlewick-november.pdf"], "files": []}
                return None
        res = ask(self.c, "Which items were dropped between October and November?", Planner(), dry_run=True, edition="standard")
        locs = {(e["file"], e["loc"]) for e in res["evidence"]}
        for f in ("supplier-portal/1-price-list-brindlewick.pdf", "supplier-portal/4-price-list-brindlewick-november.pdf"):
            self.assertTrue({(f, "p1"), (f, "p2")} <= locs, f)
        self.assertNotIn("comparer", {c["agent"] for c in res["ledger"]})

    def test_scorer_v3_derived_needs_working(self):
        q = {"id": "x", "type": "excel", "absent": False, "values": [{"value": 505.3, "unit": "GBP"}],
             "evidence": [], "question": "Total?"}
        ev = [{"id": "e1", "file": "", "loc": "", "text": "1 2 3 5 10 100 25 40 60 505.30 7.95", "addrs": []}]
        shown = {"answer": {"answer": "Total 505.30 [e1]. Line: 2 x 7.95 = 15.90 [e1].", "claims": []}, "evidence": ev}
        s = answers.score_one(q, shown, v3=True)
        self.assertEqual((s["derived"], s["invented"]), ([15.9], []))
        hidden = {"answer": {"answer": "Total 505.30 [e1], 12 boxes [e1].", "claims": []}, "evidence": ev}
        s = answers.score_one(q, hidden, v3=True)
        self.assertEqual(s["invented"], [12.0])
        s2 = answers.score_one(q, hidden, v2=True)
        self.assertEqual(s2["invented"], [])  # v2 classed it as derived (2 x 6 is not in pool, but 2+10 is)

    def test_scorer_v3_ignores_withdrawal_line_and_counts_unknown_ids(self):
        q = {"id": "x", "type": "single_doc", "absent": False, "values": [{"value": 4, "unit": "hours"}],
             "evidence": [{"file": "a.pdf", "loc": "p1"}], "question": "How fast?"}
        res = {"answer": {"answer": "Within 4 hours [e1] [e9].\n\n3 statements withdrawn: the cited files do not state them.",
                          "claims": []},
               "evidence": [{"id": "e1", "file": "a.pdf", "loc": "p1", "text": "4 hours", "addrs": [["a.pdf", "p1", 1, "", ""]]}]}
        s = answers.score_one(q, res, v3=True)
        self.assertEqual(s["invented"], [])
        self.assertEqual(s["cite_precision"], 0.5)

    def test_word_numbers_split_at_punctuation(self):
        self.assertEqual([v for v, _ in answers.word_numbers("one, two or three", stop_at_punct=True)], [1.0, 2.0, 3.0])

    def test_key_answers_score_correct_v3(self):
        for path in (os.path.join(ROOT, "eval", "questions.jsonl"), os.path.join(ROOT, "eval", "fresh", "questions.jsonl")):
            for q in answers.load_questions("all", path=path):
                res = {"answer": {"answer": q["answer"], "claims": []},
                       "evidence": [{"id": "e1", "file": "", "loc": "", "text": q["answer"], "addrs": []}]}
                s = answers.score_one(q, res, v3=True)
                self.assertTrue(s["correct"], q["id"])
                self.assertEqual(s["invented"], [], q["id"])


class TraceAndAudit(unittest.TestCase):
    """Run trace with schema checks, and the enterprise audit log (eval/TRACE-AUDIT-CHECK.md)."""

    @classmethod
    def setUpClass(cls):
        cls.c = Corpus(CORPUS)
        cls.reg = next(n for n, t in zip(cls.c.table_names, cls.c.tables) if t.file == "accounts/register.csv")

    def fake(self, outputs):
        """A model that returns the given output per agent and records a ledger line, sending nothing."""
        class Fake(Model):
            def __init__(self):
                super().__init__(dry_run=True)

            def call(self, agent, system, user, schema, effort, ledger, max_tokens=16000):
                ledger.add(agent=agent, model=self.name, input_tokens=100, output_tokens=10, cost_usd=0.0005,
                           ms=1.0, estimated=False)
                return outputs[agent]
        return Fake()

    def good_outputs(self):
        return {
            "router": {"sub_questions": [{"text": "Owed by Made-up Builders", "target": "tables"}],
                       "compare": [], "files": []},  # the query result is then evidence e1
            "table": {"sql": f'SELECT SUM("Owed (USD)") AS "total", COUNT(*) AS "n" FROM "{self.reg}" '
                             f"WHERE \"Customer\" = 'Made-up Builders Ltd'", "table": self.reg},
            "answerer": {"sentences": [{"text": "Owed: 1,730.00 [e1].", "figures": ["1,730.00"], "evidence_ids": ["e1"]}],
                         "not_on_file": []},
            "review": {"verdicts": [{"claim_index": 0, "supported": True, "reason": ""}]},
        }

    def test_validator(self):
        from ojrag.agents import ROUTER_SCHEMA
        from ojrag.trace import validate
        good = {"sub_questions": [{"text": "x", "target": "tables"}], "compare": [], "files": []}
        self.assertEqual(validate(ROUTER_SCHEMA, good), [])
        self.assertTrue(validate(ROUTER_SCHEMA, {"sub_questions": [], "compare": []}))            # missing field
        self.assertTrue(validate(ROUTER_SCHEMA, {**good, "files": "a.pdf"}))                       # wrong type
        self.assertTrue(validate(ROUTER_SCHEMA, {**good, "extra": 1}))                              # extra field
        self.assertTrue(validate(ROUTER_SCHEMA, {**good, "sub_questions": [{"text": "x", "target": "web"}]}))  # enum

    def test_failed_schema_stops_the_answer(self):
        out = self.good_outputs()
        out["router"] = {"sub_questions": "everything", "compare": [], "files": []}
        res = ask(self.c, "How much is owed?", self.fake(out))
        self.assertIn("router output failed its schema check", res["answer"]["_stopped"])
        self.assertTrue(res["trace"]["steps"][0]["schema_check"].startswith("failed"))
        self.assertEqual([s["name"] for s in res["trace"]["steps"]], ["router"])

    def test_trace_steps_saved_and_rendered(self):
        import io
        from contextlib import redirect_stdout
        from ojrag import cli, trace
        res = ask(self.c, "How much is owed by Made-up Builders?", self.fake(self.good_outputs()), edition="enterprise")
        names = [s["name"] for s in res["trace"]["steps"]]
        self.assertEqual(names, ["router", "table", "tool: run_sql", "answerer", "figure check", "review"])
        for st in res["trace"]["steps"]:
            if st["model"] != "none":
                self.assertEqual(st["schema_check"], "passed", st["name"])
                self.assertEqual((st["tokens_in"], st["tokens_out"]), (100, 10))
        self.assertIn("1730.0", json.dumps(res["evidence"]))
        with tempfile.TemporaryDirectory() as d:
            trace.save(res["trace"], d)
            buf = io.StringIO()
            with redirect_stdout(buf):
                cli.main(["trace", res["trace"]["id"], "--trace-dir", d])
            text = buf.getvalue()
            self.assertIn("Step 3: tool: run_sql", text)
            self.assertIn("schema: passed", text)

    def test_audit_chain(self):
        from ojrag import audit
        res = ask(self.c, "How much is owed by Made-up Builders?", self.fake(self.good_outputs()), edition="enterprise")
        with tempfile.TemporaryDirectory() as d:
            log = os.path.join(d, "audit.jsonl")
            audit.append(audit.entry_from(res, CORPUS, "tester"), log)
            audit.append(audit.entry_from(res, CORPUS, "tester"), log)
            self.assertEqual(audit.verify(log), (True, 2))
            rows = audit.read(log)
            self.assertEqual(rows[0]["files_cited"], ["accounts/register.csv"])
            self.assertEqual(rows[1]["prev_hash"], rows[0]["hash"])
            with open(log) as fh:
                lines = fh.read().splitlines()
            with open(log, "w") as f:
                f.write(lines[0].replace('"tester"', '"someone else"') + "\n" + lines[1] + "\n")
            self.assertFalse(audit.verify(log)[0])
            with open(log, "w") as f:
                f.write(lines[1] + "\n")
            self.assertFalse(audit.verify(log)[0])


class Governance(unittest.TestCase):
    """Business-unit data domains and access rules (eval/GOVERNANCE-CHECK.md)."""

    @classmethod
    def setUpClass(cls):
        from ojrag.governance import Policy
        cls.c = Corpus(CORPUS)
        cls.policy = Policy.load(os.path.join(ROOT, "corpus", "domains-example.json"))

    def test_purchasing_user_sees_only_purchasing_and_legal(self):
        v = self.c.restricted_to(self.policy, "pat")
        files = {d.file for d in v.docs}
        self.assertTrue(files)
        self.assertFalse({f for f in files if f.startswith(("accounts/", "finance/", "erp/"))})
        self.assertIn("legal/msa-002.txt", files)  # legal's readers include purchasing
        for u in v.index.search("total net sales France December", "hybrid+rerank", 10):
            self.assertFalse(u.file.startswith(("finance/", "erp/", "accounts/")), u.file)
        self.assertNotIn("finance/", v.catalog())
        with self.assertRaises(Exception):  # the finance table does not exist for this user
            v.run_sql('SELECT "Country" FROM "t2_daily_sales_2009_12_01_by_country"')
        self.assertEqual(v.governance["files_hidden"], len(self.c.docs) - len(v.docs))

    def test_user_in_two_groups_sees_both(self):
        files = {d.file for d in self.c.restricted_to(self.policy, "both").docs}
        self.assertTrue(any(f.startswith("finance/") for f in files))
        self.assertTrue(any(f.startswith("supplier-portal/") for f in files))

    def test_unassigned_hidden_unless_open(self):
        from ojrag.governance import Policy
        data = {"domains": [{"name": "fin", "paths": ["finance/"], "readers": ["finance"]}], "users": {"fin": ["finance"]}}
        self.assertFalse(Policy(data).can_read("fin", "legal/msa-001.txt"))
        self.assertTrue(Policy({**data, "unassigned": "everyone"}).can_read("fin", "legal/msa-001.txt"))
        self.assertEqual(Policy(data).domain_of("finance/x.xlsx")["name"], "fin")

    def test_no_groups_means_no_answer(self):
        v = self.c.restricted_to(self.policy, "nobody")
        res = ask(v, "What is the price of QH-0104?", Model(dry_run=True), dry_run=True, edition="enterprise")
        self.assertEqual(res["answer"]["_stopped"], "no files you may read")
        self.assertEqual(res["ledger"], [])

    def test_trace_and_audit_record_governance_without_hidden_names(self):
        from ojrag import audit
        v = self.c.restricted_to(self.policy, "fin")
        res = ask(v, "What were total net sales to France?", Model(dry_run=True), dry_run=True, edition="enterprise")
        step = res["trace"]["steps"][0]
        self.assertEqual(step["name"], "governance")
        self.assertEqual(step["output"]["domains"], ["finance"])
        text = json.dumps(res["trace"])
        self.assertNotIn("supplier-portal/", text)
        self.assertNotIn("msa-001", text)
        e = audit.entry_from(res, CORPUS, "fin")
        self.assertEqual(e["governance"]["domains"], ["finance"])
        self.assertGreater(e["governance"]["files_hidden"], 0)

    def test_standard_edition_refuses_domains(self):
        import io
        from contextlib import redirect_stdout
        from ojrag import cli
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli.main(["ask", "--corpus", CORPUS, "--domains", os.path.join(ROOT, "corpus", "domains-example.json"),
                             "--dry-run", "x"])
        self.assertEqual(code, 2)
        self.assertIn("enterprise edition", buf.getvalue())

    def test_no_domains_file_changes_nothing(self):
        q = "What is the price of QH-0104?"
        a = ask(self.c, q, Model(dry_run=True), dry_run=True, edition="enterprise")
        b = ask(Corpus(CORPUS), q, Model(dry_run=True), dry_run=True, edition="enterprise")
        self.assertEqual([(c["agent"], c["input_tokens"]) for c in a["ledger"]], [(c["agent"], c["input_tokens"]) for c in b["ledger"]])
        self.assertEqual([e["id"] + e["file"] for e in a["evidence"]], [e["id"] + e["file"] for e in b["evidence"]])
        self.assertNotIn("governance", [s["name"] for s in a["trace"]["steps"]])


class DatabaseConnector(unittest.TestCase):
    """Read-only database connector (eval/DB-CONNECTOR-CHECK.md)."""

    def make_db(self, d):
        import sqlite3
        path = os.path.join(d, "erp.db")
        con = sqlite3.connect(path)
        con.execute("CREATE TABLE invoices (id INTEGER PRIMARY KEY, customer TEXT, amount REAL, paid_on TEXT)")
        con.executemany("INSERT INTO invoices VALUES (?, ?, ?, ?)",
                        [(1, "Made-up Builders Ltd", 1250.0, None), (2, "Made-up Builders Ltd", 480.0, None),
                         (3, "Fernhill Made-up Cafe", 92.5, "2026-11-10")])
        con.execute("CREATE TABLE notes (body TEXT)")
        con.execute("INSERT INTO notes VALUES ('Amounts are in USD.')")
        con.commit()
        con.close()
        return path

    def test_sqlite_tables_typed_and_cited(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as empty:
            os.environ["OJRAG_TEST_DSN"] = self.make_db(d)
            src = {"databases": [{"name": "erp", "dialect": "sqlite", "dsn_env": "OJRAG_TEST_DSN",
                                  "tables": ["invoices", "notes"]}]}
            c = Corpus(empty, sources=src)
            self.assertEqual(sorted(x.file for x in c.docs), ["db:erp/invoices", "db:erp/notes"])
            inv = next(t for t in c.tables if t.sheet == "invoices")
            self.assertEqual(inv.rows[0]["amount"]["value"], 1250.0)
            self.assertEqual(inv.rows[0]["amount"]["cell"], "invoices[id=1].amount")
            self.assertFalse(inv.rows[0]["paid_on"]["stated"])
            name = next(n for n, t in zip(c.table_names, c.tables) if t.sheet == "invoices")
            _, rows = c.run_sql(f'SELECT SUM("amount") FROM "{name}" WHERE "paid_on" IS NULL')
            self.assertEqual(rows[0][0], 1730.0)
            note = next(t for t in c.tables if t.sheet == "notes")
            self.assertEqual(note.rows[0]["body"]["cell"], "notes[row 1].body")

    def test_sqlite_connection_is_read_only(self):
        from ojrag.connectors.database import connect
        with tempfile.TemporaryDirectory() as d:
            con = connect("sqlite", self.make_db(d))
            with self.assertRaises(Exception):
                con.execute("DELETE FROM invoices")
            con.close()

    def recorded(self, dialect):
        """A stand-in DB-API connection that records every statement and answers the catalogue queries."""
        sent = []

        class Cur:
            def __init__(self):
                self.result = []

            def execute(self, sql, args=None):
                sent.append(sql)
                if "information_schema.columns" in sql:
                    self.result = [("id", "integer"), ("amount", "numeric")]
                elif "PRIMARY KEY" in sql:
                    self.result = [("id",)]
                elif sql.startswith("SELECT"):
                    self.result = [(7, 99.5)]

            def fetchall(self):
                return self.result

        class Con:
            def cursor(self):
                return Cur()

        return Con(), sent

    def test_statements_sent_are_read_only(self):
        from ojrag.connectors.database import read_database
        for dialect, session in (("postgres", "SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY"),
                                 ("mysql", "SET SESSION TRANSACTION READ ONLY"), ("sqlserver", None)):
            con, sent = self.recorded(dialect)
            docs = read_database("erp", dialect, con, ["invoices"])
            self.assertEqual(docs[0].tables[0].rows[0]["amount"]["cell"], "invoices[id=7].amount")
            expected_first = [session] if session else []
            self.assertEqual(sent[:len(expected_first)], expected_first, dialect)
            rest = sent[len(expected_first):]
            self.assertEqual(len(rest), 3, (dialect, rest))
            self.assertTrue(all(x.startswith("SELECT") for x in rest), (dialect, rest))
            self.assertIn("FROM information_schema.columns", rest[0])
            quoted = {"postgres": '"invoices"', "mysql": "`invoices`", "sqlserver": "[invoices]"}[dialect]
            self.assertTrue(rest[2].endswith("FROM " + quoted), rest[2])

    def test_clear_errors(self):
        from ojrag.connectors.database import connect, from_config
        with self.assertRaises(ValueError):
            connect("oracle", "x")
        os.environ.pop("OJRAG_MISSING_DSN", None)
        with self.assertRaises(SystemExit) as e:
            from_config({"name": "x", "dialect": "postgres", "dsn_env": "OJRAG_MISSING_DSN", "tables": ["t"]})
        self.assertIn("OJRAG_MISSING_DSN", str(e.exception))
        try:
            import psycopg  # noqa: F401
        except ImportError:
            with self.assertRaises(SystemExit) as e:
                connect("postgres", "postgresql://localhost/x")
            self.assertIn("psycopg", str(e.exception))

    def test_governance_covers_database_tables(self):
        from ojrag.governance import Policy
        with tempfile.TemporaryDirectory() as d:
            os.environ["OJRAG_TEST_DSN"] = self.make_db(d)
            src = {"databases": [{"name": "erp", "dialect": "sqlite", "dsn_env": "OJRAG_TEST_DSN", "tables": ["invoices"]}]}
            c = Corpus(CORPUS, sources=src)
            pol = Policy({"domains": [{"name": "finance", "paths": ["db:erp/", "accounts/"], "readers": ["finance"]},
                                      {"name": "legal", "paths": ["legal/"], "readers": ["legal"]}],
                          "users": {"fin": ["finance"], "law": ["legal"]}})
            self.assertIn("db:erp/invoices", {x.file for x in c.restricted_to(pol, "fin").docs})
            self.assertNotIn("db:erp/invoices", {x.file for x in c.restricted_to(pol, "law").docs})


class SharePointConnector(unittest.TestCase):
    """SharePoint connector with stand-in Graph responses (eval/SHAREPOINT-CONNECTOR-CHECK.md)."""

    @classmethod
    def setUpClass(cls):
        with open(os.path.join(ROOT, "tests", "graph", "responses.json")) as f:
            cls.r = json.load(f)

    def http(self):
        r, sent, i2_calls = self.r, [], [0]

        def http(method, url, headers=None, data=None):
            sent.append((method, url))
            p = r["pages"]
            if method == "POST" and "/oauth2/v2.0/token" in url:
                return 200, json.dumps(p["token"]).encode()
            assert method == "GET", (method, url)
            assert headers["Authorization"] == "Bearer stand-in-token"
            if url.endswith("/root/delta"):
                return 200, json.dumps(p["delta1_page1"]).encode()
            for tok, key in (("token=page2", "delta1_page2"), ("token=d1", "delta2"), ("token=d2", "delta3")):
                if url.endswith(tok):
                    return 200, json.dumps(p[key]).encode()
            if url.endswith("/items/I1/content"):
                return 200, r["content"]["I1"].encode()
            if url.endswith("/items/I2/content"):
                i2_calls[0] += 1
                return 200, r["content"]["I2" if i2_calls[0] == 1 else "I2b"].encode()
            for item in ("I1", "I2"):
                if url.endswith(f"/items/{item}/permissions"):
                    return 200, json.dumps(p[f"perm_{item}"]).encode()
            return 404, b"{}"
        return http, sent

    def source(self, d, http):
        from ojrag.connectors.sharepoint import SharePointSource
        return SharePointSource("hr", "tenant-x", "client-x", "secret-x", self.r["site_id"], d, http=http)

    def test_sync_delta_permissions_and_removal(self):
        http, sent = self.http()
        with tempfile.TemporaryDirectory() as d:
            src = self.source(d, http)
            rep = src.sync()
            self.assertEqual(sorted(rep["downloaded"]), ["Finance/pay-bands.txt", "Policies/leave-policy.txt"])
            st = src.load_state()
            self.assertTrue(st["delta_link"].endswith("token=d1"))
            self.assertEqual(st["files"]["Policies/leave-policy.txt"]["permissions"], ["HR Members", "pat@company.example"])
            self.assertEqual(st["files"]["Finance/pay-bands.txt"]["permissions"], ["Finance Team", "fin@company.example"])
            self.assertEqual(len(st["files"]["Policies/leave-policy.txt"]["sha256"]), 64)
            rep = src.sync()  # second run: from the delta link
            self.assertEqual(rep["unchanged"], ["Policies/leave-policy.txt"])
            self.assertEqual(rep["downloaded"], ["Finance/pay-bands.txt"])
            with open(os.path.join(d, "files", "Finance", "pay-bands.txt")) as f:
                self.assertIn("42,500", f.read())
            rep = src.sync()  # third run: leave-policy deleted in SharePoint
            self.assertEqual(rep["removed"], ["Policies/leave-policy.txt"])
            st = src.load_state()
            self.assertTrue(st["files"]["Policies/leave-policy.txt"]["removed"])
            self.assertTrue(os.path.exists(os.path.join(d, "files", "Policies", "leave-policy.txt")))  # kept
            docs, perms = src.documents()
            self.assertEqual([x.file for x in docs], ["sharepoint:hr/Finance/pay-bands.txt"])
        methods = {m for m, _ in sent}
        self.assertEqual(methods, {"GET", "POST"})
        self.assertEqual([u for m, u in sent if m == "POST"], [u for m, u in sent if "/oauth2/v2.0/token" in u])
        self.assertTrue(all(u.startswith(("https://graph.microsoft.com/", "https://login.microsoftonline.com/")) for _, u in sent))

    def test_governance_needs_domain_and_file_permission(self):
        from ojrag.governance import Policy
        from ojrag.connectors import sharepoint
        http, _ = self.http()
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as empty:
            self.source(d, http).sync()
            os.environ.update({"OJRAG_SP_T": "tenant-x", "OJRAG_SP_C": "client-x", "OJRAG_SP_S": "secret-x"})
            entry = {"name": "hr", "tenant_id_env": "OJRAG_SP_T", "client_id_env": "OJRAG_SP_C",
                     "client_secret_env": "OJRAG_SP_S", "site_id": self.r["site_id"], "local_dir": d}
            c = Corpus(empty, sources={"sharepoint": [entry]})
            self.assertEqual(sorted(x.file for x in c.docs),
                             ["sharepoint:hr/Finance/pay-bands.txt", "sharepoint:hr/Policies/leave-policy.txt"])
            pol = Policy({"domains": [{"name": "people", "paths": ["sharepoint:hr/"], "readers": ["hr", "finance"]}],
                          "users": {"pat": ["hr", "pat@company.example"], "fin": ["finance", "Finance Team"],
                                    "outsider": ["hr"]}})
            see = lambda u: sorted(x.file.split("/")[-1] for x in c.restricted_to(pol, u).docs)
            self.assertEqual(see("pat"), ["leave-policy.txt"])     # shared with pat; not with pat's groups for pay
            self.assertEqual(see("fin"), ["pay-bands.txt"])        # Finance Team holds the pay file only
            self.assertEqual(see("outsider"), [])                  # passes the domain, holds no file permission
            os.environ.pop("OJRAG_SP_S")
            with self.assertRaises(SystemExit) as e:
                sharepoint.from_config(entry)
            self.assertIn("OJRAG_SP_S", str(e.exception))

    def test_documents_preserve_sha256_and_evidence_version(self):
        import hashlib
        http, _ = self.http()
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as empty:
            src = self.source(d, http)
            src.sync()
            st = src.load_state()
            docs, _ = src.documents()
            by_file = {x.file: x for x in docs}
            expected = {
                "sharepoint:hr/Policies/leave-policy.txt": hashlib.sha256(self.r["content"]["I1"].encode()).hexdigest(),
                "sharepoint:hr/Finance/pay-bands.txt": hashlib.sha256(self.r["content"]["I2"].encode()).hexdigest(),
            }
            for name, sha in expected.items():
                self.assertEqual(by_file[name].sha256, sha)
            self.assertEqual(by_file["sharepoint:hr/Policies/leave-policy.txt"].sha256,
                             st["files"]["Policies/leave-policy.txt"]["sha256"])
            # Fallback when state.json lacks a stored sha256
            st["files"]["Policies/leave-policy.txt"].pop("sha256", None)
            src.save_state(st)
            docs_fallback, _ = src.documents()
            by_file_fb = {x.file: x for x in docs_fallback}
            self.assertEqual(by_file_fb["sharepoint:hr/Policies/leave-policy.txt"].sha256,
                             expected["sharepoint:hr/Policies/leave-policy.txt"])
            # Evidence produced by ask() carries the 12-char file version hash
            os.environ.update({"OJRAG_SP_T": "tenant-x", "OJRAG_SP_C": "client-x", "OJRAG_SP_S": "secret-x"})
            try:
                entry = {"name": "hr", "tenant_id_env": "OJRAG_SP_T", "client_id_env": "OJRAG_SP_C",
                         "client_secret_env": "OJRAG_SP_S", "site_id": self.r["site_id"], "local_dir": d}
                c = Corpus(empty, sources={"sharepoint": [entry]})
                res = ask(c, "What is the annual leave policy?", Model(dry_run=True), dry_run=True)
                self.assertTrue(res["evidence"])
                for e in res["evidence"]:
                    self.assertEqual(e["version"], expected[e["file"]][:12])
            finally:
                for k in ("OJRAG_SP_T", "OJRAG_SP_C", "OJRAG_SP_S"):
                    os.environ.pop(k, None)


class Entities(unittest.TestCase):
    """Entity resolution across sources (eval/ENTITIES-CHECK.md)."""

    @classmethod
    def setUpClass(cls):
        cls.c = Corpus(CORPUS)

    def ent(self, ents, key):
        return next(e for e in ents if e["key"] == key)

    def test_codes_and_values_across_files(self):
        from ojrag.entities import resolve
        ents, props = resolve(self.c)
        self.assertEqual(self.ent(ents, "bw 1005")["files"], ["purchasing-share/2-stock-export-quorrin.xlsx",
                                                              "supplier-portal/1-price-list-brindlewick.pdf",
                                                              "supplier-portal/3-price-survey.pdf"])
        self.assertEqual(self.ent(ents, "bw 2003")["files"], ["email/2026-10-20-brindlewick-coupling-quote.eml",
                                                              "supplier-portal/1-price-list-brindlewick.pdf"])
        builders = self.ent(ents, "made up builders ltd")
        self.assertEqual(builders["roles"], ["Customer"])
        self.assertFalse(any(e["key"].startswith("2026 10 15") for e in ents))
        self.assertIn({"into": "quorrin hardware", "from": ["quorrin"], "why": "'quorrin' is the start of 'quorrin hardware'"}, props)
        self.assertEqual(self.ent(ents, "quorrin")["merged_from"], [])  # proposed, not merged

    def test_merge_and_unmerge_are_logged(self):
        from ojrag.entities import load_reviewed, merge, resolve, unmerge
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "entities.json")
            merge(path, "Quorrin Hardware", ["quorrin"], user="reviewer")
            ents, _ = resolve(self.c, load_reviewed(path))
            q = self.ent(ents, "quorrin hardware")
            self.assertEqual(q["merged_from"], ["quorrin"])
            self.assertFalse(any(e["key"] == "quorrin" for e in ents))
            unmerge(path, "quorrin", user="reviewer")
            ents, _ = resolve(self.c, load_reviewed(path))
            self.assertTrue(any(e["key"] == "quorrin" for e in ents))
            with open(os.path.join(d, "entities-log.jsonl")) as f:
                log = [json.loads(l) for l in f]
            self.assertEqual([(x["action"], x["into"], x["keys"]) for x in log],
                             [("merge", "quorrin hardware", ["quorrin"]), ("unmerge", "quorrin", ["quorrin"])])
            self.assertEqual(load_reviewed(path)["merges"][0]["status"], "reversed")  # kept, marked

    def test_catalog_unchanged_without_entities_file(self):
        before = self.c.catalog()
        self.assertNotIn("- entity ", before)
        c2 = Corpus(CORPUS)
        with tempfile.TemporaryDirectory() as d:
            c2.entities_file = os.path.join(d, "entities.json")
            self.assertIn("- entity BW-1005", c2.catalog())
        a = ask(self.c, "What is the price of QH-0104?", Model(dry_run=True), dry_run=True)
        b = ask(Corpus(CORPUS), "What is the price of QH-0104?", Model(dry_run=True), dry_run=True)
        self.assertEqual([x["input_tokens"] for x in a["ledger"]], [x["input_tokens"] for x in b["ledger"]])


class Ontology(unittest.TestCase):
    """Ontology starter and reviewed file (eval/ONTOLOGY-CHECK.md)."""

    @classmethod
    def setUpClass(cls):
        from ojrag.ontology import starter
        cls.c = Corpus(CORPUS)
        cls.items = starter(cls.c)

    def test_starter_by_structure(self):
        for fam in ("BW", "QH", "PV", "MSA", "INV"):
            self.assertIn(f"type:code:{fam}", self.items, fam)
            self.assertTrue(self.items[f"type:code:{fam}"]["examples"])
        for col in ("Customer", "Approver"):
            self.assertIn(f"type:column:{col}", self.items)
        self.assertIn("relation:Invoice|Customer", self.items)
        self.assertIn("term:2. Payment terms", self.items)
        self.assertEqual({it["status"] for it in self.items.values()}, {"proposed"})

    def test_regenerate_keeps_experts_and_marks_gone(self):
        from ojrag.ontology import catalog_lines, load, regenerate
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "ontology.json")
            first = regenerate(self.c, path)
            data = load(path)
            data["items"]["type:code:QH"].update({"status": "confirmed", "label": "Quorrin product code",
                                                  "synonyms": ["Item No.", "sku"]})
            data["items"]["type:column:Country"]["status"] = "rejected"
            data["items"]["term:legacy field"] = {"kind": "term", "name": "legacy field", "examples": [],
                                                  "found_in": ["old.xlsx"], "status": "confirmed"}
            with open(path, "w") as f:
                json.dump(data, f)
            again = regenerate(self.c, path)
            self.assertEqual(again["added"], 0)
            self.assertEqual(again["items"], first["items"] + 1)
            data = load(path)
            qh = data["items"]["type:code:QH"]
            self.assertEqual((qh["status"], qh["label"], qh["synonyms"]), ("confirmed", "Quorrin product code", ["Item No.", "sku"]))
            self.assertTrue(data["items"]["term:legacy field"]["not_found_in_corpus"])
            lines = catalog_lines(path)
            self.assertIn("- type Quorrin product code; also called Item No., sku", lines)
            self.assertFalse(any("Country" in x for x in lines))
            self.assertFalse(any("legacy field" in x for x in lines))
            c2 = Corpus(CORPUS)
            c2.ontology_file = path
            self.assertIn("Quorrin product code", c2.catalog())
        self.assertNotIn("Business terms", Corpus(CORPUS).catalog())


class Tools(unittest.TestCase):
    """Tool registry (eval/TOOLS-CHECK.md)."""

    @classmethod
    def setUpClass(cls):
        cls.c = Corpus(CORPUS)

    def test_registry_is_the_only_way(self):
        import inspect
        from ojrag import agents
        from ojrag.tools import REGISTRY
        self.assertEqual(sorted(REGISTRY), ["load_files", "run_sql", "search", "search_file"])
        src = inspect.getsource(agents.ask)
        for direct in ("corpus.run_sql(", "corpus.index.search(", "corpus.file_blocks(", "Index(sub)"):
            self.assertEqual(src.count(direct), 0, direct)

    def test_refusals(self):
        from ojrag.tools import ToolRefused, dispatch
        with self.assertRaises(ToolRefused):
            dispatch("delete_files", {}, self.c)
        with self.assertRaises(ToolRefused):
            dispatch("run_sql", {}, self.c)                       # missing field
        with self.assertRaises(ToolRefused):
            dispatch("search", {"query": "x", "k": "5"}, self.c)  # wrong type
        out, _ = dispatch("search", {"query": "lock nut BW-1005", "k": 3}, self.c)
        self.assertTrue(out["chunks"])

    def test_output_schema_checked(self):
        from ojrag import tools
        bad = tools.Tool("search", "x", tools.REGISTRY["search"].input_schema, tools.REGISTRY["search"].output_schema,
                         lambda corpus, args: ({"chunks": "not a list"}, None))
        saved = tools.REGISTRY["search"]
        tools.REGISTRY["search"] = bad
        try:
            with self.assertRaises(tools.ToolRefused):
                tools.dispatch("search", {"query": "x", "k": 1}, self.c)
        finally:
            tools.REGISTRY["search"] = saved

    def test_tool_calls_are_trace_steps(self):
        res = ask(self.c, "What is the price of QH-0104?", Model(dry_run=True), dry_run=True)
        steps = [s for s in res["trace"]["steps"] if s["name"].startswith("tool: ")]
        self.assertTrue(steps)
        self.assertEqual({s["schema_check"] for s in steps}, {"passed (input and output)"})


class FreshnessAndStore(unittest.TestCase):
    """Content-hash freshness and the stored index (eval/FRESHNESS-INDEX-CHECK.md)."""

    def test_only_changes_are_reread(self):
        import shutil
        from ojrag.store import Store
        with tempfile.TemporaryDirectory() as d:
            corpus = os.path.join(d, "corpus")
            shutil.copytree(CORPUS, corpus)
            ix = os.path.join(d, "index")
            c1 = Corpus(corpus, store=Store(corpus, ix))
            self.assertEqual(c1.store_stats, {"parsed": 20, "loaded": 0, "removed": 0})
            self.assertEqual(c1.index.reused, 0)
            pieces = c1.index.computed
            c2 = Corpus(corpus, store=Store(corpus, ix))
            self.assertEqual(c2.store_stats, {"parsed": 0, "loaded": 20, "removed": 0})
            self.assertEqual((c2.index.computed, c2.index.reused), (0, pieces))
            mail = os.path.join(corpus, "email", "2026-11-12-quorrin-price-correction.eml")
            with open(mail, "a") as f:
                f.write("\nP.S. The hose clamp QH-0202 now ships in 3 days.\n")
            c3 = Corpus(corpus, store=Store(corpus, ix))
            self.assertEqual(c3.store_stats, {"parsed": 1, "loaded": 19, "removed": 0})
            changed = [u for u in c3.units if u.file == "email/2026-11-12-quorrin-price-correction.eml"]
            self.assertTrue(0 < c3.index.computed <= len(changed))
            old_sha = next(x for x in c2.docs if x.file == "legal/msa-003.txt").sha256
            os.remove(os.path.join(corpus, "legal", "msa-003.txt"))
            c4 = Corpus(corpus, store=Store(corpus, ix))
            self.assertEqual(c4.store_stats["removed"], 1)
            self.assertNotIn("legal/msa-003.txt", {x.file for x in c4.docs})
            with open(os.path.join(ix, "manifest.json")) as f:
                self.assertTrue(json.load(f)["files"]["legal/msa-003.txt"]["removed"])
            self.assertTrue(os.path.exists(os.path.join(ix, "docs", f"{old_sha}.json")))  # stored parse kept
            c5 = Corpus(corpus, store=Store(corpus, ix, model_id="another-model"))
            self.assertEqual(c5.index.reused, 0)
            self.assertEqual(c5.index.computed, len(c5.units))

    def test_same_results_with_and_without_store(self):
        from ojrag.store import Store
        plain = Corpus(CORPUS)
        with tempfile.TemporaryDirectory() as d:
            Corpus(CORPUS, store=Store(CORPUS, d))
            stored = Corpus(CORPUS, store=Store(CORPUS, d))
            for q in ("lock nut BW-1005 price", "notice period Thornbury", "total net sales France", "scan fuel price"):
                self.assertEqual([u.uid for u in plain.index.search(q, "hybrid+rerank", 10)],
                                 [u.uid for u in stored.index.search(q, "hybrid+rerank", 10)], q)
            n = next(n for n, t in zip(stored.table_names, stored.tables) if t.file.startswith("erp/"))
            self.assertEqual(stored.run_sql(f'SELECT ROUND(SUM("Quantity" * "Price"), 2) FROM "{n}" WHERE "Country" = \'France\'')[1][0][0], 1024.29)

    def test_evidence_names_file_version(self):
        import hashlib
        c = Corpus(CORPUS)
        res = ask(c, "What is the price of QH-0104?", Model(dry_run=True), dry_run=True)
        self.assertTrue(res["evidence"])
        for e in res["evidence"]:
            with open(os.path.join(CORPUS, e["file"]), "rb") as f:
                self.assertEqual(e["version"], hashlib.sha256(f.read()).hexdigest()[:12])


if __name__ == "__main__":
    unittest.main()
