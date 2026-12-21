#!/usr/bin/env python3
"""Point the dashboard at the active sprint, the previous 4 sprints and the next future sprint of the I&O board.

    python dashboards/sprint-retro/sprint_window.py             # rewrite the sprint list, then run scope_changes.py and build.py
    python dashboards/sprint-retro/sprint_window.py --dry-run   # show the sprints, change nothing

The dashboard loads the sprints named in the JQL of src/datasets/issues.json (Jira cannot express "the last five sprints"),
so the list is refreshed here from the board before each publish. It rewrites that JQL (with the dataset's title,
description and link) and the default of the Sprint filter in src/params.json: the active sprint, or the newest one when
none is active. The previous 4 are the closed sprints that started before the active one; the next planned future sprint stays in the
list too (the Sprint filter labels it "- future sprint"). Needs JIRA_EMAIL and
JIRA_API_TOKEN (~/.ioassistant/secrets.env, like scope_changes.py); read-only GETs.
"""
import argparse
import json
import re
import sys
import urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "plugins" / "ioproject-assistant" / "src"))
from ioassistant import sprintchanges as sc  # noqa: E402  (the plugin's Jira helpers)

DATASET = HERE / "src" / "datasets" / "issues.json"
PARAMS = HERE / "src" / "params.json"
PREVIOUS = 4


def pick(sprints: list, previous: int = PREVIOUS) -> tuple:
    """(names oldest first, default sprint name) for a board's sprints: the active sprint(s) plus the `previous` closed
    sprints that started before it (with no active sprint, the `previous` newest closed ones), plus the next future sprint
    (the earliest planned start; the page labels it "- future sprint"). Sprints without a start date are ignored. The
    default is the active sprint, else the newest closed one."""
    def started(s):
        return s.get("startDate") or ""
    active = [s for s in sprints if s.get("state") == "active" and started(s)]
    closed = sorted((s for s in sprints if s.get("state") == "closed" and started(s)), key=started, reverse=True)
    if active:
        first = min(started(s) for s in active)
        closed = [s for s in closed if started(s) < first]
    chosen = sorted(active + closed[:previous], key=started)
    names = [s["name"] for s in chosen]
    default = max(active, key=started)["name"] if active else (names[-1] if names else "")
    future = sorted((s for s in sprints if s.get("state") == "future" and started(s)), key=started)
    if future and names:
        names.append(future[0]["name"])
    return names, default


def jql_for(names: list) -> str:
    return "sprint in (%s) ORDER BY key" % ",".join('"%s"' % n for n in names)


def apply(names: list, default: str, dataset: Path = DATASET, params: Path = PARAMS) -> None:
    """Write the sprint list into the dataset (JQL, title, description, link) and the default into the params."""
    ds = json.loads(dataset.read_text(encoding="utf-8"))
    ds["source"]["args"]["jql"] = jql_for(names)
    ds["title"] = "Jira issues in sprints %s to %s" % (names[0], names[-1].split(" ", 1)[-1])
    ds["description"] = "Every issue in the active sprint, the previous four and the next future sprint, read live from Jira."
    ds["link"] = "https://sectigo.atlassian.net/issues/?jql=" + urllib.parse.quote(jql_for(names).split(" ORDER BY")[0], safe="()")
    dataset.write_text(json.dumps(ds, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    text = params.read_text(encoding="utf-8")
    new, n = re.subn(r'"sprint":\s*\[[^\]]*\]', '"sprint": [%s]' % json.dumps(default, ensure_ascii=False), text, count=1)
    if n != 1:
        raise ValueError("no \"sprint\" default found in %s" % params)
    params.write_text(new, encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--previous", type=int, default=PREVIOUS, help="closed sprints before the active one (default 4)")
    ap.add_argument("--site", default=sc.JIRA_SITE)
    ap.add_argument("--dry-run", action="store_true", help="show the sprints, write nothing")
    args = ap.parse_args(argv)
    try:
        sprints = sc.board_sprints(args.site, sc._token(), "active,closed,future")
    except Exception as e:  # no token, offline, Jira error: leave the files as they are
        print("STOP: could not read the board's sprints: %s" % e, file=sys.stderr)
        return 1
    names, default = pick(sprints, args.previous)
    if not names:
        print("STOP: the board has no started sprint; nothing changed", file=sys.stderr)
        return 1
    print("sprints: %s\ndefault: %s" % (", ".join(names), default))
    if not args.dry_run:
        apply(names, default)
        print("updated src/datasets/issues.json and src/params.json; next: scope_changes.py, then build.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
