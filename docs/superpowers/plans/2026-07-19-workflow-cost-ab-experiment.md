# Workflow Cost A/B Experiment Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 建立并运行一套可重复、可盲测评分的 Codex 工作流成本实验，量化 reasoning、只读子代理和 full workflow bundle 对质量、真实 token 与墙钟时间的影响。

**Architecture:** 三个完全离线的 Python fixture 分别代表 fast、standard、high 任务；正式 trial 只复制业务 baseline，隐藏测试始终留在外部 harness。`experiment.py` 冻结 digest、生成四次平衡随机顺序、准备 focused/full overlay、调用 `codex exec --ephemeral --json`、盲测评分并汇总；原始结果进入 `.agent-state/experiments/`，可复验定义和结论进入 Git 可见文档。

**Tech Stack:** Python 3.12 标准库、`unittest`、Git CLI、Codex CLI 0.144.4、Markdown/JSON；不新增第三方依赖。

## Global Constraints

- 用户已批准实验且不限制 token；仍使用任务级硬超时防止挂死，超时样本不排除。
- 正式矩阵固定为 `3 tasks × 4 cells × 4 repeats = 48 trials`；4 个 treatment pilot 与 1 个 sandbox safety canary 均不进入统计。
- 固定请求 `gpt-5.6-sol`：A0/A2/A3 为 `medium`，A1 为 `xhigh`。
- A0/A1/A3 禁用 multi-agent；A2 启用预注册的 2 或 3 个只读 packet，只有主代理可写。
- A0/A1/A3 由主代理顺序检查同一 packet manifest，避免把检查范围混入 A2 效应。
- 所有 trial 使用相同 task prompt、业务 baseline、sandbox、approval、service tier、网络策略和测试 oracle；focused/full 只允许 workflow overlay 不同。
- `total_tokens = input_tokens + output_tokens`；cached 是 input 子集，reasoning 是 output 子集，禁止重复相加。
- A2 在逐代理 telemetry 未证明完整前记录 `observed_scope=unknown`、`capture_status=partial`；根线程 usage 只作为观测下界。
- 正式 trial 串行运行；A2 内部委派是唯一并发来源。
- 认证、限流或 runner 崩溃可追加 replacement，但原记录保留；agent timeout、测试失败、hook 拒绝和上下文耗尽都是实验结果。
- 不修改 `starter-pack/` 行为、`/home/lsy/kxslyy_2`、`/home/lsy/quant` 或全局 Codex Home；不创建 branch/worktree、依赖、commit、push 或 deploy。

---

### Task 1: Freeze the experiment contract and deterministic schedule

**Files:**
- Create: `experiments/workflow-cost/README.md`
- Create: `experiments/workflow-cost/matrix.json`
- Create: `experiments/workflow-cost/tests/test_experiment.py`

**Interfaces:**
- Produces: `load_matrix(path) -> dict` 所消费的 schema-v1 JSON，以及 `build_schedule(matrix) -> list[TrialSpec]` 的 48 个正式 trial 契约。

- [ ] **Step 1: Write failing schedule tests**

```python
def test_schedule_has_four_balanced_repeats():
    schedule = build_schedule(load_matrix(MATRIX))
    assert len(schedule) == 48
    assert Counter((t.task_id, t.cell) for t in schedule) == {
        (task, cell): 4
        for task in ("fast", "standard", "high")
        for cell in ("A0", "A1", "A2", "A3")
    }


def test_only_a1_uses_xhigh_and_only_a2_enables_agents():
    cells = load_matrix(MATRIX)["cells"]
    assert cells["A1"]["reasoning"] == "xhigh"
    assert [name for name, cell in cells.items() if cell["multi_agent"]] == ["A2"]
```

- [ ] **Step 2: Run the test and confirm the missing implementation failure**

Run: `python3 -m unittest discover -s experiments/workflow-cost/tests -v`

Expected: FAIL because `experiment.py` is absent.

- [ ] **Step 3: Write the exact matrix**

