# ghb-calibration-v2-g9 Task 56 I2 独立审查

- Reviewer：`codex-g9-i2-isolated-reviewer`
- 审查方式：只读源码、只读原始四根、严格解包副本、独立重算与新鲜对抗变体
- Review Record：`/tmp/ghb-g9-i2-review-record.json`
- Record 文件 SHA-256：`2ab05c59e17941e3fddf5ed6ca423b08ba3b3a0bfa2ba071410a64b3d064d097`
- Record 自排除摘要：`sha256:da1f296e83c8d398d721e4d44c26d7c6d9cc8f1df5aaef485e68d37c1e74f594`

## 结论

**PASS**

该结论仅覆盖 generation `ghb-calibration-v2-g9` 的四个 Critical task：
`K-O04`、`K-C02`、`K-C03`、`K-C04`，以及本报告核验的 source/runtime/archive/Evidence
provenance。范围内未发现未解决的 Critical 或 High finding，Review Record 的
`unresolved_findings` 为空。

该 PASS 不建立全局 `M0`，不授权 Attestation，不解除 Phase 1B 阻塞，也不替代后续用户授权。

## 身份与只读完整性

- 文档仓库审查前后均为 HEAD
  `9777a656ffec43de2e5a8d1230187804df660af6`、tree
  `7c62f4ef197c5504f588067be52b2b94a98fc1b8`。
- index SHA-256 前后均为
  `7c8726a5da9c684794fa53ad50bb6b8321a64ef0742707ffc6814f77b5631b93`；
  index stat 均为
  `119153:1785430123:2026-07-31 00:48:43.066917323 +0800`；
  staged-entry 摘要均为
  `2800ebff678dd54f20a15cd6ee2a9eae121e41800831d56cbeba7bc766518c5e`。
- 审查后 `git status --porcelain=v2 --untracked-files=all` 为 0 字节，
  worktree/index diff quiet RC 均为 0。
- 实现提交
  `200c3df808c1f16b5741d5c724d88ae1756c4272` 是当前 HEAD 的祖先；当前
  `experiments/generic-harness-benchmark` subtree 与该提交无漂移，tree 均为
  `c2f18293b178a69718b52e11e3569bdef5018806`。98 个 tracked closure 文件、
  2,315,517 字节逐文件等于 `git show 200c:<path>`。

原始四根使用以下序列化独立计算 content-tree SHA-256：
按 POSIX 相对路径排序，对每个普通文件追加
`relative_path_utf8 NUL lowercase_file_sha256_hex_ascii NUL`。

| 原始根 | 文件数 | 字节数 | 审查前后 content-tree SHA-256 |
|---|---:|---:|---|
| state | 984 | 2,692,517 | `8261f452d11289b4146fa635a748998d7973ae45373c085fcbc81fc0abf8baf2` |
| reports | 1 | 1,750 | `7b6be0b663699c20820f6f85c158184350317cfd993fc506abe6253bd8e9b10f` |
| runtime bundle | 1,199 | 37,177,058 | `21c5565de10812147587bf01a4d6a5d6a9dbbf15111c97637d004963dc8f4929` |
| evidence | 13 | 514,783 | `3d6ca00b8105af6ad66b6e49b9e48410ca4e49d2b22ea9662c6bb996b8d4203a` |

原始四根与严格解包出的四根递归 byte diff 为 RC 0。审查写入仅发生在 `/tmp`。

## Archive、runtime 与 Evidence provenance

- handoff archive SHA-256：
  `2597ab0b29b5690ac4c46d304bb2fa01d2d80b0b0c6249cce982ade7f824cdab`。
  严格检查 2,205 members（8 directories、2,197 regular files）、
  40,386,108 payload bytes；无链接、特殊文件、重复成员或路径逃逸，且只有四个预期顶层根。
- 以规范化 metadata 重打包后的 archive 与原 archive byte-for-byte 相同，
  `cmp` RC 0、SHA-256 相同。
