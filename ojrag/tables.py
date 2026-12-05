"""Table store: every table goes into SQLite with typed columns, its printed text and its cell address.

For each source column `c` there are three SQL columns, named from the header exactly as printed (fix 1):
`c` (REAL when the column holds numbers, else TEXT), `c__text` (as printed) and `c__cell` (address to cite). A cell that is blank, "TBD" or "on request" in a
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


def sql_columns(t):
    """(sql identifier, source column) pairs. The identifier is the printed header; a header that differs
    from an earlier one only by letter case gets " (2)", since SQLite names ignore case."""
    out, seen = [], set()
    for c in t.columns:
        ident = c
        while ident.lower() in seen or ident.lower() in ("_section", "_row"):
            ident += " (2)"
        seen.add(ident.lower())
        out.append((ident, c))
    return out


def q(ident):
    return '"' + ident.replace('"', '""') + '"'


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
        cols = sql_columns(t)
        ddl = ["_section TEXT", "_row INTEGER"]
        for sc, c in cols:
            ddl += [f'{q(sc)} {"REAL" if c in nums else "TEXT"}', f'{q(sc + "__text")} TEXT', f'{q(sc + "__cell")} TEXT']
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
    lines.append("SQL columns, quote exactly: " + "; ".join(f"{q(sc)} ({'number' if c in nums else 'text'})"
                                                         for sc, c in sql_columns(t))
                 + '. Each also has "<column>__text" (as printed) and "<column>__cell" (address).')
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


def identifiers(sql):
    """Double-quoted names in a query, and the aliases or CTE names it defines. String literals in single
    quotes are skipped. This reads SQL syntax only, never the meaning of words."""
    toks, i, n = [], 0, len(sql)
    while i < n:
        ch = sql[i]
        if ch == "'":
            j = i + 1
            while j < n and not (sql[j] == "'" and (j + 1 >= n or sql[j + 1] != "'")):
                j += 2 if sql[j] == "'" else 1
            i = j + 1
        elif ch == '"':
            j, buf = i + 1, []
            while j < n:
                if sql[j] == '"' and j + 1 < n and sql[j + 1] == '"':
                    buf.append('"'); j += 2
                elif sql[j] == '"':
                    break
                else:
                    buf.append(sql[j]); j += 1
            toks.append(("q", "".join(buf)))
            i = j + 1
        elif ch.isalnum() or ch == "_":
            j = i
            while j < n and (sql[j].isalnum() or sql[j] == "_"):
                j += 1
            toks.append(("w", sql[i:j]))
            i = j
        elif ch.isspace():
            i += 1
        else:
            toks.append(("p", ch))
            i += 1
    quoted = [v for k, v in toks if k == "q"]
    defined = set()
    for a, b in zip(toks, toks[1:]):
        if a[0] == "w" and a[1].upper() == "AS" and b[0] in ("q", "w"):
            defined.add(b[1].lower())
    for a, b, c in zip(toks, toks[1:], toks[2:]):
        if a[0] in ("q", "w") and b[0] == "w" and b[1].upper() == "AS" and c == ("p", "("):
            defined.add(a[1].lower())
    return quoted, defined


def unknown_identifiers(con, sql):
    """Quoted names in `sql` that are not a table, a column of any table, or an alias the query defines."""
    known = set()
    for (tname,) in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'"):
        known.add(tname.lower())
        for row in con.execute(f"PRAGMA table_info({q(tname)})"):
            known.add(row[1].lower())
    quoted, defined = identifiers(sql)
    return sorted({x for x in quoted if x.lower() not in known and x.lower() not in defined})
