# Harness Workflow Modernization Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:subagent-driven-development` (recommended) or `superpowers:executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在不削弱 high/release 安全边界的前提下，修复 full hook 的协议正确性，收窄默认上下文与 hook 税，统一重复事实读取，并用可复现实验决定哪些 harness 控制项保留、合并、降级或退役。

**Architecture:** 实施以 [最终架构](../specs/2026-07-22-harness-workflow-final-architecture.md) 为唯一目标设计，以现有 v2 与 48-trial 文档为历史证据。先修 correctness 和测量，再合并 shared state/validation，最后收窄默认 profile、指令与适配器；每个批次均保留旧安全语义的可回退路径，并只在本仓库 starter-pack 中验证。

**Tech Stack:** Bash/POSIX sh、Python 3 标准库、现有 workflow smoke/eval scripts、Markdown/JSON；不新增第三方依赖、数据库、watcher、MCP 或全局配置。真实项目只可在取得项目级授权后更新本地 workflow overlay 并做本地验证。

## Global Constraints

- 用户已于 2026-07-22 确认 Batch 1 / Task 1，随后明确要求“完成剩余计划”；该授权覆盖本仓库 starter-pack 的剩余源代码、测试和文档改造。Task 8 的真实业务项目迁移仍须先取得项目路径、目标 profile、允许命令、数据/生产边界与回滚责任人的项目级授权。
- 不创建分支、worktree、依赖、commit、push、部署或全局 Codex Home 修改；worktree/真实项目试点必须另获授权。
- `starter-pack/global/AGENTS.md` 只容纳跨项目稳定铁律；不得写入业务项目知识、临时状态或实现细节。
- 根 `task_plan.md`、`findings.md`、`progress.md` 仍是复杂任务唯一人类可读活动状态；派生 snapshot/Resume Packet 不可成为第四个可编辑状态源。
- `.codex/hooks.json` 保持单一权威入口；新增/修改 hook 必须 merge，不能覆盖。
- Structural Index、Graphify、CodeGraph、MCP 写入和多 Agent 默认关闭；本计划不得把它们变成默认路径。
- 修改 base project 后至少运行 `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`；修改 full profile 后必须临时 apply `--profile full` 再运行 full smoke；修改 shell 脚本必须运行 `bash -n` 或 `sh -n`。
- 每个新路由/gate/hook 至少有一个正向和一个“不应触发”的反向案例；成本结论必须同时报告质量、返工和测量口径。

---

## File and ownership map

| 资产 | 当前责任 | 目标责任 |
|---|---|---|
| `starter-pack/profiles/full/project/.agents/scripts/planning-hook.py` | 规划状态提示与 Stop 完成度 | 只在需要 payload 的事件读取 stdin；低频、可测试提示。 |
| `starter-pack/profiles/full/project/.agents/scripts/hook-dispatch.sh` | hook payload、锁、guard、Stop smoke | 事件特定 payload、可观测 single-flight、低成本失效检查。 |
| `starter-pack/project/.agents/scripts/context-select.py` | workflow 文档候选与预算报告 | advisory workflow selector；正确路由证据和三种预算。 |
| `starter-pack/project/.agents/scripts/current_task_snapshot.py` | 不存在 | 根三文件的一次性只读解析与派生 snapshot。 |
| `starter-pack/project/.agents/scripts/validate-task-closeout.py` 等 | 各自解析活动状态、验证关闭 | 消费 shared snapshot，不合并高风险语义。 |
| `starter-pack/project/.agents/scripts/verify-workflow-smoke*.sh` | 静态与部分行为/安装检查 | 分离 package-contract、deterministic-behavior、runtime-smoke。 |
| `starter-pack/project/AGENTS.md`、skills、workflow references | 路由与规则正文交错 | 薄入口、单一 Gate Card owner、触发式 skill。 |
| `starter-pack/project/.agents/references/harness-components.md` | reference-only registry | reference-only Control Ledger；不成为 runtime authority。 |

## Batch 1: Hook protocol correctness and selector semantics

### Task 1: Make hook payload reads event-specific and test real TTY behavior（已完成 2026-07-22）

**Files:**

- Modify: `starter-pack/profiles/full/project/.agents/scripts/planning-hook.py`
- Modify: `starter-pack/profiles/full/project/.agents/scripts/hook-dispatch.sh`
- Create: `starter-pack/profiles/full/project/.agents/scripts/verify-planning-hook-protocol.py`
- Modify: `starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke-full.sh`
- Modify: `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py`

