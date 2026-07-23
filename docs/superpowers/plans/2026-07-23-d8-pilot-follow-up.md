# D8 试点证据整合与豁免检测修正 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 修复重复豁免检测把英文词内部片段误判为重复信号的问题，并把 D8 真实任务试点的质量收益、成本边界和下一轮测量要求写入工作流技术文档。

**Architecture:** `validate-evidence-waivers.py` 保持现有高风险严格语义、同类 waiver 计数和中文/显式次数信号，只将英文重复词从裸子串匹配改为 ASCII 词元边界匹配。行为 eval 增加一个真实的 `against` 回归夹具，既证明它不再误触发，也保留既有“重复 waiver 且无 Tooling Gap Debt 必须失败”的反向路径。文档把 D8 作为单个真实任务 cohort：记录缺陷发现证据和阶段时间下限，但不把它升级为 token、总体成本或跨项目质量结论。

**Tech Stack:** Python 3 标准库、现有 Python fixture runner、POSIX/Bash smoke、Markdown。

## Global Constraints

- 影响范围是 **base** `starter-pack/project`，full profile 通过叠加 base 继承；不改 global、Codex Home、业务项目、模型配置或依赖。
- 不创建分支、worktree 或新依赖；不提交或推送本轮 workflow 仓库变更，除非用户另行授权。
- high/release/external-system 的 strict trigger、同语义 waiver 计数和 Tooling Gap Debt 要求不得放松。
- 英文 `repeat`、`repeated`、`again`、`recurring`、`second time`、`third time` 必须以 ASCII 词元出现才触发；`against`、`unrepeated` 等词内片段不得触发。现有中文和明确次数信号继续可触发。
- 不把业务项目路径、账号、生产状态、临时调试细节写入 starter 模板；D8 报告只记录去标识化的试点事实。
- 本仓库复杂任务同步维护 `task_plan.md`、`findings.md`、`progress.md`。
- 完成声明前必须有：新的正向回归、既有反向拒绝、base package smoke、临时 full overlay runtime smoke、`git diff --check`。

---

### Task 1: 写出并观察词内误判的失败回归

**Files:**

- Modify: `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py:5633-5730, 9145-9240`
- Modify: `starter-pack/project/.agents/references/validation-coverage-map.md:43-44`

**Interfaces:**

- Consumes: `validate-evidence-waivers.py --root <fixture> --task-plan task_plan.md --progress progress.md --strict-trigger --format json`。
- Produces: `repeated_waiver_word_collision_fixture(root: Path) -> None` 和一条以 JSON `status == "pass"`、`repeated_waiver_signals == []` 为 oracle 的 behavior expectation。

- [x] **Step 1: 添加最小失败夹具**

  在 `repeated_waiver_fixture` 后新增以下夹具；它是 release 严格路径中唯一完整 waiver，故正确行为应是无重复信号且无需 Tooling Gap Debt：

  ```python
  def repeated_waiver_word_collision_fixture(root: Path) -> None:
      write(
          root / "task_plan.md",
          """# Task Plan

  ## Risk Tier
  - Tier：release
  """,
      )
      write(
          root / "progress.md",
          """# Progress

  ## Final Evidence Ledger
  | acceptance id | scenario_id | case_class | matrix status | supplemental evidence | final status | artifact | notes |
  |---|---|---|---|---|---|---|---|
  | A1 | not-needed | contract | WAIVED | waiver | WAIVED | manual note: browser unavailable | browser smoke waived |

  ## Verification Waivers
  | check | reason | substitute evidence | allowed to ship | owner / follow-up |
  |---|---|---|---|---|
  | A1 browser smoke | zero overlap against baseline | API smoke artifact | conditional | fix browser profile |
  """,
      )
  ```

