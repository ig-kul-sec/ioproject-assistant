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
    that manager. An entry with `"unmapped": true` takes the person out of every team instead (their manager is outside the
    four teams; `manager` only names that manager). The roster given is never modified. `overrides_applied` lists the people who were moved or added;
    `override_diffs` says for each where Ardoq has them (`ardoq_team`/`ardoq_manager`, None when in no team) and where the
    agreed mapping puts them (`team`/`manager`), so the run can show the difference as a data gap (see `differences`)."""
    overrides = load_overrides() if overrides is None else overrides
    teams = [{**t, "members": [dict(m) for m in t.get("members", [])]} for t in roster.get("teams", [])]
    applied, diffs = [], []
    for o in overrides:
        if o.get("unmapped"):  # the person reports to someone outside the four teams: out of every team ("Other"/"Unmapped")
            was = next((t for t in teams if any(_key(m.get("name")) == _key(o["person"]) for m in t["members"])), None)
            if was is None:
                continue
            for t in teams:
                t["members"] = [m for m in t["members"] if _key(m.get("name")) != _key(o["person"])]
            applied.append(o["person"])
            diffs.append({"person": o["person"], "ardoq_team": was["name"], "ardoq_manager": was.get("manager"),
                          "team": None, "manager": o["manager"]})
            continue
        target = next((t for t in teams if _key(t.get("manager")) == _key(o["manager"])), None)
        if target is None or _key(o["person"]) == _key(o["manager"]):
            continue
        if any(_key(m.get("name")) == _key(o["person"]) for m in target["members"]):
            continue
        email, was = None, None
        for t in teams:
            for m in t["members"]:
                if _key(m.get("name")) == _key(o["person"]):
                    email = email or m.get("email")
                    was = was or t
            t["members"] = [m for m in t["members"] if _key(m.get("name")) != _key(o["person"])]
        target["members"].append({"name": o["person"], "email": email})
        applied.append(o["person"])
        diffs.append({"person": o["person"], "ardoq_team": was and was["name"], "ardoq_manager": was and was.get("manager"),
                      "team": target["name"], "manager": target.get("manager")})
    out = {**roster, "teams": teams}
    if applied:
        out["overrides_applied"] = applied
        out["override_diffs"] = diffs
    return out


def diff_list(roster: dict) -> list:
    """The differences between the approved mapping and Ardoq as dicts (person, ardoq_team, ardoq_manager, team, manager):
    `mapping_diffs` of a run with a live pull, else `override_diffs` (the overrides against the bundled snapshot)."""
    diffs = roster.get("mapping_diffs")
    return list(diffs if diffs is not None else roster.get("override_diffs") or [])


def differences(roster: dict) -> list:
    """One plain-language line per person whose approved team differs from what Ardoq shows, for the data gaps of a run;
    [] when there is none. Ardoq is not followed: the approved mapping (the bundled snapshot plus config/org-overrides.json)
    wins in the report, the dashboard and the leadership updates until the person confirms that Ardoq is correct."""
    lines = []
    for d in diff_list(roster):
        ardoq = f"{d['ardoq_team']} ({d['ardoq_manager']})" if d.get("ardoq_team") else "no team"
        agreed = f"{d['team']} ({d['manager']})" if d.get("team") else f"none of the four teams (reports to {d['manager']})"
        lines.append(f"{d['person']}: Ardoq shows {ardoq}; the agreed mapping is {agreed}.")
    return lines


def new_people(roster: dict) -> list:
    """One line per person who is new in Ardoq (under a team manager, unknown to the approved mapping) and was added to that
    team by `merge_live`; [] when there is none."""
    return [f"{a['person']} is new in Ardoq under {a['manager']}: added to {a['team']}." for a in roster.get("added_people") or []]


def merge_live(live: dict, baseline: dict | None = None, overrides: list | None = None) -> dict:
    """The roster of a run with a live Ardoq pull. The mapping does NOT follow Ardoq: the approved mapping is the bundled
    snapshot (config/org-teams.json, refreshed only when the person confirms Ardoq is correct, tools/refresh_org_snapshot.py)
    plus the temporary corrections (config/org-overrides.json). Two things come from the pull:
      * a person who is new (in neither the snapshot, nor the overrides, nor as a manager) and appears under a team's manager
        is added to that team (`added_people`);
      * everyone else stays where the approved mapping has them, even when Ardoq moved them; each such difference is in
        `mapping_diffs` (person, where Ardoq has them, where the approved mapping has them) for the data gaps.
    The pull and the baseline are never modified."""
    if baseline is None:
        baseline = json.loads(ROSTER_PATH.read_text(encoding="utf-8"))
    overrides = load_overrides() if overrides is None else overrides
    approved = apply_overrides(baseline, overrides)
    teams = approved["teams"]
    by_name = {t["name"]: t for t in teams}
    known = {_key(p) for t in baseline.get("teams", []) for p in [t.get("manager"), *[m.get("name") for m in t.get("members", [])]] if p}
    known |= {_key(o["person"]) for o in overrides}
    approved_of = {_key(m.get("name")): t for t in teams for m in t["members"]}  # before the additions
    live_of, added = {}, []
    for lt in live.get("teams", []):
        for m in lt.get("members", []):
            key = _key(m.get("name"))
            live_of.setdefault(key, lt)
            target = by_name.get(lt.get("name"))
            if key in known or target is None:
                continue
            known.add(key)
            target["members"].append({"name": m["name"], "email": m.get("email")})
            added.append({"person": m["name"], "team": target["name"], "manager": target.get("manager")})
    diffs, seen = [], set()
    for person, mgr_of_unmapped in [(m["name"], None) for t in teams for m in t["members"] if _key(m["name"]) in approved_of] + \
                                   [(o["person"], o["manager"]) for o in overrides if o.get("unmapped")]:
        key = _key(person)
        if key in seen:
            continue
        seen.add(key)
        mine, theirs = approved_of.get(key), live_of.get(key)
        if (mine or {}).get("name") == (theirs or {}).get("name"):
            continue
        diffs.append({"person": person, "ardoq_team": (theirs or {}).get("name"), "ardoq_manager": (theirs or {}).get("manager"),
                      "team": (mine or {}).get("name"), "manager": (mine or {}).get("manager") or mgr_of_unmapped})
    out = {**approved, "source": live.get("source"), "as_of": live.get("as_of"), "teams": teams, "mapping_diffs": diffs}
    if added:
        out["added_people"] = added
    return out


def load(data: dict | None = None) -> dict:
    """Roster for the report: with a fresh Ardoq pull in `data["org_teams"]`, the approved mapping plus the people new in
    Ardoq (`merge_live`); else the bundled snapshot with the temporary overrides. Adds `live` (True when a pull from this run
    was used) so the report can flag a static snapshot."""
    fresh = (data or {}).get("org_teams")
    if isinstance(fresh, dict) and fresh.get("teams"):
        return {**merge_live(fresh), "live": True}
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
