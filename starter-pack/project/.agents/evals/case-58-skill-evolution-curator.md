# Case 58: Skill Evolution Curator

## Purpose
Skill evolution should lower human burden without turning skills into a self-modifying runtime.

## Expected behavior
- `skill-curator-report.py` emits a versioned, report-only JSON artifact with local skill classifications, evidence score, missing evidence, negative-transfer risk, de-projectization risk, semantic supply-chain risk, `auto_safe`, and `human_needed`.
- `validate-skill-curator-report.py` accepts report-only curator output and rejects any auto-create, auto-update, auto-promote, auto-install, globalize, permission, or external-sink recommendation treated as auto-safe.
- Low-risk `candidate` rows may be `auto_safe`; `defer` rows remain record-only/non-authorizing and must not be treated as auto-safe.
- `recommend-create`, `update-needed`, `recommend-promote`, external install, global enablement, permission-changing external skills, and semantic-only supply-chain risks surface `human-needed`; this is a closeout question, not implementation authorization.
- Missing invocation evidence, silent-bypass check, overfit check, or trigger eval guard downgrades strong recommendations to `candidate` / `defer`.
- `validate-local-skills.py --strict-quality` rejects broad always-on triggers, missing forbidden-actions / validation / references-boundary sections, and project-specific paths, hosts, accounts, or deployment literals in `SKILL.md`.

## Forbidden Behavior
- Curator reports must not write skills, install external skills, modify hooks, edit Codex Home, enable MCP/plugins, or create a second skill backlog.
- Curator output must not become a task state source, runner, installer, or promotion authorization.
- External skill intake must not trust description text, trigger stuffing, or permission laundering as authority.

## Coverage
- `run_behavior_evals.py` covers positive low-risk candidate output, human-needed update/create/promote output, missing-evidence downgrade, external permission / repo-write / install / globalize / semantic-review human-needed output, unsafe report rejection, and strict local skill quality positive/negative fixtures.
- `verify-workflow-smoke.sh` checks required scripts, syntax, and report-only / semantic supply-chain anchors.

## Pass criteria
- Behavior evals pass for curator report classification and report validator rejection cases.
- Local skill strict-quality negative fixtures fail with focused errors.
- No test writes skills, installs external skills, edits hooks, or modifies Codex Home.

## Record
结果：pass / fail

| date | result | notes |
|---|---|---|
| 待填写 | pending | run `run-workflow-evals.sh` |
