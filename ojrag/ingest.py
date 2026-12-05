"""Ingestion: every file becomes prose blocks (with an address) and/or tables (typed, with cell addresses).

No model is used here. Structure is found from layout (merged cells, empty cells, numeric cells, headings),
never from the meaning of words.
"""
import csv
import email
import email.policy
import os
import re
from dataclasses import dataclass, field

import docx
import openpyxl
import pypdf


@dataclass
class Block:
    """A unit of prose with its address. Chunkers cut blocks; they never merge across files."""
    file: str            # path relative to the corpus root
    loc: str             # "p2", "section: 3. Insurance", "message", "line 4"
    text: str
    heading: str = ""    # heading path or title line, used by strategy D and B's prefix
    doc_title: str = ""  # first lines of the document, as printed
    page: int = 0
    unreadable: bool = False


@dataclass
class Table:
    file: str
    sheet: str
    title_rows: list     # rows above the header, as printed
    columns: list        # joined header names
    rows: list           # list of dict: col -> {"value", "text", "cell", "stated"}; plus "_section", "_row"
    notes: list = field(default_factory=list)  # one-cell rows inside the region (section counts, totals text)


@dataclass
class Doc:
    file: str
    kind: str
    blocks: list = field(default_factory=list)
    tables: list = field(default_factory=list)


NUM = re.compile(r"^\s*\$?\s*-?[\d,]*\.?\d+\s*$")


def parse_number(v):
    """A cell is a number if the spreadsheet stored it as one, or its printed text is only a number
    (with an optional $ and thousands commas). Anything else is kept as text and marked not a number."""
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str) and NUM.match(v) and any(ch.isdigit() for ch in v):
        try:
            return float(v.replace("$", "").replace(",", "").strip())
        except ValueError:
            return None
    return None


# ---------------------------------------------------------------- PDF
def read_pdf(path, rel):
    d = Doc(rel, "pdf")
    r = pypdf.PdfReader(path)
    title = ""
    for i, page in enumerate(r.pages, 1):
        text = (page.extract_text() or "").strip()
        if i == 1 or not title:
            title = " ".join(text.splitlines()[:2])
        if not text:
            d.blocks.append(Block(rel, f"p{i}", f"Page {i} of {rel} has no text layer (a scan). It was not read.",
                                  doc_title=title, page=i, unreadable=True))
        else:
            d.blocks.append(Block(rel, f"p{i}", text, doc_title=title, page=i))
    return d


# ---------------------------------------------------------------- DOCX
def read_docx(path, rel):
    d = Doc(rel, "docx")
    doc = docx.Document(path)
    title = ""
    heading = ""
    buf = []

    def flush():
        if buf:
            d.blocks.append(Block(rel, f"section: {heading or 'top'}", "\n".join(buf), heading=heading, doc_title=title))
            buf.clear()

    body = doc.element.body
    tables = iter(doc.tables)
    paras = iter(doc.paragraphs)
    tcount = 0
    for child in body.iterchildren():
        tag = child.tag.split("}")[1]
        if tag == "p":
            p = next(paras)
            style = p.style.name if p.style is not None else ""
            if not p.text.strip():
                continue
            if style.startswith("Heading 1") or style == "Title":
                flush()
                title = p.text.strip() if not title else title
                heading = p.text.strip()
            elif style.startswith("Heading"):
                flush()
                heading = p.text.strip()
            else:
                if not title:
                    title = p.text.strip()
                buf.append(p.text.strip())
        elif tag == "tbl":
            t = next(tables)
            tcount += 1
            grid = [[c.text.strip() for c in row.cells] for row in t.rows]
            # A Word table is short: it is both a prose block (so the policy reads whole) and a table.
            buf.append("\n".join(" | ".join(r) for r in grid))
            cols = grid[0]
            rows = []
            for ri, r in enumerate(grid[1:], 2):
                rows.append({**{c: {"value": parse_number(v), "text": v, "cell": f"table{tcount} r{ri}c{ci+1}",
                                    "stated": v != ""} for ci, (c, v) in enumerate(zip(cols, r))},
                             "_section": heading, "_row": ri})
            d.tables.append(Table(rel, f"table{tcount} in '{heading}'", [title], cols, rows))
    flush()
    # The doc title line for strategy D: the heading plus the first paragraph (version line), as printed.
    first = next((b.text.split("\n")[0] for b in d.blocks), "")
    for b in d.blocks:
        b.doc_title = f"{title}. {first}"
    return d


# ---------------------------------------------------------------- EMAIL
def read_eml(path, rel):
    d = Doc(rel, "email")
    with open(path, "rb") as f:
        m = email.message_from_binary_file(f, policy=email.policy.default)
    body = m.get_body(preferencelist=("plain",)).get_content()
    head = f"Email from {m['From']} to {m['To']}, {m['Date']}, subject: {m['Subject']}"
    # Lines starting with ">" are quoted earlier mail; kept, in their own block, so they are searchable
    # but never mistaken for the sender's own words.
    own = "\n".join(l for l in body.splitlines() if not l.startswith(">")).strip()
    quoted = "\n".join(l[1:].strip() for l in body.splitlines() if l.startswith(">")).strip()
    d.blocks.append(Block(rel, "message", own, heading=head, doc_title=head))
    if quoted:
        d.blocks.append(Block(rel, "quoted earlier message", quoted, heading=head + " (quoted)", doc_title=head))
    return d


# ---------------------------------------------------------------- TXT (contracts)
def read_txt(path, rel):
    d = Doc(rel, "text")
    with open(path, encoding="utf-8") as f:
        lines = [l.rstrip() for l in f.read().splitlines()]
    title = " ".join(l for l in lines[:2] if l)
    for i, l in enumerate(lines, 1):
        if l.strip():
            d.blocks.append(Block(rel, f"line {i}", l.strip(), doc_title=title))
    return d