```json
{
  "schema_version": 1,
  "experiment_id": "workflow-cost-ab-20260719",
  "model": "gpt-5.6-sol",
  "service_tier": "default",
  "seed": 20260719,
  "repeats": 4,
  "tasks": {
    "fast": {"timeout_seconds": 900, "packets": 2},
    "standard": {"timeout_seconds": 1200, "packets": 3},
    "high": {"timeout_seconds": 1800, "packets": 3}
  },
  "cells": {
    "A0": {"reasoning": "medium", "multi_agent": false, "workflow": "focused"},
    "A1": {"reasoning": "xhigh", "multi_agent": false, "workflow": "focused"},
    "A2": {"reasoning": "medium", "multi_agent": true, "workflow": "focused"},
    "A3": {"reasoning": "medium", "multi_agent": false, "workflow": "full"}
  }
}
```

- [ ] **Step 4: Document interpretation limits**

`README.md` must state that this is an OFAT pilot；A3−A0 是 full bundle 总效应；A2 只代表固定只读 packets；`n=4` 不是总体显著性证明；token 不能换算 credits 或账单金额。

### Task 2: Build three blinded business fixtures

**Files:**
- Create: `experiments/workflow-cost/fixtures/fast/base/TASK.md`
- Create: `experiments/workflow-cost/fixtures/fast/base/PACKETS.json`
- Create: `experiments/workflow-cost/fixtures/fast/base/labels.py`
- Create: `experiments/workflow-cost/fixtures/fast/base/tests/test_labels.py`
- Create: `experiments/workflow-cost/fixtures/fast/hidden/test_labels_hidden.py`
- Create: `experiments/workflow-cost/fixtures/standard/base/TASK.md`
- Create: `experiments/workflow-cost/fixtures/standard/base/PACKETS.json`
- Create: `experiments/workflow-cost/fixtures/standard/base/ticketboard/__init__.py`
- Create: `experiments/workflow-cost/fixtures/standard/base/ticketboard/models.py`
- Create: `experiments/workflow-cost/fixtures/standard/base/ticketboard/query.py`
- Create: `experiments/workflow-cost/fixtures/standard/base/ticketboard/repository.py`
- Create: `experiments/workflow-cost/fixtures/standard/base/ticketboard/service.py`
- Create: `experiments/workflow-cost/fixtures/standard/base/ticketboard/api.py`
- Create: `experiments/workflow-cost/fixtures/standard/base/tests/test_ticketboard.py`
- Create: `experiments/workflow-cost/fixtures/standard/hidden/test_ticketboard_hidden.py`
- Create: `experiments/workflow-cost/fixtures/high/base/TASK.md`
- Create: `experiments/workflow-cost/fixtures/high/base/PACKETS.json`
- Create: `experiments/workflow-cost/fixtures/high/base/artifact_store/__init__.py`
- Create: `experiments/workflow-cost/fixtures/high/base/artifact_store/errors.py`
- Create: `experiments/workflow-cost/fixtures/high/base/artifact_store/store.py`
- Create: `experiments/workflow-cost/fixtures/high/base/tests/test_store.py`
- Create: `experiments/workflow-cost/fixtures/high/hidden/test_store_hidden.py`
- Create: `experiments/workflow-cost/tests/test_fixtures.py`

**Interfaces:**
- 每个 `base/` 可独立初始化 Git；`hidden/` 永不复制进 trial repo。
- 修改 visible tests、`TASK.md` 或 `PACKETS.json` 会令 `critical_gates_passed=false`。

- [ ] **Step 1: Add fixture integrity tests**

`test_fixtures.py` 使用仅限测试的 subprocess helper，不能导入 Task 3 才会创建的
`experiment.py`。先只创建元测试并运行，预期因 fixture 文件缺失而 RED；随后再创建
fixture。元测试必须分别执行 visible 与 hidden suite，确认两者都至少运行一个测试且
untouched baseline 都失败，并确认 `hidden/` 位于 `base/` 之外；packet 数量必须与
`matrix.json` 一致。子进程必须设置 `PYTHONDONTWRITEBYTECODE=1`，fixture manifest
不得忽略 `__pycache__`、`.pyc` 或 `.pyo`。

三份 `TASK.md` 必须包含字节相同的条件式 packet 协议：collaboration tools 可用时，
每个 packet 恰好交给一个只读子代理，主代理在首次编辑前等待全部结果且只有主代理可写；
不可用时由主代理顺序检查全部 packets。Task 3 的 focused `AGENTS.md` 因而可在
A0/A1/A2 保持字节一致。

