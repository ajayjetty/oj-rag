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
        self.assertEqual(names, ["router", "search", "table", "run query", "answerer", "figure check", "review"])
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
            self.assertIn("Step 4: run query", text)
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


if __name__ == "__main__":
    unittest.main()
