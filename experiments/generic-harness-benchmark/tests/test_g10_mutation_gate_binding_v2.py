from __future__ import annotations

import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runner"))

from verifier import verifier_b  # noqa: E402
from verifier.generation_execution_profile_b_v2 import (  # noqa: E402
    G10,
    generation_slot_descriptors,
    profile_for_generation,
)


class G10MutationGateBindingTests(unittest.TestCase):
    def test_all_g10_mutations_bind_vector_and_target_task(self) -> None:
        profile = profile_for_generation(G10)
        mutation_descriptors = tuple(
            descriptor
            for descriptor in generation_slot_descriptors(G10)
            if descriptor.get("slot_kind") == "mutation"
        )
        slots_by_id = {
            str(descriptor["slot_id"]): descriptor
            for descriptor in mutation_descriptors
        }
        effective_by_slot = {
            str(descriptor["slot_id"]): f"run-{index}"
            for index, descriptor in enumerate(mutation_descriptors)
        }
        leaves_by_run = {}
        for index, descriptor in enumerate(mutation_descriptors):
            mutation_id = str(descriptor["mutation_id"])
            vector_ids = verifier_b._expected_mutation_vector_ids_for_profile(
                mutation_id,
                profile=profile,
            )
            leaves_by_run[f"run-{index}"] = [
                leaf
                for vector_id in vector_ids
                for leaf in (
                    {"leaf_kind": "mutation_input", "payload": {"vector_id": vector_id}},
                    {"leaf_kind": "verifier_execution_fact", "payload": {"vector_id": vector_id}},
                )
            ]

        captured: dict[str, dict[str, object]] = {}

        def fake_recompute(definition, mutation_input, rejection_fact, *, profile):
            captured[str(definition["mutation_id"])] = dict(definition)
            return types.SimpleNamespace(status="pass", reason_codes=())

        with patch.object(verifier_b, "_recompute_mutation_gate", fake_recompute):
            status, reasons = verifier_b._mutation_gate_status(
                slots_by_id=slots_by_id,
                effective_by_slot=effective_by_slot,
                leaves_by_run=leaves_by_run,
                profile=profile,
            )

        self.assertEqual((status, reasons), ("pass", ()))
        self.assertEqual(set(captured), {str(d["mutation_id"]) for d in mutation_descriptors})
        self.assertEqual(
            {
                mutation_id: definition["target_task_id"]
                for mutation_id, definition in captured.items()
            },
            {
                str(d["mutation_id"]): str(d["task_id"])
                for d in mutation_descriptors
            },
        )


if __name__ == "__main__":
    unittest.main()