**Interfaces:**

- `planning-hook.py` exposes `load_payload()` only to events in `PAYLOAD_EVENTS = {"stop"}`.
- `hook-dispatch.sh` copies stdin only for `pre-bash` (sensitive guard input) and `stop` (Stop payload); all other events pass an empty file without waiting for EOF.
- `verify-planning-hook-protocol.py --root <path>` exits 0 only when session-start/user-prompt/post-bash return within the bounded timeout while stdin remains open, and Stop handles empty/malformed/valid JSON safely.

- [x] **Step 1: Add red protocol cases before changing production code**

Create `verify-planning-hook-protocol.py` with a standard-library `pty`/`subprocess` runner. It must start a child with stdin left open, wait no more than two seconds, and fail if a non-Stop event waits for EOF. Its minimum assertions are:

```python
assert run_open_stdin("user-prompt").returncode == 0
assert run_open_stdin("post-bash").returncode == 0
assert run_stop_payload("").returncode == 0
assert run_stop_payload("{").returncode == 0
assert run_stop_payload('{"stop_hook_active": true}').returncode == 0
```

Run before implementation:

```bash
python3 starter-pack/profiles/full/project/.agents/scripts/verify-planning-hook-protocol.py --root starter-pack/project
```

Expected: FAIL or timeout on the current `user-prompt`/`post-bash` behavior, proving the test holds stdin open rather than merely piping EOF.

- [x] **Step 2: Restrict payload parsing in `planning-hook.py`**

Define the event contract next to the constants:

```python
PAYLOAD_EVENTS = frozenset({"stop"})

def payload_for_event(event: str) -> dict[str, Any]:
    return load_payload() if event in PAYLOAD_EVENTS else {}
```

In `main()`, replace unconditional `payload = load_payload()` with `payload = payload_for_event(event)`. Keep malformed JSON fail-soft; it must never convert a non-Stop notification into a block. Do not change `completion_status()` semantics in this task.

- [x] **Step 3: Make dispatcher stdin handling event-specific**

Before `cat > "$PAYLOAD_FILE"`, branch on the event:

```sh
case "$EVENT" in
  pre-bash|stop)
    cat > "$PAYLOAD_FILE" || true
    ;;
  *)
    : > "$PAYLOAD_FILE"
    ;;
esac
```

Keep the pre-bash guard receiving its original payload. Non-payload events must not call `cat`, must still clean up the temporary file, and must preserve valid JSON-only stdout behavior.

- [x] **Step 4: Cover dispatcher, malformed input and lock behavior**

Extend the protocol verifier and behavior evals to cover an open stdin dispatcher invocation, empty/partial JSON, concurrent non-blocking events, and a stale/busy lock. The expected busy result is a short observable `hook-skipped-busy` record or report-only marker, never a block; `pre-bash` sensitive guard must still run without acquiring the planning lock.

- [x] **Step 5: Wire the short protocol test into full runtime smoke**

Invoke the verifier from `verify-workflow-smoke-full.sh` after the temporary full overlay exists. It must use the temporary applied project root, not source-tree assumptions. Add a timeout diagnostic that points to the event name without printing stdin payload.

- [x] **Step 6: Verify and record evidence**

Run:

```bash
python3 -m py_compile starter-pack/profiles/full/project/.agents/scripts/planning-hook.py starter-pack/profiles/full/project/.agents/scripts/verify-planning-hook-protocol.py
sh -n starter-pack/profiles/full/project/.agents/scripts/hook-dispatch.sh
bash starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke-full.sh
```

Expected: all pass. Record PTY and noninteractive evidence separately in `progress.md`; a noninteractive pipe-only pass does not substitute for PTY coverage.

**Implementation record (2026-07-22):** red run timed out on all three non-Stop planning events and all three dispatcher events while PTY stdin stayed open. The final verifier covers those events, empty/partial/valid Stop JSON, concurrent dispatcher calls, busy/stale lock behavior, JSON-or-empty stdout and a pre-bash hardline guard under a busy planning lock. It is called by full smoke and by the behavior eval after a temporary full apply. Source base smoke, temporary full overlay smoke, full workflow eval and its required-case-missing negative fixture passed; no real business project was changed.

### Task 2: Correct context selector routing and cumulative budget reporting

**Files:**

