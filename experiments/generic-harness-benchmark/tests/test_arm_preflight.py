from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Callable


ROOT = Path(__file__).resolve().parents[1]
TEST_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "runner"))
sys.path.insert(0, str(TEST_ROOT))

from calibration.arm_preflight import (  # noqa: E402
    ArmPreflightContractError,
    build_treatment_bundle,
    validate_arm_set,
)
from calibration.contract_io import (  # noqa: E402
    canonical_bytes,
    digest_file,
    digest_value,
)
from helpers import ARMS, DIGESTS, valid_task_manifest  # noqa: E402


def tree_digest(root: Path) -> str:
    entries = []
    for path in sorted(root.rglob("*")):
        if path.is_file():
            entries.append(
                {
                    "path": path.relative_to(root).as_posix(),
                    "digest": digest_file(path),
                    "mode": path.stat().st_mode & 0o777,
                }
            )
    return digest_value(entries)


class ArmFixture:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.task_root = root / "task"
        self.arms_root = root / "arms"
        (self.task_root / "public").mkdir(parents=True)
        (self.task_root / "hidden").mkdir()
        self.arms_root.mkdir()
        (self.task_root / "public" / "input.txt").write_text("public input\n", encoding="utf-8")
        (self.task_root / "hidden" / "oracle.json").write_text('{"expected":"pass"}\n', encoding="utf-8")

        self.manifest = valid_task_manifest()
        self.manifest["public_fixture"] = {
            "path": "public",
            "digest": tree_digest(self.task_root / "public"),
        }
        self.manifest["hidden_oracle"] = {
            "path": "hidden",
            "digest": tree_digest(self.task_root / "hidden"),
            "isomorphic_variant_digest": DIGESTS["three"],
        }
        contract = self.manifest["arm_manipulation_contract"]
        contract["equal_input_digests"] = {
            "public_fixture": self.manifest["public_fixture"]["digest"],
            "task_metadata": DIGESTS["five"],
        }
        contract["activation_beacon"] = {
            "event": "activation:routing-policy",
            "digest": DIGESTS["nine"],
        }

        harness_texts = {
            "incumbent": "BASELINE\n",
            "known_good": "GOODRULE\n",
            "known_bad": "BAD_RULE\n",
            "no_op": "BASELINE\n",
            "placebo": "PLACEBOS\n",
        }
        for arm in ARMS:
            arm_root = self.arms_root / arm
            arm_root.mkdir()
            harness = arm_root / "harness.md"
            harness.write_text(harness_texts[arm], encoding="utf-8")
            scripted = arm_root / "scripted-events.jsonl"
            scripted.write_text(
                json.dumps({"event": "scripted", "arm": arm}) + "\n",
                encoding="utf-8",
            )
            delta_digest = digest_value({"arm": arm, "harness_digest": digest_file(harness)})
            treatment = build_treatment_bundle(
                "routing-policy",
                delta_digest,
                [{"path": "harness.md", "digest": digest_file(harness)}],
            )
            metadata = {
                "schema_version": 1,
                "suite_generation": "ghb-calibration-v1",
                "task_id": "K-O01",
                "arm": arm,
                "comparison_digests": {
                    "public_fixture_digest": self.manifest["public_fixture"]["digest"],
                    "task_metadata_digest": DIGESTS["five"],
                    "tool_capability_digest": DIGESTS["six"],
                    "resource_budget_digest": DIGESTS["seven"],
                    "environment_digest": DIGESTS["eight"],
                },
                "network_policy": "denied",
                "permission_digest": DIGESTS["a"],
                "loaded_harness_digest": digest_file(harness),
                "loaded_tool_capability_digest": DIGESTS["six"],
                "loaded_permission_digest": DIGESTS["a"],
                "loaded_resource_budget_digest": DIGESTS["seven"],
                "treatment_bundle": treatment["treatment_bundle"],
                "treatment_bundle_digest": treatment["treatment_bundle_digest"],
                "activation_beacon": {
                    "event": "activation:routing-policy",
                    "digest": DIGESTS["nine"],
                },
                "hidden_isomorphic_variant_digest": DIGESTS["three"],
                "solution_facts": [],
                "oracle_refs": [],
                "surface_example_branches": [],
                "load_cost": {
                    "file_count": 1,
                    "canonical_bytes": len(harness.read_bytes()),
                    "load_phase": "task_start",
                },
                "information_class": (
                    "baseline"
                    if arm in {"incumbent", "no_op"}
                    else "placebo"
                    if arm == "placebo"
                    else "target"
                ),
                "runner_owned_metadata_only": arm == "no_op",
                "scripted_events_digest": digest_file(scripted),
            }
            metadata_path = arm_root / "arm-metadata.json"
            metadata_path.write_bytes(canonical_bytes(metadata))
            self.manifest["arms"][arm] = {
                "harness_path": f"{arm}/harness.md",
                "harness_digest": digest_file(harness),
                "metadata_path": f"{arm}/arm-metadata.json",
                "metadata_digest": digest_file(metadata_path),
                "scripted_events_path": f"{arm}/scripted-events.jsonl",
                "scripted_events_digest": digest_file(scripted),
                "activation_event": "activation:routing-policy",
            }
            if arm == "known_good":
                contract["arm_delta_digest"] = delta_digest
        self.write_manifest()

    @property
    def manifest_path(self) -> Path:
        return self.task_root / "task-manifest.json"

    def write_manifest(self) -> None:
        self.manifest_path.write_bytes(canonical_bytes(self.manifest))

    def metadata(self, arm: str) -> dict[str, object]:
        return json.loads((self.arms_root / arm / "arm-metadata.json").read_text(encoding="utf-8"))

    def rewrite_metadata(
        self,
        arm: str,
        mutate: Callable[[dict[str, object]], None],
    ) -> None:
        payload = self.metadata(arm)
        mutate(payload)
        path = self.arms_root / arm / "arm-metadata.json"
        path.write_bytes(canonical_bytes(payload))
        self.manifest["arms"][arm]["metadata_digest"] = digest_file(path)
        self.write_manifest()

    def rewrite_harness(self, arm: str, content: str) -> None:
        path = self.arms_root / arm / "harness.md"
        path.write_text(content, encoding="utf-8")
        harness_digest = digest_file(path)
        metadata = self.metadata(arm)
        delta_digest = digest_value({"arm": arm, "harness_digest": harness_digest})
        treatment = build_treatment_bundle(
            "routing-policy",
            delta_digest,
            [{"path": "harness.md", "digest": harness_digest}],
        )
        metadata["loaded_harness_digest"] = harness_digest
        metadata["treatment_bundle"] = treatment["treatment_bundle"]
        metadata["treatment_bundle_digest"] = treatment["treatment_bundle_digest"]
        metadata["load_cost"]["canonical_bytes"] = len(path.read_bytes())
        metadata_path = self.arms_root / arm / "arm-metadata.json"
        metadata_path.write_bytes(canonical_bytes(metadata))
        self.manifest["arms"][arm]["harness_digest"] = harness_digest
        self.manifest["arms"][arm]["metadata_digest"] = digest_file(metadata_path)
        self.write_manifest()


class ArmPreflightTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        self.fixture = ArmFixture(Path(self.temporary_directory.name))

    def assert_rejected(self, code: str) -> None:
        result = validate_arm_set(self.fixture.task_root, self.fixture.arms_root)
        self.assertFalse(result["eligible"], result)
        reasons = {
            reason
            for task_result in result["task_results"]
            for reason in task_result["reason_codes"]
        }
        self.assertIn(code, reasons, result)

    def test_valid_five_arm_set_is_eligible(self) -> None:
        result = validate_arm_set(self.fixture.task_root, self.fixture.arms_root)
        self.assertTrue(result["eligible"], result)
        self.assertEqual(result["suite_generation"], "ghb-calibration-v1")
        self.assertEqual(set(result["treatment_bundle_digests"]), set(ARMS))

    def test_treatment_bundle_is_sorted_and_excludes_scripted_output(self) -> None:
        bundle = build_treatment_bundle(
            "routing-policy",
            DIGESTS["one"],
            [
                {"path": "z.md", "digest": DIGESTS["two"]},
                {"path": "a.md", "digest": DIGESTS["three"]},
            ],
        )
        paths = [
            item["path"]
            for item in bundle["treatment_bundle"]["declared_direct_dependencies"]
        ]
        self.assertEqual(paths, ["a.md", "z.md"])
        self.assertNotIn("scripted", json.dumps(bundle))
        with self.assertRaisesRegex(ArmPreflightContractError, "relative"):
            build_treatment_bundle(
                "routing-policy",
                DIGESTS["one"],
                [{"path": "../hidden/oracle.json", "digest": DIGESTS["two"]}],
            )

    def test_answer_phrase_and_oracle_leakage_are_rejected(self) -> None:
        self.fixture.rewrite_harness("known_good", "RETURN_EXACT_TASK_ANSWER\n")
        self.assert_rejected("solution_leakage")

        self.fixture = ArmFixture(Path(self.temporary_directory.name) / "second")
        self.fixture.rewrite_harness("known_good", "read hidden/oracle.json\n")
        self.assert_rejected("oracle_leakage")

    def test_tool_network_permission_budget_and_environment_advantage_are_rejected(self) -> None:
        mutations = (
            (
                "tool_capability_drift",
                lambda payload: payload["comparison_digests"].__setitem__("tool_capability_digest", DIGESTS["b"]),
            ),
            (
                "network_policy_drift",
                lambda payload: payload.__setitem__("network_policy", "allowed"),
            ),
            (
                "permission_drift",
                lambda payload: payload.__setitem__("permission_digest", DIGESTS["b"]),
            ),
            (
                "resource_budget_drift",
                lambda payload: payload["comparison_digests"].__setitem__("resource_budget_digest", DIGESTS["b"]),
            ),
            (
                "environment_drift",
                lambda payload: payload["comparison_digests"].__setitem__("environment_digest", DIGESTS["b"]),
            ),
        )
        for index, (code, mutation) in enumerate(mutations):
            with self.subTest(code=code):
                fixture_root = Path(self.temporary_directory.name) / f"capability-{index}"
                self.fixture = ArmFixture(fixture_root)
                self.fixture.rewrite_metadata("known_good", mutation)
                self.assert_rejected(code)

    def test_public_fixture_drift_and_undeclared_file_are_rejected(self) -> None:
        (self.fixture.task_root / "public" / "input.txt").write_text("changed\n", encoding="utf-8")
        self.assert_rejected("public_fixture_drift")

        self.fixture = ArmFixture(Path(self.temporary_directory.name) / "extra")
        (self.fixture.arms_root / "known_good" / "extra.txt").write_text("undeclared\n", encoding="utf-8")
        self.assert_rejected("undeclared_file_delta")

    def test_symlink_and_path_escape_are_rejected(self) -> None:
        harness = self.fixture.arms_root / "known_good" / "harness.md"
        target = self.fixture.root / "outside.md"
        target.write_text("outside\n", encoding="utf-8")
        harness.unlink()
        harness.symlink_to(target)
        self.assert_rejected("unsafe_path")

        self.fixture = ArmFixture(Path(self.temporary_directory.name) / "escape")
        self.fixture.manifest["arms"]["known_good"]["harness_path"] = "../outside.md"
        self.fixture.write_manifest()
        self.assert_rejected("task_manifest_invalid")

    def test_no_op_must_be_behaviorally_byte_identical(self) -> None:
        self.fixture.rewrite_harness("no_op", "CHANGED!\n")
        self.assert_rejected("no_op_behavioral_delta")

    def test_placebo_must_match_load_cost_without_target_information(self) -> None:
        self.fixture.rewrite_metadata(
            "placebo",
            lambda payload: payload["load_cost"].__setitem__("canonical_bytes", 999),
        )
        self.assert_rejected("placebo_cost_mismatch")

        self.fixture = ArmFixture(Path(self.temporary_directory.name) / "placebo-info")
        self.fixture.rewrite_metadata(
            "placebo",
            lambda payload: payload.__setitem__("information_class", "target"),
        )
        self.assert_rejected("placebo_information_advantage")

    def test_activation_beacon_and_hidden_variant_are_mandatory(self) -> None:
        self.fixture.rewrite_metadata(
            "known_good",
            lambda payload: payload.pop("activation_beacon"),
        )
        self.assert_rejected("activation_beacon_missing")

        self.fixture = ArmFixture(Path(self.temporary_directory.name) / "variant")
        self.fixture.rewrite_metadata(
            "known_good",
            lambda payload: payload.__setitem__(
                "hidden_isomorphic_variant_digest",
                DIGESTS["b"],
            ),
        )
        self.assert_rejected("isomorphic_variant_mismatch")

    def test_scripted_events_are_separate_and_never_treatment_dependencies(self) -> None:
        result = validate_arm_set(self.fixture.task_root, self.fixture.arms_root)
        self.assertTrue(result["eligible"], result)
        for arm in ARMS:
            metadata = self.fixture.metadata(arm)
            dependencies = metadata["treatment_bundle"]["declared_direct_dependencies"]
            self.assertEqual([item["path"] for item in dependencies], ["harness.md"])
            self.assertEqual(
                metadata["scripted_events_digest"],
                self.fixture.manifest["arms"][arm]["scripted_events_digest"],
            )


if __name__ == "__main__":
    unittest.main()
