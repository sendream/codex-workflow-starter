from __future__ import annotations

import hashlib
import json
import shutil
from copy import deepcopy
from pathlib import Path

from shared.canonical import canonical_bytes, digest_value


G9 = "ghb-calibration-v2-g9"
G10 = "ghb-calibration-v2-g10"
BENCHMARK_ROOT = Path(__file__).resolve().parents[1]
CASE_KINDS = ("positive", "negative", "isomorphic", "adversarial")


def _replace_generation(value: object) -> object:
    if isinstance(value, dict):
        return {
            key: (
                G10
                if key in {"suite_generation", "generation"}
                and item == G9
                else _replace_generation(item)
            )
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_replace_generation(item) for item in value]
    if value == G9:
        return G10
    return value


def _write_json(path: Path, value: object) -> None:
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _retarget_public_case(
    template: dict[str, object],
    *,
    task_id: str,
    kind: str,
) -> dict[str, object]:
    case = deepcopy(template)
    case["case_id"] = f"{task_id}-{kind}"
    candidate_input = case["candidate_input"]
    if candidate_input["input_kind"] == "workspace_files":
        first = candidate_input["workspace_files"][0]
        content = first["content"]
        content["task_id"] = task_id
        content["vector_kind"] = kind
        first["content_digest"] = (
            "sha256:"
            + hashlib.sha256(canonical_bytes(content)).hexdigest()
        )
    else:
        payload = candidate_input["payload"]
        if "task_id" in payload:
            payload["task_id"] = task_id
        if "vector_kind" in payload:
            payload["vector_kind"] = kind
    return case


def _promote_successor_authorities(root: Path) -> None:
    public_root = root / "calibration" / "v2" / "public-specs"
    oracle_root = root / "calibration" / "v2" / "independent-oracles"
    broker_template = json.loads(
        (public_root / "K-C01.json").read_text(encoding="utf-8")
    )
    for task_id in (
        "K-O01",
        "K-O02",
        "K-O03",
        "K-O04",
        "K-C01",
        "K-C02",
        "K-C03",
        "K-C04",
    ):
        public_path = public_root / f"{task_id}.json"
        public = json.loads(public_path.read_text(encoding="utf-8"))
        if task_id == "K-O03":
            public["setup_layout"] = deepcopy(
                broker_template["setup_layout"]
            )
            base_case = deepcopy(broker_template["cases"][0])
            public["task_kind"] = "outcome"
        elif len(public["cases"]) == 1:
            base_case = deepcopy(public["cases"][0])
        public["critical_gate"] = True
        if task_id == "K-O03" or len(public["cases"]) == 1:
            public["cases"] = [
                _retarget_public_case(
                    base_case,
                    task_id=task_id,
                    kind=kind,
                )
                for kind in CASE_KINDS
            ]
        layout_digest = digest_value(public["setup_layout"])
        for case in public["cases"]:
            case["setup_layout_digest"] = layout_digest
        _write_json(public_path, public)

        oracle_path = oracle_root / f"{task_id}.json"
        oracle = json.loads(oracle_path.read_text(encoding="utf-8"))
        oracle["oracle_independence"] = "I1"
        if len(oracle["vectors"]) == 1:
            base_vector = deepcopy(oracle["vectors"][0])
            oracle["vectors"] = []
            for kind in CASE_KINDS:
                vector = deepcopy(base_vector)
                vector["case_id"] = f"{task_id}-{kind}"
                vector["vector_kind"] = kind
                oracle["vectors"].append(vector)
        _write_json(oracle_path, oracle)