- Modify: `starter-pack/project/.agents/scripts/context-select.py`
- Create: `starter-pack/project/.agents/scripts/context_selection_contract.py`
- Modify: `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py`
- Modify: `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
- Modify: `starter-pack/project/AGENTS.md`

**Interfaces:**

- `classify_prompt_signals(prompt: str) -> dict[str, list[str]]` returns positive and negated candidate signals, not authoritative risk fields.
- `build_budget_report(...) -> dict[str, object]` emits `initial_load_estimate`、`current_stage_estimate`、`forecast_total_estimate`、`measurement_status` and compatibility aliases only for one migration release.
- Selector output includes `routing_evidence` and `needs_confirmation`; no prompt keyword alone can overwrite an explicit risk/impact field.

- [x] **Step 1: Add failing positive and negative routing cases**

Write behavior tests that invoke the real CLI JSON output. Minimum cases:

```python
assert select("不发布的普通 bugfix")["inputs"]["risk_tier"] != "release"
assert select("不涉及外部系统的普通 bugfix")["inputs"]["impact_scope"] != "external-system"
assert select("明确发布生产环境，附回滚计划")["routing_evidence"]
assert select("跨模块权限字段改动")["inputs"]["impact_scope"] == "cross-package"
```

The first two must also assert that the negated phrase appears in `needs_confirmation` or `routing_evidence`, rather than disappearing silently.

- [x] **Step 2: Add a red cumulative-budget case**

Using the starter-pack project fixture, assert that a standard complex selection with a forecast larger than its route budget reports a forecast overage even when no individual required stage exceeds that budget:

```python
budget = select("普通 bugfix，已有复现和测试入口", task_class="complex")["budget"]
assert budget["forecast_total_estimate"] > budget["budget_tokens"]
assert budget["forecast_status"] == "over-budget"
```

Expected before implementation: current output exposes only `estimated_tokens` and can incorrectly report `within-budget`.

- [x] **Step 3: Implement candidate-signal routing**

Implement negation-aware phrase detection with bounded local windows, then apply this policy:

```python
effective_risk = explicit_risk or active_risk or default_risk
effective_impact = explicit_impact or active_impact or default_impact
candidate_escalations = positive_unconfirmed_signals(prompt)
verified_by_kind = {"risk": explicit_risk or active_risk, "impact": explicit_impact or active_impact}
needs_confirmation = [candidate for candidate in candidate_escalations if verified_by_kind[candidate.kind] != candidate.value]
```

Do not use `max(explicit, prompt, active)` for irreversible escalation. A verified release/task-plan field can still upgrade routing; prompt text alone should request confirmation or select a conservative reference card without claiming release authorization.

- [x] **Step 4: Implement clear budget semantics**

Keep estimates marked `inferred` until a model-specific tokenizer/message ledger exists. Calculate:

```python
initial_load = sum(tokens(item) for item in must_read)
current_stage = stage_for(phase, required_stages)
forecast_total = initial_load + sum(tokens(item) for item in conditional_read)
```

Report a distinct `initial_status` and `forecast_status`; the text formatter must display both. Do not call a route `within-budget` merely because every individual stage is below the total budget.

- [x] **Step 5: Separate workflow-reference and code-context responsibilities**

Keep this task limited to output contracts: add `selector_kind: "workflow-reference"` and an explicit `code_context: "not-implemented"` marker. Update `AGENTS.md` to state that selector output is advisory and targeted source search follows separately. Do not add an indexer or default full-repo scan in this task.

- [x] **Step 6: Verify source behavior and negative cases**

Run the behavior suite plus:

```bash
python3 starter-pack/project/.agents/scripts/context-select.py --root starter-pack/project --task-class complex --risk-tier standard --impact-scope file-linked --phase implementation --prompt '普通 bugfix，已有复现和测试入口' --format json
bash starter-pack/project/.agents/scripts/verify-workflow-smoke.sh
```

Expected: JSON distinguishes initial and forecast budget; smoke and both routing polarities pass.

**Implementation record (2026-07-22):** 先以真实 CLI 行为测试复现了否定短语被误升级、每阶段未超预算却累计预测超预算仍显示 `within-budget`，以及 prompt 候选覆盖路由字段的缺口。最终新增纯标准库 `context_selection_contract.py`，使否定识别保持有界、ASCII 信号按词边界匹配，并把路由证据、字段级 `needs_confirmation`、initial/current/forecast 三种预算和兼容 alias 明确输出。同步修复了 workflow eval 临时夹具、overlay boundary 和模块化 eval 的旧语义断言。首次 source self-check 还暴露了一个遗留 fixture 仍把 prompt `release` 当作授权升级；该夹具已改为验证 active task 字段优先与未确认候选。最终 `20260722-task2-selector-contract-rerun` manifest 记录 base source self-check 正向通过以及 required-case-missing 反向失败；未修改真实业务项目或全局 Codex Home。

## Batch 2: Shared task state and verification ownership

### Task 3: Introduce a read-only current-task snapshot parser

**Files:**

- Create: `starter-pack/project/.agents/scripts/current_task_snapshot.py`
- Modify: `starter-pack/profiles/full/project/.agents/scripts/planning-hook.py`
- Modify: `starter-pack/project/.agents/scripts/context-select.py`
- Modify: `starter-pack/project/.agents/scripts/validate-active-task-migration.py`
- Modify: `starter-pack/project/.agents/scripts/validate-task-closeout.py`
- Create: `starter-pack/project/.agents/evals/behavior/test_current_task_snapshot.py`

**Interfaces:**

```python
@dataclass(frozen=True)
class CurrentTaskSnapshot:
    task_id: str | None
    lifecycle_state: str | None
    risk_tier: str | None
    impact_scope: str | None
    next_action: str | None
    source_status: Literal["complete", "partial", "missing", "invalid"]
    source_digests: dict[str, str]

