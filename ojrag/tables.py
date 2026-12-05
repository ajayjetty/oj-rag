"""Table store: every table goes into SQLite with typed columns, its printed text and its cell address.

For each source column `c` there are three SQL columns: `c` (REAL when the column holds numbers, else TEXT),
`c__text` (as printed) and `c__cell` (address to cite). A cell that is blank, "TBD" or "on request" in a
number column has `c` NULL and its words kept in `c__text`.

The table agent (a model) reads `card()` and writes one read-only SELECT. The free retrieval runs only use
`card()` text, to measure whether search finds the right table.
"""
import re
import sqlite3

MAX_DISTINCT_IN_CARD = 200


def sql_name(s):
    n = re.sub(r"[^0-9a-zA-Z]+", "_", s).strip("_").lower()
    return n if n and not n[0].isdigit() else f"c_{n}"


def table_name(t, i):
    return sql_name(f"t{i}_{t.file.rsplit('/', 1)[-1].rsplit('.', 1)[0]}_{t.sheet}")[:60]


def numeric_columns(t):
    """A column is numeric when most of its stated cells parse as numbers."""
    out = set()
    for c in t.columns:
        stated = [r[c] for r in t.rows if r[c]["stated"]]
        if stated and sum(1 for v in stated if v["value"] is not None) > len(stated) / 2:
            out.add(c)
    return out


def load(tables, path=":memory:"):
    con = sqlite3.connect(path)
    names = []
    for i, t in enumerate(tables):
        name = table_name(t, i)
        nums = numeric_columns(t)
        cols = [(sql_name(c), c) for c in t.columns]
        ddl = ["_section TEXT", "_row INTEGER"]
        for sc, c in cols:
            ddl += [f'"{sc}" {"REAL" if c in nums else "TEXT"}', f'"{sc}__text" TEXT', f'"{sc}__cell" TEXT']
        con.execute(f'CREATE TABLE "{name}" ({", ".join(ddl)})')
        for r in t.rows:
            vals = [r["_section"], r["_row"]]
            for sc, c in cols:
                v = r[c]
                typed = v["value"] if c in nums else (v["text"] if v["stated"] else None)
                vals += [typed, v["text"], v["cell"]]
            con.execute(f'INSERT INTO "{name}" VALUES ({",".join("?" * len(vals))})', vals)
        names.append(name)
    con.commit()
    return con, names


def card(t, name):
    """What the router and table agent see about one table: where it came from, its title rows, columns
    with type, notes, and the distinct values of short text columns (a value index, so a code like
    QH-0104 can be found by search). Never the whole table."""
    nums = numeric_columns(t)
    lines = [f"Table {name} from {t.file}, sheet {t.sheet}, {len(t.rows)} rows."]
    lines += [f"Title: {x}" for x in t.title_rows]
    lines.append("Columns: " + "; ".join(f"{c} ({'number' if c in nums else 'text'})" for c in t.columns))
    sections = sorted({r["_section"] for r in t.rows if r["_section"]})
    if sections:
        lines.append("Sections: " + ", ".join(sections))
    lines += [f"Note in table: {n['text']} ({n['cell']})" for n in t.notes]
    for c in t.columns:
        if c in nums:
            continue
        vals = []
        for r in t.rows:
            v = r[c]["text"]
            if v and v not in vals:
                vals.append(v)
        if len(vals) <= MAX_DISTINCT_IN_CARD:
            lines.append(f"Values of {c}: " + "; ".join(vals))
    return "\n".join(lines)
