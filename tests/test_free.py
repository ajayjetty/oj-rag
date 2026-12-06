"""Free checks: no model, no network. Run: python3 -m unittest discover -s tests"""
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "eval"))

from ojrag.agents import Corpus, ask, figure_in, finish_answer, withdrawals  # noqa: E402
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

    def test_withdrawn_sentence_left_out(self):
        raw = {"sentences": [{"text": "It rose from $0.18 to $0.19 [e1].", "figures": ["$0.18", "$0.19"], "evidence_ids": ["e1"]},
                             {"text": "That is $0.01 more [e1].", "figures": ["$0.01"], "evidence_ids": ["e1"]}],
               "not_on_file": []}
        a = finish_answer(raw, {1})
        self.assertNotIn("0.01", a["answer"])
        self.assertTrue(a["answer"].endswith("1 statement withdrawn: the cited files do not state it."))
        self.assertEqual(a["withdrawn"], ["That is $0.01 more [e1]."])

    def test_code_check_only_notes(self):
        """Fix 3: a code figure-check failure never removes a sentence; a model "not supported" verdict does."""
        check = {"figure_failures": [{"claim_index": 0, "figure": "14,590.00 USD"}],
                 "model_unsupported": [{"claim_index": 1, "supported": False, "reason": "not stated"}]}
        self.assertEqual(withdrawals(check), {1})
        raw = {"sentences": [{"text": "Paid 14,590.00 USD [e1].", "figures": ["14,590.00 USD"], "evidence_ids": ["e1"]},
                             {"text": "It was paid late [e1].", "figures": [], "evidence_ids": ["e1"]}],
               "not_on_file": []}
        a = finish_answer(raw, withdrawals(check))
        self.assertIn("14,590.00 USD", a["answer"])
        self.assertNotIn("paid late", a["answer"])

    def test_slim_has_no_comparer_or_checker(self):
        for q in ("What changed in Brindlewick's price for the hex bolt M6 x 30 between October and November?",
                  "What is the price of QH-0104?"):
            res = ask(self.c, q, Model(dry_run=True), dry_run=True, config="slim")
            agents = {c["agent"] for c in res["ledger"]}
            self.assertFalse(agents & {"comparer", "checker"}, agents)
            full = ask(self.c, q, Model(dry_run=True), dry_run=True, config="full")
            self.assertIn("checker", {c["agent"] for c in full["ledger"]})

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

    def test_slim_loads_both_files_for_a_comparison(self):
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
        res = ask(self.c, "Which items were dropped between October and November?", Planner(), dry_run=True, config="slim")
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


if __name__ == "__main__":
    unittest.main()
