import re
import json
import tempfile
from pathlib import Path

from ioassistant import orgteams, report, spend

DATA = {
    "generated_at": "2026-10-16T09:00:00",
    "sprint": {
        "name": "Sprint 1", "start": "2026-10-12", "end": "2026-10-16",
        "tickets": [{"key": "IOSP-1", "url": "https://projects.example/IOSP-1", "name": "Patch the sprint server", "status": "Open"}],
    },
    "projects": [{"name": "Proj <A>", "links": {"jira": [{"label": "x", "url": "javascript:alert(1)"}]}}],
}


def test_report_renders_and_escapes(tmp_path):
    run = tmp_path / "IOProjectAssistantReport_20261016_0900"
    run.mkdir()
    (run / "data.json").write_text(json.dumps(DATA), encoding="utf-8")
    html = report.build(run / "data.json").read_text(encoding="utf-8")
    assert 'href="https://projects.example/IOSP-1"' in html
    assert "(5 days)" in html
    assert "Summary</th>" in html and "Patch the sprint server" in html
    assert "Proj &lt;A&gt;" in html
    assert 'href="javascript' not in html
    assert "Not rated" in html
    assert "@font-face" in html and "data:image/png;base64" in html
    assert "#FFFFFF" not in html.upper() and "#000000" not in html


def test_report_status_pill(tmp_path):
    data = {"projects": [{"name": "P", "status": "At risk", "risks": ["slip"]}]}
    run = tmp_path / "R_1"
    run.mkdir()
    (run / "data.json").write_text(json.dumps(data), encoding="utf-8")
    html = report.build(run / "data.json").read_text(encoding="utf-8")
    assert 'class="pill risk">At risk' in html


def test_spend_cost_none_without_price():
    row = {"agent": "a", "model": "m", "input_tokens": 1000, "output_tokens": 1000, "seconds": 1.0}
    assert spend.cost(row, {}) is None
    assert spend.cost(row, {"m": {"input": 1.0, "output": 2.0}}) == 0.003


def test_per_project_view(tmp_path):
    data = {"projects": [{
        "name": "Rubrik",
        "summary": [{"text": "RAC backup slipped", "tickets": ["IOSP-1012"]}],
        "jira_updates": {
            "change": [{"key": "IOSP-1012", "type": "dates", "detail": "Move start to 10/18",
                        "reason": "Agreed in the SyncUp"}],
            "create": [{"name": "Add backup VLAN IPs", "description": "d", "reason": "No ticket for the new VLAN", "start": "2026-10-17",
                        "end": "2026-10-18", "owner": "Earle"}],
        },
        "links": {"teams": [{"label": "Chat", "url": "https://teams.example/c"}]},
        "tickets": [
            {"key": "IOSP-1", "name": "Done one", "status": "Done"},
            {"key": "IOSP-2", "name": "Active two", "status": "To Do", "related": ["RM-5"]},
            {"key": "IOSP-471", "name": "Epic", "status": "In Progress", "epic": True},
        ],
    }]}
    run = tmp_path / "R_2"
    run.mkdir()
    (run / "data.json").write_text(json.dumps(data), encoding="utf-8")
    html = report.build(run / "data.json").read_text(encoding="utf-8")
    assert 'href="https://sectigo.atlassian.net/browse/IOSP-1012"' in html  # summary ref
    assert 'href="https://sectigo.atlassian.net/browse/RM-5"' in html  # related ticket
    assert html.index("IOSP-471</a>") < html.index("IOSP-2</a>")  # epic first
    assert "Jira tickets for this project (active)" in html
    assert "Done one" not in html and "1 closed, done or rejected ticket is not listed." in html  # only active tickets are listed
    assert "Add backup VLAN IPs" in html and "Move start to 10/18" in html
    assert html.index("What to do</th>") < html.index("Reason/Comment</th>") and "Agreed in the SyncUp" in html
    assert html.index("Description</th>") < html.index("Reason/Comment</th>", html.index("Description</th>")) and "No ticket for the new VLAN" in html
    assert "AI AGENT FACTORY:" in html and "User-Guide</a>" in html and "sk=sheeUB2-jY3qJTuYhUBMTQ" in html and "Version: " in html and "github.com/ig-kul-sec/ioproject-assistant" in html


def test_compact_lists_every_active_ticket_by_default(tmp_path):
    tickets = [{"key": f"IOSP-{i}", "name": f"Active {i}", "status": "In Progress"} for i in range(1, 31)]
    tickets += [{"key": f"IOSP-{i}", "name": f"Closed {i}", "status": "Done"} for i in range(101, 106)]
    run = tmp_path / "R_4"
    run.mkdir()
    (run / "data.json").write_text(json.dumps({"projects": [{"name": "Big", "tickets": tickets}]}), encoding="utf-8")
    small = report.build(run / "data.json", compact=True).read_text(encoding="utf-8")
    assert report.COMPACT_TICKET_CAP is None
    assert "Active 30" in small and "Closed 101" not in small and "left out of this copy" not in small
    assert "5 closed, done or rejected tickets are not listed." in small


def test_compact_trims_closed_and_caps_active_tickets(tmp_path, monkeypatch):
    monkeypatch.setattr(report, "COMPACT_TICKET_CAP", 20)
    tickets = [{"key": f"IOSP-{i}", "name": f"Active {i}", "status": "In Progress"} for i in range(1, 31)]
    tickets += [{"key": f"IOSP-{i}", "name": f"Closed {i}", "status": "Done"} for i in range(101, 106)]
    run = tmp_path / "R_3"
    run.mkdir()
    (run / "data.json").write_text(json.dumps({"projects": [{"name": "Big", "tickets": tickets}]}), encoding="utf-8")
    full = report.build(run / "data.json").read_text(encoding="utf-8")
    small = report.build(run / "data.json", compact=True).read_text(encoding="utf-8")
    assert "Closed 101" not in full and "Active 30" in full and "5 closed, done or rejected tickets are not listed." in full
    assert "left out of this copy" not in full  # the full report lists every active ticket
    assert "Closed 101" not in small and "Active 30" not in small
    assert f"Active {report.COMPACT_TICKET_CAP}<" in small and "5 closed, done or rejected tickets are not listed." in small
    assert "10 more active tickets are left out of this copy" in small


def test_overdue_tickets_are_highlighted_and_listed_under_jira_updates(tmp_path):
    tickets = [
        {"key": "IOSP-10", "name": "Late one", "status": "In Progress", "assignee": "Pat", "end": "2026-10-20"},
        {"key": "IOSP-11", "name": "Very late", "status": "To Do", "end": "2026-10-01"},
        {"key": "IOSP-12", "name": "On time", "status": "To Do", "end": "2026-10-29"},  # due on the report day: not overdue
        {"key": "IOSP-13", "name": "Later", "status": "To Do", "end": "2026-11-15"},
        {"key": "IOSP-14", "name": "Finished late", "status": "Done", "end": "2026-09-01"},
        {"key": "IOSP-15", "name": "No date", "status": "To Do"},
    ]
    data = {"window": {"from": "2026-10-27T00:00:00-04:00", "to": "2026-10-29T11:44:21-04:00"},
            "projects": [{"name": "P", "tickets": tickets, "jira_updates": {"change": [
                {"key": "IOSP-10", "type": "dates", "detail": "move end date", "reason": "slipped"}], "create": []}}]}
    html = _render_data(tmp_path, data)
    assert html.count('<tr class="active overdue">') == 2  # IOSP-10 and IOSP-11 in the ticket table
    assert 'overdue 9 d' in html and 'overdue 28 d' in html and "overdue 0 d" not in html
    assert html.count('<tr class="overdue">') == 2  # the same two under "Jira task updates needed"
    assert "Tickets past their due date" in html
    assert html.index("IOSP-11</a>", html.index("Tickets past their due date")) < html.index("IOSP-10</a>", html.index("Tickets past their due date"))  # most overdue first
    assert "Finished late" not in html and "<th>Due</th>" in html


def _next_table(html):
    """The "What's next" table of the first project that has one, as (header cells, [row cells]) with the row tag kept."""
    block = html[html.index(">What's next<"):]
    block = block[:block.index("</table>")]
    rows = re.findall(r"<tr([^>]*)>(.*?)</tr>", block, re.S)
    head = re.findall(r"<th[^>]*>(.*?)</th>", rows[0][1], re.S)
    return head, [(attrs, re.findall(r"<td[^>]*>(.*?)</td>", body, re.S)) for attrs, body in rows[1:]]


