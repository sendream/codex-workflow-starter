# Stage-D Canary 外部前置材料交接

## 目的

本文是当前 Sol/high Generation 的非执行交接单。它只收集真实 Canary 前必须由外部系统或用户提供的**非机密合同和审查结果**，不构造 permit、不接受凭据、不调用 Provider。

当前边界：

```text
runtime implementation head: 7a90b60b98a42e4a29eba46034daa365dbd00ca9
generation: ghb-stage-d-g10-gpt-5p6-sol-high-e1
model / effort: gpt-5.6-sol / high
stage-d source digest: sha256:008de19aedf16d031e253aec65de61c11820699459e1b790aa844878a939abfb
frozen benchmark: 021ed4e0196d7149084f905453fae443510cf14e
screen / formal cap: 40 / 120
status: prepared-not-authorized / phase1b-blocked
```

## 需要外部提供的材料

以下材料必须是非机密描述；敏感值只留在受控执行主机，不进入仓库或交接包。

| 材料 | 必须包含 | 不得包含 |
|---|---|---|
| Endpoint contract | 逻辑 endpoint id、protocol、provider id、带 availability/source 的 Provider observation；Canary 可记录 Epoch unavailable | token、API key、header、query、带凭据 URL |
| Configuration contract | 精确 model、reasoning effort、argv mode、环境白名单、Home 允许文件形状 | `auth.json` 内容、session/cache、原始模型输出 |
| Resource contract | Canary/Screen/Formal 上限、timeout、输出上限、Home 限额、token accounting 决策 | 从 wall time 或日志推算的 token 数 |
| Runtime approval | approved executable、完整 argv 的语义批准、binary/Home/runtime digest | 可执行授权本身、可复用 nonce |
| Independent review | 针对当前 HEAD/source digest 的只读 source-bound 结论 | 只引用旧 generation 的 PASS |
| User approval | 精确 phase、scope digest、批准时间、失效/撤销边界 | 将 `user_authorized=true` 当作用户授权证明 |

当前没有独立 usage channel 时，token accounting 只能使用：

```json
{
  "mode": "unavailable",
  "source": "provider-explicit-only",
  "estimation_allowed": false,
  "missing_usage_action": "record-unavailable"
}
```

## 本地重算和交接步骤

1. 将外部合同作为临时非机密 JSON 提供，不写入 Provider Home、Task Agent workspace 或 `.agent-state` 正式 Trial root。
2. 使用 `tools.ghb_phase1b.materials` 的 canonical JSON 规则重新计算 digest；不接受外部自报 digest。
3. 重新计算当前 `stage_d_source_digest`，并由 source-bound handoff 单独绑定 review checkout HEAD、冻结 benchmark 和 generation。
4. 将完整当前 checkout 交给独立 reviewer；reviewer 必须重新读取源码，不能把项目方测试、旧报告或本文件当作证明。
5. 只有 reviewer 对当前 source digest 给出明确结论，且用户对**唯一 Canary scope**另行批准后，才允许生成 phase-scoped Canary packet。

推荐的本地只读检查：

```bash
PYTHONDONTWRITEBYTECODE=1 python3 - <<'PY'
from pathlib import Path
from tools.ghb_phase1b.frozen_inputs import stage_d_source_digest
from tools.ghb_phase1b.materials import load_materials_template

root = Path.cwd()
draft = load_materials_template(
    root / "docs/evidence/20260804-ghb-stage-d-canary-materials-template.json"
)
assert draft["status"] == "prepared-not-authorized"
assert stage_d_source_digest(root) == draft["identity"]["stage_d_source_digest"]
print("local_materials_preflight=pass")
PY
```

该只读预检使用 `validate_materials_draft()`，不会读取 Codex Home。只有真正进入
live boundary、且仍满足外部 Authority 和一次性授权门槛时，才允许显式调用
`validate_materials_runtime()`；当前 e2 未授权，不能调用后者或任何 Provider。

## 给独立 reviewer 的要求

reviewer 应返回 `PASS`、`FAIL` 或 `INCONCLUSIVE`，并至少说明：

- 审核 checkout 的完整 HEAD 和重算 source digest；
- benchmark 子树是否相对冻结输入不变；
- phase-scoped authorization、一次性 nonce/receipt、runtime artifact 和 bounded Home 是否 fail-closed；
- Sandbox/bridge 是否只在零模型 preflight 中运行；
- 材料模板是否不含凭据且没有把草案变成授权；
- 缺少真实 endpoint、Provider observation、运行时合同或原始工件时，不能外推为 M0/M1/生产资格；Screen/Formal 仍需 available Epoch 或等价 drift bundle。

如果发现 source/manifest/runtime drift、凭据泄漏或缺失关键工件，应停止在 `INCONCLUSIVE`，不要生成资格证明。

## 执行顺序和硬停止

```text
external contracts
      ↓
source-bound pre-live review
      ↓
user approval: Canary only
      ↓
one transport Canary + independent review
      ↓
new Screen approval (exactly 40)
      ↓
independent Screen review
      ↓
new Formal approval (at most 120)
```

任何阶段都不得复用旧 generation、旧 nonce、旧 receipt、旧 review 或旧授权。当前 nonce registry
已使用私有 artifact root 的持久化原子记录；若 Canary 和 Screen 不由同一长驻 supervisor
连续编排，仍必须先审核 receipt 的跨进程转移和最小持久 transition registry，否则停在 Canary 前。

当前 nonce registry 已使用私有 artifact root 的持久化原子记录；receipt 的跨进程转移和
Provider drift transition 仍需在同一 supervisor 或另行审核的最小 registry 中完成。本交接单
不授权任何模型调用，也不支持 M0、M1、M2、Probation、Production 或跨项目泛化。