def load_current_task_snapshot(root: Path, *, max_bytes: int = 36_000) -> CurrentTaskSnapshot: ...
```

- [x] **Step 1: Write parser contract tests first**

Cover a valid current task, missing one root file, placeholder task IDs, contradictory IDs, oversized `findings.md`, and a review-only record. Assertions must prove the parser is read-only and never creates a fourth state file:

```python
before = tree_digest(root)
snapshot = load_current_task_snapshot(root)
assert snapshot.source_status == "complete"
assert snapshot.task_id == "example-task"
assert tree_digest(root) == before
```

- [x] **Step 2: Implement one bounded parser with explicit partial state**

Reuse existing extraction semantics where stable, but centralize them in the new module. Read each file with a bounded byte/character limit, record a SHA-256 digest of the read content and return `partial` rather than inventing values when sources disagree. Do not import hook code into base scripts; the module must depend only on the standard library and existing routing helpers.

- [x] **Step 3: Migrate consumers one at a time**

First migrate `planning-hook.py`, then `context-select.py`, then migration/closeout validators. Preserve each consumer’s outward JSON/exit behavior before deleting duplicated regex/parsers. During this task, make old and new extraction agree in behavior tests for valid fixtures; disagreement is a failing migration signal, not a reason to silently prefer the new parser.

- [x] **Step 4: Verify compatibility and no extra state**

Run the new unit tests, relevant behavior evals, base smoke, and a full temporary overlay smoke. Confirm no `.agent-state`/`.agents` file is created merely by parsing. Record remaining consumers of direct root-state parsing with `rg` as input to Task 4.

**Implementation record (2026-07-22):** 先以缺失模块的 red run 固定 parser contract，再完成 9 个只读单元场景：完整状态、缺文件、占位 id、缺 id、冲突 id、超限 findings、review-only、缺省 routing 和 full hook active-task 路径。`current_task_snapshot.py` 只读三个根文件的最多 36,000 bytes，记录已读取片段的 SHA-256；缺失、截断、占位或冲突一律为 `partial`，不猜测 task id。full hook、selector、active-migration 和 closeout 已依次接入；首次 modularization 回归发现 `post-bash` 留有旧 `active_plan_ready` 调用，第二次发现无 Routing 表时 routing helper 可返回 `None`，两者均以新增回归测试和最小修复闭环。最终完整 source self-check（base smoke、正/反 workflow eval、临时 full apply/full smoke、root-state）通过，manifest 为 `20260722-task3-current-task-snapshot`；未修改真实业务项目或全局 Codex Home。

### Task 4: Split validation by ownership before removing duplicate checks

**Files:**

- Modify: `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
- Modify: `starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke-full.sh`
- Modify: `starter-pack/project/.agents/scripts/run-workflow-evals.sh`
- Modify: `starter-pack/project/.agents/scripts/validate-task-closeout.py`
- Create: `starter-pack/project/.agents/references/validation-coverage-map.md`
- Modify: `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py`

**Interfaces:**

