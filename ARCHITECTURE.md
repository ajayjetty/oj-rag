# OJ RAG architecture

> **Current state (2026-12-06):** two editions share one answer path (router, search, table agent, answerer).
> The comparer described below is retired, and the checker no longer deletes: in the enterprise edition it only
> flags, with reasons ([docs/EDITIONS.md](docs/EDITIONS.md)). The sections below keep the original design and
> its history; the README has the current numbered diagram and step table.

Version 0.2 (2026-12-05). Ingestion, chunking and search are built and measured for retrieval; the agents are not built yet. Every measured figure will live in
[METRICS.md](METRICS.md), produced by a run whose log is committed next to it.

## 1. The problem in one paragraph

A company's answer to one question is often spread across ten places: a PDF price list from a supplier
portal, a spreadsheet export with two header rows and subtotal lines, a Word policy that changed last
month, an email thread where someone quoted a price "by phone", a contract, and a CSV from the ERP.
Some of it is scanned. Some of it disagrees with the rest. A plain RAG system (cut everything into
500-word pieces, embed, take the top 5, ask a model) fails here in four known ways:

1. **Tables cut into text lose their meaning.** "0.085" in a chunk means nothing without the column header
   and the row label, which are often in another chunk.
2. **Sums and filters cannot be done by reading.** "Total sales to France in December" needs every row, not
   the five most similar chunks.
3. **Versions get mixed.** The October and November price lists look almost the same, so retrieval returns
   both and the model blends them.
4. **Missing answers get filled in.** When nothing relevant is retrieved, a model asked to answer will often
   produce a plausible figure anyway.

OJ RAG is built around those four failures.

## 2. The shape

```
                       ┌─────────────────────────────── INGEST (offline, once per file change) ─────────────────┐
  files from N sources │ detect type → read (PDF text / OCR, DOCX, XLSX/CSV, EML, TXT) → split into two stores: │
                       │   prose and short tables → CHUNK STORE (text + page/section + version + source)        │
                       │   real tables (sheets, CSVs, long PDF tables) → TABLE STORE (SQLite, typed columns)    │
                       └─────────────────────────────────────────────────────────────────────────────────────┘

  question ─► ROUTER ─► plan: which agents, which sources, which version window
                │
       ┌────────┼──────────────┬──────────────────┐
       ▼        ▼              ▼                  ▼
  RETRIEVER  RETRIEVER ...  TABLE AGENT        COMPARER
  (per source: hybrid    (writes SQL over     (pairs two versions,
   keyword + vector,      the table store,     diffs their typed rows
   then rerank)           returns rows +       and their sections)
                          cell addresses)
       └────────┴──────────────┴──────────────────┘
                         ▼
                     ANSWERER  (writes the answer from evidence only; every figure carries a citation id)
                         ▼
                     CHECKER   (every cited figure must appear in the cited evidence; uncited figures are
                                removed and the answer says "not on file" for that part)
                         ▼
                 answer + citations (file, page or sheet!cell, version)
```

Each box is a separate model call with its own short prompt and its own tool list. They pass typed
objects (JSON with a schema), never free text, so every step can be logged, replayed and measured on its own.

## 3. Ingestion: one reader per file type

