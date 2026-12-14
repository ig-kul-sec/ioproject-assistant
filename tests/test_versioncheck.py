import json

from ioassistant import __version__, cli, versioncheck


def test_compare_statuses():
    assert versioncheck.compare("1.1.16", "1.1.18")["status"] == "outdated"
    assert "/plugin marketplace update sectigo-io-tools" in versioncheck.compare("1.1.16", "1.1.18")["message"]
    assert versioncheck.compare("1.1.18", "1.1.18")["status"] == "current"
    assert versioncheck.compare("1.1.19-dev.1", "1.1.18")["status"] == "ahead"
    assert versioncheck.compare("1.1.9", "1.1.10")["status"] == "outdated"  # numeric, not text, comparison
    assert versioncheck.compare("1.1.18", None)["status"] == "unknown"
    assert versioncheck.compare("1.1.18", "bad")["status"] == "unknown"


def test_build_and_cli(monkeypatch, capsys):
    result = json.loads(versioncheck.build("1.1.0", "1.2.0"))
    assert result["status"] == "outdated" and result["installed"] == "1.1.0" and result["latest"] == "1.2.0"
    monkeypatch.setattr(versioncheck, "fetch_latest", lambda: __version__)
    cli.main(["version-check"])  # needs no path
    assert json.loads(capsys.readouterr().out)["status"] == "current"


def test_outdated_install_stops_the_run_unless_stale_is_allowed():
    stopped = versioncheck.compare("1.1.22", "1.1.24")
    assert stopped["status"] == "outdated" and stopped["proceed"] is False
    assert stopped["message"].startswith("STOPPED") and "/plugin marketplace update sectigo-io-tools" in stopped["message"]
    assert "allow stale" in stopped["message"]
    allowed = versioncheck.compare("1.1.22", "1.1.24", allow_stale=True)
    assert allowed["proceed"] is True and not allowed["message"].startswith("STOPPED")


def test_only_outdated_ever_stops():
    for installed, latest in (("1.1.24", "1.1.24"), ("1.1.25-dev.1", "1.1.24"), ("1.1.24", None), ("1.1.24", "bad")):
        assert versioncheck.compare(installed, latest)["proceed"] is True


def test_cli_allow_stale_flag(monkeypatch, capsys):
    monkeypatch.setattr(versioncheck, "fetch_latest", lambda: "999.0.0")
    cli.main(["version-check"])
    assert json.loads(capsys.readouterr().out)["proceed"] is False
    cli.main(["version-check", "--allow-stale"])
    assert json.loads(capsys.readouterr().out)["proceed"] is True


def test_preflight_and_orchestrators_gate_on_the_version_check():
    from pathlib import Path
    plugin = Path(__file__).resolve().parents[1] / "plugins" / "ioproject-assistant"
    for name in ("orchestrator-assistant-report.md", "orchestrator-leadership.md"):
        text = (plugin / "agents" / name).read_text(encoding="utf-8")
        assert "Version gate" in text and "ioassistant.cli version-check" in text and "`proceed` is `false`" in text and "allow stale" in text, name
        assert text.index("Version gate") < text.index("RUN_ID ="), f"{name}: the gate must come before the run folder is created"
    for name in ("run-report", "run-leadership-updates"):
        text = (plugin / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
        pre = text[text.index("## 1. Quick pre-flight"):text.index("## 2. Run the pipeline")]
        assert "Plugin version:" in pre and "ioassistant.cli version-check" in pre and "allow stale" in pre, name
