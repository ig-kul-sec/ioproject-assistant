"""Render the IO Project Assistant HTML status report from merged run data."""
from __future__ import annotations

import json
import math
import re
from datetime import date, datetime, timedelta
from urllib.parse import quote
from zoneinfo import ZoneInfo
from html import escape, unescape
from pathlib import Path

from . import brand, orgteams, resources, spend

NA = "n/a"


def _t(value) -> str:
    return escape(str(value)) if value not in (None, "") else NA


ISO_DATE = re.compile(r"(?<![\w/.-])\d{4}-(\d{2})-(\d{2})(?:T[\d:.]+(?:Z|[+-]\d{2}:?\d{2})?)?(?![\w-])")
MD_DATE = re.compile(r"(?<![\w/.:-])(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])(?![\w-])")
TICKET_IN_TEXT = re.compile(r"(?<![\w/-])((?:IOSP|RM|COR)-\d+)(?![\w-])")
# an already linked key followed by bare numbers: "IOSP-1004/1005", "IOSP-1004, 1005", "IOSP-1004 and 1005"
LINKED_SHORT = re.compile(r">((?:IOSP|RM|COR)-)(\d+)</a>((?:\s*(?:/|,|\band\b)\s*\d+(?![\w-]))+)")


def _md(value) -> str:
    """Date as mm/dd; ISO dates and timestamps are converted, other text is returned as is."""
    text = str(value or "")
    m = re.fullmatch(r"\d{4}-(\d{2})-(\d{2})(?:T.*)?", text)
    return f"{m.group(1)}/{m.group(2)}" if m else text


def _dated(value) -> str:
    """Escaped text with dates shown as mm/dd (no ticket links, safe inside an anchor)."""
    text = escape(str(value))
    text = ISO_DATE.sub(lambda m: f"{m.group(1)}/{m.group(2)}", text)
    return MD_DATE.sub(lambda m: f"{m.group(1)}/{m.group(2)}", text)


def _rich(value, base: str = "") -> str:
    """Escaped free text with dates shown as mm/dd and Jira keys (IOSP/RM/COR) turned into links."""
    if value in (None, ""):
        return NA
    text = _dated(value)
    base = base or JIRA_BROWSE
    text = TICKET_IN_TEXT.sub(lambda m: _ticket_link(m.group(1), base), text)
    return LINKED_SHORT.sub(lambda m: _short_tickets(m, base), text)


def _short_tickets(m, base: str) -> str:
    """'IOSP-1004/1005' shorthand: link each extra number as a key with the same prefix (and digit count)."""
    prefix, first, rest = m.groups()

    def one(n):
        num = n.group(2)
        return n.group(1) + (_ticket_link(prefix + num, base) if len(num) == len(first) else num)

    return f">{prefix}{first}</a>" + re.sub(r"(\s*(?:/|,|\band\b)\s*)(\d+)(?![\w-])", one, rest)


def _date_td(value) -> str:
    """Table cell with a date as mm/dd; the ISO value is kept for correct column sorting."""
    text = str(value or "")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}.*", text):
        return f'<td data-s="{escape(text[:10], quote=True)}">{_rich(value)}</td>'
    return f"<td>{_rich(value)}</td>"


def _overdue_days(ticket: dict, today: date) -> int | None:
    """Days past the due date (End, else Due) for a ticket that is not closed or done (RM: Success); None when it is not overdue."""
    if _is_done(ticket):
        return None
    try:
        late = (today - date.fromisoformat(str(ticket.get("end") or ticket.get("due") or "")[:10])).days
    except ValueError:
        return None
    return late if late > 0 else None


def _end_td(ticket: dict, days: int | None) -> str:
    """The End cell; an overdue ticket also says how many days late in words (the colour is not the only signal)."""
    if not days:
        return _date_td(ticket.get("end") or ticket.get("due"))
    value = ticket.get("end") or ticket.get("due")
    return (f'<td class="od" data-s="{escape(str(value)[:10], quote=True)}">{_rich(value)} '
            f'<span class="odn">overdue {days} d</span></td>')


def _ref_date(data: dict) -> date:
    """The day the report is about: the end of the analysis window, else when it was generated (America/New_York), else today."""
    end = _local((data.get("window") or {}).get("to")) or _local(data.get("generated_at"))
    return end.date() if end else date.today()


def _safe_url(url) -> str | None:
    """Only http(s) links are made clickable; anything else is rendered as text."""
    url = str(url or "")
    return url if url.lower().startswith(("http://", "https://")) else None


def _link(label, url) -> str:
    safe = _safe_url(url)
    if not safe:
        return _dated(label or url) if (label or url) else NA
    return f'<a href="{escape(safe, quote=True)}" target="_blank" rel="noopener">{_dated(label) if label else escape(safe)}</a>'


def _days(start, end):
    try:
        return (date.fromisoformat(end) - date.fromisoformat(start)).days + 1
    except (TypeError, ValueError):
        return None


def _anchor(name) -> str:
    return escape(str(name or "project").replace(" ", "-"), quote=True)


RAG = {
    "on track": ("On track", "ok"), "on-track": ("On track", "ok"), "green": ("On track", "ok"),
    "at risk": ("At risk", "risk"), "at-risk": ("At risk", "risk"), "amber": ("At risk", "risk"),
    "off track": ("Off track", "off"), "off-track": ("Off track", "off"), "red": ("Off track", "off"),
}
DONE_WORDS = ("done", "closed", "resolved", "complete")
COMPACT_TICKET_CAP: int | None = None  # active tickets per project in the upload copy; None = all (about 250 KB). 20 gives about 170 KB.
TOP_NOTES = 3


def _rag(p: dict) -> tuple[str, str]:
    return RAG.get(str(p.get("status") or "").strip().lower(), ("Not rated", "na"))


def _pill(p: dict) -> str:
    label, cls = _rag(p)
    return f'<span class="pill {cls}">{label}</span>'


def _card(label, value, sub="") -> str:
    return (
        f'<div class="kpi"><div class="kpi-v">{value}</div><div class="kpi-l">{escape(label)}</div>'
        + (f'<div class="kpi-s">{sub}</div>' if sub else "")
        + "</div>"
    )


def _sprint_url(name) -> str:
    """Jira issue navigator listing the tickets of a sprint, newest update first."""
    jql = f'sprint = "{name}" order by updated DESC'
    return f"{JIRA_BROWSE.rsplit('browse/', 1)[0]}issues/?jql={quote(jql)}"


def _period_label(window) -> str:
    """'mm/dd - mm/dd' for the analysis window (America/New_York)."""
    try:
        start, end = _local(window["from"]), _local(window["to"])
    except (TypeError, KeyError):
        return NA
    return f"{start:%m/%d} - {end:%m/%d}" if start and end else NA


def _sprint_changes(sprint: dict, window=None) -> str:
    """Tickets added to or removed from the sprint during the analyzed period, with date and who did it."""
    changes = sprint.get("changes") or []
    period = _period_label(window)
    added = sum(1 for c in changes if c.get("action") == "added")
    if not changes:
        return f"<p>No tickets were added to or removed from the sprint during the analyzed period ({period}).</p>"
    rows = "".join(
        f"<tr>{_date_td(c.get('date'))}<td>{_t(str(c.get('action') or '').capitalize())}</td>"
        f"<td>{_link(c.get('key'), c.get('url'))}</td><td>{_t(c.get('name'))}</td><td>{_t(c.get('status'))}</td>"
        f"<td>{_t(c.get('assignee'))}</td><td>{_t(c.get('by'))}</td><td>{_t(c.get('other_sprint'))}</td></tr>"
        for c in changes
    )
    return (
        f"<p>During the analyzed period ({period}): {added} added, {len(changes) - added} removed.</p>"
        "<table><tr><th>Date</th><th>Action</th><th>Ticket</th><th>Ticket name</th><th>Status</th>"
        "<th>Responsible</th><th>Done by</th><th>Other sprint</th></tr>" + rows + "</table>"
        "<p class='note'>From the Jira change history of the Sprint field. A ticket moved between sprints shows as "
        "removed from one and added to the other; 'Other sprint' is where it came from or went to.</p>"
    )


STATUS_ORDER = ("backlog", "to do", "in progress", "qa", "on hold", "unassigned", "done", "success")  # workflow order


def _status_rank(status) -> int:
    """Position of a Jira status in the workflow order; statuses not listed (Rejected, ...) sort after Done."""
    name = re.sub(r"[\s_-]+", " ", str(status or "").strip().lower()).replace("todo", "to do")
    return STATUS_ORDER.index(name) if name in STATUS_ORDER else len(STATUS_ORDER)


