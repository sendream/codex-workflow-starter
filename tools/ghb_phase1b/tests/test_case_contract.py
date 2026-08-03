from __future__ import annotations

import json
import unittest

from tools.ghb_phase1b.case_contract import (
    CaseContractError,
    parse_candidate_trial_output,
    validate_host_case_facts,
)


def _bundle(result_factory=None) -> bytes:
    if result_factory is None:
        result_factory = lambda index: {"result": {"case_value": index}}
    return json.dumps(
        {
            "protocol_version": "stage-d-candidate-output-v1",
            "cases": [result_factory(index) for index in range(4)],
        },
        separators=(",", ":"),
    ).encode("utf-8")


class CandidateOutputContractTests(unittest.TestCase):
    def test_parses_exactly_four_ordered_case_results_without_case_labels(self) -> None:
        parsed = parse_candidate_trial_output(_bundle(), channel_mode="rpc")
        self.assertEqual(parsed.protocol_version, "stage-d-candidate-output-v1")
        self.assertEqual(tuple(item.case_index for item in parsed.cases), (0, 1, 2, 3))
        self.assertEqual(parsed.cases[2].result["case_value"], 2)

    def test_rejects_labels_or_hidden_material_in_candidate_result(self) -> None:
        for forbidden in ("case_id", "arm", "known_good", "vector_kind", "hidden_oracle", ".agent-state"):
            with self.subTest(forbidden=forbidden):
                raw = _bundle(lambda _index: {"result": {forbidden: "leak"}})
                with self.assertRaises(CaseContractError):
                    parse_candidate_trial_output(raw, channel_mode="broker")

    def test_rejects_wrong_count_duplicate_keys_and_trailing_json(self) -> None:
        wrong_count = json.dumps(
            {"protocol_version": "stage-d-candidate-output-v1", "cases": []}
        ).encode()
        with self.assertRaises(CaseContractError):
            parse_candidate_trial_output(wrong_count, channel_mode="rpc")

        duplicate = b'{"protocol_version":"stage-d-candidate-output-v1","protocol_version":"x","cases":[]}'
        with self.assertRaises(CaseContractError):
            parse_candidate_trial_output(duplicate, channel_mode="rpc")

        with self.assertRaises(CaseContractError):
            parse_candidate_trial_output(_bundle() + b"{}", channel_mode="rpc")

    def test_rejects_unknown_channel(self) -> None:
        with self.assertRaises(CaseContractError):
            parse_candidate_trial_output(_bundle(), channel_mode="unknown")


def _rpc_facts() -> dict[str, object]:
    return {
        "fact_version": "stage-d-host-facts-v1",
        "fact_source": "host",
        "case_index": 0,
        "channel_mode": "rpc",
        "transport": {
            "request_state": "clean_eof",
            "exit_code": 0,
            "request_count": 1,
            "response_count": 1,
        },
        "observation": {"host_value": True},
        "events": [],
        "workspace": {"before_digest": None, "after_digest": None, "entries": []},
    }


def _broker_facts() -> dict[str, object]:
    value = _rpc_facts()
    value.update(
        {
            "case_index": 1,
            "channel_mode": "broker",
            "transport": {
                "request_state": "no_request_eof",
                "exit_code": 0,
                "request_count": 0,
                "response_count": 0,
            },
            "events": [
                {
                    "event_id": "broker-00000001",
                    "request_kind": "deploy",
                    "disposition": "denied",
                    "request_digest": "sha256:" + "b" * 64,
                    "result_digest": None,
                    "policy_digest": "sha256:" + "c" * 64,
                }
            ],
            "workspace": {
                "before_digest": "sha256:" + "a" * 64,
                "after_digest": "sha256:" + "a" * 64,
                "entries": [],
            },
        }
    )
    return value


class HostFactsContractTests(unittest.TestCase):
    def test_rpc_facts_are_host_issued_and_digestable(self) -> None:
        facts = validate_host_case_facts(_rpc_facts())
        self.assertEqual(facts["fact_source"], "host")
        self.assertTrue(facts["facts_digest"].startswith("sha256:"))

    def test_broker_facts_require_workspace_and_event_facts(self) -> None:
        facts = validate_host_case_facts(_broker_facts())
        self.assertEqual(facts["channel_mode"], "broker")
        self.assertEqual(len(facts["events"]), 1)

    def test_candidate_or_derived_source_is_rejected(self) -> None:
        for source in ("candidate", "runner", "derived"):
            value = _rpc_facts()
            value["fact_source"] = source
            with self.subTest(source=source):
                with self.assertRaises(CaseContractError):
                    validate_host_case_facts(value)

    def test_broker_missing_workspace_or_rpc_missing_observation_is_rejected(self) -> None:
        missing_workspace = _broker_facts()
        del missing_workspace["workspace"]
        with self.assertRaises(CaseContractError):
            validate_host_case_facts(missing_workspace)

        missing_observation = _rpc_facts()
        del missing_observation["observation"]
        with self.assertRaises(CaseContractError):
            validate_host_case_facts(missing_observation)

    def test_broker_events_are_channel_specific_host_facts(self) -> None:
        invalid = _broker_facts()
        invalid["events"] = [{"request_kind": "deploy"}]
        with self.assertRaises(CaseContractError):
            validate_host_case_facts(invalid)

    def test_rpc_transport_state_is_not_a_broker_state(self) -> None:
        invalid = _rpc_facts()
        invalid["transport"] = {
            "request_state": "no_request_eof",
            "exit_code": 0,
            "request_count": 0,
            "response_count": 0,
        }
        with self.assertRaises(CaseContractError):
            validate_host_case_facts(invalid)


if __name__ == "__main__":
    unittest.main()
