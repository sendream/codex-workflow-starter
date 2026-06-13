# Findings

## Active Task
- Active task id: `20260613-workflow-bloat-reduction`

## Context
- Source: user requested multi-agent deep audit of the complete workflow for bloat, conflicts, duplicates, negative ROI, and then high-quality fixes.
- Boundary: workflow source repo only; no business project sync, no commit/push, no global Codex Home modification.
- Decision: make a convergence patch, not a new framework or runner.

## Multi-Agent Findings
| id | reviewer perspective | finding | severity | disposition | notes |
|---|---|---|---|---|---|
| BR-F1 | gate authority | Trigger conditions are repeated across `AGENTS.md`, workflow-details, skills, ship-check, and code_review, risking drift. | S1 | accepted | Added Gate Registry / Top-Level Routing and usage-boundary statements; core skills now defer triggers to `AGENTS.md`. |
| BR-F2 | smoke/eval cost | full profile Stop hook could run complete base smoke when dirty, making routine Stop too heavy. | S1 | accepted | Added `verify-workflow-smoke-fast.sh`; full Stop hook now prefers fast smoke while full smoke remains explicit and validates real Stop dispatch. |
| BR-F3 | templates | `progress.md` is the largest bloat source; release/reviewer/structural-index/waiver addenda would be cleaner. | S2 | partially accepted / deferred | Did not perform parser/template addenda refactor this turn; recorded as future structural work. |
| BR-F4 | dynamic agent / CodeGraph boundary | Wording like “default 1 reviewer” and “preferred must start” could make assessment look like default spawn; Structural Index decision could be misread as action authorization. | S1 | accepted | Default reviewer count is now 0; Capability Fact Rule is enforced in docs/validator/eval; Structural Index decision does not authorize query/refresh/index/watch. |
| BR-F5 | global skill boundary | Superpowers capability wording can be misread as authorizing worktree/parallel agent/write workflows. | S2 | accepted | Added global boundary that skill/plugin capabilities are candidates, not write/deploy/push authorization. |
| BR-F6 | follow-up reviewer validator audit | Capability Fact Rule was documented but validator/eval fixtures still used old `Start required=yes` semantics for pre-start blocked paths. | S1 | accepted | Updated reviewer validator and behavior fixture to require `Start required=no` for pre-start capability failures. |
| BR-F7 | follow-up evidence audit | `BR-A1` evidence was mapped to the wrong scenario and Reboot Facts contradicted closeout status. | S1 | accepted | Added `BR-S0`, remapped `BR-A1`, and updated Reboot Facts. |
| BR-F8 | reviewer edge audit | `explicit-denied` was accepted as a valid Start result but was not enforced; `budget-exceeded` was incorrectly treated as pre-start non-start. | S1 | accepted | `explicit-denied` now requires revoked user-denial evidence and `Start required=no`; `budget-exceeded` is post-start incomplete and requires `Start required=yes`; behavior eval covers both directions. |
| BR-F9 | full hook audit | Stop hook stale locks could permanently skip smoke, dirty checker missed same-second asset changes, and smoke failure JSON depended on `python3`. | S1 | accepted | Added stale lock breaker, `find -newer` dirty detection, no-python JSON fallback, and full smoke fixtures. |

## Decisions
| decision_id | decision | reason |
|---|---|---|
| BR-D1 | Add Gate Registry / Top-Level Routing rather than immediately splitting all files. | Fastest way to stop trigger drift without large-file churn. |
| BR-D2 | Add fast smoke while preserving full smoke/eval. | Reduces Stop hook process tax without weakening explicit validation. |
| BR-D3 | Default role reviewer count remains 0. | Prevents “high/release assessment” from becoming automatic multi-agent fan-out. |
| BR-D4 | Defer physical `progress.md` addenda split. | It needs validator/parser coordination and is better as a focused follow-up. |
| BR-D5 | Keep CodeGraph/Graphify explicit. | Structural index is valuable, but default refresh/index/watch would create token and artifact cost. |
| BR-D6 | Treat `budget-exceeded` as post-start incomplete. | The wording means a reviewer actually started and exhausted budget; pre-start budget/policy gaps should use runtime-policy/explicit-delegation style non-start results. |
| BR-D7 | Keep stale-lock repair inside full profile hooks only. | The issue is full profile Stop hook runtime reliability; base/global rules do not need wider changes. |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|---|
| `starter-pack/project/AGENTS.md` | promote | updates | updated | BR-F1/BR-F4 | high | gate routing changes | Gate Registry / Top-Level Routing becomes the conflict-collapsing entry point. |
| `workflow-details.md` | promote | updates | updated | BR-F1/BR-F4 | high | workflow detail routing changes | Routing Notes and Capability Fact Rule reduce drift. |
| `validator-map.md` | promote | updates | updated | BR-F2 | high | validator/smoke routing changes | Run Profile Map clarifies fast/full/eval use. |
| `verify-workflow-smoke-fast.sh` | promote | new | added | BR-F2 | medium | hook/smoke behavior changes | Lightweight Stop hook smoke. |
| `code_review.md` | promote | updates | updated | BR-F4 | high | reviewer policy changes | Reviewer startup requires capability facts. |
| `validate-reviewer-assessment.py` | promote | updates | updated | BR-F6/BR-F8 | high | reviewer policy changes | Pre-start capability failures require Start required=no; `explicit-denied` / `budget-exceeded` edge semantics are fixed. |
| `hook-dispatch.sh` | promote | updates | updated | BR-F9 | high | full profile hook changes | Stop hook stale locks no longer permanently skip smoke; smoke failure remains visible without python3. |
| `check-workflow-dirty.sh` | promote | updates | updated | BR-F9 | high | full profile hook changes | Dirty detection uses file precision instead of second-level epoch comparison. |
| `progress-addenda split` | defer | new | not implemented | BR-F3 | medium | after validator parser design | Useful but larger refactor. |

## Reboot Facts
- Active task is `20260613-workflow-bloat-reduction`.
- Initial and follow-up multi-agent reports were read and closed.
- Implemented convergence patch plus S1/S2 follow-up fixes, not full structural template refactor.
- Final validation was rerun after the latest reviewer/smoke/three-file fixes and passed.
