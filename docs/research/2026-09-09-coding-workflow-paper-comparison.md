# 日常编程工作流：效果、速度、成本与易用性对比

研究日期：2026-09-09。对象：`sendream/codex-workflow-starter` 的日常工作流；仓库设计基线为 `070c71b`。本文是研究记录，不是运行时规则、模型排行榜或发布授权。

**建议继续以修复后的 base、单个主执行 agent、按需读取上下文作为日常默认；需要会话提示和窄命令保护时增加 assist，需要其额外保护时再用 full。** 论文支持评估精简且相关的指导、确定性验证和有边界的协作，但没有直接测试本仓库，不能据此声称本仓库效果最好或已经降低模型账单。较重的自动多代理编排适合另做实验，当前证据不足以支持全面替换。这是下述论文与仓库实现相结合的工程判断。

## 比较对象

当前方案本来就包含轻重分流：base 是默认安装合同；assist 是 full overlay 的一个 hook preset；full 增加 hook 能力。`context-select.py` 只报告读取建议，不执行任务、不裁剪代码、不启动 reviewer；规则要求小任务使用 fast path，复杂任务按触发条件读取材料，Policy-Auto Reviewer 默认启动数为零。因此，**安装 full 不等于启用多代理，context-select 也不等于论文里的神经上下文压缩器**。依据：[安装与 profile 说明](../../starter-pack/README.md)、[项目规则模板](../../starter-pack/project/AGENTS.md)、[上下文模块](../../starter-pack/project/.agents/references/workflow/context-memory.md)。

| 方案 | 适用工作 | 效果判断 | 速度、费用与易用性判断 |
|---|---|---|---|
| 单 agent + 最少的项目必要说明 | 定位清楚、影响小的修改 | 应保留为对照组；指导太少也可能遗漏项目约束 | 接入组件较少；是否更省仍取决于探索和返工。属工程推断 |
| 修复后的 base + 按需规则、验证 | 大多数连续开发和日常修复 | **推荐默认**；兼顾项目约束和任务分流，真实模型效果尚待配对验证 | 复用现有工具，维护路径明确；本地 CLI 数据见下文，不能替代模型时延与费用 |
| base + assist / full hooks | 确实需要相应保护或提示的项目 | 衡量是否减少特定错误；不能从 hook 数量推出解决率 | 增加 hook 配置与兼容性维护；选择需依据具体能力，而不是名称里的“full” |
| 主 agent + 按需独立探索/检查 | 可独立读取、边界清楚且输出很大的子任务 | 可以作为下一步受控比较；由主执行者核对证据并整合 | 可能减少主上下文污染或等待，也会增加协调和重复读取；尚未在本仓库实测 |
| 持续多角色、自动编排/反复评审 | 依赖关系可拆解且额外质量收益明确的任务 | 不作为日常默认；收益随任务、模型、协调方式变化 | 配置、状态、消息与失败恢复更复杂；没有可靠的通用“更快、更便宜”结论 |