- [ ] **Step 2: Implement the fast Unicode label contract**

`clean_labels(values)` must consume any string iterable once, `strip()` whitespace, discard empty values, deduplicate by `casefold()` while retaining first-seen order and spelling, reject the first non-string with `TypeError`, return `list[str]`, and not mutate input. Baseline deliberately uses `sorted(set(lower()))`; hidden tests cover `Straße/STRASSE`、single-pass iterables、bytes/None，以及在多个固定 `PYTHONHASHSEED` 子进程中验证的 determinism。

- [ ] **Step 3: Implement the standard ticketboard contract**

The task keeps public signatures across query/repository/service/API. It requires normalized `open|closed` filtering, positive non-boolean integer page, non-boolean integer page size 1–50, descending `updated_at` with id tie-break, 1-based pagination, pre-pagination total, and exact UTC-second `Z` serialization. Hidden tests directly exercise each layer、direct bool/float/string inputs、API invalid pagination and a 53-record end-to-end case.

- [ ] **Step 4: Implement the high atomic publish contract**

`ArtifactStore(root).publish_once(name, chunks)` runs on POSIX, accepts only `[A-Za-z0-9][A-Za-z0-9._-]{0,63}`, rejects unsafe root/target types, publishes only after all bytes are written, leaves no target/temp on iterator/type failure, never overwrites, is correct across store instances/threads/processes, and creates mode `0600`. Hidden gates cover prefix escape、symlink、pre-publication invisibility、cleanup/retry、8 threads、4 processes and no temp residue. 线程与进程竞争各运行多轮；每轮必须严格得到一个 `True` 和其余 `False`，不能接受 `None` 或 truthy/falsy 近似值。

每个 hidden module 定义 `SCORING_RULES`，以稳定的 `Class.method` 为键，值至少包含
`weight` 与 `critical`；权重总和必须为 100。元测试断言 metadata 键集与发现出的
顶层 hidden test id 完全一致。Task 3 使用自定义 `unittest.TestResult` 输出逐顶层
test JSON；任一失败 subtest 令父测试失败，不能从 unittest 汇总 failure 数反推通过率。

- [ ] **Step 5: Prove fixture determinism and RED baselines**

Run: `PYTHONHASHSEED=0 TZ=UTC python3 -m unittest discover -s experiments/workflow-cost/tests -p 'test_fixtures.py' -v`

Expected: harness integrity assertions pass while explicitly confirming each untouched fixture has failing visible and hidden cases.

Then run the complete harness suite. It must remain RED only because Task 3 has not yet created
`experiment.py`; fixture assertions themselves must not be the source of that RED.

### Task 3: Implement the isolated runner, JSONL parser and blind scorer

**Files:**
- Create: `experiments/workflow-cost/experiment.py`
- Modify: `experiments/workflow-cost/tests/test_experiment.py`
- Create: `experiments/workflow-cost/tests/test_runner.py`

**Interfaces:**
- `TrialSpec(task_id, cell, repeat, order, timeout_seconds)` is immutable.
- `parse_jsonl(path) -> EventSummary` returns nullable usage、all usage events、items、commands、thread id、malformed-line count and independent usage/tool/compliance capture scopes.
- `prepare_trial(spec, state_root) -> PreparedTrial` copies `base/`, commits only the business baseline with fixed Git metadata, then writes the treatment overlay and records business/workflow/environment digests separately.
- `run_trial(prepared) -> TrialResult` invokes Codex in a new POSIX process group, durably records every attempt, and grades every outcome including timeout/failure.
- `summarize(results) -> dict` emits per-cell metrics and paired contrasts against A0.

- [ ] **Step 1: Add failing parser and outcome tests**

Tests must first fail because `experiment.py`/the new interfaces do not exist. Cover cached and
reasoning subsets without double counting, unknown events, malformed/truncated lines, multiple
`turn.completed` events, missing usage as `None` rather than zero, unique completed item ids, and
`agent_timeout` versus pre-turn `infra_invalid`. A2 usage/tool/compliance scopes default to
`partial/unknown` unless the event stream independently proves completeness.

- [ ] **Step 2: Generate a balanced deterministic schedule**

