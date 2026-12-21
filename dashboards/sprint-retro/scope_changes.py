#!/usr/bin/env python3
"""Which issues were added to / removed from each loaded sprint after the sprint started (Jira change history).

    python dashboards/sprint-retro/scope_changes.py              # the sprints named in src/datasets/issues.json
    python dashboards/sprint-retro/scope_changes.py --sprints "I&O 26.51" "I&O 26.50"

Writes dashboards/sprint-retro/scope.json (git-ignored, read by build.py and embedded in the page). The dashboard's
Jira call only sees each issue's *current* sprints, so the change history has to come from here; the numbers are as of
the moment this script ran, not live. Needs JIRA_EMAIL and JIRA_API_TOKEN (~/.ioassistant/secrets.env, the same as the
plugin's sprint changes); it only does read-only GETs. Standard library only; it reuses the plugin's Jira helpers.

Rules, per sprint S with start time T and cutoff C (C = the earliest of the sprint's planned end, its completion time
and now: a sprint is often completed a day late, and the leftovers are moved on by hand after the planned end, which is
housekeeping and not a change made during the sprint):

* added   : an issue that was not in S at T and joined S in (T, C], whether or not it is still a member (this is Jira's
            own "added during the sprint"; the Sprint Report agrees). An issue created straight into S after T has no
            Sprint history entry; it counts as added on its creation time.
* removed : an issue that left S in (T, C] and is not a member of S now. An issue that was added and then removed is
            in both lists. A removal and re-add leaves an original member untouched.
* Issues carried over when a sprint is completed keep the closed sprint in their Sprint field, so they are not removals.

Jira cannot search the history of the Sprint field ("sprint was ..." is rejected), so, like the plugin's sprint changes,
this reads every board issue updated since the earliest sprint start (a sprint change updates the issue) together with
the members of each sprint, with their change history expanded, and works the rules out here.
"""
import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "plugins" / "ioproject-assistant" / "src"))
from ioassistant import sprintchanges as sc  # noqa: E402  (the plugin's Jira helpers)

OUT = HERE / "scope.json"
DATASET = HERE / "src" / "datasets" / "issues.json"


def sprint_events(issue: dict, sid, histories=None) -> list:
    """[(when, joined)] for every change of the Sprint field that adds or drops sprint `sid`, oldest first."""
    sid, out = str(sid), []
    hists = histories if histories is not None else (issue.get("changelog") or {}).get("histories", [])
    for hist in hists:
        when = sc._local(hist.get("created"))
        for item in hist.get("items", []):
            if item.get("field") != "Sprint" or when is None:
                continue
            before, after = sc._ids(item.get("from")), sc._ids(item.get("to"))
            if (sid in before) != (sid in after):
                out.append((when, sid in after))
    return sorted(out, key=lambda e: e[0])


def classify(issue: dict, sid, start, cutoff, member_now: bool, histories=None) -> tuple:
    """(added, removed) for one issue and one sprint, see the module doc."""
    events = sprint_events(issue, sid, histories)
    created = sc._local((issue.get("fields") or {}).get("created"))
    made_after = bool(created and created > start)
    if made_after and not any(joined for _, joined in events) and (member_now or events):
        events.insert(0, (created, True))  # created straight into the sprint (a member now, or seen leaving it): no history entry, so use the creation
    before_start = [joined for when, joined in events if when <= start]
    if before_start:
        at_start = before_start[-1]
    elif events:
        at_start = not events[0][1]  # the first change tells what it was before
    else:
        at_start = member_now and not made_after
    window = [joined for when, joined in events if start < when <= cutoff]
    added = not at_start and any(window)
    removed = (not member_now) and any(not j for j in window)
    return added, removed


def cutoff_of(sp: dict, now):
    """The end of the period in which a change still counts as made during sprint `sp`."""
    limits = [now]
    for key in ("endDate", "completeDate"):
        when = sc._local(sp.get(key))
        if when:
            limits.append(when)
    return min(limits)


def histories_of(site: str, token: str, issue: dict) -> list:
    """The issue's full change history; pages through /changelog when the expanded one is cut short."""
    log = issue.get("changelog") or {}
    hists = list(log.get("histories", []))
    total = log.get("total", len(hists))
    at = len(hists)
    while at < total:
        page = sc._get(site, f"/rest/api/2/issue/{issue['key']}/changelog", {"startAt": at, "maxResults": 100}, token)
        values = page.get("values", [])
        if not values:
            break
        hists += values
        at += len(values)
    return hists


def paged(site: str, token: str, path: str, params: dict) -> list:
    out, at = [], 0
    while True:
        page = sc._get(site, path, {**params, "startAt": at, "maxResults": sc.PAGE}, token).get("issues", [])
        out += page
        if len(page) < sc.PAGE:
            return out
        at += sc.PAGE


def loaded_names() -> list:
    """The sprint names quoted in the dashboard's JQL."""
    jql = json.loads(DATASET.read_text(encoding="utf-8"))["source"]["args"]["jql"]
    return re.findall(r'"([^"]+)"', jql)


def iso(dt) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def compute(site: str, names: list, now=None) -> dict:
    token = sc._token()
    now = now or datetime.now(timezone.utc)
    board = {s["name"]: s for s in sc.board_sprints(site, token, "active,closed,future")}
    result = {"generated": iso(now), "sprints": {}, "added": {}, "removed": {}}
    found = []
    for name in names:
        sp = board.get(name)
        start = sc._local(sp.get("startDate")) if sp else None
        if not sp or not start or sp.get("state") == "future":
            print(f"  {name}: not found on board {sc.BOARD_ID} or not started, skipped", file=sys.stderr)
            continue
        found.append((name, sp, start))
    if not found:
        return result
    fields = {"fields": "created", "expand": "changelog"}
    since = min(start for _, _, start in found).date().isoformat()
    issues = {i["key"]: i for i in paged(site, token, f"/rest/agile/1.0/board/{sc.BOARD_ID}/issue",
                                         {**fields, "jql": f'updated >= "{since}"'})}
    print(f"  {len(issues)} board issues updated since {since}")
    members = {}
    for name, sp, _ in found:
        members[name] = set()
        for i in paged(site, token, f"/rest/agile/1.0/sprint/{sp['id']}/issue", fields):
            issues.setdefault(i["key"], i)  # Done issues can be missing from the board query
            members[name].add(i["key"])
    hist = {key: histories_of(site, token, i) for key, i in issues.items()}
    for name, sp, start in found:
        cutoff = cutoff_of(sp, now)
        added, removed = [], []
        for key in sorted(issues):
            a, r = classify(issues[key], sp["id"], start, cutoff, key in members[name], hist[key])
            if a:
                added.append(key)
            if r:
                removed.append(key)
        result["sprints"][name] = {"id": sp["id"], "state": sp.get("state"), "start": iso(start), "cutoff": iso(cutoff)}
        result["added"][name], result["removed"][name] = added, removed
        print(f"  {name}: {len(members[name])} members, {len(added)} added, {len(removed)} removed after the start")
    return result


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sprints", nargs="+", help="sprint names (default: the ones in src/datasets/issues.json)")
    ap.add_argument("--site", default=sc.JIRA_SITE)
    args = ap.parse_args(argv)
    names = args.sprints or loaded_names()
    print("Reading the Jira change history of: " + ", ".join(names))
    try:
        data = compute(args.site, names)
    except SystemExit:
        raise
    except OSError as exc:
        print(f"Jira not reachable: {exc}", file=sys.stderr)
        return 1
    OUT.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {OUT.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
