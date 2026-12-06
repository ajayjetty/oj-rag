# SharePoint connector: Microsoft Graph, read-only, Sites.Selected, delta, file permissions

Owner's choice (2026-12-06). Free work. Written and committed before any code change.

## What is built

1. **Sign-in as an application** with the OAuth client-credentials flow against Microsoft's token endpoint,
   using the Graph application permission **Sites.Selected**: the app can read only the sites a company admin
   explicitly grants it. Tenant id, client id and client secret come from environment variables named in the
   sources file; they are never written in a file.
2. **Read-only.** The connector only sends GET requests to Graph (and the one token POST). It never creates,
   changes or deletes anything in SharePoint.
3. **Only changed files** with Graph's delta query on the site's document library. The first run lists
   everything; the delta link is saved, and the next run asks only for what changed since. A changed file is
   downloaded again only when its content tag changed; a deleted file is marked removed in the local state
   (OJ RAG deletes nothing) and leaves the corpus. Each file's content hash (SHA-256) is stored, for the
   content-hash re-index (the freshness layer, which is planned and not part of this change; until it is
   built, the downloaded folder is read in full on each command).
4. **Keeps each file's permissions.** For each file, the connector reads who it is shared with (users by email,
   groups and SharePoint groups by name) and stores them. Governance then requires both: the company's domain
   rule (if a domain covers the file) and the file's own SharePoint permissions. A user's identities are listed
   in the domains file's `users` section next to their groups (for example their email address).
5. Files are kept in a local folder (default `.ojrag/sharepoint/<name>/`) and read like any other files.

## How it is tested here, and what is not

- Free tests with stand-in Graph responses written in the shape of Microsoft's documented responses (token,
  delta pages with a next link and a delta link, a folder, files, a deleted item, file content, permissions).
  They are not recordings from a live tenant.
- A live test needs a Microsoft 365 test tenant that the owner creates himself. The exact steps are written in
  docs/CONNECTORS.md. No account is created by Claude.

## Pass rule (free)

1. All existing tests pass, plus new ones with the stand-in responses:
   - only GET requests are sent to Graph, plus one token POST to Microsoft's sign-in endpoint;
   - the first sync follows the next link across two pages, downloads the two files, skips the folder, saves
     the delta link and each file's SHA-256 and permissions;
   - the second sync uses the saved delta link: an unchanged file (same content tag) is not downloaded again;
     a changed file is; a deleted file is marked removed and is no longer in the corpus, and its local copy and
     state record are kept;
   - governance: a user who passes the domain rule but is not in the file's SharePoint permissions cannot read
     it; a user who is in both can;
   - missing environment variables give a clear error.
2. With no SharePoint entry in the sources file, nothing changes.
