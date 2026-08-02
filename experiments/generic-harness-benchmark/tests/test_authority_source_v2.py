from __future__ import annotations

import json
import os
import shutil
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from types import MappingProxyType, SimpleNamespace
from unittest.mock import patch

from calibration import (
    authority_source_v2,
    business_cases_v2,
    campaign_contracts,
    crosswalk_v2,
    evaluator_a,
    independent_oracle_runtime,
    instrument_policy_target,
    mutations_v2,
    preflight_v2,
    runtime_bundle_v2,
    runtime_closure,
    target_live_fs,
    v2_lane,
)
from calibration.generation_execution_profile_v2 import (
    generation_slot_descriptors,
    profile_for_generation,
)
from verifier import (
    authority_source_b_v2,
    campaign_contracts_b,
    independent_oracle_b,
)
try:
    from stage_c_successor_authority import (
        BENCHMARK_ROOT,
        G9,
        G10,
        change_one_generation,
        materialize_successor_tree,
    )
except ModuleNotFoundError:
    from .stage_c_successor_authority import (
        BENCHMARK_ROOT,
        G9,
        G10,
        change_one_generation,
        materialize_successor_tree,
    )

from calibration.authority_source_v2 import (  # noqa: E402
    AuthoritySource,
    AuthoritySourceError,
    bind_runtime_projection,
    inspect_authority_source_root,
    open_authority_source,
)
from shared.canonical import canonical_bytes  # noqa: E402
from verifier.authority_source_b_v2 import (  # noqa: E402
    AuthoritySourceB,
    AuthoritySourceBError,
    inspect_authority_source_root_b,
    open_authority_source as open_authority_source_b,
)


def _profile_with_wrong_first_attempt(profile: object) -> object:
    contract = profile.run_artifact_contract
    slots = dict(contract.slots)
    slot_id, slot = next(iter(slots.items()))
    outcomes = dict(slot.outcomes)
    outcome_name = slot.eligible_outcome
    outcome = outcomes[outcome_name]
    instances = list(outcome.run_instances)
    first = instances[0]
    instances[0] = replace(
        first,
        attempt=2 if first.attempt == 1 else first.attempt + 1,
    )
    outcomes[outcome_name] = replace(
        outcome,
        run_instances=tuple(instances),
    )
    slots[slot_id] = replace(
        slot,
        outcomes=MappingProxyType(outcomes),
    )
    drifted_contract = replace(
        contract,
        slots=MappingProxyType(slots),
    )
    return replace(
        profile,
        run_artifact_contract=drifted_contract,
    )


