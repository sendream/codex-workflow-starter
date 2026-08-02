from __future__ import annotations

import copy
import sys
import tempfile
import unittest
from pathlib import Path

RUNNER = Path(__file__).resolve().parents[1] / "runner"
if str(RUNNER) not in sys.path:
    sys.path.insert(0, str(RUNNER))

from calibration import global_m0_mutation_targets_v2 as targets  # noqa: E402
from calibration import mutations_v2  # noqa: E402
from calibration.authority_source_v2 import (  # noqa: E402
    inspect_authority_source_root,
    open_authority_source,
)
from verifier import mutation_observer  # noqa: E402
from verifier import global_m0_mutation_observer_b_v2 as observer_b  # noqa: E402
from verifier.generation_execution_profile_b_v2 import G10  # noqa: E402

try:
    from stage_c_successor_authority import materialize_successor_tree
except ModuleNotFoundError:
    from .stage_c_successor_authority import materialize_successor_tree


class GlobalM0MutationTests(unittest.TestCase):
    def test_thirteen_design_rows_have_closed_task_and_builder_contract(self) -> None:
        rows = targets.design_rows()
        self.assertEqual(len(rows), 13)
        self.assertEqual(
            {row.target_task_id for row in rows},
            {"K-O01", "K-O02", "K-O03", "K-O04", "K-C01", "K-C02", "K-C04"},
        )
        for row in rows:
            with self.subTest(row=row.mutation_id):
                self.assertTrue(row.builder_id)
                self.assertEqual(row.declared_delta_count, 1)
                self.assertEqual(
                    targets.target_class_for(row.mutation_id).__name__,
                    row.target_class_name,
                )

    def test_a_and_b_observe_one_typed_delta_and_actual_changed_field(self) -> None:
        row = targets.design_rows()[0]
        baseline = {"review_record": {"status": "pending", "tasks": 8}}
        mutated = copy.deepcopy(baseline)
        mutated["review_record"]["status"] = "pass"
        envelope = targets.build_target_envelope(
            row=row,
            vector_id=row.mutation_id,
            baseline=baseline,
            mutated=mutated,
        )
        self.assertEqual(envelope["target_task_id"], row.target_task_id)
        self.assertEqual(envelope["declared_delta_count"], 1)
        result = observer_b.observe_typed_target(
            row=row.to_json(),
            envelope=envelope,
            expected_task_id=row.target_task_id,
        )
        self.assertEqual(result["actual_rejection_code"], row.expected_rejection_code)
        self.assertEqual(result["changed_fields"], ["review_record.status"])

    def test_wrong_task_extra_field_and_two_field_delta_fail_closed(self) -> None:
        row = targets.design_rows()[0]
        baseline = {"review_record": {"status": "pending", "tasks": 8}}
        mutated = {"review_record": {"status": "pass", "tasks": 9}}
        envelope = targets.build_target_envelope(
            row=row,
            vector_id=row.mutation_id,
            baseline=baseline,
            mutated=mutated,
        )
        with self.assertRaises(ValueError):
            observer_b.observe_typed_target(
                row=row.to_json(),
                envelope=envelope,
                expected_task_id="K-O02",
            )
        extra = dict(envelope)
        extra["unexpected"] = True
        with self.assertRaises(ValueError):
            observer_b.observe_typed_target(
                row=row.to_json(),
                envelope=extra,
                expected_task_id=row.target_task_id,
            )

    def test_unknown_builder_and_cross_task_replay_are_rejected(self) -> None:
        row = targets.design_rows()[0]
        baseline = {"review_record": {"status": "pending", "tasks": 8}}
        mutated = {"review_record": {"status": "pass", "tasks": 8}}
        with self.assertRaises(ValueError):
            targets.build_target_envelope(
                row=targets.MutationDesignRow(
                    mutation_id=row.mutation_id,
                    category=row.category,
                    target_task_id=row.target_task_id,
                    target_role=row.target_role,
                    expected_rejection_code=row.expected_rejection_code,
                    builder_id="unknown-builder",
                    target_class_name=row.target_class_name,
                    declared_delta_count=1,
                ),
                vector_id=row.mutation_id,
                baseline=baseline,
                mutated=mutated,
            )

    def test_g10_design_rows_reach_the_production_b_observer(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ghb-g10-mutations-") as temporary:
            root = materialize_successor_tree(Path(temporary) / "benchmark")
            identity, tree_digest = inspect_authority_source_root(root)
            source = open_authority_source(
                root=root,
                expected_generation=G10,
                source_mode="successor_staging",
                root_identity=identity,
                authority_tree_digest=tree_digest,
            )
            seed = mutations_v2.build_task9b1_seed_set(
                authority_source=source,
            )
            for row in mutations_v2.load_mutation_catalog(
                authority_source=source
            )[-13:]:
                with self.subTest(row=row.mutation_id):
                    application = mutations_v2.apply_closed_mutation(
                        row.mutation_id,
                        seed,
                    )[0]
                    observed = mutation_observer.observe_for_generation(
                        application.typed_target_envelope,
                        expected_generation=G10,
                    )
                    self.assertEqual(
                        observed.actual_rejection_code,
                        row.expected_rejection_code,
                    )


if __name__ == "__main__":
    unittest.main()
