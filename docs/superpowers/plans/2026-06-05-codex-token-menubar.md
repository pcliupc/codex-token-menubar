# Codex Token 菜单栏工具 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

> 公开说明：本文档已做路径脱敏；当前实现版本采用滚动窗口 `24h / 7d / 30d / 累计`，以下计划表述已同步为公开仓库中的最终口径。

**Goal:** Build a local desktop token dashboard that indexes Codex session logs into SQLite and shows `24h`、`7d`、`30d`、`累计` usage without any model call in normal usage.

**Architecture:** Use a single Python codebase so the parser, indexer, CLI, and tray app all share the same logic. Reuse the proven parsing rules from the existing `codex-token-usage` skill, persist normalized events and rollups in SQLite, and let a lightweight PySide6 system-tray app read only aggregated data. Keep “当前 session” out of v1 critical path; ship time-based aggregates first.

**Tech Stack:** Python 3.12+, `sqlite3`, PySide6, `pytest`, `pytest-qt`, `ruff`, `pyinstaller` (packaging), Codex session files under `<codex-home>`.

**Working directory note:** This plan assumes all commands run from the repository root. If git has not been initialized yet, skip commit steps until repository setup is complete.

---

## File Structure

**Use current project root:**
- `<project-root>/`

**Create application code:**
- `<project-root>/pyproject.toml`
- `<project-root>/README.md`
- `<project-root>/src/codex_token_menubar/__init__.py`
- `<project-root>/src/codex_token_menubar/config.py`
- `<project-root>/src/codex_token_menubar/paths.py`
- `<project-root>/src/codex_token_menubar/models.py`
- `<project-root>/src/codex_token_menubar/parser.py`
- `<project-root>/src/codex_token_menubar/store.py`
- `<project-root>/src/codex_token_menubar/indexer.py`
- `<project-root>/src/codex_token_menubar/queries.py`
- `<project-root>/src/codex_token_menubar/cli.py`
- `<project-root>/src/codex_token_menubar/ui/__init__.py`
- `<project-root>/src/codex_token_menubar/ui/tray.py`
- `<project-root>/src/codex_token_menubar/ui/panel.py`

**Create tests and fixtures:**
- `<project-root>/tests/conftest.py`
- `<project-root>/tests/fixtures/session_a.jsonl`
- `<project-root>/tests/fixtures/session_b.jsonl`
- `<project-root>/tests/test_parser.py`
- `<project-root>/tests/test_store.py`
- `<project-root>/tests/test_indexer.py`
- `<project-root>/tests/test_queries.py`
- `<project-root>/tests/test_cli.py`
- `<project-root>/tests/test_ui_panel.py`

**Create packaging/help files:**
- `<project-root>/scripts/build_macos.sh`
- `<project-root>/scripts/build_windows.ps1`

**Reference inputs:**
- `<project-root>/docs/superpowers/specs/2026-06-05-codex-token-menubar-design.md`
- Existing `codex-token-usage` parsing logic, ported into this repository instead of depending on an external script path.

## Data And Runtime Decisions

- **Project form:** standalone desktop helper, not Codex plugin, not browser extension.
- **Primary platform target:** macOS and Windows with one shared codebase and one visual language.
- **UI runtime:** PySide6 `QSystemTrayIcon` + compact popup window. This supports macOS menu bar and Windows tray with one codebase.
- **DB path:** `<codex-home>/token-usage/token_usage.db`
- **App state path:** `<codex-home>/token-usage/app_state.json`
- **Scan roots:** `<codex-home>/sessions/**` and `<codex-home>/archived_sessions/*`
- **Period boundary:** rolling `24h / 7d / 30d`, default from host OS timezone.
- **Output token formula:** `output_tokens + reasoning_output_tokens`
- **Uncached input formula:** `input_tokens - cached_input_tokens`
- **Current session:** explicitly deferred from v1 delivery; add only after `24h / 7d / 30d / cumulative` is stable.

## Task 1: Scaffold The Standalone Python App

**Files:**
- Create: `<project-root>/pyproject.toml`
- Create: `<project-root>/README.md`
- Create: `<project-root>/src/codex_token_menubar/__init__.py`
- Create: `<project-root>/src/codex_token_menubar/config.py`
- Create: `<project-root>/src/codex_token_menubar/paths.py`
- Create: `<project-root>/tests/conftest.py`