def test_summary_has_risks_above_whats_next_table(tmp_path):
    data = {"window": {"to": "2026-11-16T10:00:00-05:00"}, "projects": [
        {"name": "WithNext", "summary": [{"text": "Did a thing"}], "risks": ["Might slip"],
         "action_items": [{"text": "Order <disks> for IOSP-7", "owner": "Pat", "due": "2026-11-12"},
                          {"text": "Plain next step"}, {"text": "  "}, "String item"]},
        {"name": "NoNext", "summary": [{"text": "Quiet"}], "risks": ["Other risk"]},
    ]}
    html = _render_data(tmp_path, data)
    start = html.index("Project updates (summary)")  # one summary section per project card, in project order
    mid = html.index("Project updates (summary)", start + 1)
    first = html[start:mid]
    assert first.index("Did a thing") < first.index(">Risks<") < first.index("Might slip") < first.index(">What's next<") < first.index("Order &lt;disks&gt;")
    assert "Plain next step" in first and "String item" in first and "Order <disks>" not in html
    assert first.count("<li>") == 1 + 1  # summary bullet, one risk: the action items are table rows
    head, rows = _next_table(first)
    assert head == ["Due date", "Action", "Responsible", "Jira ticket"] and len(rows) == 3  # the blank item is dropped
    assert "<th data-dir='asc'>Due date</th><th>Action</th><th>Responsible</th><th>Jira ticket</th>" in first
    assert rows[0][1][2] == "Pat" and rows[1][1][2] == "n/a"  # Responsible follows Action; no owner: n/a
    rest = html[mid:html.index("Project sources</summary>", mid)]
    assert rest.count(">What's next<") == 0 and ">Risks<" in rest  # no action items: the group is left out


def test_whats_next_highlights_items_due_before_the_report_day(tmp_path):
    data = {"window": {"to": "2026-11-16T10:00:00-05:00"}, "projects": [{"name": "P", "summary": [{"text": "x"}], "action_items": [
        {"text": "Late by three", "owner": "Jaime", "due": "2026-11-13"},
        {"text": "Due on the report day", "due": "2026-11-16"},
        {"text": "Later", "due": "2026-11-20"},
        {"text": "No date"},
        {"text": "Not a date", "due": "next week"},
    ]}]}
    html = _render_data(tmp_path, data)
    head, rows = _next_table(html)
    assert [attrs for attrs, _ in rows] == [' class="overdue"', "", "", "", ""]  # only the first is late
    assert rows[0][1][1] == "Late by three"
    assert '<td class="od" data-s="2026-11-13">11/13 <span class="odn">overdue 3 d</span></td>' in html  # the pill of overdue tickets
    assert all("overdue" not in cells[0] for _, cells in rows[1:])  # due on the report day, later, undated: not overdue


def test_whats_next_jira_keys_get_their_own_column(tmp_path):
    data = {"projects": [{"name": "P", "summary": [{"text": "x"}], "action_items": [
        {"text": "Review the tasks (COR-12185 and COR-12195)", "due": "2026-11-20"},
        {"text": "Finish the upload (COR-12192)", "due": "2026-11-21"},
        {"text": "Provision the VM (COR-12685); Raymond said he would work on it", "due": "2026-11-22"},
        {"text": "Order the parts (IOSP-1004/1005)", "due": "2026-11-23"},
        {"text": "Order disks for IOSP-7", "due": "2026-11-24"},
        {"text": "No ticket here (MicroAge PM)", "due": "2026-11-25"},
    ]}]}
    _, rows = _next_table(_render_data(tmp_path, data))
    action = [cells[1] for _, cells in rows]
    ticket = [cells[3] for _, cells in rows]
    browse = "https://sectigo.atlassian.net/browse/"
    assert action[0] == "Review the tasks" and ticket[0].count("<a ") == 2
    assert f'href="{browse}COR-12185"' in ticket[0] and f'href="{browse}COR-12195"' in ticket[0]
    assert action[1] == "Finish the upload" and f'href="{browse}COR-12192"' in ticket[1]
    assert action[2] == "Provision the VM; Raymond said he would work on it" and f'href="{browse}COR-12685"' in ticket[2]
    assert action[3] == "Order the parts" and f'href="{browse}IOSP-1004"' in ticket[3] and f'href="{browse}IOSP-1005"' in ticket[3]
    assert "(" not in "".join(action[:4])  # the key-only parentheses are gone from the text
    assert f'href="{browse}IOSP-7"' in action[4] and f'href="{browse}IOSP-7"' in ticket[4]  # a key inside a sentence stays and is listed
    assert action[5] == "No ticket here (MicroAge PM)" and ticket[5] == "n/a"


def test_whats_next_is_sorted_by_due_date_undated_last(tmp_path):
    data = {"window": {"from": "2026-11-09T00:00:00-05:00", "to": "2026-11-12T10:00:00-05:00"},
            "projects": [{"name": "P", "summary": [{"text": "Did a thing"}], "action_items": [
                {"text": "Provide MicroAge the app inventory", "owner": "Jaime Larsen", "due": "2026-11-24"},
                {"text": "No date first"},
                {"text": "Test new firewall to Arista connectivity", "owner": "Mike Marshall", "due": "2026-11-19T17:00:00-05:00"},
                {"text": "Slash date", "due": "11/16"},
                "String item",
                {"text": "Forward the project timeline", "owner": "Jaime Larsen", "due": "2026-11-13"},
                {"text": "Same day, listed second", "due": "2026-11-13"},
                {"text": "Not a date", "due": "next week"},
                {"text": "Next year", "due": "01-05"},
            ]}]}
    html = _render_data(tmp_path, data)
    block = html[html.index(">What's next<"):]
    order = ["Forward the project timeline", "Same day, listed second", "Slash date", "Test new firewall",
             "Provide MicroAge", "Next year", "No date first", "String item", "Not a date"]
    positions = [block.index(text) for text in order]
    assert positions == sorted(positions)
    due = [cells[0] for _, cells in _next_table(html)[1]]
    assert due[0] == "11/13" and due[-3:] == ["n/a", "n/a", "next week"]  # the report is on 11/12, so nothing is overdue here
    assert '<td data-s="2026-11-19">11/19</td>' in block and '<td data-s="2027-01-05">01/05</td>' in block
    # 01-05 with the report on 2026-11-12 is more than 180 days past this year, so it is next January: after the November items


def test_project_sources_merged_and_report_sources_removed(tmp_path):
    data = {"projects": [{
        "name": "P",
        "links": {"teams": [{"label": "Chat", "url": "https://teams.example/c"}],
                  "sharepoint": [{"label": "Folder", "url": "https://sp.example/f"}],
                  "confluence": [{"label": "Page", "url": "https://wiki.example/p"}]},
        "tickets": [{"key": "IOSP-5", "name": "The epic", "status": "In Progress", "epic": True}],
    }]}
    html = _render_data(tmp_path, data)
    for gone in ("Project meeting chats", "Project SharePoint folder", "Project Confluence page", "Report sources", "Sources used"):
        assert gone not in html
    assert "Project sources</summary>" in html
    block = html[html.index("Project sources</summary>"):html.index("Jira tickets for this project (active)")]
    assert block.index("Jira epic") < block.index(">SharePoint<") < block.index(">Confluence<") < block.index(">Project chats<")
    assert "<div class='res'>" in block and block.count("<div class='rg'>") == 4  # two-column grid, four groups
    assert ".res{display:grid;grid-template-columns:repeat(2" in html
    assert 'href="https://sectigo.atlassian.net/browse/IOSP-5"' in block and "The epic" in block
    assert "<span>3</span> Project sources" in html and "<span>4</span> Jira tickets for this project (active)" in html


def test_project_sources_lists_outlook_status_emails_only_when_used(tmp_path):
    email = {"label": "NETWORK 2.0 - Project status (2026/11/13) email", "url": "https://outlook.example/m1"}
    data = {"projects": [{"name": "With", "links": {"email": [email]}}, {"name": "Without", "links": {}}]}
    html = _render_data(tmp_path, data)
    with_card, without_card = (c[:c.index("Jira tickets for this project (active)")] for c in html.split("Project sources</summary>")[1:3])
    assert ">Outlook status emails<" in with_card
    assert 'href="https://outlook.example/m1"' in with_card and "NETWORK 2.0 - Project status (2026/11/13) email" in with_card
    assert "Outlook status emails" not in without_card


def test_tickets_default_to_sprint_ascending(tmp_path):
    tickets = [
        {"key": "IOSP-1", "name": "No sprint", "status": "To Do"},
        {"key": "IOSP-2", "name": "In 26.44", "status": "To Do", "sprint": "I&O 26.44"},
        {"key": "IOSP-3", "name": "In 26.9", "status": "To Do", "sprint": "I&O 26.9"},
        {"key": "IOSP-4", "name": "Epic in 26.44", "status": "To Do", "sprint": "I&O 26.44", "epic": True},
    ]
    html = _render_data(tmp_path, {"projects": [{"name": "P", "tickets": tickets}]})
    table = html[html.index("<table class='tix'>"):]
    order = [table.index(x) for x in ("In 26.9", "Epic in 26.44", "In 26.44", "No sprint")]
    assert order == sorted(order)  # 26.9 < 26.44 by number; epic first inside a sprint; no sprint last
    assert "<th data-dir='asc'>Sprint</th>" in html  # the header shows the default order


