# Ontology layer: a starter from the corpus, corrected by the business's experts

Owner's plan item 2, 2026-12-07. Free work. Written and committed before any code change.

## What is built

1. **A starter generated from the corpus by structure** (no model): (a) types: each code family (the letters
   before the dash in codes such as BW-1005, QH-0101, MSA-002) and each short text column's name (Customer,
   Approver, Country), with examples and where they were found; (b) attributes: the number columns of a table,
   attached to that table's key column (the first text column whose values are all different); (c) relations:
   the key column to each other text column of the same table ("Invoice" with "Customer"); (d) terms: every
   section heading of the Word and text files and every table column name, with the files they appear in.
   Every item starts as **proposed**.
2. **A reviewed file** (`ontology.json`) that the business's experts edit: mark items confirmed or rejected,
   give a type a business label and definition, and list synonyms ("Item No.", "sku" and "Item / Code" are the
   same thing: a product code). Regenerating never overwrites an expert's edit and never deletes: new findings
   are added as proposed, and items no longer found are marked "not found in corpus".
3. **Use.** With `--ontology ontology.json`, `ojrag ask` adds the confirmed types, synonyms and relations to
   what the router reads. Without it, answers are unchanged. Whether it improves answers needs a paid run and is
   not claimed.
4. **When it is needed and when not** is written in docs/ONTOLOGY.md.

## Pass rule (free)

1. All existing tests pass, plus new ones on the test corpus: the starter has code-family types BW, QH, PV, MSA
   and INV with examples; column types Customer and Approver; a relation Invoice with Customer from the
   register; the terms include the heading "2. Payment terms"; every item is proposed; regenerating keeps an
   expert's confirmed status, label and synonyms and adds no duplicate; an item whose source is gone is marked
   "not found in corpus", not removed; without `--ontology` the router's prompt is unchanged; with it, confirmed
   synonyms appear in the prompt and rejected items do not.
