# Changelog

Dashboard changes only; the plugin has its own `CHANGELOG.md` at the repo root.

## [Unreleased]
### Added
- Two environments: `prod` (branch `main`, the live artifact) and `dev` (branch `DEV`, a second artifact with a DEV badge and a "(DEV)" title). `build.py --env prod|dev` writes `dist/<env>/` and stops when the checked-out branch does not match.
- Dev page: red "DEV:" in front of the title, in the style of the DEV reports of the assistant (the exports do not carry it).
- Header links as in the IO Project Assistant report: AI AGENT FACTORY, SharePoint Report Archive Link, Confluence Parent Page, JIRA ScrumBoard, plus SprintDashboard: the dashboard itself, the dev artifact in the dev build (branch DEV) and the prod artifact in the prod build (branch main); the keyed share links (`?sk=`) are `shareUrl` per environment in the git-ignored `config.local.json` (without it the plain artifact `url` of `config.json` is used, which opens for the owner only).
- Version footer as in the report (AI AGENT FACTORY: IO Project Assistant, Version, Author, User-Guide, GitHub, sectigo.com, copyright). `build.py` takes both blocks from the plugin's `ioassistant.brand`, so the version follows each plugin bump after a rebuild.
- "Last refreshed from Jira: <date, time, zone>" under the sprint dates line of the header, in Eastern time (EST in winter, EDT in summer). It is the time the Jira call last finished, stamped on the loaded issues, so it moves with every refresh (it shows "updating…" while the load runs).
### Changed
- Page header reads "Sprint Dashboard: I&O 26.51" (was "Sprint I&O 26.51 retro"), with "DEV: " in front on the dev page; the artifacts are named "I&O Sprint Dashboard" (prod) and "I&O Sprint Dashboard (DEV)" (dev).
- Issues table: every column header sorts on click (ascending, descending, then back to the default order); keyboard works too (Tab, Enter or Space). Status sorts in lifecycle order, Priority from Blocker down, Updated by date, Sprints numerically; empty Epic, Assignee and Updated cells always go last. The sort stays when the filters change.
- "Export HTML" button under "Refresh from Jira": saves the report as it is shown as one self-contained .html file named `IO_SprintDashboardReport_IO26.51_20261221_0718.html` (chosen sprints without "&" and spaces, several joined with "-"; Eastern date and time) (styles, fonts and logo embedded; both tabs; no filters, tabs or buttons; a line with the active filters and the export time; A4 print layout). Hidden when the page cannot download files.
- New filter "Sprints carried": a multi-select (1 sprint, 2 sprints, 3 sprints, 4+ sprints, with issue counts) on the number of sprints an issue has been in, the same buckets as the "Open issues by sprints carried" chart. It applies to all issues and, like the other filters, to every number, chart and table; Clear and Reset filters empty it. New `carried` parameter (default `[]`).
- "Say/Do status per team" and "Tickets by epic, per status": every column header sorts on click (ascending, descending, back to the default order), keyboard included. The Total row always stays last; empty keys, managers and Say/Do values go to the bottom; the sort stays when the filters change or the data refreshes.
- New filter "Changes after start" (popup title "Include changes after the sprint started"): a multi-select with "Ground tickets (no changes)" (the issues in the sprint when it started that are still there unchanged), "Added to the sprint" (both ticked by default) and "Removed from the sprint", plus a Clear button that goes back to the default (Ground and Added ticked, Removed not; Reset filters does the same for every filter; unticking every box by hand means all three). Unticking Added leaves out the issues that joined a sprint after it started; unticking Ground leaves out the unchanged ones; ticking Removed brings in the issues that left a sprint after it started (they are no longer in the sprint, so they are fetched by key). The Issues table has a sortable "Change" column (Added / Removed) that shows why a row is there. With the default the page shows what it showed before. The change history is not live: `scope_changes.py` reads it from Jira (change log of every board issue updated since the earliest loaded sprint start) and writes the git-ignored `scope.json`, which `build.py` embeds; the filter popup shows when it was read. Rules and a cross-check against Jira's own Sprint Report are in the script's docstring. New `changes` parameter (default `["ground", "added"]`; `["all"]` when every box is unticked by hand).
- The "Group" filter is now labelled "Status" and is a multi-select like Team: tick any of In progress, Not started, Done and Rejected (with issue counts); the label shows "All statuses", the single choice or "N statuses"; Clear and Reset filters empty it. It still filters on the same four status groups. The `group` parameter is now a list (default `[]`).
- New section "Say/Do status per team" above "Tickets by epic, per status": one row per team with Team name, Manager name, Say/Do %, Total and the status columns, in the same style; it follows the filters.
- Tickets by epic, per status: new third column "Say/Do %" (Done divided by tickets that are not Rejected, the rule of the completion tile) and the Total column moved to fourth place, before the status columns.
- `config.json` now holds an `environments` map. `dist/` is split per environment.

## 2026-12-18
### Added
- Multi-select Sprint filter over I&O 26.49 to 26.51 (default I&O 26.51); every number, chart and table follows it. The loader pages through the Jira result.
- Sectigo brand 2026 look: palette, Urbanist and DM Sans, logo, background pattern.
- Retro board export as text and CSV.

### Earlier
- Dashboard with filters for person, team, project, epic, group and search; epic-by-status pivot; workload per person; Retro tab with the board and discussion questions; QA counted as Done.