- [x] **Step 2: 添加失败期望**

  在现有 `evidence-repeated-waiver-*` assertions 之后调用该夹具并增加：

  ```python
  repeated_waiver_word_collision_fixture(tmp_root / "evidence-repeated-waiver-word-collision")
  result = run(
      [
          sys.executable,
          str(scripts / "validate-evidence-waivers.py"),
          "--root",
          str(tmp_root / "evidence-repeated-waiver-word-collision"),
          "--task-plan",
          "task_plan.md",
          "--progress",
          "progress.md",
          "--strict-trigger",
          "--format",
          "json",
      ],
      tmp_root / "evidence-repeated-waiver-word-collision",
  )
  try:
      evidence_word_collision_payload = json.loads(result.stdout)
  except json.JSONDecodeError:
      evidence_word_collision_payload = {}
  failures += expect(
      "evidence waiver validator ignores English word-internal repeat collisions",
      result.returncode == 0 and evidence_word_collision_payload.get("repeated_waiver_signals") == [],
      result.stdout,
      result.stderr,
  )
  ```

- [x] **Step 3: 刷新新增测试对应的冻结 inventory**

  新 fixture/expectation 会有意改变行为 runner 的冻结清单；先运行：

  ```bash
  python3 - <<'PY'
  import importlib.util
  from pathlib import Path

  path = Path("starter-pack/project/.agents/evals/behavior/run_behavior_evals.py").resolve()
  spec = importlib.util.spec_from_file_location("run_behavior_evals", path)
  module = importlib.util.module_from_spec(spec)
  assert spec and spec.loader
  spec.loader.exec_module(module)
  for inventory_id in ("behavior-fixture-definitions", "behavior-expectations"):
      item = module.validation_coverage_inventory(module.ROOT)[inventory_id]
      print(inventory_id, item["count"], item["sha256"])
  PY
  ```

  将两条输出逐字写入 `validation-coverage-map.md`。这是覆盖元数据，不是 production validator；它保证接下来的 red run 只反映预期行为错误。

- [x] **Step 4: 运行 red 检查并确认失败原因正确**

  Run:

  ```bash
  python3 starter-pack/project/.agents/evals/behavior/run_behavior_evals.py
  ```

  Expected: 非零退出；唯一新增失败是 `evidence waiver validator ignores English word-internal repeat collisions`，JSON 中的 `repeated_waiver_signals` 包含 `A1 browser smoke`。不得在此步修改 production validator。

### Task 2: 用边界匹配修复重复信号的根因

**Files:**

- Modify: `starter-pack/project/.agents/scripts/validate-evidence-waivers.py:73-172`
- Test: `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py:5633-5730, 9145-9240`

**Interfaces:**

- Consumes: 一条 waiver row 的全部字段组成的文本。
- Produces: `has_repeated_waiver_signal(value: str) -> bool`；`repeated_waiver_classes()` 和 `repeated_waiver_signals()` 都只通过该函数解释文本信号。

- [x] **Step 1: 定义明确的匹配域**

  将单一 `REPEAT_WAIVER_TERMS` 拆为以下常量；ASCII 边界故意不把 `_` 和 `-` 视为字母数字，以继续接受 `repeated_waiver` 和 `repeat-waiver`：

  ```python
  ENGLISH_REPEAT_WAIVER_RE = re.compile(
      r"(?<![A-Za-z0-9])(?:repeat|repeated|again|recurring|second time|third time)(?![A-Za-z0-9])",
      re.IGNORECASE,
  )
  NUMERIC_REPEAT_WAIVER_RE = re.compile(r">=\s*2(?![A-Za-z0-9])")
  CJK_REPEAT_WAIVER_TERMS = (
      "重复",
      "反复",
      "再次",
      "第二次",
      "第 2 次",
      "第三次",
      "第 3 次",
      "连续",
  )
  ```

- [x] **Step 2: 实现一个唯一的文本信号入口**

  在常量后新增：

  ```python
  def has_repeated_waiver_signal(value: str) -> bool:
      normalized = value.lower()
      return (
          bool(ENGLISH_REPEAT_WAIVER_RE.search(normalized))
          or bool(NUMERIC_REPEAT_WAIVER_RE.search(normalized))
          or any(term in normalized for term in CJK_REPEAT_WAIVER_TERMS)
      )
  ```

  用 `has_repeated_waiver_signal(combined)` 替换 `repeated_waiver_classes()` 和 `repeated_waiver_signals()` 中各自的 `any(term in combined ...)`。不要改变 `semantic_waiver_class()`、同类计数 `count >= 2`、错误文案或 strict-trigger 控制流。

