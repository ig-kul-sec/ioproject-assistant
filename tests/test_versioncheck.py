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
