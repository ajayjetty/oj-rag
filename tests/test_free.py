"""Free checks: no model, no network. Run: python3 -m unittest discover -s tests"""
import json
import os
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "eval"))

from ojrag.agents import Corpus, ask, figure_in, finish_answer  # noqa: E402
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


if __name__ == "__main__":
    unittest.main()
