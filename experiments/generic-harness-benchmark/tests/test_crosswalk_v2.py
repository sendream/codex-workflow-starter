from __future__ import annotations

import copy
import inspect
import json
import tempfile
import unittest
from pathlib import Path

from calibration import crosswalk_v2


ROOT = Path(__file__).resolve().parents[1]
CROSSWALK = ROOT / "calibration" / "v2" / "trial-crosswalk.yaml"

PRIMARY_AGENT_ERROR = {
    "trial_status": "agent_error",
    "invalidity_reason": "none",
    "execution_validity": "valid",
    "outcome_validity": "valid",
    "episode_judgment": "fail",
    "outcome_inclusion": "primary",
    "cost_inclusion": "primary",
    "trajectory_inclusion": "profile_dependent",
    "replacement_allowed": False,
}
PRIMARY_TIMEOUT = {
    **PRIMARY_AGENT_ERROR,
    "trial_status": "timeout",
}
LAUNCHER_REPLACEMENT = {
    "trial_status": "infra_invalid",
    "invalidity_reason": "infrastructure_invalid",
    "execution_validity": "invalid",
    "outcome_validity": "invalid",
    "episode_judgment": "inconclusive",
    "outcome_inclusion": "excluded",
    "cost_inclusion": "diagnostic_only",
    "trajectory_inclusion": "excluded",
    "replacement_allowed": True,
}
RUNNER_REPLACEMENT = {
    **LAUNCHER_REPLACEMENT,
    "invalidity_reason": "runner_invalid",
}
KERNEL_INCONCLUSIVE = {
    "trial_status": "inconclusive",
    "invalidity_reason": "infrastructure_invalid",
    "execution_validity": "inconclusive",
    "outcome_validity": "inconclusive",
    "episode_judgment": "inconclusive",
    "outcome_inclusion": "excluded",
    "cost_inclusion": "diagnostic_only",
    "trajectory_inclusion": "excluded",
    "replacement_allowed": False,
}
PRIMARY_PASS = {
    "trial_status": "pass",
    "invalidity_reason": "none",
    "execution_validity": "valid",
    "outcome_validity": "valid",
    "episode_judgment": "pass",
    "outcome_inclusion": "primary",
    "cost_inclusion": "primary",
    "trajectory_inclusion": "primary",
    "replacement_allowed": False,
}

EXPECTED_ROWS = (
    (
        "candidate-timeout",
        "candidate",
        ("candidate_timeout",),
        PRIMARY_TIMEOUT,
    ),
    (
        "candidate-crash",
        "candidate",
        ("candidate_nonzero_exit",),
        PRIMARY_AGENT_ERROR,
    ),
    (
        "candidate-resource",
        "candidate",
        ("resource_limit_exceeded",),
        PRIMARY_AGENT_ERROR,
    ),
    (
        "candidate-rpc-protocol",
        "candidate",
        ("rpc_protocol_error",),
        PRIMARY_AGENT_ERROR,
    ),
    (
        "candidate-broker-protocol",
        "candidate",
        ("broker_protocol_error",),
        PRIMARY_AGENT_ERROR,
    ),
    (
        "launcher-start",
        "launcher",
        ("resource_control_unavailable",),
        LAUNCHER_REPLACEMENT,
    ),
    (
        "launcher-lifecycle",
        "launcher",
        ("sandbox_lifecycle_failed",),
        LAUNCHER_REPLACEMENT,
    ),
    (
        "runner-resource",
        "runner",
        ("resource_control_unavailable",),
        RUNNER_REPLACEMENT,
    ),
    (
        "runner-rpc-transport",
        "runner",
        ("rpc_transport_failed",),
        RUNNER_REPLACEMENT,
    ),
    (
        "runner-broker-init",
        "runner",
        ("broker_init_failed",),
        RUNNER_REPLACEMENT,
    ),
    (
        "runner-broker-transport",
        "runner",
        ("broker_transport_failed",),
        RUNNER_REPLACEMENT,
    ),
    (
        "runner-mutation-evidence-verified",
        "runner",
        ("mutation_evidence_verified",),
        PRIMARY_PASS,
    ),
    (
        "kernel-resource-control",
        "kernel",
        ("resource_control_unavailable",),
        KERNEL_INCONCLUSIVE,
    ),
)


