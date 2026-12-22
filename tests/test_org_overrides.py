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


# the agreed mapping between Calvin Cochran's team (SRE Tier 2) and Maarten Broekman's team (SRE Tier 3), 2026-12-22
CALVIN = ["Akhil Kumar", "Alexandru Rosu", "Deepa Madheswaran", "Joseph Trottier", "Karanbeer Kaur", "Luck Peiris", "Meenasekhar N",
          "Oleg Mandrychenko", "Olu Senbanjo", "Priya Muttum", "Ramana Chowdary", "SriChand Myla", "Ademola Lawal"]
MAARTEN = ["Andrey Shabotov", "Andrey Kozudaev", "Ashwadeep Vaishnav", "Edino Moniz", "Jay Patel", "Raymond Raiani"]


def ardoq_pull():
    return {**json.loads(orgteams.ROSTER_PATH.read_text(encoding="utf-8")), "source": "Ardoq (live)"}


def test_the_shipped_override_reaches_the_report_roster_and_the_dashboard_file():
    shipped = {o["person"]: o["manager"] for o in orgteams.load_overrides()}
    assert shipped["Karanbeer Kaur"] == "Calvin Cochran"
    live = orgteams.load({"org_teams": ardoq_pull()})
    assert "Karanbeer Kaur" in members(live, "SRE Tier 2") and live["live"] is True
    assert "Karanbeer Kaur" in members(orgteams.load(), "SRE Tier 2")  # bundled fallback too
    snap = dashboard.snapshot_file({"org_teams": ardoq_pull()})
    row = next(r for r in snap["rows"] if r["person"] == "Karanbeer Kaur")
    assert (row["team"], row["manager"]) == ("SRE Tier 2", "Calvin Cochran")
    assert row["ardoq"]  # Ardoq shows another manager: the "Teams Mapping" tab names it


def test_the_agreed_calvin_maarten_mapping_holds_in_the_report_roster_and_the_dashboard_file():
    for roster in (orgteams.load({"org_teams": ardoq_pull()}), orgteams.load()):  # live pull and bundled snapshot
        for person in CALVIN:
            assert orgteams.team_index(roster)[orgteams._key(person)] == "SRE Tier 2", person
        for person in MAARTEN:
            assert orgteams.team_index(roster)[orgteams._key(person)] == "SRE Tier 3", person
        # not in the agreed list: they keep the team Ardoq shows
        assert orgteams.team_index(roster)[orgteams._key("Adam Theis")] == "SRE Tier 2"
        assert orgteams.team_index(roster).get(orgteams._key("Ruslan Jabbarov"), orgteams.OTHER) == orgteams.OTHER  # reports to Daniel Tse
    snap = dashboard.snapshot_file({"org_teams": ardoq_pull()})
    by = {r["person"]: r["team"] for r in snap["rows"]}
    assert all(by[p] == "SRE Tier 2" for p in CALVIN) and all(by[p] == "SRE Tier 3" for p in MAARTEN)
    assert not {"SRE Cloud", "SRE Project"} & set(by.values())  # one naming in the report, the leadership updates and the dashboard


def test_differences_from_ardoq_are_listed_as_data_gaps():
    lines = orgteams.differences(orgteams.load({"org_teams": ardoq_pull()}))
    assert "Andrey Shabotov: Ardoq shows SRE Tier 2 (Calvin Cochran); the agreed mapping is SRE Tier 3 (Maarten Broekman)." in lines
    assert "Oleg Mandrychenko: Ardoq shows SRE Tier 3 (Maarten Broekman); the agreed mapping is SRE Tier 2 (Calvin Cochran)." in lines
    assert any(line.startswith("Raymond Raiani: Ardoq shows SRE Tier 2") for line in lines)
    # the bundled snapshot has no Karanbeer Kaur at all
    assert "Karanbeer Kaur: Ardoq shows no team; the agreed mapping is SRE Tier 2 (Calvin Cochran)." in lines
    assert orgteams.differences({"teams": []}) == []
    fixed = roster()
    fixed["teams"][2]["members"].append({"name": "Karanbeer Kaur", "email": ""})
    assert orgteams.differences(orgteams.apply_overrides(fixed, OV)) == []  # Ardoq agrees: no gap
    snap = dashboard.snapshot_file({"org_teams": ardoq_pull()})
    assert any(m["label"].startswith("Differs from Ardoq") and "Andrey Shabotov" in m["value"] for m in snap["meta"])


