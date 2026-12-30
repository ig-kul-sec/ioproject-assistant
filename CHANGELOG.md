# Changelog

Release notes for the IO Project Assistant plugin. Format: [Keep a Changelog](https://keepachangelog.com/).

Workflow: add entries under the in-development version at the top on `DEV` as you commit. When `DEV` is merged into `main` (PROD), rename
`[0.4.0] - in development` to the release date, bump `version` in `plugins/ioproject-assistant/.claude-plugin/plugin.json`,
tag the `main` commit `vX.Y.Z` and paste the section into the GitHub Release. DEV builds may use `X.Y.Z-dev.N`.

## [3.0.9] - 2026-12-30

### Added
- **Three e-mail thread resources** in `config/project-resources.json`: HSM Project ("Re: HSM Project."), Oracle RAC ("Re: Oracle IOSP-541 Project") and Postgres EDB migration ("Re: SAS and Audit"), each linked to the latest message. Linked only; they open in the mailbox of the user who runs the report.
- **Postgres EDB migration: two more Teams chat resources**, "SAS/Keycloak CVE-2026-127227" and "SAS DB Cut-over to EDB (Maintenance Call)". Linked only; their messages are not collected.

### Changed
- **Report sprint tickets done:** tickets in QA count as done, in the header card (now labelled "done or QA") and in the sprint done percentage.

## [3.0.8] - 2026-12-29

### Changed
- **ProjectDashboard timeline:** a ticket with a sprint and only a due date is drawn from the sprint start to the due date.

## [3.0.7] - 2026-12-29

### Changed
- **Sprint Dashboard Sprint filter:** the active sprint (from the live Jira data) is selected when the page is opened or reloaded and after **Reset filters**.
- **Sprint Dashboard sprints loaded:** I&O 26.49 to 27.02, default 27.01.

## [3.0.6] - 2026-12-28

### Added
- **ProjectDashboard Backlog:** the Sprint filter has a **Backlog** entry (not selected by default) for open tickets in no active or future sprint, pulled when selected and shown in a Backlog column before the first selected sprint.
- **ProjectDashboard filters:** Person, Epic and Labels list the ticked values first and have **Clear Filtered** and **Select All Filtered** buttons.

## [3.0.5] - 2026-12-28

### Fixed
- **ProjectDashboard timeline:** a ticket whose dates miss every selected sprint is drawn over its own sprint (dashed bar) instead of as a marker at the timeline edge.

## [3.0.4] - 2026-12-28

### Changed
- **ProjectDashboard filters:** Sprints has an **Active** button (the active sprint only). Team, Person, Jira spaces and Due dates show every applied value as ticked, with **All** and **None** buttons.

## [3.0.3] - 2026-12-28

### Changed
- **Sprint Dashboard header** is more compact: less space under the logo, the title at the top, the buttons in one row and the Brand / Classic switch under them.
- **ProjectDashboard ticket popup:** a **Labels** line after Connections.

## [3.0.2] - 2026-12-28

### Added
- **Brand / Classic switch** in the headers of the Sprint Dashboard and the ProjectDashboard. Classic is the plain Gantt look (system font, blue accent, white panels, its own dark mode); Brand stays the default and the choice is remembered in the browser.

## [3.0.1] - 2026-12-25

### Changed
- **ProjectDashboard search:** a search field before the filters narrows the chart by key, summary, assignee, status, epic or label.
- **ProjectDashboard filters:** new **Labels** filter after Epic, **View** moved to the right of it, and **Label** added to the View groupings after Person (a ticket with several labels is listed under each).

## [3.0.0] - 2026-12-25

### Added
- **ProjectDashboard link** in every deliverable: the headers of the status, leadership and spending reports, the Outlook drafts, the Confluence draft pages and the Sprint Dashboard header. DEV runs and builds link the DEV dashboard.
- **IO Project Workload Dashboard** (`dashboards/workload/`, a Claude artifact, not part of the plugin): Gantt of the I&O board and RM tickets, editing Sprint, dates and comments, with a DEV build (branch DEV) and a PROD build (branch main).

### Changed
- **Models moved from Sonnet 5.5 / Opus 5.5 to Sonnet 5.6 / Opus 5.6**: `report-builder` model pin, the orchestrator placeholder row in the spending report, model labels in the guide/presentation, skill text and test data.

### Fixed
- **Spending report showed n/a for 5.6 models**: `config/pricing.json` now prices `claude-opus-5-6` and `claude-sonnet-5-6` (the 5-5 prices stay for earlier runs).

## [2.0.11] - 2026-12-23

### Added
- **Postgres EDB migration: e-mail thread "[EXTERNAL] Re: PEM ticket" (2026/12/22)** added as a project resource (`config/project-resources.json`); it appears in the report's project sources and the leadership report's key project resources.

## [2.0.10] - 2026-12-22

### Added
- **Sprint Dashboard: "Teams Mapping" tab** (after Retro): every person of the four teams with Team, Name, Manager and "Ardoq discrepancy" (the manager Ardoq shows when it differs from the report mapping; shaded rows). People kept outside the four teams come last as Unmapped. The saved snapshot rows carry the optional `ardoq` field (`dashboard.snapshot_rows`, `orgteams.diff_list`); Unmapped rows do not feed the Team filter.

## [2.0.9] - 2026-12-22

### Changed
- **Agreed mapping between Calvin Cochran's team (SRE Tier 2) and Maarten Broekman's team (SRE Tier 3).** `config/org-overrides.json` now holds the agreed corrections on top of Ardoq: Andrey Shabotov and Raymond Raiani to Maarten's team, Oleg Mandrychenko and Karanbeer Kaur to Calvin's. They apply to the report, the leadership updates (which read the report) and the Sprint Dashboard. People not on the agreed list keep the team Ardoq shows.
- **One naming for the two SRE teams everywhere:** "SRE Tier 2" (Calvin) and "SRE Tier 3" (Maarten). The Sprint Dashboard no longer says "SRE Cloud" / "SRE Project"; a snapshot saved under the old names is still read correctly.

### Changed
- **The team mapping no longer follows Ardoq.** The approved mapping is the bundled snapshot (`config/org-teams.json`) plus `config/org-overrides.json`, in the report, the leadership updates and the Sprint Dashboard's saved snapshot. A live Ardoq pull adds only people who are new (under a team manager, unknown to the approved mapping): they are added to that manager's team. Nobody is moved between teams, and nobody is removed, until the owner confirms that Ardoq is correct and refreshes the snapshot (`tools/refresh_org_snapshot.py`). Moves, people missing in Ardoq and new people are data gaps (`orgteams.merge_live`, `mapping_diffs`, `added_people`); `collector-org` returns `differences` and `new_people` for the progress messages.

### Added
- **Override entries can take a person out of the four teams** (`"unmapped": true`, for someone whose manager is outside them): Ruslan Jabbarov (manager Daniel Tse) is no longer in Maarten Broekman's team and shows as Other (report) / Unmapped (dashboard).
- **Ardoq differences are data gaps.** `collector-org` returns `differences` (who Ardoq places in another team than the agreed mapping); the orchestrators say each one at once as `⚠ DATA GAP (Ardoq team mapping)`, the report lists each in "Data gaps" (so the leadership updates carry them), and the dashboard's team file has a "Differs from Ardoq" line. `orgteams.differences`, `override_diffs`.

## [2.0.8] - 2026-12-22

### Added
- **Sprint Dashboard: "Export to CSV" button in the JIRA Tickets section.** Downloads the tickets as shown (current filters and sort) as `IO_JiraTickets_<sprints>_<yyyymmdd_hhmm>.csv`: Key, Summary, Status, Priority, Epic, Assignee, Due date, Sprints, Updated, Change and a Jira link. UTF-8 with BOM for Excel; cells starting with `=`, `+`, `-` or `@` are neutralised. Shown only where downloads are available; left out of Export HTML.

## [2.0.7] - 2026-12-22

### Changed
- **Status report: the header link box has a "Sprint Dashboard" link** after "JIRA ScrumBoard" (the PROD dashboard, the DEV dashboard in `DEV_` runs). `brand.header_links(dashboard=...)`; the Sprint Dashboard's own header and the leadership report keep their links as they were.

## [2.0.6] - 2026-12-22

### Added
- **Temporary reporting-line overrides.** New `config/org-overrides.json` corrects the Ardoq reporting lines until Ardoq itself is fixed; `orgteams.apply_overrides` applies it to the report's team roster (live pull and bundled snapshot), to the Sprint Dashboard's team file (`dashboard-snapshot`) and to the roster embedded in the dashboard build. First entry: Karanbeer Kaur reports to Calvin Cochran (SRE Tier 2 / SRE Cloud). An entry does nothing once Ardoq already places the person under that manager; delete it then. The raw `org_teams.json` of a run stays exactly as Ardoq returned it.

- **Sprint Dashboard: the active sprint, the previous 4 and the next future sprint (labelled "- future sprint" in the Sprint filter).** The dashboard's sprint list was typed in by hand (I&O 26.49 to 26.51), so a new sprint never appeared and the default stayed on the old one. New `dashboards/sprint-retro/sprint_window.py` reads the board and rewrites the sprint list (`src/datasets/issues.json`) and the default Sprint filter (`src/params.json`) to the active sprint plus the 4 closed sprints before it; the page footer lists the same sprints. Run it, then `scope_changes.py` and `build.py`, before each publish.

### Changed
- **Sprint Dashboard: the header no longer shows "Teams from the last report run: <date>".** The teams are used exactly as before; only the date line is gone.

## [2.0.5] - 2026-12-22

### Fixed
- **Confluence calls moved to the v2 API.** Atlassian removed the v1 page, space and title-lookup endpoints (`/wiki/rest/api/content/{id}`, `/wiki/rest/api/content?title=`, `/wiki/rest/api/space/{key}` answer HTTP 410). The skills `confluence-report-page` (create the draft page: `GET /wiki/api/v2/pages/{id}`, `GET /wiki/api/v2/pages?space-id=&title=`, `POST /wiki/api/v2/pages`), `confluence-release-log` (read and update page 110166017 with `GET`/`PUT /wiki/api/v2/pages/{id}`) and `confluence-review` (page reads by id; the v1 CQL search still works) now use v2, and the `setup` Confluence check calls `/wiki/api/v2/spaces?keys=CO`.

## [2.0.4] - 2026-12-22

### Changed
- **Sprint Dashboard: no live Ardoq call.** The page no longer reads the Ardoq connector, so a viewer without it no longer sees "Couldn't load from Ardoq". Teams come from the last report run's Ardoq pull (the `orgsnap` dataset that step 3b of `run-report` refreshes), else the pull embedded at build time; the header reads "Teams from the last report run: <date>". The `org` dataset (`src/datasets/org.json`) is removed. **The refresh button is "Refresh from Jira"** and reloads Jira only.

## [2.0.3] - 2026-12-21

### Changed
- **Sprint management tab: "Questions to open the discussion" removed** from "Sprint charts" (the dashboard keeps it). "Employees without tickets" and "Tickets added or removed" are now sections 8 and 9.
- **Sprint management tab: link to the Sprint AI Dashboard** on the right of the "JIRA ScrumBoard Link" (the DEV dashboard in DEV_ runs).
- **Sprint Dashboard: overdue tickets highlighted** in the "JIRA Tickets" table: the row is tinted (same coral as the report) and the Due date cell shows an "overdue N d" badge. Overdue means open (not Done, QA or Rejected) and due before today, as in the Due status filter.
- **Daily report: saves the Ardoq team mapping in the Sprint Dashboard.** New step 3b of `run-report`: after the run, the session saves the run's live Ardoq pull (`org_teams.json`, names only) as the dashboard's `orgsnap` file, so viewers without the Ardoq connector see the last pull from the latest report. New command `ioassistant.cli dashboard-snapshot`. Writes only `datasets/orgsnap` of the dashboard artifact (PROD, or DEV for `DEV_` runs); needs the claude.ai artifact tools and edit rights on the artifact, otherwise it is skipped with one line in the summary. Never blocks the report.
- **Sprint Dashboard: teams read live from Ardoq.** The hard-coded team lists are gone. A new `org` dataset reads the "Manager Of" reports of the four team managers from the Ardoq connector, and **Refresh from Jira and Ardoq** reloads both. Viewers with a claude.ai connector named `Ardoq` get the live teams; without it the page uses the last pull from Ardoq (a saved file `orgsnap` made from a report run with `build.py --org-snapshot <run>/org_teams.json`, else the bundled roster embedded at build time) and the header says which date. New `tools/refresh_org_snapshot.py <run>/org_teams.json` saves a fresh pull as that snapshot. Not part of the plugin (the dashboard is a separate artifact); deploy with `build.py` as before.

## [2.0.2] - 2026-12-21

### Changed
- **Sprint management tab built with the Sprint Dashboard rules.** "Sprint charts" now shows the dashboard's sections for the current sprint, without its filters, tabs or buttons: Sprint at a glance (headline sentence and the tiles Delivered, In progress, Not started, Rejected, Open blockers, Carried over), Tickets by status (coloured by group), Tickets by sprints carried, Sprint burndown, Say/Do status per team (with manager), Say/Do status per Epic, Workload by person and Questions to open the discussion; "Employees without tickets" and "Tickets added or removed" stay as report-only sections. Same rules as the dashboard: QA counts as Done, Rejected is removed scope (also in the burndown), Say/Do % is Done divided by the tickets that are not Rejected. Teams still follow the Ardoq roster (SRE Tier 2/3), not the dashboard's fixed list, and "sprints carried" counts every sprint in the ticket's Sprint field. The retro board stays in the dashboard. The "JIRA tickets" table of each sprint has the dashboard's columns (Key, Summary, Status, Priority, Epic, Assignee, Due date, Sprints, Updated) plus Related tickets; the Start and Sprint columns are gone, and Done, QA and Rejected tickets are never flagged overdue.
- The `sprint-tickets` step reads `priority`, `parent` (epic), the status category, the sprint count and `updated` from Jira for these sections (same Agile call, no new token or collector). Older `data.json` files still render; Carried over shows n/a.

## [2.0.1] - 2026-12-21

### Added
- **Sprint Dashboard: contents menu, burndown and new filters.** The dashboard (`dashboards/sprint-retro/`, a Claude Data artifact, not part of the plugin) gets a contents menu on the left in the style of the report (with "Go to the top"), a Sprint burndown chart (open tickets per working day against the ideal line), a multi-select Person filter (search, select shown, clear; clicking a bar in the workload chart adds or removes a person), a "Due status" filter (Overdue, On-track approaching this week, On-track; all ticked by default) based on the ticket's Target end or Due date, and a "Due date" column in the JIRA Tickets table. Details: `dashboards/sprint-retro/CHANGELOG.md`.

### Changed
- **Sprint Dashboard wording and order.** "Tickets by epic, per status" is now "Say/Do status per Epic", "Issues" is "JIRA Tickets", "Issues by status" is "Tickets by status", "Open issues by sprints carried" is "Tickets by sprints carried"; "Workload by person" is sorted by the total number of tickets; the popup button of "Changes after start" and "Due status" is "Reset".

## [2.0.0] - 2026-12-21

### Added
- **I&O Sprint Dashboard.** The Sprint dashboard in `dashboards/sprint-retro/` (a Claude Data artifact, not part of the plugin) gets the report header and footer (AI AGENT FACTORY, SharePoint Report Archive, Confluence Parent Page, JIRA ScrumBoard and SprintDashboard links; version footer from `ioassistant.brand`), a DEV prefix on the dev build, a multi-select Status filter, "Sprints carried" and "Changes after start" filters (ground, added to and removed from the sprint after it started, from the Jira change history via `scope_changes.py`), a "Say/Do status per team" section and Say/Do % in the epic pivot, sortable columns in all three tables, and a "Last refreshed from Jira" line in Eastern time. Details: `dashboards/sprint-retro/CHANGELOG.md`.
- **Export HTML and Save SharePoint buttons.** "Export HTML" saves the dashboard as one self-contained file (`IO_SprintDashboardReport_<IOxx.xx>_<yyyymmdd>_<hhmm>.html`); "Save SharePoint" uploads the same snapshot to the PMO folder `PMO AI Agent Factory/IO Project Assistant Reports` through the viewer's own Microsoft 365 connector (never overwrites; `DEV_` prefix on the dev build).

## [1.1.29] - 2026-12-21

### Added
- **Sprint retro dashboard source in the repo.** `dashboards/sprint-retro/` holds the source of the Sprint I&O retro dashboard (a Claude Data artifact) with two environments, `prod` (branch `main`) and `dev` (branch `DEV`), a build script that refuses to build on the wrong branch, and tests (`tests/test_sprint_dashboard.py`). It is not part of the plugin: end users do not receive it and the plugin itself is unchanged. `requirements.txt` gains `fonttools` and `brotli` for the build.

## [1.1.28] - 2026-12-16

### Added
- **Network 2.0: the "MCD server ports" e-mail thread is a project resource.** `config/project-resources.json` now also links the Outlook thread "MCD server ports - playbook config attached; both sites now ready for render" (latest message, 2026-12-16) under "Project sources" and "Key project resources". Linked only; it opens in the mailbox of the user who runs the report.
- **Postgres EDB migration: the "EDB migration: new shared rebaseline" e-mail thread is a project resource.** `config/project-resources.json` now also links the Outlook thread "EDB migration: new shared rebaseline" (latest message, 2026-12-15) under "Project sources" and "Key project resources". Linked only; it opens in the mailbox of the user who runs the report.

## [1.1.27] - 2026-12-15

### Changed
- **The "GSR weekly Sync" meeting is never a source or a project resource.** The Teams collector (meeting transcript sweep, step 2i of `teams-standup-collection`) and the `collector-teams` agent ignore it, and the orchestrator drops any link to it when it merges the project links. It no longer appears in the resources of any project or in the data gaps.

## [1.1.26] - 2026-12-15

### Added
- **Network 2.0: duplicated meeting chats are linked.** Teams creates a new chat whenever a meeting invite is recreated or copied, so one meeting can have several chats. `config/project-resources.json` now also links the other chats of three Network 2.0 meetings already listed and both chats of a fourth: "Daily StandUp Sync" (4 more chats, last messages 2026-12-03 to 2026-12-15), "Net 2.0 Test Plan Discussion" (2 more), "[COR-13049] Syslog Access Device Logs" (1 more) and "Net2.0 - Backlog Triage" (2 chats), each labelled with the date of its last message (and "duplicate chat" where another chat of the meeting is newer), under "Project sources" and "Key project resources". Linked only; the run still reads just the chats in `TEAMS_NETWORK_CHAT_URL` to `_4`.

## [1.1.25] - 2026-12-14

### Added
- **A stale installed plugin stops the run, in the pre-flight.** `version-check` returns `proceed`: `false` when the installed plugin is older than PROD. `run-report` and `run-leadership-updates` check it in their pre-flight, and `orchestrator-assistant-report` and `orchestrator-leadership` check it first thing (a new step 0, "Version gate", so a direct launch of the orchestrator is covered too). A stopped run creates no folder, launches no agent and uploads and drafts nothing; the answer is the update command. Say "allow stale" in the request to run on the installed version anyway (`--allow-stale`); that run records the version gap in the report as before. A DEV build (newer than PROD), an up-to-date install and an unreadable PROD version (offline) never stop a run. Before this, the warning was only a data gap in the finished report (the 2026-12-14 report ran on 1.1.22 while PROD had 1.1.24).

## [1.1.24] - 2026-12-14

### Fixed
- **Leadership updates read the rebuilt IO Project Dashboards deck.** The deck (modified 2026-12-14) now has 12 slides with no title or overview slide, so `LEADERSHIP_DECK_SLIDES=5-9` covered only 5 of the projects. The default is now `1-12`, every slide (slide 10, Dell Servers Installation, is headed APPENDIX but is a normal project slide), `collector-sharepoint` identifies slides by project name instead of the small printed numbers (out of order, one repeated), and the missing overview slide is no longer expected.
- **New deck layout details.** The Schedule / Scope / Cost ratings are colour markers that the text conversion cannot read, so they become `null` with one gap line instead of one per project. The status `COMPLETED` is recognised (shown as Completed). Timeline milestones fill the `milestones` block; scope tickets and phase go to `notes`.
- **The daily status report reads the new deck layout too.** `sharepoint-roadmap` read mode takes the status badge as the project status (the Schedule / Scope / Cost markers are not text), reads milestones from the Timeline section, identifies slides by project name, and now also reads the Dell Servers Installation slide (headed APPENDIX, same layout) instead of skipping it. `report-generation` states the same status source.
- **Project list matches the deck.** `config/leadership-projects.json`: "Migration EOL/EOS OSs" is now "EOL/EOS Migration" with `deck_names` for its two slides (P0/P1 and P2, one card each, sharing one digest entry), and "ISARA Network Analyzer (INA)" and "Dell Servers Installation" are added. Tests pin the current deck's slide names and keep the slide range in step between `defaults.env` and `.env.example`.

## [1.1.23] - 2026-12-14

### Added
- **Network 2.0: two more e-mail thread resources.** `config/project-resources.json` now also links the Outlook threads "BGP correction after FW Port deploy" and "Port Migration matrix update for Secaucus" (latest message of each) under "Project sources" and "Key project resources". Linked only; they open in the mailbox of the user who runs the report.

## [1.1.22] - 2026-12-11

### Added
- **Network 2.0: two more e-mail thread resources.** `config/project-resources.json` now also links the Outlook threads "Access to Logs" and "SCD/MCD Port migration Matix" (latest message of each) under "Project sources" and "Key project resources". Linked only; they open in the mailbox of the user who runs the report.

## [1.1.21] - 2026-12-10

### Added
- **Postgres EDB migration: one more Teams chat and two e-mail thread resources.** `config/project-resources.json` now also links the "EDB project meeting chat" (meeting chat with transcript) and the Outlook threads "Weekly Postgres DB upgrade (v16) status" and "EDB Server + TPA status" (latest message of each) under "Project sources" and "Key project resources". Linked only; they open in the mailbox of the user who runs the report.

## [1.1.20] - 2026-12-09

### Fixed
- **Meeting transcripts are no longer skipped.** New mandatory step 2i in `teams-standup-collection`: every ended project meeting in the window (Rubrik, Network 2.0, EOL/EOS, Postgres/EDB, Go/No-Go, Program review, AI SRE) has its transcript read once, or a gap quotes the real outcome (`NOT_FOUND`, empty, error). "Not attempted / for time" is not a valid gap; the orchestrator relaunches the collector once for such gaps. Chat searches must follow `nextOffset` to the end.
- **SharePoint upload no longer fails on file-reference uploads.** `collector-sharepoint` now has Bash and computes the SHA-256 and byte count when the connector asks for a file reference instead of inline content.

## [1.1.19] - 2026-12-09

### Added
- **Stale installed plugin is reported.** New command `python -m ioassistant.cli version-check` compares the running plugin version with `plugin.json` on `main` (anonymous download, else the `gh` CLI). The orchestrator runs it at the start of a run and adds a data gap "Plugin version: installed X, PROD has Y. Update: /plugin marketplace update sectigo-io-tools, then restart Claude" when the installed copy is older; it never stops the run.
- **Marketplace version is pinned.** The plugin entry in `.claude-plugin/marketplace.json` now carries `version`. The deployment pipeline (DEV to PROD) refuses a release when it differs from `plugin.json` and re-checks it on `main` after the merge; a test keeps the two in step. Bump both on every release.

## [1.1.18] - 2026-12-09

### Added
- **HSM Project and Oracle RAC: fixed Teams chat resources.** New entries in `config/project-resources.json` (matched on "hsm" and "oracle rac"), each with its project meeting chat, shown under "Project sources" and "Key project resources". The chats are linked only; their messages are not collected.

## [1.1.17] - 2026-12-08

### Added
- **Postgres EDB: "EDB Server + TPA status" meeting chat.** Added as a third fixed project chat resource of Postgres EDB migration (`config/project-resources.json`).

## [1.1.16] - 2026-12-07

### Added
- **Postgres EDB: "EDB GO or No-GO" meeting chat.** Added as a second fixed project chat resource of Postgres EDB migration (`config/project-resources.json`).

### Changed
- **Project chats show their Teams names.** In "Project sources" (status report) and "Key project resources" (leadership report) every project chat is labelled with the chat's own Teams title instead of "<project> project chat" / "... chat 2" / "... chat 3": Network 2.0 "[Net2.0] Planning session", "MicroAge/Sectigo-Network 2.0 Daily StandUp Sync", "[COR-13049] Network2.0 - Syslog Access Device Logs" and "Net 2.0 Test Plan Discussion" (UAT); Postgres EDB "EDB Internal Team"; EoL OS management "[EOL/EOS OS upgrade] Weekly sync", "Tech Debt" and "I&O InfoSec - Tech Debt Weekly Sync"; AI SRE Observability POC "AI POC Observability Bi-Weekly Update" (`config/project-resources.json`; only the labels changed, the links are the same).

## [1.1.15] - 2026-12-04

### Added
- **Network 2.0 links and reads the email thread "Net 2.0 Test Plan Discussion (yyyy/mm/dd)".** Second resource of kind `email` in `config/project-resources.json` (the 2026/12/02 message; shown under "Outlook emails" in "Project sources" and "Key project resources"; the link opens only in the mailbox of the user who runs the report). The Outlook step (skill `teams-standup-collection`, step 2e) also reads the messages with that subject whose date is in the window and reports them under Network 2.0 as `test plan email <yyyy-mm-dd>`.
- **AI SRE Observability POC reads its Outlook status thread.** The Outlook status email source (skill `teams-standup-collection`, step 2e; agent `collector-teams`) now also accepts the subject `AI SRE POC Observability Status Update (<yyyy/mm/dd>)`, for example `AI SRE POC Observability Status Update (2026/12/04)`. This subject has no "Project Status" wording, so step 2e runs a second search on `"AI SRE POC Observability"`. The emails are reported under "AI SRE Observability POC" (notes `status email <yyyy-mm-dd>`, listed under `sources.status_emails` and "Outlook status emails" in "Project sources") next to the project chat and transcript notes.

## [1.1.14] - 2026-12-03

### Changed
- **The program management deck is now "IO Project Dashboards" (from 2026-12-03).** It replaces the old "I&O Project Roadmap" deck. `LEADERSHIP_DECK_URL` (`config/defaults.env`, `.env.example`) points to `Presentations/IO_Project_Dashboards.pptx` on the IOProjectTeam site, the SharePoint collector and the leadership pipeline read `IO_Project_Dashboards.pptx` (skill `sharepoint-roadmap`), and the deck is called "IO Project Dashboards" in the reports, agents, skills and docs. The slide range (`LEADERSHIP_DECK_SLIDES`, `config/leadership-projects.json`) is unchanged; adjust it if the new deck has a different layout.

### Added
- **The Management/Program review chat and transcript are read.** The Teams meeting chat `19:meeting_NTlmZDZhMWEtZTRhOS00OWVhLTkyMjItYTczZTc4N2Q0NjI0@thread.v2` (`TEAMS_PROGRAM_REVIEW_CHAT_URL`) and its meeting transcripts are a new source of the Teams collector (skill `teams-standup-collection`, step 2g). The review covers the whole program, so it has no project of its own: what it says is reported under each project it names (notes marked `program review chat` / `program review transcript`, URL under `sources.program_review_chat_url`), and a conflict with another source goes to the gaps.
- **New project "AI SRE Observability POC" with its project chat.** The Teams meeting chat `19:meeting_NDY0NTFkZjktYmRlZS00ZWQzLThkZGItMzc4YmIxOTc2MDMx@thread.v2` (`TEAMS_AI_SRE_CHAT_URL`) and its meeting transcripts are read by the Teams collector (step 2h; notes marked `ai sre chat` / `ai sre transcript`, URL under `sources.ai_sre_chat_url`). The chat is listed as "AI SRE Observability POC project chat" in `config/project-resources.json` (match word `observability`, the word that already links the project to "AI POC Observability" on the roadmap deck in `config/leadership-projects.json`), so it is shown under "Project sources" (status report) and "Key project resources" (leadership report).

## [1.1.13] - 2026-12-02

### Added
- **Network 2.0 has a fourth project chat: UAT testing planning.** The Teams meeting chat `19:meeting_YzY3ZWY5MDktOGU3Yi00ZmE5LWI3OTUtZjUyOGUyZmVhYTMx@thread.v2` (`TEAMS_NETWORK_CHAT_URL_4`) is read like the other Network 2.0 chats (skill `teams-standup-collection`, step 2f; notes marked `network chat 4`, URL under `sources.network_chat_url_4`, with a focus on UAT scope, schedule, owners, environments and entry/exit criteria) and is listed as "Network 2.0 UAT testing planning chat" in `config/project-resources.json`.

## [1.1.12] - 2026-12-01

### Added
- **Network 2.0 has a third project chat.** The Teams meeting chat `19:meeting_NThjNmI5YzktOWZkMy00MGQzLWFhMTMtNzkxMjA5OWRjNTM5@thread.v2` (`TEAMS_NETWORK_CHAT_URL_3`) is read like the other two Network 2.0 chats (skill `teams-standup-collection`, step 2f; notes marked `network chat 3`, URL under `sources.network_chat_url_3`) and is listed as "Network 2.0 project chat 3" in `config/project-resources.json`.
- **Network 2.0 links and reads the email thread "Man outputs for migration".** New resource kind `email` in `config/project-resources.json` (shown under "Outlook emails" in "Project sources" and "Key project resources"; the link is the Outlook web link, so it opens only in the mailbox of the user who runs the report). The Outlook step (skill `teams-standup-collection`, step 2e) also reads the newest message of the thread for the window and reports it under Network 2.0 as `migration email <yyyy-mm-dd>`.

## [1.1.11] - 2026-11-30

### Added
- **Network 2.0 reads the MicroAge status email thread.** The Outlook status email source (skill `teams-standup-collection`, step 2e) now also accepts subjects of the form `<name>: Project status (yyyy/mm/dd)`, so `MicroAge/Sectigo-Network 2.0: Project status (2026/11/30)` is collected next to `NETWORK 2.0 - Project status (...)`. Both threads are one project ("Network 2.0"); notes are marked per thread and the newest status date across both is the current state.

## [1.1.10] - 2026-11-27

### Added
- **Postgres EDB migration has fixed resources.** `config/project-resources.json` now has an entry for the project (match words `postgres`, `edb`) with its Teams project chat 3 (the thread already collected as `TEAMS_EDB_CHAT_URL_3`), shown under "Project chats" in "Project sources" (status report) and "Key project resources" (leadership report).
- **Network 2.0 links the MicroAge SharePoint folder** "Network 2.0 - Arista and Palo Alto / CLIENT SHARE ONLY" (site SectigoInc on the MicroAge tenant) in its SharePoint resources. It is only shown as a link; the SharePoint collector does not read it.

## [1.1.9] - 2026-11-24

### Changed
- **Rejected tickets are not "active".** In "Jira tickets for this project (active)" a ticket with status Rejected (for example COR-6126) is now left out like Done, Closed, Resolved and Complete, and the note under the table says "N closed, done or rejected tickets are not listed". Sprint charts, workload and overdue highlighting are unchanged.

### Fixed
- **A project anchored on a Jira initiative now shows all its epics and their tasks.** The Jira collector (skill `jira-project-review`, step 1) now treats the project's fixed initiative from `config/project-resources.json` (for example SI-5 "EOL servers") as an anchor: every epic linked to it, and each epic's tasks, are returned, so "Project sources" lists all of them (for EoL OS management seven epics, not two) and "Jira tickets for this project (active)" includes their tasks. Epics in the project's `exclude` list stay out.

## [1.1.8] - 2026-11-24

### Fixed
- **A project's Jira ticket list now includes its sub-epics and their tasks.** The Jira collector (skill `jira-project-review`, step 1) only took the direct children of a project's IOSP epic. Many projects keep their work in COR sub-epics that are tied to the project epic by a "relates to" link, with the tasks under those epics, so "Jira tickets for this project (active)" was nearly empty. Example: Network 2.0 (IOSP-477) showed 7 tickets while Jira has 42 active ones (epics COR-12184 to COR-12190 and COR-12223, and their 34 tasks). The collector now follows the links from the project epic to other epics and takes each linked epic and its children (one level down), paged until the last page; this also applies to the always-included Rubrik DR backup and Postgres EDB epics.

## [1.1.7] - 2026-11-24

### Added
- **Network 2.0 has a second Teams project chat** ("Network 2.0 project chat 2") in its fixed resources (`config/project-resources.json`), shown with the first one under "Project chats" in "Project sources" (status report) and "Key project resources" (leadership report).
- **Both Network 2.0 project chats are now collected**, messages and meeting transcripts, by the Teams collector (skill `teams-standup-collection`, step 2f). Both are read for the whole window (`TEAMS_NETWORK_CHAT_URL`, `TEAMS_NETWORK_CHAT_URL_2` in `config/defaults.env`); notes are marked `network chat`, `network chat 2` and `network transcript`, and the chat URLs are reported under `sources` as `network_chat_url` and `network_chat_url_2`.

## [1.1.6] - 2026-11-17

### Changed
- **"What's next" is a table, sorted by due date, with overdue items highlighted** (status report, "Project updates (summary)" of each project). Columns: **Due date | Action | Responsible | Jira ticket**. The action items appear earliest due date first (for example 11/13, then 11/19, then 11/24); items without a date come last in the order they were given, and items due the same day keep their order. `due` is read as `yyyy-mm-dd` (a time part is ignored) or `mm-dd` / `mm/dd` (this year, or next year when that date is more than 180 days before the report day); free text such as "next week" is shown as written and counts as no date.
- **Overdue items are highlighted** like overdue Jira tickets: coral row and an "overdue N d" tag in the Due date cell. An item is overdue when its due date is before the report day (the end of the analysis window); due on the report day is not overdue.
- **Jira tickets get their own column.** A key-only parenthetical at the end of an action, such as "(COR-12185 and COR-12195)", moves out of the Action text into the Jira ticket column as links; a key written inside the sentence stays there and is listed in the column too. No ticket shows "n/a".
- **"Risks" now comes above "What's next"** in the project summary.

## [1.1.5] - 2026-11-14

### Added
- **Outlook status emails are listed in "Project sources"** (status report). When a run used the `<PROJECT> - Project Status (yyyy/mm/dd)` emails of a project (`links.email` in `data.json`), its card shows an "Outlook status emails" group with a link to each email, placed before the Jira strategic initiative and Planner groups. Projects without such emails get no group.

## [1.1.4] - 2026-11-13

### Added
- **Outlook project status emails are now a source** for every project, not only Rubrik. The Teams collector (skill `teams-standup-collection`, new step 2e) searches Outlook for subjects `<PROJECT NAME> - Project Status (yyyy/mm/dd)` (for example `NETWORK 2.0 - Project status (2026/11/13)` and `EOL OS Management - Project Status (2026/11/12)`), keeps those whose subject date is inside the analysis window, reads each in full and adds status, dates, owners, risks and asks to the project's notes, action items and risks (notes marked `status email <date>`). `NETWORK 2.0` is matched to "Network 2.0" and `EOL OS Management` to "EoL OS management" (the same project as the EoL chats); any other name becomes its own project and is reviewed by the Jira and Confluence collectors. `RUBRIK` emails stay in step 2b. A rating stated in an email is quoted in the notes but does not set the project `status` (the roadmap deck still comes first); conflicts with other sources go to `gaps`. New output field `sources.status_emails`.

## [1.1.3] - 2026-11-12

### Added
- **EoL OS management project chat is now collected** by the Teams collector (skill `teams-standup-collection`, step 2d), not only linked. The old chat is read for dates before 2026-11-12 and the new chat from 2026-11-12 (`TEAMS_EOL_CHAT_URL`, `TEAMS_EOL_CHAT_URL_NEW`, `TEAMS_EOL_CHAT_NEW_FROM` in `config/defaults.env`); a window that spans the date reads both. The new chat is also listed as "EoL OS management project chat 3" under "Project chats" in `config/project-resources.json`.

### Changed
- **EoL OS management has a fixed SharePoint source:** the folder "Upgrading Gentoo to Debian". It is shown under "SharePoint" in "Project sources" (status report) and "Key project resources" (leadership report), and the SharePoint collector reads it for EoL (`sharepoint-roadmap`, step 3b). `config/project-resources.json` accepts a new link kind `sharepoint`. The folder is removed from EoL's `exclude` list (added in 1.1.2); OS Lifecycle management still gets it from a run as before.

- **The upload copy now lists every active ticket** (it was capped at the first 20 per project, with a "left out of this copy" note), and every overdue ticket in "Jira task updates needed". The copy still leaves out the embedded fonts and the logo, so it is about 250 KB for a typical run (the full report is about 800 KB; the 1 MB inline limit of the connector upload is unchanged). `report.COMPACT_TICKET_CAP` is now `None`; set it to a number (20 gave about 170 KB) to cap tickets again if uploads fail on size.

## [1.1.2] - 2026-11-11

### Changed
- **EoL OS management no longer shows the Debian OS lifecycle management links** that a run found for it (Jira epic IOSP-806, Confluence "OS Lifecycle management" and "OS lifecycle mngmnt roadmap", SharePoint folder "Upgrading Gentoo to Debian"). `config/project-resources.json` entries have an optional `exclude` list of URLs that are dropped from what a run finds for that project, in the status report ("Project sources") and the leadership report ("Key project resources").

## [1.1.1] - 2026-11-10

### Changed
- **EoL OS management** has a second Teams project chat in its fixed resources (`config/project-resources.json`), shown with the first one under "Project chats".
- **RM tickets with status Success count as Done** in the status report (done counts, workload charts, burndown, overdue highlighting and the active-ticket lists). Other spaces are unchanged.

## [1.1.0] - 2026-11-09

### Added
- **Fixed project resources.** New `config/project-resources.json` and module `resources.py`: links that are added to a project on every run, matched by key words in the project name (whole words, case-insensitive). Shown in "Project sources" of the status report and in "Key project resources" of the leadership report, merged with what the run finds (a link with the same URL is shown once). Two new groups appear only for projects that have them: "Jira strategic initiative" and "Planner". Configured for **Network 2.0** (Jira epic IOSP-477, Confluence, Teams project chat, Planner), **EoL OS management** (strategic initiative SI-5, Confluence, Teams project chat) and **OS Lifecycle management** (Jira epic IOSP-806, Confluence, Planner; matches "OS lifecycle" and "Debian").
- **"What's next"** group in "Project updates (summary)" of each project in the status report, above "Risks": the project's action items with owner and due date (mm/dd). A project with no action items shows no group.

### Changed
- Status report, "Project sources" is laid out in two columns, in the order Jira epic(s), SharePoint, Confluence, Project chats; the labels match the leadership report (SharePoint, Confluence, Project chats).
- **Sprint management** covers two more Jira spaces, CITN (Corporate IT Network Team) and DBA. The board filter already included them, so no collection change was needed; the skill, agent and guide text now say so. The section "Employees without tickets assigned in sprint" is now "Employees without tickets assigned in sprint (IOSP, COR, CITN, DBA)".
- Leadership report header: the title is white and the word LEADERSHIP is underlined and highlighted (it was red).
- Leadership report: projects Paused by the proposal (or by the deck when the proposal gives no status) are listed last in the contents, at a glance and in the cards.

## [1.0.0] - 2026-11-07

### Added
- New pipeline **IO Projects Leadership Updates** (skill `run-leadership-updates`, agent `orchestrator-leadership`): regular update of the leadership project deck. It reads the main IO Project Assistant reports of the analysis period (default the last 7 days, `LEADERSHIP_PERIOD_DAYS`) and the I&O Project Roadmap deck (project slides 5-9, `LEADERSHIP_DECK_URL` / `LEADERSHIP_DECK_SLIDES`), and writes a report `IOProjectLeadershipUpdates_<yyyymmdd>_<hhmm>.html` (New York time) in the style of the main report: summary tiles, projects at a glance, contents rail, and the tabs "Project updates", "Sources" and "Data gaps". Each project card has the key changes of the period, then the deck's previous information on the left beside a proposal for the new statuses and text on the right (new and superseded bullets marked, with the reason), then the key project resources in two columns (Jira epics, Confluence, SharePoint, project chats, other links). At risk is orange, Off track red; the header title is red and the DEV tag off-white (`brand.banner` has optional `title_color` and `dev_color`; the other reports are unchanged). The deck is only read, never changed.
- The report is uploaded to the SharePoint report folder (next to the main report), a Confluence draft page `TEST: IO Projects Leadership Updates <yyyymmdd> <hhmm> (Draft)` is created under PMO AI Agent Factory > IO Project Assistant, and an unsent Outlook draft `IO Projects Leadership Updates <yyyymmdd> <hhmm>` is created (To `LEADERSHIP_EMAIL_TO`, default pmo@sectigo.com; CC the user). `continue from upload <RUN_ID>` resumes after a manual upload.
- The leadership run has its own **spending report** with the same rules as the main report: `usage.json` records model, tokens and seconds for every agent run (the orchestrator's own tokens are filled in by `run-leadership-updates` afterwards, which also refreshes the SharePoint copy), it is rendered by the existing `spend` command, uploaded next to the report (`<RUN_ID>_spending.html`) and linked from the Outlook draft and the Confluence page ("Spending report:" line, same place as in the main report's template). Its header reads "I&O PROJECTS LEADERSHIP UPDATES run - SPENDING" (the main report's spending header is unchanged).
- New commands `python -m ioassistant.cli leadership-collect <run folder> --from <ISO> --to <ISO>` (deterministic digest of the main reports per deck project, `reports.json`) and `leadership-report <data.json> [--compact]`; `email` and `confluence` build the leadership bodies when the run folder is a leadership run. Module `leadership.py`; project name matching between the deck and the main reports in `config/leadership-projects.json`.
- `collector-sharepoint` has a read-only **deck mode** (`sharepoint-roadmap` skill) that returns the deck's project slides with RAG letters, PM/TL and all text blocks, including Accomplishments (the status report's read mode still skips them).

### Changed
- `emaildraft.footer_block()` holds the footer shared by the Outlook draft and the Confluence page (output unchanged).
- The orchestrator agents follow one naming pattern: `orchestrator` is now `orchestrator-assistant-report` (launch it as `ioproject-assistant:orchestrator-assistant-report`) and the new `leadership-orchestrator` is `orchestrator-leadership`.
- The collector agents follow the same pattern: `confluence-collector`, `jira-collector`, `org-collector`, `sharepoint-collector` and `teams-collector` are now `collector-confluence`, `collector-jira`, `collector-org`, `collector-sharepoint` and `collector-teams` (launch them as `ioproject-assistant:collector-<name>`).

## [0.5.16] - 2026-11-05

### Changed
- `docs/PLUGIN_GUIDE.md` is updated to describe 0.5.15 (current version and changes table).

## [0.5.15] - 2026-11-04

### Changed
- The default "To" list of the Outlook draft (`REPORT_EMAIL_TO` in `config/defaults.env`, also in `.env.example`) now includes cody.bredendick@sectigo.com.
- The `confluence-release-log` skill states the real title of the parent page ("PMO AI Agent Factory: IO Project Assistant") and says that the page id and space are what identify the page.

## [0.5.14] - 2026-11-03

### Added
- New agent `release-log-publisher` (skill `confluence-release-log`) keeps a "RELEASE LOG" section at the end of the Confluence page PMO AI Agent Factory > IO Project Assistant (page 110166017). It lists the versions deployed to PROD, newest first, as a table with Version, Date and the list of changes, taken from the dated sections of `CHANGELOG.md` on `main` (sections still "in development" are never listed). The first run adds the section at the end of the page, later runs replace only that section; the rest of the page is untouched, an unchanged log is not published again, and the page body before the update is saved to `output/release-log/page_before.xhtml`. It is run by the maintainer from the repository after a release and is not part of `run-report`. New command `python -m ioassistant.cli release-log CHANGELOG.md [--page-body FILE] [--out FILE]` renders it.

## [0.5.13] - 2026-11-03

### Changed
- Daily Ops StandUp transcripts: for standups from 2026-10-27 (the "Daily Ops Standup (New)" meeting) the primary source is the meeting's own transcript, read through the calendar event's `meetingTranscriptUrl` for each day, not the "Daily Ops Standup_<yyyymmdd>" email. The emails are used only for standups before 2026-10-27. A day whose transcript cannot be read is a data gap and the chat is used for it. The old "organizer only, once per run" limit no longer applies to the new meeting (an attendee who is not the organizer can read it).

- The Sprint management "JIRA tickets" tables (current and past sprints) have the same columns as "Jira tickets for this project (active)": Ticket #, Ticket name, Status, Sprint, Responsible, Start, End, Related tickets (the old Due column is now End). Tickets that are not done and past their End date are highlighted with "overdue N d", as in the project tables. `sprint-tickets` now also reads Target start / Start date and the issue links from Jira (Start and Related tickets); links to tickets of any Jira project are listed, after the ones the Jira collector recorded. Ticket keys in this table are now links.

### Added
- The Outlook draft and the Confluence report page have a new line right after "Folder: IO Project Assistant Reports": "Confluence parent page: PMO AI Agent Factory", linking to the parent page (https://sectigo.atlassian.net/wiki/spaces/CO/pages/110166017/PMO+AI+Agent+Factory+IO+Project+Assistant).

## [0.5.12] - 2026-11-02

### Fixed
- The report no longer shows an ended sprint as the current one. Jira keeps a sprint "active" until someone closes it and the next sprint "future" until it is started, so on the Monday after a sprint ended the report still showed the old sprint (I&O 26.44 instead of I&O 26.45). The current sprint is now the one whose dates cover the report day: `sprint-tickets` makes the next sprint (even one not started yet) current when the sprint in `data.json` has ended, moves the ended sprint to the past sprints and adds a line to the Data gaps ("Current sprint: ... ended ... but is still active in Jira; the report uses ..."). When Jira has no dates for the next sprint, they are assumed from the previous one (same length, one week later) and the note says so. `sprint-changes` can read a sprint that has not started, and the Jira collector instructions state the same rule.

### Added
- "Sprint at a glance" opens with a link to the sprint's tickets in Jira, "JIRA Tickets Link: Active sprint I&O 26.45" (the same Jira ticket list the "JIRA tickets" section links to).

### Changed
- The Outlook draft now has a default "To" list (the PMO mailbox and the project leads) instead of no recipients. It comes from `REPORT_EMAIL_TO` in `config/defaults.env` (addresses separated by `;`; a `.env` in the working folder overrides it; empty means no "To"). CC is unchanged and the draft is still never sent.

## [0.5.11] - 2026-11-02

### Changed
- The Sprint charts section "Employees without tickets assigned in sprint" is now "Employees without tickets assigned in sprint (IOSP, COR)".

## [0.5.10] - 2026-10-30

### Changed
- The per-project subsection "Report sources" (the source counts) is removed; "Project sources" now sits directly before "Jira tickets for this project (active)", which is section 4.

## [0.5.9] - 2026-10-29

### Changed
- The per-project section "Jira tickets for this project" is now "Jira tickets for this project (active)" and lists only active tickets (not closed, done, resolved or complete), epic first, in the full report as well as the upload copy. A note under the table says how many closed or done tickets are not listed; the upload copy still shows at most the first 20 active tickets and says how many more are left out.

- Per-project sections are reorganised. "Project meeting chats", "Project SharePoint folder" and "Project Confluence page" are now one section "Project sources" (meeting chats, SharePoint folder, Confluence page and a link to the project's Jira epic, or epics when there are several), placed before "Report sources" (the former "Project sources": which sources the report used). Jira tickets is now section 5.
- "Jira tickets for this project (active)" opens sorted by sprint, ascending (numbers in the name compare by value, tickets without a sprint come last, epic first inside a sprint); the Sprint header shows the order and still toggles on click.

- "Tickets added or removed from the sprint (day 2 onward)" is now "Tickets added or removed from the sprint (during analyzed period)". The rule changed with the title: `sprint-changes` keeps every add or remove made inside the run's analysis window (start and end included, America/New_York), whatever the sprint day, and a ticket created straight into the sprint inside the window counts as added by its creator. The sentence above the table names the period ("During the analyzed period (10/27 - 10/29): N added, M removed."). Without a window in `data.json` the command falls back to the old day-2 rule.

### Added
- "Sprint burndown chart" is section 2 of the Sprint charts (the others move down by one; "Tickets added or removed from the sprint" is now section 7): open sprint tickets at the end of each working day against the ideal line, as a line chart with a data table and a one-line reading ("1 of 4 tickets open at 10/28, 1 ticket ahead of the ideal line"). A done ticket counts from its Jira resolution date, which `sprint-tickets` now reads (`resolved` on each sprint ticket); one without a date counts as done on the report day only, and the note says how many. Scope is the tickets in the sprint now: tickets added or removed during the sprint are not reflected. The chart ends on the report day (the end of the analysis window).
- Overdue tickets are highlighted. In "Jira tickets for this project (active)" a ticket whose End (Due) date is before the report day gets a coral row and an "overdue N d" tag on its End date (the tag says it in words, so colour is not the only signal). The report day is the end of the run's analysis window, so a report always shows what was overdue when it was built.
- "Jira task updates needed" gains a table "Tickets past their due date (update the date, or close the ticket)": the project's active tickets that are overdue, most overdue first (the upload copy shows the first 20 and says how many are left out), and "Existing tickets to change" now has a Due column. "No Jira updates identified." appears only when there is nothing to change, create or chase.

## [0.5.8] - 2026-10-29

### Changed
- The Outlook draft and the Confluence page now open with the analysis period: "The latest I&O project status report is on SharePoint: period from yyyy/mm/dd till yyyy/mm/dd hh:mm" (America/New_York, taken from the run's `window`; without a window the line stays as before).

### Added
- Postgres EDB migration: two more Teams chats are read every run and reported under the same project (`TEAMS_EDB_CHAT_URL_2`, `TEAMS_EDB_CHAT_URL_3` in `defaults.env` and `.env.example`). Notes say which chat they came from (`edb chat`, `edb chat 2`, `edb chat 3`), and a chat that cannot be read is a named data gap that does not block the others.

## [0.5.7] - 2026-10-28

### Fixed
- A blocked SharePoint upload no longer leaves a half-finished run. The main report is uploaded first (the spending report only if it succeeded), a denial is not retried, and the result gives the path for a manual upload. After a manual upload, `/ioproject-assistant:run-report continue from upload <RUN_ID>` creates the Outlook draft and the Confluence page without re-running the pipeline.
- The spending report on SharePoint never had the orchestrator's figures: it was uploaded before they were known, and only the local copy was updated. `run-report` step 3 now also rebuilds the compact `upload/` copy and, when the main report is on SharePoint, replaces only `<RUN_ID>_spending.html` there with the final figures (a narrow replace mode in the SharePoint skill; a denied refresh is not retried).
- A resume run (`continue from upload`) skipped the spending step, so its `orchestrator (resume)` row stayed at 0 tokens. `spend` has `--orchestrator-row` to fill that row without touching the first run's `orchestrator` row, and the skill now runs step 3 for resume runs.
- `spend` run with a bare `usage.json` from inside the run folder wrote `_spending.html` (empty run name). The path is now resolved first.
- A `~/.ioassistant/secrets.env` saved with a byte-order mark (Notepad can do this) made the first line unreadable: the first key was never loaded, and sourcing the file in the shell printed that line, token included, into the transcript. `sprint-changes` now reads the file as `utf-8-sig`, and `setup` strips a BOM after the user saves the file.

### Added
- `/ioproject-assistant:setup` asks once whether to approve the SharePoint report upload automatically. The default is no (each run asks); on a yes it adds `mcp__claude_ai_Microsoft_365__sharepoint_upload_file` to the user's own `permissions.allow` through the `update-config` skill, after explaining that the rule covers SharePoint uploads from any project. The plugin guide (B7, B8, B11) describes it, including the IT option through managed settings.
- `run-report` pre-flight checks folder access: it lists `output/` and reads the plugin's `config/defaults.env` before the run. When Claude's setting blocks reads outside the working directories it stops in seconds and tells the user to type `/add-dir <folder>`, instead of failing at the upload after a 30-minute run. The blocked-upload message gives the same hint.

## [0.5.6] - 2026-10-27

### Fixed
- The sprint ticket step failed with "data.json has no current sprint id" because the Jira agent did not return the Agile sprint ids, and runs needed a hand-edited `data.json`. The Jira skill and report schema now require `sprint.id` and `past_sprints[].id`, and `sprint-tickets` looks a missing id up on board 318 by sprint name before reading the tickets.

## [0.5.5] - 2026-10-27

### Fixed
- Jira tickets in the Rubrik project (and every IOSP ticket) showed no start/end dates: the collector read "Start date" and "Due date", but IOSP tickets keep their dates in "Target start" / "Target end". Both the collector and the sprint ticket list now read Target start/end first and fall back to Start date/Due date.
- The spending report showed 0 tokens and $0 for the orchestrator. `ioassistant.cli spend` now takes `--orchestrator-tokens` and `--orchestrator-seconds`, which write the orchestrator's own Agent result figures into `usage.json` before rendering; the run-report skill makes this step mandatory.

## [0.5.4] - 2026-10-27

### Fixed
- The report folder is now set explicitly (`SHAREPOINT_REPORT_FOLDER_URL` in `defaults.env` and `.env.example`) and the upload finds it by path, not by an exact-name search that returned nothing. A first PROD run on 2026-10-27 uploaded the spending report but the main report upload was blocked, so no Outlook draft or Confluence page was created. The Confluence parent (page 110166017) and SharePoint folder (`PMO AI Agent Factory/IO Project Assistant Reports`) are the 0.5.3 locations and are unchanged.
- "Existing tickets to change" suggested comments that the ticket description already contained (for example IOSP-1341 and IOSP-1342, created from the same standup). The Jira collector now also returns each ticket's `created` date and `description`, and the orchestrator skips comment suggestions the description already covers or that only repeat the standup a new ticket was created from.

## [0.5.3] - 2026-10-27

### Changed
- Report locations moved. Confluence report pages are now created under PMO AI Agent Factory > IO Project Assistant (space CO, page 110166017, https://sectigo.atlassian.net/wiki/spaces/CO/pages/110166017/PMO+AI+Agent+Factory+IO+Project+Assistant). Reports are uploaded to the SharePoint folder `PMO AI Agent Factory/IO Project Assistant Reports` on site IOProjectTeam. Header links, email draft and Confluence body use the new locations.

### Added
- Daily Ops StandUp: the new standup chat is read for standups from 2026-10-27 (`TEAMS_STANDUP_CHAT_URL_NEW`); earlier standups stay on the old chat.
- Postgres EDB migration: the project Teams chat (`TEAMS_EDB_CHAT_URL`) and the Jira epic IOSP-955 are read every run.

## [0.5.2] - 2026-10-26

### Fixed
- The sprint ticket lists could be incomplete: the Jira agent returned 30 of the 79 tickets in sprint I&O 26.44 (for example COR-12052 was missing), so the sprint charts and team workload undercounted. A new `sprint-tickets` command (`sprinttickets.py`) now reads every ticket of the current sprint and of each open past sprint from Jira, pages through all results and fails when the count does not match the sprint total. The orchestrator runs it after `data.json` is written; on failure it adds a "Sprint tickets: ..." gap and keeps the collector's list.

### Changed
- Guide: Jira Cloud connection and `DEV_` run prefix documented, release examples use 0.5.2, version history added (C8).

## [0.5.1] - 2026-10-26

### Changed
- Confluence moved to Confluence Cloud (https://sectigo.atlassian.net/wiki/, space CO). It uses the same `JIRA_EMAIL` + `JIRA_API_TOKEN` as Jira (basic auth), so `CONFLUENCE_API_TOKEN` is no longer needed. REST calls use `/wiki/rest/api/...`; the ITSM Freshservice parent page is https://sectigo.atlassian.net/wiki/spaces/CO/pages/94177160/ITSM+Freshservice.

## [0.5.0] - 2026-10-26

### Changed
- Jira moved to Jira Cloud (https://sectigo.atlassian.net/, same ticket keys). Authentication is now the Atlassian account email plus an API token (basic auth) instead of a Bearer personal access token: add `JIRA_EMAIL` next to `JIRA_API_TOKEN` in `~/.ioassistant/secrets.env` (the setup skill asks for both).
- The I&O Scrum board is board 318 (was 485); the report's JIRA ScrumBoard links, the sprint-changes section and the Jira collector instructions use it. The collector uses `/rest/api/2/search/jql` (the old search endpoint is gone on Cloud) and the Sprint field `customfield_10020`.

## [0.4.5] - 2026-10-26

### Fixed
- The report and spending report footer showed a stale version (0.3.2); it now shows the release version, and a test keeps it in step with `plugin.json`.

## [0.4.4] - 2026-10-26

### Changed
- Release of the 0.4.3 changes through the deployment pipeline. 0.4.3 reached `main` through pull request #1, so it has no tag or release.

## [0.4.3] - 2026-10-26

### Changed
- Plugin guide updated. The plugin itself is unchanged from 0.4.2.
- `output/` (local report runs) is no longer tracked in git and is listed in `.gitignore`.

## [0.4.2] - 2026-10-23

### Added
- Deployment pipeline "Deployment from DEV to PROD" (GitHub Actions): checks DEV, moves `main` (PROD) to it, tags the release and publishes a GitHub Release with the packaged plugin. Maintainer tooling only: the plugin itself is unchanged from 0.4.1.

## [0.4.1] - 2026-10-23

### Added
- "Tickets added or removed from the sprint (day 2 onward)" in Sprint charts: date, ticket, status, responsible and who made the change, from the Jira change history (new `sprint-changes` CLI command, run by the orchestrator; a ticket created straight into the sprint counts as added by its creator). Omitted, with a data gap, when Jira cannot be read.
- "JIRA Tickets Link: Sprint <name>" at the top of the current and past sprint subsections (Jira issue navigator for that sprint).
- Total rows in Tickets by status and Tickets by team, an Unassigned row in Tickets by team and Tickets by employee (the totals now equal all sprint tickets), and the team name next to each employee.

### Changed
- Sprint tickets and the status chart follow the workflow order: Backlog, To Do, In Progress, QA, On Hold, Unassigned, Done (other statuses after Done).
- "Engineers without tickets assigned in sprint" is now "Employees without tickets assigned in sprint", has a Manager column, no longer counts managers as employees, and comes before Tickets by employee.

## [0.4.0] - 2026-10-23

### Added
- Sprint charts (Sprint management tab): at-a-glance tiles, tickets by status (workflow order: Backlog, To Do, In Progress, QA, On Hold, Unassigned, Done), tickets by team, tickets by employee, and "Engineers without tickets assigned in sprint" (with the team manager).
- Teams (DBA, Network, SRE Tier 2, SRE Tier 3, Other) follow the reporting lines in Ardoq, not the roadmap deck: bundled Ardoq MCP server (`.mcp.json`), new `org-collector` agent that refreshes the roster, and a bundled snapshot `config/org-teams.json` used (and flagged as a data gap) when Ardoq is not signed in. The setup skill has an Ardoq sign-in step.
- Sprint management tab starts with a JIRA ScrumBoard link, then "Sprint charts" and "JIRA tickets" sections.
- Contents rail on the status report, with a "Go to the top" link.
- Tabs under the Collapse/Expand buttons: Projects, Operations, Sprint management and Data gaps (Sprint status and Data gaps moved into their tabs).
- Spending report totals row, footer links, sprint column and sprint subsections.
- Runs from the `DEV` branch use the `DEV_` file-name prefix and show a red "DEV:" before the report title.
- This changelog.

### Changed
- Report and spending file names use America/New_York time for `hhmm`.
- Middle dots are written as entities in the compact build.

## [0.3.2] - 2026-10-20
- Release 0.3.2 (see git history for details).

## [0.3.1] - 2026-10-19
- Release 0.3.1 (see git history for details).