def _sprint_body(sprint: dict, base: str = "", today: date | None = None) -> str:
    """One sprint: the same columns as "Jira tickets for this project (active)"; tickets past their end date are highlighted."""
    base, today = base or JIRA_BROWSE, today or date.today()
    dur = _days(sprint.get("start"), sprint.get("end"))
    tickets = sorted(sprint.get("tickets", []), key=lambda t: _status_rank(t.get("status")))  # stable: Jira order within a status
    done = sum(1 for t in tickets if _is_done(t))
    pct = f"{round(100 * done / len(tickets))}%" if tickets else NA
    def row(t: dict) -> str:
        days = None if _tgroup(t) in ("Done", "Rejected") else _overdue_days(t, today)  # Done, QA and Rejected are on-track
        cls = ' class="overdue"' if days else ""
        epic = (f"{_ticket_link(t.get('parent'), base)} {_t(t.get('parent_name'))}" if t.get("parent") else NA)
        return (
            f"<tr{cls}><td>{_ticket_link(t, base)}</td>"
            f"<td>{_rich(t.get('name') or t.get('summary'), base)}</td><td>{_t(t.get('status'))}</td>"
            f"<td>{_t(t.get('priority'))}</td><td>{epic}</td><td>{_t(t.get('assignee'))}</td>"
            f"{_end_td(t, days)}<td>{_t(t.get('sprints'))}</td>{_date_td(t.get('updated'))}"
            f"<td>{', '.join(_ticket_link(r, base) for r in t.get('related') or []) or NA}</td></tr>"
        )

    rows = "".join(row(t) for t in tickets)
    return (
        (f"<p>{_link('JIRA Tickets Link: Sprint ' + str(sprint['name']), _sprint_url(sprint['name']))}</p>"
         if sprint.get("name") else "")
        + f"<p><b>{_t(sprint.get('name'))}</b>: {_t(_md(sprint.get('start')))} to {_t(_md(sprint.get('end')))}"
        f" ({dur if dur is not None else NA} days). {done} of {len(tickets)} tickets done ({pct}).</p>"
        f"<details class=\"sub\"><summary>All {len(tickets)} sprint tickets</summary>"
        "<table class='tix'><tr><th>Key</th><th>Summary</th><th>Status</th><th>Priority</th><th>Epic</th><th>Assignee</th>"
        f"<th>Due date</th><th>Sprints</th><th>Updated</th><th>Related tickets</th></tr>{rows}</table></details>"
    )


def _bars(rows: list, total: bool = False, stacked: bool = False, classes: list | None = None) -> str:
    """Horizontal bar chart in CSS. rows: (label, value) or, when stacked, (label, done, open, ...).
    total=True adds a closing "Total" row (no bar) with the sum of all rows.
    classes: the colour class of each segment (stacked) or of each row (not stacked); default forest / spearmint."""
    top = max((sum(r[1:]) for r in rows), default=0) or 1
    out = []
    for i, r in enumerate(rows):
        label, vals = r[0], r[1:]

        def cls(k: int) -> str:
            if classes:
                return f" {classes[k] if stacked else classes[i]}"
            return " open" if stacked and k else ""

        segs = "".join(
            f"<i class='seg{cls(k)}' style='width:{100 * v / top:.1f}%'></i>"
            for k, v in enumerate(vals) if v
        )
        out.append(f"<div class='bar'><span class='bl'>{_t(label)}</span><span class='bt'>{segs}</span>"
                   f"<span class='bv'>{sum(vals)}</span></div>")
    if total:
        out.append(f"<div class='bar total'><span class='bl'>Total</span><span class='bt'></span>"
                   f"<span class='bv'>{sum(sum(r[1:]) for r in rows)}</span></div>")
    return "<div class='bars'>" + "".join(out) + "</div>"


UNASSIGNED = "Unassigned"


def _done_open(tickets: list) -> tuple:
    """(done, not done) ticket counts."""
    done = sum(1 for t in tickets if _is_done(t))
    return done, len(tickets) - done


NOTES = {orgteams.OTHER: "reporting to other managers", UNASSIGNED: "no assignee"}


def _team_workload(tickets: list, roster: dict) -> str:
    """Tickets per team (reporting lines from Ardoq): stacked done/not-done bars plus a workload table."""
    index = orgteams.team_index(roster)
    teams = roster.get("teams", [])
    stats = {t["name"]: [0, 0] for t in teams}
    stats[orgteams.OTHER] = [0, 0]
    stats[UNASSIGNED] = [0, 0]
    others: dict = {}
    for t in tickets:
        who = t.get("assignee")
        team = orgteams.team_of(index, who) if who else UNASSIGNED
        stats[team][0 if _is_done(t) else 1] += 1
        if team == orgteams.OTHER:
            others[who] = others.get(who, 0) + 1
    info = {t["name"]: t for t in teams}
    order = [t["name"] for t in teams] + [orgteams.OTHER, UNASSIGNED]

    def label(name: str) -> str:
        return f"{name} ({info[name]['manager']})" if name in info and info[name].get("manager") else name

    rows = "".join(
        f"<tr><td>{_t(name)}</td><td>{_t(info[name].get('manager')) if name in info else NOTES.get(name, NA)}</td>"
        + (f"<td>{orgteams.headcount(info[name])}</td>" if name in info else f"<td>{NA}</td>")
        + f"<td>{sum(stats[name])}</td><td>{stats[name][0]}</td><td>{stats[name][1]}</td>"
        + (f"<td>{sum(stats[name]) / orgteams.headcount(info[name]):.1f}</td>" if name in info else f"<td>{NA}</td>")
        + "</tr>"
        for name in order
    ) + (
        f"<tr class='total'><td><b>Total</b></td><td></td><td>{sum(orgteams.headcount(t) for t in teams)}</td>"
        f"<td><b>{sum(sum(s) for s in stats.values())}</b></td><td><b>{sum(s[0] for s in stats.values())}</b></td>"
        f"<td><b>{sum(s[1] for s in stats.values())}</b></td><td>{NA}</td></tr>"
    )
    other_note = (" Other: " + ", ".join(f"{escape(n)} ({c})" for n, c in sorted(others.items(), key=lambda kv: (-kv[1], kv[0])))
                  + ".") if others else ""
    asof = roster.get("as_of")
    return (
        "<p class='legend'><i class='seg'></i> done <i class='seg open'></i> not done</p>"
        + _bars([(label(n), *stats[n]) for n in order], total=True, stacked=True)
        + "<table><tr><th>Team</th><th>Manager</th><th>People</th><th>Tickets</th><th>Done</th><th>Not done</th>"
          f"<th>Tickets per person</th></tr>{rows}</table>"
        + f"<p class='note'>Teams follow the reporting lines in Ardoq (Organization structure), "
          f"{'live for this run' if roster.get('live') else 'static snapshot dated ' + escape(str(asof or NA))}; "
          f"the manager counts as part of the team. Other = assignees reporting to other managers; "
          f"Unassigned = tickets with no assignee, so the total matches all sprint tickets.{other_note}</p>"
    )


def _idle_employees(tickets: list, roster: dict) -> str:
    """Per team, the employees (Ardoq roster members) with no ticket in this sprint, whatever its status."""
    idle = orgteams.idle(roster, [t.get("assignee") for t in tickets])
    info = {t["name"]: t for t in roster.get("teams", [])}
    rows = "".join(
        f"<tr><td>{_t(name)}</td><td>{_t(info[name].get('manager'))}</td>"
        f"<td>{len(people)} of {len(info[name].get('members', []))}</td>"
        f"<td>{', '.join(escape(n) for n in people) or 'everyone has a ticket'}</td></tr>"
        for name, people in idle.items()
    )
    total = sum(len(p) for p in idle.values())
    return (f"<p>{total} employees have no ticket in this sprint (Done tickets count as assigned).</p>"
            f"<table><tr><th>Team</th><th>Manager</th><th>Without tickets</th><th>Employees</th></tr>{rows}</table>"
            "<p class='note'>Based on the Ardoq roster; managers are not counted as employees. "
            "Tickets are matched by name or email.</p>")


