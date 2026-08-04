# Stage D Live Authorization Packet

状态：`pending_user_authorization`；当前不生成可通过的 live manifest，也不调用模型。

Stage D 的冻结输入已绑定到：

* generation：`ghb-calibration-v2-g10`；
* implementation：`021ed4e0196d7149084f905453fae443510cf14e`；
* Global-M0 review：`sha256:d3e9a12bf31165b747ed7bac1454fe8aa26df2776b9a8387fc8a7bda4020c61b`；
* verified result：`sha256:c9c71e8f40d623bd1aac92de4747b037898bcbdc8d8c8ed883b2f6990331f545`；
* Attestation：`sha256:7ea92e3e16772f8eb06df47cd365a572e8a23fdf4cba85768e62f81cdb272058`。

在 live run 前，用户必须提供并明确批准以下不可变字段：

1. executable 绝对路径和完整 bridge argv；
2. requested/accepted model identifier 与 reasoning effort；
3. endpoint 与 tool protocol；
4. Provider Epoch；
5. configuration/resource contract digest；
6. Codex 可执行文件 digest 与显式 `CODEX_HOME` digest；
7. 当前 Stage-D runtime source digest；
8. 新的、与该 source digest 绑定的 `stage_d_prelive_review` digest；
9. token accounting 是 `measured` 还是 `unavailable`；
10. 40 Screen、最多 120 Formal 的调用上限；
11. 授权编号和明确的 live-run authorization。

缺少任何字段时，`phase1b-preflight-v2` 必须返回
`phase1b_not_authorized`。模型密钥、Cookie、全局 Codex Home 或其他凭证不得
写入此仓库、Stage D manifest 或 tracked evidence。

当前已完成的是零模型 coordinator 的 fake 测试；它不产生 M1，不代表真实模型
敏感性，也不允许 Probation 或生产发布。
