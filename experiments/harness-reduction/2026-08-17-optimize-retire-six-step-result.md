# Optimize / Retire Six-Step Result

Date: 2026-08-17  
Baseline: `da0a2da`  
Status: implemented on this branch

## Decision

Execute the locked six-step optimize/retire plan. Do not add a Validator, Runtime, or Requirement Stop field.

## What changed

1. Old D1 v1/v2, Minimal VERIFY, and Reviewer Shadow results are marked `historical / oracle-invalid`. Later docs no longer inherit those files as mechanism-negative evidence. D1 v3/v3.1 stay independent. Migration is still not authorized.
2. `validate-claim-evidence.py` and closeout now treat core Acceptance Evidence (`evidence` / `status`) as a PASS surface. FAIL / NOT-RUN / WAIVED do not upgrade. Pointer bind only.
3. high/release no longer auto-selects G16 or requires Isolated Reviewer assessment. Closeout runs reviewer-assessment only when a real reviewer signal exists. G00 remains.
4. case-34 and starter README no longer force Knowledge Promotion at closeout.
5. Workflow Trace left core `progress`. Closeout and the trace validator no longer treat a missing Trace as failure. Appendix remains for path debug.
6. `apply-starter-pack.sh` skips `.agents/evals/` and optional campaign/report scripts unless `--include-assurance`. Overlay required-file list no longer demands those assurance scripts.

## Verification

- Context selector and overlay modularization tests: pass.
- `validate-local-skills.py --strict-quality`: pass.
- `verify-workflow-smoke.sh --layer package-preflight`: pass.
- Deterministic behavior evals: pass.
- `--layer product-oracles` still fails on this host because `/usr/bin/python3` is 3.9 and lacks `tomllib` in the pre-existing hooks fixture.

## Follow-up (same day)

Installed-Base smoke now skips source-assurance files when `.agents/evals/` is absent, so default apply + package-preflight is self-consistent. Reviewer-governance / full progress / validator-map / case-35 no longer require high/release assessment. Cases 19/20/26 no longer require Knowledge Promotion at closeout.

Follow-up 2: README / case-35/47/52 G16 wording aligned; validator-map and tooling-safety mark eval/report commands as `--include-assurance` only; apply writes `.agents/install-contract` so deleting `.agents/evals/` cannot silently downgrade an assurance tree.

## Not claimed

No hosted-model token or business-ROI win. Three-file migration is not authorized.
