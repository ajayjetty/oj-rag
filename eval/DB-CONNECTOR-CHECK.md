# Database connector: read-only, Postgres, MySQL, SQL Server (and SQLite)

Owner's choice of first connectors (2026-12-06): a company database, then SharePoint. Free work. Written and
committed before any code change.

## What is built

1. **A sources file** (`--sources sources.json`) lists databases: a name, a dialect (`postgres`, `mysql`,
   `sqlserver`, `sqlite`), the name of an environment variable that holds the connection string (credentials
   are never written in the file), and the tables to read (optionally a schema).
2. **Read into typed tables.** For each listed table the connector reads its column list from the database's
   own catalogue (`information_schema.columns`, or `PRAGMA table_info` for SQLite) and its rows, and turns them
   into the same typed tables files become: number columns typed as numbers, everything else as text, every
   value with an address to cite. When the table has a primary key the address names it
   (`invoices[id=42].amount`), otherwise the row number. Each database table appears in the corpus as
   `db:<name>/<table>`, so governance domains can cover it (`"paths": ["db:erp/"]`).
3. **Never writes, three ways.** (a) The connector only ever sends statements it builds itself: catalogue
   SELECTs and `SELECT <columns> FROM <table>`; the model's SQL never reaches the company database, it runs on
   the local SQLite copy under the SELECT-only authorizer. (b) The session is set read-only where the database
   supports it: Postgres `SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY`, MySQL `SET SESSION
   TRANSACTION READ ONLY`, SQLite opened in read-only mode; SQL Server has no session switch, so the connection
   string should carry `ApplicationIntent=ReadOnly`. (c) The documents tell the company to connect with a
   database user that can only read.
4. **Drivers are optional extras** installed by the company: `psycopg` for Postgres, `PyMySQL` for MySQL,
   `pyodbc` for SQL Server. None is installed here; a missing driver gives a clear message. Installing one, or
   a database server, is a download that goes to the owner first.

Not in this change: incremental re-reads (the whole listed table is read on each run), views and stored
procedures, writing anything.

## Pass rule (free)

1. All existing tests pass, plus new ones:
   - a SQLite database file with two tables (one with a primary key) is read into typed tables; numbers are
     numbers, a NULL is "not stated", addresses name the primary key; `ojrag tables` and `sql` work on it;
   - the connection is read-only: a write through the connector's own connection fails;
   - for Postgres, MySQL and SQL Server, a recorded stand-in connection shows the exact statements sent: the
     read-only session command (Postgres, MySQL), catalogue SELECTs, and one `SELECT` per table; no other
     statement;
   - an unknown dialect, a missing environment variable and a missing driver each give a clear error;
   - governance: a domain on `db:<name>/` hides the database tables from users outside it.
2. With no sources file, nothing changes (dry-run ledger and evidence identical).

A live test against a real Postgres, MySQL or SQL Server needs a server (a download or a company test server)
and is not part of this change.