def test_no_overdue_means_no_extra_jira_updates(tmp_path):
    data = {"window": {"to": "2026-10-29T11:44:21-04:00"},
            "projects": [{"name": "P", "tickets": [{"key": "IOSP-1", "name": "Fine", "status": "To Do", "end": "2026-12-01"}]}]}
    html = _render_data(tmp_path, data)
    assert "No Jira updates identified." in html and "Tickets past their due date" not in html
    assert 'class="active overdue"' not in html and 'class="od"' not in html


def _render_data(tmp_path, data):
    run = Path(tempfile.mkdtemp(dir=tmp_path)) / "R_4"
    run.mkdir()
    (run / "data.json").write_text(json.dumps(data), encoding="utf-8")
    return report.build(run / "data.json").read_text(encoding="utf-8")


def test_shorthand_ticket_lists_are_linked(tmp_path):
    data = {"projects": [{"name": "P", "summary": [{"text": "Status email: IOSP-1004/1005 moved; also RM-1658, 1661 and COR-5, 12 hosts"}]}]}
    html = _render_data(tmp_path, data)
    assert 'IOSP-1004</a>/<a href="https://sectigo.atlassian.net/browse/IOSP-1005"' in html
    assert 'RM-1658</a>, <a href="https://sectigo.atlassian.net/browse/RM-1661"' in html
    assert "COR-5</a>, 12 hosts" in html  # different digit count: left as plain text


def test_project_tickets_show_sprint(tmp_path):
    data = {"sprint": {"name": "I&O 26.43", "tickets": [{"key": "IOSP-7", "name": "a", "status": "Open"}]},
            "projects": [{"name": "P", "tickets": [
                {"key": "IOSP-7", "name": "In sprint", "status": "Open"},
                {"key": "IOSP-8", "name": "Elsewhere", "status": "Open", "sprint": "I&O 26.42"},
                {"key": "IOSP-9", "name": "None", "status": "Open"}]}]}
    html = _render_data(tmp_path, data)
    assert "Sprint</th>" in html and "I&amp;O 26.43</td>" in html and "I&amp;O 26.42</td>" in html


def test_sprint_status_subsections(tmp_path):
    cur = {"name": "I&O 26.43", "start": "2026-10-19", "end": "2026-10-23", "tickets": [{"key": "IOSP-1", "status": "Open"}]}
    past = {"name": "I&O 26.42", "start": "2026-10-12", "end": "2026-10-16", "tickets": [{"key": "IOSP-2", "status": "Open"}]}
    both = _render_data(tmp_path, {"sprint": cur, "past_sprint": past})
    assert both.index("Past sprint I&amp;O 26.42 (not closed yet)</summary>") < both.index("Current sprint I&amp;O 26.43</summary>")
    assert both.count('<details class="sub" open><summary class="sec"><span>1</span> Past sprint') == 1
    assert "I&amp;O 26.42</b>" in both and "I&amp;O 26.43</b>" in both
    older = {"name": "I&O 26.41", "start": "2026-10-05", "end": "2026-10-09", "tickets": [{"key": "IOSP-3", "status": "Open"}]}
    many = _render_data(tmp_path, {"sprint": cur, "past_sprints": [older, past]})
    assert many.index("Past sprint I&amp;O 26.41") < many.index("Past sprint I&amp;O 26.42") < many.index("Current sprint I&amp;O 26.43</summary>")
    assert "<span>3</span> Current sprint" in many
    only = _render_data(tmp_path, {"sprint": cur})
    assert "Past sprint" not in only and "<span>1</span> Current sprint" in only


def test_sprint_tickets_table_has_the_project_columns_and_flags_overdue(tmp_path):
    sprint = {"name": "I&O 26.45", "start": "2026-11-02", "end": "2026-11-06", "tickets": [
        {"key": "IOSP-1", "url": "https://sectigo.atlassian.net/browse/IOSP-1", "name": "Late one", "status": "In Progress",
         "assignee": "Pat", "due": "2026-11-01", "start": "2026-10-26", "priority": "High", "parent": "IOSP-7",
         "parent_name": "The epic", "sprints": 2, "updated": "2026-11-02T08:00:00.000-0500",
         "related": [{"key": "COR-5", "url": "https://sectigo.atlassian.net/browse/COR-5"}]},
        {"key": "IOSP-2", "name": "On time", "status": "To Do", "due": "2026-11-20"},
        {"key": "IOSP-3", "name": "Finished late", "status": "Done", "due": "2026-10-20"},
        {"key": "IOSP-4", "name": "Dropped", "status": "Rejected", "due": "2026-10-20"},
        {"key": "IOSP-5", "name": "In QA", "status": "QA", "due": "2026-10-20"}]}
    html = _render_data(tmp_path, {"window": {"to": "2026-11-03T10:00:00-05:00"}, "sprint": sprint})
    table = html[html.index("All 5 sprint tickets"):]
    table = table[:table.index("</table>")]
    assert ("<th>Key</th><th>Summary</th><th>Status</th><th>Priority</th><th>Epic</th><th>Assignee</th>"
            "<th>Due date</th><th>Sprints</th><th>Updated</th><th>Related tickets</th>") in table
    assert table.count('<tr class="overdue">') == 1  # the open ticket past its date; Done, QA and Rejected are on-track
    late = table[table.index('<tr class="overdue">'):]
    late = late[:late.index("</tr>")]
    assert all(x in late for x in ("IOSP-1", "overdue 2 d", "COR-5", "Pat", "High", "IOSP-7", "The epic", "<td>2</td>", "11/02"))


def test_spend_total_row_sums_tokens_seconds_cost():
    rows = [{"agent": "a", "model": "claude-sonnet-5-6", "input_tokens": 1000, "output_tokens": 0, "seconds": 10.5},
            {"agent": "b", "model": "claude-opus-5-6", "input_tokens": 2000, "output_tokens": 0, "seconds": 4.5}]
    html = spend.render(rows, spend.load_pricing(), "R")
    assert "<tfoot><tr class='total'><td><b>Total</b></td><td></td><td><b>3,000</b></td><td><b>15.0</b></td><td><b>0.01$</b></td>" in html


def test_analysis_period_and_generated_format():
    out = report._range({"from": "2026-10-12T00:00:00-04:00", "to": "2026-10-17T19:07:00Z"})
    assert out == "Analysis period: 2026.10.12 - 2026.10.17 15:07 EDT"
    assert report._range(None) == "Analysis period: n/a"
    assert report._stamp("2026-10-17T11:16:29-04:00") == "2026.10.17 11:16 EDT"


def test_text_dates_and_ticket_links():
    out = report._rich("RM-1553 (due 09-11) and COR-11600 (due 2026-08-29) overdue; UTF-8 stays")
    assert "(due 09/11)" in out and "(due 08/29)" in out
    assert 'href="https://sectigo.atlassian.net/browse/RM-1553"' in out
    assert 'href="https://sectigo.atlassian.net/browse/COR-11600"' in out
    assert "UTF-8" in out and "browse/UTF" not in out


def test_report_features(tmp_path):
    data = {
        "generated_at": "2026-10-17T11:16:29-04:00",
        "projects": [{
            "name": "Rubrik", "project_manager": "Pat", "technical_lead": "Lee",
            "tickets": [{"key": "IOSP-9", "name": "RAC backup start", "status": "Open", "end": "2026-09-11"}],
            "jira_updates": {"change": [{"key": "IOSP-9", "type": "dates", "detail": "move to 2026-10-18"}]},
        }],
    }
    run = tmp_path / "R_3"
    run.mkdir()
    (run / "data.json").write_text(json.dumps(data), encoding="utf-8")
    html = report.build(run / "data.json").read_text(encoding="utf-8")
    assert "<th>Ticket name</th>" in html and html.count("RAC backup start") >= 2  # name looked up from tickets
    assert 'data-s="2026-09-11">09/11 <span class="odn">overdue 36 d</span></td>' in html  # 2026-10-17 report day, due 09/11
    assert "Project Manager: <b>Pat</b>" in html and "Technical Lead: <b>Lee</b>" in html
    assert "Generated: 2026.10.17 11:16 EDT" in html
    assert "id='expand-projects'" in html and html.count("<svg viewBox='0 0 24 24'") == 3 and "Expand Proj+SubItems" in html
    assert html.index("class='kpis'") < html.index("id='collapse-all'") < html.index("<h2>Projects at a glance")
    head = html[html.index("<header"):html.index("</header>")]
    assert "Sectigo&copy;" not in head  # both lines are at the end
    assert html.rindex("IO Project Assistant</b>") > html.rindex("JIRA tickets")
    assert html.rindex("Sectigo&copy; 2026") > html.rindex("Version: ") and html.count("<footer>") == 1
    assert "class='about'" not in html  # same plain footer as the spending report
    assert '<details class="top fold" id="glance" open><summary class="top"><h2>Projects at a glance</h2>' in html
    assert '<details class="top" id="sprint" open><summary class="top"><h2>JIRA tickets</h2>' in html
    assert "id='collapse-all'" in html and '<details class="card"' in html and "th.sortable" in html
    assert "I&amp;O PROJECT STATUS REPORT" in html
    assert "SharePoint Report Archive Link</a>" in html and "Confluence Parent Page</a>" in html
    assert "wiki/spaces/CO/pages/110166017/PMO+AI+Agent+Factory+IO+Project+Assistant" in html
    assert "AI AGENT FACTORY</a>" in html and html.index("AI AGENT FACTORY</a>") < html.index("SharePoint Report Archive Link") and "JIRA ScrumBoard</a>" in html and html.count("boards/318/backlog") == 2
    assert "JIRA ScrumBoard Link</a>" in html and html.index("JIRA ScrumBoard Link</a>") < html.index("<h2>Sprint charts</h2>") < html.index("<h2>JIRA tickets</h2>")
    head = html[html.index("<header"):html.index("</header>")]
    assert head.index("Analysis period") < head.index("SharePoint Report Archive") < head.index("Generated:")
    assert "2026-09-11T" not in html


