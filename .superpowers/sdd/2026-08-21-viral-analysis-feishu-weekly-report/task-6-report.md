# Task 6 verification, cachebuster, and local reinstall report

Date: 2026-08-21

## Scope and repository state

- Development repository: `/Users/tangxiazhen/Documents/Codex/2026-08-01/wo/work/graces-da-mowang`
- Development branch: `feat/viral-post-analysis`
- Cachebuster commit: `f93aeffe27f12f6cd8d745c56196825dde37acb4` (`chore: refresh Codex plugin cachebuster`)
- Marketplace clone: `/Users/tangxiazhen/.codex/.tmp/marketplaces/graces-da-mowang`

Before the install flow, the development repository was clean after removing generated Python bytecode. The marketplace clone was on `main` at `b7f45d9a8f291e4e2e6b9744d61779ebff456543` and contained only the approved Codex-owned untracked file:

```text
?? .codex-marketplace-install.json
```

No marketplace configuration or `marketplace.json` was edited.

## Pre-cachebuster verification

Commands run:

```bash
python3 -m unittest discover -s tests -p 'test_*.py' -v
bash scripts/dev-smoke.sh
python3 /Users/tangxiazhen/.codex/skills/.system/skill-creator/scripts/quick_validate.py skills/graces-da-mowang
python3 /Users/tangxiazhen/.codex/skills/.system/plugin-creator/scripts/validate_plugin.py .
```

Outputs:

```text
Ran 36 tests in 0.096s
OK

AgentKey dev-smoke summary
  pass: 27   fail: 0   skip: 2
All green. Ready to PR.

Initial validator environment failure:
ModuleNotFoundError: No module named 'yaml'
```

The validator failure was environmental: both validator scripts import `yaml` before evaluating the plugin. The active Python was `/Library/Frameworks/Python.framework/Versions/3.14/bin/python3` (Python 3.14.3), and `python3 -m pip show PyYAML` reported that the package was absent. The single dependency was installed with:

```bash
python3 -m pip install --user PyYAML
```

Output:

```text
Successfully installed PyYAML-6.0.3
```

The exact validators were rerun successfully:

```text
Skill is valid!
Plugin validation passed: /Users/tangxiazhen/Documents/Codex/2026-08-01/wo/work/graces-da-mowang
```

## Missing-credential Feishu preflight

Command run without real credentials:

```bash
env -u FEISHU_APP_ID -u FEISHU_APP_SECRET -u FEISHU_WEEKLY_REPORT_FOLDER_TOKEN \
  python3 skills/graces-da-mowang/scripts/weekly_report.py feishu-preflight
```

Output and status:

```text
configuration or validation error: missing required Feishu configuration: FEISHU_APP_ID
feishu-preflight exit=2
```

The output names only a missing environment variable and includes no credential value. No live Feishu request was sent.

## Cachebuster and post-change verification

The required cachebuster helper was invoked twice in the working tree. The first invocation used its default behavior and produced the intermediate, uncommitted `+codex.20260821094434` suffix:

```bash
python3 /Users/tangxiazhen/.codex/skills/.system/plugin-creator/scripts/update_plugin_cachebuster.py .
```

```text
Updated plugin version: 1.12.1 -> 1.12.1+codex.20260821094434
```

The helper was then invoked with its supported `--cachebuster` argument to replace that intermediate suffix with the required final `+codex.local-...` suffix:

```bash
python3 /Users/tangxiazhen/.codex/skills/.system/plugin-creator/scripts/update_plugin_cachebuster.py \
  --cachebuster local-20260821-094500 .
```

Output:

```text
Updated plugin version: 1.12.1+codex.20260821094434 -> 1.12.1+codex.local-20260821-094500
version=1.12.1+codex.local-20260821-094500
cachebuster policy: PASS
```

Only the final supported override was committed, so the final manifest diff is exactly one line:

```diff
-  "version": "1.12.1",
+  "version": "1.12.1+codex.local-20260821-094500",
```

Fresh commands run after the manifest change:

```bash
python3 -m unittest discover -s tests -p 'test_*.py' -v
bash scripts/dev-smoke.sh
python3 /Users/tangxiazhen/.codex/skills/.system/skill-creator/scripts/quick_validate.py skills/graces-da-mowang
python3 /Users/tangxiazhen/.codex/skills/.system/plugin-creator/scripts/validate_plugin.py .
```

Outputs:

```text
Ran 36 tests in 0.094s
OK

AgentKey dev-smoke summary
  pass: 27   fail: 0   skip: 2
All green. Ready to PR.

Skill is valid!
Plugin validation passed: /Users/tangxiazhen/Documents/Codex/2026-08-01/wo/work/graces-da-mowang
```

Self-review checks passed:

```bash
git diff --check
git diff --cached --check
```

Commit created:

```text
[feat/viral-post-analysis f93aeff] chore: refresh Codex plugin cachebuster
 1 file changed, 1 insertion(+), 1 deletion(-)
```

Generated `__pycache__` directories were removed before committing.

## Local marketplace reinstall

Configured marketplace confirmation:

```bash
codex plugin list
python3 /Users/tangxiazhen/.codex/skills/.system/plugin-creator/scripts/read_marketplace_name.py \
  --marketplace-path /Users/tangxiazhen/.codex/.tmp/marketplaces/graces-da-mowang/.agents/plugins/marketplace.json
```

Relevant output:

```text
Marketplace `graces-da-mowang`
graces-da-mowang@graces-da-mowang  installed, enabled  1.12.1
graces-da-mowang
```

The exact local feature commit was fetched into the marketplace clone and temporarily checked out detached:

```bash
git -C /Users/tangxiazhen/.codex/.tmp/marketplaces/graces-da-mowang fetch \
  /Users/tangxiazhen/Documents/Codex/2026-08-01/wo/work/graces-da-mowang \
  f93aeffe27f12f6cd8d745c56196825dde37acb4
git -C /Users/tangxiazhen/.codex/.tmp/marketplaces/graces-da-mowang checkout --detach FETCH_HEAD
codex plugin add graces-da-mowang@graces-da-mowang
git -C /Users/tangxiazhen/.codex/.tmp/marketplaces/graces-da-mowang checkout main
```

Output:

```text
temporary detached commit=f93aeffe27f12f6cd8d745c56196825dde37acb4
Added plugin `graces-da-mowang` from marketplace `graces-da-mowang`.
Installed plugin root: /Users/tangxiazhen/.codex/plugins/cache/graces-da-mowang/graces-da-mowang/1.12.1+codex.local-20260821-094500
plugin add exit=0; restore main exit=0
restored branch=main
restored head=b7f45d9a8f291e4e2e6b9744d61779ebff456543
?? .codex-marketplace-install.json
```

The clone was restored to `main`; its only untracked file remains the Codex-owned install marker.

## Installed-cache verification

Installed version and cache path (taken from actual `codex plugin add` output):

```text
1.12.1+codex.local-20260821-094500
/Users/tangxiazhen/.codex/plugins/cache/graces-da-mowang/graces-da-mowang/1.12.1+codex.local-20260821-094500
```

Verification command asserted the manifest version, each required non-empty file, and a distinctive content heading/token in each:

```text
INSTALLED_VERSION 1.12.1+codex.local-20260821-094500
CACHE_OK skills/graces-da-mowang/references/viral-analysis.md: Viral-analysis contract
CACHE_OK skills/graces-da-mowang/references/xiaohongshu-quality-gate.md: Xiaohongshu publish-package quality gate
CACHE_OK skills/graces-da-mowang/references/feishu-weekly-report.md: Feishu weekly-report operating mode
CACHE_OK skills/graces-da-mowang/scripts/weekly_report.py: feishu-preflight
installed cache verification: PASS
```

`codex plugin list` afterward reported:

```text
graces-da-mowang@graces-da-mowang  installed, enabled  1.12.1+codex.local-20260821-094500
```

## Remaining prerequisite

Offline code verification and local installation are complete. Live Feishu preflight and the Monday weekly automation remain disabled until the user creates and authorizes the self-built Feishu app locally and configures the required environment variables. Do not paste credentials into chat.