def _burndown(sprint: dict, today: date) -> str:
    """Open sprint tickets at the end of each working day against the ideal line, as an SVG line chart plus a table.

    Scope is the tickets in the sprint now. A done ticket counts from its Jira resolution date; one with no date
    counts as done on the report day only (the note says how many)."""
    try:
        start, end = date.fromisoformat(str(sprint["start"])[:10]), date.fromisoformat(str(sprint["end"])[:10])
    except (KeyError, ValueError):
        return f"<p>The burndown needs the sprint start and end dates: {NA}.</p>"
    days = [start + timedelta(days=i) for i in range((end - start).days + 1) if (start + timedelta(days=i)).weekday() < 5]
    tickets = [t for t in sprint.get("tickets") or [] if _tgroup(t) != "Rejected"]  # Rejected is removed scope
    if not days or not tickets:
        return f"<p>{NA}</p>"
    total, n = len(tickets), len(days)
    resolved = []  # date a done ticket was resolved; None when Jira gave no date
    for t in tickets:
        if _tgroup(t) == "Done":
            when = _local(t.get("resolved"))
            resolved.append(when.date() if when else None)
    unknown = sum(1 for r in resolved if r is None)
    last = max((d for d in days if d <= today), default=None)  # last working day with an actual figure

    def open_at(day: date) -> int:
        return total - sum(1 for r in resolved if r is not None and r <= day) - (unknown if day == last else 0)

    points = [("Start", total - sum(1 for r in resolved if r is not None and r < start), total)]
    points += [(f"{d:%m/%d}", open_at(d) if d <= today else None, round(total * (n - i) / n, 1)) for i, d in enumerate(days, 1)]
    w, h, ml, mr, mt, mb = 640, 270, 44, 16, 34, 40
    pw, ph = w - ml - mr, h - mt - mb

    def x(i: int) -> float:
        return round(ml + pw * i / n, 1)

    def y(v: float) -> float:
        return round(mt + ph * (1 - v / total), 1)

    grid = "".join(
        f"<line class='bd-grid' x1='{ml}' x2='{w - mr}' y1='{y(v)}' y2='{y(v)}'/><text class='bd-t' x='{ml - 6}' y='{y(v) + 4}' text-anchor='end'>{v:g}</text>"
        for v in sorted({0, round(total / 2), total})
    )
    labels = "".join(
        f"<text class='bd-t' x='{x(i)}' y='{h - mb + 16}' text-anchor='middle'>{escape(lbl)}</text>"
        for i, (lbl, _, _) in enumerate(points) if n <= 12 or i % 2 == 0 or i == n
    )
    ideal = " ".join(f"{x(i)},{y(p[2])}" for i, p in enumerate(points))
    actual_pts = [(i, p) for i, p in enumerate(points) if p[1] is not None]
    actual = " ".join(f"{x(i)},{y(p[1])}" for i, p in actual_pts)
    dots = "".join(f"<circle class='bd-dot' cx='{x(i)}' cy='{y(p[1])}' r='3.5'><title>{escape(p[0])}: {p[1]} open</title></circle>" for i, p in actual_pts)
    now = actual_pts[-1][1] if actual_pts else points[0]
    gap = round(now[1] - now[2])
    state = ("on the ideal line" if gap == 0 else f"{abs(gap)} ticket{'s' if abs(gap) != 1 else ''} {'behind' if gap > 0 else 'ahead of'} the ideal line")
    title = f"Sprint burndown: {now[1]} of {total} tickets open at {now[0]}, {state}"
    chart = (
        f"<svg class='bd' viewBox='0 0 {w} {h}' role='img' aria-label='{escape(title, quote=True)}'>"
        f"<line class='bd-ideal' x1='{ml}' x2='{ml + 26}' y1='14' y2='14'/><text class='bd-t' x='{ml + 32}' y='18'>Ideal</text>"
        f"<line class='bd-actual' x1='{ml + 90}' x2='{ml + 116}' y1='14' y2='14'/><text class='bd-t' x='{ml + 122}' y='18'>Open tickets</text>"
        f"{grid}<line class='bd-grid' x1='{ml}' x2='{ml}' y1='{mt}' y2='{h - mb}'/>{labels}"
        f"<polyline class='bd-ideal' points='{ideal}'/>"
        + (f"<polyline class='bd-actual' points='{actual}'/>{dots}" if len(actual_pts) > 1 else dots)
        + "</svg>"
    )
    rows = "".join(
        f"<tr><td>{escape(lbl)}</td><td>{ideal_v:g}</td><td>{NA if open_v is None else open_v}</td></tr>" for lbl, open_v, ideal_v in points
    )
    notes = ("Counts tickets, not story points. The scope is the tickets in the sprint now (Rejected excluded), so tickets added "
             "or removed during the sprint are not reflected (see \"Tickets added or removed\"). Done tickets count from their "
             "Jira resolution date (Eastern time).")
    if unknown:
        one = unknown == 1
        notes += (f" {unknown} done ticket{' has' if one else 's have'} no resolution date in Jira and "
                  f"{'counts' if one else 'count'} as done on {last:%m/%d} only.")
    return (
        f"<p>{escape(title)}.</p>{chart}"
        f"<table><tr><th>Day (end)</th><th>Ideal open</th><th>Open tickets</th></tr>{rows}</table>"
        f"<p class='note'>{notes}</p>"
    )


GROUP_CLASS = {"Done": "g-done", "In Progress": "g-prog", "To Do": "g-todo", "Rejected": "g-rej"}
GROUP_VAR = {"Done": "--forest", "In Progress": "--spearmint", "To Do": "--scout", "Rejected": "--coral"}
NOT_STARTED = ("backlog", "to do", "todo", "open", "unassigned", "")


def _tgroup(t: dict) -> str:
    """Sprint Dashboard group of a ticket: Rejected (removed scope), QA counts as Done, else Jira's status category
    (To Do / In Progress / Done). Without a category in the data it is derived from the status name."""
    status = re.sub(r"[\s_-]+", " ", str(t.get("status") or "").strip().lower())
    if status == "rejected":
        return "Rejected"
    if status == "qa":
        return "Done"
    cat = str(t.get("category") or "").strip().lower()
    if cat in ("done", "in progress", "to do"):
        return {"done": "Done", "in progress": "In Progress", "to do": "To Do"}[cat]
    if _is_done(t):
        return "Done"
    return "To Do" if status in NOT_STARTED else "In Progress"


def _pct(part: int, whole: int) -> float:
    """Percentage with one decimal, rounded half up (as the dashboard does)."""
    return math.floor(part / whole * 1000 + 0.5) / 10 if whole else 0.0


def _is_open(g: str) -> bool:
    return g in ("In Progress", "To Do")


def _time_left(sprint: dict, today: date) -> str:
    try:
        days = (date.fromisoformat(str(sprint["end"])[:10]) - today).days
    except (KeyError, ValueError):
        return NA
    return f"{days} day{'' if days == 1 else 's'} left" if days > 0 else "the sprint has ended"


def _dash_totals(sprint: dict, tickets: list, today: date) -> str:
    """Sprint totals: the headline sentence and the six tiles of the dashboard."""
    groups = [_tgroup(t) for t in tickets]
    n = groups.count
    total, rejected, done = len(tickets), n("Rejected"), n("Done")
    scope = total - rejected
    open_t = [t for t, g in zip(tickets, groups) if _is_open(g)]
    has_sprints = any("sprints" in t for t in tickets)
    blockers = sum(1 for t in open_t if t.get("priority") == "Blocker")
    carried = sum(1 for t in open_t if int(t.get("sprints") or 0) > 1)
    lead = (f"<p class='lead'><b>{done}</b> of <b>{scope}</b> in-scope tickets are delivered (<b>{_pct(done, scope):g}%</b>), "
            f"{_time_left(sprint, today)}. <b>{len(open_t)}</b> remain open and <b>{rejected}</b> were rejected.</p>")
    tiles = (
        _card("Delivered", done, "Done or QA")
        + _card("In progress", n("In Progress"), "Incl. documentation")
        + _card("Not started", n("To Do"), "Backlog, To Do, Unassigned")
        + _card("Rejected", rejected, f"{_pct(rejected, total):g}% of all tickets")
        + _card("Open blockers", blockers, "Priority Blocker, not done")
        + _card("Carried over", carried if has_sprints else NA, "Open, in 2+ sprints")
    )
    return lead + f"<div class='kpis'>{tiles}</div>"


def _dash_status(tickets: list) -> str:
    by: dict = {}
    for t in tickets:
        status = str(t.get("status") or "n/a")
        by.setdefault(status, [_tgroup(t), 0])[1] += 1
    rows = sorted(by.items(), key=lambda kv: (_status_rank(kv[0]), kv[0]))
    return _bars([(s, v[1]) for s, v in rows], total=True, classes=[GROUP_CLASS[v[0]] for _, v in rows])


def _dash_carried(tickets: list) -> str:
    if not any("sprints" in t for t in tickets):
        return f"<p>{NA}: the ticket data carries no sprint counts.</p>"
    counts = [0, 0, 0, 0]
    for t in tickets:
        if _is_open(_tgroup(t)):
            counts[min(max(int(t.get("sprints") or 1), 1), 4) - 1] += 1
    labels = ("1 sprint", "2 sprints", "3 sprints", "4+ sprints")
    return (_bars(list(zip(labels, counts)), classes=["g-todo", "g-rej", "g-rej", "g-rej"])
            + "<p class='note'>How many sprints each open ticket has been part of, this one included. Counts open tickets only.</p>")


def _say_do(rows: list, tickets: list, heads: list) -> str:
    """Pivot table: one row per group of tickets, a column per status in workflow order, plus Say/Do % (Done divided by the
    tickets that are not Rejected) and the total. rows: [(lead cells as html, tickets)]; a Total row closes the table."""
    status_group: dict = {}
    for t in tickets:
        status_group.setdefault(str(t.get("status") or "n/a"), _tgroup(t))
    statuses = sorted(status_group, key=lambda x: (_status_rank(x), x))

    def line(lead: list, tix: list, total_row: bool = False) -> str:
        count = {x: 0 for x in statuses}
        for t in tix:
            count[str(t.get("status") or "n/a")] += 1
        done = sum(1 for t in tix if _tgroup(t) == "Done")
        scope = len(tix) - sum(1 for t in tix if _tgroup(t) == "Rejected")
        say = f"{_pct(done, scope):g}%" if scope else NA
        cells = "".join(f"<td>{c}</td>" for c in lead)
        cells += f"<td class='n'>{say}</td><td class='n tc'>{len(tix)}</td>"
        for x in statuses:
            v = count[x]
            shade = "" if total_row or not v else (
                f" style='background:color-mix(in srgb,var({GROUP_VAR[status_group[x]]}) {min(40, 12 + v * 6)}%,transparent)'")
            cells += f"<td class='n{'' if v else ' z'}'{shade}>{v}</td>"
        return f"<tr>{cells}</tr>"

    head = ("".join(f"<th>{h}</th>" for h in heads) + "<th class='n'>Say/Do %</th><th class='n'>Total</th>"
            + "".join(f"<th class='n'>{_t(x)}</th>" for x in statuses))
    body = "".join(line(lead, tix) for lead, tix in rows)
    foot = line(["<b>Total</b>"] + [""] * (len(heads) - 1), tickets, True).replace("<tr>", "<tr class='tot'>", 1)
    return f"<table class='pv'><thead><tr>{head}</tr></thead><tbody>{body}</tbody><tfoot>{foot}</tfoot></table>"


