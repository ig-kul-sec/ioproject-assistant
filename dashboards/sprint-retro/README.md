# I&O Sprint Dashboard

Live dashboard for the sprint retro: Jira issues for the active sprint, the previous four and the next future sprint, a multi-select Sprint filter, filters for person, team, project, epic, status and search, an epic-by-status pivot, workload per person and a retro board with text and CSV export. Styled to the Sectigo brand 2026.

It is a Claude **Data** artifact, not part of the plugin: the plugin users install does not contain it.

- Source of truth: this folder. The artifact's database is the deployed copy.

## Environments: one artifact per branch

| Environment | Git branch | Artifact | Look |
|---|---|---|---|
| `prod` | `main` | https://claude.ai/artifact/P2hUi4WiYpLAxUCBazTBm6 | the dashboard the team uses |
| `dev` | `DEV` | https://claude.ai/artifact/FfVTa44y4UWMdhzZpAZQnQ | title ends in "(DEV)", coral DEV badge in the header |

The dev page shows a DEV badge and a red "DEV:" in front of the title, as the DEV reports of the assistant do. Work on `DEV`, check the change on the dev artifact, then release `DEV` to `main` (the existing deploy workflow) and publish `prod` from `main`.

"Save SharePoint" uploads the exported snapshot to the PMO report folder through the viewer's own Microsoft 365 connector. The target (drive id, folder id) is the `sharepoint` block of `config.json`; ids only, no credentials. The viewer must have write access to the folder, and the button shows only when the page may use the connector.

The header's RetroDashboard link points to the artifact of its own environment. To make it open for other people, put the share links (with `?sk=`) in `config.local.json` next to `config.json`, as `{"environments": {"dev": {"shareUrl": "..."}, "prod": {"shareUrl": "..."}}}`. That file is git-ignored on purpose: a share key is an access token and does not belong in the repo.

What "connected" means: a git branch cannot write into an artifact by itself, because the artifact's database is only writable through Claude's artifact tools. So the link is by configuration (`config.json` maps each environment to a branch and an artifact) and by a guard: `build.py --env dev` stops unless the checked-out branch is `DEV`, and `--env prod` unless it is `main`. A deploy is then one request to Claude (see Deploy). Nothing updates an artifact on push.

## Layout

| Path | What it is | Artifact document |
|---|---|---|
| `src/index.src.html` | The page: styles, markup and one script. Holds `@@FONTS@@`, `@@LOGO@@`, `@@BG@@`, `@@ENVBADGE@@`, `@@DEVMARK@@`, `@@LINKS@@` and `@@FOOTER@@` placeholders | `files/index.html` |
| `src/datasets/issues.json` | The Jira call (JQL, fields) | `datasets/issues` |
| `src/params.json` | Filter defaults (sprint default is the active sprint) | `dash/params` |
| `src/meta.json` | Title and language | `dash/meta` |
| `assets/sectigo-hero-pattern.png` | Brand background of the header, uploaded to the artifact | `/_blob/...` (id in `config.json`) |
| `config.json` | Per environment: branch, artifact slug, link, hero image blob, title, badge; plus Jira site | not deployed |
| `build.py` | Builds `dist/` (embeds the subset brand fonts and the logo) | |
| `dist/<env>/` | Build output, not committed | |

The retro cards are saved rows in the artifact (`data/team/retro`), not in this repo.

## Changes after the sprint started (Added / Removed filter)

The dashboard's Jira call only returns each issue's current sprints, so it cannot know when an issue joined a sprint or whether it left one. That comes from the Jira change history:

```bash
python dashboards/sprint-retro/scope_changes.py     # needs JIRA_EMAIL and JIRA_API_TOKEN in ~/.ioassistant/secrets.env (read-only GETs)
python dashboards/sprint-retro/build.py --env dev   # embeds scope.json in the page
```

Run it before each publish you want fresh numbers for: the page shows the time the history was read, it is not live. `scope.json` is git-ignored; without it the filter shows 0 and does nothing.

