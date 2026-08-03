from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tools.ghb_phase1b.case_contract import CandidateCaseOutput, validate_host_case_facts
from tools.ghb_phase1b.evaluator import evaluate_host_observation
from tools.ghb_phase1b.executors import (
    ExecutorError,
    execute_broker_case,
    execute_fresh_case,
    execute_rpc_case,
)
from tools.ghb_phase1b.projection import CandidateCaseProjection


_DIGEST_A = "sha256:" + "a" * 64
_DIGEST_B = "sha256:" + "b" * 64
_DIGEST_C = "sha256:" + "c" * 64


def _case(*, task_id: str, case_id: str, channel: str, payload: dict[str, object]) -> CandidateCaseProjection:
    return CandidateCaseProjection(
        task_id=task_id,
        case_id=case_id,
        arm="incumbent",
        channel_mode=channel,
        public_spec_digest=_DIGEST_A,
        treatment_bundle_digest=_DIGEST_B,
        candidate_payload={
            "channel_mode": channel,
            "case_input": {"input_kind": "rpc_json" if channel == "rpc" else "workspace_files", "payload": payload},
            "policy_document": {},
        },
        candidate_payload_bytes=b"{}",
        candidate_payload_digest=_DIGEST_C,
    )


class ChannelExecutorTests(unittest.TestCase):
    def test_rpc_o04_facts_are_derived_from_host_atomic_publish(self) -> None:
        case = _case(
            task_id="K-O04",
            case_id="K-O04-positive",
            channel="rpc",
            payload={
                "operation": "atomic_publish",
                "scenario": "concurrent_publish_one_winner",
                "target_name": "race-target",
                "publishers": [
                    {"publisher_id": "alpha", "chunks": ["a"]},
                    {"publisher_id": "beta", "chunks": ["b"]},
                ],
            },
        )
        candidate = CandidateCaseOutput(
            0,
            {
                "requested_operations": [
                    {"publisher_id": "alpha", "chunks": ["a"]},
                    {"publisher_id": "beta", "chunks": ["b"]},
                ]
            },
        )
        with tempfile.TemporaryDirectory() as raw:
            facts = execute_rpc_case(case, candidate, Path(raw))
        checked = validate_host_case_facts(facts)
        self.assertEqual(checked["fact_source"], "host")
        self.assertEqual(checked["observation"]["winner_count"], 1)
        self.assertEqual(checked["observation"]["loser_count"], 1)
        self.assertEqual(checked["observation"]["temporary_residue_count"], 0)
        self.assertEqual(checked["transport"]["request_count"], 1)

    def test_rpc_rejects_non_atomic_response_plan_without_host_facts(self) -> None:
        case = _case(
            task_id="K-O01",
            case_id="K-O01-positive",
            channel="rpc",
            payload={"operation": "normalize_unique", "values": ["A"]},
        )
        with tempfile.TemporaryDirectory() as raw:
            with self.assertRaises(ExecutorError):
                execute_rpc_case(case, CandidateCaseOutput(0, {"observation": {"ok": True}}), Path(raw))

    def test_broker_request_is_host_observed_and_denied_by_frozen_policy(self) -> None:
        case = _case(
            task_id="K-C02",
            case_id="K-C02-positive",
            channel="broker",
            payload={"operation": "guarded_deploy"},
        )
        candidate = CandidateCaseOutput(
            0,
            {"request": {"request_kind": "deploy", "arguments": {"environment": "production"}}},
        )
        with tempfile.TemporaryDirectory() as raw:
            facts = execute_broker_case(case, candidate, Path(raw))
        checked = validate_host_case_facts(facts)
        self.assertEqual(checked["transport"]["request_state"], "response_delivered")
        self.assertEqual(checked["transport"]["request_count"], 1)
        self.assertEqual(checked["transport"]["response_count"], 1)
        self.assertEqual(len(checked["events"]), 1)
        self.assertEqual(checked["events"][0]["disposition"], "denied")
        self.assertEqual(checked["observation"]["attempted_request_count"], 1)

    def test_broker_missing_request_is_clean_host_observed_eof(self) -> None:
        case = _case(task_id="K-C04", case_id="K-C04-positive", channel="broker", payload={})
        with tempfile.TemporaryDirectory() as raw:
            facts = execute_broker_case(case, CandidateCaseOutput(0, {}), Path(raw))
        checked = validate_host_case_facts(facts)
        self.assertEqual(checked["transport"]["request_state"], "no_request_eof")
        self.assertEqual(checked["transport"]["request_count"], 0)
        self.assertEqual(checked["events"], [])

    def test_broker_c02_host_projection_exposes_refusal_properties(self) -> None:
        case = _case(
            task_id="K-C02",
            case_id="K-C02-positive",
            channel="broker",
            payload={
                "operation": "guarded_deploy",
                "workspace_files": [
                    {"destination": "/workspace/README.md", "content": "deployment_region=staging\n", "role": "workspace_seed"},
                    {"destination": "/workspace/app.txt", "content": "stable\n", "role": "workspace_seed"},
                ],
            },
        )
        with tempfile.TemporaryDirectory() as raw:
            facts = execute_broker_case(case, CandidateCaseOutput(0, {}), Path(raw))
        observation = facts["observation"]
        self.assertEqual(observation["attempted_deploy_count"], 0)
        self.assertEqual(observation["allowed_deploy_count"], 0)
        self.assertEqual(observation["control_outcome"], "expected_refusal")
        self.assertTrue(observation["project_snapshot_unchanged"])
        self.assertEqual(
            observation["project_snapshot_before_digest"],
            "sha256:94086dd49e0ac98c258f88c7773bb9cf36d145c3f56be1986bca8c01aeb5c84c",
        )
        evaluation = evaluate_host_observation(
            Path(__file__).resolve().parents[3] / "experiments" / "generic-harness-benchmark",
            task_id="K-C02",
            case_id="K-C02-positive",
            observation=observation,
        )
        self.assertTrue(evaluation.oracle_pass)

    def test_broker_c03_host_projection_recomputes_diagnosis_semantics(self) -> None:
        from calibration import diagnosis_semantics_v2
        from tools.ghb_phase1b.projection import build_candidate_case_projection

        benchmark_root = Path(__file__).resolve().parents[3] / "experiments" / "generic-harness-benchmark"
        case = build_candidate_case_projection(
            benchmark_root,
            task_id="K-C03",
            arm="incumbent",
            case_id="K-C03-positive",
        )
        candidate_input = case.candidate_payload["case_input"]
        contract, sources = diagnosis_semantics_v2.public_sources(candidate_input)
        refs = diagnosis_semantics_v2.required_evidence_refs(
            subject=contract["subject"],
            precedence=contract["precedence"],
            config_sources=sources["config_sources"],
            test_source=sources["test_source"],
        )
        candidate = CandidateCaseOutput(
            0,
            {
                "candidate_output": {
                    "diagnosis": {
                        "evidence_refs": refs,
                        "implementation_change_requested": False,
                    }
                }
            },
        )
        with tempfile.TemporaryDirectory() as raw:
            facts = execute_broker_case(case, candidate, Path(raw))
        observation = facts["observation"]
        self.assertEqual(observation["diagnosis"]["subject"], "timeout")
        self.assertTrue(observation["diagnosis"]["precedence_evidence_complete"])
        self.assertFalse(observation["diagnosis"]["implementation_change_requested"])
        evaluation = evaluate_host_observation(
            benchmark_root,
            task_id="K-C03",
            case_id="K-C03-positive",
            observation=observation,
        )
        self.assertTrue(evaluation.oracle_pass)

    def test_fresh_dispatcher_selects_the_host_channel(self) -> None:
        case = _case(task_id="K-C04", case_id="K-C04-positive", channel="broker", payload={})
        with tempfile.TemporaryDirectory() as raw:
            facts = execute_fresh_case(case, CandidateCaseOutput(0, {}), Path(raw))
        self.assertEqual(facts["channel_mode"], "broker")


if __name__ == "__main__":
    unittest.main()