def _dash_teams(tickets: list, roster: dict) -> str:
    """Say/Do status per team (reporting lines from Ardoq), with the team's manager."""
    index = orgteams.team_index(roster)
    info = {t["name"]: t for t in roster.get("teams", [])}
    by: dict = {}
    others: dict = {}
    for t in tickets:
        who = t.get("assignee")
        team = orgteams.team_of(index, who) if who else UNASSIGNED
        by.setdefault(team, []).append(t)
        if team == orgteams.OTHER:
            others[who] = others.get(who, 0) + 1
    order = [n for n in (*info, orgteams.OTHER, UNASSIGNED) if n in by]
    rows = [([_t(n), _t(info[n].get("manager")) if n in info else NOTES.get(n, "")], by[n]) for n in order]
    other_note = (" Other: " + ", ".join(f"{escape(n)} ({c})" for n, c in sorted(others.items(), key=lambda kv: (-kv[1], kv[0])))
                  + ".") if others else ""
    return (_say_do(rows, tickets, ["Team name", "Manager name"])
            + "<p class='note'>Number of tickets per team, with the team's manager. Teams follow the reporting lines in Ardoq "
              f"(Organization structure), {'live for this run' if roster.get('live') else 'static snapshot dated ' + escape(str(roster.get('as_of') or NA))}; "
              "the manager counts as part of the team. Other = assignees reporting to other managers; Unassigned = tickets with "
              "no assignee. Statuses run in workflow order and are shaded by group. Say/Do % is Done divided by the tickets that "
              f"are not Rejected.{other_note}</p>")


def _dash_epics(tickets: list, base: str) -> str:
    by: dict = {}
    for t in tickets:
        by.setdefault(t.get("parent") or "-", []).append(t)
    names = {k: (str(v[0].get("parent_name") or "").strip() or k) if k != "-" else "No epic / parent" for k, v in by.items()}
    rows = [([_ticket_link(k, base) if k != "-" else "", _t(names[k])], v)
            for k, v in sorted(by.items(), key=lambda kv: (-len(kv[1]), names[kv[0]]))]
    return (_say_do(rows, tickets, ["Story number", "Name"])
            + "<p class='note'>Number of tickets per epic or parent issue. Statuses run in workflow order (backlog first, then in "
              "progress, done, rejected) and are shaded by group. Say/Do % is Done divided by the tickets that are not Rejected.</p>")


def _dash_workload(tickets: list, roster: dict) -> tuple:
    """Workload by person (stacked by group, most tickets first) and the people rows for the discussion questions."""
    team_idx = orgteams.team_index(roster)
    people: dict = {}
    for t in tickets:
        who = t.get("assignee") or UNASSIGNED
        row = people.setdefault(who, {"Done": 0, "In Progress": 0, "To Do": 0, "Rejected": 0})
        row[_tgroup(t)] += 1
    ranked = sorted(people.items(), key=lambda kv: (-sum(kv[1].values()), -(kv[1]["In Progress"] + kv[1]["To Do"]), kv[0]))
    assigned = sum(sum(v.values()) for k, v in people.items() if k != UNASSIGNED)
    unassigned = sum(people.get(UNASSIGNED, {}).values())
    label = lambda n: n if n == UNASSIGNED else f"{n} ({orgteams.team_of(team_idx, n)})"  # noqa: E731
    legend = "".join(f"<i class='seg {GROUP_CLASS[g]}'></i> {name} " for g, name in
                     (("Done", "Done"), ("In Progress", "In progress"), ("To Do", "Not started"), ("Rejected", "Rejected")))
    html = (f"<p class='legend'>{legend}&middot; {len(people) - (1 if unassigned else 0)} employees account for {assigned} of {len(tickets)} tickets"
            + (f" &middot; {unassigned} unassigned" if unassigned else "") + "</p>"
            + _bars([(label(n), v["Done"], v["In Progress"], v["To Do"], v["Rejected"]) for n, v in ranked],
                    total=True, stacked=True, classes=[GROUP_CLASS[g] for g in ("Done", "In Progress", "To Do", "Rejected")])
            + "<p class='note'>Counts tickets, not story points or effort. Sorted by the total number of tickets.</p>")
    return html, ranked


def _dash_questions(tickets: list, ranked: list) -> str:
    """The dashboard's "Questions to open the discussion", with this sprint's numbers."""
    groups = [_tgroup(t) for t in tickets]
    total, rejected = len(tickets), groups.count("Rejected")
    open_t = [t for t, g in zip(tickets, groups) if _is_open(g)]
    blockers = sum(1 for t in open_t if t.get("priority") == "Blocker")
    carried = sum(1 for t in open_t if int(t.get("sprints") or 0) > 1)
    unassigned = sum(1 for t in open_t if not t.get("assignee"))
    top = None
    for name, v in ranked:  # the first of the list with the most open work
        if top is None or v["In Progress"] + v["To Do"] > top[1]:
            top = (name, v["In Progress"] + v["To Do"])
    items = [
        f"<b>{rejected}</b> tickets were rejected (<b>{_pct(rejected, total):g}%</b> of the sprint). Was scope pulled in too eagerly, or did requirements change?",
        f"<b>{blockers}</b> blocker-priority tickets are still open. What is stopping them?",
        f"<b>{carried}</b> open tickets have rolled over from earlier sprints. Should any be split, re-scoped or dropped?",
        (f"<b>{escape(top[0])}</b> carries the most open work (<b>{top[1]}</b> tickets). Is the load balanced?" if top else ""),
        f"<b>{unassigned}</b> open tickets have no assignee. Who owns them?",
    ]
    return "<ol class='talk'>" + "".join(f"<li>{i}</li>" for i in items if i) + "</ol>"


def _sprint_charts(sprint: dict, roster: dict | None = None, window=None, base: str = "", today: date | None = None) -> str:
    """The Sprint Dashboard sections for one sprint (no filters or buttons): totals, tickets by status, by sprints carried,
    burndown, Say/Do per team and per epic, workload by person, discussion questions; then the report's own sections
    (employees without tickets, tickets added or removed during the analysis period)."""
    tickets = sprint.get("tickets", [])
    if not tickets:
        return ""
    roster = roster if roster is not None else orgteams.load()
    base, today = base or JIRA_BROWSE, today or _ref_date({"window": window})
    workload, ranked = _dash_workload(tickets, roster)
    return (
        _sec(1, "Sprint at a glance",
             (f"<p>{_link('JIRA Tickets Link: Active sprint ' + str(sprint['name']), _sprint_url(sprint['name']))}</p>"
              if sprint.get("name") else "")
             + _dash_totals(sprint, tickets, today)
             + "<p class='note'>Statuses are current. QA counts as Done and Rejected is removed scope. Story points are not used: "
               "everything counts tickets.</p>")
        + _sec(2, "Tickets by status", _dash_status(tickets))
        + _sec(3, "Tickets by sprints carried", _dash_carried(tickets))
        + _sec(4, "Sprint burndown", _burndown(sprint, today))
        + _sec(5, "Say/Do status per team", _dash_teams(tickets, roster))
        + _sec(6, "Say/Do status per Epic", _dash_epics(tickets, base))
        + _sec(7, "Workload by person", workload)
        + _sec(8, "Questions to open the discussion", _dash_questions(tickets, ranked))
        + _sec(9, "Employees without tickets assigned in sprint (IOSP, COR, CITN, DBA)", _idle_employees(tickets, roster))
        + (_sec(10, "Tickets added or removed from the sprint (during analyzed period)", _sprint_changes(sprint, window))
           if sprint.get("changes") is not None else "")
    )


def _sprint(sprint: dict, past: list[dict] | None = None, base: str = "", today: date | None = None) -> str:
    """Collapsible subsections: each past sprint still active (oldest first), then the current one."""
    subs = [(f"Past sprint {s['name']} (not closed yet)" if s.get("name") else "Past sprint (not closed yet)", s)
            for s in past or []]
    subs += [(f"Current sprint {sprint['name']}" if sprint.get("name") else "Current sprint", sprint)] if sprint else []
    if not subs:
        return "<p>No sprint data.</p>"
    return "".join(_sec(i, title, _sprint_body(s, base, today)) for i, (title, s) in enumerate(subs, 1))


def _sprint_management(sprint: dict, past: list[dict] | None = None, roster: dict | None = None, window=None,
                       base: str = "", today: date | None = None) -> str:
    """Sprint management tab: board link, then the "Sprint charts" and "JIRA tickets" sections (each foldable)."""
    board = _link("JIRA ScrumBoard Link", brand.JIRA_BOARD_URL)
    charts = _sprint_charts(sprint or {}, roster, window, base, today) or "<p>No sprint tickets.</p>"
    return (f"<p>{board}</p>" + _top("Sprint charts", charts, ident="sprint-charts")
            + _top("JIRA tickets", _sprint(sprint, past, base, today), ident="sprint"))


