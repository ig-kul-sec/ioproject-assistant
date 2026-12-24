#!/usr/bin/env python3
"""Build the IO Project Workload Dashboard.

    python dashboards/workload/build.py --env dev    # writes dist/dev/index.html  (git branch DEV)
    python dashboards/workload/build.py --env prod   # writes dist/prod/index.html (git branch main)

One artifact and one git branch per environment (config.json); the build stops on any other
branch unless --no-branch-check is given.

Embeds what the page cannot read by itself: the board's filter, the team mapping (the same
config/org-teams.json + overrides the Sprint Dashboard uses) and the sprints of board 318, so
a future sprint with no tickets can still be picked. The board data needs JIRA_EMAIL and
JIRA_API_TOKEN (read-only GET); without them the page only knows the sprints that have tickets.
"""
import argparse
import base64
import html
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SRC = REPO / "plugins" / "ioproject-assistant" / "src"
sys.path.insert(0, str(SRC))
from ioassistant import brand, dashboard, sprintchanges  # noqa: E402


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def load_config(folder: Path = HERE) -> dict:
    """config.json, plus the git-ignored config.local.json (share links with their ?sk= keys)."""
    cfg = load(folder / "config.json")
    for env, extra in load(folder / "config.local.json").get("environments", {}).items():
        cfg["environments"].setdefault(env, {}).update(extra)
    return cfg


def current_branch() -> str:
    try:
        r = subprocess.run(["git", "-C", str(REPO), "rev-parse", "--abbrev-ref", "HEAD"],
                           capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return ""
    return r.stdout.strip() if r.returncode == 0 else ""


def check_branch(env: str, cfg: dict, branch: str = None) -> str:
    """An error message when the checked-out branch is not the one this environment follows."""
    want = cfg["environments"][env]["branch"]
    branch = current_branch() if branch is None else branch
    if branch != want:
        return ("environment '%s' is built from branch '%s' but the checked-out branch is '%s'. "
                "Switch branch, or pass --no-branch-check." % (env, want, branch or "(unknown)"))
    return ""


def team_rows() -> list:
    path = SRC.parent / "config" / "org-teams.json"
    data = dashboard.orgteams.apply_overrides(json.loads(path.read_text(encoding="utf-8")))
    return dashboard.snapshot_rows(data)


def board_sprints() -> list:
    try:
        found = sprintchanges.board_sprints(sprintchanges.JIRA_SITE, sprintchanges._token(), "active,closed,future")
    except Exception as e:  # no token or offline: build without the list
        print("note: board sprints not embedded (%s)" % e, file=sys.stderr)
        return []
    dated = sorted((s for s in found if s.get("state") == "closed"), key=lambda s: s.get("startDate") or "")[-4:]
    keep = dated + [s for s in found if s.get("state") != "closed"]
    return [{k: s.get(k) for k in ("id", "name", "state", "startDate", "endDate")} for s in keep]


def board_jql() -> str:
    """The clause of the board's own filter, so the page pulls the same spaces as the board."""
    try:
        token, get = sprintchanges._token(), sprintchanges._get
        site = sprintchanges.JIRA_SITE
        cfg = get(site, "/rest/agile/1.0/board/%d/configuration" % sprintchanges.BOARD_ID, {}, token)
        jql = get(site, "/rest/api/3/filter/%s" % cfg["filter"]["id"], {}, token)["jql"]
        return re.split(r"\s+ORDER\s+BY\s+", jql, flags=re.I)[0]
    except Exception as e:  # no token or offline: use the filter as it was when this was written
        print("note: board filter not read (%s)" % e, file=sys.stderr)
        return 'project in (IOSP, COR, DBA, "Corporate IT Network Team")'


def report_blocks(env: str) -> tuple:
    """(header links, footer) as the report and the Sprint retro dashboard show them, plus this dashboard's link.
    A dev build links the dev dashboards, a prod build the prod ones."""
    retro = load_config(HERE.parent / "sprint-retro")["environments"][env]
    mine = load_config()["environments"][env]
    saved = os.environ.pop("SHAREPOINT_REPORT_FOLDER_URL", None)
    try:
        links = brand.header_links()
    finally:
        if saved is not None:
            os.environ["SHAREPOINT_REPORT_FOLDER_URL"] = saved
    for label, e in (("SprintDashboard", retro), ("ProjectDashboard", mine)):
        url = e.get("shareUrl") or e["url"]
        links += ' &nbsp;|&nbsp; <a href="%s" target="_blank" rel="noopener">%s</a>' % (html.escape(url, quote=True), label)
    return links, brand.footer()


def logo_uri() -> str:
    data = (brand.BRAND_DIR / "sectigo-logo-light.png").read_bytes()
    return "data:image/png;base64," + base64.b64encode(data).decode("ascii")


def js(value) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def build_page(env: str, sprints: list = None, jql: str = None) -> str:
    """The page of one environment; sprints and jql are read from Jira unless given."""
    e = load_config()["environments"][env]
    dev = bool(e.get("badge"))
    links, footer = report_blocks(env)
    values = {
        "TITLE": html.escape(e["title"]),
        "DEVMARK": '<span class="devmark">DEV:</span> ' if dev else "",
        "STORE": js("wl.dev." if dev else "wl."),
        "TEAMS": js(team_rows()),
        "SPRINTS": js(board_sprints() if sprints is None else sprints),
        "BOARDJQL": js(board_jql() if jql is None else jql),
        "LOGO": logo_uri(),
        "LINKS": links,
        "FOOTER": footer,
    }
    page = (HERE / "src" / "index.src.html").read_text(encoding="utf-8")
    return re.sub(r"@@([A-Z]+)@@", lambda m: values[m.group(1)], page)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cfg = load_config()
    ap.add_argument("--env", required=True, choices=sorted(cfg["environments"]), help="prod = branch main, dev = branch DEV")
    ap.add_argument("--no-branch-check", action="store_true", help="build even if the git branch does not match")
    args = ap.parse_args(argv)
    if not args.no_branch_check:
        err = check_branch(args.env, cfg)
        if err:
            print("STOP:", err, file=sys.stderr)
            return 2
    page = build_page(args.env)
    out = HERE / "dist" / args.env / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
    e = cfg["environments"][args.env]
    print("built %s (%d bytes)\nNext, ask Claude to publish it to the artifact %s (%s)."
          % (out, len(page.encode("utf-8")), e["slug"], e["url"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