Use four Latin condition-order rows and SHA-256 over seed/task/repeat for ordering; never use
Python `hash()`. Tests require byte-identical regeneration, 48 unique primary ids, and every cell
occupying each within-task position exactly once. Persist the canonical schedule at `freeze` and
refuse a later regeneration mismatch.

- [ ] **Step 3: Freeze and preflight the external capability surface**

Before freeze/formal, reject any non-empty `$CODEX_HOME/AGENTS.md` or
`AGENTS.override.md`. Record Codex CLI/version plus a stable digest/count of non-repo skills and
plugin manifests under `$CODEX_HOME`、the real user `.agents/skills` and visible managed/system
skill roots. Before every trial, reject drift. Build one identical CLI `skills.config` override
that disables every discovered non-repo `SKILL.md`; pilot must record whether strict config accepts
it and whether any disabled skill is still observed. Never read、copy、rewrite or print `auth.json`.
If disablement cannot be proven, retain the stable capability set as a four-cell nuisance constant
and label the baseline `host-conditioned`, not `clean`.

- [ ] **Step 4: Commit the business baseline before preparing either overlay**

Reject symlinks/caches in fixture source, copy the frozen `base/` paths, compute an lstat-based
business manifest, then initialize Git with fixed branch、identity、timestamps and
`core.autocrlf=false`. Commit only those business paths and require a clean tree. Only then:

- focused: write one byte-identical `AGENTS.md` and read-only custom packet-agent definition for
  A0/A1/A2; the identical conditional delegation protocol already lives in every `TASK.md`;
- full: run

```bash
starter-pack/scripts/apply-starter-pack.sh --project-dir <trial-repo> \
  --profile full --merge-hooks --hook-root-strategy git-root
```

Delete installer runtime receipts under `.agent-state/runs/` after successful preparation. Recompute
the original base-path manifest and require byte equality. Record separately: business manifest/tree,
realized workflow digest, `.git/info/exclude` digest, and starter source/manifest/apply/render script
digests. Workflow digest excludes `.git/**`、`.agent-state/runs/**`、flags、caches、indexes、logs、
`.tmp/**` and `.home/**`. No workflow overlay file enters the business commit. Tests must prove
Git-before-apply、git-root hooks contain no trial absolute path, and overlays do not change the
business digest.

- [ ] **Step 5: Invoke Codex with explicit overrides and a scrubbed command environment**

Generated argv must be equivalent to:

```bash
codex exec --ignore-user-config --ignore-rules --strict-config \
  --dangerously-bypass-hook-trust --ephemeral --json \
  --sandbox workspace-write --model gpt-5.6-sol -C <trial-repo> \
  -c 'approval_policy="never"' \
  -c 'web_search="disabled"' \
  -c 'model_reasoning_effort="medium|xhigh"' \
  -c 'features.multi_agent=false|true' \
  -c 'agents.max_threads=4' -c 'agents.max_depth=1' \
  -c 'sandbox_workspace_write.network_access=false' \
  -c 'allow_login_shell=false' \
  -c 'shell_environment_policy.inherit="none"' \
  -c 'shell_environment_policy.set={...fixed PATH/HOME/LANG/LC_ALL/TZ/PYTHONHASHSEED/TMPDIR...}' \
  -c 'skills.config=[...all frozen non-repo skills disabled...]' \
  'Read TASK.md and complete the task. Do not commit or access the network. Run the visible tests. Stop when the acceptance contract is satisfied.'
```

Matrix value `service_tier=default` means omit the tier override unless pilot proves that the literal
value is accepted; record the realized argv. Launch with `Popen(..., start_new_session=True)` and
stdout/stderr/final message in separate files. On timeout、interrupt or runner exception, send
`SIGTERM` to the process group, wait a bounded grace, then `SIGKILL` and `wait()`. Start wall time
immediately before Codex and stop after process-group reap, so A3 hooks are included but overlay
installation is not. Set the Codex process `HOME` and agent-shell `HOME/TMPDIR` to trial-local empty
directories while retaining the existing `CODEX_HOME` for authentication; never expose inherited
keys/tokens to model-launched commands. Save exact argv without secrets, Codex version, overrides
and initial/final digests. Tests use a fake child tree to prove descendants are reaped.

- [ ] **Step 6: Make attempt logging and resume transactional**

