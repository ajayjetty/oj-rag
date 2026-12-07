"""Document checks: every figure, file, command and flag a document names is checked against the stored results
and the code. Free. Run: python3 -m unittest discover -s tests"""
import os
import re
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "eval"))

import doc_figures  # noqa: E402

DOCS = ["README.md", "METRICS.md", "ARCHITECTURE.md"] + sorted(
    os.path.join("docs", f) for f in os.listdir(os.path.join(ROOT, "docs")) if f.endswith(".md"))


def read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


class DocumentClaims(unittest.TestCase):
    def test_figures_match_stored_results(self):
        figs = doc_figures.figures()
        for doc, names in doc_figures.REQUIRED.items():
            text = read(doc)
            for n in names:
                self.assertIn(figs[n], text, f"{doc} must state {n} = {figs[n]}")

    def test_files_named_in_docs_exist(self):
        pat = re.compile(r"(?<![\w/.-])((?:docs|eval|corpus|tests|ojrag)/[\w./-]+\.(?:md|py|jsonl|json)\b|"
                         r"(?:METRICS|ARCHITECTURE|README|STATUS|CHANGELOG)\.md)")
        for doc in DOCS:
            for path in set(pat.findall(read(doc))):
                self.assertTrue(os.path.exists(os.path.join(ROOT, path)), f"{doc} names {path}, which does not exist")

    def test_commands_and_flags_exist(self):
        from ojrag import cli
        src = read("ojrag/cli.py")
        commands = set(re.findall(r'add_parser\("(\w+)"', src)) | {"files", "search", "tables", "sql", "ask"}
        flags = set(re.findall(r'add_argument\("(--[\w-]+)"', src))
        for doc in DOCS:
            text = read(doc)
            for cmd in re.findall(r"`ojrag (\w+)", text):
                self.assertIn(cmd, commands, f"{doc} names `ojrag {cmd}`")
            for flag in re.findall(r"`(--[\w-]+)", text):
                self.assertIn(flag, flags, f"{doc} names {flag}")
        self.assertTrue(cli.main)

    def test_layers_cover_the_standard(self):
        text = read("docs/LAYERS.md")
        for n in range(1, 15):
            self.assertRegex(text, rf"\n\| {n} \| ", f"layer {n} missing")

    def test_not_built_claims_hold(self):
        self.assertIn("**Not built.**", read("docs/DEPLOY.md"))
        llm = read("ojrag/llm.py")
        self.assertNotIn("base_url", llm)          # no local or other model endpoint is wired in
        self.assertIn("anthropic.Anthropic()", llm)


if __name__ == "__main__":
    unittest.main()
