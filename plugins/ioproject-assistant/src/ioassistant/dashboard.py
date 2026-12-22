"""The Sprint Dashboard's team snapshot: a live Ardoq pull (collector-org's org_teams.json) as the file the dashboard reads
when a viewer has no Ardoq connector (its `orgsnap` dataset). The dashboard itself is a separate artifact, not part of the
plugin; this module only builds the file and names the artifact to update."""
from __future__ import annotations

import json
from pathlib import Path

from . import orgteams

# the roster's team names (Ardoq reporting lines) and the dashboard's labels: the same names everywhere (report, leadership
# updates, dashboard). Calvin Cochran's team is "SRE Tier 2" and Maarten Broekman's is "SRE Tier 3"; the dashboard used to
# call them "SRE Cloud" and "SRE Project" (LEGACY_TEAM_LABELS, still understood by the page for an older saved snapshot).
ORG_TEAM_LABELS = {"DBA": "DBA", "Network": "Network", "SRE Tier 2": "SRE Tier 2", "SRE Tier 3": "SRE Tier 3"}
LEGACY_TEAM_LABELS = {"SRE Cloud": "SRE Tier 2", "SRE Project": "SRE Tier 3"}
# the dashboard artifacts (dashboards/sprint-retro/config.json): PROD for runs from main, DEV for DEV_ runs
ARTIFACTS = {
    "prod": {"slug": "b265bd54-a734-4590-98a1-3083363936a5", "url": "https://claude.ai/artifact/P2hUi4WiYpLAxUCBazTBm6"},
    "dev": {"slug": "76bfbe0f-c1ae-4bdb-9681-c22d0de0e1f5", "url": "https://claude.ai/artifact/FfVTa44y4UWMdhzZpAZQnQ"},
}
DEV_PREFIX = "DEV_"


NOT_UNDER_FOUR = "Not under the four managers"


def snapshot_rows(roster: dict) -> list:
    """Rows [team, manager, person] with the dashboard's team labels. Names only: no emails leave the roster.
    A person whose manager in Ardoq differs from the approved mapping has a 4th item, the manager Ardoq shows (for the
    "Teams Mapping" tab). A person the approved mapping keeps outside the four teams is a row of the team "Unmapped" (their
    actual manager, then Ardoq's), which the page leaves out of the team grouping of the tickets."""
    diffs = orgteams.diff_list(roster)
    by_person = {orgteams._key(d["person"]): d for d in diffs if d.get("team")}
    rows = []
    for t in roster["teams"]:
        label = ORG_TEAM_LABELS[t["name"]]
        rows.append([label, t["manager"], t["manager"]])
        for m in t["members"]:
            d = by_person.get(orgteams._key(m["name"]))
            rows.append([label, t["manager"], m["name"]] + ([d["ardoq_manager"] or NOT_UNDER_FOUR] if d else []))
    rows += [["Unmapped", d["manager"], d["person"], d["ardoq_manager"] or NOT_UNDER_FOUR] for d in diffs if not d.get("team")]
    return rows


def snapshot_file(pull: dict) -> dict:
    """The attached-file form of a live pull: `{rows, meta}` with rows as objects. Raises ValueError for anything but a live
    pull with the four teams, each with a manager and members (the bundled fallback or a partial lookup is never saved)."""
    org = pull.get("org_teams", pull)
    if not org or not str(org.get("source", "")).startswith("Ardoq (live)"):
        raise ValueError("not a live Ardoq pull (org_teams is empty or came from the bundled roster)")
    names = {t["name"] for t in org.get("teams", [])}
    if names != set(ORG_TEAM_LABELS) or any(not t.get("manager") or not t.get("members") for t in org["teams"]):
        raise ValueError("the pull must have the four teams %s, each with a manager and members" % sorted(ORG_TEAM_LABELS))
    org = orgteams.merge_live(org)  # the approved mapping (snapshot + config/org-overrides.json) plus the people new in Ardoq
    rows = [{"team": r[0], "manager": r[1], "person": r[2], "asOf": org["as_of"], **({"ardoq": r[3]} if len(r) > 3 else {})}
            for r in snapshot_rows(org)]
    meta = [{"label": "Pulled from Ardoq", "value": org["as_of"]},
            {"label": "Source", "value": "collector-org, Manager Of references (Entra Users)"}]
    if org.get("mapping_diffs"):  # a data gap: the approved mapping differs from Ardoq and is kept until the person confirms Ardoq
        meta.append({"label": "Differs from Ardoq (approved mapping kept)",
                     "value": "; ".join(f"{d['person']}: Ardoq {d['ardoq_team'] or 'no team'}, approved {d['team'] or 'none of the four teams'}"
                                        for d in org["mapping_diffs"])})
    if org.get("added_people"):  # new in Ardoq: added to the team of their manager
        meta.append({"label": "New in Ardoq (added)", "value": "; ".join(f"{a['person']}: {a['team']}" for a in org["added_people"])})
    return {"rows": rows, "meta": meta}


def build(path: Path) -> str:
    """Write <run>/upload/org-snapshot.json from <run>/org_teams.json and say which dashboard artifact it is for (JSON).
    `{"skip": reason}` when there is nothing valid to save: the run then goes on without touching the dashboard."""
    path = Path(path)
    try:
        snap = snapshot_file(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError) as e:
        return json.dumps({"skip": "Dashboard team mapping not refreshed: %s" % e})
    env = "dev" if path.parent.name.startswith(DEV_PREFIX) else "prod"
    out = path.parent / "upload" / "org-snapshot.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(snap, ensure_ascii=False), encoding="utf-8")
    return json.dumps({"file": str(out.resolve()), "rows": len(snap["rows"]), "pulled": snap["meta"][0]["value"],
                       "environment": env, **ARTIFACTS[env]})