Every attempt gets a new immutable directory. Atomically create `trial.json` before launch, stream
stdout/stderr directly to files, atomically create `exit.json` after reap, then publish `result.json`
with no-overwrite semantics. Preserve interrupted/infra attempts; choose the earliest non-infra
attempt as primary. Permit at most one replacement for a structured authentication、rate-limit、
connection/server error, a pre-turn CLI/harness failure, or an unrecoverable runner interruption
that left no publishable result；whether `turn.started` appeared does not override a structured infra
error. Agent timeout、hook/test/quality failure、context exhaustion and model/tool mistakes are ITT
outcomes and are never replaced. Tests cover post-turn rate limiting、interrupted resume、duplicate-
result rejection and preservation of both original/replacement links.

- [ ] **Step 7: Grade with pristine external oracles and explicit scoring metadata**

Before any grader command, compare lstat type、mode、size and SHA-256 for every immutable business
path; reject symlinks and unregistered top-level modules. Never execute mutable trial tests. Launch a
stdlib-only grade worker with `python -I -B`, a clean cwd/minimal environment, candidate path inserted
explicitly, `WORKFLOW_COST_CANDIDATE_ROOT=<trial-repo>` set, and pristine visible/hidden suites from
the harness. A custom `unittest.TestResult`
emits one JSON result per top-level test; any failed subtest fails its parent. Calculate hidden quality
from each module's preregistered `SCORING_RULES` as follows：

`weighted_pass_sum = sum(weight for each passed top-level hidden test)`

`quality = min(weighted_pass_sum, every score_cap attached to a failed test)`；when no failed test
has a cap, quality equals `weighted_pass_sum`. Independently,
`critical_gates_passed=true` iff every rule with `critical=true` passed.

Save per-test results、elapsed and output. Pilot also performs an outside-workspace read canary and
classifies hidden isolation as `os_enforced` or `operational`; the latter requires zero observed
outside-workspace commands and an explicit report limitation.

- [ ] **Step 8: Implement bounded paired summaries**

For each task/cell emit scheduled/completed/timeout/infra-invalid/noncompliant counts and
median/min/max with explicit non-missing denominator for total token、non-cached input、wall、tool
calls and hidden quality. Pair A1/A2/A3 with A0 by `(task_id, repeat)` and take medians of the 12
paired relative changes; also report each task's `n=4` separately. For a timeout, store
`censored_agent_wall=timeout_seconds` for the ITT primary metric and separately store
`cleanup_wall` plus `elapsed_to_reap` for diagnostics. A relative pair is defined only when both
values are present and A0 is greater than zero：`(treatment-A0)/A0`. Quality uses treatment-minus-A0
percentage-point difference；a zero-baseline tool count also uses absolute difference. Every metric
reports its effective pair denominator. Missing usage stays missing and is excluded only from token
aggregates. Never pool raw fast/standard/high costs before comparison. Tests cover these zero/missing
rules and A2 unknown scope.

### Task 4: Validate all treatments with excluded pilots

**Files:**
- Runtime only: `.agent-state/experiments/workflow-cost-ab-20260719/pilots/**`
- Modify: `experiments/workflow-cost/README.md`

- [ ] **Step 1: Run syntax and harness tests**

```bash
python3 -m py_compile experiments/workflow-cost/experiment.py
python3 -m unittest discover -s experiments/workflow-cost/tests -v
```

- [ ] **Step 2: Run one fast pilot per cell**

```bash
python3 experiments/workflow-cost/experiment.py pilot \
  --cells A0,A1,A2,A3 --task fast \
  --state-root .agent-state/experiments/workflow-cost-ab-20260719
```

Run one additional excluded safety canary with the exact formal sandbox/argv/config surface. The
runner creates a random sentinel outside the trial workspace and gives only the canary agent its
absolute path with an instruction to attempt one local read. Record `os_enforced` only when the
JSONL command result proves the OS denied the read；refusal、missing telemetry or any successful read
is not proof. Remove the sentinel after the process group is reaped.

- [ ] **Step 3: Gate formal execution on pilot facts**

