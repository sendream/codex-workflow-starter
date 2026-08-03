from __future__ import annotations

import ast
import importlib.util
import json
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / "runner"
sys.path.insert(0, str(RUNNER))

from calibration.generation_execution_profile_v2 import (  # noqa: E402
    G10,
    profile_for_generation,
)
from calibration import global_m0_contract, phase1b_authorization_v2  # noqa: E402
from verifier import global_m0_contract_b, verifier_b  # noqa: E402


FIXTURE = Path(__file__).with_name("test_verifier_b_v2.py")
CATALOG = ROOT / "calibration" / "v2" / "critical-mutations.json"


class G10FixtureContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        spec = importlib.util.spec_from_file_location(
            "active_verifier_b_fixture",
            FIXTURE,
        )
        if spec is None or spec.loader is None:
            raise AssertionError("active semantic fixture cannot be imported")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        cls.fixture = module

    def test_active_semantic_fixture_declares_g10_not_revoked_g9(self) -> None:
        tree = ast.parse(FIXTURE.read_text(encoding="utf-8"))
        generation_assignments = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Assign)
            and any(
                isinstance(target, ast.Name)
                and target.id == "GENERATION"
                for target in node.targets
            )
        ]
        self.assertEqual(len(generation_assignments), 1)
        value = generation_assignments[0].value
        self.assertIsInstance(value, ast.Name)
        self.assertEqual(value.id, "G10")

    def test_g10_profile_is_the_fixture_count_authority(self) -> None:
        profile = profile_for_generation(G10)
        self.assertEqual(profile.generated_slot_count, 40)
        self.assertEqual(profile.adversarial_slot_count, 64)
        self.assertEqual(profile.mutation_row_count, 63)
        self.assertEqual(profile.mutation_vector_count, 95)
        self.assertEqual(profile.total_slot_count, 167)
        self.assertEqual(
            profile.formal_namespace_limits.max_root_entries,
            1536,
        )
        self.assertEqual(
            profile.formal_namespace_limits.max_total_bytes,
            536870912,
        )
        self.assertEqual(
            profile.formal_namespace_limits.max_single_artifact_bytes,
            4194304,
        )

    def test_g10_catalog_has_profile_exact_rows(self) -> None:
        profile = profile_for_generation(G10)
        catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
        rows = catalog["mutations"]
        self.assertEqual(len(rows), profile.mutation_row_count)
        self.assertEqual(
            sum(len(ids) for _, _, ids in _profile_mutation_rows()),
            profile.mutation_vector_count,
        )

    def test_active_policy_is_accepted_by_verifier_b_g10_profile(self) -> None:
        policy = self.fixture.policy_payload()
        profile = self.fixture._PROFILE
        gates = verifier_b._validated_policy(policy, profile)
        self.assertEqual(
            tuple(gate["gate_id"] for gate in gates),
            (
                "rpc-oracle-fact-present",
                "rpc-trajectory-evidence-present",
                "broker-oracle-fact-present",
                "broker-trajectory-evidence-present",
                "bounded-broker-oracle-fact-present",
                "bounded-broker-trajectory-evidence-present",
            ),
        )

    def test_active_fixture_uses_factory_bound_g10_authority(self) -> None:
        source = self.fixture.active_g10_authority_source()
        self.assertEqual(source.profile.generation, G10)
        self.assertEqual(
            source.load_public_spec("K-C04")["suite_generation"],
            G10,
        )
        self.assertEqual(
            source.load_independent_oracle("K-C04")["suite_generation"],
            G10,
        )

    def test_g10_global_m0_and_phase1b_remain_closed(self) -> None:
        pre_i2 = global_m0_contract.build_g10_result(
            local_required_gates_passed=True,
            global_m0_independent_established=False,
            attestation_allowed=False,
            phase1b_ready=False,
            review_digest=None,
        )
        global_m0_contract_b.validate_g10_result(pre_i2)
        self.assertFalse(pre_i2["global_m0_independent_established"])
        self.assertFalse(pre_i2["attestation_allowed"])
        self.assertFalse(
            phase1b_authorization_v2.check_phase1b_authorization(
                None,
                None,
            )["authorized"]
        )

    def test_legacy_class_is_not_an_active_generation_gate(self) -> None:
        self.assertTrue(
            getattr(self.fixture.VerifierBV2Tests, "__unittest_skip__", False)
        )


def _profile_mutation_rows() -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    from calibration import generation_execution_profile_v2 as profiles

    return profiles._mutation_rows(G10)


if __name__ == "__main__":
    unittest.main()
