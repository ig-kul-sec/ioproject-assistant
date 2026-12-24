"""Subject and body for the Outlook draft that points to the report on SharePoint.

The body uses only tags the Outlook connector allows (p, a, strong, hr): no style, span or img.
"""
from __future__ import annotations

import json
from html import escape
from pathlib import Path

from . import __version__, brand, spend
from .report import period_text

CC = "igor.kulyk@sectigo.com"


def subject_for(run_id: str) -> str:
    """'IOProjectAssistantReport_20261017_1759' -> 'IO Project Assistant Report 20261017 1759';
    'IOProjectLeadershipUpdates_20261105_1008' -> 'IO Projects Leadership Updates 20261105 1008'."""
    return (run_id.replace("IOProjectAssistantReport", "IO Project Assistant Report")
            .replace("IOProjectLeadershipUpdates", "IO Projects Leadership Updates").replace("_", " "))


def _a(label: str, url: str) -> str:
    return f'<a href="{escape(url, quote=True)}">{escape(label)}</a>'


def footer_block(br: str = "<br>") -> str:
    """The standard footer block of the Outlook draft and the Confluence page (br: "<br>" or "<br />")."""
    return (
        "<p><strong>AI AGENT FACTORY:</strong> <strong>IO Project Assistant</strong> | Version: " + escape(__version__)
        + " | Author: " + f'<a href="mailto:{brand.AUTHOR_EMAIL}">{brand.AUTHOR_EMAIL}</a>'
        + " | " + _a("User-Guide", brand.GUIDE_URL) + " | GitHub: " + _a(brand.REPO_URL, brand.REPO_URL)
        + br + "sectigo.com | Sectigo© 2026. All rights reserved.</p>"
    )


def lead_line(window) -> str:
    """'The latest I&O project status report is on SharePoint: period from yyyy/mm/dd till yyyy/mm/dd hh:mm'."""
    period = period_text(window)
    return "The latest I&amp;O project status report is on SharePoint:" + (f" {escape(period)}" if period else "")


def render(run_id: str, window=None) -> str:
    return (
        f"<p>{lead_line(window)}</p>"
        f"<p>Report: {_a(run_id + '.html', brand.sharepoint_file_url(run_id + '.html'))}<br>"
        f"Spending report: {_a(run_id + '_spending.html', brand.sharepoint_file_url(run_id + '_spending.html'))}<br>"
        f"Folder: {_a('IO Project Assistant Reports', brand.sharepoint_folder_url())}<br>"
        f"Confluence parent page: {_a('PMO AI Agent Factory', brand.CONFLUENCE_PARENT_URL)}</p>"
        f"<p>Dashboard: {_a('ProjectDashboard', brand.project_dashboard_url(brand.is_dev(run_id)))}</p>"
        "<hr>" + footer_block("<br>")
    )


def build(data_path: Path) -> Path:
    """Write <run>/upload/<RUN_ID>_email.html; the run id is the run folder name, the period comes from data.json `window`."""
    run_id = data_path.parent.name
    window = json.loads(data_path.read_text(encoding="utf-8")).get("window")
    out = spend._out_path(data_path.parent, f"{run_id}_email.html", True)
    out.write_bytes(render(run_id, window).encode("utf-8"))
    return out