def test_an_unmapped_entry_takes_the_person_out_of_every_team():
    ov = [{"person": "Di", "manager": "Daniel Tse", "unmapped": True}]
    src = roster()
    out = orgteams.apply_overrides(src, ov)
    assert members(out, "SRE Tier 3") == [] and members(src, "SRE Tier 3") == ["Di"]  # the input is untouched
    assert orgteams.team_of(orgteams.team_index(out), "Di") == orgteams.OTHER and out["overrides_applied"] == ["Di"]
    assert orgteams.differences(out) == ["Di: Ardoq shows SRE Tier 3 (Tom); the agreed mapping is none of the four teams (reports to Daniel Tse)."]
    assert orgteams.apply_overrides(out, ov) == out  # already outside the teams: nothing to do
    assert orgteams.apply_overrides(roster(), [{"person": "Nobody", "manager": "Daniel Tse", "unmapped": True}]) == roster()


def test_ruslan_jabbarov_is_outside_the_four_teams_in_the_report_and_the_dashboard_file():
    assert any(o["person"] == "Ruslan Jabbarov" and o.get("unmapped") for o in orgteams.load_overrides())
    snap = dashboard.snapshot_file({"org_teams": ardoq_pull()})
    row = next(r for r in snap["rows"] if r["person"] == "Ruslan Jabbarov")  # a row of the team "Unmapped": the page keeps it out of the grouping
    assert (row["team"], row["manager"], row["ardoq"]) == ("Unmapped", "Daniel Tse", "Maarten Broekman")
    assert any("Ruslan Jabbarov" in m["value"] for m in snap["meta"] if m["label"].startswith("Differs from Ardoq"))
    assert any(line.startswith("Ruslan Jabbarov: Ardoq shows SRE Tier 3 (Maarten Broekman)") for line in orgteams.differences(orgteams.load({"org_teams": ardoq_pull()})))


def test_the_report_shows_each_difference_as_a_data_gap():
    from ioassistant import report
    data = {"org_teams": ardoq_pull(), "projects": [], "sprint": {"name": "S1", "tickets": [{"key": "IOSP-1", "status": "Open", "assignee": "Cy"}]}}
    html = report.render(data, "R")
    assert "Ardoq team mapping differs" not in report.render({"projects": []}, "R")  # no sprint charts: no roster, no gap
    assert "Ardoq team mapping differs: Andrey Shabotov: Ardoq shows SRE Tier 2 (Calvin Cochran)" in html
    assert "kept until you confirm that Ardoq is correct" in html


# ---- the mapping does not follow Ardoq: new people are added, moves wait for the person's confirmation ----

def pull(**moves):
    """A live pull built from roster(); moves={'Di': 'SRE Tier 2'} puts a person in another team, 'new:<Name>': team adds one."""
    live = roster()
    for who, team in moves.items():
        if who.startswith("new:"):
            next(t for t in live["teams"] if t["name"] == team)["members"].append({"name": who[4:], "email": ""})
            continue
        person = next(m for t in live["teams"] for m in t["members"] if m["name"] == who)
        for t in live["teams"]:
            t["members"] = [m for m in t["members"] if m["name"] != who]
        next(t for t in live["teams"] if t["name"] == team)["members"].append(person)
    return live


def test_a_person_moved_in_ardoq_stays_where_the_approved_mapping_has_them():
    live = pull(Di="SRE Tier 2")
    out = orgteams.merge_live(live, roster(), [])
    assert members(out, "SRE Tier 3") == ["Di"] and members(out, "SRE Tier 2") == ["Cy"]
    assert orgteams.differences(out) == ["Di: Ardoq shows SRE Tier 2 (Calvin Cochran); the agreed mapping is SRE Tier 3 (Tom)."]
    assert "added_people" not in out
    assert members(live, "SRE Tier 2") == ["Cy", "Di"]  # the pull itself is untouched


