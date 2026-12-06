"""Database connector: read-only, into typed tables (docs/CONNECTORS.md).

The connector only sends statements it builds itself (catalogue SELECTs and one SELECT per listed table); the
model's SQL never reaches the company database, it runs on OJ RAG's local SQLite copy under the SELECT-only
authorizer. Where the database supports it, the session is also switched to read-only.
"""
import datetime
import decimal
import os
import sqlite3

from ..ingest import Doc, Table

READ_ONLY_SESSION = {
    "postgres": "SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY",
    "mysql": "SET SESSION TRANSACTION READ ONLY",
    "sqlserver": None,   # no session switch: use ApplicationIntent=ReadOnly and a read-only user
    "sqlite": None,      # opened with mode=ro
}
DRIVERS = {"postgres": ("psycopg", "pip install 'psycopg[binary]'"),
           "mysql": ("pymysql", "pip install PyMySQL"),
           "sqlserver": ("pyodbc", "pip install pyodbc (and Microsoft's ODBC driver for SQL Server)")}


def _q(dialect, name):
    if dialect == "mysql":
        return "`" + name.replace("`", "``") + "`"
    if dialect == "sqlserver":
        return "[" + name.replace("]", "]]") + "]"
    return '"' + name.replace('"', '""') + '"'


def connect(dialect, dsn):
    """A DB-API connection for `dialect`, opened read-only where the driver allows."""
    if dialect == "sqlite":
        path = dsn[len("sqlite:///"):] if dsn.startswith("sqlite:///") else dsn
        return sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    if dialect not in DRIVERS:
        raise ValueError(f"unknown database dialect '{dialect}': use postgres, mysql, sqlserver or sqlite")
    module, how = DRIVERS[dialect]
    try:
        drv = __import__(module)
    except ImportError:
        raise SystemExit(f"The {dialect} connector needs the {module} driver: {how}")
    if dialect == "postgres":
        return drv.connect(dsn)
    if dialect == "mysql":
        from urllib.parse import urlparse
        u = urlparse(dsn)
        return drv.connect(host=u.hostname, port=u.port or 3306, user=u.username, password=u.password,
                           database=u.path.lstrip("/"))
    return drv.connect(dsn)


def _columns(con, dialect, table, schema):
    """[(column name, declared type)] and the primary-key columns, from the database's own catalogue."""
    cur = con.cursor()
    if dialect == "sqlite":
        cur.execute(f"PRAGMA table_info({_q(dialect, table)})")
        rows = cur.fetchall()
        cols = [(r[1], (r[2] or "").lower()) for r in rows]
        pk = [r[1] for r in sorted(rows, key=lambda r: r[5]) if r[5]]
        return cols, pk
    p = "%s" if dialect in ("postgres", "mysql") else "?"
    sch = schema or {"postgres": "public", "mysql": None, "sqlserver": "dbo"}[dialect]
    where = f"table_name = {p}" + (f" AND table_schema = {p}" if sch else "")
    args = (table, sch) if sch else (table,)
    cur.execute(f"SELECT column_name, data_type FROM information_schema.columns WHERE {where} "
                f"ORDER BY ordinal_position", args)
    cols = [(r[0], (r[1] or "").lower()) for r in cur.fetchall()]
    cur.execute("SELECT kcu.column_name FROM information_schema.table_constraints tc "
                "JOIN information_schema.key_column_usage kcu ON tc.constraint_name = kcu.constraint_name "
                f"AND tc.table_name = kcu.table_name WHERE tc.constraint_type = 'PRIMARY KEY' AND tc.{where} "
                "ORDER BY kcu.ordinal_position", args)
    pk = [r[0] for r in cur.fetchall()]
    return cols, pk


def _value(v):
    """(number or None, printed text) for one database value."""
    if v is None:
        return None, ""
    if isinstance(v, bool):
        return None, "true" if v else "false"
    if isinstance(v, (int, float, decimal.Decimal)):
        return float(v), str(v)
    if isinstance(v, (datetime.date, datetime.datetime, datetime.time)):
        return None, v.isoformat()
    if isinstance(v, bytes):
        return None, f"({len(v)} bytes)"
    return None, str(v)


def read_database(name, dialect, con, tables, schema=None):
    """One Doc per listed table, named db:<name>/<table>, holding one typed Table. `con` is a DB-API
    connection."""
    stmt = READ_ONLY_SESSION.get(dialect)
    if stmt:
        con.cursor().execute(stmt)
    docs = []
    for table in tables:
        cols, pk = _columns(con, dialect, table, schema)
        if not cols:
            raise ValueError(f"table '{table}' not found in database '{name}'")
        names = [c for c, _ in cols]
        src = (_q(dialect, schema) + "." if schema else "") + _q(dialect, table)
        cur = con.cursor()
        cur.execute(f"SELECT {', '.join(_q(dialect, c) for c in names)} FROM {src}")
        rows = []
        for i, r in enumerate(cur.fetchall(), 1):
            key = ", ".join(f"{k}={r[names.index(k)]}" for k in pk) if pk else f"row {i}"
            row = {"_section": "", "_row": i}
            for c, v in zip(names, r):
                num, text = _value(v)
                row[c] = {"value": num, "text": text, "cell": f"{table}[{key}].{c}", "stated": v is not None}
            rows.append(row)
        file = f"db:{name}/{table}"
        doc = Doc(file, "database")
        doc.tables.append(Table(file, table, [f"Database {name}, table {table}" + (f" (schema {schema})" if schema else "")],
                                names, rows))
        docs.append(doc)
    return docs


def from_config(entry):
    """Docs for one database entry of a sources file: {name, dialect, dsn_env, tables, schema?}."""
    for k in ("name", "dialect", "dsn_env", "tables"):
        if k not in entry:
            raise ValueError(f"database entry needs '{k}'")
    dsn = os.environ.get(entry["dsn_env"])
    if not dsn:
        raise SystemExit(f"Set the environment variable {entry['dsn_env']} to the connection string for "
                         f"database '{entry['name']}' (credentials are never read from the sources file).")
    con = connect(entry["dialect"], dsn)
    try:
        return read_database(entry["name"], entry["dialect"], con, entry["tables"], entry.get("schema"))
    finally:
        con.close()
