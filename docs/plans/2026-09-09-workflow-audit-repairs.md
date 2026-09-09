# 日常工作流审查修复与论文对比

日期：2026-09-09。基线：`070c71b98c01912b5dbfbf03d7f020ec1b010a06`。
分支：`codex/workflow-audit-repairs-20260909`。

## 目标与范围

用户已选择先修日常工作流，再比较效果、速度、成本和易用性。修复影响 base、安装器、同步审计和两个可选 profile 的 smoke；global 不变。Screen40 继续 deferred，不开启模型调用或改冻结实验状态。

沿用全局审查确认的 S1–S5、普通审查路由问题，以及安装后 profile smoke 的同类合同问题。PR #2 当前仍 OPEN；定向解决同类问题，不合入其中与本任务无关的默认行为变更。

## 方案与验收

- S1：回滚 dry-run 执行同样的边界和文件漂移检查，只输出计划；全目录字节快照不变，真实回滚仍能恢复。
- S2：tooling-map 归入项目知识，普通 overwrite 保留，显式 overwrite-references 才能替换；审计标记为允许的项目定制。
- S3：审计读取 installed-base/source-assurance 合同；省略的 assurance 不误报，真正丢失的必要文件仍失败；保留旧安装的 assurance 检测。
- S4：安装前验证所有写入目标（含状态目录、hooks、global、Git exclude）的解析路径；越界链接在写入前拒绝，正常 linked worktree 的 Git exclude 继续支持。
- S5：解析 TOML 的 hooks 正式键与旧别名，识别默认启用、显式关闭、非法配置、路径等价表示；不把文本注释当配置。
- 普通 review：默认 G00/G19，不自动选择 Role Reviewer 或要求无关任务状态；显式 reviewer/复杂风险路径仍有效。
- profile：默认安装不包含的 eval case 不作为安装后 smoke 的文件前提，源仓 eval 仍保留。

## 阶段

1. [complete] 恢复审查证据、检查 PR #2、创建独立 worktree。
2. [complete] 写 CLI 级复现和回归，确认基线失败；按上述合同修复。
3. [complete] 分层验证通过：169 项既有合同、11 项新增回归、base/full/profile smoke、正负向 eval 和根状态；详见验证报告。
4. [complete] 七篇核心论文及较新候选已核对版本和原文；配对 CLI 及四种安装负担测量完成。
5. [complete] 独立 Standards/Spec 复核均无未关闭发现；修复提交 d8c716d 与原 jins 分支已同步到 GitHub，远程哈希一致。

## 验证环境与已知限制

Windows + Git Bash + Python 3.14；现有默认 python 是 2.7，测试使用独立 PATH shim。之前的源仓自检因 Windows/Git Bash 路径表示不一致失败，将复现并修复相关诊断问题，不跳过断言。Linux/macOS 的专有检查按实际环境报告。

## 调查记录

- 基线检查：工作区干净，main/jins 都在 070c71b；隔离 worktree 已创建。
- 原审查 CLI 日志证明 S1–S5；本次将用新临时目录重新验证。
- 假设优先级：遗漏 dry-run 分支和 project knowledge 分类；audit 未应用安装合同；安装 copy 前未校验解析路径；feature flag 使用字符串匹配。逐项通过真实 CLI 回归验证。
- 旧 Stage D 根三文件保持历史状态，仅添加维护任务链接；本文件拥有本次修复的执行状态。

## 复现、复核与环境修正

- 修复后的同一组 Windows CLI 回归通过；在 070c71b 上重放 8 个用例产生 16 个预期断言失败、无运行错误，确认回归能捕获原问题。
- 复核补齐了时间戳备份子目录越界、shadowed 非布尔 Hooks alias、Windows linked worktree 的 Git exclude 绝对路径，以及 document profile 的第二处 assurance 引用。
- 安装器回归迁至 `starter-pack/tests/`，由 source self-check 运行，避免默认分发到真实项目后依赖源码目录布局。
- 默认 apply 保留仅作为历史 assurance 读取的 eval 目录链接；显式安装 assurance 时仍校验该写入路径。
- 首次 Windows 大回归的临时目录清理出现 WinError 145；后续针对性重跑正常。Windows base package-contract smoke、8 项针对性回归、2 项 linked-worktree 测试均通过；Hooks 增补非法 alias 后再次通过。
- 首次 Linux 快照缺历史提交，tar 覆盖了执行位，且 root 权限使拒绝访问探针失真。最终环境使用完整 Git bundle、保留 Git 文件模式、以 nobody 执行，并在独立临时目录放置经官方 SHA256 校验的 Node 22。
- 同步审计的说明文字曾误触静态禁写规则，已修正注释；安装后无 evals 的正常情况与读取失败现分别处理。
- 最后的 document profile 回归发现固定 `/tmp/markitdown-*` 文件会跨用户冲突并可能读取旧错误输出；已使用独立 mktemp 文件和退出清理，11 项新增回归与 full/root-state 定向重跑通过。原 169 项合同未因这一 profile 日志修改而重复。
- 最终结果与测试边界见 [验证与测量记录](../research/2026-09-09-workflow-audit-validation.md)；日常方案建议见 [论文对比](../research/2026-09-09-coding-workflow-paper-comparison.md)。
- HTTPS Git 推送持续被连接重置，改用 GitHub Git database API 上传相同 Git 对象；逐一核验 blob、tree、commit 与分支哈希。修复分支与 jins 均已建立远程跟踪，main 未变。
- GitHub [修复提交的 CI run](https://github.com/sendream/codex-workflow-starter/actions/runs/34318555620) 因账户付款或 spending limit 限制未启动任何步骤；这是远端验证限制，不能记为 CI PASS，也没有修改账户账单设置。

## 追加：正反例效果校验

用户要求用正反例检查效果，若有改善则交付报告。固定比较原版 `070c71b` 与已发布修复版 `3d2b79d`；只运行真实安装器、审计和分流 CLI。

- [complete] 正例：原版误报 85 项缺失并退出 1；修复版缺失和错误为 0，退出 0。普通审查保留 G00/G19，去掉额外 G16 与无关状态确认。
- [complete] 反例：移除 context-select.py 后，两版都退出 1；原版报告 86 项，修复版只报告实际缺失的 1 项。显式 role reviewer 两版均保留 G16。
- [complete] 每种状态三次结果一致；恢复后修复版退出 0；26 次观测均未改变文件，stdout 哈希和退出码已回查。临时目录已清理。
- [complete] 报告、复跑脚本与原始结果已生成；脚本语法、源码 Markdown 链接、根状态自检与 whitespace 检查通过，作为本次校验记录交付。

预先约定：候选版须满足完整安装通过、缺失文件拒绝、恢复通过、只读性和显式审查保留，才能判定本组功能更好。重复不扩大独立任务样本量；CLI 时间、Gate 数均不代表模型任务质量、用量或人工操作实测。

实际保留项：两版都有源码根登记的结构索引占位元数据提示；修复版完整/恢复状态为 warn、退出 0，并非零警告 pass。详见[正反例报告](../research/2026-09-09-workflow-positive-negative-report.md)。
