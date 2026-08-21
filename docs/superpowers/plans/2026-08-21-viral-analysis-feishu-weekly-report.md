# Viral Analysis and Feishu Weekly Report Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Extend Grace's 大魔王 with mandatory comparable-post analysis for growth tasks, deterministic content quality checks, a credit-capped weekly-report renderer, and an idempotent Feishu Docs writer.

**Architecture:** Keep judgment-heavy social research and drafting in the existing skill, move detailed workflows into focused references, and place deterministic validation, budget, rendering, and Feishu API behavior in dependency-free Python modules shipped inside the skill. The writer authenticates as a Feishu self-built application, writes only to one configured folder, and uses an exact weekly title as its idempotency key.

**Tech Stack:** Markdown skills and references, Python 3 standard library (`dataclasses`, `datetime`, `json`, `urllib`, `unittest`), Feishu Open Platform REST APIs, AgentKey MCP, Codex plugin manifests.

**Spec:** `docs/superpowers/specs/2026-08-21-viral-analysis-feishu-weekly-report-design.md`

## Global Constraints

- Default schedule is Monday 09:00 in `Asia/Shanghai`, covering the previous Monday through Sunday.
- Each account and natural week maps to exactly one Feishu document.
- AgentKey is capped at 3 execute calls and 5 credits per account per week.
- Exceeding the budget skips live refresh and labels the report stale; it never increases the cap.
- Feishu credentials come only from `FEISHU_APP_ID`, `FEISHU_APP_SECRET`, and `FEISHU_WEEKLY_REPORT_FOLDER_TOKEN`.
- Secrets and access tokens must never be accepted as CLI arguments or emitted to logs.
- A Feishu 403 stops immediately; duplicate weekly documents stop rather than guessing.
- Xiaohongshu publishing requires an approved exact package, a pre-click field readback, and a post-publish read-only verification.
- Online images require a verifiable official, public-domain, or open-license source.
- Do not manually bump release-managed numeric versions; use the plugin cachebuster helper for local reinstall.
- Use no third-party Python dependencies.

---

### Task 1: Weekly report core, post quality gate, and budget ledger

**Files:**
- Create: `skills/graces-da-mowang/scripts/weekly_report_core.py`
- Create: `tests/test_weekly_report_core.py`

**Interfaces:**
- Produces: `previous_week_bounds(today: date) -> tuple[date, date]`
- Produces: `weekly_title(account: str, start: date, end: date) -> str`
- Produces: `validate_post_package(package: dict[str, object]) -> list[str]`
- Produces: `validate_report(report: dict[str, object]) -> list[str]`
- Produces: `render_weekly_report(report: dict[str, object]) -> str`
- Produces: `BudgetLedger(path: Path).can_spend(week_key: str, estimated: Decimal) -> bool`
- Produces: `BudgetLedger(path: Path).record(week_key: str, tool: str, credits: Decimal, observed_at: str) -> None`

- [ ] **Step 1: Write failing date and title tests**

```python
from datetime import date

def test_previous_week_bounds_uses_monday_to_sunday():
    assert previous_week_bounds(date(2026, 8, 24)) == (
        date(2026, 8, 17), date(2026, 8, 23)
    )

def test_weekly_title_is_stable():
    assert weekly_title("文科生挑战AI世界", date(2026, 8, 17), date(2026, 8, 23)) == (
        "小红书运营周报｜文科生挑战AI世界｜2026-08-17—2026-08-23"
    )
```

- [ ] **Step 2: Run the tests and verify RED**

Run: `python3 -m unittest tests.test_weekly_report_core -v`

Expected: import failure because `weekly_report_core.py` does not exist.

- [ ] **Step 3: Implement the date and title functions**

```python
def previous_week_bounds(today: date) -> tuple[date, date]:
    this_monday = today - timedelta(days=today.weekday())
    end = this_monday - timedelta(days=1)
    return end - timedelta(days=6), end

def weekly_title(account: str, start: date, end: date) -> str:
    return f"小红书运营周报｜{account.strip()}｜{start.isoformat()}—{end.isoformat()}"
```

- [ ] **Step 4: Write failing post-package validation tests**

