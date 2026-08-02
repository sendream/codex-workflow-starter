# g10 Attestation Binding Rereview Handoff

## 当前结论

Task73 已在不运行模型、Phase 1B 或 Task70 的前提下，重新冻结
`a7be33010e6177063d0a442d2454d2b25195081d` 的源码并重建 Stage C handoff。
本文件是交给独立 reviewer 的输入，不是 review PASS，也不是
`calibration_i2_review`。在 reviewer 完成下述检查前：

```text
critical_oracle_i2_review=pending_external_oracle_review
global_m0_independent_established=false
attestation_allowed=false
phase1b_ready=false
```

因此本轮没有创建
`docs/evidence/20260802-ghb-g10-attestation-binding-rereview-record.json`。
只有独立 reviewer 给出 clean bounded PASS 后，才允许创建该
`local-unsigned` record。

## 新 handoff

- Archive：
  `.agent-state/experiments/ghb-calibration-v2-g10-task73-handoff-r8/ghb-calibration-v2-g10-stage-c-handoff.tar.gz`
- Archive digest：
  `sha256:9754e968100b571383ff0b8eaf4d33af410fe33abfe77fd1784d89f5ed3e9db0`
- Handoff manifest digest：
  `sha256:9d4edefd606f283ab72007039045fd973ee1e69e212986cf5fe0d010e1debd5e`
- Source bundle：
  `.agent-state/experiments/ghb-calibration-v2-g10-task73-source-r8.git.bundle`
- Source bundle digest：
  `sha256:ff6fc976cf646e50308a0926abe32bc83914600b66a14d8efc4e914376121c74`
- Source manifest：
  `.agent-state/experiments/ghb-calibration-v2-g10-task73-source-manifest-r8.json`
- Source manifest digest：
  `sha256:efcef4ad7f60239a1f333f491ba05e67d618a6e3a2a1b88925f3ee3a138dfeff`
- Implementation commit：
  `a7be33010e6177063d0a442d2454d2b25195081d`
- Required Git ref：只允许
  `refs/heads/main -> a7be33010e6177063d0a442d2454d2b25195081d`
- Logical files：2619；logical roots：7。

Verifier B 已在两个 fresh held context 中重开原 archive，并分别写入两个空目录；
原 archive 与两次 repack 的 SHA-256 均为
`9754e968100b571383ff0b8eaf4d33af410fe33abfe77fd1784d89f5ed3e9db0`，
且两次 `cmp` 均 RC=0。这是 producer-side 交接准备证据，不替代独立 rereview。

## 精确 review bindings

```text
reviewed_evidence_manifest_digest=sha256:6459f2b97e7cd5921601eec389d0c2e21f43904fd8fa8dc00000dbcad16c0902
reviewed_generation_index_digest=sha256:ea769652a06db4cb8df57fdddf5111a1bc7f373c25dffed1e9c12c98e9d8acea
reviewed_handoff_archive_digest=sha256:9754e968100b571383ff0b8eaf4d33af410fe33abfe77fd1784d89f5ed3e9db0
reviewed_handoff_manifest_digest=sha256:9d4edefd606f283ab72007039045fd973ee1e69e212986cf5fe0d010e1debd5e
reviewed_phase1a_report_digest=sha256:0b49ca883cb08f755c3f1ac28fec9d4861c39e6de137b3dfce387eecac98b02c
reviewed_pre_i2_result_digest=sha256:e9f58cef649df7842aa1f85bc0c73fe770c6f1bd632a01f362482c7b4977a62e
reviewed_source_bundle_digest=sha256:ff6fc976cf646e50308a0926abe32bc83914600b66a14d8efc4e914376121c74
reviewed_verified_closure_digest=sha256:98dc6f79509ecc39b38eb20bb205535f34192e759d1ec721b3f4a89b2bb70168
```

七个 logical root digest：

