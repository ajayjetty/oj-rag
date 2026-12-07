# Connectors

Besides a folder of files, OJ RAG can read a company database and SharePoint. Both are read-only. They are
listed in a **sources file**, and every credential comes from an environment variable named there, never from
the file itself.

```json
{
  "databases": [
    {"name": "erp", "dialect": "postgres", "dsn_env": "OJRAG_ERP_DSN", "schema": "public",
     "tables": ["invoices", "customers"]}
  ],
  "sharepoint": [
    {"name": "hr", "site_id": "<site id>", "tenant_id_env": "OJRAG_SP_TENANT",
     "client_id_env": "OJRAG_SP_CLIENT", "client_secret_env": "OJRAG_SP_SECRET"}
  ]
}
```

```bash
ojrag files --corpus <folder> --sources sources.json
```

## Status

| Connector | Status | Tested how | Not yet tested |
|---|---|---|---|
| Database: SQLite | **Built** | Free tests on a real SQLite file: typed tables, primary-key citations, a write refused | |
| Database: Postgres, MySQL, SQL Server | **Built** | Free tests with a stand-in connection that records every statement sent: the read-only session command, catalogue SELECTs, one SELECT per table, nothing else | Against a live server (needs a server and its driver: a download that goes to the owner first) |
| SharePoint (Microsoft Graph) | **Built** | Free tests with stand-in Graph responses written in the shape of Microsoft's documented responses: sign-in, two delta pages, a folder, two files, a changed file, a deleted file, permissions | Against a live Microsoft 365 tenant (steps below) |

## Database connector

| | |
|---|---|
| Dialects | `postgres`, `mysql`, `sqlserver`, `sqlite` |
| Drivers | Installed by you: `pip install ".[postgres]"` (psycopg), `".[mysql]"` (PyMySQL), `".[sqlserver]"` (pyodbc plus Microsoft's ODBC driver). SQLite needs none |
| Connection string | In the environment variable named by `dsn_env`. Postgres and SQL Server: the driver's usual string. MySQL: `mysql://user:password@host:3306/database`. SQLite: a file path |
| What it reads | The listed tables, whole, on each command; columns and types from the database's own catalogue |
| How tables appear | As typed tables named `db:<name>/<table>`; a value's address names the primary key, for example `invoices[id=42].amount` |
| Governance | A domain path such as `"db:erp/"` covers the database's tables (docs/GOVERNANCE.md) |

**It never writes, for three reasons.** First, it only sends statements it builds itself: catalogue SELECTs and
`SELECT <columns> FROM <table>`. The model's SQL never reaches your database; it runs on OJ RAG's local copy,
where SQLite refuses anything but SELECT. Second, the session is switched to read-only where the database
allows it (Postgres, MySQL; SQLite is opened read-only). SQL Server has no such switch, so add
`ApplicationIntent=ReadOnly` to its connection string. Third, **connect with a database user that can only
read**: that is your own control, and the strongest one.

Not done: reading only changed rows (each command reads the listed tables in full), views, stored procedures.

## SharePoint connector

| | |
|---|---|
| API | Microsoft Graph v1.0 |
| Sign-in | As an application (OAuth client credentials) with the Graph application permission **Sites.Selected**: the app can read only the sites an admin grants it |
| Requests | One sign-in request, then GET only. Nothing in SharePoint is created, changed or deleted |
| Sync | `ojrag sync --sources sources.json`. The first run lists the site's document library and downloads the files; the delta link is saved, so later runs fetch only what changed. A file whose content tag did not change is not downloaded again |
| Deleted files | Marked removed in the local state and left out of the corpus. The local copy is kept: OJ RAG deletes nothing |
| Where files go | `.ojrag/sharepoint/<name>/files/`, with `state.json` holding the delta link and, per file, its content tag, SHA-256, size, date and permissions |
| How files appear | As `sharepoint:<name>/<path in the library>`, read like any other file |
| Permissions | For each file, the names it is shared with (user emails, group and SharePoint-group names). With governance, a user must pass both the domain rule and the file's own permissions; list each user's email or group names next to their groups in the domains file |

Not done: putting SharePoint files in the stored index (docs/FRESHNESS.md; their SHA-256 is in their own sync
state, and the downloaded files are read in full on each command), several sites per entry (use one entry per site), lists and pages
(only the document library's files).

### Steps for a live test (the owner does these; Claude never creates an account)

Written from Microsoft's documentation; not yet walked through on a live tenant.

1. **Create a Microsoft 365 test tenant yourself**, separate from any real company data (for example a trial
   of a Microsoft 365 business plan). Use only made-up documents in it.
2. In that tenant, **create a SharePoint team site** (for example "OJ RAG Test") and upload a few made-up
   files: a PDF, a Word file, an Excel sheet. Share one of them with a single test user only, so the
   permissions check has something to show.
3. **Register an application** in the Microsoft Entra admin center: App registrations, New registration, name
   "OJ RAG test", single tenant. Note the **Application (client) ID** and the **Directory (tenant) ID**.
4. In that app: API permissions, Add a permission, Microsoft Graph, **Application permissions**, choose
   **Sites.Selected**, then **Grant admin consent**.
5. In that app: Certificates and secrets, **New client secret**. Copy the secret value once; it is shown only
   when created.
6. **Find the site id**: in Graph Explorer, signed in as the tenant admin, run
   `GET https://graph.microsoft.com/v1.0/sites/<yourtenant>.sharepoint.com:/sites/<site-name>` and copy `id`.
7. **Grant the app read access to that one site**: in Graph Explorer (the admin needs a permission that can
   manage site permissions, such as Sites.FullControl.All, for this one call), run
   `POST https://graph.microsoft.com/v1.0/sites/<site id>/permissions` with the body
   `{"roles": ["read"], "grantedToIdentities": [{"application": {"id": "<client id>", "displayName": "OJ RAG test"}}]}`.
8. On the machine running OJ RAG, set the three environment variables named in the sources file to the tenant
   id, client id and client secret, and put the site id in the sources file.
9. Run `ojrag sync --sources sources.json`, then `ojrag files --corpus <folder> --sources sources.json`.
   Expected: the site's files listed as `sharepoint:<name>/...`.
10. Change one file in SharePoint and run `ojrag sync` again: expected "1 downloaded"; the others unchanged.

The live test makes no model calls; asking questions about the synced files afterwards costs the usual
amount per question.