- [ ] **Step 1: Create the source tree under the current project root**

Run:

```bash
mkdir -p "<project-root>/src/codex_token_menubar/ui" "<project-root>/tests/fixtures" "<project-root>/scripts"
```

Expected: the current project root contains `src/`, `tests/`, and `scripts/`.

- [ ] **Step 2: Write the packaging and dependency manifest**

Add a `pyproject.toml` with:

```toml
[project]
name = "codex-token-menubar"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = ["PySide6>=6.8", "pytest>=8.3", "pytest-qt>=4.4"]

[project.scripts]
codex-token-menubar = "codex_token_menubar.cli:main"
codex-token-menubar-ui = "codex_token_menubar.ui.tray:main"
```

Expected: the project can expose both a CLI entry point and a tray app entry point.

- [ ] **Step 3: Write config and path helpers first**

Create minimal functions that return:

```python
def codex_home() -> Path: ...
def app_dir() -> Path: ...
def database_path() -> Path: ...
def state_path() -> Path: ...
def session_roots() -> list[Path]: ...
```

Expected: app paths are centralized and no hard-coded absolute paths appear in runtime code.

- [ ] **Step 4: Write a failing smoke test for path creation**

Add:

```python
def test_database_path_is_under_codex_home(tmp_path, monkeypatch):
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / ".codex"))
    assert "token-usage" in str(database_path())
```

Run:

```bash
cd "<project-root>" && python3 -m pytest tests/test_store.py -q
```

Expected: FAIL because `test_store.py` or `database_path()` does not exist yet.

- [ ] **Step 5: Add the first focused test module and make it pass**

Create `tests/test_store.py` with the smoke test above and implement the minimal helpers needed for it to pass.

Run:

```bash
cd "<project-root>" && python3 -m pytest tests/test_store.py -q
```

Expected: PASS.

- [ ] **Step 6: Commit the scaffold**

```bash
git -C "<project-root>" add -- .
git -C "<project-root>" commit -m "chore: scaffold codex token menubar app"
```

## Task 2: Freeze The Parser Contract With Fixtures

**Files:**
- Create: `<project-root>/src/codex_token_menubar/models.py`
- Create: `<project-root>/src/codex_token_menubar/parser.py`
- Create: `<project-root>/tests/fixtures/session_a.jsonl`
- Create: `<project-root>/tests/fixtures/session_b.jsonl`
- Create: `<project-root>/tests/test_parser.py`

- [ ] **Step 1: Build two minimal fixture sessions**

Create one fixture that includes:
- valid `token_count` lines
- a `task_started` line
- one malformed JSON line
- both `last_token_usage` and `total_token_usage`

Create another fixture that includes:
- reasoning output
- cached input
- a non-token event

Expected: the parser test surface covers the actual edge cases already seen in the skill script.

- [ ] **Step 2: Write failing parser tests before implementation**

Add tests for:

```python
def test_parser_extracts_last_token_usage_events(): ...
def test_parser_combines_output_and_reasoning_output(): ...
def test_parser_skips_non_token_events_and_bad_lines(): ...
def test_parser_can_find_latest_task_started_boundary(): ...
```

Run:

```bash
cd "<project-root>" && python3 -m pytest tests/test_parser.py -q
```

Expected: FAIL because parser/model functions are not implemented.

- [ ] **Step 3: Implement normalized models**

Add dataclasses for:

```python
@dataclass
class TokenUsage:
    input_tokens: int
    cached_input_tokens: int
    output_tokens: int
    total_tokens: int

@dataclass
class TokenEvent:
    session_id: str
    event_ts: datetime
    usage: TokenUsage
    source_path: Path
```

Expected: downstream indexer/store code can use one normalized event shape.

- [ ] **Step 4: Port parser rules from the existing skill script**

Implement parser helpers equivalent to:
- `parse_timestamp`
- `extract_session_id`
- `find_latest_task_started`
- `iter_token_events`

But keep them modular and reusable instead of one monolithic script.

Expected: parser behavior matches the current proven token accounting rules.

