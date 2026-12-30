"""SharePoint connector: Microsoft Graph, read-only, Sites.Selected, delta sync, file permissions
(docs/CONNECTORS.md).

Sign-in is the OAuth client-credentials flow; the app needs only the Graph application permission
Sites.Selected, so it can read only the sites a company admin grants it. After the token request, every call is a
GET. Files land in a local folder (default .ojrag/sharepoint/<name>/) and are read like any other files; the sync
state (delta link, content tags, SHA-256 per file, permissions, removed marks) is kept in state.json there.
Nothing is ever deleted: a file removed in SharePoint is marked removed and leaves the corpus; its copy stays.
"""
import hashlib
import json
import os
import urllib.parse
import urllib.request

GRAPH = "https://graph.microsoft.com/v1.0"
LOGIN = "https://login.microsoftonline.com"
STATE = "state.json"


def http_default(method, url, headers=None, data=None):
    """(status, body bytes) for one HTTPS request. Redirects (file downloads) are followed by urllib."""
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.status, r.read()


class SharePointSource:
    def __init__(self, name, tenant_id, client_id, client_secret, site_id, local_dir, drive_id=None,
                 http=http_default):
        self.name, self.site_id, self.drive_id = name, site_id, drive_id
        self.tenant_id, self.client_id, self.client_secret = tenant_id, client_id, client_secret
        self.local_dir = local_dir
        self.http = http
        self._token = None

    # -------------------------------------------------------------- requests
    def token(self):
        if self._token is None:
            body = urllib.parse.urlencode({"client_id": self.client_id, "client_secret": self.client_secret,
                                           "scope": "https://graph.microsoft.com/.default",
                                           "grant_type": "client_credentials"}).encode()
            status, raw = self.http("POST", f"{LOGIN}/{self.tenant_id}/oauth2/v2.0/token",
                                    {"Content-Type": "application/x-www-form-urlencoded"}, body)
            if status != 200:
                raise RuntimeError(f"SharePoint sign-in failed for '{self.name}' (HTTP {status})")
            self._token = json.loads(raw)["access_token"]
        return self._token

    def get(self, url, raw=False):
        status, body = self.http("GET", url if url.startswith("http") else GRAPH + url,
                                 {"Authorization": f"Bearer {self.token()}"}, None)
        if status != 200:
            raise RuntimeError(f"Graph GET {url} returned HTTP {status}")
        return body if raw else json.loads(body)

    # -------------------------------------------------------------- state
    def _state_path(self):
        return os.path.join(self.local_dir, STATE)

    def load_state(self):
        try:
            with open(self._state_path(), encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            return {"delta_link": None, "files": {}}

    def save_state(self, state):
        os.makedirs(self.local_dir, exist_ok=True)
        with open(self._state_path(), "w", encoding="utf-8") as f:
            json.dump(state, f, indent=1)

    # -------------------------------------------------------------- sync
    def _drive_base(self):
        return f"/drives/{self.drive_id}" if self.drive_id else f"/sites/{self.site_id}/drive"

    @staticmethod
    def _rel_path(item):
        parent = (item.get("parentReference") or {}).get("path", "")
        folder = parent.split("root:", 1)[1].strip("/") if "root:" in parent else ""
        return "/".join(p for p in (folder, item["name"]) if p)

    @staticmethod
    def _principals(perm_json):
        """Names a file is shared with: user emails, group and SharePoint-group display names."""
        out = set()
        for p in perm_json.get("value", []):
            grants = []
            if p.get("grantedToV2"):
                grants.append(p["grantedToV2"])
            grants += p.get("grantedToIdentitiesV2") or []
            for g in grants:
                for kind in ("user", "group", "siteUser", "siteGroup"):
                    who = g.get(kind)
                    if who:
                        out.add(who.get("email") or who.get("displayName") or who.get("id"))
        return sorted(x for x in out if x)

    def sync(self):
        """One delta sync. Returns {"downloaded": [...], "unchanged": [...], "removed": [...]}."""
        state = self.load_state()
        url = state["delta_link"] or f"{self._drive_base()}/root/delta"
        report = {"downloaded": [], "unchanged": [], "removed": []}
        by_id = {v["id"]: k for k, v in state["files"].items()}
        while url:
            page = self.get(url)
            for item in page.get("value", []):
                if "deleted" in item:
                    rel = by_id.get(item["id"])
                    if rel and not state["files"][rel].get("removed"):
                        state["files"][rel]["removed"] = True  # marked, never deleted
                        report["removed"].append(rel)
                    continue
                if "file" not in item:
                    continue  # folders and other items
                rel = self._rel_path(item)
                old = state["files"].get(rel)
                if old and old.get("ctag") == item.get("cTag") and not old.get("removed"):
                    report["unchanged"].append(rel)
                    continue
                drive = (item.get("parentReference") or {}).get("driveId")
                base = f"/drives/{drive}" if drive else self._drive_base()
                content = self.get(f"{base}/items/{item['id']}/content", raw=True)
                perms = self._principals(self.get(f"{base}/items/{item['id']}/permissions"))
                path = os.path.join(self.local_dir, "files", *rel.split("/"))
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "wb") as f:
                    f.write(content)
                state["files"][rel] = {"id": item["id"], "ctag": item.get("cTag"), "etag": item.get("eTag"),
                                       "sha256": hashlib.sha256(content).hexdigest(), "size": len(content),
                                       "modified": item.get("lastModifiedDateTime"), "permissions": perms,
                                       "removed": False}
                by_id[item["id"]] = rel
                report["downloaded"].append(rel)
            url = page.get("@odata.nextLink")
            if not url:
                state["delta_link"] = page.get("@odata.deltaLink")
        self.save_state(state)
        return report

    def documents(self):
        """Docs for the current (not removed) files, named sharepoint:<name>/<path>, with their permissions."""
        from ..ingest import READERS
        state = self.load_state()
        docs, perms = [], {}
        for rel, info in sorted(state["files"].items()):
            if info.get("removed"):
                continue
            ext = os.path.splitext(rel)[1].lower()
            if ext not in READERS:
                continue
            path = os.path.join(self.local_dir, "files", *rel.split("/"))
            name = f"sharepoint:{self.name}/{rel}"
            try:
                d = READERS[ext](path, name)
            except Exception as e:  # noqa: BLE001  one bad file never stops the corpus
                from ..ingest import Block, Doc
                d = Doc(name, ext.lstrip("."))
                d.blocks.append(Block(name, "file", f"{name} could not be read ({type(e).__name__}: {e}).",
                                      unreadable=True))
            d.sha256 = info.get("sha256") or ""
            if not d.sha256 and os.path.isfile(path):
                with open(path, "rb") as f:
                    d.sha256 = hashlib.sha256(f.read()).hexdigest()
            docs.append(d)
            perms[name] = info.get("permissions", [])
        return docs, perms


def from_config(entry, http=http_default):
    for k in ("name", "tenant_id_env", "client_id_env", "client_secret_env", "site_id"):
        if k not in entry:
            raise ValueError(f"sharepoint entry needs '{k}'")
    vals = {}
    for k in ("tenant_id_env", "client_id_env", "client_secret_env"):
        v = os.environ.get(entry[k])
        if not v:
            raise SystemExit(f"Set the environment variable {entry[k]} for SharePoint source '{entry['name']}' "
                             "(credentials are never read from the sources file).")
        vals[k] = v
    return SharePointSource(entry["name"], vals["tenant_id_env"], vals["client_id_env"], vals["client_secret_env"],
                            entry["site_id"], entry.get("local_dir", os.path.join(".ojrag", "sharepoint", entry["name"])),
                            entry.get("drive_id"), http)