- `validation-coverage-map.md` has one row per independent failure mode with `primary_owner` and `secondary_defense`; it is documentation, not a gate.
- `package-contract`, `deterministic-behavior`, and `runtime-smoke` are named runnable layers with non-overlapping primary ownership.

- [x] **Step 1: Freeze current coverage before moving tests**

Generate a table for every existing `require_file`/`require_contains`, behavior fixture, closeout child validator and full smoke invocation. Each row must record failure mode, current commands, route/profile, positive case, negative case and candidate primary owner. Do not delete a check while its row lacks a replacement owner.

- [x] **Step 2: Add a failing ownership test**

Add a test that parses the coverage map and fails if a critical failure mode has zero primary owner or more than one primary owner. A safety check may have secondary defenses, but the map must distinguish them:

```python
assert all(row["primary_owner"] for row in critical_rows)
assert all(row["primary_owner_count"] == 1 for row in critical_rows)
```

- [x] **Step 3: Move checks into three named layers**

Keep static file/manifest/link contracts in package-contract; move selector/router/parser/validator functional cases into deterministic-behavior; reserve temporary overlay, hook protocol and installation checks for runtime-smoke. Preserve source smoke as a wrapper only after its subcommands have distinct output and failure labels. Do not make runtime smoke re-run the full static audit.

- [x] **Step 4: Reduce closeout fan-out through shared evidence, not weaker rules**

Refactor `validate-task-closeout.py` to consume shared snapshot/evidence results and call each fact-domain validator once. Keep distinct release provenance, reviewer authorization, evidence waiver and artifact semantics. Add an eval where a duplicated parser would have disagreed, and assert the correct fact-domain error remains visible.

- [x] **Step 5: Validate all layers and one negative fixture**

Run package-contract, deterministic behavior, runtime smoke, `run-workflow-evals.sh`, and one intentionally malformed fixture. Expected: the malformed fixture fails in its named primary layer; valid source and temporary full overlay pass.

**Implementation record (2026-07-22):** 已冻结 package、deterministic、runtime、closeout 的 assertion inventory，并由 coverage-map contract 拒绝缺失或重复的 primary owner。full runtime smoke 只做有界安装预检，不再重跑 package 静态审计；closeout 对同一事实域复用一次 shared snapshot，仍保留 release provenance、reviewer authorization、waiver 与 artifact 的独立语义。`run-workflow-evals.sh --layer deterministic-behavior` 的正向 fixture 与 invalid/missing owner 反向 fixture 均由当前 source suite 覆盖。

## Batch 3: Default-path reduction and governed optional adapters

### Task 5: Convert AGENTS/skills/references into thin routing plus Gate Cards

**Files:**

- Modify: `starter-pack/global/AGENTS.md`
- Modify: `starter-pack/project/AGENTS.md`
- Modify: `starter-pack/project/code_review.md`
- Modify: `starter-pack/project/.agents/skills/project-context/SKILL.md`
- Modify: `starter-pack/project/.agents/skills/requirements-to-plan/SKILL.md`
- Modify: `starter-pack/project/.agents/skills/planning-with-files/SKILL.md`
- Modify: `starter-pack/project/.agents/skills/ship-check/SKILL.md`
- Create or modify: `starter-pack/project/.agents/references/workflow/gate-cards.md`
- Modify: `starter-pack/project/.agents/scripts/validate-local-skills.py`
- Modify: `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py`

**Interfaces:**

- A Gate Card contains `trigger`、`independent_failure_mode`、`required_inputs`、`evidence`、`failure_route`、`cost_class`、`owner`、`retire_or_downgrade_when`.
- Each local skill has a compact metadata block containing `scope`、`trigger_evidence`、`negative_trigger`、`precedence`、`conflicts`、`input_budget`、`output_contract`、`owner_source`、`source_digest`、`validation`.

- [x] **Step 1: Inventory duplicate rule ownership**

Before editing, create a mapping from every active-task, review, test-evidence, waiver, workflow-trace and external-skill rule to exactly one owner. Mark all other appearances as links or short reminders. The inventory must include global/project precedence and must not move business-specific knowledge into global.

- [x] **Step 2: Add metadata validation red cases**

Create fixtures with two simultaneously triggered skills, a missing negative trigger, a cyclic precedence relation and a stale digest. The validator must reject ambiguous overlap unless one skill explicitly declares a higher precedence or mutual exclusion.

- [x] **Step 3: Author Gate Cards and shrink callers**

