"""tools/refresh_org_snapshot.py: a live Ardoq pull becomes the bundled roster snapshot, anything else is refused."""
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("refresh_org_snapshot", ROOT / "tools" / "refresh_org_snapshot.py")
ros = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ros)


def team(name, members=("A",)):
    return {"name": name, "manager": name + " Boss", "manager_email": "", "members": [{"name": m, "email": ""} for m in members]}


SNAP = {"source": "kept", "as_of": "2026-01-01", "teams": [team("DBA"), team("Network")]}


def pull(**kw):
    return {"org_teams": {"source": "Ardoq (live)", "as_of": "2026-12-21", "teams": [team("DBA", ("A", "B")), team("Network")], **kw}, "gap": None}


def test_a_live_pull_replaces_date_and_teams_and_keeps_the_source_text():
    out = ros.refresh(pull(), SNAP)
    assert out["as_of"] == "2026-12-21" and out["source"] == "kept"
    assert [m["name"] for m in out["teams"][0]["members"]] == ["A", "B"]


def test_the_bundled_fallback_or_an_empty_pull_is_refused():
    with pytest.raises(ValueError):
        ros.refresh({"org_teams": None, "gap": "Ardoq not signed in"}, SNAP)
    with pytest.raises(ValueError):
        ros.refresh(pull(source="bundled snapshot"), SNAP)


def test_different_teams_or_an_empty_team_are_refused():
    with pytest.raises(ValueError):
        ros.refresh(pull(teams=[team("DBA")]), SNAP)
    with pytest.raises(ValueError):
        ros.refresh(pull(teams=[team("DBA", ()), team("Network")]), SNAP)


def test_dashboard_snapshot_command_writes_the_file_and_names_the_artifact(tmp_path):
    import json
    import sys
    sys.path.insert(0, str(ROOT / "plugins" / "ioproject-assistant" / "src"))
    from ioassistant import dashboard

    roster = json.loads(ros.SNAPSHOT.read_text(encoding="utf-8"))
    for run, env in (("IOProjectAssistantReport_20261222_0900", "prod"), ("DEV_IOProjectAssistantReport_20261222_0900", "dev")):
        folder = tmp_path / run
        folder.mkdir()
        pull = {"org_teams": {**roster, "source": "Ardoq (live)", "as_of": "2026-12-22"}, "gap": None}
        (folder / "org_teams.json").write_text(json.dumps(pull), encoding="utf-8")
        out = json.loads(dashboard.build(folder / "org_teams.json"))
        assert out["environment"] == env and out["slug"] == dashboard.ARTIFACTS[env]["slug"] and out["pulled"] == "2026-12-22"
        saved = json.loads((folder / "upload" / "org-snapshot.json").read_text(encoding="utf-8"))
        assert len(saved["rows"]) == out["rows"] and saved["meta"][0]["value"] == "2026-12-22"
    # not live (the run fell back to the bundled roster): nothing is written and the run goes on
    folder = tmp_path / "IOProjectAssistantReport_20261222_1000"
    folder.mkdir()
    (folder / "org_teams.json").write_text(json.dumps({"org_teams": None, "gap": "Ardoq not signed in"}), encoding="utf-8")
    assert "skip" in json.loads(dashboard.build(folder / "org_teams.json")) and not (folder / "upload").exists()
    assert dashboard.ARTIFACTS["prod"]["slug"] != dashboard.ARTIFACTS["dev"]["slug"]


def test_run_report_skill_has_the_dashboard_step_and_only_writes_orgsnap():
    text = (ROOT / "plugins" / "ioproject-assistant" / "skills" / "run-report" / "SKILL.md").read_text(encoding="utf-8")
    step = text[text.index("## 3b."):text.index("## 4.")]
    assert "dashboard-snapshot" in step and "datasets/orgsnap" in step and "upload_asset" in step and "delete_asset" in step
    assert "Write only `datasets/orgsnap`" in step and "never blocks the report" in step.lower()
    assert "resume mode" in step  # skipped when the run only continues from upload
