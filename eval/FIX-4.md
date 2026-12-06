# Fix 4: checker context and rule, slim comparisons, and the code-review fixes

Orchestrator decision 2026-12-06: option 1 of eval/FIX-4-PROPOSAL.md, with the code-review fixes landed in the
same change. Written and committed before any code change. The paid development rerun waits for the owner's
yes.

## Changes, in the order they are built

1. **Security (review 1).** The table store gets a SQLite authorizer that allows only SELECT, reading
   columns and calling functions. Every other action is refused by SQLite itself: PRAGMA, ATTACH, writes,
   creating tables. Queries come from the model, which reads untrusted documents.
2. **Bad-file tolerance (review 10).** A file that fails to read no longer stops the corpus: it is recorded
   as unreadable with the reason, and `ojrag files` lists it. Email with only an HTML part is read from the
   HTML text; CSV and text files are read as UTF-8 (byte-order mark removed), then cp1252; an empty Word table
   is skipped.
3. **No silent CSV drops (review 8).** A CSV that does not form a table is kept as text, as sheets already
   are. Also: repeated Word table headers are de-duplicated (review 3), and a merged title right above a
   header no longer joins every column name (review 9).
4. **Column-name check (review 2).** A quoted name must be a column of a table the query itself names (or the
   table name, or an alias the query defines); comments are removed before the check. On Python 3.12 or newer
   SQLite's double-quoted-string mode is also switched off.
5. **Fix 4 A.** A query result passed as evidence carries its table's title rows and the notes found inside
   it.
6. **Fix 4 B.** The checker rule: supported when every fact in the sentence (figure, date, name, cell,
   source, sender) is stated in the cited evidence; a comparison, ranking, total or difference worked out
   from stated facts, or a restatement of the question's own terms, is supported; unsupported when it states
   a fact, cell, source or attribution the evidence does not give.
7. **Fix 4 C.** Slim: when the router names two files to compare, both files go into the evidence whole; no
   comparer call.
8. **Scorer v3 (reviews 4, 5, 14).** A flagged number counts as derived only when it equals one sum,
   difference, product or quotient of two numbers that both appear in the answer itself (the answer shows its
   working); otherwise it is invented. The system's own "N statements withdrawn" line is not scored. A cited
   evidence id that does not exist counts as a citation miss. A run of number words stops at punctuation.
9. **Smaller review items (6, 7, 11, 12, 13, 15).** Compare evidence uses the shared address function and the
   SQL evidence keeps its table's sheet; strict page pattern in the retrieval scorer; table cards built in
   linear time; out-of-range checker ids ignored; text key values matched as whole words; a half-written last
   line no longer breaks a resumed run; hybrid + rerank returns up to k results when k is above 20.

Not changed: retrieval settings, chunking, the router, the table agent's prompt, the answerer's rules, the
questions, the pass marks.

## Pass rule

Free checks:
1. All existing tests pass, plus new ones: PRAGMA, ATTACH and CREATE are refused; a corrupt PDF, an HTML-only
   email and a cp1252 CSV are read or recorded as unreadable without stopping the corpus; a CSV with no number
   is kept as text; a name from another table is refused; a comment with an apostrophe does not hide a name;
   the Word table with repeated headers keeps both values; scorer v3 classes "12" as invented when the answer
   does not show its operands, and "2 x 7.95 = 15.90" as derived.
2. The retrieval run is repeated; any change from METRICS.md is reported.
3. The fix 1 replay (saved queries of answer run 1) still returns q10 2.6, q11 8.9, q16 1730.0.

Paid development rerun (after the owner's yes; 42 questions, full and slim, scored with v3 and v2):
4. Full at least 41 of 42 under v3, 0 invented numbers under v3, "not on file" on all 10 absent questions.
5. Slim reported, no mark.
6. A failure stops the freeze again.
