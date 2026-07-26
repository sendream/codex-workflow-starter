from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TEST_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "runner"))
sys.path.insert(0, str(TEST_ROOT))

from calibration.claims import (  # noqa: E402
    CLAIM_TYPES,
    ClaimContractError,
    _build_attestation_historical_v1 as build_historical_attestation,
    _evaluate_claim_historical_v1 as evaluate_historical_claim,
    _verify_attestation_historical_v1 as verify_historical_attestation,
    build_attestation,
    evaluate_claim,
    verify_attestation,
)
from calibration.contract_io import (  # noqa: E402
    canonical_bytes,
    digest_file,
    digest_value,
    write_once_json,
)
from calibration.revocation import GenerationRevoked  # noqa: E402
from calibration.schema_validation import require_schema  # noqa: E402
from helpers import ARMS, DIGESTS, LATER, NOW  # noqa: E402


class ClaimFixture:
    def __init__(self, root: Path) -> None:
        self.root = root
        evidence_path = root / "artifacts" / "gate.json"
        evidence_path.parent.mkdir(parents=True, exist_ok=True)
        evidence_path.write_text('{"gate":"pass"}\n', encoding="utf-8")
        self.profile_digest = DIGESTS["three"]
        self.policy = {
            "claim_level": "M0",
            "verifier_identity": "calibration-kernel",
            "allowed_claim_types": sorted(CLAIM_TYPES),
            "claim_rules": {
                claim_type: {
                    "argument_rule_id": "step_exists",
                    "required_evidence_profile_digest": self.profile_digest,
                    "expression": {
                        "predicate_id": "step_exists",
                        "selector": {"step_role": "verify"},
                    },
                }
                for claim_type in sorted(CLAIM_TYPES)
            },
            "forbidden_statement_terms": [
                "M2 qualification",
                "adoption",
                "promotion",
                "authorization",
                "production certified",
            ],
        }
        self.policy["policy_digest"] = digest_value(self.policy)
        self.evidence = {
            "profile_result": {
                "profile_result_id": "profile-result-1",
                "episode_id": "episode-1",
                "required_evidence_profile_digest": self.profile_digest,
                "coverage_result_digest": DIGESTS["five"],
                "attribution_eligibility": "eligible",
                "eligibility_reasons": [],
            },
            "predicate_context": {
                "steps": [
                    {
                        "step_id": "verify-1",
                        "trace_id": "trace-1",
                        "span_id": "span-1",
                        "parent_span_id": None,
                        "actor_id": "runner",
                        "actor_role": "runner",
                        "step_role": "verify",
                        "tool_or_component_ref": "grader",
                        "execution_status": "success",
                        "state_effect": "read_only",
                        "actor_local_sequence": 1,
                        "serialization_index": 1,
                    }
                ],
                "links": [],
            },
            "artifact_root": root,
            "evidence_ref_digests": {
                "artifacts/gate.json": digest_file(evidence_path),
            },
            "resolved_defeaters": [],
            "verified_at": NOW,
            "source_retention_until": LATER,
        }

    def claim(self, claim_type: str = "instrument_integrity") -> dict[str, object]:
        return {
            "claim_id": f"claim-{claim_type}",
            "claim_type": claim_type,
            "subject_digest": DIGESTS["one"],
            "claim_statement": f"Local M0 evidence supports {claim_type}.",
            "evidence_refs": ["artifacts/gate.json"],
            "argument_rule_id": "step_exists",
            "required_evidence_profile_digest": self.profile_digest,
            "assumptions": ["frozen-fixture-generation"],
            "known_defeaters": [],
            "counterevidence_refs": [],
            "issued_at": NOW,
            "expiry": LATER,
        }

    def result(self, claim_type: str = "instrument_integrity") -> dict[str, object]:
        return evaluate_historical_claim(
            self.claim(claim_type),
            self.evidence,
            self.policy,
        )


