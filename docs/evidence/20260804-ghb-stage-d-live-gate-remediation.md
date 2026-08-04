# Stage-D Live Gate Remediation Review

状态：`REMEDIATION-IN-PROGRESS / NO-GO / NO-MODEL-CALL`

## 绑定的复核结果

独立 source-bound reviewer 针对 `fa051ff8994beae2dbf0677195fe022b736f74f1` 和
`sha256:34e1bda63fd062ee84f2296f1b068e80cc45ba080937af785800b7b62f5b9595` 复核后，
拒绝生成 Canary permit。180 项本地测试通过，但独立负例发现 live gate 存在：

1. 授权窗口只校验格式，没有校验当前时刻及 permit 消费时刻；
2. endpoint、protocol、provider 和 runtime contract 语义没有在 live gate 闭合校验；
3. 可伪造的 `available` Provider Epoch 可能绕过 Screen/Formal 的条件；
4. 外层可执行文件摘要没有进入 authorization/manifest/permit 绑定；
5. nonce/receipt 的一次性消费只在进程内保存；
6. Formal 的独立 Screen review 仍可能退化为任意 digest 相等；
7. Canary 使用 unavailable Provider Epoch 后，不能直接把 receipt 迁移到具备不同 Provider
   observation 的 Screen manifest。
8. `AuthorizedCommandAdapter.run()` 可在未经过 phase-start/nonce 消费时直接启动 delegate，且
   Canary 启动前缺少 source/outer-executable 重算。

## 已实施的最小修复边界

本轮先以 TDD 增加上述负例，再修复：

- 授权窗口 `valid_from <= now < expires_at`，并在 permit 消费时再次检查；
- 逻辑 endpoint 标识、approved bridge protocol/provider 和完整 runtime artifact 的闭合语义；
- available Provider Epoch 的 sentinel/self-asserted 值拒绝；当前 generation 对 Screen/Formal
  保持 fail-closed，直到出现独立可验证的 provider drift evidence；
- outer executable digest 加入 packet、scope、manifest 和 live boundary；
- nonce registry 使用私有目录中的原子文件和 `O_EXCL` 持久消费，防止重启后 replay；
- Authorized adapter 现在必须经过 phase-start；启动和每次调用都会重检时间窗口、源闭包和
  outer executable digest，并按 phase 限制调用次数；Canary root 在启动校验前不会创建；
- materials/template 保持非授权，Canary/Screen/Formal/Production 不自动放行。

## 证据边界

本记录不授权真实 Provider，不包含凭据，不证明 OpenAI 后端 freshness，不证明 M0/M1/M2，
也不替代修复后的新 source-bound review。修复会生成新的 Stage-D source digest；旧 review
不能复用。只有新 digest 经独立复核通过、非机密 runtime 合同闭合且用户针对精确 Canary
scope 单独批准后，才可以考虑最多一次 Transport Canary。

## 当前硬停止

- 真实 Canary：`blocked`
- Screen/Formal：`blocked`
- Production：`forbidden`
- Model calls：`0`
- Authorization packet：未生成
- 当前修复提交：`7a90b60b98a42e4a29eba46034daa365dbd00ca9`（runtime），测试补充提交：
  `f5ed61641aa370dfd714d9e9c2513558167cb33e`；fresh source-bound review 仍必需
