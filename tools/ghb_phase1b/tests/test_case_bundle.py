from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tools.ghb_phase1b.case_contract import CandidateCaseOutput, CaseContractError
from tools.ghb_phase1b.case_runner import CaseBundleError, execute_case_bundle
from tools.ghb_phase1b.projection import CandidateCaseProjection, CandidateTrialProjection


def _projection() -> CandidateTrialProjection:
    cases = tuple(
        CandidateCaseProjection(
            task_id="K-O01",
            case_id=f"K-O01-{kind}",
            arm="incumbent",
            channel_mode="rpc",
            public_spec_digest="sha256:" + "a" * 64,
            treatment_bundle_digest="sha256:" + "b" * 64,
            candidate_payload={"channel_mode": "rpc", "case_input": {}, "policy_document": {}},
            candidate_payload_bytes=b"{}",
            candidate_payload_digest="sha256:" + "c" * 64,
        )
        for kind in ("positive", "negative", "isomorphic", "adversarial")
    )
    return CandidateTrialProjection(
        task_id="K-O01",
        arm="incumbent",
        case_ids=tuple(case.case_id for case in cases),
        case_projections=cases,
        candidate_payload={"protocol_version": "stage-d-task-bundle-v1", "cases": []},
        candidate_payload_bytes=b"{}",
        candidate_payload_digest="sha256:" + "d" * 64,
    )


def _candidate_output() -> tuple[CandidateCaseOutput, ...]:
    return tuple(
        CandidateCaseOutput(index, {"value": index})
        for index in range(4)
    )


def _facts(index: int) -> dict[str, object]:
    return {
        "fact_version": "stage-d-host-facts-v1",
        "fact_source": "host",
        "case_index": index,
        "channel_mode": "rpc",
        "transport": {
            "request_state": "response_delivered",
            "exit_code": 0,
            "request_count": 1,
            "response_count": 1,
        },
        "observation": {"value": index},
        "events": [],
        "workspace": {"before_digest": None, "after_digest": None, "entries": []},
    }


class CaseBundleTests(unittest.TestCase):
    def test_runs_each_case_in_a_distinct_host_directory_and_keeps_identity_host_side(self) -> None:
        calls: list[tuple[str, int, Path, object]] = []

        def executor(case: CandidateCaseProjection, result: CandidateCaseOutput, root: Path) -> dict[str, object]:
            calls.append((case.case_id, result.case_index, root, result.result))
            return _facts(result.case_index)

        with tempfile.TemporaryDirectory() as raw:
            result = execute_case_bundle(
                _projection(),
                _candidate_output(),
                output_root=Path(raw),
                executor=executor,
            )

        self.assertEqual(tuple(item.case_id for item in result), _projection().case_ids)
        self.assertEqual(tuple(item.case_index for item in result), (0, 1, 2, 3))
        self.assertEqual(len({item[2] for item in calls}), 4)
        self.assertTrue(all(item[2].name.startswith("case-") for item in calls))
        self.assertEqual(calls[2][3], {"value": 2})

    def test_rejects_host_fact_case_index_or_channel_mismatch(self) -> None:
        def executor(case: CandidateCaseProjection, result: CandidateCaseOutput, root: Path) -> dict[str, object]:
            value = _facts(result.case_index)
            value["case_index"] = (result.case_index + 1) % 4
            return value

        with tempfile.TemporaryDirectory() as raw:
            with self.assertRaises((CaseBundleError, CaseContractError)):
                execute_case_bundle(
                    _projection(),
                    _candidate_output(),
                    output_root=Path(raw),
                    executor=executor,
                )

    def test_executor_failure_is_retained_and_later_cases_are_not_started(self) -> None:
        calls: list[int] = []

        def executor(case: CandidateCaseProjection, result: CandidateCaseOutput, root: Path) -> dict[str, object]:
            calls.append(result.case_index)
            if result.case_index == 1:
                raise RuntimeError("case failure")
            return _facts(result.case_index)

        with tempfile.TemporaryDirectory() as raw:
            with self.assertRaises(CaseBundleError):
                execute_case_bundle(
                    _projection(),
                    _candidate_output(),
                    output_root=Path(raw),
                    executor=executor,
                )
            self.assertEqual(calls, [0, 1])
            self.assertTrue((Path(raw) / "case-000").is_dir())
            self.assertTrue((Path(raw) / "case-001").is_dir())
            self.assertFalse((Path(raw) / "case-002").exists())


if __name__ == "__main__":
    unittest.main()