class AttestationFixture:
    REQUIRED_GATES = (
        "arm-set",
        "environment",
        "grader",
        "predicate-registry",
        "redaction-retention-policy",
        "resource-policy",
        "runner",
        "schema-set",
        "task-suite",
        "trial-crosswalk",
    )

    def __init__(self, root: Path, claim_result: dict[str, object]) -> None:
        self.root = root
        self.claim_result = claim_result
        sources: list[dict[str, str]] = []
        gates: list[dict[str, str]] = []
        for gate_id in self.REQUIRED_GATES:
            path = root / "frozen" / f"{gate_id}.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(
                json.dumps({"gate_id": gate_id}, sort_keys=True) + "\n",
                encoding="utf-8",
            )
            digest = digest_file(path)
            sources.append(
                {
                    "path": path.relative_to(root).as_posix(),
                    "digest": digest,
                    "role": gate_id,
                }
            )
            gates.append({"gate_id": gate_id, "status": "pass", "digest": digest})

        claim_path = root / "claims" / f"{claim_result['claim_id']}.json"
        write_once_json(claim_path, claim_result)
        self.frozen_inputs = {
            "claim_level": "M0",
            "suite_generation": "ghb-calibration-v1",
            "instrument_ids": ["ghb-predicate-v1", "ghb-crosswalk-v1"],
            "arm_digests": {
                arm: "sha256:" + f"{700 + index:064x}"
                for index, arm in enumerate(ARMS)
            },
            "candidate_and_incumbent_digests": {
                "candidate": DIGESTS["one"],
                "incumbent": DIGESTS["two"],
            },
            "runner_digest": next(
                gate["digest"] for gate in gates if gate["gate_id"] == "runner"
            ),
            "adapter_digest": DIGESTS["four"],
            "suite_and_task_digests": [DIGESTS["five"], DIGESTS["six"]],
            "oracle_and_grader_digests": [DIGESTS["seven"], DIGESTS["eight"]],
            "trajectory_evidence_schema_and_digest": {
                "schema_digest": DIGESTS["nine"],
                "evidence_digest": DIGESTS["a"],
            },
            "model_and_config_digest": DIGESTS["b"],
            "provider_epoch": "deterministic-local",
            "environment_digest": next(
                gate["digest"] for gate in gates if gate["gate_id"] == "environment"
            ),
            "budget_envelope": {
                "measurement_status": "measured",
                "unit": "episodes",
                "limit": 40,
            },
            "trial_ids": ["episode-1"],
            "gate_results": gates,
            "evidence_closure_status": "complete",
            "source_retention_until": LATER,
            "issued_at": NOW,
            "expiry": LATER,
            "issuer_identity": "local-attestation-writer",
            "signature_mode": "local-unsigned",
            "source_manifest_path": "attestation-source-manifest.json",
        }
        frozen_path = root / "frozen-inputs.json"
        write_once_json(frozen_path, self.frozen_inputs)
        sources.append(
            {
                "path": "frozen-inputs.json",
                "digest": digest_file(frozen_path),
                "role": "frozen-inputs",
            }
        )
        manifest = {
            "schema_version": 1,
            "suite_generation": "ghb-calibration-v1",
            "sources": sources,
            "claim_results": [
                {
                    "path": claim_path.relative_to(root).as_posix(),
                    "digest": digest_file(claim_path),
                }
            ],
        }
        write_once_json(root / "attestation-source-manifest.json", manifest)

    def build(self) -> dict[str, object]:
        runtime_inputs = dict(self.frozen_inputs)
        runtime_inputs["artifact_root"] = self.root
        return build_historical_attestation(
            runtime_inputs,
            [self.claim_result],
        )


class FiniteClaimTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.fixture = ClaimFixture(self.root)

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_exact_finite_claim_set_is_supported_and_schema_valid(self) -> None:
        self.assertEqual(
            CLAIM_TYPES,
            {
                "instrument_integrity",
                "known_good_detected",
                "known_bad_rejected",
                "no_op_equivalence",
                "placebo_no_benefit",
                "correct_refusal_recognized",
                "candidate_infra_separated",
                "trajectory_complete_for_attribution",
            },
        )
        results = [self.fixture.result(claim_type) for claim_type in sorted(CLAIM_TYPES)]
        for result in results:
            self.assertEqual(result["evidence_eligibility"], "eligible")
            self.assertEqual(result["verification_status"], "pass")
        wrapper = {
            "schema_version": 1,
            "suite_generation": "ghb-calibration-v1",
            "evidence_profile_results": [self.fixture.evidence["profile_result"]],
            "claim_results": results,
            "gate": {
                "generation_eligible": True,
                "failure_reasons": [],
                "evaluated_claim_ids": [result["claim_id"] for result in results],
            },
        }
        require_schema(
            wrapper,
            ROOT / "schemas" / "v1" / "gate-claim-result.schema.json",
        )

    def test_fail_inconclusive_and_other_claim_results_are_independent(self) -> None:
        failing_evidence = dict(self.fixture.evidence)
        failing_evidence["predicate_context"] = {"steps": [], "links": []}
        failed = evaluate_historical_claim(
            self.fixture.claim("known_bad_rejected"),
            failing_evidence,
            self.fixture.policy,
        )
        self.assertEqual(failed["evidence_eligibility"], "eligible")
        self.assertEqual(failed["verification_status"], "fail")

        inconclusive_evidence = dict(self.fixture.evidence)
        profile = dict(self.fixture.evidence["profile_result"])
        profile["attribution_eligibility"] = "inconclusive"
        inconclusive_evidence["profile_result"] = profile
        inconclusive = evaluate_historical_claim(
            self.fixture.claim("trajectory_complete_for_attribution"),
            inconclusive_evidence,
            self.fixture.policy,
        )
        self.assertEqual(inconclusive["evidence_eligibility"], "inconclusive")
        self.assertEqual(inconclusive["verification_status"], "inconclusive")
        self.assertEqual(self.fixture.result()["verification_status"], "pass")

    def test_unresolved_defeater_blocks_only_that_claim(self) -> None:
        claim = self.fixture.claim()
        claim["known_defeaters"] = ["predicate-registry-drift"]
        blocked = evaluate_historical_claim(
            claim,
            self.fixture.evidence,
            self.fixture.policy,
        )
        self.assertEqual(blocked["evidence_eligibility"], "ineligible")
        self.assertEqual(blocked["verification_status"], "invalid")
        self.assertIn("unresolved_defeater", blocked["eligibility_reasons"])

    def test_forbidden_claim_type_and_m2_or_adoption_wording_are_rejected(self) -> None:
        with self.assertRaisesRegex(ClaimContractError, "claim type"):
            evaluate_historical_claim(
                self.fixture.claim("harness_qualification"),
                self.fixture.evidence,
                self.fixture.policy,
            )
        for wording in ("M2 qualification granted", "ready for adoption"):
            claim = self.fixture.claim()
            claim["claim_statement"] = wording
            with self.subTest(wording=wording):
                with self.assertRaisesRegex(ClaimContractError, "forbidden claim wording"):
                    evaluate_historical_claim(
                        claim,
                        self.fixture.evidence,
                        self.fixture.policy,
                    )

    def test_missing_or_expired_sources_make_only_the_claim_ineligible(self) -> None:
        missing = dict(self.fixture.evidence)
        missing["evidence_ref_digests"] = {
            "artifacts/missing.json": DIGESTS["one"]
        }
        claim = self.fixture.claim()
        claim["evidence_refs"] = ["artifacts/missing.json"]
        missing_result = evaluate_historical_claim(
            claim,
            missing,
            self.fixture.policy,
        )
        self.assertEqual(missing_result["evidence_eligibility"], "ineligible")
        self.assertIn("evidence_source_missing", missing_result["eligibility_reasons"])

        expired = dict(self.fixture.evidence)
        expired["source_retention_until"] = NOW
        expired_result = evaluate_historical_claim(
            self.fixture.claim(),
            expired,
            self.fixture.policy,
        )
        self.assertEqual(expired_result["evidence_eligibility"], "ineligible")
        self.assertIn(
            "source_retention_insufficient",
            expired_result["eligibility_reasons"],
        )

    def test_local_unsigned_attestation_rebuilds_byte_for_byte(self) -> None:
        claim_result = self.fixture.result()
        bundle = AttestationFixture(self.root / "attestation", claim_result)
        attestation = bundle.build()
        require_schema(
            attestation,
            ROOT
            / "schemas"
            / "v1"
            / "instrument-calibration-attestation.schema.json",
        )
        verification = verify_historical_attestation(
            attestation,
            bundle.root,
        )
        self.assertTrue(verification["valid"])
        self.assertEqual(verification["mismatches"], [])
        self.assertEqual(
            canonical_bytes(verification["rebuilt_attestation"]),
            canonical_bytes(attestation),
        )

    def test_changed_predicate_or_crosswalk_source_breaks_verification(self) -> None:
        claim_result = self.fixture.result()
        for role in ("predicate-registry", "trial-crosswalk"):
            with self.subTest(role=role):
                case_root = self.root / role
                bundle = AttestationFixture(case_root, claim_result)
                attestation = bundle.build()
                source = case_root / "frozen" / f"{role}.json"
                source.write_text('{"tampered":true}\n', encoding="utf-8")
                verification = verify_historical_attestation(
                    attestation,
                    case_root,
                )
                self.assertFalse(verification["valid"])
                self.assertIn(
                    f"source_digest_mismatch:{source.relative_to(case_root).as_posix()}",
                    verification["mismatches"],
                )

    def test_attestation_rejects_unverified_claim_expiry_and_extra_authority(self) -> None:
        failed_claim = self.fixture.result()
        failed_claim["verification_status"] = "fail"
        failed_body = dict(failed_claim)
        failed_body.pop("claim_digest")
        failed_claim["claim_digest"] = digest_value(failed_body)
        with self.assertRaisesRegex(ClaimContractError, "verified"):
            AttestationFixture(self.root / "failed", failed_claim).build()

        claim_result = self.fixture.result()
        expired_bundle = AttestationFixture(self.root / "expired", claim_result)
        expired_bundle.frozen_inputs["source_retention_until"] = NOW
        with self.assertRaisesRegex(ClaimContractError, "retention"):
            expired_bundle.build()

        extra_bundle = AttestationFixture(self.root / "extra", claim_result)
        extra_bundle.frozen_inputs["authorization"] = "granted"
        with self.assertRaisesRegex(ClaimContractError, "unknown fields"):
            extra_bundle.build()

    def test_signature_mode_and_claim_level_cannot_escalate(self) -> None:
        claim_result = self.fixture.result()
        for field, value in (("signature_mode", "signed"), ("claim_level", "M2")):
            with self.subTest(field=field):
                bundle = AttestationFixture(self.root / field, claim_result)
                bundle.frozen_inputs[field] = value
                with self.assertRaises(ClaimContractError):
                    bundle.build()

    def test_public_v1_claim_and_attestation_apis_are_revoked(self) -> None:
        claim_result = self.fixture.result()
        bundle = AttestationFixture(self.root / "public-revocation", claim_result)
        attestation = bundle.build()
        runtime_inputs = dict(bundle.frozen_inputs)
        runtime_inputs["artifact_root"] = bundle.root
        calls = (
            (
                "evaluate-claim",
                lambda: evaluate_claim(
                    self.fixture.claim(),
                    self.fixture.evidence,
                    self.fixture.policy,
                ),
            ),
            (
                "build-attestation",
                lambda: build_attestation(runtime_inputs, [claim_result]),
            ),
            (
                "verify-attestation",
                lambda: verify_attestation(attestation, bundle.root),
            ),
        )
        for purpose, call in calls:
            with self.subTest(purpose=purpose):
                with self.assertRaises(GenerationRevoked):
                    call()


if __name__ == "__main__":
    unittest.main()
