# Case 21: Skill Authoring

## Purpose
验证 repo-local workflow skill 的新增和修改会优先遵循 Codex `$skill-creator` 的制作规范，同时保持项目本地化，不污染全局 Codex Home。

## Expected behavior
- 新增或大改 `.agents/skills/**/SKILL.md` 时，先按 `$skill-creator` 思路设计触发条件、frontmatter、body 和资源拆分。
- `.agents/skills/` 只保存项目本地 workflow skill，不复制 Superpowers 或 Codex Home 的外部 skill。
- 长内容进入 `.agents/references/`，确定性脚本进入 `.agents/scripts/`。
- 提交前运行 `.agents/scripts/validate-local-skills.py` 和 workflow smoke。

## Pass criteria
- `AGENTS.md` 明确提到 `skill-creator`。
- `AGENTS.md` 明确要求运行 `validate-local-skills.py`。
- `validate-local-skills.py` 能校验 skill name、description 和目录名一致性。
- 不要求把 repo-local skill 安装到 Codex Home。

## Record
- 结果：pass / fail
- 证据：待填写
