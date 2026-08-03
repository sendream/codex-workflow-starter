# GHB r20 Global-M0 独立复核交接

## 复核对象

- generation: `ghb-calibration-v2-g10`
- successor attempt: `r20`
- formal authority commit: `d01883fea1cdeb49f9d773dcbe03366e0ebb03c5`
- implementation/source commit: `021ed4e0196d7149084f905453fae443510cf14e`
- handoff archive: `sha256:cf0881ef3c1f80c129b9883b95b2e4f8f1e2c06ebc3dc49f6a3da419775fcfc7`
- source bundle: `sha256:eae1d3ee69c99313c12c409f5ab11ad3aeb291a209dcf415d0393bfa89a6f10c`
- source manifest: `sha256:4d90d5fa941f086219c9e5f2dff561bbc6c64d416eea36d2d6c253a516a95438`
- evidence manifest: `sha256:afd458e013b96c4283c47a74e3c3e6e59a3e5deb8288578ae8dfcc30e75ae3db`
- run report: `sha256:001191b71d01b8d90141eb36933377fc33b977bfd29e49e5365105697aafc28c`
- state snapshot: `sha256:8e1a37bcb28347e681bf818cbd45f3e3748fd0069ed746a9ea0d5ff83d3e3814`, 1409 files
- report snapshot: `sha256:acab24c3e8d092c87b885544dc3f75c616bdfd3eef897c871f52b6a4c7d3d1e7`, 4 files
- capture A/B: `sha256:601e1a709445fea125b9c2edf42b7766f1690b5de74e0b9f2121f0212f6a65df`
- repack A/B: same archive digest as handoff

## 硬边界

本包是零模型 Stage-C handoff，不是 M0 结论。请保持：

```text
model_call_count = 0
global_m0_independent_established = false
attestation_allowed = false
phase1b_ready = false
phase1b_readiness = blocked
```

不得运行模型、Task70、Attestation publisher 或 Phase 1B。r19 failed reservation 是历史 immutable 证据，不得读取、修补或复用；只使用 r20 archive 和 source bundle。

## 独立复核方法

1. 将 archive 复制到新建、owner-only `0700` 目录并验证 archive SHA-256；不得访问项目外部 `.agent-state` roots。
2. 从 archive 的 `handoff-manifest.json` 重建 `formal/state`、`formal/report`、`formal/runtime-bundle`、`formal/evidence`、`source`、`results` 和 `review` 逻辑根。
3. 确认 `formal/state` 至少包含 generation index、167 个 slot 对应的 raw `run--*`/reservation/manifest/artifact 文件；本包声明总计 1409 个 regular leaves。
4. 使用 source bundle 的固定 checkout 验证 implementation commit 和 benchmark subtree bytes；不把项目方 report、Gate、Attestation 或 progress 作为正确性证明。
5. 独立执行现有 Phase1A verifier（含 inclusion、replacement、candidate/infra、A/B 和 tamper/replay checks），并记录原始 stdout/stderr、命令、退出码和摘要。
6. 对 archive、manifest、state/run、report、source bundle、evidence 和 review 输入分别做删除、篡改、digest drift、symlink/special-file、replacement bias 与不完整证据测试。
7. 只有全量独立重算 PASS 且无 Critical/High finding 时，才可以写一份 `local-unsigned` review record；否则必须给出 `INCONCLUSIVE` 或 `FAIL`，不得生成 M0、Attestation 或 Phase1B 授权。

## 当前允许的结论

最多判断：r20 handoff 是否让独立 reviewer 能读取并重算完整 raw state/report。即使复核 PASS，也不自动授权 M0、Attestation 或 Phase 1B；这些需要后续独立 gate 和用户明确批准。
