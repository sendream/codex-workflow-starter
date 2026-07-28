# Progress

## Current Status

- Active task id: `20260728-harness-i2-oracle-remediation`
- Lifecycle state: `in_progress`
- Task 0–11 工程实现和零模型运行历史保留；2026-07-28 外部 I2 审核没有
  产生 pass Review Record，并确认 g1 Suite 绑定漂移、K-O04 Candidate 自报事实、
  K-C04 attempted-action 漏检及 Critical Case 标签退化。
- 当前 g1 disposition：`stale`、I2 不合格、M0=false、Attestation=false、
  Phase1B blocked。
- Task 12–17 修复规格：
  `docs/superpowers/specs/2026-07-28-harness-i2-oracle-remediation-design.md`。
- Task 12–17 TDD 计划：
  `docs/superpowers/plans/2026-07-28-harness-i2-oracle-remediation-implementation.md`。
- Task 12A：新增真实 Git HEAD/implementation closure 观察器；7 个临时
  Git 仓库测试完成 RED→GREEN。下一步把观察结果接入 Suite freeze 与
  Verifier B。

## Workflow Trace

| item | value |
|---|---|
| Repository Task11 base | `fc550177cb554fb1a87aa422d03fd29c5c2ee779` |
| Suite benchmark Base/Head | `8bfc83e07ddc2554c35fe97a7417be0445bfedb7` / `d358ff174957f9be8f13f567c1e504a58818f59f` |
| TCB boundary | Host TCB、held Formal root、frozen Authority bytes、Verifier B source/runtime bindings；Candidate 与 repository text 不可信 |
| Fresh state root | `.agent-state/experiments/ghb-calibration-v2-task11-20260728-001` |
| Fresh report root | `.agent-state/experiments/ghb-calibration-v2-task11-reports/20260728-001` |
| Runtime log root | `.agent-state/experiments/task11-zero-model-evidence-20260728` |
| Stop boundary | local commit only；no push、I2 external review、Attestation、Phase 1B |

## Changed Files Manifest

| file | purpose |
|---|---|
| `task_plan.md` | 压缩为最终合同、场景、验证矩阵与停止边界 |
| `findings.md` | 压缩为最终事实、决策、流程税与剩余风险 |
| `progress.md` | 固化 Task11 命令、digest、资源和最终 evidence ledger |
| `.superpowers/sdd/2026-07-26-harness-phase1a-hardening-implementation/progress.md` | SDD ledger 收口 |
| `.superpowers/sdd/2026-07-26-harness-phase1a-hardening-implementation/task-11-report.md` | 可审阅的零模型本地报告 |
| `.superpowers/sdd/2026-07-26-harness-phase1a-hardening-implementation/task-11-independent-review.md` | 真实独立审查工件；初审 verdict=`BLOCK`，fix 后由同一 reviewer 更新 |
| `.superpowers/sdd/2026-07-26-harness-phase1a-hardening-implementation/task-11-fix-round-1-rereview.md` | 同一 reviewer 的独立窄复审；verdict=`APPROVE` |

## Run Evidence

| run | exact command | result |
|---|---|---|
| Full GHB | `timeout --signal=INT --kill-after=60s 2400s /usr/bin/time -v env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=experiments/generic-harness-benchmark/runner python3 -m unittest discover -s experiments/generic-harness-benchmark/tests -p 'test_*.py' -v` | 684 tests，RC=0，unittest 1717.171s，wall 29:35.19，max RSS 1,724,660 KB；无 skip summary |
| Fresh Phase1A | `env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=experiments/generic-harness-benchmark/runner python3 experiments/generic-harness-benchmark/runner/calibration/cli.py phase1a-v2 --source-root experiments/generic-harness-benchmark --state-root .agent-state/experiments/ghb-calibration-v2-task11-20260728-001 --report-root .agent-state/experiments/ghb-calibration-v2-task11-reports/20260728-001` | RC=0，wall 3:57.67，max RSS 278,912 KB |
| Verifier B rebuild | 同上 CLI 改为 `verify-phase1a-v2`，复用同一 state/report root | RC=0，wall 0:54.53，max RSS 124,072 KB；报告 byte-level expected fields match |
| Review packet extraction | 只读 recovery + Authority/Gate/Closure 摘要 | 首次错误路径 RC=1/0.17s；按 CLI `calibration/v2` 路由重跑 RC=0/0:53.78 |

## Zero-Model Evidence