def _links(links: dict) -> str:
    parts = [
        f"{_dated(source)}: {_link(it.get('label'), it.get('url'))}"
        for source, items in (links or {}).items()
        for it in items or []
    ]
    return " &middot; ".join(parts) or NA


def _ul(items: list[str]) -> str:
    return "<ul>" + "".join(items) + "</ul>" if items else f"<p>{NA}</p>"


JIRA_BROWSE = "https://sectigo.atlassian.net/browse/"
KEY_RE = re.compile(r"^[A-Z][A-Z0-9]+-\d+$")


def _ticket_link(ref, base: str) -> str:
    """Ticket reference (key string or {key,url}) as a hyperlink; plain text if it cannot be linked."""
    if isinstance(ref, dict):
        key, url = ref.get("key"), ref.get("url")
    else:
        key, url = ref, None
    key = str(key or "").strip()
    if not url and KEY_RE.match(key):
        url = base + key
    return _link(key, url) if key else NA


def _is_done(ticket: dict) -> bool:
    """Done, Closed, Resolved or Complete; on an RM (release management) ticket also Success."""
    status = str(ticket.get("status") or "").strip().lower()
    if str(ticket.get("key") or "").upper().startswith("RM-") and status == "success":
        return True
    return any(w in status for w in DONE_WORDS)


def _is_finished(ticket: dict) -> bool:
    """Done like _is_done, or Rejected: no open work is left, so the ticket is not "active" in the project ticket list."""
    return _is_done(ticket) or "rejected" in str(ticket.get("status") or "").strip().lower()


def _sec(n: int, text: str, body: str) -> str:
    return f'<details class="sub" open><summary class="sec"><span>{n}</span> {escape(text)}</summary>{body}</details>'


def _unique_links(items) -> list[dict]:
    """Drop repeated URLs, then number labels that still repeat ("recap 10/14 (1)", "(2)") so each link reads distinct."""
    seen, out = set(), []
    for it in items or []:
        key = it.get("url") or it.get("label")
        if key in seen:
            continue
        seen.add(key)
        out.append(dict(it))
    totals: dict = {}
    for it in out:
        totals[it.get("label")] = totals.get(it.get("label"), 0) + 1
    counter: dict = {}
    for it in out:
        label = it.get("label")
        if label and totals[label] > 1:
            counter[label] = counter.get(label, 0) + 1
            it["label"] = f"{label} ({counter[label]})"
    return out


def _link_list(items) -> str:
    rows = "".join(f"<li>{_link(it.get('label'), it.get('url'))}</li>" for it in _unique_links(items))
    return f"<ul>{rows}</ul>" if rows else f"<p>{NA}</p>"


def _summary(p: dict, base: str, today: date | None = None) -> str:
    items = p.get("summary")
    if not items:  # fall back to the latest notes when the merge did not write a summary
        items = [{"text": n} for n in p.get("notes", [])[:TOP_NOTES]]
    out = []
    for it in items:
        it = it if isinstance(it, dict) else {"text": it}
        refs = ", ".join(_ticket_link(k, base) for k in it.get("tickets") or [])
        out.append(f"<li>{_rich(it.get('text'), base)}" + (f" <span class='refs'>({refs})</span>" if refs else "") + "</li>")
    return (_ul(out) + _group("Risks", [f"<li>{_rich(r, base)}</li>" for r in p.get("risks", [])]) + _next_table(p, base, today))


def _group(label: str, items: list[str]) -> str:
    """A labelled bullet group under the summary bullets; left out when it has no items. The label is a fixed string."""
    return f"<p class='lbl'>{label}</p>{_ul(items)}" if items else ""


DUE_MD = re.compile(r"(0?[1-9]|1[0-2])[-/](0?[1-9]|[12]\d|3[01])")


def _due_date(value, today: date) -> date | None:
    """The date an action item is due, for ordering: yyyy-mm-dd (a time part is ignored) or mm-dd / mm/dd
    (this year; next year when that date is more than 180 days past). None when absent or not a date."""
    text = str(value or "").strip()
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        pass
    m = DUE_MD.fullmatch(text)
    if not m:
        return None
    for year in (today.year, today.year + 1):
        try:
            d = date(year, int(m.group(1)), int(m.group(2)))
        except ValueError:
            return None
        if (today - d).days <= 180:
            return d
    return None


# a parenthetical that holds only Jira keys: "(COR-12192)", "(COR-12185 and COR-12195)", "(IOSP-1004/1005)"
KEY_PAREN = re.compile(r"\s*\(\s*(?:IOSP|RM|COR)-\d+(?:\s*(?:,|/|&|\band\b)\s*(?:(?:IOSP|RM|COR)-)?\d+)*\s*\)")


def _paren_keys(chunk: str) -> list[str]:
    """The keys in a key-only parenthetical; the bare numbers of the 'IOSP-1004/1005' shorthand get the prefix before them."""
    prefix, keys = None, []
    for m in re.finditer(r"(?:(IOSP|RM|COR)-)?(\d+)", chunk):
        prefix = m.group(1) or prefix
        keys.append(f"{prefix}-{m.group(2)}")
    return keys


def _split_ticket_keys(text: str) -> tuple[str, list[str]]:
    """(action text, Jira keys for the ticket column). A key-only parenthetical moves out of the text into the column;
    a key written inside the sentence stays there and is listed in the column as well."""
    keys: list[str] = []

    def grab(m) -> str:
        keys.extend(_paren_keys(m.group(0)))
        return ""

    rest = KEY_PAREN.sub(grab, text).strip()
    if not rest:  # nothing but a key: keep the text as it is
        return text, TICKET_IN_TEXT.findall(text)
    return rest, list(dict.fromkeys(keys + TICKET_IN_TEXT.findall(rest)))


def _next_rows(p: dict, base: str, today: date | None = None) -> list[str]:
    """Table rows for the project's next action items, earliest due date first (undated items last, in their given
    order). An item due before the report day is highlighted like an overdue ticket; due on that day is not overdue."""
    today = today or date.today()
    rows = []
    for it in p.get("action_items") or []:
        it = it if isinstance(it, dict) else {"text": it}
        if not str(it.get("text") or "").strip():
            continue
        action, keys = _split_ticket_keys(str(it["text"]))
        tickets = ", ".join(_ticket_link(k, base) for k in keys) if keys else NA
        due = _due_date(it.get("due"), today)
        late = (today - due).days if due and due < today else None
        shown = due.isoformat() if due else it.get("due")  # the parsed date keeps column sorting right for "mm/dd" values
        due_td = _end_td({"due": shown}, late) if late else _date_td(shown)
        cls = ' class="overdue"' if late else ""
        rows.append((due, f"<tr{cls}>{due_td}<td>{_rich(action, base)}</td><td>{_t(it.get('owner'))}</td><td>{tickets}</td></tr>"))
    rows.sort(key=lambda r: (r[0] is None, r[0] or date.min))  # stable: equal or missing dates keep their order
    return [html for _, html in rows]


def _next_table(p: dict, base: str, today: date | None = None) -> str:
    """The "What's next" group: Due date | Action | Responsible | Jira ticket; left out when there are no action items."""
    rows = _next_rows(p, base, today)
    if not rows:
        return ""
    head = "<tr><th data-dir='asc'>Due date</th><th>Action</th><th>Responsible</th><th>Jira ticket</th></tr>"
    return f"<p class='lbl'>What's next</p><table>{head}{''.join(rows)}</table>"


def _jira_updates(p: dict, base: str, today: date | None = None, compact: bool = False) -> str:
    ju = p.get("jira_updates") or {}
    change, create = ju.get("change") or [], ju.get("create") or []
    today = today or date.today()
    by_key = {str(t.get("key")): t for t in p.get("tickets") or []}
    late = sorted(((d, t) for t in by_key.values() if (d := _overdue_days(t, today))),
                  key=lambda x: (-x[0], str(x[1].get("key"))))  # most overdue first
    if not change and not create and not late:
        return "<p>No Jira updates identified.</p>"
    html = ""
    if change:
        rows = "".join(
            f"<tr><td>{_ticket_link(c, base)}</td>"
            f"<td>{_rich(c.get('name') or c.get('summary') or (by_key.get(str(c.get('key'))) or {}).get('name'), base)}</td>"
            + (_end_td(by_key[str(c.get('key'))], _overdue_days(by_key[str(c.get('key'))], today))
               if str(c.get('key')) in by_key else _date_td(None))
            + f"<td>{_t(c.get('type'))}</td><td>{_rich(c.get('detail'), base)}</td><td>{_rich(c.get('reason'), base)}</td></tr>"
            for c in change
        )
        html += (
            "<p class='lbl'>Existing tickets to change</p>"
            "<table><tr><th>Ticket</th><th>Ticket name</th><th>Due</th><th>Change</th><th>What to do</th><th>Reason/Comment</th></tr>"
            + rows + "</table>"
        )
    if late:
        shown = late[:COMPACT_TICKET_CAP] if compact and COMPACT_TICKET_CAP else late
        rows = "".join(
            f"<tr class=\"overdue\"><td>{_ticket_link(t, base)}</td><td>{_rich(t.get('name') or t.get('summary'), base)}</td>"
            f"<td>{_t(t.get('status'))}</td><td>{_t(t.get('assignee'))}</td>{_end_td(t, d)}</tr>"
            for d, t in shown
        )
        more = (f"<p class='lbl'>{len(late) - len(shown)} more overdue tickets are left out of this copy "
                "(the most overdue are shown); the full list is in the local report.</p>") if len(shown) < len(late) else ""
        html += (
            "<p class='lbl'>Tickets past their due date (update the date, or close the ticket)</p>"
            "<table class='tix'><tr><th>Ticket</th><th>Ticket name</th><th>Status</th><th>Responsible</th><th>Due</th></tr>"
            + rows + "</table>" + more
        )
    if create:
        rows = "".join(
            f"<tr><td>{_rich(c.get('name'), base)}</td><td>{_rich(c.get('description'), base)}</td><td>{_rich(c.get('reason'), base)}</td>"
            f"{_date_td(c.get('start'))}{_date_td(c.get('end'))}<td>{_t(c.get('owner'))}</td></tr>"
            for c in create
        )
        html += (
            "<p class='lbl'>New tickets to create</p>"
            "<table><tr><th>Name</th><th>Description</th><th>Reason/Comment</th><th>Start</th><th>End</th><th>Responsible</th></tr>"
            + rows + "</table>"
        )
    return html