- [ ] **Step 5: Run parser tests**

```bash
cd "<project-root>" && python3 -m pytest tests/test_parser.py -q
```

Expected: PASS.

- [ ] **Step 6: Commit the parser contract**

```bash
git -C "<project-root>" add -- .
git -C "<project-root>" commit -m "feat: add token event parser"
```

## Task 3: Build The SQLite Schema And Repository Layer

**Files:**
- Modify: `<project-root>/src/codex_token_menubar/models.py`
- Create: `<project-root>/src/codex_token_menubar/store.py`
- Modify: `<project-root>/tests/test_store.py`

- [ ] **Step 1: Write failing schema tests**

Add tests for:

```python
def test_store_initializes_required_tables(tmp_path): ...
def test_store_upserts_session_without_duplication(tmp_path): ...
def test_store_persists_file_checkpoint(tmp_path): ...
```

Run:

```bash
cd "<project-root>" && python3 -m pytest tests/test_store.py -q
```

Expected: FAIL because schema init and repository methods do not exist.

- [ ] **Step 2: Create the schema with explicit uniqueness rules**

Create tables:
- `sessions`
- `token_events`
- `daily_rollups`
- `file_checkpoints`

Use these uniqueness constraints:
- `sessions.session_id` unique
- `token_events(session_id, event_ts)` unique
- `daily_rollups(period_date)` unique
- `file_checkpoints(session_file)` unique

Expected: reindexing the same file cannot double-insert the same event rows.

- [ ] **Step 3: Implement repository methods**

Implement:

```python
def init_db(conn): ...
def upsert_session(conn, session_id, session_file, first_seen_at, last_seen_at): ...
def insert_token_events(conn, events): ...
def upsert_file_checkpoint(conn, checkpoint): ...
def replace_daily_rollup(conn, period_date, usage): ...
```

Expected: indexer code can write idempotently without custom SQL scattered across modules.

- [ ] **Step 4: Run store tests**

```bash
cd "<project-root>" && python3 -m pytest tests/test_store.py -q
```

Expected: PASS.

- [ ] **Step 5: Commit the schema layer**

```bash
git -C "<project-root>" add -- .
git -C "<project-root>" commit -m "feat: add sqlite storage for token usage"
```

## Task 4: Implement Incremental Indexing Over Session Logs

**Files:**
- Create: `<project-root>/src/codex_token_menubar/indexer.py`
- Modify: `<project-root>/src/codex_token_menubar/store.py`
- Create: `<project-root>/tests/test_indexer.py`

- [ ] **Step 1: Write failing indexer tests**

Add tests for:

```python
def test_indexer_processes_new_session_file(tmp_path): ...
def test_indexer_resumes_from_last_offset(tmp_path): ...
def test_indexer_rebuilds_when_file_is_truncated(tmp_path): ...
def test_indexer_deduplicates_when_session_moves_to_archived(tmp_path): ...
```

Run:

```bash
cd "<project-root>" && python3 -m pytest tests/test_indexer.py -q
```

Expected: FAIL because indexer logic is not implemented.

- [ ] **Step 2: Implement filesystem discovery**

Implement:

```python
def discover_session_files() -> list[Path]: ...
def stat_signature(path: Path) -> tuple[int | None, int, int]: ...
```

The signature should include:
- inode when available
- file size
- integer mtime

Expected: the indexer can decide append-only, unchanged, or rebuild.

- [ ] **Step 3: Implement checkpoint-aware scanning**

Implement:

```python
def index_path(path: Path, conn) -> IndexResult: ...
def rebuild_path(path: Path, conn) -> IndexResult: ...
def refresh_all(conn) -> RefreshSummary: ...
```

Rules:
- appended file -> read from `last_offset`
- truncated/replaced file -> delete old rows for that session then rebuild
- archived move -> keep one `session_id`, update file path only

Expected: warm refresh scans only new bytes in growing files.

- [ ] **Step 4: Recompute touched daily rollups during refresh**

When new events are inserted, recalculate only the affected days instead of all history.

Expected: refresh cost remains proportional to changed files and changed dates.

- [ ] **Step 5: Run indexer tests**

