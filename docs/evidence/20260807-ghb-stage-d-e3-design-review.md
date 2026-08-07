# Stage-D e3 Scheme A Design Review

## Binding

- Reviewer：isolated Codex subagent `/root/e3_design_review`
- Model / effort：`gpt-5.6-sol` / `max`
- Base：`c4e77e8ef8729a23b78e77de0298e4fe03d7e9b4`
- Reviewed Head：`4a64d09a5153bf66c77b277b75e2d51e05df1148`
- Mode：read-only；no repository mutation；no Provider/API/model call；no credential read
- Verdict：`CHANGES_REQUIRED`
- Count：Critical `2` / Important `5` / Minor `0`

## Accepted findings

1. 规格把 design approval 扩写成本地 TDD 授权，与 design-only 边界冲突。
2. 根三文件后部仍以活动语境保存 e2 未执行/未消费状态，可能导致重复签发或执行。
3. Diagnostic 透传字段与现有 `stage-d-failure-v1` 不一致，且缺少外层可复算的 envelope digest。
4. Receipt v2 缺少完整 Schema、attempt binding、原子落盘顺序和总且互斥的状态派生。
5. 新 Auth Route 没有说明如何贯穿 materials、manifest、authorization、live boundary、Bridge、
   Network Policy、Guard 和 Receipt；历史版本分派也未闭合。
6. Auth Metadata 未冻结 no-follow/size/duplicate-key/mode coexistence 和 safe preimage。
7. 先生成 evidence 再提交 runtime 会和 committed-source validator 形成循环。

## Disposition

- 规格修订提交：`0c86cf288e952af26ad1ace9f7759d9d7b40d4b1`
- 修订内容：仅授权书面实施计划；新增 exact Auth Metadata/Auth Route/Receipt v2/Diagnostic
  Envelope v2 合同；定义 historical parse-only/live e3 分派；改为 implementation commit 后从
  clean checkout 生成独立 evidence commit。
- 根状态清理：由包含本记录的后续 docs/root-state commit 完成。
- 当前 Gate：等待对修订规格和根状态的隔离复核；不授权实施计划、代码、部署或 live 调用。
