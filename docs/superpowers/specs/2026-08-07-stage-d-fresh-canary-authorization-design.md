# Stage-D Fresh Canary Authorization Design

## 结论

Task 12 只刷新当前 e2 Generation 的 Completion Authority Attestation，并签发一份
短时、单次、尚未执行的 Canary authorization package。它不执行 Canary，不调用
Provider/模型，也不授权 Screen、Formal、M0、Instrument Attestation 或生产。

## 冻结边界

- Generation：`ghb-stage-d-g10-gpt-5p6-sol-high-e2`
- Runtime commit：`bd619065577d2d4d5c6d6fb2b0d54161f9146d50`
- Stage-D source digest：
  `sha256:23831d1dfb89162d10538e7f759483f362e61b8e7a5bb17a3204b72342ee472a`
- Deployment record digest：
  `sha256:db9ba06a55591388676a454fc9b69ff79b4dd241076e3dadcab12044406fbbf8`
- Client identity：UID `997`、GID `988`、supplementary groups `[]`
- Route：`gpt-5.6-sol` / `high`
- 上限：1 次 Canary attempt、1 次 model call、120 秒、无重试

## 状态机

```text
Task 11 prepared-not-authorized
  -> fresh Authority Attestation
  -> independent live verification
  -> one-time authorization package
  -> independent package verification
  -> authorized-not-executed
```

`authorized-not-executed` 只表示包可被后续显式 Canary 命令消费。Task 12 不调用该命令，
不创建 Canary receipt，也不消耗 replay nonce。包过期或 nonce target 出现后自动失效。

## 信任和数据边界

1. 运行时代码从 root-owned deployed source 读取，不从当前工作树导入。
2. Authority 操作只通过受限 Unix socket，由 `997:988`、空 supplementary groups 执行。
3. bounded Home 只做形状和内容摘要，不输出 credential bytes 或语义。
4. fresh package、live verification 和 authorization package 保存在 UID `997` 私有目录，
   mode 为 `0700/0600`，不提交 Git。
5. issuer 和 verifier 不共享签发函数；verifier 重新运行冻结 Validator 和 Authority
   signature/binding 检查，并输出不含 nonce 的摘要记录。

## 失败策略

以下任一情况均 fail closed，且不得签发或继续：source/runtime/Home/argv 漂移、Attestation
不足两分钟、UID/GID/groups 不匹配、Authority signature 或 ledger binding 失败、包摘要不一致、
replay target 已存在、Provider call 非零、`canary_executed` 非 false、Screen/Formal/production
任一被授权。

## 非主张

Task 12 成功不建立 M0/M1/M2，不代表 Provider 可用，不代表模型输出正确，也不代表可进入
Screen/Formal 或生产。它只建立“一份当前绑定、短时、未消费的单次 Canary 启动许可”。
