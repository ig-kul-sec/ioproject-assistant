#!/usr/bin/env python3
"""Build the Sprint retro dashboard from its source.

    python dashboards/sprint-retro/build.py --env dev      # builds dist/dev/  (git branch DEV)
    python dashboards/sprint-retro/build.py --env prod     # builds dist/prod/ (git branch main)
    python dashboards/sprint-retro/build.py --env dev --check   # build and verify only

Two environments, one artifact each, one git branch each (see config.json):

    prod  <->  branch main  <->  the live dashboard
    dev   <->  branch DEV   <->  the test dashboard, with a DEV badge

The build refuses to run when the checked-out branch is not the environment's branch, so a
dev build cannot be published as prod by accident. ``--no-branch-check`` skips that guard.

The dashboard is a Claude "Data" artifact. Its page lives in the artifact's database as
the document ``files/index.html`` (``{"text": "<html>"}``), so the page is built here
into one self-contained document and then written there (see README.md).

Needs ``fonttools`` and ``brotli`` (see requirements.txt). The brand fonts and logos come
from the plugin's own brand folder, so there is one copy of them in the repo.
"""
import argparse
import base64
import html
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
PLUGIN_SRC = REPO / "plugins" / "ioproject-assistant" / "src"
BRAND = PLUGIN_SRC / "ioassistant" / "brand"
MAX_DOC_BYTES = 250_000  # a database document holds at most 256 KiB
GLYPHS = ("U+0020-007E,U+00A0-00FF,U+2013,U+2014,U+2018,U+2019,U+201C,U+201D,"
          "U+2022,U+2026,U+00B7,U+25BE,U+00D7")


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def subset_font(ttf: Path, limits: dict) -> bytes:
    """Variable TTF -> small Latin woff2, with the axes cut to the range the page uses."""
    from fontTools import subset
    from fontTools.ttLib import TTFont
    from fontTools.varLib import instancer
    import io
    font = instancer.instantiateVariableFont(TTFont(str(ttf)), limits)
    tmp = io.BytesIO()
    font.save(tmp)
    tmp.seek(0)
    opts = subset.Options()
    opts.flavor = "woff2"
    opts.layout_features = ["kern", "liga", "tnum", "lnum", "calt"]
    opts.notdef_outline = True
    ft = subset.load_font(tmp, opts)
    sub = subset.Subsetter(opts)
    sub.populate(unicodes=subset.parse_unicodes(GLYPHS))
    sub.subset(ft)
    out = io.BytesIO()
    subset.save_font(ft, out, opts)
    return out.getvalue()


def fonts_css() -> str:
    urb = subset_font(BRAND / "Urbanist-VariableFont_wght.ttf", {"wght": (600, 800)})
    dm = subset_font(BRAND / "DMSans-VariableFont_opsz,wght.ttf", {"wght": (400, 700), "opsz": 14})
    face = ("@font-face{{font-family:'{name}';src:url(data:font/woff2;base64,{data}) format('woff2');"
            "font-weight:{w};font-style:normal;font-display:swap}}")
    return face.format(name="Urbanist", data=_b64(urb), w="600 800") + "\n" + \
        face.format(name="DM Sans", data=_b64(dm), w="400 700")


EMPTY_SCOPE = {"generated": "", "sprints": {}, "added": {}, "removed": {}}


def load_scope(path=None) -> dict:
    """scope.json from scope_changes.py (git-ignored); an empty one when it has not been generated yet."""
    path = Path(path) if path else HERE / "scope.json"
    if not path.is_file():
        return dict(EMPTY_SCOPE)
    return {**EMPTY_SCOPE, **json.loads(path.read_text(encoding="utf-8"))}


def scope_js(scope: dict) -> str:
    """The scope as a JavaScript object literal that is safe inside a <script> element."""
    return json.dumps(scope, separators=(",", ":")).replace("</", "<\\/")