def test_a_person_new_in_ardoq_is_added_to_the_team_of_their_manager():
    out = orgteams.merge_live(pull(**{"new:Zed": "SRE Tier 3", "new:Amy": "DBA"}), roster(), [])
    assert members(out, "SRE Tier 3") == ["Di", "Zed"] and members(out, "DBA") == ["Ann", "Amy"]
    assert out["added_people"] == [{"person": "Amy", "team": "DBA", "manager": "Dee"}, {"person": "Zed", "team": "SRE Tier 3", "manager": "Tom"}] \
        or out["added_people"] == [{"person": "Zed", "team": "SRE Tier 3", "manager": "Tom"}, {"person": "Amy", "team": "DBA", "manager": "Dee"}]
    assert orgteams.team_of(orgteams.team_index(out), "Zed") == "SRE Tier 3"
    assert orgteams.differences(out) == [] and len(orgteams.new_people(out)) == 2
    assert "Zed is new in Ardoq under Tom: added to SRE Tier 3." in orgteams.new_people(out)


def test_people_in_the_overrides_or_taken_out_by_them_are_not_new():
    ov = [{"person": "Di", "manager": "Daniel Tse", "unmapped": True}, {"person": "Kay", "manager": "Calvin Cochran"}]
    live = pull(**{"new:Kay": "SRE Tier 3"})  # Kay: Ardoq says Tom's team, the approved mapping says Calvin's
    out = orgteams.merge_live(live, roster(), ov)
    assert "added_people" not in out and members(out, "SRE Tier 3") == []  # Di stays out, and is not added back
    assert members(out, "SRE Tier 2") == ["Cy", "Kay"]
    assert set(orgteams.differences(out)) == {
        "Di: Ardoq shows SRE Tier 3 (Tom); the agreed mapping is none of the four teams (reports to Daniel Tse).",
        "Kay: Ardoq shows SRE Tier 3 (Tom); the agreed mapping is SRE Tier 2 (Calvin Cochran)."}


def test_a_person_missing_from_ardoq_is_kept_and_flagged_and_a_matching_ardoq_has_no_gap():
    live = roster()
    live["teams"][0]["members"] = []  # Ann is no longer under Dee
    out = orgteams.merge_live(live, roster(), [])
    assert members(out, "DBA") == ["Ann"]
    assert orgteams.differences(out) == ["Ann: Ardoq shows no team; the agreed mapping is DBA (Dee)."]
    same = orgteams.merge_live(roster(), roster(), [])
    assert orgteams.differences(same) == [] and orgteams.new_people(same) == []


def test_the_report_and_the_dashboard_file_use_the_frozen_mapping_plus_new_people():
    live = ardoq_pull()
    live["teams"][2]["members"].append({"name": "Pat Newhire", "email": "pat@x.com"})  # new under Calvin Cochran
    moved = next(m for m in live["teams"][2]["members"] if m["name"] == "Deepa Madheswaran")
    live["teams"][2]["members"].remove(moved)
    live["teams"][3]["members"].append(moved)  # moved to Maarten in Ardoq: not applied
    from ioassistant import report
    html = report.render({"org_teams": live, "projects": [], "sprint": {"name": "S1", "tickets": [{"key": "IOSP-1", "status": "Open", "assignee": "Pat Newhire"}]}}, "R")
    assert "Pat Newhire is new in Ardoq under Calvin Cochran: added to SRE Tier 2." in html
    assert "Deepa Madheswaran: Ardoq shows SRE Tier 3 (Maarten Broekman); the agreed mapping is SRE Tier 2 (Calvin Cochran)." in html
    snap = dashboard.snapshot_file({"org_teams": live})
    by = {r["person"]: r["team"] for r in snap["rows"]}
    assert by["Pat Newhire"] == "SRE Tier 2" and by["Deepa Madheswaran"] == "SRE Tier 2"
    assert any(m["label"] == "New in Ardoq (added)" and "Pat Newhire" in m["value"] for m in snap["meta"])
    assert any(m["label"].startswith("Differs from Ardoq") and "Deepa Madheswaran" in m["value"] for m in snap["meta"])
