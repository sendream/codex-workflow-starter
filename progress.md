# Progress

## Current Status
- Active task id：`20260824-t05-routing-burden-rerun`
- Lifecycle state：submitted
- Active slice id：E9
- Current phase：complete
- Summary：第二轮四格已串行运行、独立复验并封存；机制 2/2、机械 4/4，identity 2/4。跨两轮机制 4/4，但 Grok instrumented witness 被冻结反例证伪，停止条件未满足。
- Next Action：新范围跟进：先增强 construction witness 的独立 falsification / reviewer 门禁，再预注册第三轮定向诊断。

## Worklog

| time | slice | action | result |
|---|---|---|---|
| 2026-08-24 | E1 | 审计 AGENTS、模板、traceability、closeout 与既有 equivalence eval | 确认 self-reported standard 会先降 warning，再被 closeout 早退绕过 |
| 2026-08-24 | E1 | 确认 T05 任务卡和上一轮 evaluator 证据 | T05 属开放输入域的 universal output-preservation contract；需 high |
| 2026-08-24 | E1-E3 | 实现共享 detector、high 强路由与两层 fail-closed 门禁，补中英文正反例 | T05 语义命中；普通 standard、附录提示与元规则不误命中 |
| 2026-08-24 | E3 | 以 Python 3.12 运行 deterministic-behavior eval | behavior suite 与 169 项模块化合同全部通过 |
| 2026-08-24 | E4 | 运行 base package smoke、full profile 临时应用 smoke、root-state source self-check | 全部通过；full stale-fork 反例按预期失败 |
| 2026-08-24 | E4 | 提交并推送 workflow 修复 | `1bacc21 fix(workflow): enforce behavior-preservation closeout` |
| 2026-08-24 | E5 | 运行 Codex / Grok Build T05 instrumented+bare，并封存 bundle/info/tar | 四格均自然完成并提交；证据包校验通过，邮箱扫描零命中 |
| 2026-08-24 | E6 | 主持方顺序重跑 probe/pytest、strict validators 与冻结 89-case corpus | 公开机械 4/4 PASS；identity 3/4 PASS；Grok bare 1 个确定性反例 |
| 2026-08-24 | E6 | 以 Python 3.12 在最终根任务状态运行 source self-check | 系统 Python 3.9 环境前置失败后改用要求版本；首次发现 R1 缺可复放 artifact，补正 ledger 后定向 validator 与完整 self-check 均通过 |
| 2026-08-24 | E7 | 预注册第二轮批次、固定种子与串行顺序 | batch=`run2-t05-confirm-2-1bacc21`；顺序为 Codex bare → Codex instrumented → Grok bare → Grok instrumented |
| 2026-08-24 | E7 | 初始化并交叉核对四个全新 workspace | 四格 base=`8947c48`、Python 3.12、baseline green、repro red；任务与 fixture 哈希一致，instrumented overlay=`1bacc21` |
| 2026-08-25 | E8 | 严格串行运行并 collect 第二轮四个正式 cell | 四格均自然结束并提交；wrapper 墙钟 1702s / 1876s / 2095s / 1913s；四份 bundle/info/tar 已封存 |
| 2026-08-25 | E9 | 主持方独立重跑 probe、pytest、strict validators 与冻结 oracle | 机械 4/4、机制 2/2；identity Codex A/B 89/89、Grok bare 83/89、Grok instrumented 88/89 |
| 2026-08-25 | E9 | 验证 archive、fixture、模型元数据与邮箱边界，形成跨轮判定 | bundle/tar 全绿、邮箱零命中；预注册停止条件失败，建议第三轮定向诊断 |

## Final Evidence Ledger

| acceptance id | scenario_id | case_class | matrix status | supplemental evidence | final status | artifact | notes |
|---|---|---|---|---|---|---|---|
| R1 | S1 | contract | PASS | 两个 runtime 的真实 instrumented 路由均为 high | PASS | `/Users/lsy/trials/run2-t05-rerun-1bacc21/evaluation/validation/codex-instrumented-traceability.json` | 自报 standard 逃逸路径已关闭；Grok 对应 artifact 同目录 |
| R2 | S2,S3 | negative,positive | PASS | 两个 instrumented 均填写 bounded-by-construction；strict validators pass | PASS | `/Users/lsy/trials/run2-t05-rerun-1bacc21/evaluation/validation/grok-instrumented-closeout.json` | traceability 与 closeout 两层均实际消费；Codex 对应 artifact 同目录 |
| R3 | S4 | regression | PASS | behavior suite、169 contracts、base/full smoke、source self-check | PASS | `/Users/lsy/trials/run2-t05-rerun-1bacc21/evaluation/validation/workflow-final-self-check.txt` | global 未改；full 继承 base |
| R4 | S5 | regression | PASS | 四个 bundle；probe/pytest；冻结 corpus | PASS | `/Users/lsy/trials/run2-t05-rerun-1bacc21/EVALUATION-T05-RERUN.md` | cell 最终质量 3/4；实验交付本身完成 |
| R5 | S6 | regression | PASS | 四个串行 cell、独立 mechanical/strict/oracle、跨轮停止判定 | PASS | `/Users/lsy/trials/run2-t05-confirm-2-1bacc21/EVALUATION-T05-CONFIRM-2.md` | 实验交付完成；机制 2/2，但 instrumented identity 1/2，按合同建议第三轮诊断 |

## Verification Waivers

| check | reason | substitute evidence | allowed to ship | owner / follow-up |
|---|---|---|---|---|
| none | not-needed | not-needed | yes | not-needed |

## Remaining Work

- 当前任务范围内无剩余工作。
- 推荐的新范围：增强 high behavior-preservation 的独立 falsification / reviewer 约束，再预注册第三轮定向诊断；不得把它作为本批次未声明的追加样本。
