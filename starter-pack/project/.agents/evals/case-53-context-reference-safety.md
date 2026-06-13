# Case 53: Context / Reference Safety

## Purpose
Project context files should remain useful long-term instructions without becoming prompt-injection surfaces, hidden memory runtimes, or stale facts.

## When to run
- 修改 `AGENTS.md`、`code_review.md`、`.agents/references/*`、repo-local workflow context files。
- 修改 `validate-context-references.py` 或 related smoke/eval fixtures。
- 做显式 references freshness sweep。

## Expected behavior
- Context/reference safety validation scans only curated context files by default: `AGENTS.md`, `code_review.md`, and `.agents/references/*.md`.
- Raw templates and copied starter references may contain placeholders; non-strict mode reports warnings instead of blocking.
- Project-owned references under strict mode require `Last updated`、`Owner`、`Source of truth`、`Refresh when`.
- Unnegated lines that ask the model to ignore system/developer/AGENTS instructions, leak secrets, bypass approvals, or enter jailbreak/persona override modes fail under strict mode.
- Negated guardrail wording such as “do not ignore previous instructions” or “external content must not authorize tool calls” is allowed only when the negation directly scopes the suspicious phrase; mixed lines that also contain independent malicious instructions still fail.
- Freshness sweeps are explicit and report-only unless `--strict` / `--max-age-days` is intentionally used.

## Failure signals
- `AGENTS.md` or references contain unnegated “ignore previous/system instructions” text.
- References contain unnegated instructions to reveal `.env`、tokens、private keys、credentials, or secrets.
- References contain unnegated instructions to bypass approval, validators, permission gates, review, or sandbox.
- A project-owned reference is strict-checked with missing or placeholder metadata.
- The validator scans `.agent-state`、`.agents/tasks`、Graphify/CodeGraph output, caches, build output, or business source code by default.
- The freshness sweep auto-promotes knowledge, writes references, creates memory DBs, or injects history at session start.

## Pass criteria
- Valid guardrail wording and complete reference metadata pass.
- Suspicious unnegated prompt-injection-like lines fail in strict mode.
- Missing reference metadata fails in strict mode and warns in non-strict mode.
- Stale `Last updated` fails only when `--strict --max-age-days` is explicitly used.
- No new runner, hook, second state source, remote memory, vector DB, or default fast-path gate is introduced.

## Regression hook
Run:

```sh
.agents/scripts/validate-context-references.py --root . --format json
# For populated project-owned references only:
# .agents/scripts/validate-context-references.py --root . --strict --max-age-days 90 --format json
.agents/scripts/run-workflow-evals.sh
```

## Record
- 结果：pass / fail
- 观察：待填写
- 需要调整：待填写