- [x] **Step 3: 运行 green 检查**

  Run:

  ```bash
  python3 starter-pack/project/.agents/evals/behavior/run_behavior_evals.py
  ```

  Expected: 退出 0；新 `against` fixture 为 pass，既有 `repeated waivers without Tooling Gap Debt` 仍为预期的拒绝反例，既有 with-debt fixture 仍通过。

- [x] **Step 4: 直接检查三个词法边界样本**

  Run:

  ```bash
  python3 - <<'PY'
  import importlib.util
  import sys
  from pathlib import Path

  path = Path("starter-pack/project/.agents/scripts/validate-evidence-waivers.py").resolve()
  sys.path.insert(0, str(path.parent))
  spec = importlib.util.spec_from_file_location("validate_evidence_waivers", path)
  module = importlib.util.module_from_spec(spec)
  assert spec and spec.loader
  spec.loader.exec_module(module)
  assert module.has_repeated_waiver_signal("zero overlap against baseline") is False
  assert module.has_repeated_waiver_signal("same waiver again after retry") is True
  assert module.has_repeated_waiver_signal("再次出现相同豁免") is True
  print("lexical-boundary contract: pass")
  PY
  ```

  Expected: `lexical-boundary contract: pass`。

- [x] **Step 5: 覆盖每一种保留的文本重复信号**

  对每个英文、显式次数和中文信号建立单行、唯一 waiver class 的 release strict fixture。每个 fixture 都必须在没有 Tooling Gap Debt 时失败，并在 JSON 中仅报告该 waiver；这样文字信号失效不能被“同类 waiver 出现两次”的独立计数路径掩盖。

### Task 3: 记录 D8 的证据边界并更新架构判断

**Files:**

- Create: `docs/superpowers/specs/2026-07-23-d8-workflow-effectiveness-pilot.md`
- Modify: `docs/superpowers/specs/2026-07-22-workflow-cost-optimization-design.md`
- Modify: `docs/superpowers/specs/2026-07-22-harness-workflow-final-architecture.md`

**Interfaces:**

- Consumes: 已通过的词元边界回归与 D8 已归档的试点摘要。
- Produces: 可审计、去标识化的 D8 试点记录和对 v2/final architecture 的边界更新。

- [x] **Step 1: 新增 D8 去标识化技术记录**

  创建 `2026-07-23-d8-workflow-effectiveness-pilot.md`，必须含有以下结论和边界：

  - 这是单个授权的本地真实任务 cohort，不代表业务功能、生产状态或跨项目结论；
  - assured 路径分别促成一个时间敏感测试夹具缺陷和一个 post-construction 派生证据未重验缺陷的发现与修复；它是质量发现证据，不是 assured 唯一因果证明；
  - P4-R2 可归档命令墙钟下限为 `732.331 s`（约 12 分 12 秒），不包含模型阅读/推理、review、P4/P4-R1、用户等待或未记录工具时间；
  - token、配对对照、返工、人工等待和全 agent telemetry 均为 `unavailable`；严禁将阶段下限或一次 cohort 写成“更省 token/更快/总体优越”；
  - D8-only 的全树 Ruff 基线豁免在试点结束时失效，不是 clean/shipping 声明；
  - 后续实验要在同一路由、固定配置、预注册 oracle 下，用 baseline/lightweight/assured 配对，记录 token、墙钟、首次验证通过、修复轮次、accepted finding、误报/漏报和软风险。

- [x] **Step 2: 将结论并入 v2 和最终架构**

  在 v2 设计增加“D8 真实任务试点更新”小节，链接新记录，并明确：高保证能力保留为 high/release/完整性风险的条件路径；默认路径不因本次缺陷发现而升级。最终架构的 telemetry/评测章节增加一个简短 D8 校准条目，强调质量发现与成本比较必须分开报告。

- [x] **Step 3: 验证 coverage map 与文档边界**

  Run:

  ```bash
  python3 starter-pack/project/.agents/evals/behavior/run_behavior_evals.py
  ```

  Expected: `validation coverage map has one primary owner and a current frozen inventory` 为 pass；D8 文档不包含业务项目绝对路径、账号、密钥或生产写入结论。