# ---------------------------------------------------------------- SHEETS
def _grid_xlsx(ws):
    """Values with merged cells expanded: every cell of a merged range takes the top-left value."""
    grid = [[c.value for c in row] for row in ws.iter_rows()]
    merged_from = {}
    for rng in ws.merged_cells.ranges:
        v = ws.cell(rng.min_row, rng.min_col).value
        for r in range(rng.min_row, rng.max_row + 1):
            for c in range(rng.min_col, rng.max_col + 1):
                if r - 1 < len(grid) and c - 1 < len(grid[r - 1]):
                    grid[r - 1][c - 1] = v
                    merged_from[(r, c)] = (rng.min_row, rng.min_col, rng.max_col - rng.min_col + 1)
    return grid, merged_from


def _filled(v):
    return v is not None and not (isinstance(v, str) and v.strip() == "")


def build_table(rel, sheet, grid, merged_from, addr):
    """Find title rows, header rows (one or two deep), data rows, section rows and note rows by layout.

    - Cells expanded from one merged range count as one cell.
    - A data row has at least one numeric cell and fills at least half the width.
    - The header is the last row before the first data row that fills at least half the width; the row
      above it joins in when it comes from a merged range spanning several columns (a two-row header).
    - Rows above the header are title rows.
    - Inside the data region, a row with exactly one filled cell is a section label (if in the first
      column) or a note (anywhere else). Empty rows are skipped.
    """
    width = max((len(r) for r in grid), default=0)

    def cells(i):
        """Filled cells of row i as (col, value), with a merged range reduced to its first cell."""
        out, seen = [], set()
        for c, v in enumerate(grid[i]):
            if not _filled(v):
                continue
            origin = merged_from.get((i + 1, c + 1))
            if origin and origin[2] > 1:
                if origin in seen:
                    continue
                seen.add(origin)
            out.append((c, v))
        return out

    first_data = None
    for i in range(len(grid)):
        cs = cells(i)
        if any(parse_number(v) is not None for _, v in cs) and len(cs) >= max(2, width // 2):
            first_data = i
            break
    if first_data is None:
        return None
    h = None
    for i in range(first_data - 1, -1, -1):
        if len(cells(i)) >= max(2, width // 2):
            h = i
            break
    if h is None:
        return None
    header_rows = [h]
    if h > 0:
        above = grid[h - 1]
        spans = [merged_from.get((h, c + 1)) for c in range(width)]
        if any(s and s[2] > 1 for s in spans) and sum(1 for v in above if _filled(v)) >= 2:
            header_rows = [h - 1, h]
    cols = []
    for c in range(width):
        parts = []
        for hr in header_rows:
            v = grid[hr][c] if c < len(grid[hr]) else None
            if _filled(v) and str(v).strip() not in parts:
                parts.append(str(v).strip())
        name = " / ".join(parts) or f"column {c+1}"
        while name in cols:
            name += " (2)"
        cols.append(name)
    title_rows = [" ".join(str(v) for _, v in cells(i)) for i in range(header_rows[0]) if cells(i)]
    rows, notes, section = [], [], ""
    for i in range(h + 1, len(grid)):
        r = grid[i]
        filled = cells(i)
        if not filled:
            continue
        if len(filled) == 1:
            c, v = filled[0]
            if c == 0:
                section = str(v)
            notes.append({"text": str(v), "cell": addr(i, c)})
            continue
        row = {"_section": section, "_row": i + 1}
        for c, name in enumerate(cols):
            v = r[c] if c < len(r) else None
            num = parse_number(v)
            row[name] = {"value": num, "text": "" if v is None else str(v), "cell": addr(i, c), "stated": _filled(v)}
        rows.append(row)
    return Table(rel, sheet, title_rows, cols, rows, notes)


def col_letter(c):
    s = ""
    c += 1
    while c:
        c, rem = divmod(c - 1, 26)
        s = chr(65 + rem) + s
    return s


def read_xlsx(path, rel):
    d = Doc(rel, "xlsx")
    wb = openpyxl.load_workbook(path, data_only=True)
    for ws in wb.worksheets:
        grid, merged = _grid_xlsx(ws)
        t = build_table(rel, ws.title, grid, merged, lambda i, c, s=ws.title: f"{s}!{col_letter(c)}{i+1}")
        if t:
            d.tables.append(t)
        else:
            # A sheet with no table shape (a notes sheet) is prose.
            text = "\n".join(" ".join(str(v) for v in r if _filled(v)) for r in grid if any(_filled(v) for v in r))
            if text:
                d.blocks.append(Block(rel, f"sheet {ws.title}", text, heading=f"sheet {ws.title}", doc_title=rel))
    return d


def read_csv(path, rel):
    d = Doc(rel, "csv")
    with open(path, newline="", encoding="utf-8") as f:
        grid = list(csv.reader(f))
    t = build_table(rel, "csv", grid, {}, lambda i, c: f"row {i+1}, col {col_letter(c)}")
    if t:
        d.tables.append(t)
    return d


READERS = {".pdf": read_pdf, ".docx": read_docx, ".eml": read_eml, ".txt": read_txt,
           ".xlsx": read_xlsx, ".csv": read_csv}


def ingest(root):
    docs = []
    for dirpath, _, files in sorted(os.walk(root)):
        for fn in sorted(files):
            ext = os.path.splitext(fn)[1].lower()
            if ext not in READERS:
                continue
            p = os.path.join(dirpath, fn)
            docs.append(READERS[ext](p, os.path.relpath(p, root)))
    return docs
