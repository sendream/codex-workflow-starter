# Code Review Guide

## Role boundary
- `ship-check` 只回答：能不能交付。
- `code_review` 只回答：代码质量、变更风险和可维护性是否达标。

## Review checklist

### 1. Requirement alignment
- 这次改动是否真的解决了任务目标？
- 是否顺手扩大了任务范围？
- 是否存在半改半留的状态？

### 2. Architecture / consistency
- 是否符合仓库既有分层、目录结构和依赖方向？
- 是否复用了仓库里已有的成熟模式？
- 是否引入了新的不一致实现？

### 3. Simplicity
- 是否有更简单的实现？
- 是否引入了不必要的抽象、配置、兼容逻辑？
- 是否增加了重复代码？

### 4. Risk / safety
- 是否碰到了数据库、认证、密钥、计费、权限、删除、生产配置等关键路径？
- 是否说明了影响范围和回退点？
- 是否把失败路径和边界情况考虑清楚？

### 5. Validation
- 是否跑了最小必要验证？
- 测试、lint、类型检查或人工验证是否与改动相匹配？
- 未验证部分是否说清楚原因和风险？

### 6. Handoff quality
- `task_plan.md`、`findings.md`、`progress.md` 是否同步更新？
- 需要更新的 references、ADR 或配置说明是否已更新？
- 下一阶段起点和最大风险是否写清楚？

## Output style
- 先列问题，再给结论。
- 问题按严重程度排序，并给出文件或位置。
- 如果没有发现明确问题，直接写“未发现明确问题”，再补剩余风险或验证空白。