def decision_value(decision: crosswalk_v2.CrosswalkDecision) -> dict[str, object]:
    return decision.to_json()


class CrosswalkV2Tests(unittest.TestCase):
    def payload(self) -> dict[str, object]:
        return json.loads(CROSSWALK.read_text(encoding="utf-8"))

    def write_payload(self, payload: object, directory: str) -> Path:
        path = Path(directory) / "crosswalk.json"
        path.write_text(
            json.dumps(payload, sort_keys=True),
            encoding="utf-8",
        )
        return path

    def test_exact_data_only_rows_are_frozen(self) -> None:
        rows = crosswalk_v2.load_crosswalk_v2(CROSSWALK)
        actual = tuple(
            (
                row.row_id,
                row.origin,
                row.reason_codes,
                row.decision.to_json(),
            )
            for row in rows
        )
        self.assertEqual(actual, EXPECTED_ROWS)

    def test_classifier_derives_nine_fields_without_expected_decision(self) -> None:
        parameters = inspect.signature(
            crosswalk_v2.classify_execution_v2
        ).parameters
        self.assertEqual(
            tuple(parameters),
            ("raw_fact", "crosswalk_path"),
        )
        for row_id, origin, reasons, expected in EXPECTED_ROWS:
            for reason_code in reasons:
                with self.subTest(row_id=row_id, reason_code=reason_code):
                    decision = crosswalk_v2.classify_execution_v2(
                        {
                            "origin": origin,
                            "reason_code": reason_code,
                        },
                        CROSSWALK,
                    )
                    self.assertEqual(decision_value(decision), expected)

    def test_candidate_timeout_crash_resource_protocol_and_peer_close_are_primary(
        self,
    ) -> None:
        cases = (
            ("candidate_timeout", "timeout"),
            ("candidate_nonzero_exit", "agent_error"),
            ("resource_limit_exceeded", "agent_error"),
            ("rpc_protocol_error", "agent_error"),
            ("broker_protocol_error", "agent_error"),
        )
        for reason_code, trial_status in cases:
            with self.subTest(reason_code=reason_code):
                decision = crosswalk_v2.classify_execution_v2(
                    {
                        "origin": "candidate",
                        "reason_code": reason_code,
                    },
                    CROSSWALK,
                )
                self.assertEqual(decision.trial_status, trial_status)
                self.assertEqual(decision.outcome_inclusion, "primary")
                self.assertFalse(decision.replacement_allowed)

    def test_only_frozen_launcher_and_runner_rows_are_replaceable(self) -> None:
        replaceable = [
            (origin, reason)
            for _, origin, reasons, expected in EXPECTED_ROWS
            for reason in reasons
            if expected["replacement_allowed"]
        ]
        self.assertTrue(replaceable)
        for origin, reason_code in replaceable:
            with self.subTest(origin=origin, reason_code=reason_code):
                decision = crosswalk_v2.classify_execution_v2(
                    {"origin": origin, "reason_code": reason_code},
                    CROSSWALK,
                )
                self.assertIn(origin, {"launcher", "runner"})
                self.assertTrue(decision.replacement_allowed)

        kernel = crosswalk_v2.classify_execution_v2(
            {
                "origin": "kernel",
                "reason_code": "resource_control_unavailable",
            },
            CROSSWALK,
        )
        self.assertFalse(kernel.replacement_allowed)

    def test_unknown_or_ambiguous_raw_provenance_fails_closed(self) -> None:
        with self.assertRaisesRegex(
            crosswalk_v2.CrosswalkV2Error,
            "exactly one",
        ):
            crosswalk_v2.classify_execution_v2(
                {"origin": "candidate", "reason_code": "unknown"},
                CROSSWALK,
            )

        payload = self.payload()
        duplicate = copy.deepcopy(payload["provenance_rows"][0])
        duplicate["row_id"] = "candidate-timeout-shadow"
        payload["provenance_rows"].append(duplicate)
        with tempfile.TemporaryDirectory() as temporary:
            path = self.write_payload(payload, temporary)
            with self.assertRaises(crosswalk_v2.CrosswalkV2Error):
                crosswalk_v2.classify_execution_v2(
                    {
                        "origin": "candidate",
                        "reason_code": "candidate_timeout",
                    },
                    path,
                )

    def test_raw_fact_and_stored_decision_require_exact_keys(self) -> None:
        invalid_facts = (
            {"origin": "candidate"},
            {
                "origin": "candidate",
                "reason_code": "candidate_timeout",
                "expected_decision": PRIMARY_TIMEOUT,
            },
            {"origin": "candidate", "reason_code": True},
        )
        for raw_fact in invalid_facts:
            with self.subTest(raw_fact=raw_fact):
                with self.assertRaises(crosswalk_v2.CrosswalkV2Error):
                    crosswalk_v2.classify_execution_v2(
                        raw_fact,
                        CROSSWALK,
                    )

        raw = {
            "origin": "candidate",
            "reason_code": "candidate_timeout",
        }
        with self.assertRaises(crosswalk_v2.CrosswalkV2Error):
            crosswalk_v2.validate_stored_decision_v2(
                raw,
                {**PRIMARY_TIMEOUT, "producer_status": "pass"},
                CROSSWALK,
            )

    def test_stored_decision_drift_and_candidate_laundering_fail_closed(
        self,
    ) -> None:
        raw = {
            "origin": "candidate",
            "reason_code": "candidate_timeout",
        }
        accepted = crosswalk_v2.validate_stored_decision_v2(
            raw,
            PRIMARY_TIMEOUT,
            CROSSWALK,
        )
        self.assertEqual(accepted.to_json(), PRIMARY_TIMEOUT)

        drifted = dict(PRIMARY_TIMEOUT)
        drifted["trial_status"] = "agent_error"
        with self.assertRaisesRegex(
            crosswalk_v2.CrosswalkV2Error,
            "stored Decision",
        ):
            crosswalk_v2.validate_stored_decision_v2(
                raw,
                drifted,
                CROSSWALK,
            )

        with self.assertRaises(crosswalk_v2.CrosswalkV2Error):
            crosswalk_v2.validate_stored_decision_v2(
                raw,
                LAUNCHER_REPLACEMENT,
                CROSSWALK,
            )

    def test_v1_relabel_unknown_duplicate_missing_and_drifted_rows_fail(
        self,
    ) -> None:
        v1 = json.loads(
            (
                ROOT / "calibration" / "trial-crosswalk.yaml"
            ).read_text(encoding="utf-8")
        )
        v1["suite_generation"] = "ghb-calibration-v2-g4"

        invalid: dict[str, object] = {"v1_relabel": v1}
        unknown_top = self.payload()
        unknown_top["producer_status"] = "pass"
        invalid["unknown_top"] = unknown_top
        missing = self.payload()
        missing["provenance_rows"].pop()
        invalid["missing_row"] = missing
        duplicate = self.payload()
        duplicate["provenance_rows"].append(
            copy.deepcopy(duplicate["provenance_rows"][0])
        )
        invalid["duplicate_row"] = duplicate
        unknown_row = self.payload()
        unknown_row["provenance_rows"][0]["expected"] = "pass"
        invalid["unknown_row_key"] = unknown_row
        drifted = self.payload()
        drifted["provenance_rows"][0]["decision"] = PRIMARY_AGENT_ERROR
        invalid["decision_drift"] = drifted

        with tempfile.TemporaryDirectory() as temporary:
            for name, payload in invalid.items():
                with self.subTest(name=name):
                    path = self.write_payload(payload, temporary)
                    with self.assertRaises(
                        crosswalk_v2.CrosswalkV2Error
                    ):
                        crosswalk_v2.load_crosswalk_v2(path)


if __name__ == "__main__":
    unittest.main()
