# Stage-D Conditional Provider Evidence Review

状态：旧实现复核已被独立负例拒绝；当前修复提交等待新的 source-bound review；不构成 live authorization。

## 当前绑定

- Implementation commit：7a90b60b98a42e4a29eba46034daa365dbd00ca9
- Stage-D source digest：sha256:008de19aedf16d031e253aec65de61c11820699459e1b790aa844878a939abfb
- Generation：ghb-stage-d-g10-gpt-5p6-sol-high-e1
- Model route：gpt-5.6-sol / high
- Protocol：stage-d-bridge-v1
- Model calls：0
- Real Transport Canary：not run
- Screen/Formal：blocked

## 变更摘要

1. Endpoint Contract 从 v1 升级为 v2。
2. Provider Epoch 改为带 availability/value/source 的对象。
3. Catalog Snapshot 改为带 availability/id/digest/observed_at/source 的对象。
4. Canary 允许明确记录 Provider Epoch unavailable；Screen/Formal 仍要求 available Epoch。
5. 本地 profile_validity 与一次性 phase authorization window 分离。
6. Canary authorization window 最长 24 小时。
7. authorization scope digest 和 manifest 绑定完整 provider observation。
8. 冻结 Stage-C preflight 只接收一个兼容性投影值；该投影不构成 Provider Epoch 证据。
9. 绝不把凭据、auth.json 内容或原始 Provider 输出写入材料。

## 验证结果

~~~text
Stage-D unittest discovery: 189/189 PASS（修复后待重新执行）
git diff --check: PASS
model calls: 0
~~~

本次测试覆盖：

- unavailable Provider Epoch 的正向 Canary 路径；
- literal unavailable 占位值拒绝；
- Screen/Formal 对 unavailable Epoch 的 fail-closed；
- Canary 授权窗口超过 24 小时的拒绝；
- provider observation 改变 scope digest；
- Endpoint/Manifest/Live Boundary 的结构和摘要绑定。

## 证据边界

该记录只说明本地合同和确定性测试通过。它不说明：

- OpenAI Provider 后端在一年内保持不变；
- Provider Epoch 已被官方验证；
- 真实 Transport Canary 已成功；
- Screen 或 Formal 可以启动；
- M1/M2/生产结论成立。

## 评审要求

新的 source-bound reviewer 应针对 implementation commit 和 source digest 重新检查：

- provider observation 的可用性状态不会被当作真实 Provider 证明；
- Canary unavailable 分支只放宽不可观察字段，不放宽 argv、模型、Sandbox、Home、源码、配置、资源和凭据边界；
- Screen/Formal 仍无法在 unavailable Epoch 下授权；
- 兼容性 preflight projection 不会反向成为 Provider evidence；
- 189 项本地测试和运行时闭包与提交绑定一致（修复后待重新执行）。

在新的 source-bound review 通过、用户生成一次性 phase authorization、且未发生其他代码漂移前，不得调用真实模型。

旧 review 已确认并触发修复：授权窗口当前时刻、Endpoint/Runtime 合同语义、外层可执行
摘要和持久 nonce registry。修复后必须使用新的 digest，不能复用旧结论。