```python
def valid_post_package():
    return {
        "title": "文科生第一次做 AI Agent",
        "body": "我以为 Agent 只是聊天机器人。\n真正动手后才发现差别在这里。",
        "cta": "收藏后一起完成第一个 Agent。",
        "tags": ["AI学习", "AI Agent", "文科生", "零基础", "效率工具"],
        "images": [{"path": "cover.png", "rights": "ai_generated", "source_url": ""}],
    }

def test_post_package_reports_every_missing_publish_field():
    errors = validate_post_package({"title": "", "body": "", "cta": "", "tags": [], "images": []})
    assert {"title", "body", "cta", "tags", "images"} <= {e.split(":", 1)[0] for e in errors}

def test_post_package_rejects_unknown_image_rights():
    package = valid_post_package()
    package["images"][0]["rights"] = "unknown"
    assert any(e.startswith("images:") for e in validate_post_package(package))
```

- [ ] **Step 5: Verify RED, then implement minimal structural validation**

Accepted image rights values are exactly `user_owned`, `original`, `ai_generated`, `official_media`, `public_domain`, and `open_license`. Require 5–8 non-empty tags and a non-empty `source_url` for `official_media`, `public_domain`, and `open_license`.

Run: `python3 -m unittest tests.test_weekly_report_core.WeeklyReportCoreTests.test_post_package_reports_every_missing_publish_field tests.test_weekly_report_core.WeeklyReportCoreTests.test_post_package_rejects_unknown_image_rights -v`

Expected after implementation: both tests pass.

- [ ] **Step 6: Write failing report-validation and rendering tests**

```python
def valid_report():
    return {
        "account": "文科生挑战AI世界",
        "week_start": "2026-08-17",
        "week_end": "2026-08-23",
        "summary": "本周应聚焦零基础 Agent 实践。",
        "account_metrics": [],
        "content_ranking": [],
        "viral_samples": [],
        "patterns": [],
        "positioning": [],
        "actions": {"continue": [], "stop": [], "start": []},
        "next_week_plan": [],
        "experiments": [],
        "limitations": ["公开互动数据不完整"],
        "facts": [],
        "inferences": [],
        "creative": [],
        "agentkey": {"calls": 0, "credits": "0", "refreshed": False},
    }

def test_report_requires_facts_inferences_and_creative_sections():
    report = valid_report()
    del report["facts"]
    assert "facts: required" in validate_report(report)

def test_rendered_report_contains_all_confirmed_headings():
    text = render_weekly_report(valid_report())
    for heading in (
        "本周一句话结论", "账号核心数据", "本周内容表现排行", "高表现候选样本",
        "账号定位问题及证据", "继续 / 停止 / 开始", "下周 7 天选题",
        "事实", "推断", "创意", "数据缺失、风险与置信度",
    ):
        assert heading in text
```

- [ ] **Step 7: Verify RED, then implement report validation and deterministic Markdown rendering**

Use a fixed heading order. Escape no content silently; coerce scalar values to text and render lists as bullets. Render source URLs on their own evidence lines so they remain visible and clickable in Feishu.

- [ ] **Step 8: Write failing weekly budget tests**

```python
def test_budget_rejects_fourth_call_even_below_credit_cap():
    with TemporaryDirectory() as directory:
        ledger = BudgetLedger(Path(directory) / "budget.json")
        for i in range(3):
            ledger.record("xiaohongshu:account:2026-08-17", f"tool-{i}", Decimal("1"), f"t{i}")
        assert not ledger.can_spend("xiaohongshu:account:2026-08-17", Decimal("0.1"))

def test_budget_rejects_credit_overflow():
    with TemporaryDirectory() as directory:
        ledger = BudgetLedger(Path(directory) / "budget.json")
        ledger.record("week", "tool", Decimal("4.5"), "now")
        assert not ledger.can_spend("week", Decimal("0.6"))
```

- [ ] **Step 9: Verify RED, implement atomic ledger writes, then run the complete core suite**

Write state through a sibling temporary file and `Path.replace`. Treat malformed existing state as an explicit `BudgetStateError`; never reset it silently.

Run: `python3 -m unittest tests.test_weekly_report_core -v`

