from __future__ import annotations

import copy
import unittest

from calibration.generation_execution_profile_v2 import (
    generation_execution_profile_value,
)
from calibration import run_artifact_contract_v2 as producer_contract
from verifier import run_artifact_contract_b_v2 as verifier_contract


G10 = "ghb-calibration-v2-g10"


def _observed_outcome(module, descriptor):
    required_roles = frozenset(
        artifact.required_fact_role
        for run in descriptor.run_instances
        for artifact in run.artifacts.values()
    )
    return module.RunOutcome(
        outcome_name=descriptor.outcome_name,
        observed_fact_roles=required_roles,
        observed_run_ids=tuple(
            run.run_id for run in descriptor.run_instances
        ),
    )


def _eligible_map(module, contract):
    return {
        slot_id: _observed_outcome(
            module,
            slot.outcomes[slot.eligible_outcome],
        )
        for slot_id, slot in contract.slots.items()
    }


def _held_semantics(contract, outcomes):
    runs = {}
    relations = []
    for slot_id, slot in contract.slots.items():
        descriptor = slot.outcomes[outcomes[slot_id].outcome_name]
        for run in descriptor.run_instances:
            runs[run.run_id] = {
                "task_id": slot.task_id,
                "attempt": run.attempt,
                "closure_disposition": run.closure_disposition,
                "artifact_fact_roles": {
                    artifact_id: artifact.required_fact_role
                    for artifact_id, artifact in run.artifacts.items()
                },
            }
        relations.extend(
            (
                relation.source_run_id,
                relation.replacement_run_id,
            )
            for relation in descriptor.replacement_relations
        )
    return runs, tuple(sorted(relations))