def test_compact_build_is_ascii_safe_for_upload():
    data = {"projects": [{"name": "P", "summary": [{"text": "a · b – c"}]}]}
    small = report.render(data, "R", compact=True)
    assert "·" not in small and "–" not in small and "&middot;" in small


def test_contents_rail_links_sections_and_projects():
    data = {"gaps": ["Jira: token expired"], "projects": [{"name": "Rubrik"}, {"name": "Oracle RAC"}]}
    html = report.render(data, "R")
    nav = html[html.index("<nav class='toc'"):html.index("</nav>")]
    assert html.index("<nav class='toc'") < html.index("<main>") and "class='wrap layout'" in html
    for target in ("summary", "glance", "ops", "sprint-charts", "sprint", "gaps"):
        assert f"href='#{target}'" in nav and (f"id='{target}'" in html or f'id="{target}"' in html)
    assert nav.count("class='dot ") == 2 and "Rubrik</a>" in nav and "Oracle RAC</a>" in nav
    assert "href='#gaps'" not in report.render({"projects": []}, "R")
    assert nav.index("href='#top'") < nav.index("href='#summary'") and "Go to the top</a>" in nav
    assert "id='top'" in html


def test_dev_run_gets_red_dev_prefix_in_both_banners():
    dev = report.render({"projects": []}, "DEV_IOProjectAssistantReport_20261023_1400")
    assert "<h1><span style='color:#ff3b30'>DEV:</span> I&amp;O PROJECT STATUS REPORT</h1>" in dev
    prod = report.render({"projects": []}, "IOProjectAssistantReport_20261023_1400")
    assert "DEV:" not in prod
    row = [{"agent": "a", "model": "m", "input_tokens": 1, "output_tokens": 1, "seconds": 1.0}]
    assert "DEV:</span>" in spend.render(row, {}, "DEV_IOProjectAssistantReport_20261023_1400")
    assert "DEV:" not in spend.render(row, {}, "IOProjectAssistantReport_20261023_1400")


def test_tabs_split_projects_operations_sprint_and_gaps():
    data = {"gaps": ["Jira: token expired"], "projects": [{"name": "Rubrik"}]}
    html = report.render(data, "R")
    bar = html[html.index("<div class='tabs'"):html.index("</div>", html.index("<div class='tabs'"))]
    labels = [t for t in ("Projects", "Operations", "Sprint management", "Data gaps") if f">{t}</button>" in bar]
    assert labels == ["Projects", "Operations", "Sprint management", "Data gaps"]
    assert html.index("class='tools'") < html.index("class='tabs'") < html.index("id='tab-projects'")

    def panel(ident):
        start = html.index(f"id='{ident}'")
        ends = [i for i in (html.find("<section class='tabpanel'", start + 1), html.index("</main>")) if i > 0]
        return html[start:min(ends)]
    assert 'id="glance"' in panel("tab-projects") and "Rubrik" in panel("tab-projects")
    assert 'id="ops"' in panel("tab-ops") and 'id="ops"' not in panel("tab-projects")
    assert 'id="sprint"' in panel("tab-sprint") and 'id="sprint"' not in panel("tab-projects")
    assert 'id="gaps"' in panel("tab-gaps") and 'id="gaps"' not in panel("tab-sprint")
    no_gaps = report.render({"projects": []}, "R")
    assert "tab-gaps" not in no_gaps and "Sprint management" in no_gaps


def test_compact_build_is_smaller_and_restores_links(tmp_path):
    data = {"projects": [{"name": "P", "summary": [{"text": "see IOSP-9 and https://x.test", "tickets": ["IOSP-9"]}]}]}
    full = report.render(data, "R", compact=False)
    small = report.render(data, "R", compact=True)
    assert len(small) < len(full) and '<a class="j">IOSP-9</a>' in small
    assert 'target="_blank"' not in small and "a.j" in small and "browse/IOSP-9" in full
    assert "var JB='https://sectigo.atlassian.net/browse/'" in small


def test_spending_report_footer_and_sharepoint(tmp_path):
    out = spend.render([{"agent": "a", "model": "m", "input_tokens": 10, "output_tokens": 0, "seconds": 1.0}], {}, "RUN_1")
    assert "AI AGENT FACTORY:" in out and "User-Guide</a>" in out and "sk=sheeUB2-jY3qJTuYhUBMTQ" in out and "Version: " in out and "github.com/ig-kul-sec/ioproject-assistant" in out
    assert "Sectigo&copy; 2026. All rights reserved." in out
    assert "Stored in SharePoint:" in out and "RUN_1_spending.html" in out and "<script>" in out


def test_spend_splits_total_tokens_by_output_share():
    row = {"agent": "a", "model": "m", "input_tokens": 1000, "output_tokens": 0, "seconds": 1.0}
    pricing = {"_output_share": 0.1, "m": {"input": 1.0, "output": 10.0}}
    assert spend.cost(row, pricing) == (900 * 1.0 + 100 * 10.0) / 1_000_000


def test_confluence_body_and_email_draft(tmp_path):
    from xml.dom import minidom

    from ioassistant import confluence, emaildraft

    run = tmp_path / "IOProjectAssistantReport_20261017_1759"
    run.mkdir()
    data = {"generated_at": "2026-10-17T11:16:29-04:00", "window": {"from": "2026-10-12T00:00:00-04:00", "to": "2026-10-17T11:16:29-04:00"}, "projects": [{
        "name": "Rubrik <DR>", "project_manager": "Pat", "summary": [{"text": "RM-1553 due 2026-09-11", "tickets": ["IOSP-1"]}],
        "tickets": [{"key": "IOSP-1", "name": "T & U", "status": "Open"}],
    }]}
    (run / "data.json").write_text(json.dumps(data), encoding="utf-8")
    body = confluence.build(run / "data.json").read_text(encoding="utf-8")
    minidom.parseString(f"<r>{body}</r>")  # well-formed XML
    assert "Rubrik" not in body  # same content as the email, not the per-project report
    lead = "The latest I&amp;O project status report is on SharePoint: period from 2026/10/12 till 2026/10/17 11:16</p>"
    assert lead in body
    assert "AI AGENT FACTORY:" in body and "User-Guide</a>" in body and "sk=sheeUB2-jY3qJTuYhUBMTQ" in body and "Version: " in body and "github.com/ig-kul-sec/ioproject-assistant" in body
    assert "Sectigo© 2026. All rights reserved." in body
    assert confluence.title_for(run.name) == "TEST: IO Project Assistant Report 20261017 1759 (Draft)"
    mail = emaildraft.build(run / "data.json").read_text(encoding="utf-8")
    assert lead in mail
    assert "period from" not in emaildraft.render(run.name)  # no window: the plain line, no period
    assert "PMO%20AI%20Agent%20Factory/IO%20Project%20Assistant%20Reports/IOProjectAssistantReport_20261017_1759.html" in mail
    assert "Sectigo\u00a9 2026. All rights reserved." in mail and "<span" not in mail and "<img" not in mail
    from ioassistant import brand

    for text in (mail, body):  # the parent page link sits right after the Folder row, in the draft and on the page
        folder = text.index("Folder: ")
        parent = text.index("Confluence parent page: ")
        assert folder < parent < text.index("<hr")
        assert f'<a href="{brand.CONFLUENCE_PARENT_URL}">PMO AI Agent Factory</a></p>' in text[parent:]
        assert "<a" not in text[folder:parent].split("</a>", 1)[1]  # nothing but the line break between the two rows
    assert emaildraft.subject_for(run.name) == "IO Project Assistant Report 20261017 1759"