Move detailed lifecycle/reviewer/closeout wording into card owners. Make global AGENTS contain only universal safety rules; make project AGENTS list the route and which card to read. Skills must link to the owner rather than restating the full lifecycle. Preserve explicit high-risk requirements and `AGENTS.md` local precedence.

- [x] **Step 4: Add route positive/negative checks**

Test that a fast doc-only correction does not load planning/ship/reviewer cards, while a release source change selects the release provenance card. Assert that no two conflicting skills are returned as concurrently loadable without a resolution field.

- [x] **Step 5: Verify base and full profiles**

Run skill lint, behavior evals, base smoke, temporary base/full apply smoke and a documentation-link check. Compare selected default context items before/after on frozen fast/focused/assured fixtures; record both the count and estimated/actual read volume, not just line count.

**Implementation record (2026-07-22):** global/project 入口和四个 repo-local skills 已收敛为路由与 Gate Card anchor；strict metadata 同时校验 digest、negative trigger、precedence、循环和“至少两个有意义词项”的部分触发词重叠。frozen source fixture 保留 fast/focused/assured 的选择数量，并把字节估算明确标为 inferred；它不宣称模型 token 测量。

### Task 6: Split hook presets and replace repeated scans with bounded signals

**Files:**

- Modify: `starter-pack/workflow.manifest.yaml`
- Modify: `starter-pack/profiles/full/project/.codex/hooks.json`
- Modify: `starter-pack/profiles/full/project/.agents/scripts/hook-dispatch.sh`
- Modify: `starter-pack/profiles/full/project/.agents/scripts/check-workflow-dirty.sh`
- Modify: `starter-pack/profiles/full/project/.agents/scripts/graphify-stale-check.sh`
- Modify: `starter-pack/README.md`
- Modify: `starter-pack/profiles/full/README.md`
- Modify: relevant smoke/eval files

**Interfaces:**

- `base` has no lifecycle injection.
- `assist` has only the agreed narrow safety/low-frequency hooks; it must not run post-bash reminders or Stop full-tree scans.
- `full`/assured remains explicit opt-in, records its preset and event budget, and never implies that installation equals mandatory full governance.

- [x] **Step 1: Measure existing hooks before changing triggers**

Add report-only timing fields for event name, state bytes read, scan scope, lock outcome, command duration and result class. Record `unavailable` when timing cannot be obtained. Do not log raw prompt, command payload or secrets.

- [x] **Step 2: Add red profile contract tests**

Assert that `assist` lacks `PostToolUse Bash` and nonessential Stop work, that `pre-bash` guard remains present, and that full/assured hooks declare time/output/failure semantics. Add a fake large source-root test proving Stop does not scan source roots when no workflow asset fingerprint changed.

- [x] **Step 3: Implement fingerprint/dirty-event detection**

Replace unconditional directory discovery on Stop with a workflow-asset fingerprint or explicit dirty event. It must compare only workflow assets, be bounded, and fall back to an explicit stale/refresh message rather than silently claiming fresh state. Preserve explicit Graphify refresh and release-time validation.

- [x] **Step 4: Document installation choices honestly**

Update README so medium/large projects are not told to enable full by default. Show `base` as default, `assist` as bounded aid and `full`/assured as a measured opt-in. Preserve the existing overlay/hook merge instructions and warn that preset choice is independent from installing the profile assets.

- [x] **Step 5: Verify profile behavior and cost signals**

Run shell syntax checks, profile-specific smoke, positive/negative hook fixtures and the frozen fast/focused/assured task sample. Acceptance requires no high-risk guard regression and no default-path increase in hook events, bytes read or Stop wall time; otherwise restore the prior preset mapping.

**Implementation record (2026-07-22):** base 保持无 lifecycle injection，assist 只保留 orientation/guard，full 仍是显式 opt-in。Stop 在没有根状态时不加载 planner/JSON merger，fingerprint 只覆盖 hook-critical assets；telemetry 仅写事件、预算、bytes、scope、lock、duration 和 result class。最新 12 次 source-fixture 对照的 clean Stop p50 为 baseline 89.926 ms、candidate 42.321 ms；该本地结果只用于防回归，不能外推成真实项目或 API token 节省。

## Batch 4: Compatibility, external capabilities, and real-project pilots

### Task 7: Centralize legacy compatibility and publish capability-card contracts

**Files:**