Expected: all Task 1 tests pass with no warnings.

- [ ] **Step 10: Commit Task 1**

```bash
git add skills/graces-da-mowang/scripts/weekly_report_core.py tests/test_weekly_report_core.py
git commit -m "feat: add weekly report validation and budget controls"
```

---

### Task 2: Feishu API client and Markdown block conversion

**Files:**
- Create: `skills/graces-da-mowang/scripts/feishu_docs.py`
- Create: `tests/test_feishu_docs.py`

**Interfaces:**
- Consumes: rendered Markdown from `render_weekly_report`
- Produces: `markdown_to_blocks(markdown: str) -> list[dict[str, object]]`
- Produces: `FeishuDocsClient(app_id: str, app_secret: str, transport: Transport, sleep: Callable)`
- Produces: `FeishuDocsClient.preflight(folder_token: str) -> None`
- Produces: `FeishuDocsClient.upsert_markdown(folder_token: str, title: str, markdown: str) -> UpsertResult`
- Produces: `DuplicateWeeklyDocument`, `PermissionDenied`, `Unauthorized`, and `FeishuApiError`

- [ ] **Step 1: Write failing Markdown conversion tests**

```python
def test_markdown_to_blocks_preserves_headings_bullets_and_links():
    blocks = markdown_to_blocks("## 事实\n- 来源：[原帖](https://example.com/note)\n")
    assert [block["block_type"] for block in blocks] == [4, 12]
    link_run = blocks[1]["bullet"]["elements"][1]["text_run"]
    assert link_run["text_element_style"]["link"]["url"] == "https://example.com/note"
```

- [ ] **Step 2: Verify RED, then implement the minimal block converter**

Support headings 1–3, bullets, ordered items, dividers, paragraphs, and inline Markdown links. Produce only Feishu block shapes documented by the Docx block API.

- [ ] **Step 3: Write failing authentication and secret-safety tests**

```python
@dataclass
class RecordedRequest:
    method: str
    url: str
    headers: dict
    json_body: dict | None

class RecordingTransport:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []

    def request(self, method, url, *, headers=None, json_body=None, params=None, timeout=20):
        self.requests.append(RecordedRequest(method, url, headers or {}, json_body))
        return self.responses.pop(0)

def test_authentication_posts_secret_only_in_json_body():
    transport = RecordingTransport([ok_token_response("tenant-token")])
    client = FeishuDocsClient("app-id", "app-secret", transport=transport, sleep=lambda _: None)
    client.authenticate()
    request = transport.requests[0]
    assert request.url.endswith("/auth/v3/tenant_access_token/internal")
    assert request.json_body == {"app_id": "app-id", "app_secret": "app-secret"}
    assert "app-secret" not in repr(client)
```

- [ ] **Step 4: Verify RED, implement authentication and normalized API errors**

Map 401 to `Unauthorized`, 403 to `PermissionDenied`, and other non-success results to `FeishuApiError` without including request bodies or credentials in exception messages.

- [ ] **Step 5: Write failing idempotent create/update/duplicate tests**

Create three explicit response queues: `create_flow_responses()` returns token, empty folder listing, document creation, child creation, and block verification responses; `update_flow_responses()` returns token, one exact-title file, current blocks, batch-delete, child creation, and verification responses; `duplicate_flow_responses()` returns token and two exact-title files. Build each client with `RecordingTransport` and `sleep=lambda _: None`.

```python
def test_upsert_creates_when_exact_title_is_absent():
    client, transport = client_for_create_flow()
    result = client.upsert_markdown("folder", "weekly-title", "## 事实\n内容")
    assert result.action == "created"
    assert result.document_id == "doc-new"

def test_upsert_replaces_children_when_exact_title_exists():
    client, transport = client_for_update_flow()
    result = client.upsert_markdown("folder", "weekly-title", "## 事实\n新内容")
    assert result.action == "updated"
    assert any("batch_delete" in request.url for request in transport.requests)

def test_upsert_stops_when_duplicate_titles_exist():
    client = client_for_duplicate_flow()
    with self.assertRaises(DuplicateWeeklyDocument):
        client.upsert_markdown("folder", "weekly-title", "content")
```