class AuthoritySourceV2Tests(unittest.TestCase):
    def _open_a(self, root: Path, generation: str, mode: str):
        identity, digest = inspect_authority_source_root(root)
        return open_authority_source(
            root=root,
            expected_generation=generation,
            source_mode=mode,
            root_identity=identity,
            authority_tree_digest=digest,
        )

    def _open_b(self, root: Path, generation: str, mode: str):
        identity, digest = inspect_authority_source_root_b(root)
        return open_authority_source_b(
            root=root,
            expected_generation=generation,
            source_mode=mode,
            root_identity=identity,
            authority_tree_digest=digest,
        )

    def test_active_tracked_g10_loads_through_both_public_interfaces(self) -> None:
        producer = self._open_a(BENCHMARK_ROOT, G10, "active_tracked")
        verifier = self._open_b(BENCHMARK_ROOT, G10, "active_tracked")

        self.assertEqual(producer.root_identity, verifier.root_identity)
        self.assertEqual(
            producer.authority_tree_digest,
            verifier.authority_tree_digest,
        )
        self.assertEqual(producer.profile.generation, G10)
        self.assertEqual(verifier.profile.generation, G10)
        self.assertEqual(
            producer.load_public_spec("K-O04")["suite_generation"],
            G10,
        )
        self.assertEqual(
            verifier.load_public_spec("K-O04")["suite_generation"],
            G10,
        )
        self.assertEqual(
            preflight_v2.compile_campaign_contract(
                authority_source=producer,
            ).capacity.root_entries,
            1432,
        )
        cli_producer, cli_verifier = (
            v2_lane._open_normal_cli_authority_sources(
                BENCHMARK_ROOT / "calibration" / "v2"
            )
        )
        self.assertEqual(cli_producer, producer)
        self.assertEqual(cli_verifier, verifier)
        producer.require_current()
        verifier.require_current()

    def test_authority_sources_are_factory_issued_with_derived_profiles(
        self,
    ) -> None:
        producer = self._open_a(BENCHMARK_ROOT, G10, "active_tracked")
        verifier = self._open_b(BENCHMARK_ROOT, G10, "active_tracked")
        cases = (
            (
                "producer",
                AuthoritySource,
                AuthoritySourceError,
                producer,
            ),
            (
                "verifier",
                AuthoritySourceB,
                AuthoritySourceBError,
                verifier,
            ),
        )
        for boundary, source_type, error_type, source in cases:
            fields = {
                "root": source.root,
                "expected_generation": source.expected_generation,
                "source_mode": source.source_mode,
                "root_identity": source.root_identity,
                "authority_tree_digest": source.authority_tree_digest,
                "profile": source.profile,
            }
            with (
                self.subTest(boundary=boundary, forgery="constructor"),
                self.assertRaises(error_type),
            ):
                source_type(**fields).require_current()
            with (
                self.subTest(boundary=boundary, forgery="replace-profile"),
                self.assertRaises(error_type),
            ):
                replace(source, profile=source.profile).require_current()
            drifted_profile = _profile_with_wrong_first_attempt(
                source.profile
            )
            with (
                self.subTest(boundary=boundary, forgery="nested-contract"),
                self.assertRaises(error_type),
            ):
                replace(
                    source,
                    profile=drifted_profile,
                ).require_current()

    def test_successor_tree_uses_the_same_production_entrypoints(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = materialize_successor_tree(Path(temporary) / "benchmark")
            producer = self._open_a(root, G10, "successor_staging")
            verifier = self._open_b(root, G10, "successor_staging")

            self.assertEqual(producer.root_identity, verifier.root_identity)
            self.assertEqual(
                producer.authority_tree_digest,
                verifier.authority_tree_digest,
            )
            for source in (producer, verifier):
                self.assertEqual(source.profile.generation, G10)
                self.assertEqual(
                    source.load_public_spec("K-O01")["suite_generation"],
                    G10,
                )
                self.assertEqual(
                    source.load_treatment("K-C04")["suite_generation"],
                    G10,
                )
                self.assertEqual(
                    source.load_independent_oracle("K-O03")[
                        "suite_generation"
                    ],
                    G10,
                )
            generated = business_cases_v2.generated_reference_cases(
                authority_source=producer
            )
            adversarial = business_cases_v2.critical_adversarial_cases(
                authority_source=producer
            )
            self.assertEqual(len(generated), 8)
            self.assertEqual(len(adversarial), 32)
            self.assertEqual(
                next(
                    item.channel_mode
                    for item in adversarial
                    if item.task_id == "K-O03"
                ),
                "broker",
            )
            contract = preflight_v2.compile_campaign_contract(
                authority_source=producer
            )
            self.assertEqual(len(contract.logical_slots), 167)
            self.assertEqual(contract.capacity.root_entries, 1432)
            self.assertEqual(contract.capacity.total_bytes, 425589319)
            self.assertEqual(
                contract.capacity.largest_artifact_bytes,
                2097886,
            )
            self.assertEqual(
                preflight_v2._profile_capacity_byte_ledger(
                    profile=producer.profile,
                    source_authorities=contract.source_authorities,
                ),
                (1413, 425589319, 2097886),
            )
            drifted_profile = replace(
                producer.profile,
                expected_capacity=replace(
                    producer.profile.expected_capacity,
                    total_bytes=394177258,
                ),
            )
            with self.assertRaises(preflight_v2.PreflightV2Error):
                preflight_v2._profile_capacity(
                    profile=drifted_profile,
                    slots=contract.logical_slots,
                    source_authorities=contract.source_authorities,
                )
            self.assertEqual(contract.capacity.mutation_slot_count, 63)
            self.assertEqual(contract.capacity.mutation_vector_count, 95)
            campaign = campaign_contracts.compile_campaign_requirements(
                contract
            )
            self.assertEqual(len(campaign["logical_slots"]), 167)
            campaign_contracts_b.validate_campaign_requirements(
                campaign,
                profile=verifier.profile,
            )
            self.assertEqual(
                v2_lane.compile_phase1a_campaign(
                    authority_source=producer,
                ),
                campaign,
            )
            source_model = evaluator_a._campaign_source_model(
                campaign["source_authorities"],
                producer.profile,
            )
            evaluator_a._validate_campaign_requirements(
                campaign,
                (
                    "rpc-oracle-fact-present",
                    "rpc-trajectory-evidence-present",
                    "broker-oracle-fact-present",
                    "broker-trajectory-evidence-present",
                    "bounded-broker-oracle-fact-present",
                    "bounded-broker-trajectory-evidence-present",
                ),
                source_model,
                tuple(
                    {
                        "mutation_id": descriptor["mutation_id"],
                    }
                    for descriptor in generation_slot_descriptors(G10)
                    if descriptor["slot_kind"] == "mutation"
                ),
                producer.profile,
            )
            catalog = mutations_v2.load_mutation_catalog(
                authority_source=producer,
            )
            self.assertEqual(len(catalog), producer.profile.mutation_row_count)
            seed = mutations_v2.build_task9b1_seed_set(
                authority_source=producer,
            )
            self.assertEqual(seed.generation, G10)
            runtime_path = (
                root
                / "calibration"
                / "v2"
                / "sandbox-runtime-closure.yaml"
            )
            for module in (
                business_cases_v2,
                independent_oracle_runtime,
            ):
                with patch.object(
                    module,
                    "validate_runtime_closure",
                    side_effect=AssertionError(
                        "AuthoritySource consumer reopened a pathname"
                    ),
                ):
                    closure = module._load_runtime_closure(
                        runtime_path,
                        producer,
                    )
                self.assertEqual(closure, producer.load_sandbox_contract())
            self.assertEqual(
                len(
                    crosswalk_v2.load_crosswalk_v2(
                        authority_source=producer
                    )
                ),
                14,
            )
            mutation = (
                independent_oracle_runtime
                .build_public_only_treatment_mutation(
                    root / "calibration" / "v2",
                    authority_source=producer,
                )
            )
            self.assertEqual(mutation.delta_count, 1)
            self.assertTrue(
                independent_oracle_b._oracle_properties(
                    verifier.load_independent_oracle("K-O04"),
                    verifier,
                )
            )
            with v2_lane.materialize_target_profile(
                root / "calibration" / "v2",
                "independent_oracle",
                authority_source=producer,
                verifier_authority_source=verifier,
            ) as oracle_target:
                verified = (
                    independent_oracle_runtime
                    .require_live_k_o04_oracle(oracle_target)
                )
                self.assertTrue(oracle_target.active)
                self.assertEqual(oracle_target.task_id, "K-O04")
                self.assertEqual(
                    oracle_target.case_id,
                    "K-O04-positive",
                )
                self.assertEqual(verified.task_id, "K-O04")
                self.assertEqual(verified.case_id, "K-O04-positive")
                self.assertEqual(
                    oracle_target.execution.case_identity.generation,
                    G10,
                )
                self.assertIs(
                    oracle_target.session._case.identity,
                    oracle_target.execution.case_identity,
                )
                self.assertEqual(
                    canonical_bytes(oracle_target.oracle_authority),
                    canonical_bytes(
                        producer.load_independent_oracle("K-O04")
                    ),
                )
                self.assertEqual(
                    dict(verified.observation),
                    dict(oracle_target.observation),
                )
                self.assertEqual(
                    verified.observation["observation_authority"],
                    "host_broker",
                )
                self.assertIs(
                    oracle_target._verifier_authority_source,
                    verifier,
                )
            self.assertFalse(oracle_target.active)
            with v2_lane.materialize_target_profile(
                root / "calibration" / "v2",
                "instrument_policy",
                authority_source=producer,
                verifier_authority_source=verifier,
            ) as receipt:
                view = (
                    instrument_policy_target
                    .require_instrument_policy_target(receipt)
                )
                self.assertEqual(
                    view.exchange.transport_fact.identity.generation,
                    G10,
                )

    def test_semantic_cap_consumers_select_only_the_requested_generation(
        self,
    ) -> None:
        g9 = profile_for_generation(G9)
        with tempfile.TemporaryDirectory() as temporary:
            root = materialize_successor_tree(Path(temporary) / "benchmark")
            g10 = self._open_a(root, G10, "successor_staging").profile
        validators = (
            campaign_contracts.require_artifact_value_within_cap,
            evaluator_a.require_artifact_value_within_cap,
            campaign_contracts_b.require_artifact_value_within_cap,
        )
        value = {"decision": "pass"}
        for validator in validators:
            validator(
                g10.artifact_value_limits.to_json(),
                "crosswalk_decision",
                value,
                expected_generation=G10,
            )
            for generation, wrong in (
                (G9, g10.artifact_value_limits.to_json()),
                (G10, g9.artifact_value_limits.to_json()),
            ):
                with self.assertRaises(ValueError):
                    validator(
                        wrong,
                        "crosswalk_decision",
                        value,
                        expected_generation=generation,
                    )

    def test_active_runtime_projection_is_owned_by_held_authority_bytes(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = materialize_successor_tree(Path(temporary) / "benchmark")
            producer = self._open_a(root, G10, "successor_staging")
            closure = dict(producer.load_sandbox_contract())
            runtime = closure["runtime"]
            rows = [
                *closure["tools"],
                runtime["python"],
                runtime["elf_loader"],
                *runtime["libraries"],
            ]
            projected_by_source = {
                str(row["source"]): f"/projection/object-{index:03d}"
                for index, row in enumerate(rows)
            }
            bwrap_source = next(
                str(row["source"])
                for row in closure["tools"]
                if row["name"] == "bubblewrap"
            )
            projected = runtime_bundle_v2._rewrite_projection_closure(
                closure,
                projected_by_source=projected_by_source,
                projected_stdlib_root="/projection/stdlib",
                projected_bwrap=projected_by_source[bwrap_source],
            )
            runtime_path = (
                root
                / "calibration"
                / "v2"
                / "sandbox-runtime-closure.yaml"
            )
            consumers = (
                (
                    "live target",
                    lambda: target_live_fs._load_closure(
                        root / "calibration" / "v2",
                        producer,
                    ),
                    target_live_fs.LiveTargetError,
                ),
                (
                    "business Case",
                    lambda: business_cases_v2._load_runtime_closure(
                        runtime_path,
                        producer,
                    ),
                    AuthoritySourceError,
                ),
                (
                    "independent Oracle",
                    lambda: independent_oracle_runtime._load_runtime_closure(
                        runtime_path,
                        producer,
                    ),
                    AuthoritySourceError,
                ),
            )
            active = SimpleNamespace(closure=projected)
            token = runtime_closure._ACTIVE_RUNTIME_PROJECTION.set(active)
            try:
                with patch.object(
                    runtime_closure,
                    "_validate_against_projection",
                ):
                    for label, load, _error_type in consumers:
                        with self.subTest(consumer=label):
                            self.assertEqual(load(), projected)
            finally:
                runtime_closure._ACTIVE_RUNTIME_PROJECTION.reset(token)
            tampered = json.loads(json.dumps(projected))
            tampered["tmp_bytes"] += 1
            token = runtime_closure._ACTIVE_RUNTIME_PROJECTION.set(
                SimpleNamespace(closure=tampered)
            )
            try:
                with patch.object(
                    runtime_closure,
                    "_validate_against_projection",
                ):
                    for label, load, error_type in consumers:
                        with self.subTest(consumer=label), self.assertRaises(
                            error_type
                        ):
                            load()
            finally:
                runtime_closure._ACTIVE_RUNTIME_PROJECTION.reset(token)

    def test_runtime_projection_rejects_validation_window_mutation(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = materialize_successor_tree(Path(temporary) / "benchmark")
            producer = self._open_a(root, G10, "successor_staging")
            closure = dict(producer.load_sandbox_contract())
            runtime = closure["runtime"]
            rows = [
                *closure["tools"],
                runtime["python"],
                runtime["elf_loader"],
                *runtime["libraries"],
            ]
            projected_by_source = {
                str(row["source"]): f"/projection/object-{index:03d}"
                for index, row in enumerate(rows)
            }
            bwrap_source = next(
                str(row["source"])
                for row in closure["tools"]
                if row["name"] == "bubblewrap"
            )
            projection = SimpleNamespace(
                closure=runtime_bundle_v2._rewrite_projection_closure(
                    closure,
                    projected_by_source=projected_by_source,
                    projected_stdlib_root="/projection/stdlib",
                    projected_bwrap=projected_by_source[bwrap_source],
                )
            )

            def mutate_during_validation(
                candidate: object,
                active: object,
            ) -> None:
                active.closure["rlimits"]["RLIMIT_CPU"][0] += 1
                if canonical_bytes(candidate) != canonical_bytes(
                    active.closure
                ):
                    raise runtime_closure.RuntimeClosureError(
                        "runtime projection changed during validation",
                        code="invalid_runtime_projection",
                    )

            with patch.object(
                runtime_closure,
                "_validate_against_projection",
                side_effect=mutate_during_validation,
            ), self.assertRaises(AuthoritySourceError):
                bind_runtime_projection(closure, projection)

    def test_runtime_projection_binding_returns_no_nested_aliases(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = materialize_successor_tree(Path(temporary) / "benchmark")
            producer = self._open_a(root, G10, "successor_staging")
            closure = dict(producer.load_sandbox_contract())
            runtime = closure["runtime"]
            rows = [
                *closure["tools"],
                runtime["python"],
                runtime["elf_loader"],
                *runtime["libraries"],
            ]
            projected_by_source = {
                str(row["source"]): f"/projection/object-{index:03d}"
                for index, row in enumerate(rows)
            }
            bwrap_source = next(
                str(row["source"])
                for row in closure["tools"]
                if row["name"] == "bubblewrap"
            )
            projection = SimpleNamespace(
                closure=runtime_bundle_v2._rewrite_projection_closure(
                    closure,
                    projected_by_source=projected_by_source,
                    projected_stdlib_root="/projection/stdlib",
                    projected_bwrap=projected_by_source[bwrap_source],
                )
            )
            with patch.object(
                runtime_closure,
                "_validate_against_projection",
            ):
                selected = bind_runtime_projection(closure, projection)
            selected_bytes = canonical_bytes(selected)

            projection.closure["rlimits"]["RLIMIT_CPU"][0] += 1

            self.assertEqual(canonical_bytes(selected), selected_bytes)

    def test_generation_swap_and_mixed_roots_fail_independently(self) -> None:
        # The active tree is g10. Non-CLI successor loading may inspect those
        # exact bytes; the normal CLI path remains fail-closed below.
        self.assertEqual(
            self._open_a(BENCHMARK_ROOT, G10, "successor_staging").profile.generation,
            G10,
        )
        self.assertEqual(
            self._open_b(BENCHMARK_ROOT, G10, "successor_staging").profile.generation,
            G10,
        )

        with tempfile.TemporaryDirectory() as temporary:
            root = materialize_successor_tree(Path(temporary) / "benchmark")
            with self.assertRaises(AuthoritySourceError):
                self._open_a(root, G9, "successor_staging")
            with self.assertRaises(AuthoritySourceBError):
                self._open_b(root, G9, "successor_staging")

            change_one_generation(
                root,
                "calibration/v2/public-specs/K-O01.json",
                G9,
            )
            with self.assertRaises(AuthoritySourceError):
                self._open_a(root, G10, "successor_staging")
            with self.assertRaises(AuthoritySourceBError):
                self._open_b(root, G10, "successor_staging")

    def test_normal_cli_rejects_successor_staging(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = materialize_successor_tree(Path(temporary) / "benchmark")
            identity, digest = inspect_authority_source_root(root)
            with self.assertRaises(AuthoritySourceError):
                open_authority_source(
                    root=root,
                    expected_generation=G10,
                    source_mode="successor_staging",
                    root_identity=identity,
                    authority_tree_digest=digest,
                    normal_cli=True,
                )

    def test_root_identity_and_digest_are_rechecked_after_compilation(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = materialize_successor_tree(Path(temporary) / "benchmark")
            producer = self._open_a(root, G10, "successor_staging")
            verifier = self._open_b(root, G10, "successor_staging")
            path = root / "calibration" / "v2" / "public-specs" / "K-O01.json"
            value = json.loads(path.read_text(encoding="utf-8"))
            value["environment_digest"] = "sha256:" + ("0" * 64)
            path.write_text(
                json.dumps(value, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )

            with self.assertRaises(AuthoritySourceError):
                producer.require_current()
            with self.assertRaises(AuthoritySourceBError):
                verifier.require_current()

    def test_authority_scan_rejects_top_level_listdir_races(self) -> None:
        scanners = (
            (
                "producer",
                authority_source_v2,
                inspect_authority_source_root,
                AuthoritySourceError,
            ),
            (
                "verifier",
                authority_source_b_v2,
                inspect_authority_source_root_b,
                AuthoritySourceBError,
            ),
        )
        for boundary, module, inspect, error_type in scanners:
            for mutation in ("add", "remove", "rename"):
                with (
                    self.subTest(boundary=boundary, mutation=mutation),
                    tempfile.TemporaryDirectory() as temporary,
                ):
                    root = materialize_successor_tree(
                        Path(temporary) / "benchmark"
                    )
                    target = root / "calibration" / "governance"
                    target_stat = target.stat()
                    real_listdir = module.os.listdir
                    injected = False

                    def racing_listdir(directory_fd: int) -> list[str]:
                        nonlocal injected
                        names = list(real_listdir(directory_fd))
                        opened = os.fstat(directory_fd)
                        if (
                            injected
                            or (opened.st_dev, opened.st_ino)
                            != (target_stat.st_dev, target_stat.st_ino)
                        ):
                            return names
                        injected = True
                        victim = "generation-revocations.json"
                        if mutation == "add":
                            (target / "task57-race-extra.json").write_text(
                                "{}\n",
                                encoding="utf-8",
                            )
                        elif mutation == "remove":
                            (target / victim).unlink()
                            names.remove(victim)
                        else:
                            replacement = "task57-race-renamed.json"
                            (target / victim).rename(target / replacement)
                            names[names.index(victim)] = replacement
                        return names

                    with (
                        patch.object(
                            module.os,
                            "listdir",
                            side_effect=racing_listdir,
                        ),
                        self.assertRaises(error_type),
                    ):
                        inspect(root)
                    self.assertTrue(injected)

    def test_authority_scan_rejects_fixed_subtree_replacement(self) -> None:
        scanners = (
            (
                "producer",
                authority_source_v2,
                inspect_authority_source_root,
                AuthoritySourceError,
            ),
            (
                "verifier",
                authority_source_b_v2,
                inspect_authority_source_root_b,
                AuthoritySourceBError,
            ),
        )
        for boundary, module, inspect, error_type in scanners:
            for replacement_window in (
                "during_subtree",
                "after_prior_subtree",
            ):
                with (
                    self.subTest(
                        boundary=boundary,
                        replacement_window=replacement_window,
                    ),
                    tempfile.TemporaryDirectory() as temporary,
                ):
                    root = materialize_successor_tree(
                        Path(temporary) / "benchmark"
                    )
                    target = root / "calibration" / "governance"
                    displaced = root / "calibration" / "governance-held"
                    trigger = (
                        target
                        if replacement_window == "during_subtree"
                        else root / "schemas" / "v2"
                    )
                    trigger_stat = trigger.stat()
                    real_listdir = module.os.listdir
                    injected = False

                    def replacing_listdir(
                        directory_fd: int,
                    ) -> list[str]:
                        nonlocal injected
                        names = list(real_listdir(directory_fd))
                        opened = os.fstat(directory_fd)
                        if (
                            injected
                            or (opened.st_dev, opened.st_ino)
                            != (
                                trigger_stat.st_dev,
                                trigger_stat.st_ino,
                            )
                        ):
                            return names
                        injected = True
                        target.rename(displaced)
                        shutil.copytree(displaced, target)
                        return names

                    with (
                        patch.object(
                            module.os,
                            "listdir",
                            side_effect=replacing_listdir,
                        ),
                        self.assertRaises(error_type),
                    ):
                        inspect(root)
                    self.assertTrue(injected)

    def test_authority_scan_rechecks_prior_leaf_until_complete(self) -> None:
        scanners = (
            (
                "producer",
                authority_source_v2,
                inspect_authority_source_root,
                AuthoritySourceError,
            ),
            (
                "verifier",
                authority_source_b_v2,
                inspect_authority_source_root_b,
                AuthoritySourceBError,
            ),
        )
        for boundary, module, inspect, error_type in scanners:
            with (
                self.subTest(boundary=boundary),
                tempfile.TemporaryDirectory() as temporary,
            ):
                root = materialize_successor_tree(
                    Path(temporary) / "benchmark"
                )
                leaf = (
                    root
                    / "calibration"
                    / "governance"
                    / "generation-revocations.json"
                )
                trigger = root / "schemas" / "v2"
                trigger_stat = trigger.stat()
                real_listdir = module.os.listdir
                injected = False

                def rewriting_listdir(
                    directory_fd: int,
                ) -> list[str]:
                    nonlocal injected
                    names = list(real_listdir(directory_fd))
                    opened = os.fstat(directory_fd)
                    if (
                        injected
                        or (opened.st_dev, opened.st_ino)
                        != (trigger_stat.st_dev, trigger_stat.st_ino)
                    ):
                        return names
                    original = leaf.read_bytes()
                    mutated = original.replace(
                        b"f0934225",
                        b"e0934225",
                        1,
                    )
                    self.assertNotEqual(mutated, original)
                    self.assertEqual(len(mutated), len(original))
                    leaf.write_bytes(mutated)
                    injected = True
                    return names

                with (
                    patch.object(
                        module.os,
                        "listdir",
                        side_effect=rewriting_listdir,
                    ),
                    self.assertRaises(error_type),
                ):
                    inspect(root)
                self.assertTrue(injected)


if __name__ == "__main__":
    unittest.main()