class RunArtifactContractV2Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.profile = generation_execution_profile_value(G10)
        self.value = self.profile["run_artifact_contract"]

    def _parse_both(self):
        return (
            producer_contract.parse_run_artifact_contract(
                self.value,
                expected_generation=G10,
            ),
            verifier_contract.parse_run_artifact_contract(
                self.value,
                expected_generation=G10,
            ),
        )

    def test_contract_is_exact_business_mutation_union(self) -> None:
        for contract in self._parse_both():
            slots = tuple(contract.slots.values())
            self.assertEqual(len(slots), 167)
            self.assertEqual(
                tuple(slot.slot_ordinal for slot in slots),
                tuple(range(1, 168)),
            )
            self.assertEqual(
                sum(slot.slot_kind == "business" for slot in slots),
                104,
            )
            self.assertEqual(
                sum(slot.slot_kind == "mutation" for slot in slots),
                63,
            )
            for slot in slots:
                self.assertEqual(
                    slot.primary_run_id,
                    f"phase1a-{slot.slot_ordinal:04d}",
                )
                if slot.slot_kind == "business":
                    self.assertIn(slot.channel_mode, {"rpc", "broker"})
                    self.assertIsNone(slot.mutation_id)
                    self.assertNotIn(
                        "mutation_complete",
                        slot.outcomes,
                    )
                else:
                    self.assertIsNone(slot.channel_mode)
                    self.assertIsNotNone(slot.mutation_id)
                    self.assertIn("mutation_complete", slot.outcomes)
                    self.assertNotIn("normal_complete", slot.outcomes)

    def test_eligible_outcomes_expand_to_the_profile_frozen_exact_set(
        self,
    ) -> None:
        expected = frozenset(self.profile["eligible_entry_ids"])
        for module, contract in (
            (producer_contract, self._parse_both()[0]),
            (verifier_contract, self._parse_both()[1]),
        ):
            outcomes = _eligible_map(module, contract)
            actual = module.expected_root_entry_ids(
                contract,
                outcome_by_slot=outcomes,
            )
            self.assertEqual(actual, expected)
            module.require_exact_root_entry_ids(
                contract,
                outcome_by_slot=outcomes,
                actual_entry_ids=actual,
            )
            for changed in (
                (actual - {next(iter(actual))}),
                (actual | {"extra.json"}),
                (
                    actual
                    - {next(iter(actual))}
                    | {"equal-count-substitution.json"}
                ),
            ):
                with self.assertRaises(module.RunArtifactContractError):
                    module.require_exact_root_entry_ids(
                        contract,
                        outcome_by_slot=outcomes,
                        actual_entry_ids=changed,
                    )

    def test_observed_outcomes_are_derived_only_from_exact_root_names(
        self,
    ) -> None:
        expected = frozenset(self.profile["eligible_entry_ids"])
        for module, contract in (
            (producer_contract, self._parse_both()[0]),
            (verifier_contract, self._parse_both()[1]),
        ):
            outcomes = module.observed_outcomes_from_root_entry_ids(
                contract,
                actual_entry_ids=expected,
            )
            self.assertEqual(set(outcomes), set(contract.slots))
            module.require_exact_root_entry_ids(
                contract,
                outcome_by_slot=outcomes,
                actual_entry_ids=expected,
            )
            removed = next(
                entry
                for entry in expected
                if entry not in contract.fixed_entry_ids
            )
            with self.assertRaises(module.RunArtifactContractError):
                module.observed_outcomes_from_root_entry_ids(
                    contract,
                    actual_entry_ids=(
                        expected
                        - {removed}
                        | {"equal-count-substitution.json"}
                    ),
                )

    def test_failure_replacement_and_mutation_outcomes_are_distinct(self) -> None:
        for module, contract in (
            (producer_contract, self._parse_both()[0]),
            (verifier_contract, self._parse_both()[1]),
        ):
            business_id, business = next(
                item
                for item in contract.slots.items()
                if item[1].slot_kind == "business"
            )
            mutation_id, mutation = next(
                item
                for item in contract.slots.items()
                if item[1].slot_kind == "mutation"
            )
            eligible = _eligible_map(module, contract)
            sets: dict[str, frozenset[str]] = {}
            for name in (
                "normal_complete",
                "capture_failure",
                "channel_capture_failure",
                "candidate_execution_failure",
                "infra_invalid_source",
                "infra_replacement",
            ):
                selected = dict(eligible)
                selected[business_id] = _observed_outcome(
                    module,
                    business.outcomes[name],
                )
                sets[name] = module.expected_root_entry_ids(
                    contract,
                    outcome_by_slot=selected,
                )
            self.assertEqual(len(set(sets.values())), len(sets))

            replacement = business.outcomes["infra_replacement"]
            self.assertEqual(
                tuple(run.run_role for run in replacement.run_instances),
                ("source", "replacement"),
            )
            self.assertEqual(
                tuple(run.attempt for run in replacement.run_instances),
                (1, 2),
            )
            self.assertEqual(
                replacement.run_instances[1].run_id,
                business.primary_run_id + "-replacement",
            )
            selected = dict(eligible)
            selected[mutation_id] = _observed_outcome(
                module,
                mutation.outcomes["mutation_complete"],
            )
            module.expected_root_entry_ids(
                contract,
                outcome_by_slot=selected,
            )

    def test_missing_fact_or_renamed_run_fails_on_a_and_b(self) -> None:
        for module, contract in (
            (producer_contract, self._parse_both()[0]),
            (verifier_contract, self._parse_both()[1]),
        ):
            slot_id, slot = next(iter(contract.slots.items()))
            outcomes = _eligible_map(module, contract)
            selected = outcomes[slot_id]
            outcomes[slot_id] = module.RunOutcome(
                outcome_name=selected.outcome_name,
                observed_fact_roles=frozenset(),
                observed_run_ids=selected.observed_run_ids,
            )
            with self.assertRaises(module.RunArtifactContractError):
                module.expected_root_entry_ids(
                    contract,
                    outcome_by_slot=outcomes,
                )

            outcomes = _eligible_map(module, contract)
            selected = outcomes[slot_id]
            outcomes[slot_id] = module.RunOutcome(
                outcome_name=selected.outcome_name,
                observed_fact_roles=selected.observed_fact_roles,
                observed_run_ids=("renamed-run",),
            )
            with self.assertRaises(module.RunArtifactContractError):
                module.expected_root_entry_ids(
                    contract,
                    outcome_by_slot=outcomes,
                )

    def test_held_run_semantics_bind_attempt_disposition_roles_and_relation(
        self,
    ) -> None:
        for module, contract in (
            (producer_contract, self._parse_both()[0]),
            (verifier_contract, self._parse_both()[1]),
        ):
            outcomes = _eligible_map(module, contract)
            actual = module.expected_root_entry_ids(
                contract,
                outcome_by_slot=outcomes,
            )
            held_runs, relations = _held_semantics(contract, outcomes)
            module.observed_outcomes_from_held_root(
                contract,
                actual_entry_ids=actual,
                held_runs=held_runs,
                replacement_relations=relations,
            )
            first_run = next(iter(held_runs))
            first_artifact = next(
                iter(held_runs[first_run]["artifact_fact_roles"])
            )
            mutations = []
            wrong_attempt = copy.deepcopy(held_runs)
            wrong_attempt[first_run]["attempt"] += 1
            mutations.append((wrong_attempt, relations))
            wrong_disposition = copy.deepcopy(held_runs)
            wrong_disposition[first_run]["closure_disposition"] = "excluded"
            mutations.append((wrong_disposition, relations))
            wrong_role = copy.deepcopy(held_runs)
            wrong_role[first_run]["artifact_fact_roles"][
                first_artifact
            ] = "substituted_fact_role"
            mutations.append((wrong_role, relations))
            mutations.append(
                (held_runs, (("wrong-source", "wrong-replacement"),))
            )
            for changed_runs, changed_relations in mutations:
                with self.assertRaises(module.RunArtifactContractError):
                    module.observed_outcomes_from_held_root(
                        contract,
                        actual_entry_ids=actual,
                        held_runs=changed_runs,
                        replacement_relations=changed_relations,
                    )

            slot_id, slot = next(
                item
                for item in contract.slots.items()
                if item[1].slot_kind == "business"
            )
            replacement_outcomes = _eligible_map(module, contract)
            replacement_outcomes[slot_id] = _observed_outcome(
                module,
                slot.outcomes["infra_replacement"],
            )
            replacement_entries = module.expected_root_entry_ids(
                contract,
                outcome_by_slot=replacement_outcomes,
            )
            replacement_runs, replacement_relations = _held_semantics(
                contract,
                replacement_outcomes,
            )
            module.observed_outcomes_from_held_root(
                contract,
                actual_entry_ids=replacement_entries,
                held_runs=replacement_runs,
                replacement_relations=replacement_relations,
            )
            with self.assertRaises(module.RunArtifactContractError):
                module.observed_outcomes_from_held_root(
                    contract,
                    actual_entry_ids=replacement_entries,
                    held_runs=replacement_runs,
                    replacement_relations=(),
                )

    def test_contract_compilation_rejects_ordinal_and_run_identity_drift(
        self,
    ) -> None:
        mutations = []
        duplicate = copy.deepcopy(self.value)
        slot_values = list(duplicate["slots"].values())
        slot_values[1]["slot_ordinal"] = slot_values[0]["slot_ordinal"]
        mutations.append(duplicate)
        non_contiguous = copy.deepcopy(self.value)
        list(non_contiguous["slots"].values())[0]["slot_ordinal"] = 0
        mutations.append(non_contiguous)
        wrong_run = copy.deepcopy(self.value)
        first = list(wrong_run["slots"].values())[0]
        first["primary_run_id"] = "phase1a-9999"
        mutations.append(wrong_run)
        mutation_as_business = copy.deepcopy(self.value)
        first_mutation = next(
            slot
            for slot in mutation_as_business["slots"].values()
            if slot["slot_kind"] == "mutation"
        )
        first_mutation["channel_mode"] = "rpc"
        mutations.append(mutation_as_business)

        for value in mutations:
            with self.assertRaises(
                producer_contract.RunArtifactContractError
            ):
                producer_contract.parse_run_artifact_contract(
                    value,
                    expected_generation=G10,
                )
            with self.assertRaises(
                verifier_contract.RunArtifactContractError
            ):
                verifier_contract.parse_run_artifact_contract(
                    value,
                    expected_generation=G10,
                )


if __name__ == "__main__":
    unittest.main()
