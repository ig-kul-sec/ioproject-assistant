---
name: confluence-review
description: Read Confluence project pages (https://sectigo.atlassian.net/wiki/) for discussed projects and extract status, dates, owners, recent edits.
---

# Confluence review

Base URL: `CONFLUENCE_BASE_URL` (https://sectigo.atlassian.net/wiki/, Confluence Cloud). Auth is the same as Jira: basic auth with `JIRA_EMAIL` and `JIRA_API_TOKEN` from `~/.ioassistant/secrets.env` (outside the repo), e.g. `curl -u "$JIRA_EMAIL:$JIRA_API_TOKEN"`; never print or persist them.

Read-only REST calls only: `/wiki/rest/api/content/search?cql=...` (e.g. `text ~ "<project>" AND lastmodified >= now("-1d")`; this v1 search still works) and, for a page by id, the v2 API `/wiki/api/v2/pages/{id}?body-format=storage` (`version.number`, `version.createdAt` = last modified, `version.authorId` = last editor; resolve the name with `/wiki/rest/api/user?accountId=<authorId>` → `publicName`). The v1 `/wiki/rest/api/content/{id}` and `/wiki/rest/api/space/{key}` endpoints answer HTTP 410.

Example project page: https://sectigo.atlassian.net/wiki/spaces/CO/pages/94176950/Rubrik (space CO). Page URLs are `_links.base` + `_links.webui`.

For each discussed project with a Confluence page: title, URL, last editor, last modified, and the status/timeline/risk sections if present.

## Output JSON
```json
{"pages": [{"project": "", "title": "", "url": "", "last_modified": "", "last_editor": "", "summary": ""}], "gaps": []}
```