- Modify: `starter-pack/project/.agent-state/README.md`
- Modify: `starter-pack/project/.agents/references/workflow/tooling-safety.md`
- Modify: `starter-pack/project/.agents/references/harness-components.md`
- Create: `starter-pack/project/.agents/templates/capability-card.md`
- Create or modify: `starter-pack/project/.agents/scripts/validate-capability-card.py`
- Modify: relevant behavior evals and smoke checks

**Interfaces:**

- Compatibility lookup exposes one documented precedence: current path first, legacy path second, with `deprecated_since` and `remove_after`.
- A capability card has `purpose`、`owner`、`source_digest`、`trust`、`scopes`、`limits`、`approval`、`isolation`、`evidence`、`rollback`、`expiry`.

- [x] **Step 1: Inventory all dual-path reads**

Use `rg` to enumerate `.agent-state` and `.agents` reads in hooks, dirty checks, Graphify, validators and templates. Add a test fixture where current and legacy markers disagree; expected behavior must be explicitly current-first and observable.

- [x] **Step 2: Implement one compatibility adapter**

Move path precedence into a shared helper. It must return `{path, origin, deprecated, reason}` and never merge conflicting flags. Keep the legacy read only during the documented migration window; do not delete legacy assets in the same change.

- [x] **Step 3: Add capability-card validation**

Write one valid read-only card and negative cards missing approval, using an untrusted source as authority, permitting secrets in model context, or declaring writes without rollback/idempotency. The validator must reject all negative cards without contacting an external server.

- [x] **Step 4: Keep MCP and multi-agent off by default**

Add explicit documentation/eval assertions that a valid card is an admission prerequisite, not enablement. A capability is usable only after task-level authorization; multi-agent additionally needs the qualification test in the final architecture. Do not install a server, connect to network or create a worktree in this task.

- [x] **Step 5: Verify compatibility and cards**

Run new validator tests, base smoke, full temporary overlay smoke, and a negative legacy conflict fixture. Confirm no card changes tool permissions merely by being present.

**Implementation record (2026-07-22):** 所有 dual-path marker 由 current-first、never-merge adapter 解析；冲突 fixture 可观察到 current 胜出，legacy marker 被保留而不是在迁移中删除。Graphify 只写 current stale marker，不读取或清除 legacy stale marker。Capability Card 仅检验准入与恢复条件，测试断言其不会自动启用 MCP、网络、写入权限或 multi-agent。

### Task 8: Run controlled adoption experiments and only then migrate a real project

**Files:**

- Modify: `experiments/workflow-cost/` only when experiment contract changes
- Modify: `starter-pack/project/.agents/references/workflow/evolution-experiments.md`
- Modify: `starter-pack/project/.agents/scripts/workflow-value-report.py`
- Modify: root `task_plan.md`, `findings.md`, `progress.md`
- Create: a dated result document under `docs/superpowers/specs/`

**Interfaces:**

- Every candidate run declares `component_id`、baseline/candidate digest、model/config/environment metadata、measurement coverage and outcome grader.
- Promotion requires a per-route non-regression decision, not a global average.

- [x] **Step 1: Pre-register one-control-item experiments**

For each candidate (hook narrowing, selector change, shared snapshot, skill thinning), write a matrix with task classes, fixed model/reasoning, source/tool digests, repeats, outcome grader, token/wall/quality/repair metrics and stop rules. Do not compare multiple harness changes in one treatment.

- [x] **Step 2: Add measurement coverage checks**

Reject a promotion result that labels root-thread usage as all-agent total, treats estimated bytes as measured token, omits model/config digest, or lacks at least one negative route case. Missing telemetry may yield `inconclusive`; it may not yield “cost improved”.

- [x] **Step 3: Decide each candidate explicitly**

For each result, choose `adopt`、`narrow`、`retain-explicit-trial`、`rollback` or `reject`. Include outcome/safety, cost distribution, failure categories, remaining soft scars and the next revalidation trigger. Update the Control Ledger rather than creating a new default tracker.

**Implementation record (2026-07-22):** 四个控制项已写入 `experiments/workflow-cost/modernization-controls/`，source manifest、candidate file manifest 与 SHA-256 都由 `verify-modernization-controls.py` 约束。`workflow-value-report.py` 对本 cohort 要求预注册实验路径/摘要、target/negative/regression routes 和 result binding；缺一项即拒绝推广。当前仅 hook narrowing 有 source-fixture 的 `narrow` 决策，selector、snapshot、skill thinning 均保留为 `retain-explicit-trial`，所有真实业务成本结论仍为 inconclusive。

