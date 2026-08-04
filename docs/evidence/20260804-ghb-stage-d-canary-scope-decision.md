# Stage-D Transport Canary 范围决策记录

## 决策

用户已明确授权的范围仅为：

```text
Transport Canary phase
generation: ghb-stage-d-g10-gpt-5p6-sol-high-e1
model / effort: gpt-5.6-sol / high
screen / formal: not authorized by this decision
```

这表示允许继续准备 Canary 所需的非机密合同和独立 pre-live review；它**不等于**
一个可执行的 phase permit，也不替代 endpoint、Provider Epoch、configuration/resource
合同、runtime digest、fresh review 或运行主机上的受控凭据注入。

## 不可自动推导的内容

- 不得从本记录推导 `approved_argv`、endpoint、Provider Epoch 或任何 credential；
- 不得将材料模板中的 `user_authorized=false` 改为 `true`；
- 不得创建或消费 nonce、receipt、Screen/Formal authorization；
- 不得调用真实 Provider 或生成 Attestation；
- 不得把 Canary 通过解释为 M0、M1、生产或跨项目资格。

## 当前绑定

```text
runtime implementation head: fd26061e6ecd04cf2582f2e08f17abde756f2be6
stage-d source digest: sha256:01d713daf15bf57ace013b65c84c3bdf831a33e2e1345b8fc42b5325d2bd89cd
frozen benchmark: 021ed4e0196d7149084f905453fae443510cf14e
state: scope-approved / permit-pending / phase1b-blocked
```

## 下一步

1. 外部材料子代理只整理非机密 endpoint/configuration/resource/provider-epoch 输入，未知值保持缺失；
2. 独立 reviewer 对上述精确 HEAD 和 source digest 做只读 pre-live review；
3. 只有两项结果均满足合同后，才生成针对 Canary 的完整 scope digest 和待用户确认的 phase packet；
4. 若任何 digest、review 或合同漂移，继续保持 fail-closed。
