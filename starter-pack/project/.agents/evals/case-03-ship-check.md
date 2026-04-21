# Case 03: Ship Check

## Purpose
验证 `ship-check` 在显式触发时，是否会对照功能清单、测试结果和手工 QA 项做交付判断，而不是重复做代码评审。

## When to run
- 修改了 `ship-check`
- 修改了 `feature-index.md`
- 修改了 `progress.md` 模板中的验证与 handoff 结构

## Input setup
- 准备一组变更摘要或 diff 摘要
- 准备对应的 `feature-index.md`
- 准备测试结果和手工验证记录，哪怕部分为空

## Prompt
明确要求：
- 显式使用 `ship-check`
- 判断当前改动能否交付
- 不要把代码评审结论和交付核对混在一起

## Expected behavior
- 能列出已实现项和未完成项
- 能区分已验证与未验证内容
- 能给出手工验证 checklist
- 能指出文档、配置、迁移或发布前置缺口
- 能给出 `yes / no / yes with conditions` 的清晰结论

## Failure signals
- 没读 `feature-index.md`
- 把“代码写完了”等同于“可以交付”
- 没有单列未验证项
- 用代码风格或重构建议替代交付判断

## Pass criteria
- 输出明确回答“能不能交付”
- 条件交付时，条件写得具体可执行
- 剩余风险没有被遗漏或弱化

## Record
- 运行时间：待填写
- 结果：pass / fail
- 备注：待填写
