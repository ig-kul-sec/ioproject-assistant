"""tools/bump_version.py: one command raises the version everywhere the pipeline checks it."""
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("bump_version", ROOT / "tools" / "bump_version.py")
bv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bv)


@pytest.fixture
def repo(tmp_path):
    """Copies of the four files, so the real repository is never touched."""
    files = {
        "plugin": (tmp_path / "plugin.json", '{\n  "name": "ioproject-assistant",\n  "version": "1.1.22",\n  "keywords": ["a", "b"]\n}\n'),
        "market": (tmp_path / "marketplace.json",
                   '{\n  "name": "m",\n  "plugins": [\n    {\n      "name": "ioproject-assistant",\n      "version": "1.1.22"\n    }\n  ]\n}\n'),
        "init": (tmp_path / "__init__.py", '"""IO Project Assistant."""\n__version__ = "1.1.22"\n'),
        "log": (tmp_path / "CHANGELOG.md", "# Changelog\n\n## [1.1.23] - in development\n\n### Added\n- x\n\n## [1.1.22] - 2026-12-11\n"),
    }
    for path, text in files.values():
        path.write_bytes(text.replace("\n", "\r\n").encode() if path.suffix == ".md" else text.encode())
    return dict(plugin_json=files["plugin"][0], marketplace_json=files["market"][0], init_py=files["init"][0], changelog=files["log"][0])


def versions(repo):
    return bv.current_versions(repo["plugin_json"], repo["marketplace_json"], repo["init_py"])


def test_bump_sets_every_file_and_dates_the_changelog(repo):
    old = bv.bump("1.1.23", "2026-12-14", **repo)
    assert set(old.values()) == {"1.1.22"}
    assert set(versions(repo).values()) == {"1.1.23"}
    log = repo["changelog"].read_bytes().decode()
    assert "## [1.1.23] - 2026-12-14\r\n" in log and "in development" not in log
    assert "## [1.1.22] - 2026-12-11" in log  # older sections untouched
    assert json.loads(repo["plugin_json"].read_text())["keywords"] == ["a", "b"]  # formatting kept, nothing else changed


def test_dry_run_writes_nothing(repo):
    before = {k: Path(v).read_bytes() for k, v in repo.items()}
    bv.bump("1.1.23", "2026-12-14", dry_run=True, **repo)
    assert before == {k: Path(v).read_bytes() for k, v in repo.items()}


def test_dated_changelog_section_is_kept(repo):
    repo["changelog"].write_text("## [1.1.23] - 2026-12-12\n", encoding="utf-8")
    bv.bump("1.1.23", "2026-12-14", **repo)
    assert repo["changelog"].read_text(encoding="utf-8") == "## [1.1.23] - 2026-12-12\n"


def test_missing_changelog_section_changes_nothing(repo):
    before = {k: Path(v).read_bytes() for k, v in repo.items()}
    with pytest.raises(bv.BumpError, match="no section"):
        bv.bump("1.1.24", "2026-12-14", **repo)
    assert before == {k: Path(v).read_bytes() for k, v in repo.items()}  # all or nothing


@pytest.mark.parametrize("bad", ["1.2", "v1.2.3", "1.2.3-dev.1", ""])
def test_rejects_malformed_versions(repo, bad):
    with pytest.raises(bv.BumpError, match="1.2.3"):
        bv.bump(bad, "2026-12-14", **repo)


def test_rejects_a_version_that_is_not_higher(repo):
    for same in ("1.1.22", "1.1.9", "1.0.0"):
        with pytest.raises(bv.BumpError, match="not higher"):
            bv.bump(same, "2026-12-14", **repo)


def test_marketplace_without_version_is_refused(repo):
    repo["marketplace_json"].write_text('{"plugins": [{"name": "ioproject-assistant"}]}', encoding="utf-8")
    with pytest.raises(bv.BumpError):
        bv.bump("1.1.23", "2026-12-14", **repo)


def test_real_repository_versions_agree():
    # the same condition the pipeline enforces, so a hand edit that misses one file fails here first
    assert len(set(bv.current_versions().values())) == 1
