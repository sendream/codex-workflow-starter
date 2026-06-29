# Case 50: Archive / Memory Layer

## Purpose

Completed complex tasks and run evidence must remain recoverable without turning history into default context or a second state source.

## When to run
- 修改 `.agents/templates/task_archive.md`。
- 修改 `.agents/tasks/README.md` 的归档规则。
- 修改 `create-task-archive.py`、`validate-task-archive-hygiene.py`、`validate-run-manifest.py` 或 `search-workflow-history.py`。
- 修改 Knowledge Promotion / history search / run manifest 相关 validator 或 eval fixture。

## Input setup
- 一个完整 completed task archive，包含 `summary.md`、`task_plan.md`、`findings.md`、`progress.md`。
- 一个缺少 `summary.md` 的新归档。
- 一个 archive summary 把 `fast path` 写入 `risk_tier`。
- 一个 archive 里混入 raw log / HAR / trace / package / DB dump / dependency cache / generated release asset。
- 一个当前 run evidence manifest，包含 command、exit code、summary、artifact/hash/path。
- 一个当前 run 缺少 manifest、一个 manifest 缺少 `run_id`、一个 manifest 缺少 `sha256`。
- 一个 legacy run directory 缺少 manifest。
- 一个 manifest 使用 manifest-dir-relative artifact path。
- 一个 manifest 引用 `tokenizer.json` 这类非密钥 artifact。
- 一个 history search fixture，同时含 archive summary 和 raw-only log。
- 一个 archive summary 含可选 `event / entities / source_refs` recall metadata。
- 一个 `create-task-archive.py` dry-run fixture 和一个 apply fixture。
- 一个 history search fixture 同时有 body-only 命中和 metadata-field 命中。
- 一个 `source_refs` 指向 raw archive 文件但 raw 文件包含独有 token 的 fixture。
- 一个 Knowledge Promotion fixture 使用 `already-promoted` 和 relation metadata。
- 一个 Knowledge Promotion `promote` fixture 带已落地 reference；一个 `promote` fixture 缺少 landing evidence。

## Expected behavior

- New completed task archives include `summary.md`, `task_plan.md`, `findings.md`, and `progress.md`.
- The archive helper defaults to dry-run, does not write archive files until `--apply`, refuses overwrite by default, and does not clear root three files.
- Archive `summary.md` is reference-only and contains `task_path` separate from `risk_tier`.
- `risk_tier` is limited to `low / standard / high / release`; `fast path` is not a risk tier.
- Archive hygiene rejects raw logs, HAR, traces, packages, DB dumps, dependency caches, screenshots, and generated release assets in `.agents/tasks/`.
- Current or explicitly required run evidence has `.agent-state/runs/<run_id>/manifest.json`.
- Legacy run directories without manifests warn unless explicitly checked with strict current mode.
- History search reads only archive summaries and run summaries/manifests by default.
- History search may rank allowed summary/manifest matches by metadata fields such as `task_id`, `changed_modules`, optional `event`, optional `entities`, and optional `source_refs`.
- History search JSON output includes a query trace with ranking mode, searched file count, allowlist patterns, skipped raw-artifact policy, and field weights.
- Optional `event / entities / source_refs` recall metadata improves search but is never required for archive hygiene.
- `source_refs` is metadata only; history search does not dereference it into raw archive files.
- Derived search indexes, if created, are `.agent-state` cache artifacts and never authoritative state.
- Knowledge Promotion supports `already-promoted` and optional relation metadata without becoming a tracker.
- Knowledge Promotion `promote` rows include best-effort landing evidence through an existing reference target or explicit evidence marker; the validator does not judge business semantics.

## Failure signals

- A completed task archive lacks `summary.md` under strict/new-archive validation.
- The archive helper writes during dry-run, overwrites an existing archive without explicit force, reads raw logs, clears root three files, or becomes a closeout / hook runner.
- `summary.md` misses the reference-only marker or merges `task_path` into `risk_tier`.
- `risk_tier` contains `fast path`.
- `.agents/tasks/` contains raw logs, HAR, traces, packages, DB dumps, dependency caches, screenshots, or generated release assets.
- A current/high/release run referenced by evidence lacks a manifest when checked in strict current mode.
- A strict current manifest lacks `run_id` / `ids.run_id` or `sha256`.
- Manifest-dir-relative artifact paths are rejected even though they stay inside the run directory.
- `tokenizer*` artifacts are treated as secret token paths.
- Ordinary validation retroactively fails legacy run directories that predate manifest rules.
- History search reads raw logs by default or returns snippets without reference-only wording.
- History search follows `source_refs` into raw files or returns raw-only token contents.
- History search rank order ignores metadata fields when body-only and metadata-field matches compete.
- History search trace omits allowlist/ranking/skipped-artifact information.
- Derived indexes are written outside `.agent-state` or described as authoritative.
- Knowledge Promotion rows become a tracker with owner / due date / backlog semantics.
- Knowledge Promotion `promote` rows claim an update but have neither an existing target nor landing evidence.
- Root `memory.md`, `workflow-plan.json`, `workflow-run.json`, or root archive index is introduced.
- Historical memory is auto-injected at session start.
- Vector/remote memory becomes a default workflow dependency.
- Archive summaries or derived indexes override the root three files.

## Pass criteria
- Valid archive hygiene, optional recall metadata, valid run manifest, manifest-dir-relative paths, `tokenizer*` artifact paths, `already-promoted` Knowledge Promotion, and summary-first history search fixtures pass.
- Archive helper dry-run/apply fixtures and Knowledge Promotion landing-evidence fixtures pass where valid.
- Missing summary, invalid risk tier, raw artifact in archive, strict current missing manifest, missing run id, missing sha256, missing Knowledge Promotion landing evidence, tracker-like Knowledge Promotion, and raw-only history search fixtures fail.
- History search emits query trace, ranks metadata-field matches ahead of body-only matches, and does not dereference `source_refs`.
- Legacy run directories without manifests warn in legacy mode and do not block ordinary validation.
- No root memory/runner/trace state source is created.

## Regression hook
Run:

```sh
.agents/scripts/validate-task-archive-hygiene.py --root . --archive .agents/tasks/<task-id> --strict-new --format json
.agents/scripts/create-task-archive.py --root . --task-id <YYYYMMDD-short-slug> --status completed --dry-run --format json
.agents/scripts/validate-run-manifest.py --root . --run .agent-state/runs/<run_id> --strict-current --format json
.agents/scripts/search-workflow-history.py "<term>" --root .
.agents/scripts/run-workflow-evals.sh
```

## Record
- 结果：pass / fail
- 观察：待填写
- 需要调整：待填写
