"""Chunking strategies. Each returns a list of Units: what is searched (`index_text`), what the answerer
reads (`read_text`), and the addresses covered (`addrs`: list of (file, loc, page, heading)).

Tables are never chunked: every strategy except the plain baseline adds one card unit per table.
Token counts use whitespace words as the measure (stated in METRICS.md).
"""
import re
from dataclasses import dataclass

from .tables import card, table_name


@dataclass
class Unit:
    uid: str
    file: str
    index_text: str
    read_text: str
    addrs: list          # [(file, loc, page, heading, sheet)]
    kind: str            # "prose" | "table"


def _addr(b):
    sheet = b.loc[len("sheet "):] if b.loc.startswith("sheet ") else ""
    return (b.file, b.loc, b.page, b.heading or b.loc.replace("section: ", ""), sheet)


def table_units(docs):
    out, i = [], 0
    for d in docs:
        for t in d.tables:
            name = table_name(t, i)
            text = card(t, name)
            heading = t.rows[0]["_section"] if t.rows and t.file.endswith(".docx") else ""
            out.append(Unit(f"T{i}", t.file, text, text, [(t.file, f"table {t.sheet}", 0, heading, t.sheet)], "table"))
            i += 1
    return out


def fixed(docs, size, overlap, with_tables=True):
    """A: every `size` words with `overlap` share repeated; addresses are the blocks the window touches."""
    out = []
    step = max(1, int(size * (1 - overlap)))
    for d in docs:
        words = []
        for b in d.blocks:
            for w in b.text.split():
                words.append((w, _addr(b)))
        for n, s in enumerate(range(0, max(1, len(words)), step)):
            win = words[s:s + size]
            if not win:
                break
            addrs = list(dict.fromkeys(a for _, a in win))
            text = " ".join(w for w, _ in win)
            out.append(Unit(f"{d.file}#A{n}", d.file, text, text, addrs, "prose"))
            if s + size >= len(words):
                break
    return out + (table_units(docs) if with_tables else [])


def _split_long(text, max_words):
    paras = [p for p in re.split(r"\n\s*\n|\n", text) if p.strip()]
    out, cur = [], []
    for p in paras:
        if cur and len(" ".join(cur).split()) + len(p.split()) > max_words:
            out.append("\n".join(cur))
            cur = []
        cur.append(p)
    if cur:
        out.append("\n".join(cur))
    return out


def structure(docs, max_words, prefix_heading):
    """B: one chunk per page, Word section, email message or contract line; long ones split at line breaks."""
    out = []
    for d in docs:
        for bi, b in enumerate(d.blocks):
            for pi, part in enumerate(_split_long(b.text, max_words)):
                idx = f"{b.heading}\n{part}" if prefix_heading and b.heading else part
                out.append(Unit(f"{d.file}#B{bi}.{pi}", d.file, idx, part, [_addr(b)], "prose"))
    return out + table_units(docs)


def contextual(docs, max_words, template):
    """D: strategy B plus a header naming the document, its version line and the place in it."""
    out = []
    for d in docs:
        for bi, b in enumerate(d.blocks):
            for pi, part in enumerate(_split_long(b.text, max_words)):
                if template == "full":
                    head = f"[{b.doc_title} | {d.file} | {b.loc}{' | ' + b.heading if b.heading else ''}]"
                else:
                    head = f"[{b.doc_title}]"
                out.append(Unit(f"{d.file}#D{bi}.{pi}", d.file, f"{head}\n{part}", f"{head}\n{part}", [_addr(b)], "prose"))
    return out + table_units(docs)


def parent_child(docs, child):
    """C: small children are searched; each child points to its parent block, which is what is read.
    Returned as child units with `read_text` = parent text; search code de-duplicates by parent."""
    out = []
    for d in docs:
        for bi, b in enumerate(d.blocks):
            if child == "line":
                kids = [l for l in b.text.splitlines() if l.strip()]
            else:  # window of `child` words
                ws = b.text.split()
                kids = [" ".join(ws[i:i + child]) for i in range(0, len(ws), child)] or [b.text]
            for ci, k in enumerate(kids):
                out.append(Unit(f"{d.file}#C{bi}.{ci}|parent={d.file}#{bi}", d.file, k, b.text, [_addr(b)], "prose"))
    return out + table_units(docs)


def flatten_for_baseline(docs):
    """The plain-RAG baseline reads tables as text: each row becomes 'column: value' lines, in order."""
    from .ingest import Block
    flat = []
    for d in docs:
        blocks = list(d.blocks)
        for t in d.tables:
            lines = [" ".join(t.title_rows)]
            for r in t.rows:
                lines.append("; ".join(f"{c}: {r[c]['text']}" for c in t.columns))
            blocks.append(Block(t.file, f"table {t.sheet}", "\n".join(lines), heading="", doc_title="",
                                page=0))
        flat.append(type(d)(d.file, d.kind, blocks, []))
    # Table blocks keep their sheet so the scorer can match a sheet address.
    for d in flat:
        for b in d.blocks:
            if b.loc.startswith("table "):
                b.loc = "sheet " + b.loc[len("table "):]
    return flat


def baseline(docs, size=512):
    return fixed(flatten_for_baseline(docs), size, 0.0, with_tables=False)