- **Ground tickets (no changes)**: in the sprint at its start time and still there, not counted as added. The default shows Ground and Added together, which is every issue currently in the sprint; Reset goes back to that default (Ground and Added ticked, Removed unticked); unticking every box by hand shows all three kinds.
- **Added**: not in the sprint at its start time and joined after it (also when it left again: Jira's own "added during the sprint"). An issue created straight into the sprint has no history entry; its creation time counts.
- **Removed**: left the sprint after its start and is not in it now. Changes after the sprint's planned end are not counted: leftovers are usually moved on by hand after the end, and sprints are often completed a day late.
- A sprint carried over when the previous one is completed shows as added when that happened after the start (Jira counts it too). In the cross-check against Jira's Sprint Report the added sets matched for I&O 26.49 and 26.51 and differed by a few issues for 26.50.

## Everyday changes

Most changes are one of these:

- **Sprints loaded (automatic list):** the dashboard loads the active sprint, the previous 4 and the next future sprint of the I&O board (the future one stays in the Sprint filter, labelled "- future sprint"; `scope_changes.py` skips it because it has not started). Jira cannot express "the last five sprints", so before each publish run `python dashboards/sprint-retro/sprint_window.py` (reads the board, read-only; `--dry-run` only shows the list). It rewrites the sprint list in `src/datasets/issues.json` (JQL, title, description, link) and the default of the Sprint filter in `src/params.json` (the active sprint), the footer follows. Order of a publish: `sprint_window.py`, `scope_changes.py`, `build.py`. A page that is not republished keeps its list: after a sprint starts, republish. Keep `maxResults` at 100; the page follows the Jira result pages (up to 8 pages).
- **Change the default sprint:** edit `sprint` in `src/params.json`.
- **Move a person to another team:** do it in Ardoq (the person's "Manager Of" reference, which follows the Entra manager). The page makes no live Ardoq call (so it needs no Ardoq connector and shows no Ardoq error); it reads the teams from the last pull of the daily report, best source first: (1) the file dataset `orgsnap`, a snapshot of the latest report run's Ardoq pull; (2) the pull embedded in the page at build time (`plugins/ioproject-assistant/config/org-teams.json`, names only). The header names the date. (1) is refreshed automatically by step 3b of the assistant's `run-report` skill after each daily report (live Ardoq pulls only). By hand after a report run: `python dashboards/sprint-retro/build.py --env dev --org-snapshot output/<RUN_ID>/org_teams.json` writes `dist/org-snapshot.json` and prints the request to give Claude (upload the file, rewrite `datasets/orgsnap`). It accepts only a live pull. `orgsnap` lives only in the artifact (build/deploy does not touch it). To refresh (2): `python tools/refresh_org_snapshot.py output/<RUN_ID>/org_teams.json`, then build and deploy. The team labels and the four manager ids are fixed in the assistant's `config/org-teams.json`.
- **Change colours or fonts:** the brand variables are at the top of the style block (`.rs-page{--forest:...}`). Use only the palette in the Sectigo brand 2026 skill and no pure white or black; `build.py` fails on `#fff` and `#000`, except in the `/*classic*/` block, which holds the second look behind the header's Brand / Classic switch.

## Build and test

```bash
pip install -r requirements.txt            # needs fonttools and brotli
git switch DEV
python dashboards/sprint-retro/build.py --env dev     # writes dist/dev/ (refuses on any other branch)
git switch main
python dashboards/sprint-retro/build.py --env prod    # writes dist/prod/ (refuses on any other branch)
python -m pytest tests/test_sprint_dashboard.py
```

The page must stay under 250,000 bytes as a database document (the limit is 256 KiB). Fonts are cut to Latin and to the weights the page uses to stay under it; do not embed the full TTFs.

## Deploy

The artifacts are edited with the claude.ai artifact tools, so a deploy is a request to Claude in a session that has them (a Claude chat or Claude Code with the claude.ai connectors). `build.py` prints this request with the right slug when it finishes:

> Publish `dashboards/sprint-retro/dist/<env>` to the artifact `<slug>`. Read the current versions of `files/index.html`, `datasets/issues`, `dash/params` and `dash/meta` first and write all four with `db_write_files` and `ifVersion`. Then read the `check` and `runs` documents and tell me if anything failed.

Mapping: `dist/<env>/files-index.json` to `files/index.html`, `datasets-issues.json` to `datasets/issues`, `dash-params.json` to `dash/params`, `dash-meta.json` to `dash/meta`. Use `set` for each. Wait about 15 seconds after the write, then `data/users/<your id>/check` should say `passed` and `data/users/<your id>/runs` should not exist.

Publish `dev` only from a `DEV` build and `prod` only from a `main` build. The dev artifact has its own retro board (`data/team/retro`), so retro cards written there do not reach prod.

If `assets/sectigo-hero-pattern.png` changes, upload it to each artifact (`upload_asset`) and put each new `/_blob/<id>` in that environment's `heroBlob` in `config.json`, then rebuild. Blob ids are per artifact.

Before you overwrite the live page, read its version: if someone edited the artifact directly, `ifVersion` fails and nothing is written. Copy their change into `src/` first.

## Rules that keep the page working

- The page is a Data artifact with one script writer: scripts change the page only inside `data-draw` elements (plus `hidden`, class, style, value and aria attributes). Numbers carry `data-source` and `data-field`.
- Data goes into the page with `textContent`, never `innerHTML`.
- Statuses are the current ones, not as of the end of each sprint. QA counts as Done; Rejected is removed scope.
- The Jira connector runs with each viewer's own access.
- Atlassian's `/v1/mcp` endpoint is deprecated (removal 2027-03-01). If the source stops loading, re-add the Atlassian connector or recreate it at `https://mcp.atlassian.com/v2/mcp`.
