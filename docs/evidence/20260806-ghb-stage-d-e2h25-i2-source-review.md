# Stage-D e2 / E2H25 独立 I2 Source-bound 审核

## 结论

`PASS`。此前 E2H25 的 Authority Socket 访问阻断已关闭，只允许继续准备一次性
`ghb-stage-d-g10-gpt-5p6-sol-high-e2` Transport Canary 授权。

本结论不授权 Screen、Formal、global M0、Instrument Attestation、生产或重复
Canary。

## 冻结绑定

- reviewed HEAD：`92a513285ef028da24830e4e037532ca0f3a5c65`
- runtime commit：`c7b7562dee370dd5e947a290416fa795d79da878`
- Stage-D source digest：`sha256:fb03662c0241437b27178e12ebe12ab9b0f2573472d5c10fc46b1da778c61528`
- Authority contract：`sha256:113bca18b6e738443ad5da2616cca4499626fde2bdf930dd05206143db32d120`
- refreshed Authority evidence：`sha256:02d94ff32f77343ce0fa31bf0c9553ec80c1f1cc06644c932a618bf8c5deac72`
- refresh package canonical digest：`sha256:09692e402a182d173e7f71d92949be48268aeffe22221e75213f548c2a21866f`
- independent result canonical digest：`sha256:9ecd4c321bdd1cf746423243d3837d7cbe865d0c3850f2ba16b2a16f424b7a78`

## 独立核验结果

- 15/15 canonical/link 检查通过；
- 4 个 live step 与 10 个 rejection leaf 的 raw-fact/projection 链通过；
- staged source 与 runtime commit 的 36/36 文件一致，无 drift；
- `journalctl` 证明 refresh 和 verifier 分别在 11:46:54 与 11:47:00 通过
  `setpriv --reuid=997 --regid=988 --clear-groups` 执行；
- verifier 结果为 `UID:GID=997:988`、无 supplementary group；
- verifier 成功路径强制经过 AF_UNIX、双向 `SO_PEERCRED`、HMAC Attestation 和当前
  ledger head 校验；
- Provider 调用为 0，未读取 Provider 凭据，未运行 Canary/Screen/Formal。

## 时效与边界

已审核的 Authority Attestation 在 `2026-08-06T03:56:54Z` 到期，不能用于新的
admission。实际签发一次性 Canary permit 前，必须生成一份新的、仍在有效期内且
source/runtime 同源的 Authority Attestation；endpoint profile、bounded Home 和 exact
argv 也必须在同一 admission 中重新验证。

审核者是隔离上下文的 `gpt-5.6-sol` / `max` 自动化 reviewer，身份为
`/root/e2h25_final_i2_review`。该结论属于本机 local-unsigned 过程审核，不构成组织或
密码学第三方认证。