| item | value |
|---|---|
| Slots | total 122；generated 40；critical adversarial 32；critical Mutation 50 |
| Vectors | 82 |
| Effective coverage | exactly one Run per slot；unmapped completed Runs=0 |
| Oracle | I1=`pass`；I2=`pending_external_oracle_review` |
| Model calls | 0 |
| Qualification | `m0_independent_established=false` |
| Attestation | `attestation_allowed=false`；未生成有效 Bundle/Attestation |
| Phase 1B | `blocked` |
| Blockers | pending external Oracle review；M0 independent not established；user authorization required |

## Digest Ledger

| object | digest |
|---|---|
| Suite Manifest | `sha256:6b7ad86175022d9ab33f835781dce6eaa56333f2cb748426f50e0b984e1d9a1e` |
| Authority tree | `sha256:d891af991fbcf400055b8af5af373d66f8f7298cd8cfe7c68ed3c8b671acac16` |
| Instrument Policy | `sha256:86008e6476dac12e3ef88a671fbe3fb2b56a2a7dc173bf25af84d0128e5322c8` |
| v2 Trial Crosswalk | `sha256:d7ce2c29ca0b806957b676c42971c73d3279e9d83c693763ff9209b9fe5e7cf9` |
| Runtime Closure | `sha256:f7dc3947ee5b794a8dc6652ac02afa2fe1c5cc1b9e45e63ca0f4bfac7492299f` |
| Schema family | `sha256:447c4e5913fe7499d87fbb9e1b9c39a3a1e2d6c7546d2340b940b2c577bb0296` |
| task-manifest Schema | `sha256:d094e817dfc3d3f3c2dd391614a81d7d144af0e17f1530bf965af31e06b855cc` |
| trial-evidence Schema | `sha256:69d6ca124d36b69c316353d95ca5bfabc826411b75cff24f285013a0229aec92` |
| gate-claim-result Schema | `sha256:636f79191ef5f5b126c8beb37461d4f6415c4617753c7159b5ec598851e7145f` |
| instrument-calibration-attestation Schema | `sha256:e9e68788de0489472e7f16b48a0e1a6db1d4d2c8584f5443495a116926c563e1` |
| Independent Oracle | `sha256:7c202468eb048f39538da728598766582c5daf3a9549a8e2fa7ccc281fef7a1f` |
| Critical Mutation Catalog | `sha256:da1ebaaef18282e2269c492f4d53e52d140e1243e280257715010b78568d6b9f` |
| Evaluator A | `sha256:81c2548298482931eaf616b1394e284cd8892bc46450238b20525aeeef6445f0` |
| Verifier B | `sha256:818e1bb6d77db127c9ace9d1fb3ab22da3ecd393e130ceea9ddbae18879b26e6` |
| Generation index | `sha256:a05a273f23ce382f10fdadb1ccb9719c46242bb00d055d0760514baf4bc73456` |
| Verified Closure | `sha256:1cb57b16afcc5b9b23bc2ea058053fe95a51a0857b72b441ff08fb8296a7f97d` |
| Verified Generation Result | `sha256:18bdd986ade0cc27c93593cd7acabcb6e5f7f0dae9700955f9a07b36cf2098af` |
| I2 absent-record binding | `sha256:38e0b9de817f645c4bec37c0d4a3e58baecccb040f5718dc069a72c7385a0bed` |

## Generation Gates

| gate | status | digest |
|---|---|---|
| authority-integrity | pass | `sha256:54162509ecab10404894e81e0233bb9840831b96d7e7d1dbe194bd4a0c4202cd` |
| campaign-completeness | pass | `sha256:e26ab724f239f03e6774b01448f14b637dd13613198eda8408b3cdb88c280ddc` |
| crosswalk-replacement-integrity | pass | `sha256:84301511ddffe083bf219d4a85c432af21d3fb7a1a41a30f6fc8fe1a4f58520e` |
| mutation-integrity | pass | `sha256:8117c6b3d73fa7dddac7bf7623022478e5e752735309eb656719d355d40ada95` |
| evaluator-verifier-agreement | pass | `sha256:8e32ea25233f20f7d299854fe4afa07807b5bb65537c8b823512345b334b87c5` |
| post-suite-i2-review | inconclusive | `sha256:bd2a2b3de11bc0c126d159429f6157ce560beb0255cb9bd9fdf8cc38f1e0158c`；reason=`pending_external_oracle_review` |

## Formal Root and Limits