```bash
cd "<project-root>" && python3 -m pytest tests/test_indexer.py -q
```

Expected: PASS.

- [ ] **Step 6: Commit the incremental indexer**

```bash
git -C "<project-root>" add -- .
git -C "<project-root>" commit -m "feat: add incremental session indexer"
```

## Task 5: Add Aggregate Queries For Today, Week, Month, And Cumulative

**Files:**
- Create: `<project-root>/src/codex_token_menubar/queries.py`
- Create: `<project-root>/tests/test_queries.py`

- [ ] **Step 1: Write failing query tests**

Add tests for:

```python
def test_today_query_uses_local_natural_day(tmp_path): ...
def test_week_query_starts_on_monday(tmp_path): ...
def test_month_query_uses_calendar_month(tmp_path): ...
def test_cumulative_query_sums_all_rollups(tmp_path): ...
def test_top_sessions_query_returns_sorted_rows(tmp_path): ...
```

Run:

```bash
cd "<project-root>" && python3 -m pytest tests/test_queries.py -q
```

Expected: FAIL because aggregate query helpers are not implemented.

- [ ] **Step 2: Implement reusable range helpers**

Implement:

```python
def today_bounds(now, tz): ...
def week_bounds(now, tz): ...
def month_bounds(now, tz): ...
```

Expected: all time-window logic is centralized and testable.

- [ ] **Step 3: Implement the aggregate read model**

Implement:

```python
def get_period_summary(conn, period: str, now, tz) -> dict: ...
def get_cumulative_summary(conn) -> dict: ...
def get_top_sessions(conn, start, end, limit=5) -> list[dict]: ...
```

Each summary must return:
- `total_tokens`
- `input_tokens`
- `cached_input_tokens`
- `uncached_input_tokens`
- `output_tokens`
- `cache_hit_rate`

Expected: UI and CLI can share one summary format.

- [ ] **Step 4: Run query tests**

```bash
cd "<project-root>" && python3 -m pytest tests/test_queries.py -q
```

Expected: PASS.

- [ ] **Step 5: Commit the read layer**

```bash
git -C "<project-root>" add -- .
git -C "<project-root>" commit -m "feat: add token summary queries"
```

## Task 6: Ship A CLI First So The Data Layer Is Usable Without UI

**Files:**
- Create: `<project-root>/src/codex_token_menubar/cli.py`
- Create: `<project-root>/tests/test_cli.py`
- Modify: `<project-root>/README.md`

- [ ] **Step 1: Write failing CLI tests**

Add tests for commands:

```text
codex-token-menubar refresh
codex-token-menubar summary --period today
codex-token-menubar summary --period week
codex-token-menubar summary --period month
codex-token-menubar summary --period cumulative
```

Include one JSON output mode and one table output mode.

Run:

```bash
cd "<project-root>" && python3 -m pytest tests/test_cli.py -q
```

Expected: FAIL because CLI entry points are missing.

- [ ] **Step 2: Implement the CLI surface**

Expose subcommands:

```python
refresh
summary
doctor
```

`doctor` should report:
- whether `<codex-home>` exists
- database path
- indexed session count
- last refresh timestamp

Expected: the app remains debuggable without opening the tray UI.

- [ ] **Step 3: Document the local workflow**

Add README sections:
- install
- first refresh
- summary commands
- tray app start
- known v1 limitation: no current-session stats

Expected: future implementation or packaging work does not depend on hidden knowledge.

- [ ] **Step 4: Run CLI tests**

```bash
cd "<project-root>" && python3 -m pytest tests/test_cli.py -q
```

Expected: PASS.

- [ ] **Step 5: Commit the CLI**

```bash
git -C "<project-root>" add -- .
git -C "<project-root>" commit -m "feat: add codex token dashboard cli"
```

## Task 7: Build The Tray App And Compact Summary Panel

**Files:**
- Create: `<project-root>/src/codex_token_menubar/ui/tray.py`
- Create: `<project-root>/src/codex_token_menubar/ui/panel.py`
- Create: `<project-root>/tests/test_ui_panel.py`

- [ ] **Step 1: Write failing UI tests for the read-only panel**

Add tests that assert the panel renders four cards:
- `24h`
- `7d`
- `30d`
- `累计`