| File type | How it is read | What comes out | Hard cases handled |
|---|---|---|---|
| PDF with a text layer | `pypdf` text per page, page number kept | prose chunks; lines that look like a table grid are also sent to the table store with their page | wrapped cells ("3 daysY es"), repeated page headers, "page 1 of 2" footers |
| PDF scan, or scanned page | no text layer is detected per page. With a vision model or OCR configured, the page image is read; without one the page is stored as **unreadable** with its page number | a page record marked `unreadable` | the half-scanned file: text pages are read, the scanned page is flagged, never guessed |
| Word (.docx) | `python-docx`: paragraphs with their heading path, and each Word table as a table | section chunks titled by heading path; tables to the table store | numbered clauses, tables inside the policy |
| Excel (.xlsx) | `openpyxl` with merged cells expanded; a header detector finds the header rows (one or two deep) and joins them ("Price / Each (USD)"); title rows, section rows ("FASTENERS"), subtotal rows ("Section count: 4") and total rows are tagged, not loaded as data | one SQLite table per sheet region, typed columns, each value keeping its cell address (`Stock!D7`) | merged two-row headers, "TBD" and "on request" in number columns (stored as not-stated, words kept), "$1,204.50" as text, notes sheets, units in headers ("Wt (lbs)") |
| CSV | Python `csv`, header detection as above, number parsing that keeps the printed text | SQLite table, value + printed text + row number | quoted commas, "1,250.00", blanks, "TBC" |
| Email (.eml) | standard `email` parser: headers (from, to, date, subject), body without quoted replies and signatures, attachments sent back through ingestion | one chunk per message, with sender and date as metadata | forwarded threads, ">" quoted text, a price stated in words ("nine cents") |
| Plain text contracts | split on numbered clauses | clause chunks with clause number | clause numbering in three different styles |

Reader (the OpenJetty file reader, MIT) solves the PDF and spreadsheet cases with a model and a schema.
OJ RAG copies its approach, not its code: the free path above needs no model, and Reader's own example
files are part of the test corpus.

**Every stored item keeps its address.** A chunk keeps `file, page or section, version date, source`. A
table value keeps `file, sheet, cell` (or `file, row, column` for CSV) and the words exactly as printed.
That address is what the answer cites.

## 4. Chunking: four strategies, compared on the same questions

Chunking applies only to prose. Tables never go through it (section 6).

| Strategy | How it cuts | Knobs tuned | Expected strength | Expected weakness |
|---|---|---|---|---|
| **A. Fixed size** | every N tokens, overlap O | N in {128, 256, 512}, O in {0, 15%} | simple, the usual baseline | cuts a clause or a table row in half |
| **B. Structure-aware** | one chunk per page section, heading path, clause or email message; long ones split at paragraph breaks | max length; whether the heading path is prefixed to the text | keeps a clause or a price line whole | uneven sizes |
| **C. Parent-child** | small child chunks (one sentence or one row line) are searched; the parent section is what the answerer reads | child size; parent size | precise retrieval, full context | more text sent to the model, so more cost |
| **D. Contextual header** | strategy B, plus a one-line header added to each chunk before indexing: file title, version date, section ("Brindlewick price list, effective 2026-11-01, page 2") | header template | separates near-identical versions, which plain chunks cannot | header text can dominate short chunks |

How each is tuned: on a **tuning split** of the questions (one third, fixed by question id before any
run), sweep the knobs, pick the setting with the best recall@5, then report every strategy on the
**held-out** two thirds only. The sweep grid and the chosen setting are written to METRICS.md. Tuning on
the questions we report would overstate the result.

## 5. Search: hybrid, then rerank

1. **Keyword search: BM25** over chunk text plus its header. It finds exact codes ("BW-1005", "MSA-002"),
   which vectors handle badly.
2. **Vector search.** Two settings, kept apart in every result:
   - *free local*: TF-IDF over word and character 3-grams (no model, no cost). It is a lexical proxy, not a
     neural embedding, and is labelled that way in every table.
   - *neural*: an embedding model, run only as a paid run approved through the controller.
3. **Fusion: reciprocal rank fusion** (score = sum of 1/(60 + rank) over both lists). No score
   calibration needed between BM25 and cosine.
4. **Rerank** the fused top 20 to a final top k (k in {3, 5, 10}):
   - *free*: a cross-check that boosts chunks containing every exact code and number in the question;
   - *model*: a small model scores each (question, chunk) pair 0 to 3; paid run.
5. **Metadata filters before search**, from the router's plan: source, file type, and version window
   ("latest", or a named date). This is what stops October and November prices from blending.

## 6. Structured data is queried, never chunked

