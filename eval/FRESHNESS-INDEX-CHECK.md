# Content-hash freshness and the stored index

Owner's plan items 4 and 5, 2026-12-07. Free work. Written and committed before any code change.

## What is built

1. **A stored index** (`ojrag index --corpus <folder>`, then `--index-dir` on any command; default
   `./.ojrag/index/<id of the folder>/`). It keeps, as JSON files (no executable formats): a manifest of every
   file with its SHA-256, size and time; each file's parsed text blocks and typed tables, stored by content hash;
   and each text piece's search features (its words and letter groups), stored by the piece's own hash and the
   search model's id.
2. **Only what changed is re-read and re-indexed.** On each update, a file whose SHA-256 is unchanged is loaded
   from the store, not parsed again; a changed or new file is parsed; a piece of text whose hash is unchanged
   keeps its stored features, and only new pieces are computed. The word weights that depend on the whole
   collection (BM25 and TF-IDF document frequencies) are recalculated from the stored features each time; that
   is fast and keeps scores exact.
3. **Full rebuild only when the search model changes.** Features are stored under the search model's id
   (`tfidf-v1` today). A different id recomputes every piece; the same id never does. A neural embedding model
   would use the same rule with its own id.
4. **Nothing is deleted.** A file removed from the folder is marked removed in the manifest and leaves the
   corpus; its stored parse is kept.
5. **Answers name the file version.** Every evidence item carries the first 12 characters of its file's
   SHA-256, and `ojrag ask` prints it next to each source.
6. Database tables and SharePoint files are not in this store: databases are read on each command, and
   SharePoint keeps its own sync state (docs/CONNECTORS.md).

## Pass rule (free)

1. All existing tests pass, plus new ones on a copy of the test corpus:
   - the first update parses all 20 files and computes every piece; a second update with nothing changed
     parses 0 files and computes 0 pieces;
   - after one email is edited, the update parses exactly 1 file and computes only that file's new pieces;
   - after one file is deleted, it is marked removed, its stored parse is still on disk, and it is not in the
     corpus;
   - a different search-model id recomputes every piece;
   - search results for several questions are identical with and without the store;
   - every evidence item carries its file's version (12 hex characters), equal to the file's SHA-256 prefix.
2. Without `--index-dir`, behaviour is unchanged (dry-run evidence and model calls identical).