def test_daily_ops_section():
    data = {"projects": [], "non_project": [
        {"date": "2026-10-14", "type": "Incident", "title": "DNS connector TCP errors", "detail": "Matches the maintenance window",
         "status": "Owner to confirm", "reported_by": "Calvin Cochran", "owner": None,
         "tickets": [{"key": "IOSP-9", "url": "https://sectigo.atlassian.net/browse/IOSP-9", "status": "In Progress"}, "RM-5"],
         "source": {"label": "Standup 2026-10-14 · closing recap (13:24 UTC)", "url": "https://teams.example/m/2"}},
        {"date": "2026-10-16", "type": "Problem", "title": "Recurring OCSP latency", "status": "RCA open"},
    ]}
    html = report.render(data, "IOProjectAssistantReport_20261016_0900")
    assert "<h2>Daily Ops operational health and incidents</h2>" in html and "Non-project updates" not in html
    assert "2 items from the Daily Ops Standup (Incident: 1, Problem: 1)" in html
    assert "<th>Update by</th>" in html and "Calvin Cochran" in html
    assert html.index("Recurring OCSP latency") < html.index("DNS connector TCP errors")  # newest first
    assert 'href="https://sectigo.atlassian.net/browse/IOSP-9"' in html and "</a> (In Progress)" in html
    assert 'href="https://sectigo.atlassian.net/browse/RM-5"' in html and 'href="https://teams.example/m/2"' in html
    assert html.index("incidents</h2>") < html.index("Sprint charts</h2>")
    assert "No Daily Ops operational updates in this period." in report.render({"projects": []}, "IOProjectAssistantReport_20261016_0900")


def test_repeated_source_links_are_merged_or_numbered():
    recap = "Standup recap 2026-10-14"
    links = {"teams": [
        {"label": recap, "url": "https://teams.example/m/1"},
        {"label": recap, "url": "https://teams.example/m/2"},
        {"label": recap, "url": "https://teams.example/m/1"},  # same message twice
    ]}
    html = report.render({"projects": [{"name": "P", "links": links}]}, "IOProjectAssistantReport_20261014_0900")
    assert html.count("https://teams.example/m/1") == 1
    assert "Standup recap 10/14 (1)" in html and "Standup recap 10/14 (2)" in html


def test_sprint_charts_show_status_and_load_per_employee():
    tickets = [
        {"key": "IOSP-1", "status": "Done", "assignee": "Ann"},
        {"key": "IOSP-2", "status": "In Progress", "assignee": "Ann"},
        {"key": "IOSP-3", "status": "Backlog", "assignee": "Bob"},
        {"key": "IOSP-4", "status": "Backlog"},
    ]
    html = report.render({"sprint": {"name": "S1", "tickets": tickets}, "projects": []}, "R")
    assert "<h2>Sprint charts</h2>" in html and "Tickets by status" in html and "Workload by person" in html
    assert "2 employees account for 3 of 4 tickets" in html and "1 unassigned" in html
    assert "Tickets by status" not in report.render({"sprint": {"name": "S1", "tickets": []}, "projects": []}, "R")


TEAMS = {"as_of": "2026-10-23", "teams": [
    {"name": "DBA", "manager": "Prajeet Singh Kahlon", "manager_email": "prajeet.singh@sectigo.com",
     "members": [{"name": "Vlad Serbanescu", "email": "vlad.serbanescu@sectigo.com"}]},
    {"name": "Network", "manager": "Jaime Larsen", "members": [{"name": "Shane Feola"}]},
]}


def test_sprint_charts_group_tickets_by_team_from_ardoq_roster():
    tickets = [
        {"key": "IOSP-1", "status": "Done", "assignee": "Vlad Serbanescu"},
        {"key": "IOSP-2", "status": "Open", "assignee": "Prajeet Singh Kahlon"},
        {"key": "IOSP-3", "status": "Open", "assignee": "shane  feola"},
        {"key": "IOSP-4", "status": "Open", "assignee": "Karl Witt"},
        {"key": "IOSP-5", "status": "Open"},
    ]
    html = report.render({"sprint": {"name": "S1", "tickets": tickets}, "org_teams": TEAMS, "projects": []}, "R")
    team = html[html.index("Say/Do status per team"):html.index("Say/Do status per Epic")]
    assert "Other: Karl Witt (1)" in team and "live for this run" in team
    # team, manager, Say/Do % (1 of 2 done), total, then one column per status (Done, Open)
    assert "<td>DBA</td><td>Prajeet Singh Kahlon</td><td class='n'>50%</td><td class='n tc'>2</td>" in team
    assert "<td>Network</td><td>Jaime Larsen</td><td class='n'>0%</td><td class='n tc'>1</td>" in team
    assert "<td>Other</td><td>reporting to other managers</td>" in team and "<td>Unassigned</td><td>no assignee</td>" in team
    assert "static snapshot" not in html  # a live roster raises no data gap


def test_static_roster_snapshot_is_flagged_as_data_gap():
    data = {"sprint": {"name": "S1", "tickets": [{"key": "IOSP-1", "status": "Open", "assignee": "Calvin Cochran"}]},
            "projects": []}
    html = report.render(data, "R")
    assert "<td>SRE Tier 2</td><td>Calvin Cochran</td>" in html and "static snapshot dated" in html
    assert "Ardoq was not connected for this run" in html and "id='tab-gaps'" in html


def test_sprint_statuses_follow_workflow_order():
    names = ["Done", "QA", "Unassigned", "Rejected", "On Hold", "In Progress", "To Do", "Backlog"]
    tickets = [{"key": f"IOSP-{i}", "status": s} for i, s in enumerate(names, 1)]
    html = report.render({"sprint": {"name": "S1", "tickets": tickets}, "projects": []}, "R")
    chart = html[html.index("Tickets by status"):html.index("Tickets by sprints carried")]
    order = [m.group(1) for m in re.finditer(r"<span class='bl'>([^<]+)</span>", chart)]
    assert order == ["Backlog", "To Do", "In Progress", "QA", "On Hold", "Unassigned", "Done", "Rejected", "Total"]
    table = html[html.index("All 8 sprint tickets"):]
    keys = [int(k) for k in re.findall(r">IOSP-(\d+)</a></td>", table)][:8]  # keys are Jira links, as in the project tables
    assert keys == [8, 7, 6, 2, 5, 3, 1, 4]


def test_idle_employees_per_team_listed_without_tickets(monkeypatch, tmp_path):
    # the approved mapping is the bundled snapshot (a live pull only adds new people): point it at the small fixture
    (tmp_path / "org-teams.json").write_text(json.dumps(TEAMS), encoding="utf-8")
    monkeypatch.setattr(orgteams, "ROSTER_PATH", tmp_path / "org-teams.json")
    monkeypatch.setattr(orgteams, "OVERRIDES_PATH", tmp_path / "none.json")
    tickets = [
        {"key": "IOSP-1", "status": "Done", "assignee": "Vlad Serbanescu"},
        {"key": "IOSP-2", "status": "Open", "assignee": "shane feola"},
    ]
    html = report.render({"sprint": {"name": "S1", "tickets": tickets}, "org_teams": TEAMS, "projects": []}, "R")
    section = html[html.index("Employees without tickets assigned in sprint (IOSP, COR, CITN, DBA)"):]
    section = section[:section.index("</table>")]
    assert "<td>DBA</td><td>Prajeet Singh Kahlon</td><td>0 of 1</td><td>everyone has a ticket</td>" in section
    assert "<td>Network</td><td>Jaime Larsen</td><td>0 of 1</td><td>everyone has a ticket</td>" in section
    assert "Vlad Serbanescu" not in section and "Shane Feola" not in section


def test_totals_cover_all_tickets_and_employees_show_their_team():
    tickets = [
        {"key": "IOSP-1", "status": "Done", "assignee": "Vlad Serbanescu"},
        {"key": "IOSP-2", "status": "Open", "assignee": "Karl Witt"},
        {"key": "IOSP-3", "status": "Open"},
        {"key": "IOSP-4", "status": "Backlog"},
    ]
    html = report.render({"sprint": {"name": "S1", "tickets": tickets}, "org_teams": TEAMS, "projects": []}, "R")
    status = html[html.index("Tickets by status"):html.index("Tickets by sprints carried")]
    team = html[html.index("Say/Do status per team"):html.index("Say/Do status per Epic")]
    work = html[html.index("Workload by person"):html.index("Employees without tickets")]
    assert "<span class='bl'>Total</span><span class='bt'></span><span class='bv'>4</span>" in status
    assert "<span class='bl'>Total</span><span class='bt'></span><span class='bv'>4</span>" in work
    assert "<td>Unassigned</td><td>no assignee</td><td class='n'>0%</td><td class='n tc'>2</td>" in team
    assert "<tr class='tot'><td><b>Total</b></td><td></td><td class='n'>25%</td><td class='n tc'>4</td>" in team  # 1 of 4 done
    assert "Vlad Serbanescu (DBA)" in html and "Karl Witt (Other)" in html


def test_employee_chart_has_unassigned_row_and_total():
    tickets = [
        {"key": "IOSP-1", "status": "Done", "assignee": "Vlad Serbanescu"},
        {"key": "IOSP-2", "status": "Open", "assignee": "Karl Witt"},
        {"key": "IOSP-3", "status": "Open"},
        {"key": "IOSP-4", "status": "Done"},
    ]
    html = report.render({"sprint": {"name": "S1", "tickets": tickets}, "org_teams": TEAMS, "projects": []}, "R")
    emp = html[html.index("Workload by person"):html.index("Employees without tickets")]
    assert "<span class='bl'>Unassigned</span>" in emp and "<span class='bv'>2</span></div>" in emp
    assert "<span class='bl'>Total</span><span class='bt'></span><span class='bv'>4</span>" in emp
    no_gap = report.render({"sprint": {"name": "S1", "tickets": tickets[:2]}, "org_teams": TEAMS, "projects": []}, "R")
    assert "<span class='bl'>Unassigned</span>" not in no_gap[no_gap.index("Workload by person"):no_gap.index("Employees without tickets")]


