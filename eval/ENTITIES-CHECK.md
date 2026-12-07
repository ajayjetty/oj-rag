# Entity resolution across sources

Owner's plan item, 2026-12-07 (through the orchestrator). Free work. Written and committed before any code
change.

## What is built

1. **Mentions, found by structure, not by meaning.** (a) Codes: identifiers shaped like letters, a dash and
   digits (BW-1005, MSA-002, INV-1001), in any text block or table cell. (b) Values of short text columns in
   tables (at most 200 distinct values), with the column name kept as the role (for example "Customer").
   (c) Email senders: the display name and the domain from the From header. Each mention keeps its file and
   place.
2. **Entities.** Mentions identical after normalising case, spaces and punctuation are one entity. Code never
   decides that two different spellings are the same thing: when one name's words begin the other's
   ("Brindlewick" and "Brindlewick Supply"), or an email domain matches a name's first word, the pair is listed
   as a **proposed** merge only.
3. **Merges are made by people (or, later, by a model run the owner approves), recorded and reversible.** A
   reviewed file (`entities.json`) holds the confirmed merges. `ojrag entities merge` and `ojrag entities
   unmerge` change it and append a line to an append-only log (`entities-log.jsonl`) with who, when and what;
   unmerging appends, never erases.
4. **Use.** `ojrag entities --corpus <folder>` lists entities, their spellings, the files they appear in, and
   the proposals. With `--entities entities.json`, `ojrag ask` adds the entities found in two or more files to
   the catalogue the router reads. Without it, answers are unchanged. Whether it improves answers needs a paid
   run and is not claimed.

Not in this change: finding names inside running prose (a model's job; a paid extractor is not run), merging
by model.

## Pass rule (free)

1. All existing tests pass, plus new ones on the test corpus: BW-1005 is one entity found in the October list,
   the survey and the Quorrin export; MSA-002 is found in the contract and the Legal Desk email; the customer
   "Made-up Builders Ltd" comes from the register's Customer column; "Brindlewick" and "Brindlewick Supply" are
   proposed, not merged; a merge joins them and logs one line; an unmerge splits them again and logs a second
   line; the log is never rewritten; without `--entities` the dry-run ledger is unchanged.

## Correction to the pass rule (2026-12-07, before any test ran)

Two examples above were wrong about the corpus, found when the code first ran on it: the Legal Desk email
does not contain "MSA-002" (it says "the Thornbury supply contract"), and "Brindlewick Supply" never appears as
a structured mention (only inside prose, which this change does not read). They are replaced by examples that
are in the files: **BW-2003** is one entity found in the October list and Brindlewick's email; and the email
domain **"quorrin"** and the sender name **"Quorrin Hardware"** are proposed, not merged. The rest of the rule
is unchanged. Dates (2026-10-15 and similar) are also left out of mentions, as they are values, not entities.