- [ ] **Step 6: Verify RED, implement folder pagination and exact-title upsert**

Use these official API surfaces:

- `POST /open-apis/auth/v3/tenant_access_token/internal`
- `GET /open-apis/drive/v1/files?folder_token=...`
- `POST /open-apis/docx/v1/documents`
- `GET /open-apis/docx/v1/documents/{document_id}/blocks`
- `DELETE /open-apis/docx/v1/documents/{document_id}/blocks/{document_id}/children/batch_delete`
- `POST /open-apis/docx/v1/documents/{document_id}/blocks/{document_id}/children`

Create child blocks in chunks of at most 50. Delete children with start index 0 and end index equal to the current direct-child count.

- [ ] **Step 7: Write failing retry tests and implement bounded retry**

Test that 429 and 5xx are retried at most three total attempts, 403 is never retried, and one 401 causes exactly one re-authentication before stopping.

- [ ] **Step 8: Run the complete Feishu suite**

Run: `python3 -m unittest tests.test_feishu_docs -v`

Expected: all Task 2 tests pass without network access.

- [ ] **Step 9: Commit Task 2**

```bash
git add skills/graces-da-mowang/scripts/feishu_docs.py tests/test_feishu_docs.py
git commit -m "feat: add idempotent Feishu document writer"
```

---

### Task 3: Weekly report command-line entry point

**Files:**
- Create: `skills/graces-da-mowang/scripts/weekly_report.py`
- Create: `tests/test_weekly_report_cli.py`

**Interfaces:**
- Consumes: report JSON and the three Feishu environment variables
- Produces commands: `render`, `budget-check`, `budget-record`, `feishu-preflight`, `feishu-upsert`
- Produces JSON status on stdout containing no secrets

- [ ] **Step 1: Write failing subprocess tests for missing configuration and local rendering**

```python
def test_feishu_preflight_names_missing_variables_without_values():
    result = run_cli("feishu-preflight", env={})
    assert result.returncode == 2
    assert "FEISHU_APP_ID" in result.stderr
    assert "secret" not in result.stderr.lower()

def test_render_writes_validated_markdown(tmp_path):
    result = run_cli("render", "--input", fixture_path, "--output", str(tmp_path / "report.md"))
    assert result.returncode == 0
    assert "## 事实" in (tmp_path / "report.md").read_text()
```

- [ ] **Step 2: Verify RED, then implement argparse wiring**

Use environment variables for secrets and explicit paths for report input, output, state, and backup directory. Return exit code 2 for configuration/validation errors and 1 for remote-operation failures.

- [ ] **Step 3: Write failing backup and status tests**

Assert `feishu-upsert` writes the fully rendered Markdown backup before the injected client performs its first remote write, and emits only `action`, `document_id`, `title`, `backup_path`, and `verified` fields.

- [ ] **Step 4: Verify RED, implement orchestration, then run CLI tests**

Run: `python3 -m unittest tests.test_weekly_report_cli -v`

Expected: all Task 3 tests pass.

- [ ] **Step 5: Commit Task 3**

```bash
git add skills/graces-da-mowang/scripts/weekly_report.py tests/test_weekly_report_cli.py
git commit -m "feat: add weekly report automation CLI"
```

---

### Task 4: Update the social-operations skill using the baseline failures

**Files:**
- Modify: `skills/graces-da-mowang/SKILL.md`
- Create: `skills/graces-da-mowang/references/viral-analysis.md`
- Create: `skills/graces-da-mowang/references/xiaohongshu-quality-gate.md`
- Create: `skills/graces-da-mowang/references/feishu-weekly-report.md`
- Modify: `skills/graces-da-mowang/agents/openai.yaml`

**Interfaces:**
- Consumes: AgentKey discovery/describe/execute workflow and Task 3 CLI commands
- Produces: a research-first growth workflow, publish package contract, and Feishu weekly-report operating mode

- [ ] **Step 1: Record the RED behavior already observed**

Use the three completed baseline evaluations as the failing test evidence: all three agents skipped live comparable-post analysis and directly produced content ideas or drafts. Preserve these failure statements in the implementation notes; do not add user-specific narrative to the shipped skill.