def _issue(key, *histories):
    return {"key": key, "fields": {"summary": f"{key} task", "status": {"name": "Open"}, "assignee": {"displayName": "Ann"}},
            "changelog": {"histories": [
                {"created": c, "author": {"displayName": by},
                 "items": [{"field": "Sprint", "from": f, "fromString": fs, "to": t, "toString": ts}]}
                for c, by, f, fs, t, ts in histories]}}


def test_sprint_changes_from_day_two_with_date_and_author():
    from ioassistant import sprintchanges
    issues = [
        _issue("IOSP-1", ("2026-10-19T10:00:00.000+0100", "Day One", None, None, "1017", "S2")),       # day 1: ignored
        _issue("IOSP-2", ("2026-10-20T12:00:00.000+0100", "Gabriel Rovira", "1016", "S1", "1016, 1017", "S1, S2")),
        _issue("IOSP-3", ("2026-10-21T09:30:00.000+0100", "Maarten Broekman", "1016, 1017", "S1, S2", "1016", "S1"),
               ("2026-10-22T09:30:00.000+0100", "Calvin Cochran", "1016", "S1", "1018", "S3")),            # unrelated: ignored
        _issue("IOSP-4", ("2026-10-21T10:00:00.000+0100", "Ann", "1017", "S2", "1018", "S3")),
    ]
    rows = sprintchanges.extract(issues, 1017, "2026-10-19")
    assert [(r["key"], r["action"], r["date"], r["by"], r["other_sprint"]) for r in rows] == [
        ("IOSP-2", "added", "2026-10-20", "Gabriel Rovira", "S1"),
        ("IOSP-3", "removed", "2026-10-21", "Maarten Broekman", "S1"),
        ("IOSP-4", "removed", "2026-10-21", "Ann", "S3"),
    ]


def test_sprint_changes_section_and_sprint_link():
    sprint = {"name": "I&O 26.43", "start": "2026-10-19", "tickets": [{"key": "IOSP-9", "status": "Open"}],
              "changes": [{"key": "IOSP-2", "url": "https://j/IOSP-2", "name": "Patch", "status": "Open", "assignee": "Ann",
                           "action": "added", "date": "2026-10-20", "by": "Gabriel Rovira", "other_sprint": "I&O 26.42"}]}
    window = {"from": "2026-10-19T00:00:00-04:00", "to": "2026-10-23T09:00:00-04:00"}
    html = report.render({"sprint": sprint, "projects": [], "window": window}, "R")
    assert "Tickets added or removed from the sprint (during analyzed period)" in html and "day 2" not in html
    sec = html[html.index("Tickets added or removed from the sprint"):]
    sec = sec[:sec.index("</table>")]
    assert "During the analyzed period (10/19 - 10/23): 1 added, 0 removed" in sec
    assert "<td>10/20</td>" in sec or 'data-s="2026-10-20">10/20</td>' in sec
    assert "Gabriel Rovira" in sec and "<td>Added</td>" in sec
    assert ">JIRA Tickets Link: Sprint I&amp;O 26.43</a>" in html
    assert "issues/?jql=sprint%20%3D%20%22I%26O%2026.43%22%20order%20by%20updated%20DESC" in html
    assert "Tickets added or removed" not in report.render({"sprint": {**sprint, "changes": None}, "projects": []}, "R")


def test_sprint_at_a_glance_opens_with_the_active_sprint_ticket_link():
    sprint = {"name": "I&O 26.45", "start": "2026-11-02", "end": "2026-11-06",
              "tickets": [{"key": "IOSP-9", "status": "Open", "assignee": "Ann"}]}
    html = report.render({"sprint": sprint, "projects": [], "org_teams": TEAMS}, "R")
    sec = html[html.index("Sprint at a glance"):]
    sec = sec[:sec.index("Tickets by status")]
    link = ">JIRA Tickets Link: Active sprint I&amp;O 26.45</a>"
    assert link in sec and sec.index(link) < sec.index("class='kpis'")
    assert "issues/?jql=sprint%20%3D%20%22I%26O%2026.45%22%20order%20by%20updated%20DESC" in sec


def test_sprint_changes_follow_the_analyzed_period_not_day_two():
    from ioassistant import sprintchanges
    period = sprintchanges.period_of({"from": "2026-10-20T00:00:00-04:00", "to": "2026-10-23T09:00:00-04:00"})
    issues = [
        _issue("IOSP-1", ("2026-10-19T10:00:00.000+0100", "Early", None, None, "1017", "S2")),    # before the period: ignored
        _issue("IOSP-2", ("2026-10-20T12:00:00.000+0100", "Gabriel Rovira", None, None, "1017", "S2")),  # in the period
        _issue("IOSP-3", ("2026-10-23T09:00:00.000-0400", "Edge", None, None, "1017", "S2")),      # exactly at the end: kept
        _issue("IOSP-4", ("2026-10-25T09:00:00.000+0100", "Late", None, None, "1017", "S2")),      # after the period: ignored
    ]
    rows = sprintchanges.extract(issues, 1017, "2026-10-12", period=period)  # sprint day 2 is 10-13: not the rule any more
    assert [r["key"] for r in rows] == ["IOSP-2", "IOSP-3"]
    old = sprintchanges.extract(issues, 1017, "2026-10-12")  # no period: the old day-2 rule still applies
    assert [r["key"] for r in old] == ["IOSP-1", "IOSP-2", "IOSP-3", "IOSP-4"]
    assert sprintchanges.period_of(None) is None and sprintchanges.period_of({"from": "x", "to": "y"}) is None
    new = {"key": "COR-9", "fields": {"summary": "N", "status": {"name": "Open"}, "created": "2026-10-22T19:23:11.365+0100",
                                      "creator": {"displayName": "Maarten"}}, "changelog": {"histories": []}}
    out = {**new, "key": "COR-8", "fields": {**new["fields"], "created": "2026-10-26T09:00:00.000+0100"}}
    got = sprintchanges.extract([new, out], 1017, "2026-10-12", members={"COR-9", "COR-8"}, period=period)
    assert [r["key"] for r in got] == ["COR-9"]  # created straight into the sprint, inside the period only


def test_sprint_burndown_chart_is_section_four_of_the_sprint_charts():
    tickets = [
        {"key": "A-1", "name": "a", "status": "Done", "resolved": "2026-10-27T10:00:00.000-0400"},
        {"key": "A-2", "name": "b", "status": "Done", "resolved": "2026-10-28T09:00:00.000-0400"},
        {"key": "A-3", "name": "c", "status": "Done"},  # no resolution date: done on the report day only
        {"key": "A-4", "name": "d", "status": "In Progress"},
    ]
    sprint = {"name": "S1", "start": "2026-10-26", "end": "2026-10-30", "tickets": tickets}
    window = {"from": "2026-10-26T00:00:00-04:00", "to": "2026-10-28T15:00:00-04:00"}
    html = report.render({"sprint": sprint, "projects": [], "window": window}, "R")
    sec = html[html.index("<span>4</span> Sprint burndown"):html.index("<span>5</span> Say/Do status per team")]
    assert "<span>2</span> Tickets by status" in html
    assert "Tickets added or removed from the sprint" not in html  # no changes recorded: that section stays out
    assert "<svg class='bd'" in sec and "bd-ideal" in sec and "bd-actual" in sec
    assert "Sprint burndown: 1 of 4 tickets open at 10/28, 1 ticket ahead of the ideal line" in sec
    # day, ideal open, open tickets: start 4, Mon 4, Tue 3, Wed 1 (A-3 counted today), Thu/Fri still to come
    rows = [[c for c in re.findall(r"<td>(.*?)</td>", r)] for r in re.findall(r"<tr><td>(?:Start|\d\d/\d\d).*?</tr>", sec)]
    assert rows == [["Start", "4", "4"], ["10/26", "3.2", "4"], ["10/27", "2.4", "3"], ["10/28", "1.6", "1"],
                    ["10/29", "0.8", "n/a"], ["10/30", "0", "n/a"]]
    assert "1 done ticket has no resolution date in Jira and counts as done on 10/28 only." in sec
    no_dates = report.render({"sprint": {"name": "S1", "tickets": tickets}, "projects": []}, "R")
    assert "The burndown needs the sprint start and end dates" in no_dates


