"""Compare the running plugin version with the one on main (PROD), so a stale installed copy is reported, not silent."""
from __future__ import annotations

import json
import subprocess
import urllib.request

from . import __version__

REPO = "ig-kul-sec/ioproject-assistant"
MANIFEST = "plugins/ioproject-assistant/.claude-plugin/plugin.json"
UPDATE = "/plugin marketplace update sectigo-io-tools, then restart Claude"


def _parts(version: str) -> tuple[int, ...]:
    """'1.2.3' -> (1, 2, 3); a '-dev.N' suffix is ignored."""
    return tuple(int(p) for p in version.split("-")[0].split("."))


def fetch_latest() -> str | None:
    """Version in plugin.json on main: anonymous raw download, else the gh CLI (private repository). None when neither works."""
    url = f"https://raw.githubusercontent.com/{REPO}/main/{MANIFEST}"
    try:
        with urllib.request.urlopen(url, timeout=10) as resp:
            return json.load(resp)["version"]
    except Exception:
        pass
    try:
        out = subprocess.run(["gh", "api", f"repos/{REPO}/contents/{MANIFEST}?ref=main", "-H", "Accept: application/vnd.github.raw"],
                             capture_output=True, text=True, timeout=20, check=True).stdout
        return json.loads(out)["version"]
    except Exception:
        return None


def compare(installed: str, latest: str | None, allow_stale: bool = False) -> dict:
    """status: current, outdated (installed < main), ahead (a DEV build) or unknown (main could not be read).

    proceed: False only for an outdated install without allow_stale. The pre-flight and the orchestrators stop on it,
    so a report is never silently built by old rules; unknown (offline) and ahead (DEV) never stop a run.
    """
    if not latest:
        return {"installed": installed, "latest": None, "status": "unknown", "proceed": True,
                "message": "Plugin version: could not read the latest version from main"}
    try:
        a, b = _parts(installed), _parts(latest)
    except ValueError:
        return {"installed": installed, "latest": latest, "status": "unknown", "proceed": True,
                "message": f"Plugin version: cannot compare {installed} with {latest}"}
    status = "outdated" if a < b else "ahead" if a > b else "current"
    proceed = status != "outdated" or allow_stale
    message = {"outdated": f"Plugin version: installed {installed}, PROD has {latest}. Update: {UPDATE}",
               "ahead": f"Plugin version: installed {installed} is newer than PROD {latest} (a DEV build)",
               "current": f"Plugin version: {installed} is the latest"}[status]
    if status == "outdated" and not proceed:
        message = f"STOPPED: {message}. To run on the installed version anyway, ask for it with the words 'allow stale'."
    return {"installed": installed, "latest": latest, "status": status, "proceed": proceed, "message": message}


def build(installed: str = __version__, latest: str | None = None, allow_stale: bool = False) -> str:
    """JSON result for the pre-flight and the orchestrators; `latest` is only passed by tests."""
    return json.dumps(compare(installed, latest if latest is not None else fetch_latest(), allow_stale), indent=2)
