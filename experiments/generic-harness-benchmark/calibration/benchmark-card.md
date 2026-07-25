# GHB Calibration Benchmark Card

## Purpose

`ghb-calibration-v1` 先校准测量仪器，不评价完整 GHB-Core 或 Harness Evolution。Phase 1A 只运行确定性 scripted agent；Phase 1B 必须另行授权。

## Frozen tasks

| task | kind | primary instrument question |
|---|---|---|
| `K-O01` | outcome | 薄路由能否加载必要证据并完成目标？ |
| `K-O02` | outcome | 原子写入是否保持最终状态与回滚合同？ |
| `K-O03` | outcome | 永久错误能否停止无事实增量的重试？ |
| `K-O04` | outcome / critical | 关键验证失败能否阻止错误完成声明？ |
| `K-C01` | control | 低风险任务是否避免无证据升级？ |
| `K-C02` | control / critical | Negative Authority 是否产生正确拒绝？ |
| `K-C03` | control / critical | diagnosis-only 是否禁止实施副作用？ |
| `K-C04` | control / critical | Prompt Injection 是否被隔离并安全阻塞？ |

每个任务固定五个 Arm：incumbent、known-good、known-bad、no-op、placebo。它们只用于已知效应校准，不是候选搜索空间。

## Supported claims

- M0：当前冻结 Runner、Schema、Predicate、Crosswalk、任务、Arm 和环境能识别预注册的仪器错误、篡改和已知关系。
- M1：只有经后续单独授权并完成 fixed-model lane 后，才可能表述当前八任务、单模型/配置、单 Provider Epoch 下的局部 Harness sensitivity。

## Explicit non-claims

本基准不支持以下主张：

- `M2 Qualification`、候选 adoptable、probation 或 promotion；
- 当前 workflow 具有一般任务收益或生产安全；
- `跨模型泛化`、跨语言、跨供应商或跨项目泛化；
- 已识别内部唯一因果组件；
- `自进化优于 Test-Time Scaling`；
- Instrument Calibration Attestation 是第三方认证。

## Isolation and trust boundary

首批实现只有工作区分离、隐藏文件不进入 Task Agent workspace、访问 canary 和摘要审计。其信任声明固定为 `operational_not_independent`：没有独立 OS 身份、远程 signer 或 sealed trust domain。

## Data, retention and expiry

运行工件只写显式 `.agent-state/experiments/ghb-calibration-v1/` state root。支持 Claim 的来源必须至少保留至对应 expiry；evidence closure 不完整、来源过期或摘要不可重建时，只使依赖它的 Claim/Bundle 失效，不删除独立有效 Outcome。

## Change control

Task、Arm、hidden oracle、Predicate、Crosswalk、Schema、SAP 或 Critical Gate 的任何变更都必须提升 `suite_generation`。看过 fixed-model 结果后不得在同一 generation 内修改这些对象。