ORG_SNAPSHOT = HERE.parents[1] / "plugins" / "ioproject-assistant" / "config" / "org-teams.json"
sys.path.insert(0, str(HERE.parents[1] / "plugins" / "ioproject-assistant" / "src"))
from ioassistant import dashboard as _snap  # noqa: E402  (the snapshot file is built by the plugin, which the daily report also uses)

ORG_TEAM_LABELS = _snap.ORG_TEAM_LABELS
_snapshot_rows = _snap.snapshot_rows
org_snapshot_file = _snap.snapshot_file


def org_snapshot() -> dict:
    """The pull embedded in the page (the assistant's bundled roster): the last resort when neither the Ardoq connector
    nor the saved snapshot file (dataset orgsnap) can be read."""
    data = _snap.orgteams.apply_overrides(json.loads(ORG_SNAPSHOT.read_text(encoding="utf-8")))  # + config/org-overrides.json
    return {"asOf": data["as_of"], "rows": _snapshot_rows(data)}


def refresh_prompt(env: str, path: Path) -> str:
    e = load_config()["environments"][env]
    return ("Update the Ardoq snapshot of the artifact %s (%s) from %s: upload that file as an asset (upload_asset, name "
            "org-snapshot.json), then write the document datasets/orgsnap with db_write (use ifVersion if it exists): "
            "{title: \"Last pull from Ardoq (team mapping)\", description: \"The team mapping the daily report read from "
            "Ardoq, used when the viewer has no Ardoq connector.\", source: {kind: \"file\", url: <the asset url>, name: "
            "\"org-snapshot.json\", format: \"json\"}, updated: {at: <now, ISO>, by: <my name>}}. Then read the check and "
            "runs documents and tell me if anything failed." % (e["slug"], e["url"], path))

def load_config() -> dict:
    """config.json, plus config.local.json when it exists (git-ignored: share links with their ?sk= keys)."""
    cfg = json.loads((HERE / "config.json").read_text(encoding="utf-8"))
    local = HERE / "config.local.json"
    if local.is_file():
        for env, extra in json.loads(local.read_text(encoding="utf-8")).get("environments", {}).items():
            cfg["environments"].setdefault(env, {}).update(extra)
    return cfg


def git(*args) -> str:
    """Output of a git command in the repo, or '' when git or the repo is not there."""
    try:
        r = subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return ""
    return r.stdout.strip() if r.returncode == 0 else ""


def current_branch() -> str:
    return git("rev-parse", "--abbrev-ref", "HEAD")


def check_branch(env: str, cfg: dict, branch: str = None) -> str:
    """Return an error message when the checked-out branch is not the one this environment follows."""
    want = cfg["environments"][env]["branch"]
    branch = current_branch() if branch is None else branch
    if branch != want:
        return ("environment '%s' is built from branch '%s' but the checked-out branch is '%s'. "
                "Switch branch, or pass --no-branch-check." % (env, want, branch or "(unknown)"))
    return ""


def report_blocks(share_url: str = "", dev: bool = False) -> tuple:
    """(header links, footer) as the IO Project Assistant report renders them, plus a SprintDashboard link and the
    ProjectDashboard link of the same environment.

    They come from the plugin's own brand module, so the links, the version (plugin __version__), the author, the
    user guide and the repo stay in step with the report. The SharePoint folder is the built-in default, not the
    SHAREPOINT_REPORT_FOLDER_URL of the machine that builds.
    """
    if str(PLUGIN_SRC) not in sys.path:
        sys.path.insert(0, str(PLUGIN_SRC))
    from ioassistant import brand
    saved = os.environ.pop("SHAREPOINT_REPORT_FOLDER_URL", None)
    try:
        links = brand.header_links()
    finally:
        if saved is not None:
            os.environ["SHAREPOINT_REPORT_FOLDER_URL"] = saved
    if share_url:  # the dashboard of this environment: dev build -> dev artifact, prod build -> prod artifact
        links += (' &nbsp;|&nbsp; <a href="%s" target="_blank" rel="noopener">SprintDashboard</a>'
                  % html.escape(share_url, quote=True))
    links += " &nbsp;|&nbsp; " + project_link(brand, dev)
    return links, brand.footer()