```text
formal/evidence=sha256:25e7c94a27e101b45c7d08e6592fc18bd3a5ba96162eedb6ef9e6867d33f318a
formal/report=sha256:c79186dd90706c5c5bd762d26c04c747d1fb6c85898bf55f2466a815d9b764b1
formal/runtime-bundle=sha256:80af72514c0620b4fc008d79ac3e6bcb9e68f98fbbaf6c681e243b9ddd20390f
formal/state=sha256:6471fe13f64aa320736f1ba84d6d6f53679333ac921980154eb2def9e33df0da
results=sha256:2d08344104714c6988dd5a49bb6470b24e511467bdb2f5501159f8dba92c0415
review=sha256:9b579d7508d852c3b98f573ddf5f4ab6d610746766f7d112c1b89d851117614d
source=sha256:31f00204b97ad286453901a1d281437322f642ade2e6d7801f5148fca55141d8
```

## 独立 reviewer 必做项

1. 仅消费上面的 r8 archive；用 Verifier B fresh reopen，核对 canonical
   USTAR/gzip、2619 logical rows、7 root digests、所有对象与逻辑 mode。
2. 离线重建 source bundle，要求 bundle ref inventory 精确等于单一
   `refs/heads/main`，checkout 到 `a7be33010e6177063d0a442d2454d2b25195081d`，
   并逐项复算 847 个 tracked path/mode/blob。特别核对：
   - Attestation Schema blob：`9f78948c91a5d8c11a8f0528f566bf3a89c8128e`
   - Verifier B blob：`d59c75d6697ba59bfcb1a482543740cbbeb11f22`
3. 在 fresh process 中重跑 `verify-phase1a-v2`，要求与 handoff 内报告一致：
   8 tasks、167 logical slots、63 mutation slots、95 vectors、0 model calls、
   0 unmapped completed runs，同时保持 I2 pending、M0/Attestation/Phase1B false。
4. 用 handoff 内 source checkout 的 v2 Schema 和 Verifier B 校验真实 g10
   Attestation 六字段 envelope；要求 g10 generation/index pair 被接受，而 g9
   index、未知 generation 和 generation/index mismatch 被拒绝。
5. 独立 repack 到 fresh empty output，并要求 archive 与 manifest 字节摘要均与
   本文一致。
6. 显式拒绝旧 Task68/69 handoff：旧 archive digest
   `sha256:3c031329ca28e5e2988abe135ec6ce6ec2196e8a56c03ca2afe7173ba3fbaf37`、
   source head `22b5d516837b26488657f7e56a2e56d64b162d4f`，不得用于新的 Review Record、
   Task70 或 Attestation。
7. 只有上述检查全部通过且无 unresolved Critical/High/Medium finding，才生成精确
   绑定本节八摘要的新 `local-unsigned` rereview record。不得复用或改写旧记录。

## 本地前置验证与已知边界

- g10 binding 2/2、generation migration 3/3、Schema 8/8、Stage C handoff
  26/26、global-M0 binding 8/8、Evidence Manifest 8/8、generation v2 23/23
  均通过，共 78 个 current-generation focused tests。
- `compileall`、`git diff --check`、g9 immutable baseline 均 RC=0；g9 baseline
  digest 保持
  `sha256:03745212fe5c5adf3b90cbffc0f88d3a0445ab4e42395857ce4782748b216cbf`。
- 历史 `test_verifier_b_v2.py` 仍以已撤销 g9 构造 fixture，81 tests 在 setup
  产生 83 个 `GenerationRevoked` error（RC=1）。实施计划明确把它视为已有历史
  fixture mismatch，不把它当 current-generation gate；本轮未修改或掩盖该结果。
- r6 source manifest 的 benchmark base SHA 被截为 39 位，正式 Stage C parser
  因 `source commit binding is invalid` fail-closed。r6 未被覆盖；r8 manifest
  恢复实际 40 位 base
  `8bfc83e07ddc2554c35fe97a7417be0445bfedb7`，并重新通过 ancestry 与完整 tree
  inventory 校验。
- r53→r6 报告只有 10 个 source/authority/verifier 派生摘要变化；其他 21 个顶层
  语义字段一致。没有运行模型、Phase 1B、`verify-global-m0-v2` 或 Attestation
  publisher。
