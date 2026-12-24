# IO Project Assistant

Python project packaged as a Claude Code plugin. This repo is also its marketplace (`sectigo-io-tools`).

## Structure

- .claude-plugin/marketplace.json - marketplace listing
- plugins/ioproject-assistant/ - the plugin (what users install)
  - .claude-plugin/plugin.json - manifest; bump `version` on every release (use `tools/bump_version.py`, it keeps the three version fields in step)
  - agents/ - subagents (launched as `ioproject-assistant:<name>`)
  - skills/ - skills (`ioproject-assistant:<name>`); `run-report` and `setup` are the user entry points
  - src/ioassistant/ - application code (standard library only)
  - config/ - pricing.json, defaults.env (non-secret settings)
- tests/ - pytest tests (conftest.py puts the plugin's src/ on the path)
- tools/bump_version.py - release helper: `python tools/bump_version.py X.Y.Z` bumps plugin.json, marketplace.json and `__init__.py` together and dates the CHANGELOG section (not part of the plugin)
- dashboards/sprint-retro/ - source of the Sprint retro dashboard (a Claude Data artifact, not part of the plugin); `python dashboards/sprint-retro/build.py --env dev|prod` builds it (dev = branch DEV, prod = branch main), README.md there says how to deploy
- dashboards/workload/ - source of the Project (workload) dashboard (a Claude artifact, not part of the plugin); `python dashboards/workload/build.py --env dev|prod` (dev = branch DEV, prod = branch main), README.md there says how to publish
- docs/PLUGIN_GUIDE.md - sharing and end-user guide
- output/ - local report runs (not part of the plugin)

In agent and skill text, refer to plugin files as `${CLAUDE_PLUGIN_ROOT}/...` and run Python as `PYTHONPATH="${CLAUDE_PLUGIN_ROOT}/src" python -m ioassistant.cli ...`. Do not add a top-level `bin/` to the plugin: claude.ai organization sync rejects it.

## Setup

```bash
pip install -r requirements.txt
python -m pytest
claude plugin validate plugins/ioproject-assistant --strict
claude --plugin-dir plugins/ioproject-assistant   # try local changes
```

Tokens live outside the repo in ~/.ioassistant/secrets.env. A .env in the working folder overrides plugins/ioproject-assistant/config/defaults.env.
