"""config/org-overrides.json: temporary reporting-line corrections applied on top of Ardoq, for the report and the dashboard."""
import json

from ioassistant import dashboard, orgteams


def team(name, manager, members):
    return {"name": name, "manager": manager, "manager_email": "", "members": [{"name": m, "email": m.lower() + "@x.com"} for m in members]}


def roster():
    return {"source": "Ardoq (live)", "as_of": "2026-12-22",
            "teams": [team("DBA", "Dee", ["Ann"]), team("Network", "Net", ["Bob"]), team("SRE Tier 2", "Calvin Cochran", ["Cy"]),
                      team("SRE Tier 3", "Tom", ["Di"])]}


OV = [{"person": "Karanbeer Kaur", "manager": "Calvin Cochran"}]


def members(r, name):
    return [m["name"] for t in r["teams"] if t["name"] == name for m in t["members"]]


def test_the_person_is_added_under_the_manager_and_the_input_is_untouched():
    src = roster()
    out = orgteams.apply_overrides(src, OV)
    assert members(out, "SRE Tier 2") == ["Cy", "Karanbeer Kaur"] and out["overrides_applied"] == ["Karanbeer Kaur"]
    assert members(src, "SRE Tier 2") == ["Cy"] and "overrides_applied" not in src
    assert orgteams.team_index(out)[orgteams._key("karanbeer kaur")] == "SRE Tier 2"


def test_a_person_listed_under_another_manager_is_moved_and_keeps_the_email():
    src = roster()
    src["teams"][1]["members"].append({"name": "Karanbeer Kaur", "email": "karanbeer@x.com"})
    out = orgteams.apply_overrides(src, OV)
    assert "Karanbeer Kaur" not in members(out, "Network")
    assert [m for t in out["teams"] for m in t["members"] if m["name"] == "Karanbeer Kaur"] == [{"name": "Karanbeer Kaur", "email": "karanbeer@x.com"}]


def test_nothing_changes_once_ardoq_has_the_person_there_or_the_manager_is_unknown():
    fixed = roster()
    fixed["teams"][2]["members"].append({"name": "Karanbeer Kaur", "email": ""})
    assert orgteams.apply_overrides(fixed, OV) == fixed
    assert orgteams.apply_overrides(roster(), [{"person": "Karanbeer Kaur", "manager": "Nobody"}]) == roster()


def test_the_shipped_override_reaches_the_report_roster_and_the_dashboard_file():
    assert {"person": "Karanbeer Kaur", "manager": "Calvin Cochran"}.items() <= orgteams.load_overrides()[0].items()
    live = orgteams.load({"org_teams": {**json.loads(orgteams.ROSTER_PATH.read_text(encoding="utf-8")), "source": "Ardoq (live)"}})
    assert "Karanbeer Kaur" in members(live, "SRE Tier 2") and live["live"] is True
    assert "Karanbeer Kaur" in members(orgteams.load(), "SRE Tier 2")  # bundled fallback too
    snap = dashboard.snapshot_file({"org_teams": {**json.loads(orgteams.ROSTER_PATH.read_text(encoding="utf-8")), "source": "Ardoq (live)"}})
    assert {"team": "SRE Cloud", "manager": "Calvin Cochran", "person": "Karanbeer Kaur", "asOf": snap["rows"][0]["asOf"]} in snap["rows"]