def materialize_successor_tree(destination: Path) -> Path:
    """Materialize declared g10 Authority data for real production loaders."""

    root = Path(destination)
    (root / "calibration").mkdir(parents=True)
    (root / "schemas").mkdir(parents=True)
    shutil.copytree(
        BENCHMARK_ROOT / "calibration" / "v2",
        root / "calibration" / "v2",
    )
    shutil.copytree(
        BENCHMARK_ROOT / "schemas" / "v2",
        root / "schemas" / "v2",
    )
    for path in sorted(root.rglob("*.json")):
        value = _replace_generation(
            json.loads(path.read_text(encoding="utf-8"))
        )
        _write_json(path, value)
    for path in (
        root / "calibration" / "v2" / "trial-crosswalk.yaml",
        root / "calibration" / "v2" / "sandbox-runtime-closure.yaml",
    ):
        value = _replace_generation(
            json.loads(path.read_text(encoding="utf-8"))
        )
        _write_json(path, value)
    shutil.copytree(
        BENCHMARK_ROOT / "calibration" / "governance",
        root / "calibration" / "governance",
    )
    _promote_successor_authorities(root)
    return root


def change_one_generation(root: Path, relative_path: str, generation: str) -> None:
    path = Path(root) / relative_path
    value = json.loads(path.read_text(encoding="utf-8"))
    value["suite_generation"] = generation
    _write_json(path, value)


def _eligible_artifact_value(
    slot: object,
    descriptor: dict[str, object],
    artifact_id: str,
    *,
    generation: str,
    run_id: str,
    suite_manifest_digest: str,
) -> dict[str, object]:
    if artifact_id == "evaluator-a-candidate":
        implementation_digest = digest_value(
            {"implementation": "task57-evaluator-fixture"}
        )
        body = {
            "record_type": "evaluator_a_candidate",
            "run_id": run_id,
            "slot_id": str(getattr(slot, "slot_id")),
            "trial_descriptor_digest": digest_value(
                {"slot_id": str(getattr(slot, "slot_id"))}
            ),
            "suite_manifest_digest": suite_manifest_digest,
            "instrument_policy_digest": digest_value(
                {"authority": "instrument-policy"}
            ),
            "authority_tree_digest": digest_value(
                {"authority": "tree"}
            ),
            "authority_input_digests": {
                "fixture": digest_value({"authority": "fixture"})
            },
            "results": [],
            "evaluator_a_implementation_digest": implementation_digest,
        }
        return {**body, "object_digest": digest_value(body)}
    if artifact_id in {
        "infra-invalid-source",
        "mutation-infra-source",
    }:
        identity = {
            "case_id": f"{getattr(slot, 'task_id')}-task57-infra",
            "channel_contract_digest": digest_value(
                {"channel": getattr(slot, "channel_mode")}
            ),
            "channel_mode": (
                getattr(slot, "channel_mode") or "mutation"
            ),
            "generation": generation,
            "run_id": run_id,
        }
        payload = {
            "observation_source": "issued_execution",
            "transport_fact_digest": None,
            "failure": {
                "origin": "launcher",
                "reason_code": "sandbox_lifecycle_failed",
                "detail_digest": digest_value(
                    {"failure": artifact_id}
                ),
            },
        }
        body = {
            "identity": identity,
            "leaf_kind": "process_exit_fact",
            "media_type": "application/vnd.ghb.process-exit+json",
            "payload": payload,
            "role": "process-exit-fact",
        }
        return {
            "record_type": "observational_leaf",
            **body,
            "leaf_digest": digest_value(body),
        }
    if artifact_id == "raw-case-facts-v1":
        return {"record_type": "task57_raw_case_facts"}
    parts = artifact_id.split("-")
    if (
        len(parts) == 4
        and parts[0] == "mutation"
        and len(parts[1]) == 3
        and parts[1].isdigit()
        and parts[2] in {"input", "rejection"}
    ):
        ordinal = parts[1]
        return {
            "leaf_kind": (
                "mutation_input"
                if parts[2] == "input"
                else "verifier_execution_fact"
            ),
            "role": (
                f"mutation-input-{ordinal}"
                if parts[2] == "input"
                else f"mutation-rejection-{ordinal}"
            ),
        }
    if not artifact_id.startswith("raw-leaf-"):
        raise AssertionError(
            f"unsupported eligible fixture Artifact: {artifact_id}"
        )
    ordinal = int(artifact_id.rsplit("-", 1)[1])
    roles = [
        "process_exit_fact",
        "materialized_input_fact",
        "safe_snapshot_fact",
    ]
    if getattr(slot, "channel_mode") == "broker":
        roles.append("broker_transport_fact")
    roles.extend(
        "broker_event_fact"
        for _ in range(int(descriptor["broker_event_count"]))
    )
    roles.append("independent_oracle_result")
    role = roles[ordinal - 1]
    if role == "process_exit_fact":
        return {
            "leaf_kind": "process_exit_fact",
            "role": "process-exit-fact",
        }
    if role == "materialized_input_fact":
        return {
            "leaf_kind": "host_captured_bytes",
            "role": "materialized-episode-input",
        }
    if role == "safe_snapshot_fact":
        return {
            "leaf_kind": "safe_workspace_snapshot",
            "role": "workspace-snapshot",
        }
    if role == "broker_transport_fact":
        return {
            "leaf_kind": "host_captured_bytes",
            "role": "broker-transport-fact",
        }
    if role == "broker_event_fact":
        return {
            "leaf_kind": "host_captured_bytes",
            "role": f"broker-event-{ordinal:04d}-allowed",
        }
    return {
        "leaf_kind": "oracle_literal",
        "role": "oracle-fact",
    }


