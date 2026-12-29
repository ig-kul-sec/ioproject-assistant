# IO Project Workload Dashboard

Gantt view of the I&O board (318) tickets, with editing of Sprint, Start date (Target start), End date
(Target end) and new comments, snapshots of the changes and publishing to Jira. Not part of the plugin.

## Environments: one artifact per branch

| Environment | Git branch | Artifact | Look |
|---|---|---|---|
| `prod` | `main` | https://claude.ai/artifact/3sifc5YUCF3Tf44gBLJkzQ | the dashboard the team uses |
| `dev` | `DEV` | https://claude.ai/artifact/CekSsocCwGmo42g4vMW7no | "(DEV)" in the title, coral "DEV:" in the header |

Each artifact keeps its own drafts and snapshots. **Both publish to the same, real Jira.**

## Build and update

```bash
git switch DEV  && python dashboards/workload/build.py --env dev    # writes dist/dev/index.html
git switch main && python dashboards/workload/build.py --env prod   # writes dist/prod/index.html
```

The build stops on any other branch. Then ask Claude to publish `dist/<env>/index.html` to that environment's
artifact (`config.json`). The capabilities are the Atlassian connector (`searchJiraIssuesUsingJql`,
`editJiraIssue`, `addCommentToJiraIssue`), `db` and `user`.

The build embeds the team mapping (`config/org-teams.json` plus overrides, as the Sprint Dashboard), the board's
filter and its sprints (needs the Jira token). Rebuild after a team change or a new sprint.

The header links and footer come from the plugin's `ioassistant.brand`, so the version follows the plugin after a
rebuild. Share links (`?sk=`) for this header are `shareUrl` per environment in the git-ignored
`config.local.json` (same shape as the Sprint Dashboard's). This repository is public: never commit a `?sk=` link.
The ProjectDashboard link in the reports and the
Sprint Dashboard is `PROJECT_DASHBOARD_URL` / `PROJECT_DASHBOARD_DEV_URL` in `brand.py`.

## Behaviour

- The header switch changes between the Brand and the Classic colours and fonts (Brand is the default; the choice is
  kept in the browser). In Classic, "Colour by status" has four colours: to do, in progress, done, on hold/rejected.
- Each viewer reads and writes Jira with their own access. Drafts and snapshots are private to the viewer.
- Tickets: those in the board's sprints that match the board's filter (read at build time, so rebuild after it
  changes). RM tickets have no sprint, so they are shown in every sprint their Target start/end (or due date)
  overlaps.
- Sprints: the last 4 closed, the active and all future. Default filter: last closed, active, future.
- **Backlog** (Sprint filter, not selected by default, not part of "All"): tickets of the board's filter that are
  not closed and in no active or future sprint; RM is left out. Pulled only while selected, and shown in a
  "Backlog" column before the first selected sprint.
- A ticket with a sprint and only a due date (no Target start or end) is drawn from the sprint start to the due date.
  A due date before the sprint start is drawn on the due date.
- The timeline shows only the selected sprints (days between them are left out). A ticket whose dates fall
  outside them is drawn over its own sprint (dashed bar); if that sprint is not selected either, it keeps a
  marker at the edge. "Colour by" colours bars by status, epic, team or person.
- Person, Epic and Labels list the ticked values first. **Clear Filtered** unticks everything the search shows. **Select All Filtered** ticks everything the search shows:
  it adds to the ticked values, or, while every person is applied, narrows Person to the ones shown.
- "Reset filters" returns every filter and the view to the default; "Reset unpublished changes" drops the
  changes (it offers to snapshot them first) without touching Jira.
- Statuses "Default": every status except Rejected. Listed in lifecycle order (`STATUS_ORDER`). Ready for QA,
  QA, QA Accepted, Done and Rejected count as finished: never overdue, and left out by "Not closed".
- Sprints "Active": the active sprint only. "Active+2": the active sprint and the next two that have dates.
- Team, Person, Jira spaces and Due dates show every applied value as ticked. They have "All" and "None" buttons.
- The Labels filter shows tickets that have any of the ticked labels. Grouped by Label, a ticket with several
  labels is listed under each of them.
- The search field narrows the filtered tickets by key, summary, assignee, status, epic or label (every word
  must match). It is not remembered; "Reset filters" clears it.
- The Ticket, Status and Assignee columns can be dragged wider or narrower; the widths are kept in the browser.
- Pull Jira clears unpublished changes (it offers to snapshot them first).
- Publish saves a "before publish" snapshot, re-reads the ticked tickets and skips a ticket whose field changed
  in Jira since the pull. Restoring a snapshot leaves out comments this page already posted.
- The Atlassian connector uses the deprecated `/v1/mcp` endpoint (removal 2027-03-01).