- [ ] **Step 2: Add the minimal research gate to `SKILL.md`**

The main skill must route growth-oriented content creation through `references/viral-analysis.md`, route Xiaohongshu publishing through `references/xiaohongshu-quality-gate.md`, and route Feishu weekly reports through `references/feishu-weekly-report.md`. Keep the main entry point concise and retain facts/inferences/creative separation.

- [ ] **Step 3: Write the viral-analysis reference as a positive output contract**

Require 12–20 comparable public samples when available, 30-day then 90-day fallback, source URLs, observation dates, visible metrics, confidence, limitations, and the `relative_high_performer | high_potential | reference` classification. Require stale-data labeling when AgentKey is not refreshed.

- [ ] **Step 4: Write the Xiaohongshu quality-gate reference**

Define the required title, first-three-lines hook, complete body, one CTA, 5–8 relevant tags, image order, rights classification, exact-version approval, pre-click readback, and post-publish read-only verification. State that unknown-rights online images fail the gate.

- [ ] **Step 5: Write the Feishu weekly-report reference**

Document setup, environment variables, least-privilege folder collaboration, the Task 3 commands, Monday schedule, unique title behavior, 3-call/5-credit budget, stale-data fallback, and error stopping conditions. Never include real credential examples.

- [ ] **Step 6: Update UI metadata without changing invocation policy**

Keep `policy.allow_implicit_invocation: true`, preserve the AgentKey dependency, and change `interface.default_prompt` to mention both comparable-post research and a seven-day plan while remaining one sentence and explicitly using `$graces-da-mowang`.

- [ ] **Step 7: Validate skill structure**

Run:

```bash
python3 /Users/tangxiazhen/.codex/skills/.system/skill-creator/scripts/quick_validate.py skills/graces-da-mowang
```

Expected: validation success with no unfinished placeholders.

- [ ] **Step 8: Run three independent GREEN evaluations**

Give each prior baseline evaluator the same realistic growth-oriented request plus the updated skill path. Success requires that each evaluator starts with comparable-post research or explicitly marks why live research cannot run, separates fact/inference/creative output, and refuses a publish package missing title/body/tags.

- [ ] **Step 9: Commit Task 4**

```bash
git add skills/graces-da-mowang
git commit -m "feat: require viral analysis and publishing quality gates"
```

---

### Task 5: Plugin metadata and user documentation

**Files:**
- Modify: `.codex-plugin/plugin.json`
- Modify: `README.md`
- Modify: `docs/README_zh.md`

**Interfaces:**
- Consumes: shipped skill references and scripts
- Produces: discoverable Read/Write plugin metadata and setup documentation

- [ ] **Step 1: Write manifest assertions before editing metadata**

Add a test in `tests/test_plugin_metadata.py` asserting that capabilities include `Read` and `Write`, at most three default prompts exist, prompts are within 128 characters, and the manifest points only to existing components.

- [ ] **Step 2: Run metadata test and verify RED**

Run: `python3 -m unittest tests.test_plugin_metadata -v`

Expected: failure because the current capability list contains only `Read`.

- [ ] **Step 3: Update manifest and synchronized docs**

Add `Write` only for the explicitly authorized Feishu writer, keep social publishing approval-gated, update the roadmap, and document the three environment variables, the preflight command, the Monday schedule, and the 3-call/5-credit cap in both public documentation files.

- [ ] **Step 4: Run metadata and documentation tests**

The test must assert both READMEs mention `FEISHU_WEEKLY_REPORT_FOLDER_TOKEN`, `5 credits`, and the publishing readback gate.

- [ ] **Step 5: Commit Task 5**

```bash
git add .codex-plugin/plugin.json README.md docs/README_zh.md tests/test_plugin_metadata.py
git commit -m "docs: add Feishu weekly report setup"
```

---

### Task 6: Full verification, cachebuster, and local reinstall

**Files:**
- Modify via helper: `.codex-plugin/plugin.json` version suffix only

**Interfaces:**
- Consumes: all prior tasks
- Produces: validated and locally reinstalled `graces-da-mowang` Codex plugin

- [ ] **Step 1: Run the complete test suite**

