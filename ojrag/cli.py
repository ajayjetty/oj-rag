"""Command line.

  ojrag files  --corpus DIR            what was read: files, tables, unreadable pages
  ojrag search --corpus DIR "question" top chunks and table cards with their addresses (free)
  ojrag tables --corpus DIR            table names, columns and cards (free)
  ojrag sql    --corpus DIR "SELECT"   run a read-only query on the table store (free)
  ojrag ask    --corpus DIR "question" the full multi-agent answer (needs the model extra and a key)
  ojrag ask    --corpus DIR "question" --dry-run   prompts and estimated tokens, nothing sent
"""
import argparse
import json
import sys

from .agents import SEARCH_MODE, Corpus, ask
from .llm import DEFAULT_MODEL, Model


def main(argv=None):
    p = argparse.ArgumentParser(prog="ojrag", description="Multi-agent retrieval over messy company files.")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("files", "search", "tables", "sql", "ask"):
        s = sub.add_parser(name)
        s.add_argument("--corpus", required=True, help="folder of files (PDF, DOCX, XLSX, CSV, EML, TXT)")
        if name in ("search", "sql", "ask"):
            s.add_argument("text")
        if name == "search":
            s.add_argument("--k", type=int, default=5)
            s.add_argument("--mode", default=SEARCH_MODE, choices=["bm25", "vector", "hybrid", "hybrid+rerank"])
        if name == "ask":
            s.add_argument("--model", default=DEFAULT_MODEL)
            s.add_argument("--dry-run", action="store_true")
            s.add_argument("--edition", default="standard", choices=["standard", "enterprise"],
                           help="standard: the most accurate answer path; enterprise: the same answers plus a "
                                "review that flags doubtful sentences (docs/EDITIONS.md)")
            s.add_argument("--json", action="store_true", help="print the full trace as JSON")
    a = p.parse_args(argv)
    c = Corpus(a.corpus)

    if a.cmd == "files":
        for d in c.docs:
            unread = [b.loc for b in d.blocks if b.unreadable]
            print(f"{d.file}: {d.kind}, {len(d.blocks)} text blocks, {len(d.tables)} tables"
                  + (f", unreadable: {', '.join(unread)}" if unread else ""))
        print(f"{len(c.docs)} files read in {c.build_ms:.0f} ms")
    elif a.cmd == "search":
        for i, u in enumerate(c.index.search(a.text, a.mode, a.k), 1):
            print(f"{i}. {u.file} | {u.addrs[0][1]}\n   {u.read_text[:300].replace(chr(10), ' / ')}")
    elif a.cmd == "tables":
        for name, text in c.cards.items():
            print(text + "\n")
    elif a.cmd == "sql":
        cols, rows = c.run_sql(a.text)
        print("\t".join(cols))
        for r in rows:
            print("\t".join("" if v is None else str(v) for v in r))
        print(f"({len(rows)} rows)")
    elif a.cmd == "ask":
        res = ask(c, a.text, Model(a.model, dry_run=a.dry_run), dry_run=a.dry_run, edition=a.edition)
        if a.json:
            print(json.dumps(res, indent=1, default=str))
            return
        if a.dry_run:
            print("Dry run: nothing was sent.")
            for call in res["ledger"]:
                print(f"  {call['agent']}: about {call['input_tokens']} input tokens")
            print(f"Evidence items gathered: {len(res['evidence'])}")
            return
        ans = res["answer"] or {}
        if ans.get("_refused"):
            print("The model declined this request.")
        elif ans.get("_cut_off"):
            print("The answer was cut off at the token limit.")
        else:
            print(ans["answer"])
            if ans.get("review_flags"):
                print("\nReview flags (the cited files may not fully support these sentences):")
                for f in ans["review_flags"]:
                    print(f"  [flag {f['flag']}] " + "; ".join(f["reasons"]))
            print("\nSources:")
            cited = {x for cl in ans["claims"] for x in cl["evidence_ids"]}
            for e in res["evidence"]:
                if e["id"] in cited:
                    print(f"  [{e['id']}] {e['file']}, {e['loc']}")
        t = res["totals"]
        print(f"\n{t['calls']} model calls, {t['input_tokens']} in / {t['output_tokens']} out tokens, "
              f"${t['cost_usd']:.4f}, {res['ms'] / 1000:.1f} s")


if __name__ == "__main__":
    sys.exit(main())