def test_ticket_created_straight_into_sprint_counts_as_added_by_creator():
    from ioassistant import sprintchanges
    new = {"key": "COR-9", "fields": {"summary": "New", "status": {"name": "Open"}, "created": "2026-10-22T19:23:11.365+0100",
                                      "creator": {"displayName": "Maarten Broekman"}}, "changelog": {"histories": []}}
    old = {**new, "key": "COR-8", "fields": {**new["fields"], "created": "2026-10-19T09:00:00.000+0100"}}
    rows = sprintchanges.extract([new, old], 1017, "2026-10-19", members={"COR-9", "COR-8"})
    assert [(r["key"], r["action"], r["date"], r["by"]) for r in rows] == [("COR-9", "added", "2026-10-22", "Maarten Broekman")]


def test_sprint_changes_failure_leaves_data_file_untouched(tmp_path, monkeypatch):
    import pytest
    from ioassistant import sprintchanges

    def boom(*args):
        raise SystemExit("Jira answered HTTP 401 (for 401/403 check JIRA_API_TOKEN)")

    monkeypatch.setattr(sprintchanges, "fetch", boom)
    path = tmp_path / "data.json"
    path.write_bytes(b'{\r\n "sprint": {"name": "S1", "start": "2026-10-19"}\r\n}')
    before = path.read_bytes()
    with pytest.raises(SystemExit):
        sprintchanges.build(path)
    assert path.read_bytes() == before


def test_sprint_changes_keeps_the_data_file_layout(tmp_path, monkeypatch):
    from ioassistant import sprintchanges
    monkeypatch.setattr(sprintchanges, "fetch", lambda *a: [{"key": "COR-1", "action": "added", "date": "2026-10-20"}])
    path = tmp_path / "data.json"
    path.write_bytes(b'{\r\n "sprint": {\r\n  "name": "S\xc3\xa9",\r\n  "start": "2026-10-19"\r\n }\r\n}')
    sprintchanges.build(path)
    raw = path.read_bytes()
    assert b"\r\n" in raw and b"\n" not in raw.replace(b"\r\n", b"") and "S\u00e9".encode() in raw
    assert json.loads(raw)["sprint"]["changes"][0]["key"] == "COR-1"


def test_sprint_tickets_merge_takes_jira_list_and_keeps_collector_fields():
    from ioassistant import sprinttickets
    issues = [{"key": "COR-1", "fields": {"summary": "A", "status": {"name": "QA"}, "assignee": None, "duedate": "2026-10-30"}},
              {"key": "COR-2", "fields": {"summary": "B", "status": {"name": "Done"}, "assignee": {"displayName": "X Y"},
                                          "resolutiondate": "2026-10-28T09:00:00.000-0400"}}]
    rows = sprinttickets.merge([{"key": "COR-1", "name": "old", "epic": "IOSP-9"}, {"key": "GONE-1"}], issues, "https://j")
    assert [r["key"] for r in rows] == ["COR-1", "COR-2"]
    assert rows[0] == {"key": "COR-1", "url": "https://j/browse/COR-1", "name": "A", "status": "QA", "assignee": None,
                       "due": "2026-10-30", "resolved": None, "epic": "IOSP-9", "priority": None, "parent": None,
                       "parent_name": None, "category": None, "sprints": 0, "updated": None}
    assert rows[1]["assignee"] == "X Y" and rows[1]["due"] is None
    assert rows[1]["resolved"] == "2026-10-28T09:00:00.000-0400"  # feeds the burndown chart
    assert "resolutiondate" in sprinttickets.FIELDS


def test_sprint_tickets_fetch_pages_and_checks_the_total(monkeypatch):
    import pytest
    from ioassistant import sprinttickets
    monkeypatch.setattr(sprinttickets, "PAGE", 2)
    data = [{"key": f"COR-{n}"} for n in range(5)]
    monkeypatch.setattr(sprinttickets, "_get", lambda site, path, p, t: {"total": 5, "issues": data[p["startAt"]:p["startAt"] + 2]})
    assert len(sprinttickets.fetch("https://j", 1, "t")) == 5
    monkeypatch.setattr(sprinttickets, "_get", lambda site, path, p, t: {"total": 9, "issues": data[p["startAt"]:p["startAt"] + 2]})
    with pytest.raises(SystemExit):
        sprinttickets.fetch("https://j", 1, "t")


def test_sprint_ticket_due_falls_back_to_target_end():
    from ioassistant import sprinttickets
    issues = [{"key": "IOSP-1", "fields": {"summary": "A", "status": {"name": "To Do"}, "assignee": None, "customfield_10023": "2026-10-29"}}]
    assert sprinttickets.merge([], issues, "https://j")[0]["due"] == "2026-10-29"


def test_sprint_tickets_merge_adds_start_and_related_links():
    from ioassistant import sprinttickets
    issues = [{"key": "IOSP-1", "fields": {"summary": "A", "status": {"name": "To Do"}, "customfield_10022": "2026-10-26",
                                           "issuelinks": [{"outwardIssue": {"key": "COR-5"}}, {"inwardIssue": {"key": "RM-2"}},
                                                          {"outwardIssue": {"key": "RM-2"}}]}}]
    row = sprinttickets.merge([{"key": "IOSP-1", "related": [{"key": "COR-5", "url": "https://x/COR-5"}]}], issues, "https://j")[0]
    assert row["start"] == "2026-10-26"
    assert row["related"] == [{"key": "COR-5", "url": "https://x/COR-5"}, {"key": "RM-2", "url": "https://j/browse/RM-2"}]
    assert "customfield_10022" in sprinttickets.FIELDS and "issuelinks" in sprinttickets.FIELDS
    kept = sprinttickets.merge([{"key": "IOSP-1", "start": "2026-10-01"}], [{"key": "IOSP-1", "fields": {}}], "https://j")[0]
    assert kept["start"] == "2026-10-01" and "related" not in kept  # nothing from Jira: the collector's start stays


def test_spend_set_orchestrator_replaces_placeholder_and_prices_it(tmp_path):
    from ioassistant import spend
    path = tmp_path / "usage.json"
    path.write_text(json.dumps([
        {"agent": "orchestrator", "model": "claude-opus-5-6", "input_tokens": 0, "output_tokens": 0, "seconds": 5.0, "note": "placeholder"}]),
        encoding="utf-8")
    spend.set_orchestrator(path, 100000, 1500.0)
    row = json.loads(path.read_text(encoding="utf-8"))[0]
    assert row["input_tokens"] == 100000 and row["seconds"] == 1500.0 and "note" not in row
    assert spend.cost(row, spend.load_pricing()) > 0


def test_spend_set_orchestrator_resume_row_keeps_first_run(tmp_path):
    from ioassistant import spend
    path = tmp_path / "usage.json"
    path.write_text(json.dumps([
        {"agent": "orchestrator", "model": "claude-opus-5-6", "input_tokens": 152708, "output_tokens": 0, "seconds": 1852.0},
        {"agent": "orchestrator (resume)", "model": "claude-opus-5-6", "input_tokens": 0, "output_tokens": 0, "seconds": 199.0}]),
        encoding="utf-8")
    spend.set_orchestrator(path, 37903, 254.3, "orchestrator (resume)")
    first, resume = json.loads(path.read_text(encoding="utf-8"))
    assert first["input_tokens"] == 152708 and first["seconds"] == 1852.0
    assert resume["input_tokens"] == 37903 and resume["seconds"] == 254.3


def test_spend_build_with_bare_relative_path_names_file_after_run_folder(tmp_path, monkeypatch):
    from ioassistant import spend
    run = tmp_path / "IOProjectAssistantReport_20261027_1651"
    run.mkdir()
    (run / "usage.json").write_text(json.dumps([
        {"agent": "a", "model": "claude-opus-5-6", "input_tokens": 10, "output_tokens": 0, "seconds": 1.0}]), encoding="utf-8")
    monkeypatch.chdir(run)
    out = spend.build(Path("usage.json"))
    assert out.name == "IOProjectAssistantReport_20261027_1651_spending.html" and out.exists()


def test_secret_is_read_when_secrets_file_starts_with_a_bom(tmp_path, monkeypatch):
    from ioassistant import sprintchanges
    path = tmp_path / "secrets.env"
    path.write_bytes(b"\xef\xbb\xbfJIRA_EMAIL=a@b.c\nJIRA_API_TOKEN=\"tok\"\n")
    monkeypatch.setattr(sprintchanges, "SECRETS", path)
    monkeypatch.delenv("JIRA_EMAIL", raising=False)
    monkeypatch.delenv("JIRA_API_TOKEN", raising=False)
    assert sprintchanges._secret("JIRA_EMAIL") == "a@b.c"
    assert sprintchanges._secret("JIRA_API_TOKEN") == "tok"


def test_sprint_tickets_fill_ids_by_name_when_collector_omits_them():
    from ioassistant import sprinttickets
    data = {"sprint": {"name": "I&O 26.44"}, "past_sprints": [{"name": "I&O 26.43"}, {"name": "gone", "id": 7}]}
    sprinttickets.fill_ids(data, [{"id": 376, "name": "I&O 26.44"}, {"id": 374, "name": "I&O 26.43"}])
    assert data["sprint"]["id"] == 376 and data["past_sprints"][0]["id"] == 374 and data["past_sprints"][1]["id"] == 7


