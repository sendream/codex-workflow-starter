# Stage-D Live Gate Hardening Evidence（历史基线）

本记录对应旧的 hardening 提交；其中的 source digest 和测试计数不代表当前修复提交。
当前状态以 `20260804-ghb-stage-d-live-gate-remediation.md` 及新的 source-bound review 为准。

## Scope

本轮只收紧 Stage-D 的 live admission 边界，不运行真实 Provider，不创建 Screen 或
Formal trial，也不改变 `experiments/generic-harness-benchmark` 的冻结输入。

当前固定路由为：

```text
generation: ghb-stage-d-g10-gpt-5p6-sol-high-e1
model: gpt-5.6-sol
reasoning_effort: high
```

Stage-D runtime source digest（代码完成后的本地值）：

```text
sha256:f83bdbb7c2a5ee30e33c5070d1326fbd9e1ac9161686f41c149bb6cbd10d3577
```

## 已完成的本地硬化

### 1. 相位化、一次性授权

授权包现在必须声明 `canary`、`screen` 或 `formal` 相位，并绑定：

- 完整授权范围摘要（包含路由、argv、资源、身份和前置证据）；
- 一次性 nonce；
- Screen 对 Canary receipt 的前置绑定；
- Formal 对 Screen receipt 和独立复核摘要的前置绑定。
- pre-live review digest 也属于不可变 scope；变更它必须重新计算 scope digest。

`LiveRunPermit` 和 Canary receipt 均只接受本进程实际签发的对象，序列化 Mapping
或伪造报告不能进入后续相位；同一 nonce/receipt 重用会 fail-closed。

### 2. 运行时合同重新计算

live admission 不再只比较元数据 digest。调用方必须提供 endpoint、configuration
和 resource 三份非空 JSON 合同，系统重新计算其 canonical digest，并与授权包一致；
任一内容漂移都会拒绝授权。

### 3. Provider Home 和桥接命令收敛

- Provider Home 只允许绝对、非 symlink 目录；直接文件仅为私有权限的
  `auth.json` 和可选 `config.toml`；单文件上限 64 MiB、总量上限 128 MiB；
- 完整历史、session、cache 和日志目录不能作为 live Home；
- bridge argv 为封闭集合，拒绝测试 seam、危险 flag、重复 flag、浮动 `latest` 和非当前
  `gpt-5.6-sol/high` route；
- bridge 默认路由与当前授权一致，为 `gpt-5.6-sol/high`；旧 Terra/xhigh generation
  仍不可复用。

### 4. 输出和进程边界

Provider stderr 由独立读取线程限制为 64 KiB；超限会立即终止整个 process group，
超时或残留后代进程也会清理。Canary report 的 digest 覆盖其全部字段（包括失败摘要），避免报告
文件自身的内容与 receipt 摘要不一致。

## 验证结果

```text
python3 -m unittest discover -s tools/ghb_phase1b/tests -p 'test_*.py' -q
Ran 172 tests ... OK

python3 -m compileall -q tools/ghb_phase1b
PASS

git diff --check
PASS
```

新增回归覆盖：

- 授权 scope digest 覆盖 command 和 authorization identity；
- runtime artifact 内容漂移；
- Canary receipt 一次性消费和伪造 Mapping 拒绝；
- report digest 自洽；
- Sol/high 默认 bridge route；
- bounded Provider Home、stderr 上限和非闭合 argv。

## 仍然未建立的主张

- 没有真实 Provider/模型调用；
- 没有新的 Transport Canary、Screen 或 Formal 工件；
- 没有独立 source-bound PASS 复核；
- M0、M1、M2、Production、Probation、WorkBuddyBench transfer 仍不支持；
- 不能从本地零模型测试推导模型质量或 Harness sensitivity。

下一步必须由独立 reviewer 针对当前提交重新计算 source digest、检查新授权相位和
runtime artifact 绑定；在用户提供明确授权及真实 endpoint/provider observation 前，继续
保持 Phase 1B blocked。