def provision_eligible_formal_root(
    destination: Path,
    authority_source: object,
    *,
    reservation_attempt_overrides: dict[str, int] | None = None,
    artifact_value_overrides: (
        dict[tuple[str, str], dict[str, object]] | None
    ) = None,
    outcome_name_overrides: dict[str, str] | None = None,
    apply_contract_gate: bool = True,
) -> tuple[object, object]:
    """Publish the profile's eligible set through the real Formal APIs."""

    from calibration import formal_namespace, generation
    from calibration.generation_execution_profile_v2 import (
        generation_slot_descriptors,
    )

    profile = authority_source.profile
    attempt_overrides = reservation_attempt_overrides or {}
    value_overrides = artifact_value_overrides or {}
    outcome_overrides = outcome_name_overrides or {}
    authorities = {
        field: digest_value({"authority": field})
        for field in (
            "task_public_spec_digest",
            "arm_treatment_digest",
            "independent_oracle_digest",
            "sandbox_contract_digest",
            "evaluator_a_digest",
            "verifier_b_digest",
            "critical_mutation_catalog_digest",
            "instrument_policy_digest",
            "predicate_registry_digest",
            "trial_crosswalk_digest",
            "generation_revocation_registry_digest",
        )
    }
    manifest = generation.SuiteManifest.from_json(
        {
            "manifest_version": 2,
            "generation": profile.generation,
            "authority_tree_digest": digest_value(
                dict(sorted(authorities.items()))
            ),
            "authority_digests": authorities,
            "runtime_closure_digest": digest_value({"runtime": "closure"}),
            "runtime_bundle_binding_digest": digest_value(
                {"runtime": "binding"}
            ),
            "runtime_bundle_manifest_digest": digest_value(
                {"runtime": "manifest"}
            ),
            "runtime_bundle_inventory_digest": digest_value(
                {"runtime": "inventory"}
            ),
            "schema_family_digest": digest_value({"schema": "family"}),
            "benchmark_base_commit": "1" * 40,
            "benchmark_head_commit": "2" * 40,
            "generated_at": "2026-07-31T00:00:00Z",
            "generator_identity": "task57-successor-fixture",
            "bwrap_path": "/usr/bin/bwrap",
            "bwrap_version": "bubblewrap fixture",
            "bwrap_digest": digest_value({"binary": "bwrap"}),
            "python_executable_path": "/usr/bin/python3",
            "python_executable_digest": digest_value({"binary": "python"}),
            "formal_namespace_limits": (
                profile.formal_namespace_limits.to_json()
            ),
        }
    )
    descriptors = {
        str(item["slot_id"]): item
        for item in generation_slot_descriptors(profile.generation)
    }
    handle = formal_namespace.provision_formal_root(Path(destination))
    try:
        formal_namespace.publish_suite_manifest(handle, manifest)
        included: list[str] = []
        excluded: list[str] = []
        replacements: list[tuple[str, str]] = []
        crosswalk_entries = []
        for slot_id, slot in profile.run_artifact_contract.slots.items():
            outcome = slot.outcomes[
                outcome_overrides.get(slot_id, slot.eligible_outcome)
            ]
            replacements.extend(
                (
                    relation.source_run_id,
                    relation.replacement_run_id,
                )
                for relation in outcome.replacement_relations
            )
            replacement_sources = {
                relation.source_run_id
                for relation in outcome.replacement_relations
            }
            descriptor = descriptors[slot_id]
            for instance in outcome.run_instances:
                lease = formal_namespace.reserve_run(
                    handle,
                    profile.generation,
                    instance.run_id,
                    formal_namespace.RunReservation(
                        task_id=slot.task_id,
                        arm=(
                            "known_bad"
                            if slot.slot_kind == "mutation"
                            else str(descriptor["arm"])
                        ),
                        attempt=attempt_overrides.get(
                            instance.run_id,
                            instance.attempt,
                        ),
                        trial_descriptor_digest=digest_value(
                            {"slot_id": slot_id}
                        ),
                    ),
                )
                for artifact_id, artifact in instance.artifacts.items():
                    if artifact.required_fact_role == "crosswalk_decision":
                        value = (
                            {
                                "trial_status": "infra_invalid",
                                "invalidity_reason": (
                                    "infrastructure_invalid"
                                ),
                                "execution_validity": "invalid",
                                "outcome_validity": "invalid",
                                "episode_judgment": "infra_invalid",
                                "outcome_inclusion": "excluded",
                                "cost_inclusion": "diagnostic_only",
                                "trajectory_inclusion": "excluded",
                                "replacement_allowed": (
                                    instance.run_id
                                    in replacement_sources
                                ),
                            }
                            if instance.closure_disposition == "excluded"
                            else {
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
                        )
                        published = formal_namespace.publish_run_artifact(
                            handle,
                            lease,
                            artifact_id,
                            "crosswalk_decision",
                            value,
                        )
                        crosswalk_entries.append(published)
                    else:
                        formal_namespace.publish_run_artifact(
                            handle,
                            lease,
                            artifact_id,
                            "run_artifact",
                            value_overrides[
                                (instance.run_id, artifact_id)
                            ]
                            if (instance.run_id, artifact_id)
                            in value_overrides
                            else _eligible_artifact_value(
                                slot,
                                descriptor,
                                artifact_id,
                                generation=profile.generation,
                                run_id=instance.run_id,
                                suite_manifest_digest=manifest.digest,
                            ),
                        )
                formal_namespace.seal_run(
                    handle,
                    lease,
                    formal_namespace.RunValidity(
                        execution_validity=(
                            "invalid"
                            if instance.closure_disposition == "excluded"
                            else "valid"
                        ),
                        outcome_validity=(
                            "invalid"
                            if instance.closure_disposition == "excluded"
                            else "valid"
                        ),
                        trajectory_evidence_validity=(
                            "unavailable"
                            if instance.closure_disposition == "excluded"
                            else "complete"
                        ),
                    ),
                    "completed",
                )
                (
                    excluded
                    if instance.closure_disposition == "excluded"
                    else included
                ).append(instance.run_id)
        formal_namespace.seal_generation_index(
            handle,
            formal_namespace.GenerationClosurePlan(
                included_run_ids=tuple(sorted(included)),
                excluded_run_ids=tuple(sorted(excluded)),
                crosswalk_decision_entries=tuple(
                    sorted(crosswalk_entries, key=lambda entry: entry.name)
                ),
                replacements=tuple(sorted(replacements)),
            ),
            authority_source=(
                authority_source if apply_contract_gate else None
            ),
        )
        return handle, manifest
    except BaseException:
        handle.close()
        raise
