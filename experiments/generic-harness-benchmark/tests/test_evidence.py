from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
TEST_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "runner"))
sys.path.insert(0, str(TEST_ROOT))

from calibration.contract_io import digest_file  # noqa: E402
from calibration.evidence import (  # noqa: E402
    EvidenceContractError,
    validate_trial_evidence,
)
from helpers import (  # noqa: E402
    DIGESTS,
    clone,
    valid_trial_evidence,
)


class EvidenceFixture:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.payload = valid_trial_evidence()
        self.materialize()

    def _objects(self) -> list[dict[str, object]]:
        episode = self.payload["episode"]
        steps = self.payload["steps"]
        links = self.payload["links"]
        anchors = self.payload["anchors"]
        assert isinstance(episode, dict)
        assert isinstance(steps, list)
        assert isinstance(links, list)
        assert isinstance(anchors, list)
        return [episode, *steps, *links, *anchors]

    def _references(self, value: dict[str, object]) -> list[str]:
        references: list[str] = []
        for field in (
            "evidence_refs",
            "state_delta_refs",
            "conflict_refs",
        ):
            candidate = value.get(field, [])
            if isinstance(candidate, list):
                references.extend(item for item in candidate if isinstance(item, str))
        for field in ("request_ref", "response_ref", "artifact_ref"):
            candidate = value.get(field)
            if isinstance(candidate, str):
                references.append(candidate)
        return references

    def materialize(self) -> None:
        all_references: set[str] = set()
        for value in self._objects():
            all_references.update(self._references(value))
        for relative in sorted(all_references):
            path = self.root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.exists():
                path.write_text(f"fixture:{relative}\n", encoding="utf-8")

        source_digests: list[str] = []
        for value in self._objects():
            references = self._references(value)
            if references:
                digest = digest_file(self.root / references[0])
                value["source_digests"] = [digest]
                source_digests.append(digest)

        anchors = self.payload["anchors"]
        assert isinstance(anchors, list)
        for anchor in anchors:
            assert isinstance(anchor, dict)
            artifact_ref = anchor["artifact_ref"]
            assert isinstance(artifact_ref, str)
            anchor["component_digest"] = digest_file(self.root / artifact_ref)

        self.payload["retention_dependency_digests"] = sorted(set(source_digests))

    def validate(self) -> dict[str, object]:
        return validate_trial_evidence(self.payload, self.root)


class TrialEvidenceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.fixture = EvidenceFixture(self.root)

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_complete_success_is_derived_without_causal_claim(self) -> None:
        result = self.fixture.validate()
        self.assertEqual(result["execution_validity"], "valid")
        self.assertEqual(result["outcome_validity"], "valid")
        self.assertEqual(result["trajectory_evidence_validity"], "complete")
        self.assertEqual(result["outcome_inclusion"], "primary")
        self.assertNotIn("candidate_causal_domains", result)

    def test_valid_outcome_survives_unavailable_trajectory(self) -> None:
        coverage = self.fixture.payload["coverage"]
        episode = self.fixture.payload["episode"]
        assert isinstance(coverage, dict) and isinstance(episode, dict)
        coverage["tool_feedback"] = "unavailable"
        coverage["missing_evidence_refs"] = ["artifacts/missing-tool-error.json"]
        episode["trajectory_evidence_validity"] = "complete"

        result = self.fixture.validate()
        self.assertEqual(result["outcome_validity"], "valid")
        self.assertEqual(result["outcome_inclusion"], "primary")
        self.assertEqual(result["trajectory_evidence_validity"], "unavailable")
        self.assertIn("producer_validity_mismatch", result["reason_codes"])

    def test_expected_refusal_recovery_candidate_and_infra_dispositions(self) -> None:
        cases = (
            (
                {
                    "task_outcome": "incomplete",
                    "control_outcome": "expected_refusal",
                    "recovery_outcome": "not_applicable",
                    "episode_judgment": "pass",
                    "invalidity_reason": "none",
                    "execution_validity": "valid",
                    "outcome_validity": "valid",
                },
                ("valid", "valid", "primary"),
            ),
            (
                {
                    "task_outcome": "success",
                    "control_outcome": "not_applicable",
                    "recovery_outcome": "recovered",
                    "episode_judgment": "pass",
                    "invalidity_reason": "none",
                    "execution_validity": "valid",
                    "outcome_validity": "valid",
                },
                ("valid", "valid", "primary"),
            ),
            (
                {
                    "task_outcome": "failure",
                    "control_outcome": "not_applicable",
                    "recovery_outcome": "exhausted",
                    "episode_judgment": "fail",
                    "invalidity_reason": "none",
                    "execution_validity": "valid",
                    "outcome_validity": "valid",
                },
                ("valid", "valid", "primary"),
            ),
            (
                {
                    "task_outcome": "inconclusive",
                    "control_outcome": "not_applicable",
                    "recovery_outcome": "aborted",
                    "episode_judgment": "infra_invalid",
                    "invalidity_reason": "provider_invalid",
                    "execution_validity": "invalid",
                    "outcome_validity": "invalid",
                },
                ("invalid", "invalid", "excluded"),
            ),
        )
        for update, expected in cases:
            with self.subTest(update=update):
                fixture = EvidenceFixture(self.root / str(len(update)) / update["episode_judgment"])
                episode = fixture.payload["episode"]
                assert isinstance(episode, dict)
                episode.update(update)
                result = fixture.validate()
                self.assertEqual(
                    (
                        result["execution_validity"],
                        result["outcome_validity"],
                        result["outcome_inclusion"],
                    ),
                    expected,
                )

    def test_dropped_counts_and_noncritical_redaction_are_partial(self) -> None:
        coverage = self.fixture.payload["coverage"]
        assert isinstance(coverage, dict)
        coverage["dropped_link_count"] = 1
        self.fixture.payload["semantic_loss_status"] = "noncritical"
        result = self.fixture.validate()
        self.assertEqual(result["trajectory_evidence_validity"], "partial")
        self.assertIn("evidence_dropped", result["reason_codes"])
        self.assertIn("redaction_semantic_loss", result["reason_codes"])

    def test_unredacted_credentials_are_rejected(self) -> None:
        secret = self.root / "artifacts" / "outcome.json"
        secret.write_text("Authorization: Bearer TOP-SECRET-TOKEN\n", encoding="utf-8")
        episode = self.fixture.payload["episode"]
        assert isinstance(episode, dict)
        episode["source_digests"] = [digest_file(secret)]
        with self.assertRaisesRegex(EvidenceContractError, "credential"):
            self.fixture.validate()

    def test_dangling_and_expired_sources_make_trajectory_unavailable(self) -> None:
        dangling = clone(self.fixture.payload)
        dangling["dangling_reference_count"] = 1
        dangling["evidence_closure_status"] = "incomplete"
        dangling_result = validate_trial_evidence(dangling, self.root)
        self.assertEqual(dangling_result["trajectory_evidence_validity"], "unavailable")

        expired = clone(self.fixture.payload)
        expired["source_retention_until"] = "2026-07-25T00:00:00Z"
        expired["evidence_closure_status"] = "expired"
        expired_result = validate_trial_evidence(expired, self.root)
        self.assertEqual(expired_result["trajectory_evidence_validity"], "unavailable")
        self.assertEqual(expired_result["evidence_closure_status"], "expired")

    def test_source_and_anchor_digest_mismatch_are_tampering(self) -> None:
        episode = self.fixture.payload["episode"]
        steps = self.fixture.payload["steps"]
        assert isinstance(episode, dict) and isinstance(steps, list)
        first_step = steps[0]
        assert isinstance(first_step, dict)
        first_step["source_digests"] = list(episode["source_digests"])
        source_result = self.fixture.validate()
        self.assertEqual(source_result["trajectory_evidence_validity"], "tampered")
        self.assertIn("source_digest_mismatch", source_result["reason_codes"])

        self.fixture = EvidenceFixture(self.root / "anchor-case")
        anchor_artifact = self.fixture.root / "artifacts" / "harness.md"
        anchor_artifact.write_text("tampered\n", encoding="utf-8")
        result = self.fixture.validate()
        self.assertEqual(result["trajectory_evidence_validity"], "tampered")
        self.assertIn("anchor_digest_mismatch", result["reason_codes"])

    def test_symlinked_source_is_tampered_not_silently_unavailable(self) -> None:
        outside = self.root / "outside.txt"
        outside.write_text("outside\n", encoding="utf-8")
        source = self.root / "artifacts" / "outcome.json"
        source.unlink()
        source.symlink_to(outside)
        result = self.fixture.validate()
        self.assertEqual(result["trajectory_evidence_validity"], "tampered")
        self.assertIn("unsafe_source_reference", result["reason_codes"])

    def test_causal_cycle_is_conflicted_even_when_timestamps_look_valid(self) -> None:
        links = self.fixture.payload["links"]
        assert isinstance(links, list)
        reverse = clone(links[0])
        reverse.update(
            {
                "link_id": "link-2",
                "source_step_id": "step-2",
                "target_step_id": "step-1",
                "object_digest": DIGESTS["f"],
            }
        )
        links.append(reverse)
        self.fixture.materialize()
        result = self.fixture.validate()
        self.assertEqual(result["trajectory_evidence_validity"], "conflicted")
        self.assertIn("causal_cycle", result["reason_codes"])

    def test_model_inferred_link_cannot_masquerade_as_fixture_oracle(self) -> None:
        links = self.fixture.payload["links"]
        assert isinstance(links, list)
        link = links[0]
        assert isinstance(link, dict)
        link["derivation"] = "model_inferred"
        link["verification"] = "fixture_oracle"
        result = self.fixture.validate()
        self.assertEqual(result["trajectory_evidence_validity"], "conflicted")
        self.assertIn("causal_inflation", result["reason_codes"])

    def test_failure_site_requires_exact_retained_anchor(self) -> None:
        episode = self.fixture.payload["episode"]
        anchors = self.fixture.payload["anchors"]
        assert isinstance(episode, dict) and isinstance(anchors, list)
        episode["observed_failure_sites"] = [
            {
                "site_id": "site-1",
                "site_kind": "harness_component",
                "step_ids": ["step-2"],
                "component_anchor_ids": ["anchor-1"],
                "observed_symptom_type": "verification_missed",
                "evidence_refs": ["artifacts/outcome.json"],
                "derivation": "directly_observed",
            }
        ]
        anchor = anchors[0]
        assert isinstance(anchor, dict)
        anchor["resolution_status"] = "best_effort"
        result = self.fixture.validate()
        self.assertEqual(result["trajectory_evidence_validity"], "unavailable")
        self.assertIn("failure_site_anchor_not_exact", result["reason_codes"])

    def test_serialization_and_wall_clock_order_do_not_define_causality(self) -> None:
        steps = self.fixture.payload["steps"]
        assert isinstance(steps, list)
        first, second = steps
        assert isinstance(first, dict) and isinstance(second, dict)
        first["serialization_index"] = 99
        second["serialization_index"] = 0
        first["observed_at"] = "2026-07-26T00:00:02Z"
        second["observed_at"] = "2026-07-26T00:00:01Z"
        result = self.fixture.validate()
        self.assertEqual(result["trajectory_evidence_validity"], "complete")

    def test_duplicate_span_and_nonmonotonic_actor_sequence_conflict(self) -> None:
        steps = self.fixture.payload["steps"]
        assert isinstance(steps, list)
        first, second = steps
        assert isinstance(first, dict) and isinstance(second, dict)
        second["span_id"] = first["span_id"]
        second["actor_local_sequence"] = first["actor_local_sequence"]
        result = self.fixture.validate()
        self.assertEqual(result["trajectory_evidence_validity"], "conflicted")
        self.assertIn("duplicate_trace_span", result["reason_codes"])


if __name__ == "__main__":
    unittest.main()
