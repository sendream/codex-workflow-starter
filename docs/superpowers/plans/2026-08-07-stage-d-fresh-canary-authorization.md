# Stage-D Fresh Canary Authorization Implementation Plan

> 本计划执行 Task 12。硬停止点是生成并独立验证 `authorized-not-executed` 包；禁止执行 Canary。

## Task 12.0：冻结输入和审查投影

- 校验当前 Stage-D source digest、部署记录、Task 8 source review、Task 9 evidence digest 和
  Task 10 independent execution review digest。
- 生成 `stage_d_source_bound_prelive_review_v1`，只投影已经独立验证的 preparation 资格；
  必须继续声明 `can_authorize_or_run_canary=false` 和 `screen_formal=hard-blocked`。
- 用 `validate_canary_prelive_review()` 验证自摘要和 source binding。

## Task 12.1：准备三段式操作工具

1. fresh Authority issuer：从旧 evidence 移除过期 Attestation，以当前 source/runtime 请求新的
   challenge-bound Attestation。
2. authorization issuer：读取 fresh package、独立 live result、deployment record、bounded Home
   和 current pre-live review，生成 1/1/120 的 one-time package。
3. independent verifier：不导入 issuer，重新验证 Authority、packet、manifest、runtime artifacts、
   boundary、文件权限、nonce absence 和零 Provider/未执行状态。

## Task 12.2：静态和回归验证

- `python3 -m py_compile` 三个 operator 脚本。
- 运行 pre-live review validator。
- 运行 `python3 -m unittest discover -v -s tools/ghb_phase1b/tests -t .`。
- 运行 `starter-pack/scripts/verify-workflow-self-check.sh`。

## Task 12.3：一次性外部操作

- root 只创建 UID `997:988` 私有输出目录。
- 依次以 `setpriv --reuid=997 --regid=988 --clear-groups` 执行 fresh Attestation、独立 live
  verification、authorization issuer 和 independent verifier。
- 所有步骤使用 deployed source；不执行 Codex bridge 或 Transport Canary。
- 若交互式 sudo 不可用，停下并只交付一条精确 operator 命令。

## Task 12.4：结果收口

- 记录 package canonical/file digest、verification digest、有效期和 replay target absence。
- 根三文件更新为 `authorized-not-executed`。
- 明确 `provider_calls=0`、`canary_executed=false`、Screen/Formal/M0/Attestation/production blocked。
- 提交仓库内设计、脚本、审查投影和状态；不提交 nonce、credential 或私有 package。
