# Harness 现代化单控制项预注册

这四份 JSON 是 workflow-source 层的候选定义，不是已经执行的真实业务实验结果。它们将每个候选限制到一组有界源码文件，并绑定 2026-07-22 之前的基线 commit、固定 route、最低四次配对重复、grader、模型/环境摘要和停损规则。

运行以下命令只复核 preregistration 的文件选择和摘要，不执行候选，也不访问业务项目：

```bash
python3 experiments/workflow-cost/verify-modernization-controls.py --format json
```

真实 measurement result 必须把对应 JSON 的相对路径与 SHA-256 写入 `experiment_contract`，再由 `workflow-value-report.py --measurement-result` 验证。缺少真实模型 usage、wall-time 或质量 telemetry 时，结论只能是 `inconclusive`。
