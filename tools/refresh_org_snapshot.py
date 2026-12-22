"""Save the last pull from Ardoq as the bundled roster snapshot.

    python tools/refresh_org_snapshot.py output/<RUN_ID>/org_teams.json

This is the "confirm" step: the report and the dashboard keep this snapshot (plus config/org-overrides.json) as the approved
mapping and do not follow Ardoq, except that people new in Ardoq are added to their manager's team. Run it only after the
owner has confirmed that Ardoq shows the correct teams, then delete the override entries Ardoq now agrees with.

The input is the collector-org result (`org_teams.json`, written on every report run). It must be a live pull (not the
bundled fallback) with the same four teams as the snapshot. The snapshot is the fallback of the report (Ardoq not signed
in) and of the Sprint Dashboard (viewer without the Ardoq connector); the dashboard embeds it when it is built, so build
and deploy it again after a refresh. Standard library only; lives outside the plugin.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SNAPSHOT = Path(__file__).resolve().parents[1] / "plugins" / "ioproject-assistant" / "config" / "org-teams.json"


def refresh(pull: dict, snapshot: dict) -> dict:
    """The snapshot with the pull's date and teams; raises ValueError when the pull is not a usable live pull."""
    org = pull.get("org_teams", pull)
    if not org or not str(org.get("source", "")).startswith("Ardoq (live)"):
        raise ValueError("not a live Ardoq pull (org_teams is empty or came from the bundled roster)")
    new = {t["name"]: t for t in org.get("teams", [])}
    if list(new) != [t["name"] for t in snapshot["teams"]]:
        raise ValueError("the pull has teams %s, the snapshot has %s" % (list(new), [t["name"] for t in snapshot["teams"]]))
    for t in new.values():
        if not t.get("manager") or not t.get("members"):
            raise ValueError("team %s has no manager or no members" % t["name"])
    out = dict(snapshot)
    out["as_of"] = org["as_of"]
    out["teams"] = [new[t["name"]] for t in snapshot["teams"]]
    return out


def dump(data: dict) -> str:
    """JSON like the hand-kept file: two-space indent, one line per member."""
    text = json.dumps(data, indent=2, ensure_ascii=False)
    return re.sub(r'\{\s+("name": "[^"\n]*"),\s+("email": "[^"\n]*")\s+\}', r"{\1, \2}", text) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("pull", help="org_teams.json of a report run")
    args = ap.parse_args(argv)
    try:
        snapshot = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
        out = refresh(json.loads(Path(args.pull).read_text(encoding="utf-8")), snapshot)
    except (OSError, ValueError, KeyError) as e:
        print("error: %s" % e, file=sys.stderr)
        return 1
    changed = out["teams"] != snapshot["teams"]
    SNAPSHOT.write_text(dump(out), encoding="utf-8", newline="\n")
    print("snapshot as of %s (%s)" % (out["as_of"], "teams changed" if changed else "teams unchanged"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
