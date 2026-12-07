# Stored index and freshness

Without a stored index, OJ RAG reads every file and builds its search index in memory on each command. With
one, it keeps what it has already read and re-reads only what changed.

```bash
ojrag index --corpus <folder> --index-dir .ojrag/index/main
```

```bash
ojrag ask --corpus <folder> --index-dir .ojrag/index/main "<question>"
```

Any command that takes `--corpus` takes `--index-dir`; the first use builds the index, later uses update it.

## What is stored (JSON only)

| File | Holds | Keyed by |
|---|---|---|
| `manifest.json` | Every file: SHA-256, size, time, removed mark | File path |
| `docs/<sha256>.json` | A file's parsed text blocks and typed tables | The file's content hash |
| `features/<model id>/<xx>.json` | Each text piece's search features (its words and letter groups) | The piece's content hash |

## What happens on an update

| Case | What is done |
|---|---|
| File unchanged (same SHA-256) | Loaded from the store, not parsed again |
| File changed or new | Parsed; stored under its new hash |
| File removed from the folder | Marked removed in the manifest and left out of answers; its stored parse is kept (OJ RAG deletes nothing) |
| Text piece unchanged | Its stored features are reused |
| Text piece new or changed | Its features are computed and stored |
| Search model changed | Every piece is recomputed, because features are stored per model id (`tfidf-v1` today) |

Weights that depend on the whole collection (how rare a word is across all pieces) are recalculated from the
stored features on every update: this is quick, and it keeps scores exactly the same as a fresh build.

**Answers name the version.** Every evidence item carries the first 12 characters of its file's SHA-256, and
`ojrag ask` prints it beside each source, so a reader can tell which version of a file an answer used.

The folder `.ojrag` (traces, audit log, index) is never read as part of the corpus.

## Not covered

Database tables are read on each command (docs/CONNECTORS.md). SharePoint keeps its own sync state, with a
SHA-256 per file, and its files are not yet in this store.

## Proof

Free tests (`tests/test_free.py`, class `FreshnessAndStore`) on a copy of the test corpus: the first update
parses 20 files and computes every piece; a second parses 0 and computes 0; after one email is edited, 1 file
is parsed and only its pieces are computed; a deleted file is marked removed, kept on disk and left out; a
different model id recomputes every piece; search results and a SQL sum are identical with and without the
store; every evidence item's version equals its file's SHA-256 prefix. On the test corpus: 64 text pieces,
2.9 MB of stored index.