Spreadsheets and CSVs go to SQLite, one table per sheet region, with typed columns and three extra
columns per value: the printed text, the cell address, and a `stated` flag (false for "TBD", "on
request", blanks). The **table agent**:

1. gets a card per table: file, sheet, title rows, column names with types, notes found inside the table, and
   the distinct values of short text columns (at most 200 per column), so a code like QH-0104 can be found by
   search; never the whole table (added in 0.2.0, replacing "five sample rows");
2. writes one SQL `SELECT` (read-only connection; anything else is refused by SQLite itself);
3. runs it and gets rows back with their cell addresses;
4. if the SQL fails, gets the error once and may write one corrected query; the attempt count is logged.

A sum over 300 rows is then exact, and each figure cites its cells. A question like "price of QH-0104"
returns the row with `stated = false` and printed text "TBD", so the answer is "not stated (the sheet
says TBD)", not a number.

## 7. The agents

| Agent | Input | Output (typed) | Model tier |
|---|---|---|---|
| **Router** | question, list of sources and tables | `{intents: [lookup, aggregate, compare, join], sources: [...], version: latest or date, sub_questions: [...]}` | small |
| **Retriever** (one per source) | sub-question, filters | top k chunks with addresses and scores | none (search code) |
| **Table agent** | sub-question, table schemas | SQL, rows, cell addresses | small or mid |
| **Comparer** | two versions of one document (picked by the router) | added, removed, changed items, each with both addresses | mid |
| **Answerer** | question, all evidence with ids | answer text where every figure is followed by `[e3]`; a list of parts it could not answer | mid or large |
| **Checker** | answer, evidence | two steps: code checks that every figure the answerer marked appears in the evidence it cites, and keeps any miss as a note in the trace only (fix 3: it cannot tell "14,590.00 USD" from 14,590.00 or a date written another way, so it never deletes); then a model call judges each sentence supported or not, and only those it judges unsupported are withdrawn | small |

The comparer works on typed rows for tables (a set difference on the key column, then value changes) and
on aligned sections for prose (clause 3 against clause 3), so "what changed" is computed, not recalled.

**Two configurations** (fix 3): *full* runs every agent above; *slim* runs the router, retrievers, table
agent and answerer, with no comparer and no checker. Both are measured; the one that does better on unseen
questions is kept and the other removed.

The **plain single-agent baseline** is one call: fixed-size chunks, top 5 by vector, "answer from this
context". Everything above is compared against it on the same questions.

## 8. Citations and "not on file"

- Evidence ids are assigned by code, not by the model. The answerer can only cite ids it was given.
- The checker confirms every number, date and code in the answer appears in the text of the evidence it
  cites. This is a string-level check on figures the model already marked, not a reading of meaning.
- When the evidence has no answer, the answerer must say **"Not on file"** and name what it searched.
  An unreadable scanned page is reported as such: "page 2 of the September list is a scan with no readable
  text".
- When sources disagree, both are given with their citations. The answer never picks one silently.

## 9. Metrics

Scored per question against a key written before any run ([eval/questions.jsonl](eval/questions.jsonl)):

| Metric | Definition | Needs a model to compute? |
|---|---|---|
| Retrieval recall@k | share of the key's required evidence items found in the top k | no |
| Answer correctness | every key value present and correct (numbers compared as numbers, within the unit) | no: compared to typed key values |
| Citation correctness | share of cited addresses that hold the cited figure; share of key evidence cited | no |
| Not-on-file accuracy | on absent-answer questions, share answered "not on file" | no |
| Invented-fact count | figures in answers that appear in no evidence and no key | no |
| Time per question | wall clock, per agent and total | no |
| Cost per question | input and output tokens times the published price of the model used | no |

Scoring is code comparing typed values; producing answers needs a model. Retrieval metrics for every
chunking strategy are free and run locally. Answer metrics need paid runs, which go through the controller
with the command, the model and an estimated cost before anything runs.

## 10. What this design deliberately does not do

- No knowledge graph. With typed tables and version filters it is not needed for these question types;
  it can be added later as one more retriever.
- No fine-tuned embeddings. The corpus is too small to train on honestly.
- No agent loops without a bound. Each agent runs once; the table agent may retry once on an SQL error.
