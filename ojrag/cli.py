"""Command line.

  ojrag files  --corpus DIR            what was read: files, tables, unreadable pages
  ojrag search --corpus DIR "question" top chunks and table cards with their addresses (free)
  ojrag tables --corpus DIR            table names, columns and cards (free)
  ojrag sql    --corpus DIR "SELECT"   run a read-only query on the table store (free)
  ojrag ask    --corpus DIR "question" an answer with sources (needs the model extra and a key)
  ojrag ask    --corpus DIR "question" --dry-run   prompts and estimated tokens, nothing sent
  ojrag trace  ID | --list             a saved run trace, in plain words
  ojrag audit  [--verify]              the enterprise audit log, and a check of its hash chain
"""
import argparse
import json
import sys

from . import audit, trace
from .governance import Policy
from .agents import SEARCH_MODE, Corpus, ask
from .llm import DEFAULT_MODEL, Model


def main(argv=None):
    for _stream in (sys.stdout, sys.stderr):
        _reconfigure = getattr(_stream, "reconfigure", None)
        if callable(_reconfigure):
            try:
                _reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
    p = argparse.ArgumentParser(prog="ojrag", description="Cited answers from a company's own files.")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("files", "search", "tables", "sql", "ask"):
        s = sub.add_parser(name)
        s.add_argument("--corpus", required=True, help="folder of files (PDF, DOCX, XLSX, CSV, EML, TXT)")
        s.add_argument("--sources", default=None, help="sources file: databases to read as well (docs/CONNECTORS.md)")
        s.add_argument("--index-dir", default=None, help="use the stored index in this folder; only changed files are "
                                                         "re-read (docs/FRESHNESS.md)")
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
                                "review that flags doubtful sentences, and an audit log (docs/EDITIONS.md)")
            s.add_argument("--json", action="store_true", help="print the full result as JSON")
            s.add_argument("--trace-dir", default=trace.DEFAULT_DIR, help="where the run trace is saved")
            s.add_argument("--audit-log", default=audit.DEFAULT_PATH, help="enterprise audit log file")
            s.add_argument("--user", default=None, help="who is asking: recorded in the audit log and used by "
                                                          "--domains (default: the login name)")
            s.add_argument("--entities", default=None, help="reviewed entities file: entities found in two or "
                                                              "more files are shown to the router (docs/ENTITIES.md)")
            s.add_argument("--ontology", default=None, help="reviewed ontology file: confirmed terms are shown to "
                                                              "the router (docs/ONTOLOGY.md)")
            s.add_argument("--domains", default=None, help="enterprise: a domains file; only files this user may "
                                                             "read are used (docs/GOVERNANCE.md)")
    en = sub.add_parser("entities")
    en.add_argument("action", nargs="?", default="list", choices=["list", "merge", "unmerge"])
    en.add_argument("keys", nargs="*", help="merge: INTO FROM [FROM ...]; unmerge: KEY")
    en.add_argument("--corpus", default=None)
    en.add_argument("--file", default="entities.json", help="the reviewed entities file")
    en.add_argument("--user", default=None)
    on = sub.add_parser("ontology")
    on.add_argument("--corpus", required=True)
    on.add_argument("--file", default="ontology.json", help="the reviewed ontology file (created or updated)")
    sub.add_parser("tools", help="list every tool a model's output can cause to run")
    ix = sub.add_parser("index", help="build or update the stored index of a folder")
    ix.add_argument("--corpus", required=True)
    ix.add_argument("--index-dir", default=None)
    sy = sub.add_parser("sync")
    sy.add_argument("--sources", required=True, help="sources file with SharePoint entries (docs/CONNECTORS.md)")
    dm = sub.add_parser("domains")
    dm.add_argument("--corpus", required=True)
    dm.add_argument("--domains", required=True)
    dm.add_argument("--user", default=None, help="also show what this user may read")
    t = sub.add_parser("trace")
    t.add_argument("id", nargs="?")
    t.add_argument("--list", action="store_true")
    t.add_argument("--trace-dir", default=trace.DEFAULT_DIR)
    au = sub.add_parser("audit")
    au.add_argument("--verify", action="store_true")
    au.add_argument("--audit-log", default=audit.DEFAULT_PATH)
    a = p.parse_args(argv)

    if a.cmd == "entities" and a.action in ("merge", "unmerge"):
        from . import entities
        if a.action == "merge":
            if len(a.keys) < 2:
                print("merge needs INTO and at least one FROM")
                return 2
            line = entities.merge(a.file, a.keys[0], a.keys[1:], a.user)
        else:
            if len(a.keys) != 1:
                print("unmerge needs one KEY")
                return 2
            line = entities.unmerge(a.file, a.keys[0], a.user)
        print(f"{line['action']}: {line['into']} <- {', '.join(line['keys']) or 'nothing'} (logged)")
        return 0
    if a.cmd == "tools":
        from .tools import describe
        for t in describe():
            print(f"{t['name']}: {t['description']}\n    input:  {json.dumps(t['input']['properties'])}\n"
                  f"    output: {json.dumps(t['output']['properties'])}")
        return 0
    if a.cmd == "sync":
        from .connectors import sharepoint
        with open(a.sources, encoding="utf-8") as f:
            entries = json.load(f).get("sharepoint", [])
        if not entries:
            print("No SharePoint entries in the sources file.")
        for entry in entries:
            rep = sharepoint.from_config(entry).sync()
            print(f"{entry['name']}: {len(rep['downloaded'])} downloaded, {len(rep['unchanged'])} unchanged, "
                  f"{len(rep['removed'])} marked removed")
        return 0
    if a.cmd == "trace":
        if a.list or not a.id:
            ids = trace.list_ids(a.trace_dir)
            print("\n".join(ids) if ids else f"No traces in {a.trace_dir}")
        else:
            print(trace.render(trace.load(a.id, a.trace_dir)))
        return 0
    if a.cmd == "audit":
        rows = audit.read(a.audit_log)
        if a.verify:
            if not rows:
                print(f"No audit log at {a.audit_log}")
                return 0
            ok, info = audit.verify(a.audit_log)
            print(f"Audit log intact: {info} lines" if ok else f"Audit log BROKEN: {info}")
            return 0 if ok else 1
        for r in rows:
            state = "answered" if r["answered"] else f"not answered ({r.get('stopped')})"
            print(f"{r['time_utc']}  {r['user']}  {r['edition']}  {state}  ${r['cost_usd']:.4f}  flags {r['flags']}"
                  f"  trace {r['trace_id']}\n    {r['question']}\n    cited: {', '.join(r['files_cited']) or 'none'}")
        if not rows:
            print(f"No audit log at {a.audit_log}")
        return 0

    if a.cmd == "ask" and a.domains and a.edition != "enterprise":
        print("Data domains and access rules are part of the enterprise edition: add --edition enterprise.")
        return 2
    sources = None
    if getattr(a, "sources", None):
        with open(a.sources, encoding="utf-8") as f:
            sources = json.load(f)
    if a.cmd == "entities" and not a.corpus:
        print("entities list needs --corpus")
        return 2
    store = None
    if a.cmd == "index" or getattr(a, "index_dir", None):
        from .store import Store
        store = Store(a.corpus, a.index_dir)
    c = Corpus(a.corpus, sources=sources, store=store)
    if a.cmd == "index":
        s_ = c.store_stats
        print(f"Index {store.dir}: {s_['parsed']} files read, {s_['loaded']} unchanged (from the store), "
              f"{s_['removed']} marked removed; text pieces: {c.index.computed} computed, {c.index.reused} reused")
        return 0
    if a.cmd == "ontology":
        from . import ontology
        r = ontology.regenerate(c, a.file)
        print(f"{a.file}: {r['items']} items; {r['added']} new (proposed), {r['kept']} kept with experts' edits, "
              f"{r['marked_not_found']} marked not found in corpus")
        return 0
    if a.cmd == "entities":
        from . import entities
        ents, props = entities.resolve(c, entities.load_reviewed(a.file))
        for e in ents:
            if len(e["files"]) >= 2 or e["merged_from"]:
                print(f"{e['key']}: {' | '.join(e['names'])}  ({', '.join(e['roles']) or ', '.join(e['kinds'])})\n"
                      f"    in {', '.join(e['files'])}" + (f"\n    merged from {', '.join(e['merged_from'])}" if e["merged_from"] else ""))
        print(f"{len(ents)} entities; {sum(1 for e in ents if len(e['files']) >= 2)} found in two or more files")
        for p_ in props:
            print(f"PROPOSED merge (not applied): {p_['from'][0]} -> {p_['into']}  ({p_['why']})")
        return 0
    if a.cmd == "domains":
        pol = Policy.load(a.domains)
        for f, dom, readers in pol.describe([d.file for d in c.docs]):
            mark = ""
            if a.user:
                mark = "  [can read]" if pol.can_read(a.user, f) else "  [hidden]"
            print(f"{f}: {dom or '(no domain)'}; readers: {', '.join(readers) or 'nobody'}{mark}")
        return 0
    if a.cmd == "ask" and a.entities:
        c.entities_file = a.entities
    if a.cmd == "ask" and a.ontology:
        c.ontology_file = a.ontology
    if a.cmd == "ask" and a.domains:
        import getpass
        c = c.restricted_to(Policy.load(a.domains), a.user or getpass.getuser())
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
        path = trace.save(res["trace"], a.trace_dir)
        if a.edition == "enterprise" and not a.dry_run:
            audit.append(audit.entry_from(res, a.corpus, a.user), a.audit_log)
        if a.json:
            print(json.dumps(res, indent=1, default=str))
            return 0
        if a.dry_run:
            print("Dry run: nothing was sent.")
            for call in res["ledger"]:
                print(f"  {call['agent']}: about {call['input_tokens']} input tokens")
            print(f"Evidence items gathered: {len(res['evidence'])}")
            print(f"Trace: {res['trace']['id']} ({path})")
            return 0
        ans = res["answer"] or {}
        if ans.get("_refused"):
            print("The model declined this request.")
        elif ans.get("_cut_off"):
            print("The answer was cut off at the token limit.")
        elif ans.get("_stopped"):
            print(f"Not answered: {ans['_stopped']}")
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
                    ver = f"  (version {e['version']})" if e.get("version") else ""
                    print(f"  [{e['id']}] {e['file']}, {e['loc']}{ver}")
        tot = res["totals"]
        print(f"\n{tot['calls']} model calls, {tot['input_tokens']} in / {tot['output_tokens']} out tokens, "
              f"${tot['cost_usd']:.4f}, {res['ms'] / 1000:.1f} s")
        print(f"Trace: {res['trace']['id']}  (ojrag trace {res['trace']['id']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
