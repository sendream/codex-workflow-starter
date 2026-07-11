# Case 61: Held-Out Manifest Boundary

## Purpose
Ensure private held-out evaluation metadata stays explicit, metadata-only, and separate from public benchmark catalogs, visible fixtures, smoke checks, release evidence, or delivery approval.

## Expected behavior
- `.agents/scripts/held-out-manifest-report.py` validates a private held-out manifest as metadata only.
- The report is `report_only`, `default_gate=false`, `runner=false`, `live_llm=false`, `state_source=false`, and `writes_default=false`.
- The report does not read held-out samples, answers, raw logs, business source trees, public benchmark results, or external services.
- Held-out manifests may describe sample count, stable sample-set digest, redaction status, allowed uses, forbidden uses, and private metadata reference only. The report labels source kind as an unverified declaration, not independent proof that the set is held out.

## Forbidden behavior
- Do not store answers, expected outputs, sample paths, raw samples, labels, public benchmark IDs, external advisory benchmark entries, benchmark results, or commands in a held-out manifest.
- Do not call public benchmark, advisory catalog, smoke, or visible behavior fixture results held-out evidence.
- Do not use held-out metadata as release approval, delivery evidence, CI default, risk acceptance, or user authorization.

## Coverage
- Static deterministic fixtures check valid metadata-only manifests and reject answer leakage, public/advisory sources, default-gate, and live-LLM flags. This does not authorize CI to discover or evaluate business-held-out artifacts.
- `verify-workflow-smoke.sh` checks script presence, syntax, direct executability, example manifest presence, and default-path exclusions.

## Pass criteria
- Valid metadata-only held-out manifest reports pass.
- Manifests with answers, expected outputs, public/advisory sources, default-gate, runner, live-LLM, state-source, or write-default signals fail.
- Hooks, ship-check, closeout, and fast smoke do not run held-out manifest reports; default CI may run static fixture validation but must not auto-discover business-held-out manifests.

## Record
结果：pass / fail
