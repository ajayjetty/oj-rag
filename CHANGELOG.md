# Changelog

## 0.2.0 (2026-12-05)
- Ingestion for PDF (scanned pages stored as unreadable), Word (sections and tables), email (own text and quoted text apart), contract text, Excel and CSV (merged cells expanded, one- or two-row headers, section and note rows found by layout).
- Table store in SQLite: typed columns, printed text and cell address per value.
- Chunking strategies A (fixed), B (structure), C (parent-child), D (contextual header), and the plain baseline.
- Search: BM25, TF-IDF vector over words and letter groups, reciprocal rank fusion, free rerank on exact codes and figures.
- Free retrieval run on the 42 questions: METRICS.md. Table cards now carry a value index (ARCHITECTURE.md section 6).
- Not built: router, table agent, comparer, answerer, checker (they need a model).

## 0.1.0 (2026-12-05, design only)
- ARCHITECTURE.md, test corpus of 20 files in 9 source folders, 42 questions committed before any run.
