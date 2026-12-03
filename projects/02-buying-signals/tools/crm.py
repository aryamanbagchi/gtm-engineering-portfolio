"""CRM adapter for the Signal-to-Pipeline Desk.

v1 uses LocalCRM only (Aryaman's decision, 16 Nov 2026): a SQLite table that mirrors
HubSpot's companies object. A HubSpot backend can be added behind the same interface
later; until then it refuses to construct.

Only company records with the properties below can be written. No contacts, notes,
tasks, emails or sequences: the adapter has no method for them.
"""
import hashlib
import json

PROPERTIES = (
    "name",
    "signal_desk_score",
    "signal_desk_top_signal",
    "signal_desk_signal_date",
    "signal_desk_angle_id",
    "signal_desk_evidence_url",
    "signal_desk_rule_version",
    "signal_desk_run_id",
)


class CRMError(ValueError):
    pass


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def diff_hash(diff):
    """Hash of everything the approver reviewed: run, backend and every op."""
    body = {k: diff[k] for k in ("run_id", "backend", "ops", "excluded") if k in diff}
    return hashlib.sha256(canonical(body).encode()).hexdigest()[:16]


def check_props(props):
    bad = sorted(set(props) - set(PROPERTIES))
    if bad:
        raise CRMError("Not a signal-desk company property: %s. Allowed: %s" % (", ".join(bad), ", ".join(PROPERTIES)))
    for k, v in props.items():
        if not isinstance(v, (str, int, float)) and v is not None:
            raise CRMError("Property %s must be text or a number." % k)


class LocalCRM:
    """Companies table keyed by normalised domain (HubSpot's company 'domain' property)."""
    name = "local"

    def __init__(self, db):
        self.db = db
        self.db.execute("CREATE TABLE IF NOT EXISTS crm_companies(domain TEXT PRIMARY KEY, props TEXT NOT NULL)")

    def get(self, domain):
        row = self.db.execute("SELECT props FROM crm_companies WHERE domain=?", (domain,)).fetchone()
        return json.loads(row[0]) if row else None

    def upsert(self, domain, props):
        check_props(props)
        current = self.get(domain)
        if current == props:
            return False
        self.db.execute("INSERT INTO crm_companies(domain, props) VALUES(?, ?) "
                        "ON CONFLICT(domain) DO UPDATE SET props=excluded.props", (domain, canonical(props)))
        return True

    def list(self):
        return {d: json.loads(p) for d, p in self.db.execute("SELECT domain, props FROM crm_companies ORDER BY domain")}


class HubSpotCRM:
    name = "hubspot"

    def __init__(self, *args, **kwargs):
        raise CRMError("The HubSpot backend is not enabled in v1 (LocalCRM only, decision of 16 Nov 2026).")


def backend(name, db):
    if name == "local":
        return LocalCRM(db)
    if name == "hubspot":
        return HubSpotCRM(db)
    raise CRMError("Unknown CRM backend: %s" % name)


def build_diff(crm, run_id, desired, excluded=None):
    """desired: {domain: props}. Returns a diff of create/update ops (unchanged records omitted). 'excluded' lists accounts
    above the line that are deliberately kept out (unverified domain, reject label) so the approver sees them; it is hashed."""
    ops = []
    for domain in sorted(desired):
        after = desired[domain]
        check_props(after)
        before = crm.get(domain)
        if before == after:
            continue
        ops.append({"op": "create" if before is None else "update", "domain": domain,
                    "before": before, "after": after})
    diff = {"run_id": run_id, "backend": crm.name, "ops": ops}
    if excluded is not None:
        diff["excluded"] = excluded
    diff["diff_hash"] = diff_hash(diff)
    return diff


def apply_diff(crm, diff):
    """Apply ops whose current state still equals 'before'. Ops already applied are skipped
    (idempotent). Any other drift refuses the whole diff before writing anything."""
    plan, skipped = [], []
    for op in diff["ops"]:
        current = crm.get(op["domain"])
        if current == op["after"]:
            skipped.append(op["domain"])
        elif current == op["before"]:
            plan.append(op)
        else:
            raise CRMError("CRM record for %s changed since the diff was made; re-run crm-propose." % op["domain"])
    for op in plan:
        crm.upsert(op["domain"], op["after"])
    return plan, skipped