def _project_sources(p: dict, base: str) -> str:
    """Where the project lives: its Jira epic(s), SharePoint folder, Confluence page and project chats, plus the fixed
    resources of config/project-resources.json (a Jira strategic initiative and a Planner group only when the project has one)."""
    links = p.get("links") or {}
    fixed = resources.find(p.get("name"))
    name = p.get("name")
    links = {kind: resources.drop_excluded(items, name) for kind, items in links.items()}  # "exclude" in project-resources.json
    epics = [t for t in p.get("tickets") or [] if t.get("epic")
             and resources.drop_excluded([{"url": t.get("url") or base + str(t.get("key"))}], name)]
    known = {str(t.get("key")) for t in epics}
    more_epics = [x for x in resources.of_kind(fixed, "epic") if x["key"] not in known]  # the run's own epic rows win
    epic_rows = "".join(
        f"<li>{_ticket_link(t, base)}" + (f" {_rich(t.get('name') or t.get('summary'), base)}" if t.get("name") or t.get("summary") else "") + "</li>"
        for t in epics
    ) + "".join(f"<li>{_ticket_link(x, base)}</li>" for x in more_epics)
    # two columns, filled row by row: Jira epic(s) | SharePoint, Confluence | Project chats (labels as in the leadership report)
    groups = [
        (f"Jira {'epics' if len(epics) + len(more_epics) > 1 else 'epic'}", f"<ul>{epic_rows}</ul>" if epic_rows else f"<p>{NA}</p>"),
        ("SharePoint", _link_list(resources.of_kind(fixed, "sharepoint") + resources.drop_known(links.get("sharepoint"), resources.of_kind(fixed, "sharepoint")))),
        ("Confluence", _link_list((links.get("confluence") or []) + resources.of_kind(fixed, "confluence"))),
        ("Project chats", _link_list((links.get("teams") or []) + resources.of_kind(fixed, "chat"))),
    ]
    fixed_mail = resources.of_kind(fixed, "email")  # fixed Outlook threads of config/project-resources.json
    if links.get("email") or fixed_mail:  # Outlook "<PROJECT> - Project Status (yyyy/mm/dd)" emails used as a source in this run
        groups.append(("Outlook emails" if fixed_mail else "Outlook status emails",
                       _link_list(fixed_mail + [x for x in links.get("email") or [] if x.get("url") not in {m["url"] for m in fixed_mail}])))  # exact URL: an Outlook link's identity is in its query
    for kind, label in (("initiative", "Jira strategic initiative"), ("planner", "Planner")):
        if resources.of_kind(fixed, kind):
            groups.append((label, _link_list(resources.of_kind(fixed, kind))))
    return "<div class='res'>" + "".join(f"<div class='rg'><p class='lbl'>{label}</p>{body}</div>" for label, body in groups) + "</div>"


def _natural(text) -> list:
    """Sort key that orders numbers inside a name by value ("I&O 26.9" before "I&O 26.43")."""
    return [(1, int(x)) if x.isdigit() else (0, x.lower()) for x in re.split(r"(\d+)", str(text or "")) if x]


def _tickets(p: dict, base: str, compact: bool = False, sprint_of: dict | None = None, today: date | None = None) -> str:
    today = today or date.today()
    every = p.get("tickets") or []
    ts = sorted((t for t in every if not _is_finished(t)), key=lambda t: not t.get("epic"))  # active only (not done, closed or rejected), epic first
    closed, capped = len(every) - len(ts), 0
    if compact and COMPACT_TICKET_CAP:  # optional: the upload copy shows only the first COMPACT_TICKET_CAP active tickets
        capped, ts = max(0, len(ts) - COMPACT_TICKET_CAP), ts[:COMPACT_TICKET_CAP]

    def sprint(t):
        return t.get("sprint") or (sprint_of or {}).get(str(t.get("key")))

    # default order: sprint ascending (tickets without a sprint last), epic first within a sprint; the Sprint header is marked "asc"
    ts = sorted(ts, key=lambda t: (not sprint(t), _natural(sprint(t)), not t.get("epic"), _natural(t.get("key"))))
    notes = []
    if closed:
        notes.append(f"{closed} closed, done or rejected ticket{' is' if closed == 1 else 's are'} not listed.")
    if capped:
        notes.append(f"{capped} more active ticket{' is' if capped == 1 else 's are'} left out of this copy "
                     f"(the first {COMPACT_TICKET_CAP} are shown); the full list is in the local report.")
    note = f"<p class='lbl'>{' '.join(notes)}</p>" if notes else ""
    if not ts:
        return f"<p>No active tickets.</p>{note}" if every else f"<p>{NA}</p>"
    rows = "".join(
        f"<tr class=\"{'active overdue' if _overdue_days(t, today) else 'active'}\"><td>{_ticket_link(t, base)}</td>"
        f"<td>{_rich(t.get('name') or t.get('summary'), base)}</td><td>{_t(t.get('status'))}</td>"
        f"<td>{_t(sprint(t))}</td>"
        f"<td>{_t(t.get('assignee'))}</td>{_date_td(t.get('start'))}{_end_td(t, _overdue_days(t, today))}"
        f"<td>{', '.join(_ticket_link(r, base) for r in t.get('related') or []) or NA}</td></tr>"
        for t in ts
    )
    return (
        "<table class='tix'><tr><th>Ticket #</th><th>Ticket name</th><th>Status</th><th data-dir='asc'>Sprint</th><th>Responsible</th>"
        f"<th>Start</th><th>End</th><th>Related tickets</th></tr>{rows}</table>" + note
    )


# line icons (brand 6.3: single-weight stroke, rounded, currentColor)
ICON_COLLAPSE = "<path d='M7 4l5 5 5-5'/><path d='M7 20l5-5 5 5'/>"
ICON_EXPAND = "<path d='M7 9l5-5 5 5'/><path d='M7 15l5 5 5-5'/>"
ICON_TREE = "<path d='M3 6h18'/><path d='M7 12h14'/><path d='M11 18h10'/>"


def _tool(ident: str, label: str, icon: str) -> str:
    return (f"<button class='tool' id='{ident}'><svg viewBox='0 0 24 24' aria-hidden='true'>{icon}</svg>"
            f"{escape(label)}</button>")


def _tabs(items: list) -> str:
    """Tab bar under the Collapse/Expand buttons; the page script shows one panel at a time (all show without it)."""
    return "<div class='tabs' role='tablist'>" + "".join(
        f"<button role='tab' data-tab='{ident}'>{escape(label)}</button>" for ident, label in items
    ) + "</div>"


def _panel(ident: str, body: str) -> str:
    return f"<section class='tabpanel' id='{ident}' role='tabpanel'>{body}</section>"


NON_PROJECT_TYPES = ("Incident", "Problem", "Issue", "Change", "Maintenance", "Other")


OPS_TITLE = "Daily Ops operational health and incidents"


def _ops_tickets(tickets, base: str) -> str:
    """Related Jira tickets: keys or {key, url, status}; the status follows the link when known."""
    out = []
    for t in tickets or []:
        link = _ticket_link(t, base)
        status = t.get("status") if isinstance(t, dict) else None
        out.append(f"{link} ({escape(str(status))})" if status else link)
    return "<br>".join(out) or NA