def project_link(brand, dev: bool) -> str:
    """The report's ProjectDashboard link, or the local share link of that environment (git-ignored) when there is one."""
    local = HERE.parent / "workload" / "config.local.json"
    envs = json.loads(local.read_text(encoding="utf-8")).get("environments", {}) if local.is_file() else {}
    share = envs.get("dev" if dev else "prod", {}).get("shareUrl")
    link = brand.project_dashboard_link(dev)
    return link.replace(html.escape(brand.project_dashboard_url(dev), quote=True), html.escape(share, quote=True)) if share else link


def sharepoint_js(cfg: dict, env: str) -> str:
    """The SharePoint upload target of the 'Save SharePoint' button as a script-safe JavaScript object literal.

    Ids only (drive and folder), no credentials: the page calls the viewer's own Microsoft 365 connector. A dev build
    puts DEV_ in front of the file name, as the IO Project Assistant report does, so dev files are told apart.
    """
    sp = cfg["sharepoint"]
    obj = {k: sp[k] for k in ("server", "tool", "driveId", "folderId", "folder")}
    obj["prefix"] = cfg["environments"][env].get("uploadPrefix", "")
    return json.dumps(obj, separators=(",", ":")).replace("</", "<\\/")


def sprint_jql() -> str:
    """The sprint part of the dashboard's JQL (src/datasets/issues.json, kept current by sprint_window.py), for the footer."""
    jql = json.loads((HERE / "src" / "datasets" / "issues.json").read_text(encoding="utf-8"))["source"]["args"]["jql"]
    return jql.split(" ORDER BY")[0].replace('","', '", "')


def build_page(env: str = "prod") -> str:
    cfg = load_config()
    e = cfg["environments"][env]
    page = (HERE / "src" / "index.src.html").read_text(encoding="utf-8")
    logo = "data:image/png;base64," + _b64((BRAND / "sectigo-logo-light.png").read_bytes())
    badge = '<span class="rs-env">%s</span>' % e["badge"] if e.get("badge") else ""
    # "DEV:" in front of the title, as in the IO Project Assistant report (dev builds only)
    devmark = '<span class="rs-devmark">DEV:</span> ' if e.get("badge") else ""
    links, footer = report_blocks(e.get("shareUrl") or e["url"], env == "dev")
    page = (page.replace("@@FONTS@@", fonts_css())
                .replace("@@LINKS@@", links)
                .replace("@@FOOTER@@", footer)
                .replace("@@LOGO@@", logo)
                .replace("@@BG@@", e["heroBlob"])
                .replace("@@ENVBADGE@@", badge)
                .replace("@@DEVMARK@@", devmark)
                .replace("@@SPCFG@@", sharepoint_js(cfg, env))
                .replace("@@SPRINTJQL@@", html.escape(sprint_jql(), quote=False))
                .replace("@@SCOPE@@", scope_js(load_scope()))
                .replace("@@ORGSNAP@@", scope_js(org_snapshot())))
    return page


def meta_for(env: str) -> dict:
    meta = json.loads((HERE / "src" / "meta.json").read_text(encoding="utf-8"))
    meta["title"] = load_config()["environments"][env]["title"]
    return meta


def deploy_prompt(env: str) -> str:
    e = load_config()["environments"][env]
    return ("Publish dashboards/sprint-retro/dist/%s to the artifact %s (%s). Read the current versions of "
            "files/index.html, datasets/issues, dash/params and dash/meta first, then write all four with db_write_files "
            "and ifVersion (dist/%s/files-index.json -> files/index.html, datasets-issues.json -> datasets/issues, "
            "dash-params.json -> dash/params, dash-meta.json -> dash/meta). Delete the old live datasets/org document if it "
            "exists (the page no longer reads it) and leave datasets/orgsnap alone. Then read the check and "
            "runs documents and tell me if anything failed." % (env, e["slug"], e["url"], env))