def test_success_counts_as_done_for_rm_tickets_only():
    from datetime import date
    rm = {"key": "RM-1658", "status": "Success", "end": "2026-01-01"}
    other = {"key": "IOSP-1", "status": "Success", "end": "2026-01-01"}
    assert report._is_done(rm) and report._overdue_days(rm, date(2026, 11, 9)) is None
    assert not report._is_done(other) and report._overdue_days(other, date(2026, 11, 9)) > 0
    assert report._is_done({"key": "RM-2", "status": "Done"}) and not report._is_done({"key": "RM-3", "status": "In Progress"})
    sprint = {"name": "S", "tickets": [rm, other, {"key": "RM-4", "status": "Done"}]}
    html = report.render({"projects": [], "sprint": sprint}, "IOProjectAssistantReport_20261109_0900")
    assert "2 of 3 tickets done" in html


def test_rejected_ticket_is_not_active_in_project_ticket_list():
    """Rejected counts like Done/Closed in "Jira tickets for this project (active)" (e.g. COR-6126); sprint stats are unchanged."""
    p = {"tickets": [
        {"key": "COR-1", "name": "Open work", "status": "In Progress"},
        {"key": "COR-6126", "name": "Rejected work", "status": "Rejected"},
        {"key": "COR-3", "name": "Finished work", "status": "Done"},
    ]}
    html = report._tickets(p, "https://sectigo.atlassian.net")
    assert "Open work" in html and "Rejected work" not in html and "Finished work" not in html
    assert "2 closed, done or rejected tickets are not listed." in html
    assert report._is_finished({"status": "Rejected"}) and not report._is_done({"status": "Rejected"})


def test_sprint_tickets_merge_reads_the_dashboard_fields():
    from ioassistant import sprinttickets
    fields = {"summary": "A", "priority": {"name": "Blocker"}, "updated": "2026-10-28T09:00:00.000-0400",
              "status": {"name": "In Progress", "statusCategory": {"name": "In Progress"}},
              "parent": {"key": "IOSP-9", "fields": {"summary": "The epic"}},
              "customfield_10020": [{"name": "I&O 26.43"}, {"name": "I&O 26.44"}, None]}
    row = sprinttickets.merge([], [{"key": "IOSP-1", "fields": fields}], "https://j")[0]
    assert (row["priority"], row["parent"], row["parent_name"], row["category"], row["sprints"], row["updated"]) == (
        "Blocker", "IOSP-9", "The epic", "In Progress", 2, "2026-10-28T09:00:00.000-0400")
    for name in ("priority", "parent", "customfield_10020", "updated"):
        assert name in sprinttickets.FIELDS.split(",")


DASH = {"name": "S1", "start": "2026-10-26", "end": "2026-10-30", "tickets": [
    {"key": "IOSP-1", "name": "a", "status": "Done", "category": "Done", "assignee": "Vlad Serbanescu", "priority": "High",
     "parent": "IOSP-9", "parent_name": "Epic nine", "sprints": 1, "resolved": "2026-10-27T10:00:00.000-0400"},
    {"key": "IOSP-2", "name": "b", "status": "QA", "category": "In Progress", "assignee": "Shane Feola", "priority": "Medium",
     "parent": "IOSP-9", "parent_name": "Epic nine", "sprints": 2, "resolved": "2026-10-28T09:00:00.000-0400"},
    {"key": "IOSP-3", "name": "c", "status": "In Progress", "category": "In Progress", "assignee": "Shane Feola",
     "priority": "Blocker", "sprints": 3},
    {"key": "IOSP-4", "name": "d", "status": "Backlog", "category": "To Do", "priority": "Low", "sprints": 5},
    {"key": "IOSP-5", "name": "e", "status": "Rejected", "category": "Done", "assignee": "Vlad Serbanescu", "sprints": 1}]}


def _dash_html():
    window = {"from": "2026-10-26T00:00:00-04:00", "to": "2026-10-28T15:00:00-04:00"}
    return report.render({"sprint": DASH, "projects": [], "org_teams": TEAMS, "window": window}, "R")


def test_sprint_dashboard_totals_follow_the_dashboard_rules():
    html = _dash_html()
    sec = html[html.index("Sprint at a glance"):html.index("Tickets by status")]
    # QA counts as Done, Rejected is removed scope: 2 of 4 delivered, 2 days left, 2 open, 1 rejected
    assert "<b>2</b> of <b>4</b> in-scope tickets are delivered (<b>50%</b>), 2 days left. <b>2</b> remain open and <b>1</b> were rejected." in sec
    for label, value in (("Delivered", 2), ("In progress", 1), ("Not started", 1), ("Rejected", 1), ("Open blockers", 1), ("Carried over", 2)):
        assert f'<div class="kpi-v">{value}</div><div class="kpi-l">{label}</div>' in sec
    assert "20% of all tickets" in sec and "Open, in 2+ sprints" in sec


def test_sprint_dashboard_sprints_carried_and_epics():
    html = _dash_html()
    carried = html[html.index("Tickets by sprints carried"):html.index("Sprint burndown")]
    assert carried.count("<span class='bv'>") == 4  # only open tickets: IOSP-3 (3 sprints) and IOSP-4 (4+)
    assert re.findall(r"<span class='bl'>([^<]+)</span><span class='bt'>.*?</span><span class='bv'>(\d+)", carried) == [
        ("1 sprint", "0"), ("2 sprints", "0"), ("3 sprints", "1"), ("4+ sprints", "1")]
    epic = html[html.index("Say/Do status per Epic"):html.index("Workload by person")]
    assert ">IOSP-9</a></td><td>Epic nine</td><td class='n'>100%</td><td class='n tc'>2</td>" in epic
    assert "<td></td><td>No epic / parent</td><td class='n'>0%</td><td class='n tc'>3</td>" in epic  # 0 done of the 2 not rejected
    assert epic.index("No epic / parent") < epic.index("Epic nine")  # most tickets first (3 against 2)
    assert "<tfoot><tr class='tot'>" in epic
    assert "Questions to open the discussion" not in html  # the section was removed from the report
    links = html[html.index("<p class='sprint-links'>"):].split("</p>")[0]  # board link left, dashboard link right
    assert links.index("JIRA ScrumBoard Link") < links.index("Sprint AI Dashboard")
    assert "claude.ai/artifact/P2hUi4WiYpLAxUCBazTBm6" in links


def test_sprint_dashboard_burndown_leaves_rejected_out_and_counts_qa_done():
    html = _dash_html()
    sec = html[html.index("<span>4</span> Sprint burndown"):html.index("<span>5</span> Say/Do status per team")]
    assert "Sprint burndown: 2 of 4 tickets open at 10/28" in sec  # Rejected out of the 5; QA resolved 10/28


def test_sprint_dashboard_has_no_filters_or_buttons_and_old_data_still_renders():
    html = _dash_html()
    panel = html[html.index("id='tab-sprint'"):html.index("</section>", html.index("id='tab-sprint'"))]
    assert "<button" not in panel and "<input" not in panel and "<select" not in panel
    old = report.render({"sprint": {"name": "S1", "tickets": [{"key": "IOSP-1", "status": "Open"}]}, "projects": []}, "R")
    assert "Carried over" in old and "n/a: the ticket data carries no sprint counts." in old


def test_header_link_box_has_the_sprint_dashboard_after_the_scrumboard():
    from ioassistant import brand
    base = {"sprint": {"name": "S1", "tickets": []}, "projects": []}
    for run, url in (("R", brand.SPRINT_DASHBOARD_URL), ("DEV_R", brand.SPRINT_DASHBOARD_DEV_URL)):
        head = report.render(base, run).split("<nav", 1)[0]
        box = re.search(r"AI AGENT FACTORY</a>.*?Sprint Dashboard</a>", head, re.S)
        assert box and box.group(0).index("JIRA ScrumBoard</a>") < box.group(0).index("Sprint Dashboard</a>")
        assert 'href="%s" target="_blank" rel="noopener">Sprint Dashboard</a>' % url in head
    assert "Sprint Dashboard" not in brand.header_links()  # no link unless the caller asks (the dashboard adds its own)


def test_project_dashboard_link_follows_the_environment():
    from ioassistant import brand, emaildraft, leadership

    for run, url, other in (("R", brand.PROJECT_DASHBOARD_URL, brand.PROJECT_DASHBOARD_DEV_URL),
                            ("DEV_R", brand.PROJECT_DASHBOARD_DEV_URL, brand.PROJECT_DASHBOARD_URL)):
        for body in (emaildraft.render(run), leadership.render_body(run), leadership.render_body(run, confluence=True)):
            assert f'<a href="{url}">ProjectDashboard</a>' in body and other not in body
        head = brand.header_links(brand.is_dev(run), project=brand.is_dev(run))
        assert head.endswith(brand.project_dashboard_link(brand.is_dev(run))) and "Sprint Dashboard" in head
    assert "ProjectDashboard" not in brand.header_links()