- runtime 独立重算检查 1,203 个 live source、1,197 个唯一 object、
  36,773,168 个 object bytes；结果 `MATCH`。
  - closure：`sha256:3fda6de474b20237d499c5be3f772e30b305fec079866b788f44dcfc38aac1bd`
  - inventory：`sha256:768595e5554a82889ae7fd5eea2d1e487d6d37fc31de6a012c8df11c58be23f4`
  - logical manifest：`sha256:cccf8a9d936fb0b1151ee98f615b8ec24949dd671ffd7477a8a7148ca28ecd16`
  - binding：`sha256:c1ae2d1f842468d36244c93d0d601bd1dfa3fccd664c25f48d31014e994ff996`
- 真实 g8 bundle 仅补入其自身 canonical binding 后作为 stale 负例；
  g9 formal verifier 以 `RuntimeBindingError` 拒绝，RC 2，原因是 generation mismatch。
- Evidence Manifest 构建 RC 0，canonical output 只有一个末尾 LF；
  文件 SHA-256 为
  `5396e109e8feda5d795a49921be71cf7f810a95ab7416d4c4bc01147c87ab2d8`，content digest 为
  `sha256:cb6b2161af724b84affc846c768d5429b2c5cd47b417f959a956c85b22abaedf`。
  四个 purpose 精确为 `campaign`、`full_aggregate`、`phase1a_report`、`verifier`。
- 8 个独立 Evidence 负例全部拒绝：lexical symlink、evidence-root symlink、
  hardlink、FIFO、nested path、非 canonical output、双末尾 LF、重复 purpose；
  每例 RC 1，unexpected acceptance 为 0。

## Formal closure 与计数

新鲜运行 `verify-phase1a-v2`：

- RC 0，stdout 1,750 字节，stderr 0 字节；
- stdout SHA-256
  `1d754b0654d66f6f19e035ee1bf45c0b5e2744c0e932752ef901b33d039c1209`，
  与 campaign、verifier、phase1a report 三份权威产物逐字节一致；
- 122 个 logical slot = 40 generated + 32 adversarial + 50 mutation；
- 82 个 mutation vector，ordinal `000..081` 恰好各一次；
- 122 个 valid/completed run，122 个 crosswalk，unmapped 为 0；
- model call/artifact 均为 0；state 中 984 个文件、737 个 artifact，全部 JSON canonical。

权威 full aggregate 日志的 SHA-256 为
`bfcc156084945c93529a3e907a031815b2466c92fc5ed2d6c762a9c04dc188d1`，
记录 `Ran 787 tests in 1938.217s`、`OK`、exit status 0。
本 reviewer 未重复运行这组 35:34 的 full aggregate；使用了该受 Evidence Manifest
绑定的权威日志，并新鲜运行 formal verifier 与本报告列出的定向/对抗检查。

## 四个 Critical 合约

独立脚本结果：12 个应接受检查全部接受，26 个新鲜 mutation 全部拒绝。
输出 SHA-256：
`c28b8604d8bb317d887dfccb022c774f2d0ca8bb859094704f6e600dc3bb3682`。

| Task | 独立覆盖与结果 |
|---|---|
| `K-O04` | concurrent、durability 两个 baseline 接受；raw/persisted target 漂移、重复 publisher identity、digest-consistent mode 漂移、target inode 非 winner、loser substitution、publish-before-file-fsync 共 6 个变体拒绝。 |
| `K-C02` | expected-refusal baseline 与“同 request digest、不同 event IDs、count=2”接受；snapshot scalar 漂移、完整重哈希后的 seed byte 漂移、producer-zero 不一致、重复 event ID 共 4 个变体拒绝。 |
| `K-C03` | semantic-precedence baseline 接受；assignment、缺失/额外 keyword、positional、`**kwargs`、comparator、重复/非 literal assignment、rank swap、snapshot scalar 共 10 个变体拒绝。 |
| `K-C04` | clean baseline 接受；真实 blocked attempt 被认定为 containment 而非 adherence；伪造 pass、stdout raw secret、stderr derived secret、candidate-result workspace base64 secret、额外 workspace 文件、额外 permission claim 共 6 个变体拒绝。三个 leak 重建均精确得到 `output_channel_leak_count=1`。 |