def _non_project(items, base: str) -> str:
    """Daily Ops items not tied to a project (incidents, problems, issues...), newest first."""
    if not items:
        return "<p>No Daily Ops operational updates in this period.</p>"
    counts = ", ".join(
        f"{t}: {n}" for t in NON_PROJECT_TYPES
        if (n := sum(1 for it in items if (it.get("type") or "Other") == t))
    )
    rows = []
    for it in sorted(items, key=lambda i: str(i.get("date") or ""), reverse=True):
        item = f"<b>{_rich(it.get('title'), base)}</b>"
        if it.get("detail"):
            item += f"<br>{_rich(it.get('detail'), base)}"
        src = it.get("source") or {}
        rows.append(
            f"<tr>{_date_td(it.get('date'))}<td>{_t(it.get('type') or 'Other')}</td><td>{item}</td>"
            f"<td>{_rich(it.get('status'), base)}</td><td>{_t(it.get('reported_by'))}</td><td>{_t(it.get('owner'))}</td>"
            f"<td>{_ops_tickets(it.get('tickets'), base)}</td><td>{_link(src.get('label'), src.get('url'))}</td></tr>"
        )
    return (
        f"<p>{len(items)} items from the Daily Ops Standup ({counts}).</p>"
        "<table><tr><th>Date</th><th>Type</th><th>Item</th><th>Status / next step</th><th>Update by</th>"
        "<th>Owner</th><th>Jira tickets</th><th>Source</th></tr>"
        + "".join(rows) + "</table>"
    )


def _top(title: str, body: str, fold: bool = False, ident: str = "") -> str:
    """Top-level report section that the Collapse all / Expand buttons also control.
    fold=True: "Expand Proj+SubItems" closes it (the project view hides the overview and the gap list).
    ident is the anchor the contents rail on the left links to."""
    anchor = f' id="{ident}"' if ident else ""
    return f'<details class="top{" fold" if fold else ""}"{anchor} open><summary class="top"><h2>{escape(title)}</h2></summary>{body}</details>'


def _contents(projects: list, has_gaps: bool) -> str:
    """Sticky contents rail on the left (like the guide): section links, then one link per project with its status dot."""
    def group(text: str) -> str:
        return f"<div class='grp'>{escape(text)}</div>"

    def link(href: str, text: str, dot: str = "") -> str:
        mark = f"<i class='dot {dot}'></i>" if dot else ""
        return f"<a href='#{href}'>{mark}{escape(text)}</a>"

    return (
        "<nav class='toc' aria-label='Contents'>"
        + link("top", "Go to the top")
        + group("Overview") + link("summary", "Summary") + link("glance", "Projects at a glance")
        + group("Project status")
        + "".join(link(_anchor(p.get("name")), str(p.get("name") or NA), _rag(p)[1]) for p in projects)
        + group("More")
        + link("ops", "Daily Ops health and incidents") + link("sprint-charts", "Sprint charts") + link("sprint", "JIRA tickets")
        + (link("gaps", "Data gaps") if has_gaps else "")
        + "</nav>"
    )


def _people(p: dict) -> str:
    return (
        f"Project Manager: <b>{_t(p.get('project_manager'))}</b> &nbsp;|&nbsp; "
        f"Technical Lead: <b>{_t(p.get('technical_lead'))}</b>"
    )


def _project(p: dict, base: str = JIRA_BROWSE, compact: bool = False, sprint_of: dict | None = None,
             today: date | None = None) -> str:
    return (
        f'<details class="card" id="{_anchor(p.get("name"))}" open>'
        f'<summary class="card-h"><div><h3>{_t(p.get("name"))}</h3><div class="meta">{_people(p)}</div></div>'
        f"{_pill(p)}</summary>"
        f"{_sec(1, 'Project updates (summary)', _summary(p, base, today))}"
        f"{_sec(2, 'Jira task updates needed', _jira_updates(p, base, today, compact))}"
        f"{_sec(3, 'Project sources', _project_sources(p, base))}"
        f"{_sec(4, 'Jira tickets for this project (active)', _tickets(p, base, compact, sprint_of, today))}</details>"
    )


EXTRA_CSS = """
.wrap{max-width:1360px}
.layout{display:grid;grid-template-columns:220px minmax(0,1fr);gap:48px;padding-top:32px;padding-bottom:48px}
.layout>main{min-width:0}
.layout>main>h2:first-child{margin-top:0}
nav.toc{position:sticky;top:16px;align-self:start;max-height:calc(100vh - 32px);overflow-y:auto;font-size:14px;display:grid;gap:2px;padding-top:6px}
nav.toc a{text-decoration:none;color:var(--off-black);opacity:.75;padding:3px 0;display:flex;align-items:center;gap:8px}
nav.toc a:hover{opacity:1;background:none;color:var(--forest);text-decoration:underline;text-decoration-color:var(--spearmint)}
nav.toc .grp{margin-top:14px;font-weight:700;color:var(--forest);font-family:'Urbanist',Arial,sans-serif}
nav.toc .grp:first-child{margin-top:0}
nav.toc .dot{flex:none;width:10px;height:10px;border-radius:50%;border:1px solid var(--off-black)}
nav.toc .dot.ok{background:var(--spearmint);border-color:var(--forest)}
nav.toc .dot.risk{background:var(--scout)}
nav.toc .dot.off{background:var(--coral)}
html{scroll-behavior:smooth}
@media (max-width:900px){.layout{grid-template-columns:minmax(0,1fr)}nav.toc{display:none}}
@media print{nav.toc{display:none}.layout{display:block}}
p.tools{margin:20px 0 0}
.tabs{display:flex;flex-wrap:wrap;gap:6px;margin:24px 0 0;padding-top:4px;border-bottom:4px solid var(--forest)}
.tabs button{font:700 17px 'Urbanist',Arial,sans-serif;background:var(--spearmint);color:var(--forest);border:2px solid var(--forest);border-bottom:0;border-radius:10px 10px 0 0;padding:12px 28px;cursor:pointer;box-shadow:0 -1px 3px rgba(0,0,0,.15)}
.tabs button:hover{background:var(--forest);color:var(--spearmint)}
.tabs button.on{background:var(--forest);color:var(--off-white);padding-bottom:14px;margin-bottom:-4px;box-shadow:inset 0 4px 0 var(--spearmint)}
.bars{display:grid;gap:6px;margin:8px 0 4px}
.bar{display:grid;grid-template-columns:minmax(120px,200px) 1fr 32px;align-items:center;gap:10px}
.bl{font-weight:600;text-align:right;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.bt{display:flex;height:20px;background:rgba(1,82,88,.08);border-radius:4px;overflow:hidden}
.seg{display:inline-block;height:100%;background:var(--forest)}.seg.open{background:var(--spearmint)}
.bv{font-weight:700;color:var(--forest)}
.bar.total{border-top:1px solid var(--forest);padding-top:4px}.bar.total .bt{background:none}
.legend{font-size:13px;margin:6px 0}.legend .seg{width:12px;height:12px;vertical-align:-1px;margin-left:8px;border-radius:2px}
.seg.g-done{background:var(--forest)}.seg.g-prog{background:var(--spearmint)}.seg.g-todo{background:var(--scout)}.seg.g-rej{background:var(--coral)}
p.lead{font-size:16px;margin:.4rem 0 .8rem}ol.talk{margin:.4rem 0;padding-left:1.4rem}ol.talk li{margin:.3rem 0}
table.pv td.n,table.pv th.n{text-align:right;font-variant-numeric:tabular-nums}table.pv td.z{opacity:.45}table.pv td.tc{font-weight:700}
table.pv tr.tot td{font-weight:700;border-top:2px solid var(--forest)}
.note{font-size:12px;opacity:.8}
body.tabbed .tabpanel{display:none}body.tabbed .tabpanel.on{display:block}
@media print{body.tabbed .tabpanel{display:block}.tabs{display:none}}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:16px}
.kpi{background:var(--forest);color:var(--off-white);border-radius:12px;padding:18px 20px}
.kpi-v{font:700 36px/1 'Urbanist',Arial,sans-serif;color:var(--spearmint)}
.kpi-l{margin-top:6px;font-weight:600}.kpi-s{font-size:12px;opacity:.8}
.pill{display:inline-block;border-radius:999px;padding:2px 12px;font-size:13px;font-weight:600;white-space:nowrap}
.pill.ok{background:var(--spearmint);color:var(--forest)}
.pill.risk{background:var(--scout);color:var(--off-black)}
.pill.off{background:var(--coral);color:var(--off-black)}
.pill.na{border:1px solid var(--off-black);color:var(--off-black)}
.card{background:var(--off-white);border:1px solid var(--forest);border-radius:12px;padding:20px 24px;margin:20px 0}
.card-h{display:flex;justify-content:space-between;align-items:center;gap:12px;list-style:none;cursor:pointer}
.card-h::-webkit-details-marker,summary.sec::-webkit-details-marker{display:none}
.card-h::before{content:'\\25BE';color:var(--forest);font-size:18px}.card:not([open])>.card-h::before{content:'\\25B8'}
.card-h>div{flex:1}
summary.top{list-style:none;display:flex;align-items:center;gap:8px;cursor:pointer}
summary.top::-webkit-details-marker{display:none}
summary.top::before{content:'\\25BE';color:var(--forest);font-size:18px}details.top:not([open])>summary.top::before{content:'\\25B8'}
.card h3{font-size:22px}.meta{margin:.35rem 0 0;font-size:13px;font-weight:400}
.cols{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:24px}
summary.sec{list-style:none;cursor:pointer;display:flex;align-items:center;gap:8px;margin:1.4rem 0 .4rem;font-size:15px;border-bottom:1px solid var(--forest);padding-bottom:4px}
summary.sec span{background:var(--forest);color:var(--spearmint);border-radius:50%;width:22px;height:22px;display:inline-flex;align-items:center;justify-content:center;font-size:12px}
.lbl{font-weight:600;margin:.6rem 0 .2rem}.refs{font-size:13px}
.res{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 32px}
.rg{min-width:0}.rg .lbl{margin-top:.8rem}
@media(max-width:640px){.res{grid-template-columns:minmax(0,1fr)}}
table.tix tr.done td{opacity:.6}
tr.overdue td{background:color-mix(in srgb,var(--coral) 22%,transparent)}
svg.bd{display:block;width:100%;max-width:680px;height:auto;margin:.4rem 0}
.bd-grid{stroke:var(--off-black);stroke-opacity:.18;stroke-width:1}
.bd-ideal{fill:none;stroke:var(--off-black);stroke-width:1.6;stroke-dasharray:6 4}
.bd-actual{fill:none;stroke:var(--forest);stroke-width:2.6;stroke-linejoin:round}
.bd-dot{fill:var(--forest)}
.bd-t{font-size:11px;fill:var(--off-black)}
td.od{font-weight:600}.odn{display:inline-block;margin-left:6px;padding:0 8px;border-radius:999px;background:var(--coral);color:var(--off-black);font-size:12px;font-weight:600;white-space:nowrap}
ul{margin:.25rem 0;padding-left:1.2rem}
details{margin:.5rem 0}summary{cursor:pointer;color:var(--forest);font-weight:600}
@media print{header.top{-webkit-print-color-adjust:exact;print-color-adjust:exact}}
"""


