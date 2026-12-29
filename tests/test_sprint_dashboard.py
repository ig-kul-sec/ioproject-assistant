"""The Sprint retro dashboard builds into one self-contained page that fits its database document."""
import importlib.util
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

pytest.importorskip("fontTools")
pytest.importorskip("brotli")

DASH = Path(__file__).resolve().parents[1] / "dashboards" / "sprint-retro"
spec = importlib.util.spec_from_file_location("sprint_retro_build", DASH / "build.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)


ENVS = ["prod", "dev"]


@pytest.fixture(scope="module", params=ENVS)
def env(request):
    return request.param


@pytest.fixture(scope="module")
def page(env):
    return build.build_page(env)


def test_page_passes_the_build_checks(page):
    assert build.verify(page) == []


def test_environments_map_to_branches_and_separate_artifacts():
    envs = build.load_config()["environments"]
    assert envs["prod"]["branch"] == "main" and envs["dev"]["branch"] == "DEV"
    assert envs["prod"]["slug"] != envs["dev"]["slug"]
    assert envs["prod"]["heroBlob"] != envs["dev"]["heroBlob"]  # blob ids are per artifact


def test_branch_guard():
    cfg = build.load_config()
    assert build.check_branch("prod", cfg, "main") == ""
    assert build.check_branch("dev", cfg, "DEV") == ""
    assert "DEV" in build.check_branch("dev", cfg, "main")
    assert "main" in build.check_branch("prod", cfg, "DEV")
    assert build.main(["--env", "dev", "--check", "--no-branch-check"]) == 0


def test_only_dev_carries_the_badge_and_the_title_prefix(env, page):
    assert ('class="rs-env"' in page) == (env == "dev")
    assert ('<span class="rs-devmark">DEV:</span>' in page) == (env == "dev")
    assert "Build:" not in page and "rs-build" not in page  # no build stamp on any page


def test_dev_prefix_stays_out_of_the_title_the_exports_read(page):
    # the script draws into #title and the exports read it, so the prefix must sit outside that element
    assert re.search(r'<h1>(?:<span class="rs-devmark">DEV:</span> )?<span id="title" data-draw="title">—</span></h1>', page)


def test_header_and_artifact_names():
    assert build.meta_for("prod")["title"] == "I&O Sprint Dashboard"
    assert build.meta_for("dev")["title"] == "I&O Sprint Dashboard (DEV)"
    page = build.build_page("prod")
    assert "'Sprint Dashboard: '+l[0].name" in page and "Retrospective" not in page


def test_dev_title_is_marked():
    assert build.meta_for("dev")["title"].endswith("(DEV)")
    assert not build.meta_for("prod")["title"].endswith("(DEV)")


def test_page_uses_the_brand_fonts_and_logo(page):
    assert "font-family:'Urbanist'" in page and "font-family:'DM Sans'" in page
    assert 'src="data:image/png;base64,' in page


def test_header_links_and_footer_match_the_assistant_report(env, page):
    from ioassistant import __version__, brand
    head = re.search(r'<p class="rs-links">(.*?)</p>', page, re.S).group(1)
    labels = re.findall(r">([^<]+)</a>", head)
    assert labels == ["AI AGENT FACTORY", "SharePoint Report Archive Link", "Confluence Parent Page", "JIRA ScrumBoard", "SprintDashboard", "ProjectDashboard"]
    envs = build.load_config()["environments"]
    mine = envs[env].get("shareUrl") or envs[env]["url"]  # the local share link (with ?sk=) when there is one
    assert '<a href="%s" target="_blank" rel="noopener">SprintDashboard</a>' % mine in head
    last = re.search(r'<a href="([^"]+)" target="_blank" rel="noopener">ProjectDashboard</a>$', head.rstrip())
    assert last and last.group(1).startswith(brand.project_dashboard_url(env == "dev"))  # dev links DEV, prod PROD
    other = envs["prod" if env == "dev" else "dev"]
    assert (other.get("shareUrl") or other["url"]) not in page and other["slug"] != envs[env]["slug"]  # dev links to dev, prod to prod
    assert mine.startswith(envs[env]["url"])
    for url in (brand.GUIDE_URL, brand.REPORT_FOLDER_URL, brand.CONFLUENCE_PARENT_URL, brand.JIRA_BOARD_URL):
        assert 'href="%s"' % url in head
    foot = re.search(r"<footer>.*?</footer>", page, re.S).group(0)
    assert foot == brand.footer() and "Version: %s" % __version__ in foot
    assert brand.AUTHOR_EMAIL in foot and brand.REPO_URL in foot and "User-Guide</a>" in foot
    assert "sectigo.com" in foot and "Sectigo&copy; 2026. All rights reserved." in foot
    assert page.rstrip().endswith("</script>") and "</footer>" in page  # the footer is the last visible block


def test_status_multiselect_and_team_say_do_section(page):
    assert 'Status: <span data-draw="f-group-label">' in page and "<label>Group" not in page and 'id="f-group"' not in page
    assert 'id="group-ms"' in page and "dash.setParams({group:v})" in page and "gr.includes(r.group)" in page  # multi-select over the same status groups
    assert json.loads((DASH / "src" / "params.json").read_text(encoding="utf-8"))["group"] == []
    team, epic = page.index("Say/Do status per team</h2>"), page.index("Say/Do status per Epic</h2>")
    assert team < epic  # the team section sits above the epic section
    assert "[['Team name','team'],['Manager name','manager']]" in page
    assert "[['Story number','epicKey'],['Name','epicName']]" in page
    # both tables: lead columns, then Say/Do % (3rd), then Total (4th), then the statuses
    assert page.index("add('Say/Do %','sayDo','n');add('Total','total','n');") < page.index("sl.data.forEach(s=>add(s.status")


def test_last_refresh_line_sits_under_the_sprint_dates_in_eastern_time(page):
    assert page.index("live from Jira</p>") < page.index('Last refreshed from Jira: <span data-draw="fetched-at">') < page.index("</header>")
    assert "timeZone:'America/New_York'" in page  # Eastern time (EST/EDT)
    # the loader stamps the fetch time on the rows and the line is derived from them, so a refresh moves it
    assert "fetchedAt:fetchedAt" in page and "dash.calc('fetched'" in page and "dash.draw('fetched-at'" in page


def test_issues_columns_are_sortable(page):
    card = page[page.index('id="issues-card"'):]
    heads = re.findall(r'<th data-field="(\w+)" data-sort="\1" tabindex="0" aria-sort="none"', card)
    assert heads == ["key", "summary", "status", "priority", "parent", "assignee", "due", "sprints", "updated", "change"]
    assert "function sortIssues(" in page and "dash.draw('rows',paintRows)" in page


def test_export_html_button_sits_under_refresh(page):
    assert page.index('id="refresh"') < page.index('id="export-html"') < page.index("</header>")
    assert 'id="export-html" type="button" hidden>Export HTML</button>' in page
    assert "SP.prefix+'IO_SprintDashboardReport_'+sp+'_'+p.year+p.month+p.day+'_'+p.hour+p.minute+'.html'" in page
    assert "filename:fileName()" in page and "hourCycle:'h23'" in page
    assert "mimeType:'text/html'" in page and "claude.use('downloads')" in page


def test_save_sharepoint_button_sits_above_export_html(page):
    assert page.index('id="refresh"') < page.index('id="save-sharepoint"') < page.index('id="export-html"')
    assert 'id="save-sharepoint" type="button" hidden>Save SharePoint</button>' in page
    # hidden until the viewer's Microsoft 365 connector is available; left out of the exported snapshot
    assert "claude.use('mcp')" in page and "spBtn.hidden=false" in page
    assert "#save-sharepoint,#export-html,#sp-status" in page


def _sp(page):
    m = re.search(r"const SP=(\{.*?\});", page)
    assert m, "the SharePoint target was not injected"
    return json.loads(m.group(1))


@pytest.mark.parametrize("env,prefix", [("prod", ""), ("dev", "DEV_")])
def test_save_sharepoint_target_is_the_pmo_report_folder(env, prefix):
    sp = _sp(build.build_page(env))
    assert sp["prefix"] == prefix
    assert sp["server"] == "Microsoft 365" and sp["tool"] == "sharepoint_upload_file"
    assert sp["folder"] == "PMO AI Agent Factory/IO Project Assistant Reports"
    assert sp["driveId"].startswith("b!") and sp["folderId"].startswith("016KZBD6")


@pytest.mark.parametrize("env,prefix", [("prod", ""), ("dev", "DEV_")])
def test_export_and_upload_share_one_file_name_with_the_dev_prefix(env, prefix):
    page = build.build_page(env)
    assert _sp(page)["prefix"] == prefix
    assert page.count("fileName()") == 3  # definition, Export HTML, Save SharePoint
    assert "SP.prefix+'IO_SprintDashboardReport_'" in page and "SP.prefix+fileName()" not in page


def test_save_sharepoint_upload_call(page):
    # same snapshot and file name as Export HTML; never overwrites; one message per error code, no auto retry
    assert "const name=fileName();" in page
    assert "{driveId:SP.driveId,parentItemId:SP.folderId,filename:name,content:r.html,conflictBehavior:'fail'}" in page
    assert "1048576" in page and "dash.draw('sp-status',spPaint)" in page
    for code in ("needs_reauth", "server_not_connected", "not_in_manifest", "blocked_by_policy", "upstream_error"):
        assert "c==='%s'" % code in page
    assert "setTimeout" not in page[page.index("function spError"):page.index("</script>")]


def test_no_credentials_in_the_sharepoint_target():
    cfg = (build.HERE / "config.json").read_text(encoding="utf-8")
    assert "sk=" not in cfg and "token" not in cfg.lower()


def test_sprints_carried_filter(page):
    assert 'Sprints carried: <span data-draw="f-carried-label">' in page and 'id="carried-ms"' in page
    assert "cr.includes(String(Math.min(r.sprints,4)))" in page and "dash.setParams({carried:v})" in page  # buckets 1, 2, 3, 4+
    assert "'carried'" in page[page.index("const POPS="):][:80]
    assert json.loads((DASH / "src" / "params.json").read_text(encoding="utf-8"))["carried"] == []


def test_pivot_tables_are_sortable(page):
    assert "function pvSorted(" in page and "function pvToggle(" in page
    assert "pvSorted(src,g.data).forEach" in page  # one drawing path for both tables
    for name in ("pivot-head", "pivot-body", "tpivot-head", "tpivot-body"):
        assert "dash.draw('%s'," % name in page  # literal names, one registration per data-draw element
    assert "const body=rows.filter(r=>r.rowKey!=='total'),tot=rows.filter(r=>r.rowKey==='total')" in page and "body.concat(tot)" in page  # Total stays last
    assert page.count("const natural=") == 1  # shared with the Issues table, defined once


def test_changes_after_start_filter(page):
    assert 'Changes after start: <span data-draw="f-changes-label">' in page and 'id="changes-ms"' in page
    assert "Include changes after the sprint started" in page
    assert "Added to the sprint" in page and "Removed from the sprint" in page
    assert page.index("Ground tickets (no changes)") < page.index("Added to the sprint") < page.index("Removed from the sprint")
    assert "'changes'" in page[page.index("const POPS="):][:90]
    assert "@@SCOPE@@" not in page and page.count("const SCOPE=") == 1  # embedded at build time
    # default: Added ticked, Removed not
    assert json.loads((DASH / "src" / "params.json").read_text(encoding="utf-8"))["changes"] == ["ground", "added"]
    assert "const CHANGE_DEFAULT=['ground','added']" in page and "p.changes===undefined?CHANGE_DEFAULT" in page
    assert "Ground tickets (no changes)" in page and 'id="changes-clear"' in page
    assert "on('changes-clear',()=>dash.setParams({changes:CHANGE_DEFAULT.slice()}))" in page  # Clear = the default state
    # the scoping step: a member counts as added or ground, a non-member only as removed; nothing ticked means all three
    assert "has(r.sprintNames,s)?inc(has(r.addedIn,s)?'added':'ground'):(inc('removed')&&has(r.removedFrom,s))" in page
    assert "inc=k=>!ch.length||ch.includes(k)" in page
    assert "changes:v.length?v:['all']" in page  # nothing ticked is stored as a non-empty value


def test_scope_is_embedded_safely_and_may_be_missing(tmp_path):
    assert build.load_scope(tmp_path / "nope.json") == build.EMPTY_SCOPE  # a clean checkout has no scope.json
    f = tmp_path / "scope.json"
    f.write_text(json.dumps({"generated": "2026-12-21T12:40:23Z", "sprints": {}, "added": {"S": ["A-1", "</script>"]}, "removed": {}}), encoding="utf-8")
    js = build.scope_js(build.load_scope(f))
    assert "</script>" not in js and "<\\/script>" in js
    assert json.loads(js.replace("<\\/", "</"))["added"]["S"][0] == "A-1"


def test_script_is_valid_javascript(page, tmp_path):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    script = re.search(r"<script>(.*)</script>", page, re.S).group(1)
    f = tmp_path / "page.js"
    f.write_text(script, encoding="utf-8")
    run = subprocess.run([node, "--check", str(f)], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr


def test_dataset_reads_the_chosen_sprints():
    ds = json.loads((DASH / "src" / "datasets" / "issues.json").read_text(encoding="utf-8"))
    args = ds["source"]["args"]
    assert args["maxResults"] <= 100
    named = re.findall(r'"([^"]+)"', args["jql"])
    assert named, "the JQL must name its sprints in quotes: the page reads the sprint list from it"
    default = json.loads((DASH / "src" / "params.json").read_text(encoding="utf-8"))["sprint"]
    assert set(default) <= set(named)


def test_sprint_window_is_the_active_sprint_plus_the_previous_four(tmp_path):
    import importlib.util
    spec = importlib.util.spec_from_file_location("sprint_window", DASH / "sprint_window.py")
    sw = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sw)
    sp = lambda n, st, d: {"name": "I&O " + n, "state": st, "startDate": d}  # noqa: E731
    board = [sp("26.47", "closed", "2026-11-17"), sp("26.48", "closed", "2026-11-24"), sp("26.49", "closed", "2026-11-30"),
             sp("26.50", "closed", "2026-12-07"), sp("26.51", "closed", "2026-12-15"), sp("26.52", "active", "2026-12-21"),
             sp("27.02", "future", "2027-01-04"), sp("27.01", "future", "2026-12-28"), {"name": "Backlog", "state": "future"}]
    names, default = sw.pick(board)  # the next future sprint (earliest planned start) stays in the list
    assert names == ["I&O 26.48", "I&O 26.49", "I&O 26.50", "I&O 26.51", "I&O 26.52", "I&O 27.01"] and default == "I&O 26.52"
    names, default = sw.pick(board[:5])  # nothing active, no future sprint: the 4 newest closed, newest is the default
    assert names == ["I&O 26.48", "I&O 26.49", "I&O 26.50", "I&O 26.51"][-4:] and default == "I&O 26.51"
    ds, pr = tmp_path / "issues.json", tmp_path / "params.json"
    ds.write_text((DASH / "src" / "datasets" / "issues.json").read_text(encoding="utf-8"), encoding="utf-8")
    pr.write_text('{"sprint": [\n "x"\n ], "q": ""}', encoding="utf-8")
    sw.apply(["I&O 26.51", "I&O 26.52"], "I&O 26.52", ds, pr)
    out = json.loads(ds.read_text(encoding="utf-8"))
    assert out["source"]["args"]["jql"] == 'sprint in ("I&O 26.51","I&O 26.52") ORDER BY key'
    assert out["title"] == "Jira issues in sprints I&O 26.51 to 26.52"
    assert json.loads(pr.read_text(encoding="utf-8")) == {"sprint": ["I&O 26.52"], "q": ""}


def test_future_sprint_is_labelled_in_the_sprint_filter(page):
    assert "s.state==='future'?' - future sprint'" in page
    assert "use.find(s=>s.state!=='future')" in page  # the burndown never picks a sprint that has not started


def test_footer_lists_the_sprints_of_the_jql(page):
    named = re.findall(r'"([^"]+)"', json.loads((DASH / "src" / "datasets" / "issues.json").read_text(encoding="utf-8"))["source"]["args"]["jql"])
    assert "@@SPRINTJQL@@" not in page and all(n.replace("&", "&amp;") in page for n in named)


def test_share_keys_stay_out_of_the_committed_config():
    assert "sk=" not in (DASH / "config.json").read_text(encoding="utf-8")  # ?sk= keys live in the git-ignored config.local.json


def test_every_source_file_is_json():
    for p in (DASH / "src").rglob("*.json"):
        json.loads(p.read_text(encoding="utf-8"))
    json.loads((DASH / "config.json").read_text(encoding="utf-8"))


def test_teams_do_not_call_ardoq_live(page):
    assert not (DASH / "src" / "datasets" / "org.json").exists()
    assert "dash.loader('org'" not in page and "dash.data('org')" not in page and "SEEDS" not in page
    assert "'org'" not in page and "get_neighbors_data" not in page


def test_refresh_reloads_jira_only(page):
    assert "on('refresh',()=>{dash.refresh('issues');});" in page
    assert "dash.refresh('org')" not in page
    assert "Refresh from Jira</button>" in page and "Refresh from Jira and Ardoq" not in page
    assert "Teams from the last report run" not in page and "org-at" not in page  # the header no longer shows the team pull date


def test_teams_come_from_the_last_report_pull(page):
    snap = build.org_snapshot()
    roster = build._snap.orgteams.apply_overrides(json.loads(build.ORG_SNAPSHOT.read_text(encoding="utf-8")))  # + temporary overrides
    assert snap["asOf"] == roster["as_of"]
    outside = [d for d in build._snap.orgteams.diff_list(roster) if not d.get("team")]  # kept outside the four teams: rows of "Unmapped"
    assert len(snap["rows"]) == sum(1 + len(t["members"]) for t in roster["teams"]) + len(outside)  # each manager, their members, those
    assert {r[0] for r in snap["rows"]} == {"Network", "DBA", "SRE Tier 2", "SRE Tier 3"} | ({"Unmapped"} if outside else set())
    assert "@@ORGSNAP@@" not in page and "const ORG_SNAP={" in page and snap["rows"][0][2] in page
    assert "@" not in json.dumps(snap)  # names only, no emails in the page
    assert "orgRows=snap=>" in page
    # order: the saved snapshot file (dataset orgsnap), then the pull embedded in the page
    assert page.index("snap&&snap.length?snap:") < page.index("ORG_SNAP.rows.map")
    assert "inputs:['issues','orgsnap']" in page and "inputs:['fissues','statuslist','orgsnap']" in page


def test_team_filter_comes_before_person_and_people_show_their_team(page):
    ids = [m for m in re.findall(r'id="(\w+)-ms"', page)]
    assert ids.index("sprint") < ids.index("team") < ids.index("assignee") < ids.index("project")
    assert "k+' ('+tm.get(k)+')'" in page  # "Person (Team)": the team is in the label, so the search box finds it too
    assert "Unassigned" in page.split("dash.draw('f-assignee'")[1].split("dash.draw('f-assignee-label'")[0]


def test_the_saved_snapshot_file_is_built_from_a_live_pull_only(tmp_path):
    roster = json.loads(build.ORG_SNAPSHOT.read_text(encoding="utf-8"))
    live = {"org_teams": {**roster, "source": "Ardoq (live)", "as_of": "2026-12-22"}, "gap": None}
    snap = build.org_snapshot_file(live)
    assert snap["rows"][0] == {"team": "DBA", "manager": roster["teams"][0]["manager"], "person": roster["teams"][0]["manager"], "asOf": "2026-12-22"}  # managers carry no discrepancy
    assert {r["team"] for r in snap["rows"]} == {"Network", "DBA", "SRE Tier 2", "SRE Tier 3", "Unmapped"}  # Unmapped: kept outside the four teams
    assert snap["meta"][0] == {"label": "Pulled from Ardoq", "value": "2026-12-22"}  # the {rows, meta} form of a file source
    assert "@" not in json.dumps(snap)  # names only
    for bad in ({"org_teams": None, "gap": "Ardoq not signed in"}, {"org_teams": {**roster, "source": "bundled snapshot"}},
                {"org_teams": {**live["org_teams"], "teams": live["org_teams"]["teams"][:3]}}):
        with pytest.raises(ValueError):
            build.org_snapshot_file(bad)


def test_overdue_tickets_are_highlighted_in_the_jira_tickets_table(page):
    assert ".rs tr.overdue td{background:color-mix(in srgb,var(--coral) 22%,transparent)}" in page  # same tint as the report
    assert "if(late)tr.className='overdue'" in page and "const late=dueKind(r)==='overdue'" in page
    assert "o.className='odn'" in page and "'overdue '+daysLate(r)+' d'" in page  # the days late in words, not only a colour
    assert "dueKind(r)==='overdue'?' · overdue'" not in page



def test_teams_mapping_tab_follows_retro_with_team_name_manager_and_ardoq_discrepancy(page):
    tabs = re.findall(r'data-tab="(\w+)"', page.split('class="rs-tabs"')[1].split("</div>")[0])
    assert tabs == ["dash", "retro", "mapping"]  # after Retro
    card = page.split('id="tab-mapping"')[1].split("</section>")[0]
    assert re.findall(r"<th>([^<]+)</th>", card) == ["Team", "Name", "Manager", "Ardoq discrepancy"]
    assert "const TABS=['dash','retro','mapping']" in page
    assert "orgRowsAll" in page and "r.team!=='Unmapped'" in page  # people kept outside the teams never feed the team filter
    assert "innerHTML" not in card
    rows = build.org_snapshot_file({"org_teams": {**json.loads(build.ORG_SNAPSHOT.read_text(encoding="utf-8")), "source": "Ardoq (live)"}, "gap": None})["rows"]
    assert any(r["person"] == "Ruslan Jabbarov" and r["ardoq"] == "Maarten Broekman" for r in rows)


def test_active_sprint_is_selected_on_load_and_reset(page):
    assert "function pickActiveSprint()" in page and "dash.onData(()=>{if(sprintPicked" in page
    assert "on('f-reset',()=>{dash.resetParams();pickActiveSprint();});" in page