And each card shows:
- total
- input
- cached
- uncached
- output
- hit rate

Run:

```bash
cd "<project-root>" && python3 -m pytest tests/test_ui_panel.py -q
```

Expected: FAIL because the panel widget does not exist.

- [ ] **Step 2: Implement the compact summary panel**

Create a widget that:
- reads summaries from SQLite only
- never scans `.jsonl` on open
- shows last refresh time
- exposes a `刷新` button

Expected: open latency depends only on local DB reads.

- [ ] **Step 3: Implement the tray integration**

Create a tray app that:
- starts with a tray icon
- opens the panel on click
- offers `刷新` and `退出`
- optionally offers `打开数据目录`

Expected: the app is useful as a background helper instead of a full windowed application.

- [ ] **Step 4: Run UI tests**

```bash
cd "<project-root>" && python3 -m pytest tests/test_ui_panel.py -q
```

Expected: PASS.

- [ ] **Step 5: Do one manual smoke run**

Run:

```bash
cd "<project-root>" && python3 -m codex_token_menubar.cli refresh && python3 -m codex_token_menubar.ui.tray
```

Expected: refresh succeeds and the tray app opens with non-empty or empty-state summaries, but without crashing.

- [ ] **Step 6: Commit the tray UI**

```bash
git -C "<project-root>" add -- .
git -C "<project-root>" commit -m "feat: add tray ui for token dashboard"
```

## Task 8: Add Packaging, Cross-Platform Notes, And Release Checks

**Files:**
- Create: `<project-root>/scripts/build_macos.sh`
- Create: `<project-root>/scripts/build_windows.ps1`
- Modify: `<project-root>/README.md`

- [ ] **Step 1: Add packaging scripts**

Provide one build script for macOS and one for Windows using `pyinstaller`, with output names such as:
- `Codex Token Usage.app`
- `CodexTokenUsage.exe`

Expected: the runtime can be packaged without manually reconstructing the build command each time.

- [ ] **Step 2: Document platform-specific behavior**

Add README notes for:
- macOS menu bar permissions and app notarization deferred
- Windows system tray behavior
- local file access assumptions
- why browser extension is not the primary architecture

Expected: cross-platform constraints are explicit before implementation starts.

- [ ] **Step 3: Run the full non-UI test suite**

```bash
cd "<project-root>" && python3 -m pytest tests/test_parser.py tests/test_store.py tests/test_indexer.py tests/test_queries.py tests/test_cli.py -q
```

Expected: PASS.

- [ ] **Step 4: Run lint**

```bash
cd "<project-root>" && python3 -m ruff check src tests
```

Expected: PASS.

- [ ] **Step 5: Commit the release baseline**

```bash
git -C "<project-root>" add -- .
git -C "<project-root>" commit -m "chore: add packaging and release docs"
```

## Acceptance Checklist

- [ ] Day/week/month/cumulative summaries come from SQLite, not raw `.jsonl` scans at read time.
- [ ] Normal usage requires zero model calls.
- [ ] Refresh is incremental and materially faster than full rescans after the first run.
- [ ] Archived sessions do not double-count usage.
- [ ] Breakdown includes input, cached input, uncached input, output, total, and hit rate.
- [ ] macOS tray app works locally.
- [ ] Windows packaging path is documented even if only macOS is manually verified in the first implementation pass.
- [ ] “Current session” is clearly documented as deferred or experimental, not silently omitted.

## Implementation Notes

- Prefer moving prior `codex-token-usage` parser logic into reusable modules in this repository instead of shelling out to any external script.
- Keep the CLI and UI on top of the same query functions; do not maintain two separate summary code paths.
- Do not add charting, sync, or browser-extension experiments to v1.
- If a later phase revives “current session,” implement it as an additive query path behind a separate CLI/UI label such as `实验性`.

Plan complete and saved to `docs/superpowers/plans/2026-06-05-codex-token-menubar.md`. Two execution options:

**1. Subagent-Driven (recommended)** - I dispatch a fresh subagent per task, review between tasks, fast iteration

**2. Inline Execution** - Execute tasks in this session using executing-plans, batch execution with checkpoints

**Which approach?**
