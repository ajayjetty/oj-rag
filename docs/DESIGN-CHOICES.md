# Design choices, in plain words

**Why tables go into a database instead of being cut into text.** A sum over 3,223 order lines cannot be
done by reading five pieces of text. A database query adds every row exactly and says which cells it used.

**Why several agents instead of one.** Each job (deciding where to look, querying tables, comparing
versions, writing, checking) gets a short prompt and its own tools. Each step's output is saved, so when an
answer is wrong we can see which step went wrong.

**Why keyword search and vector search together.** Codes like BW-1005 are found by exact words; questions
phrased differently from the document are found by meaning. Merging the two lists by rank needs no tuning.

**Why every chunk keeps its file, page and version date.** The October and November price lists are almost
the same text. Without the date attached, search returns both and the answer mixes them.

**Why "not on file" is a required answer.** When a price says TBD or a page is a scan, the correct answer
is to say so. A figure that is not in the files is counted as an invented fact.

**Why the questions were written before the system.** Writing them after would let the system's behaviour
shape the key. The commit date of `eval/questions.jsonl` is earlier than any run.

**Why tuning and reporting use different questions.** Picking the best chunk size on the same questions we
report would make the result look better than it is.

**Why a table card lists the values of short text columns.** Search must find the right table before the
table agent can query it. A card with only column names cannot be found by a code like QH-0104; listing the
distinct codes and names (up to 200 per column) fixes that without putting the whole table in front of a model.

**Why the search mode is chosen on the tune questions even when the test questions disagree.** Picking the
setting that wins on the test questions would make the published figure look better than a new question
would see. Both results are published; a larger question set will settle it.
