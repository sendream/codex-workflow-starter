# C02 Smoke Split Result

Date: 2026-08-17  
Status: implemented on this branch; assurance-ownership split only  
Architecture: `docs/2026-08-17-minimal-ledger-architecture.md`  
Baseline: `d9b887d`

## Decision

Split `verify-workflow-smoke.sh` so package installability and product-string
oracles can fail independently.

`--layer package-contract` remains the default aggregate. Existing self-check
and CI keep that entry. New selectable slices:

| Layer | Owns | Does not own |
|---|---|---|
| `package-preflight` | required files, forbidden root-state absences, syntax, JSON, executable bits, thin-root size | product wording, template field contracts, helper fixtures |
| `product-oracles` | `require_contains` / `require_not_contains` product contracts and bounded helper fixtures | installed-file inventory |

Later M14 / M16 / M09 retirements edit `product-oracles`. They must not be
blocked by a mixed “package is broken” failure.

## What changed

- `verify-workflow-smoke.sh` accepts `--layer package-preflight` and
  `--layer product-oracles`.
- Default `--layer package-contract` still runs both, in that order.
- Frozen `require_*` inventory order and digests are unchanged.
- Coverage map and validator map document the two slices.
- Modularization eval asserts the function split and rejects an unknown layer.

## Not claimed

No hosted-model token, latency, or business-quality saving.  
File-size change is not a token win.  
Does not authorize three-file migration. The 2026-08-15 Minimal VERIFY and
reviewer-shadow results are historical / oracle-invalid and are not cited
here. Alignment-shadow remains inconclusive. D1 v3/v3.1 stay independent.

## Verification

- `bash -n` on the rewritten smoke: pass.
- `require_*` line-order / SHA-256 inventory: identical to `d9b887d`.
- `--layer package-preflight`: pass on this host.
- `--layer not-a-layer`: exit 2.
- Focused modularization test
  `test_base_smoke_splits_package_preflight_from_product_oracles`: pass.

`--layer product-oracles` (and therefore the default aggregate) still executes
the pre-existing hooks-runtime fixture. On this host `/usr/bin/python3` is
3.9.6 and lacks `tomllib`; that fixture fails for that environment reason. The
split did not introduce the fixture. C02 does not treat a Python 3.11 stdlib
gap as a smoke-split defect.

## Next

M14 closeout orchestrator tax, then M16 promotion-table ceremony, then a
mechanical M09 claim bound.