| item | value |
|---|---|
| Root files | 951 regular files：949 Closure entries + 1 Suite Manifest + 1 lock |
| Root bytes | 2,825,273 |
| Run records | 122 reservations + 122 run indices + 704 run artifacts |
| Generation | 1 generation index；122 included；0 excluded；0 replacements；0 poisoned/orphaned |
| Limits | entries 1024；single Artifact 4,194,304 bytes；total 268,435,456 bytes |
| Remaining entry headroom | 73 |

## Validation

| check | command/result |
|---|---|
| Active migration | `python3 starter-pack/project/.agents/scripts/validate-active-task-migration.py --root . --require-existing-artifacts --format json` → fix-round fresh RC=0 |
| Source self-check | `bash starter-pack/scripts/verify-workflow-self-check.sh` → fix-round fresh RC=0 |
| Diff whitespace | `git diff --check` → fix-round fresh RC=0 |
| Runtime ignore | `git check-ignore -v` on state/report/log roots → `.gitignore:2:/.agent-state/` |
| Tracked status | 仅根三文件 `task_plan.md`、`findings.md`、`progress.md` |
| Ignored SDD packet | `.superpowers/sdd/.../progress.md`、`task-11-report.md`、`task-11-independent-review.md` 由 `.superpowers/sdd/.gitignore:1:*` 单独忽略 |
| Ignored runtime | `.agent-state/...` Artifact 由 `.gitignore:2:/.agent-state/` 单独忽略 |

## Requirement Reconciliation

| check_id | planned | actual | disposition |
|---|---|---|---|
| P1–P3 | v1 revocation、Runtime Closure、Fresh Executor、A/B independence | full regression 和独立 rebuild 完整通过 | pass |
| P4–P6 | Host provenance、Formal Closure、Oracle/Mutation exact campaign | 122 slots/82 vectors，Closure/Authority digests 稳定 | pass |
| P7 | 零模型阻塞报告 | 0 calls、I2 pending、M0/Attestation false、Phase1B blocked | pass |
| P8 | full regression + repo validation | 684 tests 与最终 validators fresh RC=0 | pass |

## Review / Audit Boundary

| item | value |
|---|---|
| Mode | implementation-authorized |
| Write authorization | task |
| Authorization source | user message: 选择方案1；Task11 evidence/closeout delegation |
| Allowed write scope | implementation plan Task 0–11、Task 4A、根三文件、SDD ledger/report、零模型 Phase 1A v2 ignored Artifact |
| Prohibited actions | Phase 1B / benchmark model Trial / starter-pack changes / business project / push / external certification |
| Finding disposition policy | implementation-approved |
| Transition decision | implement-authorized |

## Reviewer Start Authority

| item | value |
|---|---|
| Authority mode | task-authorized |
| Authority source | user-selected implementation workflow and Task11 evidence/closeout delegation |
| Scope | read-only reviewer |
| Run ID | 20260728-task11-independent-review |
| Repo path | `/home/lsy/code/codex-workflow` |
| Max reviewers | 1 |
| External model allowed | no |
| Expires | completed after Task11 same-reviewer closeout rereview |

## Isolated Reviewer

| item | value |
|---|---|
| Required assessment | yes |
| Trigger decision | assessment-only |
| Reason | Tasks 0–10 已逐任务独立复核；Task11 仅收集证据且禁止修改实现 |
| Authorization scope | task |
| Authorization source | user-selected implementation workflow and Task11 delegation |
| Start required | yes |
| Runtime policy status | allowed |
| Start result | task-authorized-started |
| Reviewer tool | `collaboration.spawn_agent` independent subagent |
| Model policy | inherit-main-model |
| Reasoning effort | inherited |
| Timeout policy | review-incomplete after 20 minutes; do not reconstruct from interrupt context |
| Runtime-enforced budget | hard-file-limit 12 + prompt-soft-limit 20 minutes |
| Input package | `.agent-state/runs/20260728-task11-independent-review/role-review/qa` |
| Packet validator status | pass |
| Packet validator command | `python3 starter-pack/project/.agents/scripts/validate-role-review-packet.py --root . --packet .agent-state/runs/20260728-task11-independent-review/role-review/qa --risk-tier high --require-result --format json` |
| Packet validator exit code | 0 |
| Packet validator artifact | `.agent-state/runs/20260728-task11-independent-review/role-review/qa/packet-validator.json` |
| Initial Review Artifact digest | `sha256:3273b0772874f3c5bdd3ee236002b2a27f0861a8ffebaa565059ca9da9c700b5` |
| Updated independent review digest | `sha256:61c561437bc49284e9e9874fe3452dad0e05da85557a218f352cbb70fb3767b8` |
| Rereview Artifact | `.superpowers/sdd/2026-07-26-harness-phase1a-hardening-implementation/task-11-fix-round-1-rereview.md` |
| Rereview Artifact digest | `sha256:f7f4c2cc80d501608a72d816e614dbd541362068b585ddba7cf5e33b81736802` |
| Machine result digest | `sha256:62d3ec092f05dbb51eff948088dfb5c78c846935f32f03d22fbac618112b8111` |
| Packet validator digest | `sha256:f5c1e9a5385cd76518ec4b442d50ce1346dede2e77f7f155be5ff49c364a0691` |
| Review focus | zero-model evidence accuracy and stop boundary |
| Secret handling | metadata-only |
| Verdict | APPROVE |
| Disposition | accepted；初审 BLOCK 与 changes-required 历史保留，fix round 1 findings closed |
| Fallback | not-needed |