- [x] **Step 4: Request project-specific authorization before migration**

Only after the source starter-pack candidate passes, ask the user for the business project path, intended profile, allowed commands, data/production boundary and rollback owner. Do not infer this from historical `kxslyy_2`/`quant`/`oa_sys` access.

- [x] **Step 5: Validate a selected project independently**

After authorization, apply the overlay in the approved project, run its allowed tests and compare fast/focused/assured samples against its own baseline. Record project evidence separately; do not write business facts into starter templates or claim cross-project validation.

**Implementation record (2026-07-22):** 用户授权 /home/lsy/quant 使用 full profile；仅允许本地验证，不部署、不写生产数据，rollback owner 为 lsy。对旧 overlay 建立带哈希回滚清单后，覆盖同步 207 个 workflow 资产，保留项目知识 references 与 .gitignore。active-task migration、full runtime smoke 和本地项目契约测试均通过。三次本地 wall-time 采样显示 fast 1.12→1.15 s、focused 0.52→0.52 s、assured 4.85→2.10 s（中位数）；它不测模型 token、任务质量或返工，不能推广为跨项目成本结论。完整边界、回滚路径和结果见 docs/superpowers/specs/2026-07-22-quant-full-profile-pilot.md。

## Pre-commit hardening (2026-07-23)

独立审查在 source closeout 前提出了三个会削弱护栏的 P1；以下修复是既有 Task 3、6、7 的回归补强，不扩大 profile、权限、业务项目写入或默认上下文读取范围。

- [x] **Capability Card admission:** scope 只能是 canonical kebab-case，拒绝 `repo:write` / `external.write` 等别名；expiry 必须是有效且未过期的 UTC 日期；`limits` / `isolation` 拒绝 secret、token、credential、cookie、API/private key 和 `.env` 上下文。所有负例均在无网络的本地 validator 中 red/green。
- [x] **Partial current-task state:** selector 仅在 snapshot `complete` 时使用其 risk/impact；partial/missing/invalid 只作为 source-status evidence 和 confirmation。full hook 的 active context、completion 和 post-bash 不会把 partial 说成完成，review-only 兼容路径保持原行为。
- [x] **Stop dependency closure:** bounded fingerprint 显式纳入 `workflow_routing.py`、`markdown_table.py`、`planning-session-catchup.py`，覆盖 dirty Stop 会直接调用的 planning 依赖，而不退化为目录扫描。
- [x] **Compatibility boundary retained:** `validate-active-task-migration.py` 仍读取完整根状态执行严格迁移校验；它不消费 bounded snapshot 作为完成事实。这样既避免 partial state 漏检，也不把完整读取变成 selector/hook 的默认上下文路径。

验证：新增回归与既有 suite 合计 `run_harness_modularization_evals.py` 127 tests、`test_current_task_snapshot.py` 12 tests；Python/shell syntax 和 `verify-modernization-controls.py --format json` 均通过。完整 source self-check 仍为本地 source revision 的最终 gate；quant 不会因这一 source 级补强自动重同步。

## Plan self-review

- **Spec coverage:** Tasks 1–2 cover correctness and context-budget routing; Tasks 3–4 cover shared state and verification duplication; Tasks 5–6 cover thin instructions/skills and high-frequency hooks; Task 7 covers legacy/MCP governance; Task 8 covers measurement, promotion and authorized business rollout.
- **Safety coverage:** No task weakens release provenance, sensitive command guarding, evidence waivers or reviewer authorization without a replacement owner and negative fixture.
- **No-placeholder check:** Every batch names files, interfaces, red tests, expected commands, exit conditions and rollback behavior. Future actual source edits still require a task-by-task fresh review because current working-tree state can change.
- **Authorization check:** This plan does not itself authorize base/full/global behavior edits, global Codex Home changes, business project writes, worktrees, dependency installation, commit, push or deploy.

## Execution handoff

Plan saved to `docs/superpowers/plans/2026-07-22-harness-workflow-modernization.md`.

When implementation is authorized, choose one of:

1. **Subagent-driven execution** — only after explicit user approval for parallel work and any needed isolated workspaces; review each task before the next.
2. **Inline execution** — run one batch at a time using `superpowers:executing-plans`, with a user-visible checkpoint after every batch.

The recommended first implementation is Batch 1 / Task 1, because it addresses a concrete protocol correctness risk without changing the high-risk policy model.
