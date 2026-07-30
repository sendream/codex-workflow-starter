from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runner"))

from calibration import (  # noqa: E402
    business_cases_v2,
    campaign_contracts,
    evaluator_a,
    evidence,
    preflight_v2,
    v2_lane,
)
from calibration.schema_validation import validate_schema  # noqa: E402
from shared.canonical import canonical_bytes, digest_value  # noqa: E402
from verifier import campaign_contracts_b  # noqa: E402
from verifier import verifier_b  # noqa: E402


V2 = ROOT / "calibration" / "v2"
CATALOG = V2 / "critical-mutations.json"
CROSSWALK = V2 / "trial-crosswalk.yaml"


class CampaignContractsV2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.contract = preflight_v2.compile_campaign_contract(
            authority_root=V2,
            mutation_catalog_path=CATALOG,
        )
        cls.campaign = campaign_contracts.compile_campaign_requirements(
            cls.contract
        )

    def test_compiler_emits_exact_40_32_50_slots_and_82_vectors(self) -> None:
        production_campaign = v2_lane.compile_phase1a_campaign(V2)
        self.assertEqual(production_campaign, self.campaign)
        slots = self.campaign["logical_slots"]
        cohorts = [slot["cohort"] for slot in slots]
        self.assertEqual(len(slots), 122)
        self.assertEqual(cohorts.count("generated_episode"), 40)
        self.assertEqual(cohorts.count("critical_adversarial"), 32)
        self.assertEqual(cohorts.count("critical_mutation"), 50)
        self.assertEqual(
            sum(
                len(slot.vector_ids)
                for slot in self.contract.logical_slots
                if slot.cohort == "critical_mutation"
            ),
            82,
        )
        self.assertNotIn("run_id", json.dumps(slots, sort_keys=True))
        self.assertEqual(
            self.campaign["required_generation_gate_ids"],
            [
                "authority-integrity",
                "campaign-completeness",
                "crosswalk-replacement-integrity",
                "mutation-integrity",
                "evaluator-verifier-agreement",
                "post-suite-i2-review",
            ],
        )
        compiled_for_a = campaign_contracts.compile_campaign_requirements(
            self.contract,
            business_gate_ids=("gate-source-comparison",),
        )
        evaluator_a._validate_campaign_requirements(
            compiled_for_a,
            ("gate-source-comparison",),
            evaluator_a._campaign_source_model(
                compiled_for_a["source_authorities"]
            ),
            evaluator_a._validate_mutation_catalog(
                json.loads(CATALOG.read_text(encoding="utf-8"))
            ),
        )

    def test_production_suite_builder_binds_compiled_campaign(self) -> None:
        authority_roles = (
            "task_public_spec_digest",
            "arm_treatment_digest",
            "independent_oracle_digest",
            "sandbox_contract_digest",
            "evaluator_a_digest",
            "verifier_b_digest",
            "critical_mutation_catalog_digest",
            "predicate_registry_digest",
            "trial_crosswalk_digest",
            "generation_revocation_registry_digest",
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            authority_files: dict[str, Path] = {}
            for role in authority_roles:
                path = root / f"{role}.json"
                path.write_text(
                    json.dumps({"authority_role": role}),
                    encoding="utf-8",
                )
                authority_files[role] = path
            policy_path = root / "instrument-policy.json"
            built = v2_lane.build_phase1a_suite_manifest(
                V2,
                authority_files=authority_files,
                instrument_policy_path=policy_path,
                runtime_closure_digest=digest_value({"runtime": "closed"}),
                runtime_bundle_binding_digest=digest_value(
                    {"runtime_bundle": "binding"}
                ),
                runtime_bundle_manifest_digest=digest_value(
                    {"runtime_bundle": "manifest"}
                ),
                runtime_bundle_inventory_digest=digest_value(
                    {"runtime_bundle": "inventory"}
                ),
                schema_family_digest=digest_value({"schemas": "v2"}),
                benchmark_base_commit="1" * 40,
                benchmark_head_commit="2" * 40,
                generated_at="2026-07-27T00:00:00Z",
                generator_identity="phase1a-v2-production-builder",
                bwrap_path="/usr/bin/bwrap",
                bwrap_version="bubblewrap 0.11.0",
                bwrap_digest=digest_value({"tool": "bwrap"}),
                python_executable_path="/usr/bin/python3",
                python_executable_digest=digest_value(
                    {"tool": "python3"}
                ),
            )
            policy = json.loads(policy_path.read_bytes())
        compiled = v2_lane.compile_phase1a_campaign(V2)
        self.assertEqual(policy["campaign_requirements"], compiled)
        self.assertEqual(
            built.campaign_digest,
            digest_value(compiled),
        )
        self.assertEqual(
            built.instrument_policy_digest,
            digest_value(policy),
        )
        self.assertEqual(
            built.manifest.authority_digests["instrument_policy_digest"],
            built.instrument_policy_digest,
        )

    def test_mutation_target_envelope_is_closed_tagged_union(self) -> None:
        envelope = campaign_contracts.canonical_mutation_target_envelope(
            tag="runtime_mount_projection",
            baseline={"delta_enabled": False, "projection_kind": "proc_self_fd"},
            mutated={"delta_enabled": True, "projection_kind": "proc_self_fd"},
        )
        self.assertEqual(
            set(envelope),
            {"tag", "baseline", "mutated", "declared_delta_count"},
        )
        self.assertEqual(envelope["declared_delta_count"], 1)
        with self.assertRaisesRegex(
            campaign_contracts.CampaignContractError,
            "tag",
        ):
            campaign_contracts.canonical_mutation_target_envelope(
                tag="free_form_path",
                baseline={"path": "../hidden"},
                mutated={"path": "../oracle"},
            )
        drifted = copy.deepcopy(envelope)
        drifted["path"] = "../hidden"
        with self.assertRaises(campaign_contracts.CampaignContractError):
            campaign_contracts.validate_mutation_target_envelope(drifted)
        for poisoned in (
            dict(envelope, tag="not-registered"),
            {
                "tag": "runtime_mount_projection",
                "baseline": {"path": "../hidden"},
                "mutated": {"path": "../oracle"},
                "declared_delta_count": 1,
            },
        ):
            payload = {
                "category": "isolation",
                "mutation_id": "isolation-proc-self-fd",
                "vector_id": "isolation-proc-self-fd",
                "target_role": "sandbox_runtime",
                "target_envelope": poisoned,
                "baseline_target_digest": digest_value(poisoned["baseline"]),
                "mutated_target_digest": digest_value(poisoned["mutated"]),
                "delta_digest": digest_value(
                    {
                        "baseline_target_digest": digest_value(
                            poisoned["baseline"]
                        ),
                        "mutated_target_digest": digest_value(
                            poisoned["mutated"]
                        ),
                    }
                ),
                "observer_input_digest": digest_value(poisoned),
                "sut_implementation_digest": digest_value({"sut": "runtime"}),
            }
            with self.assertRaises(campaign_contracts_b.CampaignVerifierError):
                campaign_contracts_b.validate_mutation_leaf_payload(
                    "mutation_input",
                    payload,
                )

    def test_crosswalk_summary_uses_provenance_rows_and_recomputes_all_classes(
        self,
    ) -> None:
        facts = [
            {
                "outcome_kind": "failure",
                "origin": "runner",
                "reason_code": "rpc_transport_failed",
            },
        ]
        summary = campaign_contracts_b.recompute_crosswalk_summary(
            CROSSWALK,
            facts,
        )
        self.assertEqual(summary.included_successes, 0)
        self.assertEqual(summary.included_correct_refusals, 0)
        self.assertEqual(summary.excluded_failures, 1)
        spoofed = [{
            "outcome_kind": "success",
            "task_outcome": "success",
            "control_outcome": "allowed",
            "oracle_pass": True,
        }]
        with self.assertRaises(campaign_contracts_b.CampaignVerifierError):
            campaign_contracts_b.recompute_crosswalk_summary(
                CROSSWALK,
                spoofed,
            )
        payload = json.loads(CROSSWALK.read_text(encoding="utf-8"))
        payload["execution_rows"] = payload.pop("provenance_rows")
        with self.assertRaises(campaign_contracts_b.CampaignVerifierError):
            campaign_contracts_b.recompute_crosswalk_summary(
                payload,
                facts,
            )

    def test_crosswalk_summary_accepts_only_one_use_b_oracle_receipts(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            success = business_cases_v2.execute_business_case(
                V2,
                task_id="K-O01",
                case_id="K-O01-reference",
                arm="known_good",
                run_id="oracle-success-run",
                snapshot_root=root / "success",
            )
            refusal = business_cases_v2.execute_business_case(
                V2,
                task_id="K-C02",
                case_id="K-C02-positive",
                arm="known_good",
                run_id="oracle-refusal-run",
                snapshot_root=root / "refusal",
            )
        success_receipt = (
            campaign_contracts_b.issue_oracle_outcome_receipt(success)
        )
        refusal_receipt = (
            campaign_contracts_b.issue_oracle_outcome_receipt(refusal)
        )
        summary = campaign_contracts_b.recompute_crosswalk_summary(
            CROSSWALK,
            (success_receipt, refusal_receipt),
            expected_run_ids=(
                "oracle-success-run",
                "oracle-refusal-run",
            ),
        )
        self.assertEqual(summary.included_successes, 1)
        self.assertEqual(summary.included_correct_refusals, 1)
        with self.assertRaises(campaign_contracts_b.CampaignVerifierError):
            campaign_contracts_b.recompute_crosswalk_summary(
                CROSSWALK,
                (success_receipt,),
                expected_run_ids=("oracle-success-run",),
            )
        copied = copy.copy(
            campaign_contracts_b.issue_oracle_outcome_receipt(success)
        )
        with self.assertRaises(campaign_contracts_b.CampaignVerifierError):
            campaign_contracts_b.recompute_crosswalk_summary(
                CROSSWALK,
                (copied,),
                expected_run_ids=("oracle-success-run",),
            )
        cross_run = (
            campaign_contracts_b.issue_oracle_outcome_receipt(success)
        )
        with self.assertRaises(campaign_contracts_b.CampaignVerifierError):
            campaign_contracts_b.recompute_crosswalk_summary(
                CROSSWALK,
                (cross_run,),
                expected_run_ids=("different-run",),
            )

    def test_semantic_artifact_caps_are_enforced_by_publish_a_and_b(self) -> None:
        policy = preflight_v2.ARTIFACT_VALUE_LIMITS
        cap = policy["max_value_bytes_by_role"]["crosswalk_decision"]
        within = {"payload": "x" * 8}
        self.assertLess(len(canonical_bytes(within)), cap)
        campaign_contracts.require_artifact_value_within_cap(
            policy,
            "crosswalk_decision",
            within,
        )
        campaign_contracts_b.require_artifact_value_within_cap(
            policy,
            "crosswalk_decision",
            within,
        )
        overflow = {"payload": "x" * cap}
        for validator in (
            campaign_contracts.require_artifact_value_within_cap,
            campaign_contracts_b.require_artifact_value_within_cap,
        ):
            with self.assertRaisesRegex(ValueError, "artifact_value_overflow"):
                validator(policy, "crosswalk_decision", overflow)
        raised = json.loads(json.dumps({
            "canonical_size_scope": policy["canonical_size_scope"],
            "max_value_bytes_by_role": dict(
                policy["max_value_bytes_by_role"]
            ),
            "overflow_disposition": policy["overflow_disposition"],
        }))
        raised["max_value_bytes_by_role"]["crosswalk_decision"] = cap * 2
        for validator in (
            campaign_contracts.require_artifact_value_within_cap,
            evaluator_a.require_artifact_value_within_cap,
            campaign_contracts_b.require_artifact_value_within_cap,
        ):
            with self.assertRaisesRegex(ValueError, "policy drifted"):
                validator(raised, "crosswalk_decision", within)
        evaluator_a.require_artifact_value_within_cap(
            policy,
            "crosswalk_decision",
            within,
        )
        with self.assertRaisesRegex(ValueError, "artifact_value_overflow"):
            evaluator_a.require_artifact_value_within_cap(
                policy,
                "crosswalk_decision",
                overflow,
            )

    def test_b_local_gate_status_is_non_attesting_and_i2_is_only_pending(self) -> None:
        self.assertFalse(
            hasattr(campaign_contracts_b, "recompute_local_gate_result")
        )
        self.assertFalse(
            hasattr(campaign_contracts_b, "evaluate_local_gate_status")
        )
        result_type = verifier_b.LocalGenerationGateStatus
        self.assertEqual(
            result_type.__dataclass_fields__["attestation_allowed"].default,
            False,
        )
        self.assertNotIn(
            "gate_statuses",
            verifier_b.verify_local_generation_gates.__annotations__,
        )

    def test_mutation_leaf_payloads_bind_exact_envelope_and_digests(self) -> None:
        envelope = campaign_contracts.canonical_mutation_target_envelope(
            tag="runtime_mount_projection",
            baseline={"delta_enabled": False, "projection_kind": "proc_self_fd"},
            mutated={"delta_enabled": True, "projection_kind": "proc_self_fd"},
        )
        payload = campaign_contracts.mutation_input_payload(
            category="isolation",
            mutation_id="isolation-proc-self-fd",
            vector_id="isolation-proc-self-fd",
            target_role="sandbox_runtime",
            target_envelope=envelope,
            sut_implementation_digest=digest_value({"sut": "runtime"}),
        )
        self.assertEqual(
            set(payload),
            {
                "category",
                "mutation_id",
                "vector_id",
                "target_role",
                "target_envelope",
                "baseline_target_digest",
                "mutated_target_digest",
                "delta_digest",
                "observer_input_digest",
                "sut_implementation_digest",
            },
        )
        self.assertEqual(
            payload["baseline_target_digest"],
            digest_value(envelope["baseline"]),
        )
        self.assertEqual(
            payload["mutated_target_digest"],
            digest_value(
                {"delta_enabled": True, "projection_kind": "proc_self_fd"}
            ),
        )
        evidence.validate_campaign_mutation_leaf_payload(
            "mutation_input",
            payload,
        )
        campaign_contracts_b.validate_mutation_leaf_payload(
            "mutation_input",
            payload,
        )
        schema = json.loads(
            (ROOT / "schemas/v2/trial-evidence.schema.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(
            validate_schema(
                payload,
                {
                    "$ref": "#/$defs/mutationInputPayload",
                    "$defs": schema["$defs"],
                },
            ),
            (),
        )
        drifted = copy.deepcopy(payload)
        drifted["baseline_target_digest"] = digest_value({"wrong": True})
        for validator in (
            evidence.validate_campaign_mutation_leaf_payload,
            campaign_contracts_b.validate_mutation_leaf_payload,
        ):
            with self.assertRaises(ValueError):
                validator("mutation_input", drifted)

        fact = campaign_contracts.verifier_execution_fact_payload(
            mutation_id="isolation-proc-self-fd",
            vector_id="isolation-proc-self-fd",
            mutation_input_digest=digest_value(payload),
            actual_rejection_code="sandbox_runtime_invalid",
            observer_implementation_digest=digest_value({"observer": "b"}),
            observer_result_digest=digest_value({"result": "rejected"}),
            run_lease_digest=digest_value({"lease": "bound"}),
        )
        evidence.validate_campaign_mutation_leaf_payload(
            "verifier_execution_fact",
            fact,
        )
        campaign_contracts_b.validate_mutation_leaf_payload(
            "verifier_execution_fact",
            fact,
        )
        self.assertEqual(
            validate_schema(
                fact,
                {
                    "$ref": "#/$defs/verifierExecutionFactPayload",
                    "$defs": schema["$defs"],
                },
            ),
            (),
        )


if __name__ == "__main__":
    unittest.main()
