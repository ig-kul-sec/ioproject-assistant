"""Release helper: raise the plugin version in every place that carries it, in one step.

    python tools/bump_version.py 1.1.23             # bump plugin.json, marketplace.json, __init__.py; date the changelog
    python tools/bump_version.py 1.1.23 --dry-run   # show what would change, write nothing
    python tools/bump_version.py --check            # the three versions agree (exit 1 otherwise)

The deployment pipeline (DEV to PROD) refuses a release when plugin.json and the marketplace entry disagree, so run this
on DEV before pushing. Standard library only. It lives outside the plugin: end users never receive it.

The changelog needs a section for the new version first (write your entries under it). A section headed
"## [X.Y.Z] - in development" gets today's date (or --date); an already dated section is kept as it is.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins" / "ioproject-assistant"
PLUGIN_JSON = PLUGIN / ".claude-plugin" / "plugin.json"
MARKETPLACE_JSON = ROOT / ".claude-plugin" / "marketplace.json"
INIT_PY = PLUGIN / "src" / "ioassistant" / "__init__.py"
CHANGELOG = ROOT / "CHANGELOG.md"
PLUGIN_NAME = "ioproject-assistant"

SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
JSON_VERSION = re.compile(r'("version"\s*:\s*")([^"]*)(")')
INIT_VERSION = re.compile(r'^(__version__\s*=\s*")([^"]*)(")', re.M)


class BumpError(Exception):
    pass


def _read(path) -> str:
    with open(path, encoding="utf-8", newline="") as f:  # newline="" keeps CRLF/LF exactly as the file has it
        return f.read()


def _tuple(version: str) -> tuple[int, ...]:
    return tuple(int(p) for p in version.split("."))


def current_versions(plugin_json=PLUGIN_JSON, marketplace_json=MARKETPLACE_JSON, init_py=INIT_PY) -> dict[str, str]:
    """The version each file carries today."""
    manifest = json.loads(Path(plugin_json).read_text(encoding="utf-8"))
    market = json.loads(Path(marketplace_json).read_text(encoding="utf-8"))
    entry = next((p for p in market["plugins"] if p["name"] == PLUGIN_NAME), None)
    if entry is None:
        raise BumpError(f"{PLUGIN_NAME} is missing from {marketplace_json}")
    init = INIT_VERSION.search(Path(init_py).read_text(encoding="utf-8"))
    if init is None:
        raise BumpError(f"no __version__ in {init_py}")
    return {"plugin.json": manifest["version"], "marketplace.json": entry.get("version", "(none)"), "__init__.py": init.group(2)}


def _replace_once(text: str, pattern: re.Pattern, version: str, label: str) -> str:
    """Swap the version text and keep the rest of the file byte for byte. Exactly one match is required."""
    found = pattern.findall(text)
    if len(found) != 1:
        raise BumpError(f"{label}: expected exactly one version field, found {len(found)}")
    return pattern.sub(lambda m: m.group(1) + version + m.group(3), text, count=1)


def _changelog(text: str, version: str, when: str) -> str:
    """Date the "in development" section of this version; keep an already dated one; refuse when there is none."""
    undated = re.compile(rf"^(## \[{re.escape(version)}\]) - in development[ \t]*(?=\r?$)", re.M)
    dated = re.compile(rf"^## \[{re.escape(version)}\] - \d{{4}}-\d{{2}}-\d{{2}}[ \t]*(?=\r?$)", re.M)
    if undated.search(text):
        return undated.sub(rf"\1 - {when}", text, count=1)
    if dated.search(text):
        return text
    raise BumpError(f"CHANGELOG.md has no section '## [{version}]'. Add one with your entries first, then run this again.")


def bump(version: str, when: str | None = None, *, dry_run: bool = False, force: bool = False,
         plugin_json=PLUGIN_JSON, marketplace_json=MARKETPLACE_JSON, init_py=INIT_PY, changelog=CHANGELOG) -> dict[str, str]:
    """Write the new version everywhere (all files or none). Returns the old versions."""
    if not SEMVER.match(version):
        raise BumpError(f"Version must look like 1.2.3, got '{version}'")
    when = when or date.today().isoformat()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", when):
        raise BumpError(f"Date must look like yyyy-mm-dd, got '{when}'")
    old = current_versions(plugin_json, marketplace_json, init_py)
    top = max(old.values(), key=lambda v: _tuple(v) if SEMVER.match(v) else (0, 0, 0))
    if not force and SEMVER.match(top) and _tuple(version) <= _tuple(top):
        raise BumpError(f"{version} is not higher than {top}. Colleagues only update when the version increases (--force to override).")

    new_text = {}
    for path, pattern, label in ((plugin_json, JSON_VERSION, "plugin.json"), (marketplace_json, JSON_VERSION, "marketplace.json"),
                                 (init_py, INIT_VERSION, "__init__.py")):
        text = _read(path)
        new_text[Path(path)] = _replace_once(text, pattern, version, label)
    changelog_text = _read(changelog)
    new_text[Path(changelog)] = _changelog(changelog_text, version, when)

    if not dry_run:  # everything was prepared above, so a failure never leaves half a release behind
        for path, text in new_text.items():
            with open(path, "w", encoding="utf-8", newline="") as f:  # keep the file's own line endings
                f.write(text)
        after = current_versions(plugin_json, marketplace_json, init_py)
        if set(after.values()) != {version}:
            raise BumpError(f"Versions still disagree after the bump: {after}")
    return old


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Raise the plugin version in plugin.json, marketplace.json, __init__.py and CHANGELOG.md.")
    ap.add_argument("version", nargs="?", help="new version X.Y.Z")
    ap.add_argument("--date", metavar="YYYY-MM-DD", help="release date for the changelog section (default: today)")
    ap.add_argument("--dry-run", action="store_true", help="check and report, write nothing")
    ap.add_argument("--force", action="store_true", help="allow a version that is not higher than the current one")
    ap.add_argument("--check", action="store_true", help="only verify that plugin.json, marketplace.json and __init__.py agree")
    args = ap.parse_args(argv)
    try:
        if args.check:
            versions = current_versions()
            print(", ".join(f"{k} {v}" for k, v in versions.items()))
            if len(set(versions.values())) != 1:
                print("Versions disagree.", file=sys.stderr)
                return 1
            return 0
        if not args.version:
            ap.error("give the new version, or use --check")
        old = bump(args.version, args.date, dry_run=args.dry_run, force=args.force)
    except BumpError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    verb = "Would set" if args.dry_run else "Set"
    print(f"{verb} {args.version} (was {', '.join(f'{k} {v}' for k, v in old.items())}) in plugin.json, marketplace.json, __init__.py and CHANGELOG.md")
    if not args.dry_run:
        print("Next: python -m pytest, commit to DEV, then run the pipeline 'Deployment from DEV to PROD'.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