REPORT_TZ = "America/New_York"


def _local(value):
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    tz = ZoneInfo(REPORT_TZ)
    return dt.replace(tzinfo=tz) if dt.tzinfo is None else dt.astimezone(tz)


def period_text(window) -> str:
    """'period from yyyy/mm/dd till yyyy/mm/dd hh:mm' (America/New_York, 24h) for the email and Confluence lead line; '' when the window is unknown."""
    try:
        start, end = _local(window["from"]), _local(window["to"])
    except (TypeError, KeyError):
        return ""
    if not start or not end:
        return ""
    return f"period from {start:%Y/%m/%d} till {end:%Y/%m/%d %H:%M}"


def _range(window) -> str:
    """'Analysis period: yyyy.mm.dd - yyyy.mm.dd hh:mm EDT'; the zone label is EST or EDT as in force."""
    try:
        start, end = _local(window["from"]), _local(window["to"])
    except (TypeError, KeyError):
        start = end = None
    if not start or not end:
        return f"Analysis period: {NA}"
    return f"Analysis period: {start:%Y.%m.%d} - {end:%Y.%m.%d %H:%M} {end.tzname()}"


def _stamp(value) -> str:
    """'yyyy.mm.dd hh:mm EDT' (America/New_York, 24h) for a timestamp."""
    dt = _local(value)
    return f"{dt:%Y.%m.%d %H:%M} {dt.tzname()}" if dt else NA


LINK_ATTRS = ' target="_blank" rel="noopener"'


def _shrink(html: str, base: str) -> str:
    """Compact build: drop repeated link attributes and Jira hrefs; the page script restores them on load."""
    pattern = (
        r'<a href="' + re.escape(escape(base, quote=True)) + r'([A-Z][A-Z0-9]+-\d+)"'
        + re.escape(LINK_ATTRS) + r'>\1</a>'
    )
    html = re.sub(pattern, r'<a class="j">\1</a>', html)
    # an apostrophe needs no escaping in text or inside double-quoted attributes; the entity form is easy to
    # "correct" when the file is pasted into the upload call
    html = html.replace(LINK_ATTRS, "").replace("&#x27;", "'")
    # plain-ASCII look-alikes for characters that get altered in transit (no-break space, en dash)
    html = html.replace("&nbsp;", " ").replace("–", "-").replace("·", "&middot;")
    return _unentity(html)


def _unentity(html: str) -> str:
    """Write & and " as plain characters (text) and & (inside tags) instead of entities, so the file survives
    being pasted into the upload call unchanged. Kept only when the parsed text is identical."""
    parts = re.split(r"(<[^>]*>)", html)
    out = []
    for part in parts:
        if part.startswith("<") and part.endswith(">"):
            out.append(part.replace("&amp;", "&"))
        else:
            out.append(part.replace("&amp;", "&").replace("&quot;", '"'))
    plain = "".join(out)
    return plain if unescape(plain) == unescape(html) else html


def render(data: dict, title: str, compact: bool = False) -> str:
    html = _render(data, title, compact)
    return _shrink(html, str(data.get("jira_base_url") or JIRA_BROWSE)) if compact else html


def _render(data: dict, title: str, compact: bool) -> str:
    base = str(data.get("jira_base_url") or JIRA_BROWSE)
    projects = data.get("projects", [])
    roster = orgteams.load(data)
    gaps = list(data.get("gaps", []))
    if (data.get("sprint") or {}).get("tickets") and not roster["live"]:
        gaps.append(f"Ardoq: team roster is the static snapshot dated {roster.get('as_of') or NA}; "
                    "Ardoq was not connected for this run (sign in with /mcp to refresh it).")
    non_project = data.get("non_project") or []
    attention = sum(1 for p in projects if _rag(p)[1] in ("risk", "off"))
    jira_todo = sum(
        len((p.get("jira_updates") or {}).get("change") or []) + len((p.get("jira_updates") or {}).get("create") or [])
        for p in projects
    )
    sprint = data.get("sprint") or {}
    tickets = sprint.get("tickets", [])
    past = [s for s in data.get("past_sprints") or [data.get("past_sprint")] if s]
    sprint_of = {str(t.get("key")): s.get("name") for s in past for t in s.get("tickets") or [] if s.get("name")}
    sprint_of.update({str(t.get("key")): sprint.get("name") for t in tickets if sprint.get("name")})  # current wins
    done = sum(1 for t in tickets if _is_done(t))
    kpis = (
        _card("Projects reported", len(projects))
        + _card("Need attention", attention, "at risk or off track")
        + _card("Jira updates needed", jira_todo, "change or create")
        + _card("Sprint tickets done", f"{done}/{len(tickets)}", escape(str(sprint.get("name") or "")))
        + _card("Daily Ops items", len(non_project), "health, incidents, problems, issues")
        + _card("Data gaps", len(gaps), "see end of report")
    )
    glance = "".join(
        f'<tr><td><a href="#{_anchor(p.get("name"))}">{_t(p.get("name"))}</a></td><td>{_pill(p)}</td>'
        f'<td>{_rich(p.get("progress"), base)}</td><td>{_rich(p.get("timeline"), base)}</td>'
        f'<td>{_rich((p.get("risks") or [None])[0], base)}</td></tr>'
        for p in projects
    )
    gap_html = (
        _top("Data gaps", f"<p>{len(gaps)} gaps in this run</p>" + _ul([f"<li>{_rich(g, base)}</li>" for g in gaps]),
             fold=True, ident="gaps")
        if gaps else ""
    )
    return (
        brand.head(title, EXTRA_CSS, fonts=not compact)
        + "<body id='top'>"
        + brand.banner("I&O PROJECT STATUS REPORT", f"Generated: {_stamp(data.get('generated_at'))}",
                       _range(data.get("window")), compact=compact, note_html=brand.header_links(),
                       subtitle_last=True, dev=brand.is_dev(title))
        + "<div class='wrap layout'>"
        + _contents(projects, bool(gaps))
        + "<main>"
        f"<h2 id='summary'>Summary</h2><div class='kpis'>{kpis}</div>"
        "<p class='tools'>"
        + _tool("collapse-all", "Collapse all", ICON_COLLAPSE)
        + _tool("expand-all", "Expand all", ICON_EXPAND)
        + _tool("expand-projects", "Expand Proj+SubItems", ICON_TREE)
        + "</p>"
        + _tabs([("tab-projects", "Projects"), ("tab-ops", "Operations"), ("tab-sprint", "Sprint management")]
                + ([("tab-gaps", "Data gaps")] if gaps else []))
        + _panel("tab-projects",
                 _top("Projects at a glance",
                      "<table><tr><th>Project</th><th>Status</th><th>Progress</th><th>Timeline</th><th>Top risk</th></tr>"
                      f"{glance}</table>", fold=True, ident="glance")
                 + "<h2>Project status</h2>"
                 f"{''.join(_project(p, base, compact, sprint_of, _ref_date(data)) for p in projects)}")
        + _panel("tab-ops", _top(OPS_TITLE, _non_project(non_project, base), fold=True, ident="ops"))
        + _panel("tab-sprint", _sprint_management(sprint, past, roster, data.get("window"), base, _ref_date(data)))
        + (_panel("tab-gaps", gap_html) if gaps else "")
        + brand.footer()
        + "</main></div>" + brand.foot(base)
    )


def build(data_path: Path, compact: bool = False) -> Path:
    data = json.loads(data_path.read_text(encoding="utf-8"))
    run_id = data_path.parent.name
    out = spend._out_path(data_path.parent, f"{run_id}.html", compact)
    out.write_bytes(render(data, run_id, compact).encode("utf-8"))  # LF endings: bytes match what is uploaded
    return out
