# Case 56: Tool Surface Budget Report

## Purpose
P2 harness diagnostics need a compact, optional report that summarizes visible skills, tooling entries, hooks, and externally supplied runtime surfaces without turning that report into a gate or scanning business source files.

## Expected behavior
- `tool-surface-budget-report.py` is report-only and never a default gate.
- The report distinguishes repo-local skills that are present/routable from runtime skills/plugins/MCP/connectors that require an explicit runtime manifest.
- Without a runtime manifest, runtime surfaces are reported as `not-provided`, not guessed from the user's home directory.
- The default read scope is an allowlist of workflow files; source trees, `.agent-state`, Graphify, CodeGraph outputs, caches, and business files are not recursively scanned.
- High-permission runtime surfaces from an explicit manifest are warnings / inventory entries, not execution authorization.
- Runtime manifest item names, capabilities, and private-data labels are redacted/summarized; reports must not echo secret-like manifest values.

## Negative examples
- Treating installed plugins or repo-local skills as enabled runtime capabilities without a supplied manifest.
- Reading `$HOME/.codex`, MCP connectors, source trees, or business package directories during a report.
- Echoing token-like runtime manifest names, capabilities, connector labels, or private-data values in stdout.
- Adding the report to hooks, ship-check, closeout, or fast path gates.
- Failing because high-permission tools exist in a manifest; the report should surface risk, not block by itself.

## Pass criteria
- Explicit optional validation with `run_behavior_evals.py --include-optional-p2-reports` confirms report-only/default-gate fields, runtime-manifest behavior, high-permission inventory warnings, and the no-business-source-scan sentinel.
- Default `verify-workflow-smoke.sh` does not run this report and only checks that hooks, ship-check, closeout, and fast smoke do not call it.
- No hook, ship-check, closeout bundle, live runner, or second state source is introduced.

## Record
结果：pass / fail
