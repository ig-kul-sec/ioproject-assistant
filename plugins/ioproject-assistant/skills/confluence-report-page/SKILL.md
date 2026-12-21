---
name: confluence-report-page
description: 'Create a Confluence subpage under PMO AI Agent Factory > IO Project Assistant (space CO) with the SharePoint links to the latest IO Project Assistant report (same content as the Outlook draft), titled "TEST: ... (Draft)".'
---

# Confluence report page

Base URL: `CONFLUENCE_BASE_URL` (https://sectigo.atlassian.net/wiki/, Confluence Cloud; REST calls go to the v2 API `/wiki/api/v2/...`; the old v1 content, space and page endpoints under `/wiki/rest/api/` answer HTTP 410). Auth is the same as Jira: basic auth with `JIRA_EMAIL` and `JIRA_API_TOKEN` from `~/.ioassistant/secrets.env` (outside the repo), e.g. `curl -u "$JIRA_EMAIL:$JIRA_API_TOKEN"`; load them in the shell command that makes the call; never print, log or persist it.

Input: `RUN_ID` (e.g. `IOProjectAssistantReport_20261017_1759`). Default: the newest folder in `output/` that has `data.json`.

**Leadership updates variant:** when the `RUN_ID` starts with `IOProjectLeadershipUpdates` (or `DEV_IOProjectLeadershipUpdates`), the same steps apply. The `confluence` command picks the content from the run folder name: the line `The latest IO Projects Leadership Updates are on SharePoint: period from yyyy/mm/dd till yyyy/mm/dd hh:mm`, links to the report, the spending report, the SharePoint folder and the Confluence parent page, then the same footer block. The title (`ioassistant.confluence.title_for`) is `TEST: IO Projects Leadership Updates 20261105 1008 (Draft)`, and the page is created under the same parent (page 110166017).

1. Build the page body: `PYTHONPATH="${CLAUDE_PLUGIN_ROOT}/src" python -m ioassistant.cli confluence output/<RUN_ID>/data.json`. It writes `output/<RUN_ID>/upload/<RUN_ID>_confluence.xhtml` (storage format) with the same content as the Outlook draft: the line "The latest I&O project status report is on SharePoint:", links to the report, the spending report and the SharePoint folder, then the footer block `IO Project Assistant | Version | Author | GitHub` and `sectigo.com | Sectigo© 2026. All rights reserved.`. Page title: `ioassistant.confluence.title_for(RUN_ID)`, e.g. `TEST: IO Project Assistant Report 20261017 1759 (Draft)`.
2. Find the parent: `GET /wiki/api/v2/pages/110166017`. It must return `id` `110166017` and a `spaceId` that matches the space `CO` (`GET /wiki/api/v2/spaces?keys=CO` gives `results[0].id`; it is `94175387` today). The title is `PMO AI Agent Factory: IO Project Assistant` (https://sectigo.atlassian.net/wiki/spaces/CO/pages/110166017/PMO+AI+Agent+Factory+IO+Project+Assistant). The id and space identify the page; otherwise stop and report; never pick another page.
3. Check the title is free: `GET /wiki/api/v2/pages?space-id=<spaceId>&title=<url-encoded title>`. If `results` is not empty, stop and return its URL; never overwrite or version an existing page.
4. Create it: build the JSON payload with a short Python script (`spaceId`: the space id, `status: "current"`, `title`, `parentId: "110166017"`, `body: {representation: "storage", value: <the xhtml file text>}`), then `curl -X POST /wiki/api/v2/pages` with `Content-Type: application/json` and that file as the data. If the body is rejected (400), report the error text and stop; do not retry in a loop. HTTP 410 means a v1 endpoint was used by mistake: use the v2 one.
5. Return the new page's URL (`_links.base` + `_links.webui` of the response; on Cloud `_links.base` already ends in `/wiki`) and `id`.

Only this one create call writes to Confluence. No updates, deletes, labels or permission changes.