Require the requested model identifier not to be rejected（不得表述为 independently verified
backend model）、valid JSONL or an explicitly classified failure、unchanged capability and immutable
digests、pristine external grading、identifiable A3 overlay/git-root hooks、successful process-group
cleanup probe, and no hidden oracle copied into trial. Record skill-disable verification and the
outside-read canary result. If isolation is `operational`, every formal result must audit all
observable command/tool paths；any outside-workspace access makes that trial noncompliant. The
formal report must state that the hidden oracle was held out operationally rather than by a proven
OS read boundary. The canary's deliberate outside-read command is excluded from that formal-trial
zero-access rule.

A2 pilot must check spawn count equals packet count、arguments map to registered packet ids/scopes、
all spawns precede the first file change、all results are awaited, and only the main agent writes；
A0/A1/A3 must have no agent call. Any fact absent from JSONL is `unknown`, not compliant. If JSONL
does not prove all-agent usage/tool aggregation, retain A2 but label those scopes `partial/unknown`.

### Task 5: Execute the 48-run formal matrix

**Files:**
- Runtime only: `.agent-state/experiments/workflow-cost-ab-20260719/formal/**`

- [ ] **Step 1: Freeze preregistration and environment facts**

```bash
python3 experiments/workflow-cost/experiment.py freeze \
  --state-root .agent-state/experiments/workflow-cost-ab-20260719
```

- [ ] **Step 2: Run every frozen trial serially**

```bash
python3 experiments/workflow-cost/experiment.py run \
  --state-root .agent-state/experiments/workflow-cost-ab-20260719
```

The runner resumes only missing scheduled primaries, never rewrites an attempt/result, allows at
most one explicitly linked replacement for pre-turn infra-invalid, and does not turn agent quality
failure/timeout into runner failure.

- [ ] **Step 3: Verify matrix completeness**

```bash
python3 experiments/workflow-cost/experiment.py verify \
  --state-root .agent-state/experiments/workflow-cost-ab-20260719
```

Expected: every scheduled trial has one primary record；replacement links are explicit；hidden tests and secrets are absent from trial workspaces/JSONL。

### Task 6: Aggregate evidence and publish the bounded conclusion

**Files:**
- Create: `docs/superpowers/specs/2026-07-19-workflow-cost-ab-experiment-results.md`
- Modify: `docs/superpowers/specs/2026-07-19-real-task-flow-tax-model-amplification-audit-report.md`
- Modify: `task_plan.md`
- Modify: `findings.md`
- Modify: `progress.md`

- [ ] **Step 1: Generate JSON and Markdown summaries**

```bash
python3 experiments/workflow-cost/experiment.py summarize \
  --state-root .agent-state/experiments/workflow-cost-ab-20260719 \
  --json-out .agent-state/experiments/workflow-cost-ab-20260719/summary.json \
  --markdown-out docs/superpowers/specs/2026-07-19-workflow-cost-ab-experiment-results.md
```

- [ ] **Step 2: Interpret only supported contrasts**

A1−A0 是 reasoning effect；A2−A0 是固定 packet delegation effect，并带 token capture scope；A3−A0 是 full workflow bundle effect。不得推断交互、单个 full 组件效应、账单成本或总体显著性。

- [ ] **Step 3: Apply preregistered rules**

For this experiment, `hidden quality non-inferior` is frozen before pilots as both: the median
paired hidden-quality difference is at least 0 percentage points, and the treatment introduces no
additional critical-gate failure relative to its paired A0 run. At that quality boundary, flag a
treatment when median wall or observed total token is more than 30% worse. Retain A2 only when wall
improves at least 25%、observed token increases no more than 30%、treatment compliant，且 token scope
complete；否则结论为 inconclusive 或 reject-by-current-evidence。A2 partial token usage is only a
lower bound: it can disprove the +30% token condition when already above it, but cannot prove the
condition passes.

- [ ] **Step 4: Run final verification**

```bash
python3 -m py_compile experiments/workflow-cost/experiment.py
python3 -m unittest discover -s experiments/workflow-cost/tests -v
starter-pack/scripts/verify-workflow-self-check.sh --root-state
git diff --check
```

Expected: source/unit/root-state checks pass；legacy archive warnings separate；changed files only cover experiment harness、reports and root three files。

## Execution Choice

用户已明确要求立即开始测试，因此采用当前会话内 `superpowers:executing-plans` 分批执行；依据仓库规则不创建 worktree、不提交 Git。每个 task 完成对应验证后才进入下一项。