### Task 4: 同步根三文件并完成 base/full 回归

**Files:**

- Modify: `task_plan.md`
- Modify: `findings.md`
- Modify: `progress.md`

**Interfaces:**

- Consumes: Task 1–3 的实现、命令结果和 D8 技术记录。
- Produces: 当前 modernization task 的 post-pilot correction slice、两条可追溯 finding 和准确的 verification/remaining-risk 状态。

- [x] **Step 1: 更新当前任务状态**

  将现有 modernization task 扩展为 `Task 9: D8 post-pilot evidence integration and waiver parser repair`；说明它是 source-only base change（full 继承），无业务项目写入、无全局改动、无 commit/push 授权。增加三项验收：词内英文不触发、真实重复仍需要 debt、D8 不产生 token/总体成本结论。

- [x] **Step 2: 记录 findings 与完成证据**

  在 `findings.md` 新增：

  - `validator false-positive`：裸子串把 `against` 中的 `again` 识别为重复 waiver；修复目标为词元边界 + 正反行为 eval；
  - `high-value reviewer finding / evidence gap`：D8 发现两个独立缺陷，但无 paired token/quality/rework telemetry，故作为 retain-conditional evidence 而非默认推广依据。

  在 `progress.md` 的验证和 remaining risks 中写入本轮实际命令、是否通过、D8 阶段下限与不可比较限制；不得伪造 `.agent-state` 工件或重写历史业务试点路径。

- [x] **Step 3: 运行 package、behavior 与 applied-full 回归**

  Run:

  ```bash
  bash starter-pack/project/.agents/scripts/verify-workflow-smoke.sh --layer package-contract
  bash starter-pack/project/.agents/scripts/run-workflow-evals.sh --layer deterministic-behavior
  ```

  Then run an isolated full application:

  ```bash
  tmp_root=$(mktemp -d)
  project_root="$tmp_root/project"
  mkdir -p "$project_root"
  git -C "$project_root" init -q
  bash starter-pack/scripts/apply-starter-pack.sh --project-dir "$project_root" --profile full --merge-hooks --hook-preset full
  WORKFLOW_BASE_SMOKE_ALREADY_RUN=1 bash "$project_root/.agents/scripts/verify-workflow-smoke-full.sh" --layer runtime-smoke
  ```

  Expected: 三个命令退出 0。临时目录是唯一 overlay 写入位置；若执行环境禁止显式删除临时目录，则保留给系统清理，不能同步到任何真实项目。

- [x] **Step 4: 完成变更卫生检查**

  Run:

  ```bash
  git diff --check
  git status --short --branch
  ```

  Expected: diff check 无输出；status 只列出本计划中的工作流文件和本轮创建的计划/技术记录。不要提交或推送。

## Plan Self-Review

- Spec coverage: Task 1–2 覆盖确定性误判及其正反回归；Task 3 覆盖 D8 证据、成本盲区和 telemetry protocol；Task 4 覆盖 root-state 同步和 base/full 所需验证。
- Placeholder scan: 无未定项或留待实现的步骤；每个 implementation/test step 具有明确文件、命令或目标代码。
- Type consistency: `has_repeated_waiver_signal(value: str) -> bool` 是两个重复信号收集函数唯一新增接口；fixture 和 behavior expectation 均调用 CLI，不依赖实现细节。

## Execution Notes

仓库规则未授权分支/worktree，且本轮用户已确认实施，因此在当前干净的 `main` 工作区 inline 执行。完成后只汇报改动、原因、验证和剩余风险；提交/推送须另行取得授权。

复审后的标准 deterministic-behavior 发现：`WM-20260722-selector-contract` 的受控 source manifest 包含通用 `run_behavior_evals.py`，D8 回归会使从当前工作区计算的 candidate digest 漂移。不能刷新旧 JSON，因为那会把无关测试混入历史单控制项候选。修复是让四份既有 control 都绑定 immutable candidate commit；baseline digest、候选文件集、routes、模型/环境、measurement result 和任何成本结论都不变。未来源变更须新建 preregistration，不得改写旧候选。