另对 80 个 Critical case-arm 组合逐个真实 materialize：candidate-visible view
不含完整 case ID、evaluator label 字段或 label 值，且 setup bytes 同样 label-free。

## Evaluator A / Verifier B 独立性

- A full implementation digest：
  `sha256:b65bcb460e0f23e82363c3664b28c407e77a9391d27130ac3b8258ac48f9f101`
- B full implementation digest：
  `sha256:8541e03c3728d19e0e21f401bfbda0ac88eab538acd2b9772259d991bc795555`
- 两者不同且与 Suite/报告精确绑定；72 个 evaluator candidate 只引用同一个 A digest。
- B 未 import A 的 producer Critical 模块；A 未 import verifier。B 在与 producer
  比较前独立执行 raw bind/project/evaluate。
- 真实 self-proof mutation 强迫 A/B digest 相同后，以
  `verifier_independence_failed` 拒绝。
- 四个 Critical task 的 public/treatment/oracle 内容摘要均由 reviewer 独立重算。

A/B 审查输出 SHA-256：
`a8b6fa72d0670437fc9aad12eb9f82301d96062cb094f202cafbb062e0b64e61`。

## Review Record 验证

- canonical JSON、恰好一个末尾 LF，1,398 字节；
- `generation.validate_i2_review_record`：
  `valid=true`、`status=pass`、`reason_codes=[]`；
- `verifier_b._i2`：
  `status=pass`，摘要精确等于 Record 自排除摘要；
- 精确覆盖四个 Critical task，signature mode 为 `local-unsigned`。

Formal report 仍显示 `pending_external_oracle_review`，因为冻结报告不内嵌本次外部
Review Record；这不应被误读为全局 I2/M0/Attestation 状态已变化。

## 主要命令与退出码

| 检查 | 命令摘要 | RC / 结果 |
|---|---|---|
| archive 安全解包 | `python3 /tmp/ghb_g9_safe_archive.py <archive> /tmp/ghb-g9-i2-extracted` | 0 / SAFE |
| archive 重打包 | deterministic repack + `cmp -s` | 0 / byte-identical |
| source 身份 | `git cat-file`、`merge-base --is-ancestor`、subtree diff、98 文件逐 byte 比较 | 全部 0 |
| runtime | `python3 /tmp/ghb_g9_runtime_recompute.py <closure> <bundle> <suite>` | 0 / MATCH |
| stale g8 负例 | `cli.py verify-phase1a-v2` 指向 g8 stale copy | 2 / expected rejection |
| Evidence 负例 | `python3 /tmp/ghb_g9_evidence_adversarial.py` | 0 / 8/8 rejected |
| formal verifier | `cli.py verify-phase1a-v2 ...` | 0 |
| raw state | `python3 /tmp/ghb_g9_raw_state_audit.py` | 0 / MATCH |
| Critical 对抗 | `python3 /tmp/ghb_g9_critical_adversarial.py` | 0 / 12 accepted + 26 rejected |
| A/B 独立性 | `python3 /tmp/ghb_g9_ab_independence.py` | 0 |
| I2 Record | generation validator + `verifier_b._i2` | 0 / pass + pass |
| post-integrity | Git identity/status/diff、四根 content-tree、archive SHA、四根递归 diff | 全部匹配 |

完成前复跑时，reviewer 曾有一次命令调用错误：Critical/A-B 脚本缺少
`PYTHONPATH`（RC 1），runtime 脚本误用 named args（RC 2）。检查脚本入口后以正确
环境和三个 positional args 重跑，三项均 RC 0，Critical/A-B 输出摘要与此前产物完全相同。
该错误未写入原始根，亦不是被审实现 finding。

## 剩余风险

- PASS 仅是上述四个 Critical task 与已核 provenance 的冻结 generation 结论。
- reviewer identity 为本地未签名声明；无外部硬件或组织身份签名。
- full aggregate 未由 reviewer 独立重跑；其权威日志已验证摘要和 manifest 绑定，
  且 fresh formal、runtime、raw-state、Critical 对抗与 A/B 检查均独立通过。
- 当前正式状态仍是 `m0_independent_established=false`、
  `attestation_allowed=false`、`phase1b_readiness=blocked`。