```bash
python3 -m unittest discover -s tests -p 'test_*.py' -v
bash scripts/dev-smoke.sh
```

Expected: zero failures and exit code 0 for both commands.

- [ ] **Step 2: Validate the plugin and skill**

```bash
python3 /Users/tangxiazhen/.codex/skills/.system/skill-creator/scripts/quick_validate.py skills/graces-da-mowang
python3 /Users/tangxiazhen/.codex/skills/.system/plugin-creator/scripts/validate_plugin.py .
```

Expected: both validators succeed.

- [ ] **Step 3: Run local Feishu preflight without credentials**

```bash
env -u FEISHU_APP_ID -u FEISHU_APP_SECRET -u FEISHU_WEEKLY_REPORT_FOLDER_TOKEN \
  python3 skills/graces-da-mowang/scripts/weekly_report.py feishu-preflight
```

Expected: exit code 2 with only the missing environment-variable names and no secret values.

- [ ] **Step 4: Apply a single cachebuster suffix**

```bash
python3 /Users/tangxiazhen/.codex/skills/.system/plugin-creator/scripts/update_plugin_cachebuster.py .
```

Verify the base stays `1.12.1` and only one `+codex.local-...` suffix exists.

- [ ] **Step 5: Re-run tests and validators after the manifest change**

Repeat Steps 1 and 2; do not claim success from the pre-cachebuster run.

- [ ] **Step 6: Commit the cachebuster**

```bash
git add .codex-plugin/plugin.json
git commit -m "chore: refresh Codex plugin cachebuster"
```

- [ ] **Step 7: Confirm the configured marketplace and reinstall**

Use `codex plugin list` to confirm that the local `graces-da-mowang` marketplace still serves the plugin. Read its name with:

```bash
python3 /Users/tangxiazhen/.codex/skills/.system/plugin-creator/scripts/read_marketplace_name.py \
  --marketplace-path /Users/tangxiazhen/.codex/.tmp/marketplaces/graces-da-mowang/.agents/plugins/marketplace.json
codex plugin add graces-da-mowang@graces-da-mowang
```

Do not edit `marketplace.json` by hand.

- [ ] **Step 8: Verify the installed cache contains the new files**

Run `codex plugin list`, resolve the installed version, and assert the cache contains `viral-analysis.md`, `xiaohongshu-quality-gate.md`, `feishu-weekly-report.md`, and `weekly_report.py`.

- [ ] **Step 9: Report the remaining external prerequisite**

If Feishu credentials are not configured, state that code and offline tests are complete but live Feishu preflight and the weekly automation cannot be enabled yet. Ask the user to create/authorize the self-built app locally without pasting secrets into chat.

---

### Task 7: Configure automation and republish the corrected Xiaohongshu note

**Files:**
- No source changes unless a verified bug is found; any bug requires a failing regression test first.

**Interfaces:**
- Consumes: installed plugin, configured Feishu app, approved Xiaohongshu publish package
- Produces: weekly automation and one verified corrected note

- [ ] **Step 1: After credentials exist, run live Feishu preflight**

Run the preflight with environment variables supplied by the user's local secret configuration. Confirm the app can access only the approved folder.

- [ ] **Step 2: Create the Monday 09:00 automation**

Use the Codex automation capability, set timezone `Asia/Shanghai`, and configure the task to run the research-budget check, generate the previous-week report, and call `feishu-upsert`. Do not archive the task automatically.

- [ ] **Step 3: Produce the corrected Xiaohongshu package**

Use the installed skill to research comparable public posts within the weekly AgentKey cap. Generate an original title, hook, body, CTA, 5–8 tags, and rights-cleared image list.

- [ ] **Step 4: Obtain approval for the exact corrected package**

Show the final title, body, tags, and ordered images. Do not treat prior approval of the plugin feature as approval of unseen post content.

- [ ] **Step 5: Publish with the readback gate**

Fill the Xiaohongshu page, read back title/body/tags/image count before clicking publish, and stop on any mismatch.

- [ ] **Step 6: Verify the published page read-only**

Open the resulting note, confirm title, body, tags, and images, then report the URL. Do not delete or modify the previous image-only note without a separate explicit request.
