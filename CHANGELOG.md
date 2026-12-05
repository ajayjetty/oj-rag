# Changelog

## 0.3.1 (2026-12-05)
- Answer run 1 published in METRICS.md: multi-agent 23 of 26, baseline 24 of 26, 0 invented numbers each, $2.22.
- Fix 1 (declared first in eval/FIX-1.md): SQL columns use the printed header names and the card lists them exactly; a query naming an unknown column is refused instead of SQLite returning the name as text; the answerer may add or count stated values when asked, still never fills in or converts.
- Free checks for fix 1 pass (eval/fix1_check.py); retrieval rerun, changes listed in METRICS.md. Paid rerun not run.

## 0.3.0 (2026-12-05)
- Agents built on the Anthropic API with structured outputs: router, retrievers, table agent (one read-only SQL, one retry on error), comparer, answerer with evidence ids, checker (code figure check, then a model check).
- Plain single-agent baseline for comparison.
- `ojrag` command: files, search, tables, sql, ask (with --dry-run and --json).
- Answer scorer and free cost estimate (`eval/answers.py`); 9 free tests (`tests/`).
- Packaging (setup.py), MIT LICENSE, README install guide, checked from a clean clone.
- Not run: any model call. Answer-level metrics are not measured.

## 0.2.0 (2026-12-05)
- Ingestion for PDF (scanned pages stored as unreadable), Word (sections and tables), email (own text and quoted text apart), contract text, Excel and CSV (merged cells expanded, one- or two-row headers, section and note rows found by layout).
- Table store in SQLite: typed columns, printed text and cell address per value.
- Chunking strategies A (fixed), B (structure), C (parent-child), D (contextual header), and the plain baseline.
- Search: BM25, TF-IDF vector over words and letter groups, reciprocal rank fusion, free rerank on exact codes and figures.
- Free retrieval run on the 42 questions: METRICS.md. Table cards now carry a value index (ARCHITECTURE.md section 6).
- Not built: router, table agent, comparer, answerer, checker (they need a model).

## 0.1.0 (2026-12-05, design only)
- ARCHITECTURE.md, test corpus of 20 files in 9 source folders, 42 questions committed before any run.
