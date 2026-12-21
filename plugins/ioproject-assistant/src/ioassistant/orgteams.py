"""Team roster (reporting lines from Ardoq) used to group sprint tickets by team."""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

OTHER = "Other"
ROSTER_PATH = Path(__file__).resolve().parents[2] / "config" / "org-teams.json"
OVERRIDES_PATH = Path(__file__).resolve().parents[2] / "config" / "org-overrides.json"


def _key(value) -> str:
    """Name or email normalised for matching: no accents, lower case, single spaces."""
    text = unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", text).strip().lower()


def load_overrides(path: Path = OVERRIDES_PATH) -> list:
    """The temporary reporting-line corrections (config/org-overrides.json): [{person, manager, ...}]. [] when the file is
    missing or unreadable."""
    try:
        items = json.loads(Path(path).read_text(encoding="utf-8")).get("overrides", [])
    except (OSError, ValueError, AttributeError):
        return []
    return [o for o in items if isinstance(o, dict) and o.get("person") and o.get("manager")]


def apply_overrides(roster: dict, overrides: list | None = None) -> dict:
    """A copy of the roster with each override applied: the person is a member of the team whose manager is the override's
    manager, and is taken out of any other team. Nothing changes when Ardoq already has the person there, or when no team has
    that manager. The roster given is never modified; `overrides_applied` lists the people who were moved or added."""
    overrides = load_overrides() if overrides is None else overrides
    teams = [{**t, "members": [dict(m) for m in t.get("members", [])]} for t in roster.get("teams", [])]
    applied = []
    for o in overrides:
        target = next((t for t in teams if _key(t.get("manager")) == _key(o["manager"])), None)
        if target is None or _key(o["person"]) == _key(o["manager"]):
            continue
        if any(_key(m.get("name")) == _key(o["person"]) for m in target["members"]):
            continue
        email = None
        for t in teams:
            for m in t["members"]:
                if _key(m.get("name")) == _key(o["person"]):
                    email = email or m.get("email")
            t["members"] = [m for m in t["members"] if _key(m.get("name")) != _key(o["person"])]
        target["members"].append({"name": o["person"], "email": email})
        applied.append(o["person"])
    out = {**roster, "teams": teams}
    if applied:
        out["overrides_applied"] = applied
    return out


def load(data: dict | None = None) -> dict:
    """Roster for the report: `data["org_teams"]` (fresh from Ardoq in this run) when present, else the bundled
    snapshot, with the temporary overrides applied. Adds `live` (True when it came from the run) so the report can flag a
    static snapshot."""
    fresh = (data or {}).get("org_teams")
    if isinstance(fresh, dict) and fresh.get("teams"):
        return {**apply_overrides(fresh), "live": True}
    try:
        roster = json.loads(ROSTER_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        roster = {"teams": []}
    return {**apply_overrides(roster), "live": False}


def team_index(roster: dict) -> dict:
    """Map normalised person name or email -> team name (the manager belongs to the team too)."""
    index = {}
    for team in roster.get("teams", []):
        people = [{"name": team.get("manager"), "email": team.get("manager_email")}, *team.get("members", [])]
        for person in people:
            for field in ("name", "email"):
                if person.get(field):
                    index[_key(person[field])] = team["name"]
    return index


def idle(roster: dict, assignees) -> dict:
    """Per team, the members (not the manager) who are not the assignee of any of the given tickets.
    Matches by name or email like team_of. Returns {team name: [name, ...]} in roster order, names sorted."""
    busy = {_key(a) for a in assignees if a}
    return {
        team["name"]: sorted(
            (m["name"] for m in team.get("members", []) if _key(m.get("name")) not in busy and _key(m.get("email")) not in busy),
            key=_key,
        )
        for team in roster.get("teams", [])
    }


def headcount(team: dict) -> int:
    return len(team.get("members", [])) + (1 if team.get("manager") else 0)


def team_of(index: dict, assignee) -> str:
    """Team for a Jira assignee (display name or email); OTHER when not under one of the four managers."""
    return index.get(_key(assignee), OTHER)
