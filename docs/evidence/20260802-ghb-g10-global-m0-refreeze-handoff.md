# g10 Global-M0 Refreeze Handoff

## 当前结论

deterministic checkout mode repair 已在 commit
`21cd8aa874f60c2baeca1e68597cb400ed78c4d7` 落地并通过 task review。本轮基于该
commit 重新运行 zero-model Phase1A，创建 current-commit-bound runtime bundle、
单 ref source bundle 与 fresh r10 Stage-C handoff。本文件仅供后续独立
**global-M0** reviewer 使用，不是 review record，也不授予任何资格：

```text
global_m0_independent_established=false
attestation_allowed=false
phase1b_ready=false
```

旧 r8 handoff 与 Task73 bounded rereview record 均因 source commit 改变而 stale，
不得用于新的 global-M0 review、Task70 或 Attestation。

## Fresh r10 handoff

- Archive：
  `.agent-state/experiments/ghb-calibration-v2-g10-task74-handoff-r10/ghb-calibration-v2-g10-stage-c-handoff.tar.gz`
- Size：19,300,334 bytes；logical files：2619；logical roots：7。
- Archive digest：
  `sha256:260971c84426a10e626b57f8c6be82ba6230e2b9cd3208780a4f07bba53f0d7a`
- Manifest digest：
  `sha256:1687de600d0e8ed1f0d3d394b3cd045e233e81725c2435a87e6420b35e7c5b86`
- Source bundle digest：
  `sha256:5fbd43fa8c41d4edf41c2fe509ba2976ac5e04f5c63c1f9be7745607eff54d55`
- Source manifest digest：
  `sha256:6cdb26cc4f88245816dbe4800cf9e562f6b366c7f0a5497183bbab31d35a7c4b`
- Source inventory：848 tracked path/mode/blob；唯一 ref 为
  `refs/heads/main -> 21cd8aa874f60c2baeca1e68597cb400ed78c4d7`。

checkout repair 的三个 tracked blob：

```text
experiments/generic-harness-benchmark/runner/calibration/stage_c_handoff_v2.py=70ac8827c257db6e51caec5eebe301e33b3de085
experiments/generic-harness-benchmark/runner/verifier/stage_c_handoff_b_v2.py=1531f4d11d7f3625e66309d240d861c7efa9ae8e
experiments/generic-harness-benchmark/tests/test_stage_c_handoff_v2.py=d602820bc3fbd8a064706eee5aa4a3dd66bd0c7c
```

## Runtime、Phase1A 与 review bindings

fresh runtime bundle 绑定 current HEAD，并由 Producer/Verifier-B 双验：

```text
runtime_closure_digest=sha256:3fda6de474b20237d499c5be3f772e30b305fec079866b788f44dcfc38aac1bd
runtime_bundle_manifest_digest=sha256:cccf8a9d936fb0b1151ee98f615b8ec24949dd671ffd7477a8a7148ca28ecd16
runtime_bundle_inventory_digest=sha256:768595e5554a82889ae7fd5eea2d1e487d6d37fc31de6a012c8df11c58be23f4
runtime_bundle_binding_digest=sha256:d4c05cb2fa6cf19c11a7d815ce896851ae2e8731cc13aea4baef1f248ae014ef
```

Producer、fresh Verifier-B rebuild 与正式 Phase1A report 三方 bytes 相同，digest
均为 `sha256:b98dca921f916ce46539a6b9a618bca5a51c8cf53e95830ae8fa0a58bcb5f0b5`；
报告固定 167 slots、63 mutation rows/95 vectors、0 model calls、0 unmapped，且
`local_required_gates_passed=true`。八项 review bindings：

```text
reviewed_evidence_manifest_digest=sha256:b24def5e33a359e3c9b5d0e9171cc01f4f19105d29fca3cf537feab8b7dc96f2
reviewed_generation_index_digest=sha256:887f6b519013ffe39a77d247c4c1f2ffefbb8d399e0bd382c173f10fd2a57929
reviewed_handoff_archive_digest=sha256:260971c84426a10e626b57f8c6be82ba6230e2b9cd3208780a4f07bba53f0d7a
reviewed_handoff_manifest_digest=sha256:1687de600d0e8ed1f0d3d394b3cd045e233e81725c2435a87e6420b35e7c5b86
reviewed_phase1a_report_digest=sha256:b98dca921f916ce46539a6b9a618bca5a51c8cf53e95830ae8fa0a58bcb5f0b5
reviewed_pre_i2_result_digest=sha256:e9f58cef649df7842aa1f85bc0c73fe770c6f1bd632a01f362482c7b4977a62e
reviewed_source_bundle_digest=sha256:5fbd43fa8c41d4edf41c2fe509ba2976ac5e04f5c63c1f9be7745607eff54d55
reviewed_verified_closure_digest=sha256:6006a663824b3e118987f761f70c441d5a87e740a50e169a6d3eaf8668711f62
```

七个 `logical_root_digests`：

```text
formal/evidence=sha256:95f09c1c5a3c1e6e05d0a6ee7c13808a00d6fd047dc1090a1016c9b603e19610
formal/report=sha256:5841a82b555e74d1eb1151100bcf144989c06579363cfbfba782ca6896feb120
formal/runtime-bundle=sha256:8e0cf3829eace622aff640e55693e477473e735e4fffecb961587ac61093ab2b
formal/state=sha256:23b6027478f2e438b6bf98cfb08065d9c68db6da7a6929f73488864779e19d04
results=sha256:62a39cda911bd8641cd3f36560ba5275a6e5a332108473d0b731691af1e97e82
review=sha256:60667bbe00f02606a3ae61312cce4e60015b5835f62236bbd2ffee8cc0a99292
source=sha256:bf0e80cd86c67a382c34773d75e958667be49c8087b22f5ab93b6fee49ef442c
```

## Rebuild、验证与下一步

- caller `umask 077` 下，Producer 与 Verifier-B 使用两个独立 fresh process
  reopen/repack；source checkout HEAD 均为 `21cd8aa…`，代表性 non-exec/exec
  mode 为 `0644/0755`。
- 原 archive、Producer repack 与 Verifier-B repack 三方逐字节相同，digest 均为
  `sha256:260971c8…f0d7a`；两个 0700 repack root 各只有一个成品。
- final current-generation focused matrix 79/79 PASS；g9 baseline RC=0、targets=8，
  digest 保持
  `sha256:03745212fe5c5adf3b90cbffc0f88d3a0445ab4e42395857ce4782748b216cbf`。

下一步只能由独立 global-M0 reviewer 消费 exact r10 archive，重跑全八任务、十七
组件、167-slot/95-vector 合同，并产生与八项 bindings 精确一致的新 global-M0
review record。本次 refreeze 没有创建新的 global-M0 review record，也没有运行
Task70、Attestation publisher、Phase 1B 或模型；不得外推为 external trust、
M1/M2 或 production。
