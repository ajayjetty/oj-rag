"""Governance (enterprise edition): business-unit data domains and access rules (docs/GOVERNANCE.md).

A domains file, kept and reviewed by the company:

    {
      "unassigned": "hidden",                     # or "everyone": files in no domain
      "domains": [
        {"name": "purchasing", "owner": "Head of Purchasing",
         "paths": ["supplier-portal/", "purchasing-share/"], "readers": ["purchasing", "finance"]}
      ],
      "users": {"pat": ["purchasing", "pat@company.example"]}
    }

A user's list holds their groups and, for sources that keep their own permissions (SharePoint), the names
those sources use for them: their email address, or a group or SharePoint group display name.

A file belongs to the domain whose path matches it most specifically (longest prefix). The corpus for a
question is built only from the files the asking user may read, so a hidden file never reaches search, the
table store or the model. OJ RAG does not authenticate people: the calling application says who is asking.
"""
import json


class Policy:
    def __init__(self, data):
        self.data = data
        self.unassigned = data.get("unassigned", "hidden")
        if self.unassigned not in ("hidden", "everyone"):
            raise ValueError('"unassigned" must be "hidden" or "everyone"')
        self.domains = data.get("domains", [])
        for d in self.domains:
            for k in ("name", "paths", "readers"):
                if k not in d:
                    raise ValueError(f"domain {d.get('name', '?')} has no '{k}'")
        self.users = data.get("users", {})

    @classmethod
    def load(cls, path):
        with open(path, encoding="utf-8") as f:
            return cls(json.load(f))

    def domain_of(self, file):
        """The domain a corpus-relative file belongs to, or None."""
        best, length = None, -1
        for d in self.domains:
            for p in d["paths"]:
                p = p.lstrip("./")
                if (file == p or file.startswith(p.rstrip("/") + "/")) and len(p) > length:
                    best, length = d, len(p)
        return best

    def groups(self, user):
        return set(self.users.get(user, []))

    def can_read(self, user, file, source_permissions=None):
        """Both rules must pass: the domain rule (or the unassigned rule), and, for a file from a source that
        keeps its own permissions (SharePoint), the user must hold one of the names it is shared with."""
        d = self.domain_of(file)
        domain_ok = (self.unassigned == "everyone") if d is None else bool(self.groups(user) & set(d["readers"]))
        if source_permissions is None:
            return domain_ok
        return domain_ok and bool(self.groups(user) & set(source_permissions))

    def readable_domains(self, user):
        g = self.groups(user)
        return sorted(d["name"] for d in self.domains if g & set(d["readers"]))

    def describe(self, files):
        """(file, domain name or None, readers) for each file, for `ojrag domains`."""
        out = []
        for f in files:
            d = self.domain_of(f)
            out.append((f, d["name"] if d else None, d["readers"] if d else
                        (["everyone"] if self.unassigned == "everyone" else [])))
        return out
