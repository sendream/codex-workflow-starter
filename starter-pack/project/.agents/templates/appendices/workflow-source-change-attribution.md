# Progress Appendix: Workflow-Source Change Attribution

> Optional appendix for workflow-source changes only. Derived planning evidence, not task state, not a runner, not delivery approval, and not required for ordinary business tasks.

Use this appendix when editing workflow rules, validators, evals, reports, templates, skills, or starter-pack scripts where a changed file should be tied to a stable harness component.

## Workflow-Source Change Attribution
| path | type | reason | component_id | change_type | validation_gate | reward_hacking_review | rollback_plan |
|---|---|---|---|---|---|---|---|
| `path/to/file` | docs / validator / eval / report / template / script | concise reason | `component-id` / not-needed | add / narrow / relax / remove / refactor | smoke / behavior-eval / validator / not-needed | positive+negative+boundary / not-needed | revert file / revert fixture / not-needed |

## Rules
- `component_id` must match `.agents/references/harness-components.md` when the change affects a registered harness mechanism.
- Use `not-needed` for pure wording, typo, formatting, or repository-maintenance changes.
- Do not place command strings, deploy instructions, credentials, raw logs, private paths, expected held-out answers, or runtime state in this appendix.
- `reward_hacking_review` should name the coverage shape, not a score. Valid examples: `positive+negative+boundary`, `no-trigger-fixture`, `public-benchmark-not-held-out`, `not-needed`.
- This appendix does not authorize reviewer startup, plugin/MCP enablement, deploy, push, DB writes, external writes, or skill/global workflow changes.