最后两行的方向性判断参考 [Scaling Agent Systems 的实验与局限](https://arxiv.org/html/2512.08296v3#S4)、[作者实现](https://github.com/ybkim95/agent-scaling/)，不是本仓库已测出的优势或劣势。“易用性”是对安装和维护组件的分析；下面的研究没有直接测量本用户的上手时间或满意度。

## 七篇核心原始研究

各行只解释该论文自己的设置。不同论文的模型、题集、预算、缓存和验证方式不同，**不能把下列解决率或美元数字横向排列成胜负榜**。版本日期来自已打开的 arXiv submission history；指标来自所链接版本的正文表格。美元均为论文时期的口径，不是当前报价，也不包含本地维护的人力成本。

| 论文与核实版本 | 实验对象 | 效果 | 速度与成本 | 对本项目的含义与限制 |
|---|---|---|---|---|
| **Don't Blame the Large Language Model: How Agent Harness Evolution Shapes Coding Agent Quality**；首稿 2026-07-04，v2 2026-07-20。[版本](https://arxiv.org/abs/2607.03691v2) | 固定 Qwen3-Next-80B-A3B-Instruct，比较 Qwen Code 的 35 个版本；50 道 SWE-bench Verified 题，各重复两次。[方法 §3、§5](https://arxiv.org/html/2607.03691v2#S3) | 解决率在 23%–39% 间波动，没有显著随版本改进的趋势。[§5.3](https://arxiv.org/html/2607.03691v2#S5.SS3) | 初期一组版本约 391K tokens/题，后期约 668K，增加逾 70%；这不是墙钟时间或美元上涨幅度。[§5.3](https://arxiv.org/html/2607.03691v2#S5.SS3) | 优先固定 runtime 与 workflow 版本、保留回归样例。它研究一个 harness/模型组合，不能推成所有升级都会变差。作者提供[复现材料](https://zenodo.org/records/21460477) |
| **Evaluating AGENTS.md: Are Repository-Level Context Files Helpful for Coding Agents?**；首稿 2026-02-12，v2 2026-06-23。[版本](https://arxiv.org/abs/2602.11988v2) | SWE-bench Lite 与含开发者上下文文件的 CTXbench；多个模型/harness，比较无文件、自动生成文件、开发者文件。[§4.1](https://arxiv.org/html/2602.11988v2#S4.SS1) | v2 的结论是总体没有显著改善成功率；不能沿用旧摘要将其说成必然降低成功率。[§4.2](https://arxiv.org/html/2602.11988v2#S4.SS2) | 自动生成上下文的平均推理费用在两个题集分别增加 20%、23%；这些是该自动生成条件的结果，不应说成人工文件一律增加同样比例。[表 2、§4.2](https://arxiv.org/html/2602.11988v2#S4.SS2) | 保留非标准项目约束，避免无条件复述仓库概览；作者未发现简单的“越短越好”关系。结果不能覆盖权限边界、风格一致性等所有价值。[§4.4、§5](https://arxiv.org/html/2602.11988v2#S4.SS4) |
| **SkillsBench: Benchmarking How Well Agent Skills Work Across Diverse Tasks**；首稿 2026-02-13，v4 2026-06-14。[版本](https://arxiv.org/abs/2602.12670v4) | 87 项任务、18 组模型/harness，配对比较无 Skills 与人工整理的 Skills。[表 2](https://arxiv.org/html/2602.12670v4#S5) | 整体平均通过率 33.9%→50.5%（+16.6 个百分点）；软件工程子集 37.6%→49.2%，不是把全领域提升直接套到代码任务。[表 2、表 3](https://arxiv.org/html/2602.12670v4#S5) | 汇总 agent 时间大致不变；各配置的 token 和美元变化方向不同，费用字段也非全部可得。[附录 L](https://arxiv.org/html/2602.12670v4#A12) | 有针对性的可复用指导可能有用；不等于所有任务加载所有 Skills。它是专业任务 benchmark，不是本仓库模板的验证。[作者仓库](https://github.com/benchflow-ai/skillsbench) |
| **SWE-Pruner: Self-Adaptive Context Pruning for Coding Agents**；首稿 2026-01-23，v4 2026-05-07。[版本](https://arxiv.org/abs/2601.16746v4) | Mini SWE Agent + Sonnet 4.5，在 SWE-bench Verified 上加入按任务选行的神经 skimmer。[§5.1](https://arxiv.org/html/2601.16746v4#S5.SS1) | 同配置解决率 70.6%→72.0%，差值为 1.4 个百分点；不能由此认定小幅提升已经统计显著。[表 1](https://arxiv.org/html/2601.16746v4#S5.SS1) | 平均回合 51.0→41.7；tokens 0.911M→0.701M；论文 API cost $0.504→$0.369/题。回合减少不是实际总耗时减少的测量。[表 1](https://arxiv.org/html/2601.16746v4#S5.SS1) | 支持研究“只带入相关代码”；其模型下载、服务和 agent 集成增加维护，本次不引入。[作者安装说明](https://github.com/Ayanami1314/swe-pruner)。当前 report-only selector 没有实现这一技术 |
| **Towards a Science of Scaling Agent Systems**；首稿 2025-12-09，v3 2026-04-08。[版本](https://arxiv.org/abs/2512.08296v3) | 固定工具及推理预算，跨单 agent 与多种协作结构；v3 增加 coding 题集，但 SWE-bench Verified 仅抽取 20 题。[方法与附录 E/F](https://arxiv.org/html/2512.08296v3#A5) | Sonnet 4.5 的 SWE-bench 子集：单 agent 75%，中心协调 70%，独立多 agent 55%；95% 区间分别为 [55,95]、[50,90]、[35,75]，重叠明显。[表 16](https://arxiv.org/html/2512.08296v3#A6) | 协调增加消息/回合；研究控制推理预算，不能把其协调 overhead 百分比换算成本项目的账单或加速比。[§4.4、§5](https://arxiv.org/html/2512.08296v3#S4.SS4) | 只在任务可拆分且收益可验证时增加协作。coding 子样本太小，不支持宣告多 agent 普遍输；非 coding 的大幅收益也不能移植到修 bug |
| **On the Impact of AGENTS.md Files on the Efficiency of AI Coding Agents**；首稿 2026-01-28，v2 2026-03-30。[版本](https://arxiv.org/abs/2601.20404v2) | Codex + gpt-5.2-codex，在 10 个仓库、124 个小范围 PR 任务中比较有/无项目文件。[§3](https://arxiv.org/html/2601.20404v2#S3) | 仅抽样人工检查输出是否合理；没有完整的正确性评估，不能说成功率不降已经证实。[§3.1.8](https://arxiv.org/html/2601.20404v2#S3.SS1.SSS8) | 中位时间 98.57→70.34 秒（下降 28.64%），输出 tokens 中位数下降 16.58%；总 tokens 中位数反而略增 1.29%，不能当作总费用降幅。[表 1](https://arxiv.org/html/2601.20404v2#S4) | 反驳“上下文文件必然有害”。与上面的 AGENTS.md 研究在任务筛选、模型和正确性度量上不同，应保留实用说明并实际评估 |
| **Agentless: Demystifying LLM-based Software Engineering Agents**；首稿 2024-07-01，v2 2024-10-29，保留作早期简洁流程基线。[版本](https://arxiv.org/abs/2407.01489v2) | GPT-4o，按定位→修复→补丁验证的固定流程；SWE-bench Lite。[§3、表 1](https://arxiv.org/html/2407.01489v2#S3) | 96/300 题，32.0% 解决率。[表 1](https://arxiv.org/html/2407.01489v2#S4) | 约 $0.70/题、78,166 tokens/题；未提供可直接搬到当前机器的端到端时延。[表 1](https://arxiv.org/html/2407.01489v2#S4) | 说明固定、可解释流程值得作为对照；它仍有候选生成、检索与验证，不是没有流程。其旧模型成绩不能与本表的新模型比胜负。[作者仓库](https://github.com/OpenAutoCoder/Agentless) |

## 最新检索与取舍

检索截止到研究日，包含 2026 年 8–9 月的候选；这是针对当前决策的定向研究，不是声称覆盖全部文献。优先纳入能回到原文、报告受控或配对实验的研究，并逐一检查修订与撤稿状态。

- **FastContext 不纳入性能证据。** 首稿 2026-06-12，2026-06-30 的 v4 已撤稿；作者说明涉及产品 IP，需要重新审批。搜索摘要仍能看到性能宣传，不能当作当前有效结果。这里不把撤稿解释为已经证伪。[arXiv 撤稿记录](https://arxiv.org/abs/2606.14066v4)
- **更新日期不等于更强实证。** 2026-08-29 修订的 *Self-Evolving Coding Agents* 是综述；2026-09-04 的 *Software Engineering in the Agent Era* 明确将其框架列为待实证的理论工作。二者不用于效果、时延或费用排名。[综述 v3](https://arxiv.org/abs/2608.03392v3)、[理论论文 v1](https://arxiv.org/abs/2609.04630v1)
- **以新版正文为准。** SkillsBench 的题集与汇总数字、Scaling 的样本与结论、AGENTS.md 的结论措辞均有修订。本表没有混用它们早期搜索摘要与后期正文。[SkillsBench 版本记录](https://arxiv.org/abs/2602.12670)、[Scaling 版本记录](https://arxiv.org/abs/2512.08296)、[AGENTS.md 版本记录](https://arxiv.org/abs/2602.11988)

## 落到当前工作流的选择

**效果：** 尚无“删掉全部规则”或“自动加满角色”能普遍提高编程正确率的证据。采用 base 的 fast/complex 分流，保留必要约束、验收入口和失败证据，再按具体任务补充指导。Skills 和 AGENTS.md 并不是同一种处理条件；一个有收益不能抵消另一个实验的结果。[SkillsBench](https://arxiv.org/html/2602.12670v4#S5)、[AGENTS.md 评估](https://arxiv.org/html/2602.11988v2#S4)

**速度与成本：** 优先减少无关读取、重复执行和已知失败路径；保持 focused 验证。学习型压缩器、更多 agent 或更大模型都应单独算增量费用。论文中的 API 成本不包含所有部署成本，token 数也不能忽略缓存折扣直接折算美元。[SWE-Pruner](https://arxiv.org/html/2601.16746v4#S5.SS1)、[SkillsBench 成本口径](https://arxiv.org/html/2602.12670v4#A12)

**易用性：** 对这个已有 starter 的用户，先修现有命令和分流、按能力选择 assist/full，预计比换成另一整套执行器更省接入与维护工作。这是基于组件数量和现有接入路径的工程推断，尚无用户实验或上手耗时数据。运行器、规则、hook 配置都应记录版本，不能仅记录模型名。[本仓接入说明](../../starter-pack/README.md)、[Harness Evolution](https://arxiv.org/html/2607.03691v2#S5)

## 本次本地证据的衔接

修复前后的本地 CLI 计时、selector 输出与安装体积由同一修复任务单独测量，入口如下：

- [测量说明与验证记录](2026-09-09-workflow-audit-validation.md)
- [原始测量 JSON](2026-09-09-workflow-audit-measurements.json)
- [可复跑的测量脚本](measure-workflow-audit.py)

本地测量已完成：普通 README 审查的建议 Gate 从 3 个降为 2 个，去掉误选 Role Reviewer；无关任务状态确认从 1 个降为 0 个。CLI 中位数约 73 ms，读取 Token 估算不变，因此没有实测证据支持“更快”或“模型账单更低”。具体方法、样本和安装体积以链接中的实际结果为准。该测量不能回答模型补丁正确率、端到端任务耗时或实际 API 费用。本次没有运行 Screen40 或模型调用实验，没有把论文成绩冒充本仓库实测。

## 后续公平 A/B 设计（建议，尚未执行）

先比较**最小项目必要说明 A**与**修复后的 base B**；随后保持 B 的规则和模型不变，分别测试增加 assist/full、或增加按需只读协作的独立效应。不要一次同时更换模型、runtime、规则、hook 和代理数量。

1. 冻结模型快照、reasoning 参数、runtime、Git 基线、依赖、测试环境和预算。为每个条件使用独立干净 checkout 与新会话；统一对待缓存并交错随机运行顺序。全局注入的 Skills、MCP 和规则必须相同或被明确记录。
2. 从真实日常任务分层取样：定位明确的小修复、需探索的 bug、跨文件改动、带项目约束的工作。建议先用 20 个任务、每条件每题 3 次作探索性试验；样本是否足以宣布胜负，应由任务间方差和置信区间决定，而不是直接把这个建议数当作充分性保证。
3. 以隐藏的行为验证、已有回归检查和独立人工补丁审阅判断完成；同时记录约束违反、遗漏、失败与超时。所有条件使用相同验收标准和失败计分，不能只统计成功或完成得快的运行。
4. 同时记录任务墙钟时间的中位数/尾部、首个可审补丁时间、人工介入次数、工具等待、全部 agent 的输入/输出/缓存 tokens、实际 API 费用和环境成本。费用按实际 provider 口径计，先确认 cached input 是否已包含于 input，避免重复相加。另记录首次安装时间、升级修复时间与配置步骤，补上“方便”的直接数据。
5. 以任务为配对单位汇总多次运行，给出成功率差、耗时/成本差及 bootstrap 区间；同时报告按任务类别分组的结果和每个成功交付的总成本。预先声明质量底线和资源预算；样本不足时报告不确定，不据点估计自动替换默认方案。

这一实验设计受 [AGENTS.md 配对研究](https://arxiv.org/html/2601.20404v2#S3)、[SkillsBench 配对验证与成本记录](https://arxiv.org/html/2602.12670v4#S4)、[固定模型比较 harness 的研究](https://arxiv.org/html/2607.03691v2#S5)启发；任务数、条件划分和交付指标是本研究提出的设计，不是上述论文已经对本仓库验证过的参数。