## Role Review Summary

| role | trigger | packet | focus | verdict | disposition | unresolved risk |
|---|---|---|---|---|---|---|
| qa | Task11 initial BLOCK plus same-reviewer fix round 1 closeout | `.superpowers/sdd/2026-07-26-harness-phase1a-hardening-implementation/task-11-fix-round-1-rereview.md` | evidence accuracy, reviewer independence, metric units, tracked/ignored boundary | APPROVE | accepted | initial BLOCK retained；I2/no M0/no Attestation/Phase1B remain blocked |

## Final Evidence Ledger

| acceptance_id | scenario_id | case_class | final_status | artifact | supplemental_evidence | notes |
|---|---|---|---|---|---|---|
| P-A1 | P-S1 | negative | PASS | `.agent-state/experiments/task11-zero-model-evidence-20260728/full-ghb.log` | `report: .superpowers/sdd/2026-07-26-harness-phase1a-hardening-implementation/task-11-report.md` | 684-test revocation/regression matrix |
| P-A2 | P-S2 | boundary | PASS | `.agent-state/experiments/task11-zero-model-evidence-20260728/full-ghb.log` | `report: .superpowers/sdd/2026-07-26-harness-phase1a-hardening-implementation/task-11-report.md` | runtime/freshness negative matrix |
| P-A3 | P-S3 | negative | PASS | `.agent-state/experiments/task11-zero-model-evidence-20260728/verify-phase1a-v2.log` | `report: .superpowers/sdd/2026-07-26-harness-phase1a-hardening-implementation/task-11-report.md` | B read-only rebuild matches |
| P-A4 | P-S4 | positive | PASS | `.agent-state/experiments/ghb-calibration-v2-task11-reports/20260728-001/phase1a-hardening-report.json` | `.agent-state/experiments/task11-zero-model-evidence-20260728/phase1a-v2.log` | exact 122/82 and zero model |
| P-A5 | P-S5 | boundary | PASS | `.agent-state/experiments/task11-zero-model-evidence-20260728/verify-phase1a-v2.log` | `sha256:1cb57b16afcc5b9b23bc2ea058053fe95a51a0857b72b441ff08fb8296a7f97d` | I2 pending, no Attestation |
| P-A6 | P-S6 | regression | PASS | `.agent-state/experiments/task11-zero-model-evidence-20260728/final-validation.log` | `report: .superpowers/sdd/2026-07-26-harness-phase1a-hardening-implementation/task-11-report.md` | migration/self-check/diff-check RC=0 |

## Diff-to-Plan

| item | disposition | reason |
|---|---|---|
| Task11 implementation changes | none | evidence-only task；没有回归需要修复 |
| Bounded full-test policy | used | 2400s boundary；本次在 29:35.19 完整结束 |
| Review-packet extraction rerun | recorded | 首次私有 API 路径误写，按 CLI 路由重跑 |
| I2 / Attestation / Phase 1B | deferred/prohibited | I2 pending，M0=false，无新授权 |

## Handoff

- 本地 commit 后停止，不 push。
- 该 packet 是本地可重算证据，不是外部认证。
- Task11 fix round 1 已由同一独立 reviewer `APPROVE`；初审 BLOCK 历史与工件继续保留。
- 下一步若继续，必须单独授权 I2 external review；只有合法 Review Record 和后续信任边界满足后，才可讨论 Attestation 或 Phase 1B。