def verify(page: str) -> list:
    """Return a list of problems; empty means the page is fine to publish."""
    bad = []
    if "@@" in page:
        bad.append("an @@placeholder@@ was left in the page")
    size = len(json.dumps({"text": page}).encode("utf-8"))
    if size > MAX_DOC_BYTES:
        bad.append("the page document is %d bytes, over the %d limit" % (size, MAX_DOC_BYTES))
    css = re.sub(r"data:[^)\"']+", "", page)
    css = re.sub(r"/\*classic\*/.*?/\*/classic\*/", "", css, flags=re.S)  # the Classic look is not brand-bound
    for m in re.finditer(r"#(?:fff(?:fff)?|000(?:000)?)\b", css, re.I):
        bad.append("pure white or black in the page: " + m.group(0))
    for m in re.finditer(r"<script>(.*?)</script>", page, re.S):
        if "innerHTML" in m.group(1):
            bad.append("innerHTML in the script (data must go in with textContent)")
    return bad


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cfg = load_config()
    ap.add_argument("--env", choices=sorted(cfg["environments"]),
                    help="prod = branch main, dev = branch DEV")
    ap.add_argument("--org-snapshot", metavar="ORG_TEAMS_JSON",
                    help="write dist/org-snapshot.json from a live collector-org pull (output/<RUN_ID>/org_teams.json) and "
                         "print the request that publishes it; needs --env for the artifact to update")
    ap.add_argument("--check", action="store_true", help="build and verify, write nothing")
    ap.add_argument("--no-branch-check", action="store_true", help="build even if the git branch does not match")
    args = ap.parse_args(argv)
    if not args.env:
        ap.error("--env is required")
    if args.org_snapshot:
        try:
            snap = org_snapshot_file(json.loads(Path(args.org_snapshot).read_text(encoding="utf-8")))
        except (OSError, ValueError) as e:
            print("STOP:", e, file=sys.stderr)
            return 1
        out = HERE / "dist" / "org-snapshot.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(snap, ensure_ascii=False), encoding="utf-8")
        print("wrote %s (%d people, pulled %s)\n\nNext, ask Claude (a session with the claude.ai artifact tools):\n\n  %s"
              % (out, len(snap["rows"]), snap["meta"][0]["value"], refresh_prompt(args.env, out)))
        return 0
    branch = current_branch()
    if not args.no_branch_check:
        err = check_branch(args.env, cfg, branch)
        if err:
            print("STOP:", err, file=sys.stderr)
            return 2
    page = build_page(args.env)
    problems = verify(page)
    for p in problems:
        print("PROBLEM:", p, file=sys.stderr)
    if problems:
        return 1
    size = len(json.dumps({"text": page}).encode("utf-8"))
    if args.check:
        print("ok: page document is %d bytes" % size)
        return 0
    dist = HERE / "dist" / args.env
    dist.mkdir(parents=True, exist_ok=True)
    (dist / "index.html").write_text(page, encoding="utf-8")
    (dist / "files-index.json").write_text(json.dumps({"text": page}), encoding="utf-8")
    shutil.copy(HERE / "src" / "datasets" / "issues.json", dist / "datasets-issues.json")
    shutil.copy(HERE / "src" / "params.json", dist / "dash-params.json")
    (dist / "dash-meta.json").write_text(json.dumps(meta_for(args.env), indent=2) + "\n", encoding="utf-8")
    scope = load_scope()
    print("change history: " + (("read from Jira at %s" % scope["generated"]) if scope["generated"]
                                else "none (run dashboards/sprint-retro/scope_changes.py, then build again)"))
    print("built dist/%s/ (page document %d bytes)" % (args.env, size))
    print("\nNext, ask Claude (a session with the claude.ai artifact tools):\n\n  " + deploy_prompt(args.env))
    return 0


if __name__ == "__main__":
    sys.exit(main())
