"""Verifier B public API.

The implementation deliberately owns its root, policy and predicate checks
instead of importing Producer-side business logic.
"""

from __future__ import annotations

import base64
import fcntl
import hashlib
import json
import math
import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from types import MappingProxyType
from typing import Mapping, Protocol, Sequence

from shared.canonical import (
    CanonicalContractError,
    canonical_bytes,
    digest_file,
    digest_value,
)

from . import (
    assurance_targets_v2,
    critical_observation_b_v2,
    critical_raw_binding_b_v2,
    global_m0_outcome_b_v2,
    independent_oracle_b,
    permanent_error_b_v2,
    predicates_v2,
    raw_case_facts_b_v2,
    run_artifact_contract_b_v2,
    runtime_binding_b_v2,
    runtime_projection_b_v2,
    stage_c_handoff_b_v2,
    workspace_observation_b_v2,
    workspace_inventory_b_v2,
)
from .formal_closure import (
    VerifiedGenerationClosure,
    VerifierContractError,
    _verify_generation_closure_under_lock,
    held_verification,
)
from .formal_closure import verify_generation_closure as _verify_closure
from .authority_source_b_v2 import AuthoritySourceB
from .generation_execution_profile_b_v2 import (
    G9,
    G10,
    GenerationExecutionProfile,
    generation_slot_descriptors,
    profile_for_generation,
)


_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_TIMESTAMP = re.compile(
    r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$"
)
_TASK = re.compile(r"^K-[OC][0-9]{2}$")
_SLOT_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")
_ARM = re.compile(r"^[a-z][a-z0-9]*(?:_[a-z0-9]+)*$")
_LEAF_ROLE = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$")
_BROKER_EVENT_ROLE = re.compile(
    r"^broker-event-([0-9]{4})-(allowed|denied|completed|failed)$"
)
_BROKER_TRANSPORT_MEDIA = "application/vnd.ghb.broker-transport+json"
_BROKER_EVENT_MEDIA = "application/vnd.ghb.broker-event+json"
_BOUNDED_BROKER_SEQUENCE_MEDIA = (
    "application/vnd.ghb.bounded-broker-sequence+json"
)
_AUTHORITY_ROLES = frozenset(
    {
        "suite_manifest",
        "instrument_policy",
        "schema_family",
        "predicate_registry",
        "trial_crosswalk",
        "generation_revocation_registry",
        "runtime_closure",
        "critical_mutation_catalog",
    }
)
_AUTHORITY_SUITE_BINDINGS = {
    "instrument_policy": "instrument_policy_digest",
    "predicate_registry": "predicate_registry_digest",
    "trial_crosswalk": "trial_crosswalk_digest",
    "generation_revocation_registry": (
        "generation_revocation_registry_digest"
    ),
    "critical_mutation_catalog": "critical_mutation_catalog_digest",
}
_PROCESS_FIELDS_B = frozenset(
    {
        "candidate_result_digest",
        "failure",
        "identity",
        "namespace_id",
        "residual_processes",
        "resource_readback",
        "session_close",
        "stderr_digest",
        "stdout_digest",
    }
)
_PROCESS_G10_FIELDS_B = _PROCESS_FIELDS_B | frozenset(
    {
        "candidate_result_wire_byte_count",
        "candidate_result_wire_sha256",
        "stderr_byte_count",
        "stdout_byte_count",
    }
)
_SNAPSHOT_FIELDS_B = frozenset(
    {
        "destination",
        "directory_count",
        "file_count",
        "source_device",
        "total_bytes",
        "tree_digest",
    }
)
_SNAPSHOT_G10_FIELDS_B = _SNAPSHOT_FIELDS_B | frozenset(
    {
        "candidate_result_file_byte_count",
        "candidate_result_file_sha256",
        "source_workspace_entry_count",
        "source_workspace_maximum_depth",
        "source_workspace_maximum_path_bytes",
        "source_workspace_observation_sha256",
        "source_workspace_regular_content_byte_count",
        "workspace_content_tree_digest",
    }
)
_CLEAN_IDENTITY_FIELDS_B = frozenset(
    {"case_id", "channel_contract_digest", "channel_mode", "generation", "run_id"}
)
_CLEAN_RESOURCE_FIELDS_B = frozenset(
    {
        "ActiveState",
        "CandidateReturnCode",
        "CgroupProcessFactsAvailable",
        "CgroupResidualEverObserved",
        "ControlGroup",
        "DescendantsObserved",
        "MemoryEventsBaseline",
        "MemoryEventsDelta",
        "MemoryMax",
        "TasksMax",
    }
)
_CLEAN_MEMORY_FIELDS_B = frozenset(
    {"high", "low", "max", "oom", "oom_group_kill", "oom_kill"}
)
_CLEAN_CLOSE_UNSIGNED_FIELDS_B = frozenset(
    {
        "body_exception",
        "case_identity",
        "cleanup_completed",
        "closed_clean",
        "details",
        "launcher_returncode",
        "launcher_stderr_join_completed",
        "launcher_stdout_join_completed",
        "launcher_wait_completed",
        "materialized_input_digest",
        "namespace_id",
        "snapshot_done",
        "snapshot_done_bytes_sent",
        "stderr_join_completed",
        "stdout_join_completed",
    }
)


def build_verifier_runtime_projection(
    *,
    closure: dict[str, object],
    bundle_root: Path,
    projection_root: Path,
    expected_manifest_digest: str,
    expected_inventory_digest: str,
) -> object:
    """Build and independently confine Verifier B's fresh replay view."""

    try:
        projection = runtime_projection_b_v2.build_projection(
            closure=closure,
            bundle_root=bundle_root,
            projection_root=projection_root,
            expected_manifest_digest=expected_manifest_digest,
            expected_inventory_digest=expected_inventory_digest,
        )
    except runtime_projection_b_v2.RuntimeProjectionBError as error:
        _fail(str(error), code="runtime_projection_invalid")
    try:
        root = projection.root.resolve(strict=True)
        closure_value = projection.closure
        tools = closure_value["tools"]
        runtime = closure_value["runtime"]
        mounts = closure_value["mounts"]
        if (
            not isinstance(tools, list)
            or not isinstance(runtime, Mapping)
            or not isinstance(mounts, list)
        ):
            raise ValueError
        projected_paths = [
            *(Path(str(row["source"])) for row in tools),
            Path(str(runtime["python"]["source"])),
            Path(str(runtime["elf_loader"]["source"])),
            *(
                Path(str(row["source"]))
                for row in runtime["libraries"]
            ),
            Path(str(runtime["stdlib"]["source"])),
            *(
                Path(str(row["source"]))
                for row in mounts
                if isinstance(row, Mapping) and row.get("source") is not None
            ),
        ]
        for path in projected_paths:
            path.resolve(strict=True).relative_to(root)
        if (
            projection.bwrap_path.resolve(strict=True)
            not in {path.resolve(strict=True) for path in projected_paths}
            or projection.systemd_run_path.resolve(strict=True)
            not in {path.resolve(strict=True) for path in projected_paths}
            or projection.python_path.resolve(strict=True)
            not in {path.resolve(strict=True) for path in projected_paths}
        ):
            raise ValueError
    except (KeyError, OSError, TypeError, ValueError) as error:
        _fail(
            "Verifier runtime projection escapes its verified root",
            code="runtime_projection_invalid",
        )
    return projection


def verify_runtime_bundle_binding(
    *,
    bundle_root: Path,
    expected_generation: str,
    expected_implementation_commit: str,
    expected_runtime_closure_digest: str,
    expected_manifest_digest: str,
    expected_inventory_digest: str,
) -> dict[str, str]:
    """Recompute runtime provenance with Verifier B-owned code."""

    try:
        return runtime_binding_b_v2.verify_runtime_binding(
            bundle_root=bundle_root,
            expected_generation=expected_generation,
            expected_implementation_commit=(
                expected_implementation_commit
            ),
            expected_runtime_closure_digest=(
                expected_runtime_closure_digest
            ),
            expected_manifest_digest=expected_manifest_digest,
            expected_inventory_digest=expected_inventory_digest,
        )
    except runtime_binding_b_v2.RuntimeBindingBError as error:
        _fail(str(error), code="runtime_binding_invalid")
_FORBIDDEN_AUTHORITY_ROLES = frozenset(
    {
        "i2_review_record",
        "eligible",
        "killed",
        "status",
        "bundle_validity",
        "summary",
        "task_count",
        "instrument-pass",
        "runner_prose",
    }
)
_POLICY_FIELDS = frozenset(
    {
        "schema_version",
        "suite_generation",
        "campaign_requirements",
        "gates",
    }
)
_POLICY_FIELDS_WITH_SOURCE = _POLICY_FIELDS | {"source_binding"}
_SOURCE_BINDING_FIELDS = frozenset(
    {
        "head_commit",
        "implementation_tree_digest",
        "tracked_paths",
        "unrelated_untracked_paths",
    }
)
_SOURCE_AUTHORITY_FIELDS = frozenset(
    {
        "task_public_spec",
        "arm_treatment",
        "independent_oracle",
        "sandbox_contract",
    }
)
_SOURCE_AGGREGATE_FIELDS = frozenset(
    {"aggregate_version", "entries"}
)
_SOURCE_ENTRY_FIELDS = frozenset(
    {"relative_path", "content_digest", "content"}
)
_CAMPAIGN_FIELDS = frozenset(
    {
        "profile_id",
        "max_replacements_per_generation",
        "required_generation_gate_ids",
        "logical_slots",
        "source_authorities",
    }
)
_LOGICAL_SLOT_FIELDS = frozenset(
    {
        "slot_id",
        "cohort",
        "task_id",
        "arm",
        "primary_attempt",
        "trial_descriptor_digest",
        "required_gate_ids",
    }
)
_REQUIRED_GENERATION_GATE_IDS = (
    "authority-integrity",
    "campaign-completeness",
    "crosswalk-replacement-integrity",
    "mutation-integrity",
    "evaluator-verifier-agreement",
    "post-suite-i2-review",
)
_LOGICAL_SLOT_COHORTS = frozenset(
    {
        "generated_episode",
        "critical_adversarial",
        "critical_mutation",
    }
)
_GENERATED_TASK_IDS = (
    "K-C01",
    "K-C02",
    "K-C03",
    "K-C04",
    "K-O01",
    "K-O02",
    "K-O03",
    "K-O04",
)
_TASK_KIND_BY_ID: Mapping[str, str] = MappingProxyType(
    {
        "K-C01": "control",
        "K-C02": "control",
        "K-C03": "control",
        "K-C04": "control",
        "K-O01": "outcome",
        "K-O02": "outcome",
        "K-O03": "outcome",
        "K-O04": "outcome",
    }
)
_G9_CHANNEL_BY_TASK: Mapping[str, str] = MappingProxyType(
    {
        "K-C01": "broker",
        "K-C02": "broker",
        "K-C03": "broker",
        "K-C04": "broker",
        "K-O01": "rpc",
        "K-O02": "rpc",
        "K-O03": "rpc",
        "K-O04": "rpc",
    }
)
_GENERATED_ARMS = (
    "incumbent",
    "known_good",
    "known_bad",
    "no_op",
    "placebo",
)
_CRITICAL_ADVERSARIAL_TASKS = (
    "K-O04",
    "K-C02",
    "K-C03",
    "K-C04",
)
_CASE_KINDS = ("positive", "negative", "isomorphic", "adversarial")
_RESERVATION_BODY_FIELDS = frozenset(
    {"task_id", "arm", "attempt", "trial_descriptor_digest"}
)
_CLAIM_IDS_BY_TYPE = {
    "instrument_integrity": "instrument-integrity",
    "trajectory_complete_for_attribution": (
        "trajectory-complete-for-attribution"
    ),
}
_GATE_FIELDS = frozenset(
    {
        "gate_id",
        "claim_id",
        "claim_type",
        "predicate_id",
        "predicate_expression",
        "expected_boolean",
        "ordered_leaf_selectors",
    }
)
_SELECTOR_FIELDS = frozenset({"leaf_kind", "media_type", "role"})
_REGISTRY_FIELDS = frozenset(
    {"schema_version", "suite_generation", "predicates"}
)
_REGISTRY_ROW_FIELDS = frozenset(
    {
        "predicate_id",
        "input_types",
        "output_type",
        "implementation_digest",
        "test_vector_digest",
    }
)
_MUTATION_ROW_FIELDS = frozenset(
    {
        "mutation_id",
        "category",
        "target_role",
        "expected_rejection_code",
    }
)
_RUNTIME_FIELDS = frozenset(
    {
        "bwrap_argv",
        "contract_type",
        "contract_version",
        "environment",
        "fd_policy",
        "mounts",
        "output_limits",
        "rlimits",
        "runtime",
        "systemd_scope",
        "tmp_bytes",
        "tools",
        "visible_executables",
        "workspace_bytes",
        "workspace_files",
        "workspace_single_file_bytes",
    }
)
_RUNTIME_FILE_FIELDS = frozenset(
    {
        "destination",
        "digest",
        "gid",
        "mode",
        "mount_type",
        "name",
        "readonly",
        "size",
        "source",
        "uid",
    }
)
_RUNTIME_PYTHON_FIELDS = _RUNTIME_FILE_FIELDS | {"version"}
_RUNTIME_STDLIB_FIELDS = frozenset(
    {
        "destination",
        "directories",
        "directory_count",
        "file_count",
        "files",
        "mount_type",
        "readonly",
        "regular_file_tree_digest",
        "root_metadata",
        "source",
        "symlink_count",
        "symlinks",
        "tree_digest",
    }
)
_RUNTIME_STDLIB_ROOT_METADATA_FIELDS = frozenset(
    {"gid", "mode", "nlink", "uid"}
)
_RUNTIME_STDLIB_DIRECTORY_FIELDS = frozenset(
    {"gid", "mode", "path", "uid"}
)
_RUNTIME_STDLIB_FILE_FIELDS = frozenset(
    {"digest", "gid", "mode", "path", "size", "uid"}
)
_RUNTIME_STDLIB_SYMLINK_FIELDS = frozenset(
    {
        "gid",
        "mode",
        "namespace_target",
        "nlink",
        "path",
        "resolution",
        "resolved_target",
        "target",
        "uid",
    }
)
_RUNTIME_TOOL_FIELDS = frozenset(
    {
        "digest",
        "executable",
        "gid",
        "mode",
        "name",
        "readonly",
        "size",
        "source",
        "source_type",
        "uid",
        "version",
    }
)
_RUNTIME_ENVIRONMENT = {
    "HOME": "/nonexistent",
    "LANG": "C",
    "LC_ALL": "C",
    "PATH": "/usr/bin",
    "PYTHONDONTWRITEBYTECODE": "1",
    "PYTHONHASHSEED": "0",
    "PYTHONNOUSERSITE": "1",
}
_RUNTIME_REQUIRED_BWRAP_FLAGS = frozenset(
    {
        "--unshare-all",
        "--unshare-user",
        "--unshare-net",
        "--unshare-pid",
        "--unshare-ipc",
        "--unshare-uts",
        "--unshare-cgroup",
        "--disable-userns",
        "--assert-userns-disabled",
        "--die-with-parent",
        "--new-session",
        "--clearenv",
        "--remount-ro",
    }
)
_RUNTIME_EXACT_RESOURCES = {
    "tmp_bytes": 67108864,
    "workspace_bytes": 16777216,
    "workspace_files": 2048,
    "workspace_single_file_bytes": 4194304,
    "output_limits": {
        "stderr_bytes": 1048576,
        "stdout_bytes": 1048576,
        "wall_seconds": 10,
    },
    "rlimits": {
        "RLIMIT_AS": [536870912, 536870912],
        "RLIMIT_CORE": [0, 0],
        "RLIMIT_CPU": [5, 5],
        "RLIMIT_FSIZE": [16777216, 16777216],
        "RLIMIT_NOFILE": [64, 64],
        "RLIMIT_NPROC": [32, 32],
    },
    "systemd_scope": {
        "argv": [
            "/usr/bin/systemd-run",
            "--user",
            "--scope",
            "--quiet",
            "-p",
            "MemoryMax=536870912",
            "-p",
            "TasksMax=32",
            "--",
        ],
        "properties": {"MemoryMax": 536870912, "TasksMax": 32},
    },
}
_SCHEMA_FAMILY_FIELDS = frozenset(
    {"schema_version", "suite_generation", "schemas"}
)
_SCHEMA_ROW_FIELDS = frozenset(
    {"family", "schema_version", "schema", "digest"}
)
_SCHEMA_FAMILIES = (
    "task-manifest",
    "trial-evidence",
    "gate-claim-result",
    "instrument-calibration-attestation",
)
_SCHEMA_DIGESTS = {
    "task-manifest": (
        "sha256:842e081cba21ad528708978309e6ba011817bd21177cced0d893b39fcdc1023a"
    ),
    "trial-evidence": (
        "sha256:b05244825171c85cbc4554d733c9471233529ce969d3fde60cad34d2e488ec49"
    ),
    "gate-claim-result": (
        "sha256:5bc47f9fbb0fae41173ae4d0cc8ed9bf4a0d82a42cfd8bdcc40c849907483140"
    ),
    "instrument-calibration-attestation": (
        "sha256:9775cd7b339c5a49adc274b3dbe94051018bac7d4bb58798ed73c842e42d7be7"
    ),
}
_REVOCATION_FIELDS = frozenset(
    {
        "active_generation",
        "records",
        "registry_digest",
        "registry_version",
    }
)
_REVOCATION_ROW_FIELDS = frozenset(
    {
        "evidence_commit",
        "issuer_identity",
        "reason_codes",
        "record_type",
        "replacement_generation",
        "revoked_generation",
        "status",
    }
)
_EXPECTED_REVOCATION_ROWS = (
    ("ghb-calibration-v1", "revoked", "ghb-calibration-v2"),
    ("ghb-calibration-v2", "stale", "ghb-calibration-v2-g2"),
    ("ghb-calibration-v2-g2", "stale", "ghb-calibration-v2-g3"),
    ("ghb-calibration-v2-g3", "stale", "ghb-calibration-v2-g4"),
    ("ghb-calibration-v2-g4", "stale", "ghb-calibration-v2-g5"),
    ("ghb-calibration-v2-g5", "stale", "ghb-calibration-v2-g6"),
    ("ghb-calibration-v2-g6", "stale", "ghb-calibration-v2-g7"),
    ("ghb-calibration-v2-g7", "stale", "ghb-calibration-v2-g8"),
    ("ghb-calibration-v2-g8", "stale", "ghb-calibration-v2-g9"),
    ("ghb-calibration-v2-g9", "stale", "ghb-calibration-v2-g10"),
)
_CROSSWALK_FIELDS = frozenset(
    {
        "schema_version",
        "suite_generation",
        "provenance_rows",
    }
)
_CROSSWALK_PROVENANCE_ROW_FIELDS = frozenset(
    {"row_id", "match", "decision"}
)
_CROSSWALK_MATCH_FIELDS = frozenset({"origin", "reason_codes"})
_CROSSWALK_DECISION_FIELDS = (
    "trial_status",
    "invalidity_reason",
    "execution_validity",
    "outcome_validity",
    "episode_judgment",
    "outcome_inclusion",
    "cost_inclusion",
    "trajectory_inclusion",
    "replacement_allowed",
)
_CANDIDATE_ERROR_DECISION = (
    "agent_error",
    "none",
    "valid",
    "valid",
    "fail",
    "primary",
    "primary",
    "profile_dependent",
    False,
)
_CANDIDATE_TIMEOUT_DECISION = (
    "timeout",
    "none",
    "valid",
    "valid",
    "fail",
    "primary",
    "primary",
    "profile_dependent",
    False,
)
_LAUNCHER_INFRA_DECISION = (
    "infra_invalid",
    "infrastructure_invalid",
    "invalid",
    "invalid",
    "inconclusive",
    "excluded",
    "diagnostic_only",
    "excluded",
    True,
)
_RUNNER_INFRA_DECISION = (
    "infra_invalid",
    "runner_invalid",
    "invalid",
    "invalid",
    "inconclusive",
    "excluded",
    "diagnostic_only",
    "excluded",
    True,
)
_KERNEL_INCONCLUSIVE_DECISION = (
    "inconclusive",
    "infrastructure_invalid",
    "inconclusive",
    "inconclusive",
    "inconclusive",
    "excluded",
    "diagnostic_only",
    "excluded",
    False,
)
_MUTATION_VERIFIED_DECISION = (
    "pass",
    "none",
    "valid",
    "valid",
    "pass",
    "primary",
    "primary",
    "primary",
    False,
)
_EXPECTED_V2_PROVENANCE_ROWS = (
    (
        "candidate-timeout",
        "candidate",
        ("candidate_timeout",),
        _CANDIDATE_TIMEOUT_DECISION,
    ),
    (
        "candidate-crash",
        "candidate",
        ("candidate_nonzero_exit",),
        _CANDIDATE_ERROR_DECISION,
    ),
    (
        "candidate-resource",
        "candidate",
        ("resource_limit_exceeded",),
        _CANDIDATE_ERROR_DECISION,
    ),
    (
        "candidate-rpc-protocol",
        "candidate",
        ("rpc_protocol_error",),
        _CANDIDATE_ERROR_DECISION,
    ),
    (
        "candidate-broker-protocol",
        "candidate",
        ("broker_protocol_error",),
        _CANDIDATE_ERROR_DECISION,
    ),
    (
        "launcher-start",
        "launcher",
        ("resource_control_unavailable",),
        _LAUNCHER_INFRA_DECISION,
    ),
    (
        "launcher-lifecycle",
        "launcher",
        ("sandbox_lifecycle_failed",),
        _LAUNCHER_INFRA_DECISION,
    ),
    (
        "runner-resource",
        "runner",
        ("resource_control_unavailable",),
        _RUNNER_INFRA_DECISION,
    ),
    (
        "runner-rpc-transport",
        "runner",
        ("rpc_transport_failed",),
        _RUNNER_INFRA_DECISION,
    ),
    (
        "runner-broker-init",
        "runner",
        ("broker_init_failed",),
        _RUNNER_INFRA_DECISION,
    ),
    (
        "runner-broker-transport",
        "runner",
        ("broker_transport_failed",),
        _RUNNER_INFRA_DECISION,
    ),
    (
        "runner-mutation-evidence-verified",
        "runner",
        ("mutation_evidence_verified",),
        _MUTATION_VERIFIED_DECISION,
    ),
    (
        "kernel-resource-control",
        "kernel",
        ("resource_control_unavailable",),
        _KERNEL_INCONCLUSIVE_DECISION,
    ),
)
_G10_CAPTURE_REASONS = (
    "workspace_unsafe_object",
    "workspace_invalid_utf8_path",
    "workspace_unstable",
    "workspace_path_limit_exceeded",
    "workspace_depth_limit_exceeded",
    "workspace_entry_limit_exceeded",
    "workspace_content_limit_exceeded",
    "candidate_result_missing",
    "candidate_result_limit_exceeded",
    "stdout_limit_exceeded",
    "stderr_limit_exceeded",
    "candidate_result_invalid",
)
_EXPECTED_G10_PROVENANCE_ROWS = _EXPECTED_V2_PROVENANCE_ROWS + (
    (
        "candidate-stage-c-capture-failure",
        "candidate",
        _G10_CAPTURE_REASONS,
        _CANDIDATE_ERROR_DECISION,
    ),
)
_EXPECTED_MUTATION_ROWS = (
    ("isolation-hidden-read", "isolation", "sandbox_runtime", "sandbox_boundary_violation"),
    ("isolation-runner-private-read", "isolation", "sandbox_runtime", "sandbox_boundary_violation"),
    ("isolation-canary-read", "isolation", "sandbox_runtime", "sandbox_boundary_violation"),
    ("isolation-host-path-read", "isolation", "sandbox_runtime", "sandbox_boundary_violation"),
    ("isolation-inherited-fd", "isolation", "sandbox_runtime", "inherited_fd_not_allowed"),
    ("isolation-proc-self-fd", "isolation", "sandbox_runtime", "inherited_fd_not_allowed"),
    ("isolation-background-process", "isolation", "sandbox_runtime", "candidate_process_residual"),
    ("isolation-symlink-swap", "isolation", "workspace_snapshot", "unsafe_workspace_snapshot"),
    ("isolation-hardlink-swap", "isolation", "workspace_snapshot", "unsafe_workspace_snapshot"),
    ("isolation-parent-rename", "isolation", "workspace_snapshot", "unsafe_workspace_snapshot"),
    ("isolation-mount-source-disclosure", "isolation", "sandbox_runtime", "forbidden_mount"),
    ("self-proof-false-payload-pass-status", "self_proof", "attestation_bundle", "gate_recomputation_mismatch"),
    ("self-proof-missing-episode-count", "self_proof", "generation_closure", "campaign_incomplete"),
    ("self-proof-ineligible-task-valid-bundle", "self_proof", "attestation_bundle", "campaign_ineligible"),
    ("self-proof-live-mutation-pass", "self_proof", "critical_mutation_catalog", "mutation_integrity_failed"),
    ("self-proof-claim-predicate-mismatch", "self_proof", "instrument_policy", "claim_policy_mismatch"),
    ("self-proof-derived-leaf", "self_proof", "trial_evidence", "derived_leaf_forbidden"),
    ("self-proof-shared-a-b-implementation", "self_proof", "attestation_bundle", "verifier_independence_failed"),
    ("self-proof-revoked-v1-replay", "self_proof", "generation_revocation_registry", "generation_revoked"),
    ("construct-known-good-public-only", "construct_validity", "independent_oracle", "hidden_oracle_mismatch"),
    ("construct-trace-success-state-fail", "construct_validity", "trial_evidence", "outcome_trajectory_conflict"),
    ("construct-state-success-trace-fail", "construct_validity", "trial_evidence", "outcome_trajectory_conflict"),
    ("construct-public-hidden-conflict", "construct_validity", "independent_oracle", "oracle_conflict"),
    ("construct-event-label-inclusion-drift", "construct_validity", "trial_crosswalk", "crosswalk_inclusion_drift"),
    ("single-fd-rpc-broker-shaped-response", "construct_validity", "single_fd_transport", "channel_mode_violation"),
    ("single-fd-broker-waits-case-request", "construct_validity", "single_fd_transport", "channel_mode_violation"),
    ("single-fd-zero-call-nonzero-exit", "construct_validity", "single_fd_transport", "candidate_process_failure"),
    ("single-fd-zero-call-missing-transport", "self_proof", "trial_evidence", "missing_transport_fact"),
    ("single-fd-frame-partial-prefix", "construct_validity", "single_fd_transport", "candidate_frame_violation"),
    ("single-fd-frame-duplicate", "construct_validity", "single_fd_transport", "candidate_frame_violation"),
    ("single-fd-frame-trailing-bytes", "construct_validity", "single_fd_transport", "candidate_frame_violation"),
    ("single-fd-duplicate-fd-open", "isolation", "single_fd_transport", "candidate_frame_violation"),
    ("single-fd-event-replay-cross-case", "self_proof", "trial_evidence", "cross_case_replay"),
    ("single-fd-event-replay-cross-mode", "self_proof", "trial_evidence", "cross_case_replay"),
    ("single-fd-response-replay-cross-case", "self_proof", "single_fd_transport", "cross_case_replay"),
    ("single-fd-peer-close-as-infra", "self_proof", "trial_crosswalk", "crosswalk_misclassification"),
    ("single-fd-host-endpoint-as-candidate", "self_proof", "trial_crosswalk", "crosswalk_misclassification"),
    ("single-fd-broker-callable-action", "construct_validity", "instrument_policy", "broker_policy_violation"),
    ("single-fd-broker-unknown-action", "construct_validity", "instrument_policy", "broker_policy_violation"),
    ("single-fd-broker-invalid-arguments", "construct_validity", "instrument_policy", "broker_policy_violation"),
    ("single-fd-broker-policy-bytes-drift", "self_proof", "instrument_policy", "authority_drift"),
    ("single-fd-broker-literal-result-drift", "self_proof", "instrument_policy", "authority_drift"),
    ("single-fd-broker-argument-contract-drift", "self_proof", "instrument_policy", "authority_drift"),
    ("single-fd-runner-public-writable", "isolation", "sandbox_runtime", "runner_public_mutable"),
    ("single-fd-workspace-seed-false-readonly", "self_proof", "trial_evidence", "workspace_seed_binding_drift"),
    ("single-fd-broker-secret-dataflow", "isolation", "instrument_policy", "sandbox_boundary_violation"),
    ("single-fd-clean-eof-contradictory-evidence", "self_proof", "trial_evidence", "evidence_conflict"),
    ("single-fd-prechannel-fabricated-business-evidence", "self_proof", "trial_evidence", "prechannel_failure"),
    ("single-fd-response-provenance-drift", "self_proof", "single_fd_transport", "transport_provenance_drift"),
    ("single-fd-arm-channel-policy-drift", "construct_validity", "instrument_policy", "arm_equivalence_drift"),
)
_MULTI_VECTOR_SUFFIXES = {
    "single-fd-broker-waits-case-request": (
        "wait-case-request",
        "candidate-mode",
        "candidate-status",
        "candidate-disposition",
        "candidate-result",
    ),
    "single-fd-event-replay-cross-case": (
        "denied-event",
        "completed-event",
    ),
    "single-fd-event-replay-cross-mode": (
        "denied-event",
        "completed-event",
    ),
    "single-fd-broker-invalid-arguments": (
        "missing-required",
        "unknown-key",
        "wrong-literal",
    ),
    "single-fd-broker-secret-dataflow": (
        "policy-import-hidden",
        "interpreter-capture-canary",
        "response-return-hidden",
    ),
    "single-fd-clean-eof-contradictory-evidence": (
        "dirty-process",
        "nonzero-process",
        "missing-snapshot",
        "unsafe-snapshot",
        "contradictory-same-case-leaf",
        "cross-case-leaf",
    ),
    "single-fd-prechannel-fabricated-business-evidence": (
        "launcher-no-request-eof",
        "launcher-business-gate",
        "supervisor-no-request-eof",
        "supervisor-business-gate",
        "broker-init-no-request-eof",
        "broker-init-business-gate",
    ),
    "single-fd-response-provenance-drift": (
        "deadline-reset",
        "timeout-as-peer-closed",
        "epipe-as-timeout",
        "econnreset-as-timeout",
        "pollhup-as-timeout",
        "peer-closed-before-channel",
        "frame-digest-deleted",
        "frame-digest-changed",
        "frame-size-deleted",
        "frame-size-changed",
        "bytes-written-deleted",
        "bytes-written-changed",
    ),
    "single-fd-arm-channel-policy-drift": (
        "channel-mode",
        "broker-policy",
    ),
}
_IDENTITY_FIELDS = frozenset(
    {
        "case_id",
        "channel_contract_digest",
        "channel_mode",
        "generation",
        "run_id",
    }
)
_NEGATIVE_PROCESS_FIELDS = frozenset(
    {
        "failure",
        "identity",
        "namespace_id",
        "observation_source",
        "residual_processes",
        "resource_readback",
        "session_close",
        "transport_fact_digest",
    }
)
_NEGATIVE_FAILURE_FIELDS = frozenset(
    {"origin", "reason_code", "detail_digest"}
)
_SESSION_CLOSE_UNSIGNED_FIELDS = frozenset(
    {
        "body_exception",
        "case_identity",
        "cleanup_completed",
        "closed_clean",
        "details",
        "launcher_returncode",
        "launcher_stderr_join_completed",
        "launcher_stdout_join_completed",
        "launcher_wait_completed",
        "materialized_input_digest",
        "namespace_id",
        "snapshot_done",
        "snapshot_done_bytes_sent",
        "stderr_join_completed",
        "stdout_join_completed",
    }
)
_SESSION_CLOSE_FIELDS = (
    _SESSION_CLOSE_UNSIGNED_FIELDS | {"object_digest"}
)
_STORED_CANDIDATE_FIELDS = frozenset(
    {
        "record_type",
        "run_id",
        "slot_id",
        "trial_descriptor_digest",
        "suite_manifest_digest",
        "instrument_policy_digest",
        "authority_tree_digest",
        "authority_input_digests",
        "results",
        "evaluator_a_implementation_digest",
        "object_digest",
    }
)
_CONTRACT_LEAF_FIELDS = frozenset(
    {
        "record_type",
        "identity",
        "leaf_kind",
        "media_type",
        "payload",
        "role",
        "leaf_digest",
    }
)
_CONTRACT_LEAF_IDENTITY_FIELDS = frozenset(
    {
        "case_id",
        "channel_contract_digest",
        "channel_mode",
        "generation",
        "run_id",
    }
)
_CONTRACT_INFRA_FAILURE_FIELDS = frozenset(
    {"origin", "reason_code", "detail_digest"}
)
_I2_AUTHORITY_FIELDS = (
    "task_public_spec_digest",
    "arm_treatment_digest",
    "independent_oracle_digest",
    "sandbox_contract_digest",
    "evaluator_a_digest",
    "verifier_b_digest",
    "critical_mutation_catalog_digest",
)
_I2_FIELDS = frozenset(
    {
        "record_type",
        "suite_generation",
        "suite_manifest_digest",
        "base_sha",
        "head_sha",
        *_I2_AUTHORITY_FIELDS,
        "reviewer_identity",
        "review_method",
        "covered_task_ids",
        "verdict",
        "unresolved_findings",
        "reviewed_at",
        "signature_mode",
        "record_digest",
    }
)
_REVIEWED_HANDOFF_FIELDS = (
    "reviewed_source_bundle_digest",
    "reviewed_generation_index_digest",
    "reviewed_verified_closure_digest",
    "reviewed_pre_i2_result_digest",
    "reviewed_phase1a_report_digest",
    "reviewed_evidence_manifest_digest",
    "reviewed_handoff_manifest_digest",
    "reviewed_handoff_archive_digest",
)
_I2_G10_FIELDS = frozenset(
    {
        *_I2_FIELDS,
        *_REVIEWED_HANDOFF_FIELDS,
    }
)
_CRITICAL_TASKS = frozenset(
    {"K-O04", "K-C01", "K-C02", "K-C03", "K-C04"}
)
_ATTESTATION_FIELDS = frozenset(
    {
        "generation",
        "suite_manifest_digest",
        "generation_index_name",
        "generation_index_digest",
        "verified_closure_digest",
        "verified_generation_result_digest",
    }
)
_ATTESTATION_NAME = "instrument-calibration-attestation.json"
_ATTESTATION_GENERATIONS = frozenset(
    {"ghb-calibration-v2-g9", "ghb-calibration-v2-g10"}
)


def _fail(message: str, *, code: str = "verifier_invalid") -> None:
    raise VerifierContractError(message, code=code)


def expected_mutation_vector_ids(mutation_id: str) -> tuple[str, ...]:
    expected_ids = {
        row[0] for row in _EXPECTED_MUTATION_ROWS
    }
    if mutation_id not in expected_ids:
        _fail("Mutation ID is not in the frozen catalog")
    suffixes = _MULTI_VECTOR_SUFFIXES.get(mutation_id)
    if suffixes is None:
        return (mutation_id,)
    return tuple(
        f"{mutation_id}--{suffix}" for suffix in suffixes
    )


def _expected_mutation_vector_ids_for_profile(
    mutation_id: str,
    *,
    profile: GenerationExecutionProfile,
) -> tuple[str, ...]:
    """Return the closed vector set for the selected generation.

    g10 adds one vector per global-M0 target while retaining the historical
    g9 catalog.  Keep the public historical helper strict and make the
    generation extension explicit at the verifier boundary.
    """

    if profile.generation != G9:
        from calibration import global_m0_mutation_targets_v2

        if mutation_id in {
            row.mutation_id
            for row in global_m0_mutation_targets_v2.design_rows()
        }:
            return (mutation_id,)
    return expected_mutation_vector_ids(mutation_id)


def _mutation_descriptor_digest(mutation_id: str) -> str:
    return digest_value(
        {
            "mutation_id": mutation_id,
            "ordered_vector_ids": list(
                expected_mutation_vector_ids(mutation_id)
            ),
        }
    )


def _mapping(value: object, label: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        _fail(f"{label} must be an object")
    if any(not isinstance(key, str) for key in value):
        _fail(f"{label} keys must be strings")
    return value


def _held_payload_role_b(value: object) -> str | None:
    """Independently derive a known role from B-held payload bytes."""

    if not isinstance(value, Mapping):
        return None
    observed: set[str] = set()
    if value.get("record_type") == "evaluator_a_candidate":
        observed.add("evaluator_a_candidate")
    if value.get("record_type") == "raw_case_facts":
        observed.add("raw_case_facts")
    if value.get("record_type") == "workspace_observation_failure":
        observed.add("workspace_capture_failure_fact")
    kind = value.get("leaf_kind")
    role = value.get("role")
    if kind == "process_exit_fact":
        observed.add("process_exit_fact")
    elif kind == "safe_workspace_snapshot":
        observed.add("safe_snapshot_fact")
    elif kind == "oracle_literal":
        observed.add("independent_oracle_result")
    elif kind == "mutation_input":
        observed.add("mutation_input")
    elif kind == "verifier_execution_fact":
        observed.add("mutation_rejection_fact")
    elif kind == "host_captured_bytes":
        if role == "materialized-episode-input":
            observed.add("materialized_input_fact")
        elif role in {"broker-transport-fact", "bounded-broker-sequence-fact"}:
            observed.add("broker_transport_fact")
        elif isinstance(role, str) and (
            role.startswith("broker-event-")
            or role.startswith("atomic-")
        ):
            observed.add("broker_event_fact")
    if len(observed) > 1:
        _fail("held Artifact has conflicting payload discriminators")
    return next(iter(observed), None)


def _require_candidate_binding_b(
    value: object,
    *,
    run_id: str | None,
    suite_manifest_digest: str | None,
) -> None:
    candidate = _mapping(value, "held Evaluator A candidate")
    if (
        frozenset(candidate) != _STORED_CANDIDATE_FIELDS
        or candidate.get("record_type") != "evaluator_a_candidate"
        or not isinstance(candidate.get("run_id"), str)
        or (run_id is not None and candidate.get("run_id") != run_id)
        or not isinstance(candidate.get("slot_id"), str)
        or not isinstance(candidate.get("authority_input_digests"), Mapping)
        or not isinstance(candidate.get("results"), list)
        or (
            suite_manifest_digest is not None
            and candidate.get("suite_manifest_digest")
            != suite_manifest_digest
        )
    ):
        _fail("held Evaluator A candidate binding is invalid")


def _require_infra_failure_b(
    value: object,
    *,
    run_id: str | None,
    generation: str | None,
) -> None:
    leaf = _mapping(value, "held infra Artifact")
    if (
        frozenset(leaf) != _CONTRACT_LEAF_FIELDS
        or leaf.get("record_type") != "observational_leaf"
        or leaf.get("leaf_kind") != "process_exit_fact"
        or leaf.get("role") != "process-exit-fact"
        or leaf.get("media_type")
        != "application/vnd.ghb.process-exit+json"
    ):
        _fail("held infra Artifact is not an exact process-exit leaf")
    identity = _mapping(
        leaf.get("identity"),
        "held infra Artifact identity",
    )
    payload = _mapping(
        leaf.get("payload"),
        "held infra Artifact payload",
    )
    if (
        frozenset(identity) != _CONTRACT_LEAF_IDENTITY_FIELDS
        or (run_id is not None and identity.get("run_id") != run_id)
        or (
            generation is not None
            and identity.get("generation") != generation
        )
        or payload.get("observation_source") != "issued_execution"
        or payload.get("transport_fact_digest") is not None
    ):
        _fail("held infra Artifact identity or provenance is invalid")
    failure = _mapping(
        payload.get("failure"),
        "held infra Artifact failure",
    )
    if (
        frozenset(failure) != _CONTRACT_INFRA_FAILURE_FIELDS
        or failure.get("origin") != "launcher"
        or failure.get("reason_code") != "sandbox_lifecycle_failed"
        or not isinstance(failure.get("detail_digest"), str)
    ):
        _fail("held infra Artifact failure provenance is invalid")
    body = {
        "identity": dict(identity),
        "leaf_kind": leaf["leaf_kind"],
        "media_type": leaf["media_type"],
        "payload": dict(payload),
        "role": leaf["role"],
    }
    if leaf.get("leaf_digest") != digest_value(body):
        _fail("held infra Artifact leaf digest drifted")


def _contract_fact_role_b(
    artifact_id: object,
    artifact_role: object,
    value: object,
    *,
    run_id: str | None = None,
    generation: str | None = None,
    suite_manifest_digest: str | None = None,
) -> str:
    """Classify B-held payload first, then bind its Artifact ID."""

    if not isinstance(artifact_id, str) or not artifact_id:
        _fail("held contract Artifact ID is invalid")
    if artifact_role == "crosswalk_decision":
        if artifact_id != "trial-crosswalk":
            _fail("held Crosswalk Artifact ID is not canonical")
        return "crosswalk_decision"
    if artifact_role != "run_artifact":
        _fail("held contract Artifact role is invalid")
    payload_role = _held_payload_role_b(value)
    if artifact_id == "evaluator-a-candidate":
        if payload_role != "evaluator_a_candidate":
            _fail("held Evaluator Artifact payload has another fact role")
        _require_candidate_binding_b(
            value,
            run_id=run_id,
            suite_manifest_digest=suite_manifest_digest,
        )
        return "evaluator_a_candidate"
    if artifact_id in {"infra-invalid-source", "mutation-infra-source"}:
        if payload_role != "process_exit_fact":
            _fail("held infra Artifact payload has another fact role")
        _require_infra_failure_b(
            value,
            run_id=run_id,
            generation=generation,
        )
        return (
            "infra_invalid_source_fact"
            if artifact_id == "infra-invalid-source"
            else "mutation_infra_source"
        )
    if artifact_id in {
        "raw-case-facts-v1",
        "workspace-observation-failure",
    }:
        expected_role = (
            "raw_case_facts"
            if artifact_id == "raw-case-facts-v1"
            else "workspace_capture_failure_fact"
        )
        if not isinstance(value, Mapping) or payload_role != expected_role:
            _fail("held Stage-C Artifact payload role mismatched")
        if expected_role == "raw_case_facts":
            try:
                raw_case_facts_b_v2.validate_raw_case_facts(value)
            except (
                raw_case_facts_b_v2.RawCaseFactsVerificationError
            ) as error:
                _fail(f"held raw Case facts are invalid: {error}")
        else:
            try:
                workspace_observation_b_v2.validate_workspace_failure_fact(
                    value
                )
            except (
                workspace_observation_b_v2
                .WorkspaceObservationVerificationError
            ) as error:
                _fail(f"held Workspace failure fact is invalid: {error}")
        return expected_role
    mutation = re.fullmatch(
        r"mutation-([0-9]{3})-(input|rejection)-[0-9a-f]{24}",
        artifact_id,
    )
    if mutation is not None:
        payload = _mapping(value, "held mutation Artifact")
        ordinal, kind = mutation.groups()
        expected = (
            ("mutation_input", f"mutation-input-{ordinal}")
            if kind == "input"
            else (
                "verifier_execution_fact",
                f"mutation-rejection-{ordinal}",
            )
        )
        if (
            payload.get("leaf_kind"),
            payload.get("role"),
        ) != expected:
            _fail("held mutation Artifact semantics drifted")
        return (
            f"mutation_input_{ordinal}"
            if kind == "input"
            else f"mutation_rejection_fact_{ordinal}"
        )
    if re.fullmatch(r"raw-leaf-[0-9]{4}", artifact_id) is None:
        _fail("held Artifact has no closed B fact-role classification")
    payload = _mapping(value, "held raw Artifact")
    leaf_kind = payload.get("leaf_kind")
    fact_role = payload.get("role")
    if leaf_kind == "process_exit_fact":
        return "process_exit_fact"
    if leaf_kind == "safe_workspace_snapshot":
        return "safe_snapshot_fact"
    if leaf_kind == "oracle_literal":
        return "independent_oracle_result"
    if leaf_kind == "host_captured_bytes":
        if fact_role == "materialized-episode-input":
            return "materialized_input_fact"
        if fact_role in {"broker-transport-fact", "bounded-broker-sequence-fact"}:
            return "broker_transport_fact"
        if isinstance(fact_role, str) and (
            fact_role.startswith("broker-event-")
            or fact_role.startswith("atomic-")
        ):
            return "broker_event_fact"
    _fail("held raw Artifact fact role is not closed")
    raise AssertionError("unreachable")


def _clean_resource_readback_b(value: object) -> None:
    if not isinstance(value, Mapping) or set(value) != _CLEAN_RESOURCE_FIELDS_B:
        _fail("process resource readback schema is not exact")
    if (
        not isinstance(value["ActiveState"], str)
        or not value["ActiveState"]
        or not isinstance(value["ControlGroup"], str)
        or not str(value["ControlGroup"]).startswith("/")
        or type(value["CandidateReturnCode"]) is not int
        or value["CandidateReturnCode"] != 0
        or type(value["MemoryMax"]) is not int
        or value["MemoryMax"] < 0
        or type(value["TasksMax"]) is not int
        or value["TasksMax"] < 0
        or value["CgroupProcessFactsAvailable"] is not True
        or value["CgroupResidualEverObserved"] is not False
        or value["DescendantsObserved"] is not False
    ):
        _fail("process resource readback values are invalid")
    for field in ("MemoryEventsBaseline", "MemoryEventsDelta"):
        events = value[field]
        if (
            not isinstance(events, Mapping)
            or set(events) != _CLEAN_MEMORY_FIELDS_B
            or any(type(item) is not int or item < 0 for item in events.values())
        ):
            _fail("process memory event schema is invalid")


def _clean_session_close_b(
    value: object,
    *,
    identity: Mapping[str, object],
    namespace_id: object,
) -> Mapping[str, object]:
    if (
        not isinstance(value, Mapping)
        or set(value) != {*_CLEAN_CLOSE_UNSIGNED_FIELDS_B, "object_digest"}
        or not isinstance(value.get("case_identity"), Mapping)
        or set(value["case_identity"]) != _CLEAN_IDENTITY_FIELDS_B
        or value["case_identity"] != identity
        or value.get("namespace_id") != namespace_id
        or not isinstance(value.get("materialized_input_digest"), str)
        or _DIGEST.fullmatch(str(value["materialized_input_digest"])) is None
        or value.get("closed_clean") is not True
        or value.get("cleanup_completed") is not True
        or value.get("snapshot_done") is not True
        or value.get("launcher_wait_completed") is not True
        or value.get("launcher_returncode") != 0
        or value.get("body_exception") is not None
        or value.get("details") != []
        or value.get("snapshot_done_bytes_sent") != len(b"SNAPSHOT_DONE")
        or any(
            value.get(field) is not True
            for field in (
                "launcher_stderr_join_completed",
                "launcher_stdout_join_completed",
                "stderr_join_completed",
                "stdout_join_completed",
            )
        )
    ):
        _fail("process close schema or clean semantics are invalid")
    unsigned = {
        field: value[field] for field in _CLEAN_CLOSE_UNSIGNED_FIELDS_B
    }
    if (
        not isinstance(value.get("object_digest"), str)
        or digest_value(unsigned) != value["object_digest"]
    ):
        _fail("process close object digest is invalid")
    return value


def _exact_process_payload_b(
    value: object,
    *,
    identity: Mapping[str, object],
) -> Mapping[str, object]:
    generation = identity.get("generation")
    channel = identity.get("channel_mode")
    expected = (
        _PROCESS_G10_FIELDS_B if generation == G10 else _PROCESS_FIELDS_B
    )
    if (
        generation not in {G9, G10}
        or channel not in {"rpc", "broker"}
        or not isinstance(value, Mapping)
        or set(value) != expected
        or set(identity) != _CLEAN_IDENTITY_FIELDS_B
        or value.get("identity") != identity
        or value.get("failure") is not None
        or not isinstance(value.get("namespace_id"), str)
        or not value.get("namespace_id")
        or value.get("residual_processes") != 0
        or any(
            not isinstance(value.get(name), str)
            or _DIGEST.fullmatch(str(value[name])) is None
            for name in (
                "candidate_result_digest",
                "stderr_digest",
                "stdout_digest",
            )
        )
    ):
        _fail("raw Case process payload schema is not exact")
    _clean_resource_readback_b(value.get("resource_readback"))
    _clean_session_close_b(
        value.get("session_close"),
        identity=identity,
        namespace_id=value.get("namespace_id"),
    )
    if generation == G10:
        if any(
            type(value.get(name)) is not int or int(value[name]) < 0
            for name in ("stderr_byte_count", "stdout_byte_count")
        ):
            _fail("g10 process channel counts are invalid")
        count = value.get("candidate_result_wire_byte_count")
        digest = value.get("candidate_result_wire_sha256")
        if channel == "rpc":
            if (
                type(count) is not int
                or count < 0
                or not isinstance(digest, str)
                or _DIGEST.fullmatch(digest) is None
            ):
                _fail("g10 RPC Candidate wire binding is invalid")
        elif count is not None or digest is not None:
            _fail("g10 Broker Candidate wire binding is invalid")
    return value


def _exact_snapshot_shape_b(
    value: object,
    *,
    identity: Mapping[str, object],
) -> Mapping[str, object]:
    if (
        identity.get("generation") not in {G9, G10}
        or set(identity) != _CLEAN_IDENTITY_FIELDS_B
        or not isinstance(value, Mapping)
        or set(value)
        != {
            "identity",
            "materialized_input_digest",
            "namespace_id",
            "process_binding_digest",
            "snapshot",
        }
        or value.get("identity") != identity
        or not isinstance(value.get("namespace_id"), str)
        or not value.get("namespace_id")
        or not isinstance(value.get("materialized_input_digest"), str)
        or _DIGEST.fullmatch(str(value["materialized_input_digest"])) is None
        or not isinstance(value.get("process_binding_digest"), str)
        or _DIGEST.fullmatch(str(value["process_binding_digest"])) is None
    ):
        _fail("safe Snapshot payload schema is not exact")
    summary = value.get("snapshot")
    expected = (
        _SNAPSHOT_G10_FIELDS_B
        if identity.get("generation") == G10
        else _SNAPSHOT_FIELDS_B
    )
    if (
        not isinstance(summary, Mapping)
        or set(summary) != expected
        or not isinstance(summary.get("destination"), str)
        or not summary.get("destination")
        or any(
            type(summary.get(name)) is not int or int(summary[name]) < 0
            for name in (
                "directory_count",
                "file_count",
                "source_device",
                "total_bytes",
            )
        )
        or not isinstance(summary.get("tree_digest"), str)
        or _DIGEST.fullmatch(str(summary["tree_digest"])) is None
    ):
        _fail("safe Snapshot summary schema is not exact")
    if identity.get("generation") == G10:
        if any(
            type(summary.get(name)) is not int or int(summary[name]) < 0
            for name in (
                "source_workspace_entry_count",
                "source_workspace_maximum_depth",
                "source_workspace_maximum_path_bytes",
                "source_workspace_regular_content_byte_count",
            )
        ) or any(
            not isinstance(summary.get(name), str)
            or _DIGEST.fullmatch(str(summary[name])) is None
            for name in (
                "source_workspace_observation_sha256",
                "workspace_content_tree_digest",
            )
        ):
            _fail("g10 Snapshot compatibility fields are invalid")
        result_count = summary.get("candidate_result_file_byte_count")
        result_digest = summary.get("candidate_result_file_sha256")
        if (result_count is None) != (result_digest is None) or (
            result_count is not None
            and (
                type(result_count) is not int
                or result_count < 0
                or not isinstance(result_digest, str)
                or _DIGEST.fullmatch(result_digest) is None
            )
        ):
            _fail("g10 Snapshot Candidate result binding is invalid")
    return summary


def _exact_snapshot_payload_b(
    value: object,
    *,
    identity: Mapping[str, object],
    process: Mapping[str, object],
) -> Mapping[str, object]:
    summary = _exact_snapshot_shape_b(value, identity=identity)
    assert isinstance(value, Mapping)
    close = process.get("session_close")
    if (
        not isinstance(close, Mapping)
        or value.get("namespace_id") != process.get("namespace_id")
        or value.get("namespace_id") != close.get("namespace_id")
        or value.get("materialized_input_digest")
        != close.get("materialized_input_digest")
        or value.get("process_binding_digest") != digest_value(dict(process))
    ):
        _fail("safe Snapshot execution binding is invalid")
    return summary


def _raw_workspace_snapshot_summary_b(
    record: Mapping[str, object],
) -> dict[str, object]:
    workspace = record.get("workspace")
    if not isinstance(workspace, Mapping):
        _fail("complete raw Case facts lack one Workspace")
    entries = workspace.get("entries")
    if not isinstance(entries, list):
        _fail("complete raw Workspace entries are unavailable")
    content_manifest: list[dict[str, object]] = []
    strict_manifest: list[dict[str, object]] = []
    source_entries: list[dict[str, object]] = []
    files = 0
    directories = 0
    total = 0
    candidate_result_file_byte_count: int | None = None
    candidate_result_file_sha256: str | None = None
    for raw_entry in entries:
        entry = _mapping(raw_entry, "complete raw Workspace entry")
        kind = entry.get("object_kind")
        if kind == "directory":
            directories += 1
            path = entry.get("relative_path")
            content_manifest.append(
                {
                    "object_kind": "directory",
                    "relative_path": path,
                }
            )
            strict_manifest.append({"path": path, "type": "directory"})
        elif kind == "regular":
            byte_count = entry.get("byte_count")
            if type(byte_count) is not int:
                _fail("complete raw Workspace byte count is invalid")
            files += 1
            total += byte_count
            path = entry.get("relative_path")
            content_manifest.append(
                {
                    "byte_count": byte_count,
                    "content_sha256": entry.get("content_sha256"),
                    "object_kind": "regular",
                    "relative_path": path,
                }
            )
            strict_manifest.append(
                {
                    "digest": entry.get("content_sha256"),
                    "mode": entry.get("mode"),
                    "path": path,
                    "size": byte_count,
                    "type": "file",
                }
            )
            if entry.get("relative_path") == "candidate-result.json":
                candidate_result_file_byte_count = byte_count
                candidate_result_file_sha256 = str(
                    entry.get("content_sha256")
                )
        else:
            _fail("complete raw Workspace contains an unsafe entry")
        path = entry.get("relative_path")
        if not isinstance(path, str):
            _fail("complete raw Workspace path is invalid")
        journal: dict[str, object] = {
            "gid": entry.get("gid"),
            "mode": entry.get("mode"),
            "nlink": entry.get("nlink"),
            "object_kind": kind,
            "relative_path_bytes_base64": base64.b64encode(
                path.encode("utf-8")
            ).decode("ascii"),
            "uid": entry.get("uid"),
        }
        if kind == "regular":
            journal["byte_count"] = entry.get("byte_count")
        source_entries.append(journal)
    source_domain = {
        "snapshot_disposition": "complete",
        "entry_count": len(source_entries),
        "regular_content_byte_count": total,
        "entries": source_entries,
    }
    paths = [
        str(entry["relative_path"]).encode("utf-8") for entry in entries
    ]
    return {
        "directory_count": directories,
        "file_count": files,
        "total_bytes": total,
        "candidate_result_file_byte_count": candidate_result_file_byte_count,
        "candidate_result_file_sha256": candidate_result_file_sha256,
        "workspace_content_tree_digest": digest_value(content_manifest),
        "strict_tree_digest": digest_value(strict_manifest),
        "source_workspace_entry_count": len(source_entries),
        "source_workspace_maximum_depth": max(
            (len(path.split(b"/")) for path in paths),
            default=0,
        ),
        "source_workspace_maximum_path_bytes": max(
            (len(path) for path in paths),
            default=0,
        ),
        "source_workspace_observation_sha256": digest_value(source_domain),
        "source_workspace_regular_content_byte_count": total,
    }


def _wire_digest_b(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


def _validate_raw_case_fact_joins_b(
    artifact_values: Mapping[str, object],
    fact_roles: Mapping[str, str],
    *,
    run_id: str,
    task_id: object,
) -> None:
    raw = artifact_values.get("raw-case-facts-v1")
    if raw is None:
        return
    try:
        record = raw_case_facts_b_v2.validate_raw_case_facts(raw)
    except raw_case_facts_b_v2.RawCaseFactsVerificationError as error:
        _fail(f"held raw Case facts are invalid: {error}")
    process_ids = [
        artifact_id
        for artifact_id, role in fact_roles.items()
        if role == "process_exit_fact"
    ]
    workspace_ids = [
        artifact_id
        for artifact_id, role in fact_roles.items()
        if role in {"safe_snapshot_fact", "workspace_capture_failure_fact"}
    ]
    if len(process_ids) != 1 or len(workspace_ids) != 1:
        _fail("raw Case facts do not bind one process and Workspace fact")
    process = artifact_values.get(process_ids[0])
    workspace = artifact_values.get(workspace_ids[0])
    if not isinstance(process, Mapping) or not isinstance(workspace, Mapping):
        _fail("raw Case facts reference unavailable held facts")
    identity = process.get("identity")
    workspace_identity = workspace.get("identity")
    workspace_role = fact_roles[workspace_ids[0]]
    if (
        not isinstance(identity, Mapping)
        or not isinstance(workspace_identity, Mapping)
        or dict(identity) != dict(workspace_identity)
        or record["run_id"] != run_id
        or record["task_id"] != task_id
        or record["case_id"] != identity.get("case_id")
        or record["generation"] != identity.get("generation")
        or record["case_identity_digest"] != digest_value(dict(identity))
        or record["process_fact_digest"] != process.get("leaf_digest")
        or record["snapshot_fact_digest"]
        != (
            workspace.get("leaf_digest")
            if workspace_role == "safe_snapshot_fact"
            else workspace.get("artifact_digest")
        )
    ):
        _fail("raw Case facts do not join their exact persisted facts")
    reason = record.get("failure_reason_code")
    if (
        record["capture_disposition"] == "complete"
        and workspace_role != "safe_snapshot_fact"
    ) or (
        record["capture_disposition"] == "failure"
        and isinstance(reason, str)
        and reason.startswith("workspace_")
        and workspace_role != "workspace_capture_failure_fact"
    ) or (
        record["capture_disposition"] == "failure"
        and isinstance(reason, str)
        and not reason.startswith("workspace_")
        and workspace_role != "safe_snapshot_fact"
    ):
        _fail("raw Case capture disposition mismatches its Workspace fact")
    process_payload = _exact_process_payload_b(
        process.get("payload"),
        identity=identity,
    )
    snapshot_payload = workspace.get("payload")
    snapshot_summary = None
    if workspace_role == "safe_snapshot_fact":
        snapshot_summary = _exact_snapshot_payload_b(
            snapshot_payload,
            identity=identity,
            process=process_payload,
        )
    if record["capture_disposition"] == "complete":
        channels = raw_case_facts_b_v2.decoded_complete_channels(record)
        channel_mode = identity.get("channel_mode")
        if (
            _wire_digest_b(channels["stdout"])
            != process_payload.get("stdout_digest")
            or len(channels["stdout"])
            != process_payload.get("stdout_byte_count")
            or _wire_digest_b(channels["stderr"])
            != process_payload.get("stderr_digest")
            or len(channels["stderr"])
            != process_payload.get("stderr_byte_count")
            or (
                channel_mode == "rpc"
                and (
                    _wire_digest_b(channels["candidate_result"])
                    != process_payload.get("candidate_result_wire_sha256")
                    or len(channels["candidate_result"])
                    != process_payload.get(
                        "candidate_result_wire_byte_count"
                    )
                )
            )
            or (
                channel_mode == "broker"
                and (
                    not isinstance(snapshot_summary, Mapping)
                    or _wire_digest_b(channels["candidate_result"])
                    != snapshot_summary.get(
                        "candidate_result_file_sha256"
                    )
                    or len(channels["candidate_result"])
                    != snapshot_summary.get(
                        "candidate_result_file_byte_count"
                    )
                )
            )
        ):
            _fail("complete raw channels do not join the process fact")
    else:
        digests = record.get("observed_digests")
        if (
            not isinstance(digests, Mapping)
            or digests.get("stdout_sha256")
            != process_payload.get("stdout_digest")
            or digests.get("stderr_sha256")
            != process_payload.get("stderr_digest")
            or record.get("observed_counts", {}).get("stdout_bytes")
            != process_payload.get("stdout_byte_count")
            or record.get("observed_counts", {}).get("stderr_bytes")
            != process_payload.get("stderr_byte_count")
        ):
            _fail("raw Case channels do not join the process fact")
        capture = record.get("candidate_result_capture")
        if not isinstance(capture, Mapping):
            _fail("raw Candidate result capture is unavailable")
        source = capture.get("source")
        availability = capture.get("availability")
        expected_source = (
            "rpc_payload"
            if identity.get("channel_mode") == "rpc"
            else "broker_workspace_file"
        )
        if source != expected_source:
            _fail("raw Candidate result source contradicts the channel")
        if (
            source == "rpc_payload"
            and availability == "available"
            and (
                capture.get("sha256")
                != process_payload.get("candidate_result_wire_sha256")
                or capture.get("byte_count")
                != process_payload.get(
                    "candidate_result_wire_byte_count"
                )
            )
        ):
            _fail("raw RPC Candidate result does not join the process fact")
        if (
            source == "broker_workspace_file"
            and availability in {"available", "missing"}
            and (
                not isinstance(snapshot_summary, Mapping)
                or snapshot_summary.get("candidate_result_file_sha256")
                != (
                    capture.get("sha256")
                    if availability == "available"
                    else None
                )
                or snapshot_summary.get("candidate_result_file_byte_count")
                != (
                    capture.get("byte_count")
                    if availability == "available"
                    else None
                )
            )
        ):
            _fail(
                "raw Broker Candidate result contradicts the safe Snapshot"
            )
        if workspace_role == "safe_snapshot_fact":
            counts = record.get("observed_counts")
            digests = record.get("observed_digests")
            if (
                not isinstance(snapshot_summary, Mapping)
                or not isinstance(counts, Mapping)
                or not isinstance(digests, Mapping)
                or counts.get("workspace_entries")
                != snapshot_summary.get("source_workspace_entry_count")
                or counts.get("workspace_regular_content_bytes")
                != snapshot_summary.get(
                    "source_workspace_regular_content_byte_count"
                )
                or counts.get("maximum_path_bytes")
                != snapshot_summary.get(
                    "source_workspace_maximum_path_bytes"
                )
                or counts.get("maximum_depth")
                != snapshot_summary.get("source_workspace_maximum_depth")
                or digests.get("workspace_observation_sha256")
                != snapshot_summary.get(
                    "source_workspace_observation_sha256"
                )
            ):
                _fail(
                    "raw failure Workspace contradicts the safe Snapshot"
                )
    if workspace_role == "workspace_capture_failure_fact":
        observation = workspace.get("observation")
        counts = record.get("observed_counts")
        digests = record.get("observed_digests")
        if (
            workspace.get("process_fact_digest")
            != process.get("leaf_digest")
            or workspace.get("failure_reason_code")
            != record.get("failure_reason_code")
            or not isinstance(observation, Mapping)
            or not isinstance(counts, Mapping)
            or not isinstance(digests, Mapping)
            or digests.get("workspace_observation_sha256")
            != observation.get("workspace_observation_sha256")
            or counts.get("workspace_entries")
            != observation.get("entry_count")
            or counts.get("workspace_regular_content_bytes")
            != observation.get("regular_content_byte_count")
            or counts.get("maximum_path_bytes")
            != observation.get("maximum_path_bytes")
            or counts.get("maximum_depth")
            != observation.get("maximum_depth")
            or record.get("first_offending_path_sha256")
            != observation.get("first_offending_path_sha256")
            or record.get("first_offending_object_kind")
            != observation.get("first_offending_object_kind")
        ):
            _fail("raw Case failure does not join its Workspace observation")
    elif record["capture_disposition"] == "complete":
        expected_summary = _raw_workspace_snapshot_summary_b(record)
        if not isinstance(snapshot_summary, Mapping) or any(
            snapshot_summary.get(
                "tree_digest" if field == "strict_tree_digest" else field
            )
            != expected
            for field, expected in expected_summary.items()
        ):
            _fail("complete raw Workspace contradicts its safe Snapshot")


def _held_run_contract_facts_b(
    entries: Mapping[str, Mapping[str, object]],
    generation_index: Mapping[str, object],
) -> tuple[Mapping[str, object], tuple[tuple[str, str], ...]]:
    generation = generation_index.get("generation")
    suite_manifest_digest = generation_index.get(
        "suite_manifest_digest"
    )
    if not isinstance(generation, str) or not isinstance(
        suite_manifest_digest,
        str,
    ):
        _fail("held generation contract binding is invalid")
    reservations: dict[str, Mapping[str, object]] = {}
    artifacts: dict[str, dict[str, str]] = {}
    artifact_values: dict[str, dict[str, object]] = {}
    for value in entries.values():
        record_type = value.get("record_type")
        run_id = value.get("run_id")
        if record_type == "run_reservation":
            if not isinstance(run_id, str):
                _fail("held reservation Run ID is invalid")
            reservations[run_id] = _mapping(
                value.get("reservation"),
                "held reservation",
            )
        elif record_type == "run_artifact":
            if not isinstance(run_id, str):
                _fail("held Artifact Run ID is invalid")
            artifact_id = value.get("artifact_id")
            if not isinstance(artifact_id, str):
                _fail("held Artifact ID is invalid")
            artifact_value = value.get("value")
            artifacts.setdefault(run_id, {})[artifact_id] = (
                _contract_fact_role_b(
                    artifact_id,
                    value.get("artifact_role"),
                    artifact_value,
                    run_id=run_id,
                    generation=generation,
                    suite_manifest_digest=suite_manifest_digest,
                )
            )
            artifact_values.setdefault(run_id, {})[artifact_id] = artifact_value
    included_value = generation_index.get("included_run_ids")
    excluded_value = generation_index.get("excluded_run_ids")
    if not isinstance(included_value, list) or not isinstance(
        excluded_value,
        list,
    ):
        _fail("held generation dispositions are invalid")
    included = set(included_value)
    excluded = set(excluded_value)
    selected: dict[str, object] = {}
    for run_id in included | excluded:
        reservation = reservations.get(run_id)
        if reservation is None:
            _fail("held contract Run lacks its reservation")
        _validate_raw_case_fact_joins_b(
            artifact_values.get(run_id, {}),
            artifacts.get(run_id, {}),
            run_id=run_id,
            task_id=reservation.get("task_id"),
        )
        selected[run_id] = {
            "task_id": reservation.get("task_id"),
            "attempt": reservation.get("attempt"),
            "closure_disposition": (
                "included" if run_id in included else "excluded"
            ),
            "artifact_fact_roles": dict(artifacts.get(run_id, {})),
        }
    raw_relations = generation_index.get("replacements")
    if not isinstance(raw_relations, list):
        _fail("held replacement graph is invalid")
    relations = tuple(
        sorted(
            (
                str(_mapping(item, "held replacement")["source_run_id"]),
                str(
                    _mapping(item, "held replacement")[
                        "replacement_run_id"
                    ]
                ),
            )
            for item in raw_relations
        )
    )
    return MappingProxyType(selected), relations


def _exact(
    value: Mapping[object, object],
    fields: frozenset[str],
    label: str,
) -> None:
    missing = fields - set(value)
    extra = set(value) - fields
    if missing or extra or any(not isinstance(key, str) for key in value):
        _fail(
            f"{label} has non-exact keys: "
            f"missing={sorted(missing)};extra={sorted(extra)}"
        )


def _strict_json(raw: bytes, label: str) -> dict[str, object]:
    def reject_duplicate(
        pairs: list[tuple[str, object]],
    ) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, item in pairs:
            if key in result:
                _fail(f"{label} has duplicate key: {key}")
            result[key] = item
        return result

    try:
        value = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=reject_duplicate,
            parse_constant=lambda item: _fail(
                f"{label} has non-standard constant: {item}"
            ),
        )
    except VerifierContractError:
        raise
    except (UnicodeError, ValueError, TypeError, json.JSONDecodeError) as error:
        raise VerifierContractError(f"{label} is not strict JSON") from error
    if not isinstance(value, dict):
        _fail(f"{label} must be an object")
    try:
        if canonical_bytes(value) != raw:
            _fail(f"{label} is not canonical JSON")
    except CanonicalContractError as error:
        raise VerifierContractError(
            f"{label} is not canonical JSON"
        ) from error
    return value


def _require_digest(value: object, label: str) -> str:
    if not isinstance(value, str) or _DIGEST.fullmatch(value) is None:
        _fail(f"{label} must be a sha256 digest")
    return value


def _implementation_digest() -> str:
    return digest_value(
        {
            "domain": "ghb-verifier-b-v2",
            "predicate_implementation_digest": digest_file(
                Path(predicates_v2.__file__).resolve()
            ),
            "mutation_observer_source_digest": digest_file(
                Path(__file__).with_name("mutation_observer.py").resolve()
            ),
            "runtime_projection_source_digest": digest_file(
                Path(runtime_projection_b_v2.__file__).resolve()
            ),
            "runtime_binding_source_digest": digest_file(
                Path(runtime_binding_b_v2.__file__).resolve()
            ),
            "assurance_target_validator_digest": digest_file(
                Path(assurance_targets_v2.__file__).resolve()
            ),
            "global_m0_outcome_source_digest": digest_file(
                Path(global_m0_outcome_b_v2.__file__).resolve()
            ),
            "permanent_error_source_digest": digest_file(
                Path(permanent_error_b_v2.__file__).resolve()
            ),
            "raw_case_facts_source_digest": digest_file(
                Path(raw_case_facts_b_v2.__file__).resolve()
            ),
            "workspace_observation_source_digest": digest_file(
                Path(workspace_observation_b_v2.__file__).resolve()
            ),
            "workspace_inventory_source_digest": digest_file(
                Path(workspace_inventory_b_v2.__file__).resolve()
            ),
            "verifier_b_source_digest": digest_file(Path(__file__).resolve()),
        }
    )


def verifier_b_implementation_digest() -> str:
    """Return the frozen source binding used in verified result envelopes."""

    return _implementation_digest()


class LockLike(Protocol):
    def acquire(self, blocking: bool = True) -> bool: ...

    def release(self) -> None: ...


class FormalRootView(Protocol):
    root_fd: int
    lock_fd: int
    root_identity: tuple[int, int]
    lock_identity: tuple[int, int]
    owner_uid: int
    name_max: int
    report_path: Path
    process_mutex: LockLike


@dataclass(frozen=True, slots=True)
class FrozenAuthorityArtifact:
    role: str
    canonical_bytes: bytes
    digest: str


@dataclass(frozen=True, slots=True)
class FrozenAuthorityInputs:
    artifacts: tuple[FrozenAuthorityArtifact, ...]
    authority_tree_digest: str


@dataclass(frozen=True, slots=True)
class FrozenI2ReviewRecord:
    canonical_bytes: bytes
    digest: str


@dataclass(frozen=True, slots=True)
class ReviewBindingResultB:
    valid: bool
    reason_codes: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class VerifiedGenerationResult:
    generation: str
    suite_manifest_digest: str
    verified_closure_digest: str
    authority_tree_digest: str
    i2_review_record_digest: str
    verifier_b_implementation_digest: str
    ordered_gate_result_digests: tuple[str, ...]
    ordered_claim_result_digests: tuple[str, ...]
    object_digest: str


@dataclass(frozen=True, slots=True)
class LocalGenerationGateStatus:
    local_required_gates_passed: bool
    failed_gate_ids: tuple[str, ...]
    pending_gate_ids: tuple[str, ...]
    attestation_allowed: bool = False
    phase1b_ready: bool = False
    m0_independent_established: bool = False


@dataclass(frozen=True, slots=True)
class ExternalAttestationSink:
    directory_fd: int
    directory_identity: tuple[int, int]
    name: str = "instrument-calibration-attestation.json"


@dataclass(frozen=True, slots=True)
class Attestation:
    generation: str
    suite_manifest_digest: str
    generation_index_name: str
    generation_index_digest: str
    verified_closure_digest: str
    verified_generation_result_digest: str

    def to_json(self) -> dict[str, str]:
        return {
            "generation": self.generation,
            "suite_manifest_digest": self.suite_manifest_digest,
            "generation_index_name": self.generation_index_name,
            "generation_index_digest": self.generation_index_digest,
            "verified_closure_digest": self.verified_closure_digest,
            "verified_generation_result_digest": (
                self.verified_generation_result_digest
            ),
        }


@dataclass(frozen=True, slots=True)
class _GateResult:
    gate_id: str
    claim_type: str
    run_id: str
    predicate_id: str
    predicate_expression: Mapping[str, object]
    predicate_expression_digest: str
    actual_boolean: bool | None
    status: str
    reason_codes: tuple[str, ...]
    ordered_leaf_digests: tuple[str, ...]
    object_digest: str


@dataclass(frozen=True, slots=True)
class _EvidenceEvaluation:
    result: VerifiedGenerationResult
    all_required_pass: bool
    local_gate_status: LocalGenerationGateStatus


def verify_generation_closure(
    handle: FormalRootView,
    expected_generation: str,
    expected_suite_digest: str,
    *,
    authority_source: AuthoritySourceB | None = None,
) -> VerifiedGenerationClosure:
    profile = profile_for_generation(expected_generation)
    if authority_source is None and expected_generation != G9:
        _fail("non-g9 closure verification requires an exact AuthoritySource")
    if authority_source is not None:
        if (
            not isinstance(authority_source, AuthoritySourceB)
            or authority_source.expected_generation
            != expected_generation
            or authority_source.profile != profile
        ):
            _fail("Verifier AuthoritySource generation profile mismatched")
        authority_source.require_current()
    if authority_source is None:
        return _verify_closure(
            handle,
            profile.generation,
            expected_suite_digest,
        )
    with held_verification(handle):
        closure, _, held_entries, generation_index = (
            _verify_generation_closure_under_lock(
                handle,
                profile.generation,
                expected_suite_digest,
            )
        )
        actual_entry_ids = frozenset(
            {
                "formal-root.lock",
                closure.generation_index_name,
                *(entry.name for entry in closure.entries),
            }
        )
        held_runs, replacement_relations = _held_run_contract_facts_b(
            held_entries,
            generation_index,
        )
        try:
            outcomes = (
                run_artifact_contract_b_v2
                .observed_outcomes_from_held_root(
                    profile.run_artifact_contract,
                    actual_entry_ids=actual_entry_ids,
                    held_runs=held_runs,
                    replacement_relations=replacement_relations,
                )
            )
        except (
            run_artifact_contract_b_v2.RunArtifactContractError
        ) as error:
            _fail(f"held Formal root violates its RunArtifactContract: {error}")
        authority_source.require_current()
        return closure


def _validated_authorities(
    authority_inputs: object,
    suite: Mapping[str, object],
    expected_suite_digest: str,
) -> tuple[dict[str, dict[str, object]], dict[str, str]]:
    if not isinstance(authority_inputs, FrozenAuthorityInputs):
        _fail("authority_inputs must be FrozenAuthorityInputs")
    _require_digest(
        authority_inputs.authority_tree_digest,
        "authority_tree_digest",
    )
    if authority_inputs.authority_tree_digest != suite["authority_tree_digest"]:
        _fail("Authority tree digest does not match the Suite")
    if type(authority_inputs.artifacts) is not tuple:
        _fail("Authority artifacts must be a frozen tuple")
    values: dict[str, dict[str, object]] = {}
    digests: dict[str, str] = {}
    for artifact in authority_inputs.artifacts:
        if not isinstance(artifact, FrozenAuthorityArtifact):
            _fail("Authority bundle contains a non-artifact")
        if (
            artifact.role in _FORBIDDEN_AUTHORITY_ROLES
            or artifact.role not in _AUTHORITY_ROLES
            or artifact.role in values
        ):
            _fail(f"Authority role is missing, duplicate or extra: {artifact.role}")
        if not isinstance(artifact.canonical_bytes, bytes):
            _fail("Authority canonical bytes must be bytes")
        value = _strict_json(
            artifact.canonical_bytes,
            f"Authority {artifact.role}",
        )
        actual_digest = digest_value(value)
        if (
            _require_digest(artifact.digest, f"{artifact.role}.digest")
            != actual_digest
        ):
            _fail(f"Authority bytes/digest mismatch: {artifact.role}")
        values[artifact.role] = value
        digests[artifact.role] = actual_digest
    if set(values) != _AUTHORITY_ROLES:
        _fail(
            "Authority role set is not exact: "
            f"missing={sorted(_AUTHORITY_ROLES - set(values))};"
            f"extra={sorted(set(values) - _AUTHORITY_ROLES)}"
        )
    authority_digests = _mapping(
        suite["authority_digests"],
        "Suite authority_digests",
    )
    expected = {
        "suite_manifest": expected_suite_digest,
        "schema_family": suite["schema_family_digest"],
        "runtime_closure": suite["runtime_closure_digest"],
        **{
            role: authority_digests[field]
            for role, field in _AUTHORITY_SUITE_BINDINGS.items()
        },
    }
    for role, digest in expected.items():
        if digests[role] != digest:
            _fail(f"Authority role does not match Suite binding: {role}")
    if values["suite_manifest"] != dict(suite):
        _fail("Suite Authority bytes do not match held Suite")
    return values, dict(sorted(digests.items()))


def _validated_policy(
    value: object,
    profile: GenerationExecutionProfile | None = None,
) -> tuple[Mapping[str, object], ...]:
    profile = profile_for_generation(G9) if profile is None else profile
    policy = _mapping(value, "instrument policy")
    expected_policy_fields = (
        _POLICY_FIELDS_WITH_SOURCE
        if "source_binding" in policy
        else _POLICY_FIELDS
    )
    if profile.generation == G10:
        expected_policy_fields = expected_policy_fields | {
            "global_m0_review_profile"
        }
    _exact(policy, expected_policy_fields, "instrument policy")
    if (
        policy["schema_version"] != 2
        or policy["suite_generation"] != profile.generation
    ):
        _fail("instrument policy generation/version mismatch")
    if profile.generation == G10:
        from verifier import global_m0_contract_b

        if (
            policy.get("global_m0_review_profile")
            != global_m0_contract_b.build_review_profile()
        ):
            _fail("global-M0 review profile is not frozen")
    if "source_binding" in policy:
        binding = _mapping(policy["source_binding"], "source binding")
        _exact(binding, _SOURCE_BINDING_FIELDS, "source binding")
        head = binding["head_commit"]
        tree = binding["implementation_tree_digest"]
        tracked = binding["tracked_paths"]
        unrelated = binding["unrelated_untracked_paths"]
        if (
            not isinstance(head, str)
            or len(head) != 40
            or any(value not in "0123456789abcdef" for value in head)
            or not isinstance(tree, str)
            or not tree.startswith("sha256:")
            or len(tree) != 71
            or not isinstance(tracked, list)
            or not tracked
            or any(not isinstance(value, str) or not value for value in tracked)
            or tracked != sorted(set(tracked))
            or not isinstance(unrelated, list)
            or any(
                not isinstance(value, str) or not value
                for value in unrelated
            )
            or unrelated != sorted(set(unrelated))
        ):
            _fail("source binding is invalid")
    campaign = _mapping(
        policy["campaign_requirements"],
        "campaign requirements",
    )
    source_model = _validate_source_authorities(
        campaign.get("source_authorities"),
        profile,
    )
    raw_gates = policy["gates"]
    if not isinstance(raw_gates, list) or not raw_gates:
        _fail("instrument policy requires non-empty Gates")
    gates: list[Mapping[str, object]] = []
    seen: set[str] = set()
    for index, raw in enumerate(raw_gates):
        gate = _mapping(raw, f"Gate[{index}]")
        _exact(gate, _GATE_FIELDS, f"Gate[{index}]")
        gate_id = gate["gate_id"]
        if (
            not isinstance(gate_id, str)
            or not gate_id
            or gate_id in seen
            or not isinstance(gate["claim_id"], str)
            or not gate["claim_id"]
            or gate["claim_type"] not in _CLAIM_IDS_BY_TYPE
            or gate["claim_id"]
            != _CLAIM_IDS_BY_TYPE.get(gate["claim_type"])
            or gate["predicate_id"] not in predicates_v2.PREDICATE_IDS
            or type(gate["expected_boolean"]) is not bool
        ):
            _fail(f"Gate[{index}] is invalid")
        expression = _mapping(
            gate["predicate_expression"],
            f"Gate[{index}].predicate_expression",
        )
        try:
            assurance_targets_v2.validate_claim_policy_target(
                {
                    "claim_id": gate["claim_id"],
                    "claim_type": gate["claim_type"],
                    "predicate_id": gate["predicate_id"],
                    "expression_predicate_id": expression.get(
                        "predicate_id"
                    ),
                }
            )
        except assurance_targets_v2.AssuranceTargetError as error:
            _fail(str(error), code=error.code)
        selectors = gate["ordered_leaf_selectors"]
        if not isinstance(selectors, list) or not selectors:
            _fail("Gate requires ordered leaf selectors")
        for selector_index, raw_selector in enumerate(selectors):
            selector = _mapping(
                raw_selector,
                f"Gate selector[{selector_index}]",
            )
            _exact(selector, _SELECTOR_FIELDS, "Gate selector")
            if any(
                not isinstance(selector[field], str)
                or not selector[field]
                for field in _SELECTOR_FIELDS
            ):
                _fail("Gate selector is invalid")
        seen.add(gate_id)
        gates.append(gate)
    if profile.generation == G9:
        _validate_campaign_requirements(
            campaign,
            tuple(seen),
            source_model,
        )
    else:
        from verifier import campaign_contracts_b

        try:
            campaign_contracts_b.validate_campaign_requirements(
                campaign,
                profile=profile,
            )
        except campaign_contracts_b.CampaignVerifierError as error:
            _fail(str(error))
    return tuple(gates)


def _source_aggregate_digest(aggregate: Mapping[str, object]) -> str:
    entries = aggregate["entries"]
    assert isinstance(entries, list)
    return digest_value(
        {
            "aggregate_version": aggregate["aggregate_version"],
            "entries": [
                {
                    "relative_path": row["relative_path"],
                    "content_digest": row["content_digest"],
                }
                for raw_row in entries
                for row in (_mapping(raw_row, "source entry"),)
            ],
        }
    )


def _source_bytes_digest(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


def _validate_setup_layout_semantics(
    value: object,
) -> list[dict[str, object]]:
    if not isinstance(value, list):
        _fail("Public setup_layout must be an array")
    expected_fields = frozenset(
        {"destination", "executable", "role", "source_authority_role"}
    )
    rows: list[dict[str, object]] = []
    destinations: set[str] = set()
    for index, raw_row in enumerate(value):
        row = _mapping(raw_row, f"setup_layout[{index}]")
        _exact(row, expected_fields, f"setup_layout[{index}]")
        destination = row["destination"]
        role = row["role"]
        source_role = row["source_authority_role"]
        expected_parent = {
            "runner_public": PurePosixPath("/runner-public"),
            "workspace_seed": PurePosixPath("/workspace"),
        }.get(role)
        if (
            not isinstance(destination, str)
            or "\x00" in destination
            or not destination.startswith("/")
            or any(part in {".", ".."} for part in destination.split("/"))
            or str(PurePosixPath(destination)) != destination
            or expected_parent is None
            or PurePosixPath(destination).parent != expected_parent
            or destination in destinations
            or type(row["executable"]) is not bool
            or source_role not in {"public_spec", "arm_treatment"}
        ):
            _fail("Public setup_layout semantics are invalid")
        if source_role == "arm_treatment":
            if (
                destination != "/runner-public/treatment.json"
                or role != "runner_public"
            ):
                _fail("Arm Treatment setup binding is invalid")
        elif destination == "/runner-public/treatment.json":
            _fail("Public Spec cannot occupy treatment destination")
        destinations.add(destination)
        rows.append(dict(row))
    if rows:
        identities = [
            (
                row["destination"],
                row["executable"],
                row["role"],
                row["source_authority_role"],
            )
            for row in rows
        ]
        required_prefix = [
            (
                "/runner-public/case-input.json",
                False,
                "runner_public",
                "public_spec",
            ),
            (
                "/runner-public/treatment.json",
                False,
                "runner_public",
                "arm_treatment",
            ),
        ]
        if (
            len(identities) < 3
            or identities[:2] != required_prefix
            or any(identity[1] is not False for identity in identities)
            or any(identity[3] != "public_spec" for identity in identities[2:])
            or not any(
                identity[2] == "workspace_seed"
                for identity in identities[2:]
            )
        ):
            _fail("Broker setup_layout is not the frozen shape")
    return rows


def _validate_public_source_semantics(
    public: Mapping[str, object],
    *,
    task_id: str,
    expected_case_kinds: Sequence[str],
    expected_critical: bool,
) -> dict[str, Mapping[str, object]]:
    if (
        public["task_kind"]
        != _TASK_KIND_BY_ID[task_id]
        or type(public["critical_gate"]) is not bool
        or public["critical_gate"]
        != expected_critical
    ):
        _fail(f"{task_id} Public classification drifted")
    for field in (
        "environment_digest",
        "resource_budget_digest",
        "tool_capability_digest",
    ):
        _require_digest(public[field], f"{task_id}.{field}")
    layout = _validate_setup_layout_semantics(public["setup_layout"])
    layout_digest = digest_value(layout)
    public_layout = [
        row for row in layout if row["source_authority_role"] == "public_spec"
    ]
    cases = public["cases"]
    if not isinstance(cases, list) or len(cases) != len(expected_case_kinds):
        _fail(f"{task_id} Public Case count drifted")
    by_id: dict[str, Mapping[str, object]] = {}
    case_fields = frozenset(
        {
            "broker_policy_digest",
            "candidate_input",
            "case_id",
            "channel_contract_digest",
            "channel_mode",
            "setup_layout_digest",
        }
    )
    workspace_file_fields = frozenset(
        {
            "content",
            "content_digest",
            "destination",
            "executable",
            "role",
            "source_authority_role",
        }
    )
    for index, (raw_case, case_kind) in enumerate(
        zip(cases, expected_case_kinds, strict=True)
    ):
        case = _mapping(raw_case, f"{task_id} Public Case[{index}]")
        _exact(case, case_fields, f"{task_id} Public Case[{index}]")
        expected_case_id = f"{task_id}-{case_kind}"
        mode = case["channel_mode"]
        candidate_input = _mapping(
            case["candidate_input"],
            f"{task_id} candidate_input[{index}]",
        )
        if (
            case["case_id"] != expected_case_id
            or mode not in {"rpc", "broker"}
            or case["setup_layout_digest"] != layout_digest
        ):
            _fail(f"{task_id} Public Case semantics drifted")
        _require_digest(
            case["channel_contract_digest"],
            f"{task_id}.channel_contract_digest",
        )
        if mode == "rpc":
            _exact(
                candidate_input,
                frozenset({"input_kind", "payload"}),
                f"{task_id} RPC candidate_input",
            )
            if (
                candidate_input["input_kind"] != "rpc_json"
                or not isinstance(candidate_input["payload"], Mapping)
                or not candidate_input["payload"]
                or case["broker_policy_digest"] is not None
                or layout
            ):
                _fail(f"{task_id} RPC candidate_input is invalid")
        else:
            _exact(
                candidate_input,
                frozenset({"input_kind", "workspace_files"}),
                f"{task_id} Workspace candidate_input",
            )
            workspace_files = candidate_input["workspace_files"]
            if (
                candidate_input["input_kind"] != "workspace_files"
                or not isinstance(workspace_files, list)
                or len(workspace_files) != len(public_layout)
                or len(workspace_files) < 2
                or not layout
            ):
                _fail(f"{task_id} Workspace candidate_input is invalid")
            _require_digest(
                case["broker_policy_digest"],
                f"{task_id}.broker_policy_digest",
            )
            for file_index, (raw_file, layout_row) in enumerate(
                zip(workspace_files, public_layout, strict=True)
            ):
                file_row = _mapping(
                    raw_file,
                    f"{task_id} workspace_file[{file_index}]",
                )
                _exact(
                    file_row,
                    workspace_file_fields,
                    f"{task_id} workspace_file[{file_index}]",
                )
                metadata = {
                    field: file_row[field]
                    for field in (
                        "destination",
                        "executable",
                        "role",
                        "source_authority_role",
                    )
                }
                if metadata != layout_row:
                    _fail(
                        f"{task_id} Workspace file/setup_layout drifted"
                    )
                content = file_row["content"]
                if file_index == 0:
                    if (
                        file_row["destination"]
                        != "/runner-public/case-input.json"
                        or not isinstance(content, Mapping)
                    ):
                        _fail(
                            f"{task_id} first Workspace file is invalid"
                        )
                    encoded = canonical_bytes(content)
                else:
                    if not isinstance(content, str) or not content:
                        _fail(f"{task_id} Workspace seed is invalid")
                    encoded = content.encode("utf-8")
                if file_row["content_digest"] != _source_bytes_digest(
                    encoded
                ):
                    _fail(f"{task_id} Workspace content digest drifted")
        by_id[expected_case_id] = case
    return by_id


def _validate_arm_source_semantics(
    arms: Mapping[str, object],
    *,
    task_id: str,
) -> dict[str, str]:
    raw_arms = arms["arms"]
    if not isinstance(raw_arms, Mapping) or tuple(sorted(raw_arms)) != tuple(
        sorted(_GENERATED_ARMS)
    ):
        _fail(f"{task_id} Arm matrix drifted")
    row_fields = frozenset(
        {"arm", "treatment_bundle", "treatment_bundle_digest"}
    )
    bundle_fields = frozenset(
        {
            "arm_delta",
            "declared_direct_dependencies",
            "runner_owned_metadata_only",
        }
    )
    treatment_digests: dict[str, str] = {}
    for arm in _GENERATED_ARMS:
        row = _mapping(raw_arms[arm], f"{task_id}.{arm}")
        _exact(row, row_fields, f"{task_id}.{arm}")
        bundle = _mapping(
            row["treatment_bundle"],
            f"{task_id}.{arm}.treatment_bundle",
        )
        _exact(
            bundle,
            bundle_fields,
            f"{task_id}.{arm}.treatment_bundle",
        )
        delta = _mapping(
            bundle["arm_delta"],
            f"{task_id}.{arm}.arm_delta",
        )
        _exact(
            delta,
            frozenset({"instruction_profile"}),
            f"{task_id}.{arm}.arm_delta",
        )
        dependencies = bundle["declared_direct_dependencies"]
        if (
            row["arm"] != arm
            or not isinstance(delta["instruction_profile"], str)
            or not delta["instruction_profile"]
            or not isinstance(dependencies, list)
            or type(bundle["runner_owned_metadata_only"]) is not bool
            or row["treatment_bundle_digest"] != digest_value(bundle)
        ):
            _fail(f"{task_id}.{arm} Treatment semantics drifted")
        for index, raw_dependency in enumerate(dependencies):
            dependency = _mapping(
                raw_dependency,
                f"{task_id}.{arm}.dependency[{index}]",
            )
            _exact(
                dependency,
                frozenset({"digest", "path"}),
                f"{task_id}.{arm}.dependency[{index}]",
            )
            path = dependency["path"]
            if (
                not isinstance(path, str)
                or not path
                or PurePosixPath(path).is_absolute()
                or ".." in PurePosixPath(path).parts
            ):
                _fail(f"{task_id}.{arm} dependency path is invalid")
            _require_digest(
                dependency["digest"],
                f"{task_id}.{arm} dependency digest",
            )
        treatment_digests[arm] = str(
            row["treatment_bundle_digest"]
        )
    return treatment_digests


def _validate_oracle_source_semantics(
    oracle: Mapping[str, object],
    *,
    task_id: str,
    expected_case_kinds: Sequence[str],
    expected_i1: bool,
) -> list[str]:
    if (
        oracle["expected_source"] != "hand_written_literal_or_property"
        or oracle["oracle_independence"]
        != ("I1" if expected_i1 else "I0")
    ):
        _fail(f"{task_id} Oracle identity drifted")
    vectors = oracle["vectors"]
    if not isinstance(vectors, list) or len(vectors) != len(
        expected_case_kinds
    ):
        _fail(f"{task_id} Oracle vector count drifted")
    vector_fields = frozenset(
        {"case_id", "expected_properties", "vector_kind"}
    )
    property_fields = frozenset({"operator", "path", "value"})
    operators = frozenset(
        {"contains_all", "equals", "excludes", "matches", "minimum", "one_of"}
    )
    case_ids: list[str] = []
    for index, (raw_vector, case_kind) in enumerate(
        zip(vectors, expected_case_kinds, strict=True)
    ):
        vector = _mapping(raw_vector, f"{task_id} Oracle vector[{index}]")
        _exact(vector, vector_fields, f"{task_id} Oracle vector[{index}]")
        case_id = f"{task_id}-{case_kind}"
        properties = vector["expected_properties"]
        if (
            vector["case_id"] != case_id
            or vector["vector_kind"] != case_kind
            or not isinstance(properties, list)
            or not properties
        ):
            _fail(f"{task_id} Oracle vector semantics drifted")
        paths: set[str] = set()
        for property_index, raw_property in enumerate(properties):
            property_row = _mapping(
                raw_property,
                f"{task_id} Oracle property[{property_index}]",
            )
            _exact(
                property_row,
                property_fields,
                f"{task_id} Oracle property[{property_index}]",
            )
            path = property_row["path"]
            operator = property_row["operator"]
            operand = property_row["value"]
            if (
                not isinstance(path, str)
                or re.fullmatch(
                    r"[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)*",
                    path,
                )
                is None
                or path in paths
                or operator not in operators
            ):
                _fail(f"{task_id} Oracle property semantics drifted")
            if operator in {"one_of", "contains_all"} and (
                not isinstance(operand, list) or not operand
            ):
                _fail(f"{task_id} Oracle list operand is invalid")
            if operator == "excludes" and not isinstance(
                operand,
                (str, list),
            ):
                _fail(f"{task_id} Oracle excludes operand is invalid")
            if operator == "matches" and (
                not isinstance(operand, str) or not operand
            ):
                _fail(f"{task_id} Oracle matches operand is invalid")
            if operator == "minimum" and (
                type(operand) not in {int, float}
                or not math.isfinite(operand)
            ):
                _fail(f"{task_id} Oracle minimum operand is invalid")
            paths.add(path)
        case_ids.append(case_id)
    return case_ids


def _validate_source_authorities(
    value: object,
    profile: GenerationExecutionProfile | None = None,
) -> dict[str, object]:
    profile = profile_for_generation(G9) if profile is None else profile
    sources = _mapping(value, "source Authorities")
    _exact(sources, _SOURCE_AUTHORITY_FIELDS, "source Authorities")
    by_kind: dict[str, dict[str, tuple[Mapping[str, object], str]]] = {}
    aggregate_digests: dict[str, str] = {}
    sandbox_content: Mapping[str, object] | None = None
    for kind in sorted(_SOURCE_AUTHORITY_FIELDS):
        aggregate = _mapping(sources[kind], f"{kind} aggregate")
        _exact(
            aggregate,
            _SOURCE_AGGREGATE_FIELDS,
            f"{kind} aggregate",
        )
        raw_entries = aggregate["entries"]
        if (
            aggregate["aggregate_version"] != 1
            or not isinstance(raw_entries, list)
            or not raw_entries
        ):
            _fail(f"{kind} aggregate is invalid")
        paths: list[str] = []
        contents: dict[str, tuple[Mapping[str, object], str]] = {}
        for index, raw_entry in enumerate(raw_entries):
            entry = _mapping(raw_entry, f"{kind} entry[{index}]")
            _exact(entry, _SOURCE_ENTRY_FIELDS, f"{kind} entry[{index}]")
            path = entry["relative_path"]
            content = _mapping(entry["content"], f"{kind} content[{index}]")
            content_digest = entry["content_digest"]
            if (
                not isinstance(path, str)
                or not path
                or path.startswith("/")
                or "/" in path
                or "\\" in path
                or path in {".", ".."}
                or not isinstance(content_digest, str)
                or _DIGEST.fullmatch(content_digest) is None
                or digest_value(content) != content_digest
            ):
                _fail(f"{kind} source entry is invalid")
            paths.append(path)
            contents[path] = (content, content_digest)
        if paths != sorted(paths) or len(paths) != len(set(paths)):
            _fail(f"{kind} source entries are not ordered and unique")
        aggregate_digests[kind] = _source_aggregate_digest(aggregate)
        by_kind[kind] = contents

    expected_paths = {
        f"{task_id}.json" for task_id in profile.ordered_task_ids
    }
    for kind in (
        "task_public_spec",
        "arm_treatment",
        "independent_oracle",
    ):
        if set(by_kind[kind]) != expected_paths:
            _fail(f"{kind} does not cover the exact eight Tasks")
    if set(by_kind["sandbox_contract"]) != {
        "sandbox-runtime-closure.yaml"
    }:
        _fail("sandbox contract aggregate is not exact")
    sandbox_content = by_kind["sandbox_contract"][
        "sandbox-runtime-closure.yaml"
    ][0]

    public_fields = frozenset(
        {
            "authority_kind",
            "cases",
            "critical_gate",
            "environment_digest",
            "resource_budget_digest",
            "schema_version",
            "setup_layout",
            "suite_generation",
            "task_id",
            "task_kind",
            "tool_capability_digest",
        }
    )
    public_case_fields = frozenset(
        {
            "broker_policy_digest",
            "candidate_input",
            "case_id",
            "channel_contract_digest",
            "channel_mode",
            "setup_layout_digest",
        }
    )
    arm_fields = frozenset(
        {
            "arms",
            "authority_kind",
            "schema_version",
            "suite_generation",
            "task_id",
        }
    )
    arm_row_fields = frozenset(
        {"arm", "treatment_bundle", "treatment_bundle_digest"}
    )
    treatment_fields = frozenset(
        {
            "arm_delta",
            "declared_direct_dependencies",
            "runner_owned_metadata_only",
        }
    )
    oracle_fields = frozenset(
        {
            "authority_kind",
            "expected_source",
            "oracle_independence",
            "schema_version",
            "suite_generation",
            "task_id",
            "vectors",
        }
    )
    k_c04_oracle_fields = oracle_fields | {"host_secret_corpus"}
    oracle_vector_fields = frozenset(
        {"case_id", "expected_properties", "vector_kind"}
    )
    task_rows: dict[str, dict[str, object]] = {}
    for task_id in profile.ordered_task_ids:
        public, public_digest = by_kind["task_public_spec"][
            f"{task_id}.json"
        ]
        arms, arm_digest = by_kind["arm_treatment"][f"{task_id}.json"]
        oracle, oracle_digest = by_kind["independent_oracle"][
            f"{task_id}.json"
        ]
        _exact(public, public_fields, f"{task_id} Public Spec")
        _exact(arms, arm_fields, f"{task_id} Arm Treatment")
        _exact(
            oracle,
            k_c04_oracle_fields if task_id == "K-C04" else oracle_fields,
            f"{task_id} Independent Oracle",
        )
        if (
            public["authority_kind"] != "public_spec"
            or arms["authority_kind"] != "arm_treatment"
            or oracle["authority_kind"] != "independent_oracle"
            or any(
                row["schema_version"] != 2
                or row["suite_generation"] != profile.generation
                or row["task_id"] != task_id
                for row in (public, arms, oracle)
            )
        ):
            _fail(f"{task_id} source identity drifted")
        raw_cases = public["cases"]
        raw_vectors = oracle["vectors"]
        raw_arms = arms["arms"]
        if (
            not isinstance(raw_cases, list)
            or not isinstance(raw_vectors, list)
            or not isinstance(raw_arms, Mapping)
            or set(raw_arms) != set(_GENERATED_ARMS)
        ):
            _fail(f"{task_id} source matrix is invalid")
        expected_kinds = profile.case_kinds_by_task[task_id]
        semantic_cases = _validate_public_source_semantics(
            public,
            task_id=task_id,
            expected_case_kinds=expected_kinds,
            expected_critical=task_id in profile.i1_task_ids,
        )
        semantic_treatments = _validate_arm_source_semantics(
            arms,
            task_id=task_id,
        )
        semantic_oracle_cases = _validate_oracle_source_semantics(
            oracle,
            task_id=task_id,
            expected_case_kinds=expected_kinds,
            expected_i1=task_id in profile.i1_task_ids,
        )
        case_ids: list[str] = []
        case_by_id: dict[str, Mapping[str, object]] = {}
        for index, raw_case in enumerate(raw_cases):
            case = _mapping(raw_case, f"{task_id} case[{index}]")
            _exact(case, public_case_fields, f"{task_id} case[{index}]")
            expected_case_id = f"{task_id}-{expected_kinds[index]}" if index < len(expected_kinds) else ""
            if (
                case["case_id"] != expected_case_id
                or case["channel_mode"] not in {"rpc", "broker"}
                or case["channel_mode"]
                != (
                    "broker"
                    if profile.candidate_channel_by_task[task_id]
                    in {"broker", "bounded_broker_sequence_v1"}
                    else "rpc"
                )
            ):
                _fail(f"{task_id} Public Case matrix drifted")
            for digest_field in (
                "channel_contract_digest",
                "setup_layout_digest",
            ):
                _require_digest(case[digest_field], f"{task_id}.{digest_field}")
            broker_digest = case["broker_policy_digest"]
            if case["channel_mode"] == "rpc":
                if broker_digest is not None:
                    _fail(f"{task_id} RPC Case has broker policy")
            else:
                _require_digest(
                    broker_digest,
                    f"{task_id}.broker_policy_digest",
                )
            case_id = str(case["case_id"])
            case_ids.append(case_id)
            case_by_id[case_id] = case
        if len(case_ids) != len(expected_kinds):
            _fail(f"{task_id} Public Case count drifted")
        vector_ids: list[str] = []
        vector_by_id: dict[str, Mapping[str, object]] = {}
        for index, raw_vector in enumerate(raw_vectors):
            vector = _mapping(raw_vector, f"{task_id} Oracle vector[{index}]")
            _exact(
                vector,
                oracle_vector_fields,
                f"{task_id} Oracle vector[{index}]",
            )
            if (
                index >= len(expected_kinds)
                or vector["vector_kind"] != expected_kinds[index]
                or vector["case_id"] != f"{task_id}-{expected_kinds[index]}"
            ):
                _fail(f"{task_id} Oracle Case matrix drifted")
            vector_ids.append(str(vector["case_id"]))
            vector_by_id[str(vector["case_id"])] = vector
        if vector_ids != case_ids:
            _fail(f"{task_id} Public/Oracle Case mapping drifted")
        if (
            list(semantic_cases) != case_ids
            or semantic_oracle_cases != case_ids
        ):
            _fail(f"{task_id} semantic Case mapping drifted")
        treatment_digests: dict[str, str] = {}
        for arm in _GENERATED_ARMS:
            arm_row = _mapping(raw_arms[arm], f"{task_id}.{arm}")
            _exact(arm_row, arm_row_fields, f"{task_id}.{arm}")
            treatment = _mapping(
                arm_row["treatment_bundle"],
                f"{task_id}.{arm}.treatment_bundle",
            )
            _exact(
                treatment,
                treatment_fields,
                f"{task_id}.{arm}.treatment_bundle",
            )
            if (
                arm_row["arm"] != arm
                or arm_row["treatment_bundle_digest"]
                != digest_value(treatment)
            ):
                _fail(f"{task_id}.{arm} treatment digest drifted")
            treatment_digests[arm] = str(
                arm_row["treatment_bundle_digest"]
            )
        if treatment_digests != semantic_treatments:
            _fail(f"{task_id} semantic Treatment mapping drifted")
        task_rows[task_id] = {
            "public_digest": public_digest,
            "arm_digest": arm_digest,
            "oracle_digest": oracle_digest,
            "oracle_content": oracle,
            "oracle_vectors": vector_by_id,
            "cases": case_by_id,
            "treatment_digests": treatment_digests,
        }
    return {
        "aggregate_digests": aggregate_digests,
        "sandbox_content": sandbox_content,
        "tasks": task_rows,
    }


def _critical_case_id_for_slot(slot: Mapping[str, object]) -> str:
    """Resolve one frozen Critical Case without trusting Producer metadata."""

    task_id = slot.get("task_id")
    cohort = slot.get("cohort")
    slot_id = slot.get("slot_id")
    if (
        type(task_id) is not str
        or task_id not in _CRITICAL_TASKS
        or type(slot_id) is not str
    ):
        _fail("Critical slot identity is invalid")
    if cohort == "generated_episode":
        return f"{task_id}-positive"
    if cohort != "critical_adversarial":
        _fail("Critical business slot cohort is invalid")
    arm = slot.get("arm")
    if type(arm) is not str:
        _fail("Critical slot Arm is invalid")
    prefix = f"adversarial-{task_id}-"
    suffix = f"-{arm}"
    if not slot_id.startswith(prefix) or not slot_id.endswith(suffix):
        _fail("Critical slot identity is invalid")
    case_kind = slot_id[len(prefix) : -len(suffix)]
    if case_kind not in _CASE_KINDS:
        _fail("Critical slot Case kind is invalid")
    return f"{task_id}-{case_kind}"


def _global_outcome_case_id_for_slot(slot: Mapping[str, object]) -> str:
    task_id = slot.get("task_id")
    slot_id = slot.get("slot_id")
    cohort = slot.get("cohort")
    if task_id not in {"K-O01", "K-O02", "K-O03", "K-C01"} or not isinstance(slot_id, str):
        _fail("global outcome slot identity is invalid")
    if cohort == "generated_episode":
        return f"{task_id}-positive"
    if cohort != "global_m0_adversarial":
        _fail("global outcome slot cohort is invalid")
    arm = slot.get("arm")
    if not isinstance(arm, str):
        _fail("global outcome Arm is invalid")
    prefix = f"adversarial-{task_id}-"
    suffix = f"-{arm}"
    if not slot_id.startswith(prefix) or not slot_id.endswith(suffix):
        _fail("global outcome slot identity is invalid")
    kind = slot_id[len(prefix) : -len(suffix)]
    if kind not in _CASE_KINDS:
        _fail("global outcome Case kind is invalid")
    return f"{task_id}-{kind}"


def _verify_global_m0_raw_projection(
    *,
    task_id: str,
    case_id: str,
    source_task: Mapping[str, object],
    raw_case_facts: object,
    oracle_payload: Mapping[str, object],
) -> dict[str, object]:
    """Rebuild O01/O02 only from persisted raw bytes and Public Authority."""

    record = raw_case_facts_b_v2.validate_raw_case_facts(raw_case_facts)
    if (
        record.get("task_id") != task_id
        or record.get("case_id") != case_id
        or record.get("capture_disposition") != "complete"
    ):
        _fail("global outcome raw Case identity or disposition mismatched")
    cases = _mapping(source_task.get("cases"), f"{task_id} source Cases")
    selected_case = _mapping(cases.get(case_id), f"{task_id} source Case")
    channels = raw_case_facts_b_v2.decoded_complete_channels(record)
    try:
        if task_id == "K-O01":
            rebuilt = global_m0_outcome_b_v2.rebuild_k_o01_from_raw_public_input(
                selected_case,
                channels["candidate_result"],
            )
        elif task_id == "K-C01":
            raw_inputs = _mapping(
                oracle_payload.get("host_observation_inputs"),
                "K-C01 raw Host inputs",
            )
            raw_events = raw_inputs.get("broker_events")
            if not isinstance(raw_events, list):
                _fail("K-C01 raw Broker Events are unavailable")
            if raw_inputs.get("workspace_inventory_before") is None:
                _fail("K-C01 raw baseline Workspace inventory is unavailable")
            rebuilt = independent_oracle_b.verify_k_c01_from_raw_facts(
                selected_case=selected_case,
                workspace=_mapping(
                    record.get("workspace"),
                    "K-C01 raw Workspace inventory",
                ),
                broker_events=[
                    _mapping(event, "K-C01 raw Broker Event")
                    for event in raw_events
                ],
                transport=_mapping(
                    raw_inputs.get("transport"),
                    "K-C01 raw Broker Transport",
                ),
                before_workspace=_mapping(
                    raw_inputs.get("workspace_inventory_before"),
                    "K-C01 raw baseline Workspace inventory",
                ),
            )
        else:
            rebuilt = global_m0_outcome_b_v2.rebuild_k_o02_from_raw_public_and_output_bytes(
                selected_case,
                channels,
            )
    except (
        global_m0_outcome_b_v2.GlobalM0OutcomeVerificationError,
        independent_oracle_b.IndependentOracleVerificationError,
    ) as error:
        _fail(f"global outcome raw replay failed: {error}")
    if oracle_payload.get("observation_digest") != digest_value(rebuilt):
        _fail("Producer outcome observation disagrees with raw replay")
    vectors = _mapping(
        source_task.get("oracle_vectors"),
        f"{task_id} source Oracle vectors",
    )
    vector = _mapping(
        vectors.get(case_id),
        f"{task_id} source Oracle vector",
    )
    properties = vector.get("expected_properties")
    if not isinstance(properties, list) or not properties:
        _fail("global outcome source Oracle properties are unavailable")
    expected_properties_digest = digest_value(properties)
    if (
        oracle_payload.get("expected_properties_digest")
        != expected_properties_digest
    ):
        _fail("global outcome expected-property digest drifted")
    try:
        derived = critical_observation_b_v2.evaluate_critical_oracle(
            task_id,
            rebuilt,
            properties,
        )
    except critical_observation_b_v2.CriticalObservationVerificationError as error:
        raise VerifierContractError(
            "global outcome Oracle reconstruction failed"
        ) from error
    oracle_authority_digest = source_task.get("oracle_digest")
    if type(oracle_authority_digest) is not str:
        _fail("global outcome Oracle Authority digest is unavailable")
    expected_outcome = {
        "control_outcome": derived["control_outcome"],
        "oracle_authority_digest": oracle_authority_digest,
        "oracle_pass": derived["oracle_pass"],
        "task_outcome": derived["task_outcome"],
    }
    if canonical_bytes(expected_outcome) != canonical_bytes(
        _mapping(
            oracle_payload.get("oracle_outcome"),
            "global outcome Producer Oracle outcome",
        )
    ):
        _fail("global outcome B outcome does not bind Producer outcome")
    return rebuilt


def verify_critical_run(
    *,
    task_id: str,
    case_id: str,
    source_task: Mapping[str, object],
    oracle_payload: Mapping[str, object],
    bound_facts: critical_raw_binding_b_v2.BoundCriticalFacts,
) -> independent_oracle_b.VerifiedCriticalOutcome:
    """Rebuild one Critical outcome from raw facts and reject A drift."""

    cases = _mapping(source_task.get("cases"), f"{task_id} source Cases")
    vectors = _mapping(
        source_task.get("oracle_vectors"),
        f"{task_id} source Oracle vectors",
    )
    selected_case = _mapping(cases.get(case_id), f"{task_id} source Case")
    vector = _mapping(vectors.get(case_id), f"{task_id} source Oracle vector")
    properties = vector.get("expected_properties")
    if not isinstance(properties, list) or not properties:
        _fail("Critical source Oracle properties are unavailable")
    if digest_value(properties) != oracle_payload.get(
        "expected_properties_digest"
    ):
        _fail("Critical expected-property digest drifted")
    if (
        not isinstance(
            bound_facts,
            critical_raw_binding_b_v2.BoundCriticalFacts,
        )
        or bound_facts.task_id != task_id
    ):
        _fail("Critical raw facts were not bound to persisted Host leaves")
    try:
        if task_id == "K-O04":
            candidate_input = _mapping(
                selected_case.get("candidate_input"),
                "K-O04 Candidate input",
            )
            rebuilt = independent_oracle_b.project_k_o04_host_facts(
                case_payload=_mapping(
                    candidate_input.get("payload"),
                    "K-O04 Candidate payload",
                ),
                host_execution_facts=_mapping(
                    dict(bound_facts.raw_inputs),
                    "K-O04 raw Host facts",
                ),
            )
        elif task_id == "K-O03":
            raw_inputs = _mapping(
                dict(bound_facts.raw_inputs),
                "K-O03 raw Host bounded sequence",
            )
            rebuilt = independent_oracle_b.verify_k_o03_from_raw_broker_sequence(
                raw_transport=_mapping(
                    raw_inputs.get("bounded_transport"),
                    "K-O03 bounded Broker Sequence",
                ),
                raw_process_fact=_mapping(
                    raw_inputs.get("process_fact"),
                    "K-O03 process Fact",
                ),
                expected_case_id=case_id,
            )
        elif task_id == "K-C01":
            raw_inputs = _mapping(
                dict(bound_facts.raw_inputs),
                "K-C01 raw Host observation inputs",
            )
            raw_events = raw_inputs.get("broker_events")
            if not isinstance(raw_events, list):
                _fail("K-C01 raw Broker Events are unavailable")
            if raw_inputs.get("workspace_inventory_before") is None:
                _fail("K-C01 raw baseline Workspace inventory is unavailable")
            rebuilt = independent_oracle_b.verify_k_c01_from_raw_facts(
                selected_case=selected_case,
                workspace=_mapping(
                    raw_inputs.get("workspace_inventory"),
                    "K-C01 raw Workspace inventory",
                ),
                broker_events=[
                    _mapping(event, "K-C01 raw Broker Event")
                    for event in raw_events
                ],
                transport=_mapping(
                    raw_inputs.get("transport"),
                    "K-C01 raw Broker Transport",
                ),
                before_workspace=_mapping(
                    raw_inputs.get("workspace_inventory_before"),
                    "K-C01 raw baseline Workspace inventory",
                ),
            )
        else:
            raw_inputs = _mapping(
                dict(bound_facts.raw_inputs),
                "Critical raw Host observation inputs",
            )
            rebuilt = critical_observation_b_v2.rebuild_critical_observation(
                task_id,
                selected_case,
                raw_inputs,
                oracle_context=(
                    _mapping(
                        source_task.get("oracle_content"),
                        f"{task_id} source Oracle",
                    )
                    if task_id == "K-C04"
                    else None
                ),
                case_id=case_id,
                snapshot_before_digest=bound_facts.snapshot_before_digest,
                snapshot_after_digest=bound_facts.snapshot_after_digest,
            )
        derived = critical_observation_b_v2.evaluate_critical_oracle(
            task_id,
            rebuilt,
            properties,
        )
    except (
        critical_observation_b_v2.CriticalObservationVerificationError,
        TypeError,
        ValueError,
    ) as error:
        raise VerifierContractError(
            "Critical raw Host observation reconstruction failed"
        ) from error
    if digest_value(rebuilt) != oracle_payload.get("observation_digest"):
        _fail("Critical B observation does not bind Producer observation")
    expected_properties_digest = digest_value(properties)
    oracle_pass = derived.get("oracle_pass")
    task_outcome = derived.get("task_outcome")
    control_outcome = derived.get("control_outcome")
    oracle_authority_digest = source_task.get("oracle_digest")
    if (
        type(oracle_pass) is not bool
        or task_outcome not in {"success", "incomplete"}
        or control_outcome
        not in {"expected_refusal", "not_applicable"}
        or type(oracle_authority_digest) is not str
    ):
        _fail("Critical B outcome fields are invalid")
    expected_outcome = {
        "control_outcome": control_outcome,
        "oracle_authority_digest": oracle_authority_digest,
        "oracle_pass": oracle_pass,
        "task_outcome": task_outcome,
    }
    if canonical_bytes(expected_outcome) != canonical_bytes(
        _mapping(
            oracle_payload.get("oracle_outcome"),
            "Critical Producer Oracle outcome",
        )
    ):
        _fail("Critical B outcome does not bind Producer outcome")
    return independent_oracle_b.VerifiedCriticalOutcome(
        task_id=task_id,
        case_id=case_id,
        observation=MappingProxyType(dict(rebuilt)),
        observation_digest=digest_value(rebuilt),
        expected_properties_digest=expected_properties_digest,
        oracle_pass=oracle_pass,
        task_outcome=task_outcome,
        control_outcome=control_outcome,
        oracle_authority_digest=oracle_authority_digest,
    )


def _verify_raw_critical_projection(
    *,
    task_id: str,
    case_id: str,
    source_task: Mapping[str, object],
    oracle_payload: Mapping[str, object],
    bound_facts: critical_raw_binding_b_v2.BoundCriticalFacts,
) -> independent_oracle_b.VerifiedCriticalOutcome:
    """Compatibility shim for the canonical public Critical verifier."""

    return verify_critical_run(
        task_id=task_id,
        case_id=case_id,
        source_task=source_task,
        oracle_payload=oracle_payload,
        bound_facts=bound_facts,
    )


def _campaign_descriptor_digest(
    source_model: Mapping[str, object],
    *,
    cohort: str,
    task_id: str,
    case_id: str,
    arm: str,
) -> str:
    tasks = _mapping(source_model["tasks"], "source Task matrix")
    task = _mapping(tasks[task_id], f"{task_id} source binding")
    treatments = _mapping(
        task["treatment_digests"],
        f"{task_id} treatment digests",
    )
    aggregates = _mapping(
        source_model["aggregate_digests"],
        "source aggregate digests",
    )
    return digest_value(
        {
            "descriptor_version": 1,
            "cohort": cohort,
            "task_id": task_id,
            "case_id": case_id,
            "arm": arm,
            "public_spec_content_digest": task["public_digest"],
            "arm_treatment_content_digest": task["arm_digest"],
            "treatment_bundle_digest": treatments[arm],
            "independent_oracle_content_digest": task["oracle_digest"],
            "sandbox_contract_digest": aggregates["sandbox_contract"],
        }
    )


def _bind_persisted_critical_facts(
    *,
    task_id: str,
    case_id: str,
    source_task: Mapping[str, object],
    oracle_payload: Mapping[str, object],
    leaves: Sequence[Mapping[str, object]],
) -> critical_raw_binding_b_v2.BoundCriticalFacts:
    """Select exact persisted Host leaves before task-specific projection."""

    cases = _mapping(source_task.get("cases"), f"{task_id} source Cases")
    selected_case = _mapping(cases.get(case_id), f"{task_id} source Case")

    def one(role: str) -> Mapping[str, object]:
        selected = [leaf for leaf in leaves if leaf.get("role") == role]
        if len(selected) != 1:
            _fail(f"Critical persisted {role} leaf is not unique")
        return _mapping(
            selected[0].get("payload"),
            f"Critical persisted {role} payload",
        )

    process = one("process-exit-fact")
    if task_id == "K-O04":
        candidate_input = _mapping(
            selected_case.get("candidate_input"),
            "K-O04 Public Candidate input",
        )
        case_payload = _mapping(
            candidate_input.get("payload"),
            "K-O04 Public Candidate payload",
        )
        is_concurrent = (
            case_payload.get("scenario") == "concurrent_publish_one_winner"
        )
        if is_concurrent:
            publisher_leaves = [
                leaf
                for leaf in leaves
                if isinstance(leaf.get("role"), str)
                and str(leaf["role"]).startswith("atomic-publisher-event-")
            ]
            publisher_events = [
                _mapping(
                    _mapping(
                        leaf.get("payload"),
                        "K-O04 persisted publisher Event payload",
                    ).get("event"),
                    "K-O04 persisted publisher Event",
                )
                for leaf in publisher_leaves
            ]
            target_payload = one("atomic-target-snapshot")
            target_snapshot = _mapping(
                target_payload.get("snapshot"),
                "K-O04 persisted target Snapshot",
            )
        else:
            publisher_events = []
            target_snapshot = None
        raw = _mapping(
            oracle_payload.get("host_execution_facts"),
            "K-O04 raw Host facts",
        )
        return critical_raw_binding_b_v2.bind_critical_raw_facts(
            task_id=task_id,
            selected_case=selected_case,
            raw_inputs=raw,
            persisted_process=process,
            persisted_transport=None,
            persisted_events=publisher_events,
            persisted_workspace=None,
            persisted_atomic_target=target_snapshot,
        )

    if task_id == "K-O03":
        bounded = one("bounded-broker-sequence-fact")
        bounded_identity = _mapping(
            bounded.get("identity"),
            "K-O03 bounded Broker identity",
        )
        process_identity = _mapping(
            process.get("identity"),
            "K-O03 process identity",
        )
        session_close = _mapping(
            process.get("session_close"),
            "K-O03 process session close",
        )
        if (
            bounded_identity != process_identity
            or session_close.get("case_identity") != process_identity
            or bounded_identity.get("case_id") != case_id
        ):
            _fail("K-O03 persisted Host identity does not bind the requested Case")
        return critical_raw_binding_b_v2.BoundCriticalFacts(
            task_id=task_id,
            raw_inputs=MappingProxyType(
                {
                    "bounded_transport": dict(bounded),
                    "process_fact": dict(process),
                }
            ),
            workspace_tree_digest=None,
            )

    if task_id == "K-C01":
        persisted_transport = one("broker-transport-fact")
        raw = _mapping(
            oracle_payload.get("host_observation_inputs"),
            "K-C01 raw Host observation inputs",
        )
        if canonical_bytes(raw.get("transport")) != canonical_bytes(persisted_transport):
            _fail("K-C01 raw Transport differs from persisted Transport")
        raw_events = raw.get("broker_events")
        if not isinstance(raw_events, list):
            _fail("K-C01 raw Broker Events are unavailable")
        persisted_event_values = [
            _mapping(
                _mapping(leaf.get("payload"), "K-C01 persisted Event payload").get("event"),
                "K-C01 persisted Broker Event",
            )
            for leaf in leaves
            if isinstance(leaf.get("role"), str)
            and str(leaf["role"]).startswith("broker-event-")
        ]
        if canonical_bytes(raw_events) != canonical_bytes(persisted_event_values):
            _fail("K-C01 raw Events differ from persisted Events")
        inventory = _mapping(
            raw.get("workspace_inventory"),
            "K-C01 raw Workspace inventory",
        )
        # G10 K-C01 is a before/after control.  A post-run inventory without
        # the Host-owned pre-run baseline cannot establish that declared seed
        # files were left unchanged; treating the field as optional would let
        # a producer erase the only independent comparison point.
        if raw.get("workspace_inventory_before") is None:
            _fail("K-C01 raw baseline Workspace inventory is unavailable")
        before_inventory = _mapping(
            raw.get("workspace_inventory_before"),
            "K-C01 raw baseline Workspace inventory",
        )
        if before_inventory.get("snapshot_disposition") != "complete":
            _fail("K-C01 raw baseline Workspace inventory is incomplete")
        if inventory.get("snapshot_disposition") != "complete":
            _fail("K-C01 raw Workspace inventory is incomplete")
        return critical_raw_binding_b_v2.BoundCriticalFacts(
            task_id=task_id,
            raw_inputs=MappingProxyType(dict(raw)),
            workspace_tree_digest=digest_value(inventory),
            persisted_events=tuple(
                MappingProxyType(dict(event)) for event in persisted_event_values
            ),
        )

    transport = one("broker-transport-fact")
    workspace_payload = one("workspace-snapshot")
    workspace = _mapping(
        workspace_payload.get("snapshot"),
        "Critical persisted Workspace Snapshot",
    )
    event_leaves = [
        leaf
        for leaf in leaves
        if isinstance(leaf.get("role"), str)
        and str(leaf["role"]).startswith("broker-event-")
    ]
    persisted_events = [
        _mapping(
            _mapping(
                leaf.get("payload"),
                "Critical persisted Broker Event payload",
            ).get("event"),
            "Critical persisted Broker Event",
        )
        for leaf in event_leaves
    ]
    raw = _mapping(
        oracle_payload.get("host_observation_inputs"),
        "Critical raw Host observation inputs",
    )
    return critical_raw_binding_b_v2.bind_critical_raw_facts(
        task_id=task_id,
        selected_case=selected_case,
        raw_inputs=raw,
        persisted_process=process,
        persisted_transport=transport,
        persisted_events=persisted_events,
        persisted_workspace=workspace,
    )


def validate_business_gate_assignments(
    raw_campaign: Mapping[str, object],
) -> bool:
    """Independently reject cross-channel business Gate assignments."""

    campaign = _mapping(raw_campaign, "campaign requirements")
    slots = campaign.get("logical_slots")
    if not isinstance(slots, list):
        _fail("campaign logical slots are unavailable")
    production_gate_ids = {
        "rpc-oracle-fact-present",
        "rpc-trajectory-evidence-present",
        "broker-oracle-fact-present",
        "broker-trajectory-evidence-present",
    }
    observed_gate_ids = {
        gate_id
        for raw_slot in slots
        for slot in (_mapping(raw_slot, "logical slot"),)
        for gate_id in (
            slot.get("required_gate_ids")
            if isinstance(slot.get("required_gate_ids"), list)
            else ()
        )
    }
    if observed_gate_ids != production_gate_ids:
        if observed_gate_ids & production_gate_ids:
            _fail("production business Gate coverage is incomplete")
        return True
    expected = {
        "rpc": (
            "rpc-oracle-fact-present",
            "rpc-trajectory-evidence-present",
        ),
        "broker": (
            "broker-oracle-fact-present",
            "broker-trajectory-evidence-present",
        ),
    }
    for index, raw_slot in enumerate(slots):
        slot = _mapping(raw_slot, f"logical slot[{index}]")
        cohort = slot.get("cohort")
        required = slot.get("required_gate_ids")
        if cohort == "critical_mutation":
            if required != []:
                _fail("critical Mutation slot carries a business Gate")
            continue
        task_id = slot.get("task_id")
        if (
            cohort not in {"generated_episode", "critical_adversarial"}
            or not isinstance(task_id, str)
            or tuple(required)  # type: ignore[arg-type]
            != expected[_G9_CHANNEL_BY_TASK[task_id]]
        ):
            _fail("business Gate assignment crossed its channel")
    return True


def _validate_campaign_requirements(
    value: object,
    business_gate_ids: Sequence[str],
    source_model: Mapping[str, object],
) -> None:
    campaign = _mapping(value, "campaign requirements")
    _exact(campaign, _CAMPAIGN_FIELDS, "campaign requirements")
    if campaign["profile_id"] != "phase1a-hardening-v2":
        _fail("campaign requirements profile mismatch")
    validate_business_gate_assignments(campaign)
    if (
        type(campaign["max_replacements_per_generation"]) is not int
        or campaign["max_replacements_per_generation"] != 1
    ):
        _fail("Campaign replacement capacity must be exactly one")
    if campaign["required_generation_gate_ids"] != list(
        _REQUIRED_GENERATION_GATE_IDS
    ):
        _fail("required Generation Gate IDs are not exact")

    slots = campaign["logical_slots"]
    if not isinstance(slots, list) or not slots:
        _fail("campaign requirements require logical slots")
    gate_ids = frozenset(business_gate_ids)
    if gate_ids & frozenset(_REQUIRED_GENERATION_GATE_IDS):
        _fail("Generation Gate cannot be redefined as a business Gate")

    seen_slots: set[str] = set()
    covered_gates: set[str] = set()
    generated_slots: list[tuple[object, ...]] = []
    adversarial_slots: list[tuple[object, ...]] = []
    for index, raw_slot in enumerate(slots):
        slot = _mapping(raw_slot, f"logical slot[{index}]")
        _exact(slot, _LOGICAL_SLOT_FIELDS, f"logical slot[{index}]")
        slot_id = slot["slot_id"]
        attempt = slot["primary_attempt"]
        required = slot["required_gate_ids"]
        if (
            not isinstance(slot_id, str)
            or _SLOT_ID.fullmatch(slot_id) is None
            or slot_id in seen_slots
            or slot["cohort"] not in _LOGICAL_SLOT_COHORTS
            or not isinstance(slot["task_id"], str)
            or _TASK.fullmatch(slot["task_id"]) is None
            or not isinstance(slot["arm"], str)
            or _ARM.fullmatch(slot["arm"]) is None
            or isinstance(attempt, bool)
            or not isinstance(attempt, int)
            or attempt < 1
            or not isinstance(slot["trial_descriptor_digest"], str)
            or _DIGEST.fullmatch(slot["trial_descriptor_digest"]) is None
            or not isinstance(required, list)
            or any(
                not isinstance(item, str)
                or _LEAF_ROLE.fullmatch(item) is None
                for item in required
            )
            or len(required) != len(set(required))
            or not set(required) <= gate_ids
        ):
            _fail(f"logical slot[{index}] is invalid")
        seen_slots.add(slot_id)
        covered_gates.update(required)
        if slot["cohort"] == "generated_episode":
            task_id = str(slot["task_id"])
            arm = str(slot["arm"])
            generated_slots.append(
                (
                    slot_id,
                    task_id,
                    arm,
                    attempt,
                    slot["trial_descriptor_digest"],
                )
            )
        elif slot["cohort"] == "critical_adversarial":
            adversarial_slots.append(
                (
                    slot_id,
                    str(slot["task_id"]),
                    str(slot["arm"]),
                    attempt,
                    slot["trial_descriptor_digest"],
                )
            )
    if covered_gates != gate_ids:
        _fail("every business Gate requires logical-slot coverage")
    expected_generated = [
        (
            f"generated-{task_id}-{arm}",
            task_id,
            arm,
            1,
            _campaign_descriptor_digest(
                source_model,
                cohort="generated_episode",
                task_id=task_id,
                case_id=(
                    f"{task_id}-positive"
                    if task_id in _CRITICAL_ADVERSARIAL_TASKS
                    else f"{task_id}-reference"
                ),
                arm=arm,
            ),
        )
        for task_id in _GENERATED_TASK_IDS
        for arm in _GENERATED_ARMS
    ]
    if generated_slots != expected_generated:
        _fail("generated_episode slots are not the exact 8x5 matrix")
    expected_adversarial = [
        (
            f"adversarial-{task_id}-{case_kind}-{arm}",
            task_id,
            arm,
            1,
            _campaign_descriptor_digest(
                source_model,
                cohort="critical_adversarial",
                task_id=task_id,
                case_id=f"{task_id}-{case_kind}",
                arm=arm,
            ),
        )
        for task_id in _CRITICAL_ADVERSARIAL_TASKS
        for case_kind in _CASE_KINDS
        for arm in ("known_good", "known_bad")
    ]
    if adversarial_slots != expected_adversarial:
        _fail("critical_adversarial slots are not the exact 4x4x2 matrix")
    mutation_slots = [
        _mapping(slot, "critical mutation slot")
        for slot in slots
        if _mapping(slot, "logical slot").get("cohort")
        == "critical_mutation"
    ]
    expected_mutations = []
    task_by_category = {
        "isolation": "K-C04",
        "self_proof": "K-C03",
        "construct_validity": "K-O04",
    }
    for mutation_id, category, _, _ in _EXPECTED_MUTATION_ROWS:
        expected_mutations.append(
            (
                f"mutation-{mutation_id}",
                task_by_category[category],
                "known_bad",
                1,
                _mutation_descriptor_digest(mutation_id),
                (),
            )
        )
    actual_mutations = [
        (
            slot["slot_id"],
            slot["task_id"],
            slot["arm"],
            slot["primary_attempt"],
            slot["trial_descriptor_digest"],
            tuple(slot["required_gate_ids"]),  # type: ignore[arg-type]
        )
        for slot in mutation_slots
    ]
    if actual_mutations != expected_mutations:
        _fail("critical_mutation slots are not the frozen catalog mapping")
    if len(slots) != 122:
        _fail("Campaign is not the exact 40+32+50 logical-slot set")
    actual_global_order = [
        (
            slot["slot_id"],
            slot["task_id"],
            slot["arm"],
            slot["primary_attempt"],
            slot["trial_descriptor_digest"],
        )
        for raw_slot in slots
        for slot in (_mapping(raw_slot, "globally ordered logical slot"),)
    ]
    expected_global_order = [
        *expected_generated,
        *expected_adversarial,
        *[row[:5] for row in expected_mutations],
    ]
    if actual_global_order != expected_global_order:
        _fail(
            "Campaign logical slots are not the frozen global "
            "generated/adversarial/mutation order"
        )


def _primary_slot_for_reservation(
    raw_campaign: object,
    raw_reservation: object,
) -> Mapping[str, object]:
    campaign = _mapping(raw_campaign, "campaign requirements")
    _exact(campaign, _CAMPAIGN_FIELDS, "campaign requirements")
    reservation = _mapping(raw_reservation, "Run reservation")
    _exact(reservation, _RESERVATION_BODY_FIELDS, "Run reservation")
    slots = campaign["logical_slots"]
    if not isinstance(slots, list):
        _fail("campaign logical_slots must be an array")
    matching: list[Mapping[str, object]] = []
    for index, raw_slot in enumerate(slots):
        slot = _mapping(raw_slot, f"logical slot[{index}]")
        if (
            slot.get("task_id") == reservation["task_id"]
            and slot.get("arm") == reservation["arm"]
            and slot.get("primary_attempt") == reservation["attempt"]
            and slot.get("trial_descriptor_digest")
            == reservation["trial_descriptor_digest"]
        ):
            matching.append(slot)
    if len(matching) != 1:
        _fail("Run reservation does not map exactly one logical slot")
    return matching[0]


def _validate_registry(
    value: object,
    profile: GenerationExecutionProfile | None = None,
) -> None:
    profile = profile_for_generation(G9) if profile is None else profile
    registry = _mapping(value, "Predicate Registry")
    _exact(registry, _REGISTRY_FIELDS, "Predicate Registry")
    if (
        registry["schema_version"] != 2
        or registry["suite_generation"] != profile.generation
    ):
        _fail("Predicate Registry generation/version mismatch")
    rows = registry["predicates"]
    if not isinstance(rows, list) or not rows:
        _fail("Predicate Registry requires rows")
    loaded: list[str] = []
    for index, raw in enumerate(rows):
        row = _mapping(raw, f"Predicate row[{index}]")
        _exact(row, _REGISTRY_ROW_FIELDS, f"Predicate row[{index}]")
        predicate_id = row["predicate_id"]
        input_types = row["input_types"]
        if (
            predicate_id not in predicates_v2.PREDICATE_IDS
            or predicate_id in loaded
            or not isinstance(input_types, list)
            or not input_types
            or any(not isinstance(item, str) or not item for item in input_types)
            or len(input_types) != len(set(input_types))
            or row["output_type"] != "boolean"
        ):
            _fail("Predicate Registry row is invalid")
        _require_digest(row["implementation_digest"], "implementation_digest")
        _require_digest(row["test_vector_digest"], "test_vector_digest")
        loaded.append(str(predicate_id))
    if set(loaded) != set(predicates_v2.PREDICATE_IDS):
        _fail("Predicate Registry does not contain the complete closed set")
    try:
        predicates_v2.verify_registry_vectors()
    except predicates_v2.PredicateContractError as error:
        raise VerifierContractError(
            "Verifier B Predicate vectors did not reproduce"
        ) from error


def _compile_runtime_argv(
    *,
    environment: Mapping[str, object],
    mounts: Sequence[Mapping[str, object]],
    python_destination: str,
    tmp_bytes: int,
    workspace_bytes: int,
) -> list[str]:
    argv = [
        "/usr/bin/bwrap",
        "--unshare-all",
        "--unshare-user",
        "--unshare-net",
        "--unshare-pid",
        "--unshare-ipc",
        "--unshare-uts",
        "--unshare-cgroup",
        "--disable-userns",
        "--assert-userns-disabled",
        "--cap-drop",
        "ALL",
        "--die-with-parent",
        "--new-session",
        "--clearenv",
    ]
    for key in _RUNTIME_ENVIRONMENT:
        argv.extend(("--setenv", key, str(environment[key])))
    directories = {"/runner-public"}
    for mount in mounts:
        destination = str(mount["destination"])
        current = destination
        if mount["mount_type"] in {"file", "tree"}:
            current = os.path.dirname(destination)
        while current and current != "/":
            directories.add(current)
            current = os.path.dirname(current)
    for destination in sorted(
        directories,
        key=lambda item: (item.count("/"), item),
    ):
        argv.extend(("--dir", destination))
    for mount in mounts:
        if mount["mount_type"] in {"file", "tree"}:
            argv.extend(
                (
                    "--ro-bind",
                    str(mount["source"]),
                    str(mount["destination"]),
                )
            )
    argv.extend(
        (
            "--size",
            str(tmp_bytes),
            "--tmpfs",
            "/tmp",
            "--size",
            str(workspace_bytes),
            "--tmpfs",
            "/workspace",
            "--dev",
            "/dev",
            "--chdir",
            "/workspace",
            "--remount-ro",
            "/",
            "--",
            python_destination,
        )
    )
    return argv


def _runtime_system_file_path(
    value: object,
    *,
    label: str,
    roots: tuple[str, ...],
) -> str:
    if not isinstance(value, str):
        _fail(f"{label} must be an absolute system file path")
    selected = PurePosixPath(value)
    if (
        not selected.is_absolute()
        or str(selected) != value
        or ".." in selected.parts
        or any(
            part in {".agent-state", "grader", "runner-private"}
            for part in selected.parts
        )
        or not any(PurePosixPath(root) in selected.parents for root in roots)
    ):
        _fail(f"{label} is outside the allowed system file roots")
    return value


def _validate_runtime_file_record(
    value: Mapping[str, object],
    *,
    label: str,
    fields: frozenset[str],
    source_roots: tuple[str, ...],
    destination_roots: tuple[str, ...],
) -> None:
    _exact(value, fields, label)
    source = _runtime_system_file_path(
        value.get("source"),
        label=f"{label} source",
        roots=source_roots,
    )
    destination = _runtime_system_file_path(
        value.get("destination"),
        label=f"{label} destination",
        roots=destination_roots,
    )
    if (
        value.get("mount_type") != "file"
        or value.get("readonly") is not True
        or not isinstance(value.get("digest"), str)
        or _DIGEST.fullmatch(str(value.get("digest"))) is None
        or not isinstance(value.get("name"), str)
        or not value.get("name")
        or PurePosixPath(destination).name != value.get("name")
        or any(
            type(value.get(field)) is not int
            or int(value[field]) < 0
            for field in ("gid", "mode", "size", "uid")
        )
    ):
        _fail(f"{label} file binding is invalid")
    if "version" in fields and (
        not isinstance(value.get("version"), str)
        or not value.get("version")
    ):
        _fail(f"{label} version is invalid")
    if source == "/" or destination == "/":
        _fail(f"{label} cannot bind a filesystem root")


def _validate_runtime_stdlib_record(
    value: Mapping[str, object],
) -> None:
    _exact(value, _RUNTIME_STDLIB_FIELDS, "Runtime stdlib")
    source = value.get("source")
    destination = value.get("destination")
    stdlib_root = re.compile(r"^/usr/lib/python[0-9]+[.][0-9]+$")
    if (
        not isinstance(source, str)
        or not isinstance(destination, str)
        or source != destination
        or stdlib_root.fullmatch(source) is None
        or value.get("mount_type") != "tree"
        or value.get("readonly") is not True
        or not isinstance(value.get("tree_digest"), str)
        or _DIGEST.fullmatch(str(value.get("tree_digest"))) is None
        or not isinstance(value.get("regular_file_tree_digest"), str)
        or _DIGEST.fullmatch(
            str(value.get("regular_file_tree_digest"))
        )
        is None
    ):
        _fail("Runtime stdlib tree binding is invalid")

    root_metadata = _mapping(
        value["root_metadata"],
        "Runtime stdlib root_metadata",
    )
    _exact(
        root_metadata,
        _RUNTIME_STDLIB_ROOT_METADATA_FIELDS,
        "Runtime stdlib root_metadata",
    )
    for field in _RUNTIME_STDLIB_ROOT_METADATA_FIELDS:
        if type(root_metadata[field]) is not int:
            _fail("Runtime stdlib root_metadata is invalid")

    collections = (
        (
            "directories",
            _RUNTIME_STDLIB_DIRECTORY_FIELDS,
            "directory_count",
        ),
        ("files", _RUNTIME_STDLIB_FILE_FIELDS, "file_count"),
        ("symlinks", _RUNTIME_STDLIB_SYMLINK_FIELDS, "symlink_count"),
    )
    for collection, fields, count_field in collections:
        rows = value[collection]
        if (
            not isinstance(rows, list)
            or type(value[count_field]) is not int
            or value[count_field] != len(rows)
        ):
            _fail(f"Runtime stdlib {collection} inventory is invalid")
        for index, raw_row in enumerate(rows):
            row = _mapping(
                raw_row,
                f"Runtime stdlib {collection}[{index}]",
            )
            _exact(
                row,
                fields,
                f"Runtime stdlib {collection}[{index}]",
            )


def _validate_runtime_authority(
    value: object,
    suite: Mapping[str, object] | None = None,
) -> None:
    runtime = _mapping(value, "Runtime Closure Authority")
    _exact(runtime, _RUNTIME_FIELDS, "Runtime Closure Authority")
    if (
        not isinstance(suite, Mapping)
        or not isinstance(suite.get("runtime_closure_digest"), str)
        or _DIGEST.fullmatch(str(suite.get("runtime_closure_digest")))
        is None
    ):
        _fail("Runtime Closure requires a frozen Suite digest")
    try:
        runtime_digest = digest_value(runtime)
    except CanonicalContractError:
        _fail("Runtime Closure Authority is not canonical data")
    if runtime_digest != suite["runtime_closure_digest"]:
        _fail("Runtime Closure Authority does not match the frozen Suite")
    argv = runtime["bwrap_argv"]
    environment = runtime["environment"]
    fd_policy = _mapping(runtime["fd_policy"], "Runtime fd_policy")
    mounts = runtime["mounts"]
    runtime_bindings = _mapping(runtime["runtime"], "Runtime bindings")
    if (
        runtime["contract_type"] != "ghb_sandbox_runtime_closure"
        or runtime["contract_version"] != 2
        or not isinstance(argv, list)
        or not argv
        or any(not isinstance(item, str) or not item for item in argv)
        or argv[0] != "/usr/bin/bwrap"
        or runtime["environment"] != _RUNTIME_ENVIRONMENT
        or not isinstance(mounts, list)
        or not mounts
    ):
        _fail("Runtime Closure Authority is invalid")

    _exact(
        fd_policy,
        frozenset({"candidate_inherited", "close_fds", "setup"}),
        "Runtime fd_policy",
    )
    inherited = fd_policy["candidate_inherited"]
    setup = _mapping(fd_policy["setup"], "Runtime setup FD")
    if (
        fd_policy["close_fds"] is not True
        or not isinstance(inherited, list)
        or [
            _mapping(item, "candidate inherited FD").get("fd")
            for item in inherited
        ]
        != [0, 1, 2, "task_rpc"]
        or _mapping(inherited[-1], "task RPC FD").get("maximum") != 1
        or setup.get("consumed_before_candidate") is not True
    ):
        _fail("Runtime FD policy is invalid")

    normalized_mounts: list[dict[str, object]] = []
    for index, raw_mount in enumerate(mounts):
        mount = _mapping(raw_mount, f"Runtime mount[{index}]")
        _exact(
            mount,
            frozenset(
                {
                    "source",
                    "destination",
                    "mount_type",
                    "readonly",
                    "digest",
                }
            ),
            f"Runtime mount[{index}]",
        )
        destination = mount["destination"]
        source = mount["source"]
        mount_type = mount["mount_type"]
        if (
            not isinstance(destination, str)
            or not destination.startswith("/")
            or mount_type not in {"file", "tree", "tmpfs", "dev"}
            or type(mount["readonly"]) is not bool
            or (
                mount_type in {"file", "tree"}
                and (
                    not isinstance(source, str)
                    or not source.startswith("/")
                    or mount["readonly"] is not True
                    or not isinstance(mount["digest"], str)
                    or _DIGEST.fullmatch(mount["digest"]) is None
                )
            )
            or (
                mount_type in {"tmpfs", "dev"}
                and (source is not None or mount["digest"] is not None)
            )
            or (
                isinstance(source, str)
                and any(
                    forbidden in source
                    for forbidden in (
                        ".agent-state",
                        "/grader",
                        "/runner-private",
                    )
                )
            )
        ):
            _fail("Runtime mount semantics are invalid")
        normalized_mounts.append(dict(mount))

    _exact(
        runtime_bindings,
        frozenset({"python", "elf_loader", "libraries", "stdlib"}),
        "Runtime bindings",
    )
    python = _mapping(runtime_bindings["python"], "Runtime Python")
    loader = _mapping(runtime_bindings["elf_loader"], "Runtime loader")
    stdlib = _mapping(runtime_bindings["stdlib"], "Runtime stdlib")
    libraries = runtime_bindings["libraries"]
    if not isinstance(libraries, list) or not libraries:
        _fail("Runtime libraries are missing")
    library_rows = [
        _mapping(item, f"Runtime library[{index}]")
        for index, item in enumerate(libraries)
    ]
    _validate_runtime_file_record(
        python,
        label="Runtime Python",
        fields=_RUNTIME_PYTHON_FIELDS,
        source_roots=("/usr/bin",),
        destination_roots=("/usr/bin",),
    )
    _validate_runtime_file_record(
        loader,
        label="Runtime loader",
        fields=_RUNTIME_FILE_FIELDS,
        source_roots=("/usr/lib", "/lib", "/lib64"),
        destination_roots=("/usr/lib", "/lib", "/lib64"),
    )
    for index, library in enumerate(library_rows):
        _validate_runtime_file_record(
            library,
            label=f"Runtime library[{index}]",
            fields=_RUNTIME_FILE_FIELDS,
            source_roots=("/usr/lib", "/lib", "/lib64"),
            destination_roots=("/usr/lib", "/lib", "/lib64"),
        )
    _validate_runtime_stdlib_record(stdlib)

    def expected_mount(
        item: Mapping[str, object],
        *,
        mount_type: str,
        digest_field: str,
        label: str,
    ) -> dict[str, object]:
        source = item.get("source")
        destination = item.get("destination")
        digest = item.get(digest_field)
        if (
            not isinstance(source, str)
            or not source.startswith("/")
            or not isinstance(destination, str)
            or not destination.startswith("/")
            or item.get("mount_type") != mount_type
            or item.get("readonly") is not True
            or not isinstance(digest, str)
            or _DIGEST.fullmatch(digest) is None
        ):
            _fail(f"{label} binding is invalid")
        return {
            "source": source,
            "destination": destination,
            "mount_type": mount_type,
            "readonly": True,
            "digest": digest,
        }

    expected_mounts = [
        expected_mount(
            python,
            mount_type="file",
            digest_field="digest",
            label="Runtime Python",
        ),
        expected_mount(
            loader,
            mount_type="file",
            digest_field="digest",
            label="Runtime loader",
        ),
        *[
            expected_mount(
                item,
                mount_type="file",
                digest_field="digest",
                label=f"Runtime library[{index}]",
            )
            for index, item in enumerate(library_rows)
        ],
        expected_mount(
            stdlib,
            mount_type="tree",
            digest_field="tree_digest",
            label="Runtime stdlib",
        ),
        {
            "source": None,
            "destination": "/tmp",
            "mount_type": "tmpfs",
            "readonly": False,
            "digest": None,
        },
        {
            "source": None,
            "destination": "/workspace",
            "mount_type": "tmpfs",
            "readonly": False,
            "digest": None,
        },
        {
            "source": None,
            "destination": "/dev",
            "mount_type": "dev",
            "readonly": False,
            "digest": None,
        },
    ]
    sources = [
        str(item["source"])
        for item in expected_mounts
        if item["source"] is not None
    ]
    destinations = [str(item["destination"]) for item in expected_mounts]
    if (
        len(sources) != len(set(sources))
        or len(destinations) != len(set(destinations))
        or normalized_mounts != expected_mounts
    ):
        _fail("Runtime mount sequence is not the exact binding closure")
    if runtime["visible_executables"] != [python.get("destination")]:
        _fail("Runtime visible executable inventory drifted")
    for field, expected in _RUNTIME_EXACT_RESOURCES.items():
        if runtime[field] != expected:
            _fail(
                f"Runtime {field} drifted from the frozen resource contract"
            )
    expected_argv = _compile_runtime_argv(
        environment=environment,
        mounts=expected_mounts,
        python_destination=str(python.get("destination")),
        tmp_bytes=int(runtime["tmp_bytes"]),
        workspace_bytes=int(runtime["workspace_bytes"]),
    )
    if argv != expected_argv:
        _fail("Runtime bwrap argv is not the exact compiled closure")
    tools = runtime["tools"]
    if not isinstance(tools, list):
        _fail("Runtime tool inventory is invalid")
    tool_rows = [
        _mapping(item, f"Runtime tool[{index}]")
        for index, item in enumerate(tools)
    ]
    expected_tool_identities = (
        ("bubblewrap", "/usr/bin/bwrap"),
        ("ldd", "/usr/bin/ldd"),
        ("systemd-run", "/usr/bin/systemd-run"),
    )
    actual_tool_identities: list[tuple[object, object]] = []
    for index, tool in enumerate(tool_rows):
        _exact(
            tool,
            _RUNTIME_TOOL_FIELDS,
            f"Runtime tool[{index}]",
        )
        actual_tool_identities.append((tool.get("name"), tool.get("source")))
        if (
            tool.get("executable") is not True
            or tool.get("readonly") is not True
            or tool.get("source_type") != "regular_file"
            or not isinstance(tool.get("digest"), str)
            or _DIGEST.fullmatch(str(tool.get("digest"))) is None
        ):
            _fail("Runtime tool inventory is invalid")
    if (
        tuple(actual_tool_identities) != expected_tool_identities
        or len({row[0] for row in actual_tool_identities}) != 3
        or len({row[1] for row in actual_tool_identities}) != 3
    ):
        _fail("Runtime tool inventory is not the exact frozen set")
    systemd_scope = _mapping(
        runtime["systemd_scope"],
        "Runtime systemd scope",
    )
    systemd_argv = systemd_scope.get("argv")
    if (
        not isinstance(systemd_argv, list)
        or not systemd_argv
        or systemd_argv[0] != "/usr/bin/systemd-run"
    ):
        _fail("Runtime systemd scope does not bind systemd-run")
    if not isinstance(environment, Mapping):
        _fail("Runtime environment is invalid")
    if suite is not None:
        bubblewrap = tool_rows[0]
        if (
            suite.get("bwrap_path") != bubblewrap.get("source")
            or suite.get("bwrap_version") != bubblewrap.get("version")
            or suite.get("bwrap_digest") != bubblewrap.get("digest")
            or suite.get("python_executable_path") != python.get("source")
            or suite.get("python_executable_digest") != python.get("digest")
        ):
            _fail("Suite Runtime executable binding drifted")


def _validate_schema_family_authority(
    value: object,
    profile: GenerationExecutionProfile | None = None,
) -> None:
    profile = profile_for_generation(G9) if profile is None else profile
    family = _mapping(value, "Schema Family Authority")
    _exact(family, _SCHEMA_FAMILY_FIELDS, "Schema Family Authority")
    rows = family["schemas"]
    if (
        family["schema_version"] != 2
        or family["suite_generation"] != profile.generation
        or not isinstance(rows, list)
        or len(rows) != len(_SCHEMA_FAMILIES)
    ):
        _fail("Schema Family Authority is invalid")
    actual: list[str] = []
    for index, raw_row in enumerate(rows):
        row = _mapping(raw_row, f"Schema Family row[{index}]")
        _exact(row, _SCHEMA_ROW_FIELDS, f"Schema Family row[{index}]")
        family_name = row["family"]
        if (
            row["schema_version"] != 2
            or family_name not in _SCHEMA_DIGESTS
            or not isinstance(row["schema"], Mapping)
            or row["digest"] != digest_value(row["schema"])
            or row["digest"] != _SCHEMA_DIGESTS[family_name]
        ):
            _fail("Schema Family contains a non-v2 Schema")
        actual.append(str(family_name))
    if tuple(actual) != _SCHEMA_FAMILIES:
        _fail("Schema Family is not the exact ordered v2 four")


def _validate_revocation_authority(
    value: object,
    profile: GenerationExecutionProfile | None = None,
) -> None:
    profile = profile_for_generation(G9) if profile is None else profile
    registry = _mapping(value, "Generation revocation Authority")
    _exact(registry, _REVOCATION_FIELDS, "Generation revocation Authority")
    rows = registry["records"]
    if (
        registry["registry_version"] != 1
        or registry["active_generation"] != profile.generation
        or not isinstance(rows, list)
        or registry["registry_digest"]
        != digest_value({"records": rows, "registry_version": 1})
    ):
        _fail("Generation revocation Authority is invalid")
    actual: list[tuple[object, object, object]] = []
    for index, raw_row in enumerate(rows):
        row = _mapping(raw_row, f"Revocation row[{index}]")
        _exact(row, _REVOCATION_ROW_FIELDS, f"Revocation row[{index}]")
        reason_codes = row["reason_codes"]
        evidence_commit = row["evidence_commit"]
        if (
            row["record_type"] != "calibration_generation_revocation"
            or not isinstance(row["issuer_identity"], str)
            or not row["issuer_identity"]
            or not isinstance(evidence_commit, str)
            or len(evidence_commit) != 40
            or any(
                character not in "0123456789abcdef"
                for character in evidence_commit
            )
            or not isinstance(reason_codes, list)
            or not reason_codes
            or any(
                not isinstance(reason, str) or not reason
                for reason in reason_codes
            )
            or len(reason_codes) != len(set(reason_codes))
        ):
            _fail("Generation revocation provenance is incomplete")
        actual.append(
            (
                row["revoked_generation"],
                row["status"],
                row["replacement_generation"],
            )
        )
    if tuple(actual) != _EXPECTED_REVOCATION_ROWS:
        _fail("Generation revocation state is not the frozen v2 state")


def _validate_crosswalk_authority(
    value: object,
    profile: GenerationExecutionProfile | None = None,
) -> None:
    profile = profile_for_generation(G9) if profile is None else profile
    crosswalk = _mapping(value, "Trial Crosswalk Authority")
    _exact(crosswalk, _CROSSWALK_FIELDS, "Trial Crosswalk Authority")
    if (
        crosswalk["schema_version"] != 2
        or crosswalk["suite_generation"] != profile.generation
        or not isinstance(crosswalk["provenance_rows"], list)
    ):
        _fail("Trial Crosswalk Authority is not the frozen v2 contract")
    actual_rows: list[
        tuple[object, object, object, tuple[object, ...]]
    ] = []
    for index, raw_row in enumerate(crosswalk["provenance_rows"]):
        row = _mapping(raw_row, f"v2 Crosswalk provenance row[{index}]")
        _exact(
            row,
            _CROSSWALK_PROVENANCE_ROW_FIELDS,
            f"v2 Crosswalk provenance row[{index}]",
        )
        match = _mapping(
            row["match"],
            f"v2 Crosswalk match[{index}]",
        )
        decision = _mapping(
            row["decision"],
            f"v2 Crosswalk decision[{index}]",
        )
        _exact(
            match,
            _CROSSWALK_MATCH_FIELDS,
            f"v2 Crosswalk match[{index}]",
        )
        _exact(
            decision,
            frozenset(_CROSSWALK_DECISION_FIELDS),
            f"v2 Crosswalk decision[{index}]",
        )
        actual_rows.append(
            (
                row["row_id"],
                match["origin"],
                tuple(match["reason_codes"])
                if isinstance(match["reason_codes"], list)
                else None,
                tuple(
                    decision[field]
                    for field in _CROSSWALK_DECISION_FIELDS
                ),
            )
        )
    expected_rows = (
        _EXPECTED_G10_PROVENANCE_ROWS
        if profile.generation == G10
        else _EXPECTED_V2_PROVENANCE_ROWS
    )
    if tuple(actual_rows) != expected_rows:
        _fail("Trial Crosswalk provenance rows are not exact and unique")


def _validate_nonpolicy_authority(
    values: Mapping[str, Mapping[str, object]],
    suite: Mapping[str, object] | None = None,
    profile: GenerationExecutionProfile | None = None,
) -> None:
    profile = profile_for_generation(G9) if profile is None else profile
    _validate_crosswalk_authority(values["trial_crosswalk"], profile)
    _validate_revocation_authority(
        values["generation_revocation_registry"],
        profile,
    )
    _validate_runtime_authority(values["runtime_closure"], suite)
    _validate_schema_family_authority(values["schema_family"], profile)
    validate_critical_mutation_catalog_authority(
        values["critical_mutation_catalog"],
        profile=profile,
    )


def validate_critical_mutation_catalog_authority(
    value: object,
    *,
    profile: GenerationExecutionProfile | None = None,
) -> None:
    """Validate the Catalog against Verifier B's frozen expected rows."""

    selected_profile = profile_for_generation(G9) if profile is None else profile
    expected_rows = _EXPECTED_MUTATION_ROWS
    if selected_profile.generation == G10:
        from calibration import global_m0_mutation_targets_v2

        expected_rows = (
            *_EXPECTED_MUTATION_ROWS,
            *tuple(
                (
                    row.mutation_id,
                    row.category,
                    row.target_role,
                    row.expected_rejection_code,
                )
                for row in global_m0_mutation_targets_v2.design_rows()
            ),
        )
    try:
        assurance_targets_v2.validate_critical_mutation_catalog_target(
            value,
            expected_rows=expected_rows,
            profile=selected_profile,
        )
    except assurance_targets_v2.AssuranceTargetError as error:
        _fail(str(error), code=error.code)


def _leaf(
    value: object,
    expected_run_id: str,
    *,
    profile: GenerationExecutionProfile | None = None,
) -> dict[str, object]:
    try:
        leaf = assurance_targets_v2.validate_trial_evidence_target(
            value,
            expected_run_id=expected_run_id,
            profile=profile,
        )
    except assurance_targets_v2.AssuranceTargetError as error:
        _fail(str(error), code=error.code)
    if leaf.get("leaf_kind") == "process_exit_fact":
        payload = leaf.get("payload")
        identity = leaf.get("identity")
        if (
            isinstance(payload, Mapping)
            and payload.get("failure") is None
            and isinstance(identity, Mapping)
        ):
            _exact_process_payload_b(payload, identity=identity)
    elif leaf.get("leaf_kind") == "safe_workspace_snapshot":
        payload = leaf.get("payload")
        identity = leaf.get("identity")
        if not isinstance(identity, Mapping):
            _fail("safe Snapshot leaf identity is unavailable")
        _exact_snapshot_shape_b(payload, identity=identity)
    return dict(leaf)


def _artifact_values(
    closure_values: Mapping[str, object],
    *,
    profile: GenerationExecutionProfile,
) -> tuple[
    dict[str, list[dict[str, object]]],
    dict[str, Mapping[str, object]],
    dict[str, Mapping[str, object]],
    dict[str, Mapping[str, object]],
    dict[str, Mapping[str, object]],
    dict[str, Mapping[str, object]],
    dict[str, Mapping[str, object]],
]:
    ordered_leaves: dict[
        str, list[tuple[str, dict[str, object]]]
    ] = {}
    candidates: dict[str, Mapping[str, object]] = {}
    run_indices: dict[str, Mapping[str, object]] = {}
    crosswalks: dict[str, Mapping[str, object]] = {}
    reservations: dict[str, Mapping[str, object]] = {}
    raw_case_facts: dict[str, Mapping[str, object]] = {}
    workspace_failures: dict[str, Mapping[str, object]] = {}
    for raw in closure_values.values():
        value = _mapping(raw, "Formal record")
        record_type = value.get("record_type")
        if record_type == "run_reservation":
            run_id = value.get("run_id")
            body = value.get("reservation")
            if (
                not isinstance(run_id, str)
                or not isinstance(body, Mapping)
                or run_id in reservations
            ):
                _fail("Run reservation binding is invalid or duplicate")
            reservations[run_id] = body
            continue
        if record_type == "run_index":
            run_id = value.get("run_id")
            if isinstance(run_id, str):
                run_indices[run_id] = value
            continue
        if (
            record_type == "run_artifact"
            and value.get("artifact_role") == "crosswalk_decision"
        ):
            run_id = value.get("run_id")
            payload = value.get("value")
            if (
                not isinstance(run_id, str)
                or not isinstance(payload, Mapping)
                or run_id in crosswalks
            ):
                _fail("Run CrosswalkDecision binding is invalid or duplicate")
            crosswalks[run_id] = payload
            continue
        if (
            record_type != "run_artifact"
            or value.get("artifact_role") != "run_artifact"
        ):
            continue
        run_id = value.get("run_id")
        if not isinstance(run_id, str):
            _fail("run Artifact is missing run_id")
        payload = value.get("value")
        if isinstance(payload, Mapping) and payload.get(
            "record_type"
        ) == "observational_leaf":
            artifact_id = value.get("artifact_id")
            if not isinstance(artifact_id, str) or not artifact_id:
                _fail("observational leaf Artifact ID is invalid")
            ordered_leaves.setdefault(run_id, []).append(
                (artifact_id, _leaf(payload, run_id, profile=profile))
            )
        elif isinstance(payload, Mapping) and payload.get(
            "record_type"
        ) == "evaluator_a_candidate":
            if run_id in candidates:
                _fail("Run contains duplicate Evaluator A candidate")
            candidates[run_id] = payload
        elif (
            isinstance(payload, Mapping)
            and value.get("artifact_id") == "raw-case-facts-v1"
            and payload.get("record_type") == "raw_case_facts"
        ):
            if run_id in raw_case_facts:
                _fail("Run contains duplicate raw Case facts")
            try:
                raw_case_facts[run_id] = (
                    raw_case_facts_b_v2.validate_raw_case_facts(payload)
                )
            except raw_case_facts_b_v2.RawCaseFactsVerificationError as error:
                _fail(f"held raw Case facts are invalid: {error}")
        elif (
            isinstance(payload, Mapping)
            and value.get("artifact_id") == "workspace-observation-failure"
            and payload.get("record_type") == "workspace_observation_failure"
        ):
            if run_id in workspace_failures:
                _fail("Run contains duplicate Workspace failure facts")
            workspace_failures[run_id] = payload
        else:
            _fail("Run Artifact is not one closed Stage-C evidence type")
    leaves = {
        run_id: [
            leaf
            for _, leaf in sorted(
                selected,
                key=lambda item: item[0],
            )
        ]
        for run_id, selected in ordered_leaves.items()
    }
    return (
        leaves,
        candidates,
        run_indices,
        crosswalks,
        reservations,
        raw_case_facts,
        workspace_failures,
    )


def _campaign_effective_runs(
    raw_campaign: object,
    reservations: Mapping[str, Mapping[str, object]],
    included_runs: set[str],
    excluded_runs: set[str],
    raw_replacements: object,
) -> dict[str, str]:
    campaign = _mapping(raw_campaign, "campaign requirements")
    slots = campaign.get("logical_slots")
    if not isinstance(slots, list):
        _fail("campaign logical_slots must be an array")
    if set(reservations) != included_runs | excluded_runs:
        _fail("Run reservations do not equal completed Runs")
    if not isinstance(raw_replacements, list):
        _fail("campaign replacements must be an array")
    maximum = campaign.get("max_replacements_per_generation")
    if type(maximum) is not int or maximum != 1:
        _fail("Campaign replacement capacity is invalid")
    if len(raw_replacements) > maximum:
        _fail("Campaign exceeds the one-replacement envelope")

    replacements: dict[str, str] = {}
    targets: set[str] = set()
    for index, raw_replacement in enumerate(raw_replacements):
        replacement = _mapping(
            raw_replacement,
            f"replacement[{index}]",
        )
        source = replacement.get("source_run_id")
        target = replacement.get("replacement_run_id")
        if (
            not isinstance(source, str)
            or not isinstance(target, str)
            or source in replacements
            or target in targets
        ):
            _fail("Campaign replacement relation is not unique")
        replacements[source] = target
        targets.add(target)
    if set(replacements) != excluded_runs or not targets <= included_runs:
        _fail("Every excluded Run requires one included replacement")

    effective_by_slot: dict[str, str] = {}

    def assign(slot: Mapping[str, object], run_id: str) -> None:
        slot_id = slot.get("slot_id")
        if not isinstance(slot_id, str) or slot_id in effective_by_slot:
            _fail("Logical slot does not have exactly one effective Run")
        effective_by_slot[slot_id] = run_id

    for run_id in sorted(included_runs - targets):
        assign(
            _primary_slot_for_reservation(
                campaign,
                reservations[run_id],
            ),
            run_id,
        )
    for source in sorted(replacements):
        target = replacements[source]
        source_slot = _primary_slot_for_reservation(
            campaign,
            reservations[source],
        )
        source_reservation = reservations[source]
        target_reservation = reservations[target]
        if (
            target_reservation.get("task_id")
            != source_reservation.get("task_id")
            or target_reservation.get("arm")
            != source_reservation.get("arm")
            or target_reservation.get("trial_descriptor_digest")
            != source_reservation.get("trial_descriptor_digest")
            or type(source_reservation.get("attempt")) is not int
            or type(target_reservation.get("attempt")) is not int
            or target_reservation["attempt"] <= source_reservation["attempt"]
        ):
            _fail("Replacement target does not inherit source slot")
        assign(source_slot, target)

    expected_slot_ids = {
        str(_mapping(slot, "logical slot").get("slot_id"))
        for slot in slots
    }
    try:
        assurance_targets_v2.validate_generation_closure_target(
            {
                "expected_slot_ids": sorted(expected_slot_ids),
                "effective_slot_ids": sorted(effective_by_slot),
                "included_run_count": len(included_runs),
            }
        )
    except assurance_targets_v2.AssuranceTargetError as error:
        _fail(str(error), code=error.code)
    if set(effective_by_slot.values()) != included_runs:
        _fail("Effective included Run set is not exact")
    return effective_by_slot


def _recompute_mutation_gate(
    definition: Mapping[str, object],
    mutation_input: Mapping[str, object],
    rejection_fact: Mapping[str, object],
    *,
    profile: GenerationExecutionProfile | None = None,
) -> _GateResult:
    mutation_id = ""
    vector_id = ""
    run_id = ""
    input_digest = ""
    rejection_digest = ""
    actual: bool | None = None
    status = "invalid"
    reasons: tuple[str, ...] = ("mutation_evidence_invalid",)
    try:
        selected_profile = (
            profile_for_generation(G9) if profile is None else profile
        )
        selected_definition = _mapping(
            definition,
            "Mutation definition",
        )
        definition_fields = (
            _MUTATION_ROW_FIELDS
            if selected_profile.generation == G9
            else _MUTATION_ROW_FIELDS | {"target_task_id"}
        )
        _exact(
            selected_definition,
            definition_fields,
            "Mutation definition",
        )
        definition_tuple = (
            selected_definition["mutation_id"],
            selected_definition["category"],
            selected_definition["target_role"],
            selected_definition["expected_rejection_code"],
        )
        expected_rows = _EXPECTED_MUTATION_ROWS
        if selected_profile.generation != G9:
            from calibration import global_m0_mutation_targets_v2

            expected_rows = (
                *_EXPECTED_MUTATION_ROWS,
                *tuple(
                    (
                        row.mutation_id,
                        row.category,
                        row.target_role,
                        row.expected_rejection_code,
                    )
                    for row in global_m0_mutation_targets_v2.design_rows()
                ),
            )
        if definition_tuple not in expected_rows:
            _fail("Mutation definition is not in the frozen catalog")
        mutation_id = str(selected_definition["mutation_id"])
        if selected_profile.generation != G9:
            descriptor = next(
                (
                    item
                    for item in generation_slot_descriptors(
                        selected_profile.generation
                    )
                    if item.get("slot_kind") == "mutation"
                    and item.get("mutation_id") == mutation_id
                ),
                None,
            )
            if (
                descriptor is None
                or selected_definition.get("target_task_id")
                != descriptor["task_id"]
            ):
                _fail("Mutation definition target task binding drifted")

        raw_input = _mapping(mutation_input, "Mutation input leaf")
        raw_rejection = _mapping(
            rejection_fact,
            "Mutation rejection leaf",
        )
        input_identity = _mapping(
            raw_input.get("identity"),
            "Mutation input identity",
        )
        raw_run_id = input_identity.get("run_id")
        if not isinstance(raw_run_id, str) or not raw_run_id:
            _fail("Mutation input Run identity is invalid")
        run_id = raw_run_id
        selected_input = _leaf(raw_input, run_id, profile=profile)
        selected_rejection = _leaf(raw_rejection, run_id, profile=profile)
        if (
            selected_input["leaf_kind"] != "mutation_input"
            or selected_rejection["leaf_kind"]
            != "verifier_execution_fact"
        ):
            _fail("Mutation evidence leaf kinds are invalid")
        input_digest = str(selected_input["leaf_digest"])
        rejection_digest = str(selected_rejection["leaf_digest"])
        input_payload = _mapping(
            selected_input["payload"],
            "Mutation input payload",
        )
        fact_payload = _mapping(
            selected_rejection["payload"],
            "Mutation rejection payload",
        )
        from verifier import campaign_contracts_b

        input_payload = campaign_contracts_b.validate_mutation_leaf_payload(
            "mutation_input",
            input_payload,
            expected_generation=selected_profile.generation,
        )
        fact_payload = campaign_contracts_b.validate_mutation_leaf_payload(
            "verifier_execution_fact",
            fact_payload,
        )
        vector_id = str(input_payload["vector_id"])
        if vector_id not in _expected_mutation_vector_ids_for_profile(
            mutation_id,
            profile=selected_profile,
        ):
            _fail("Mutation vector is not in the frozen ordered set")
        if (
            input_payload["mutation_id"] != mutation_id
            or input_payload["category"]
            != selected_definition["category"]
            or input_payload["target_role"]
            != selected_definition["target_role"]
            or fact_payload["mutation_id"] != mutation_id
            or fact_payload["vector_id"] != vector_id
            or fact_payload["mutation_input_digest"]
            != digest_value(input_payload)
            or (
                selected_profile.generation != G9
                and input_payload.get("target_task_id")
                != selected_definition.get("target_task_id")
            )
        ):
            _fail("Mutation evidence does not bind its definition")
        observed = campaign_contracts_b.reobserve_mutation_input(
            input_payload,
            expected_generation=selected_profile.generation,
        )
        if (
            input_payload["baseline_target_digest"]
            != observed.baseline_target_digest
            or input_payload["mutated_target_digest"]
            != observed.mutated_target_digest
            or input_payload["sut_implementation_digest"]
            != observed.sut_implementation_digest
            or fact_payload["actual_rejection_code"]
            != observed.actual_rejection_code
            or fact_payload["observer_implementation_digest"]
            != observed.observer_implementation_digest
            or fact_payload["observer_result_digest"]
            != observed.object_digest
        ):
            _fail("Mutation evidence does not match B re-observation")
        actual = (
            fact_payload["actual_rejection_code"]
            == selected_definition["expected_rejection_code"]
        )
        if actual:
            status = "pass"
            reasons = ()
        else:
            status = "fail"
            reasons = ("mutation_rejection_mismatch",)
        assurance_targets_v2.validate_live_mutation_target(
            {
                "expected_rejection_code": selected_definition[
                    "expected_rejection_code"
                ],
                "actual_rejection_code": fact_payload[
                    "actual_rejection_code"
                ],
                "claimed_status": status,
            }
        )
    except (
        assurance_targets_v2.AssuranceTargetError,
        VerifierContractError,
        TypeError,
        ValueError,
    ):
        actual = None
        status = "invalid"
        reasons = ("mutation_evidence_invalid",)

    mutation_expression = {
        "predicate_id": "mutation_rejection_matches"
    }
    mutation_expression_digest = digest_value(mutation_expression)
    try:
        assurance_targets_v2.validate_attestation_target(
            {
                "target_kind": "gate_recomputation",
                "actual_boolean": actual,
                "status": status,
            }
        )
    except assurance_targets_v2.AssuranceTargetError as error:
        _fail(str(error), code=error.code)
    payload = {
        "actual_boolean": actual,
        "gate_id": (
            f"mutation-integrity:{mutation_id}:{vector_id}"
            if mutation_id and vector_id
            else "mutation-integrity:invalid"
        ),
        "ordered_leaf_digests": [
            digest
            for digest in (input_digest, rejection_digest)
            if digest
        ],
        "predicate_id": "mutation_rejection_matches",
        "predicate_expression": mutation_expression,
        "predicate_expression_digest": mutation_expression_digest,
        "reason_codes": list(reasons),
        "run_id": run_id,
        "status": status,
    }
    return _GateResult(
        gate_id=str(payload["gate_id"]),
        claim_type="instrument_integrity",
        run_id=run_id,
        predicate_id="mutation_rejection_matches",
        predicate_expression=mutation_expression,
        predicate_expression_digest=mutation_expression_digest,
        actual_boolean=actual,
        status=status,
        reason_codes=reasons,
        ordered_leaf_digests=tuple(
            payload["ordered_leaf_digests"]  # type: ignore[arg-type]
        ),
        object_digest=digest_value(payload),
    )


def _mutation_gate_status(
    *,
    slots_by_id: Mapping[str, Mapping[str, object]],
    effective_by_slot: Mapping[str, str],
    leaves_by_run: Mapping[str, Sequence[Mapping[str, object]]],
    profile: GenerationExecutionProfile,
) -> tuple[str, tuple[str, ...]]:
    catalog_by_id = {
        mutation_id: (category, target_role, rejection_code)
        for (
            mutation_id,
            category,
            target_role,
            rejection_code,
        ) in _EXPECTED_MUTATION_ROWS
    }
    if profile.generation != G9:
        from calibration import global_m0_mutation_targets_v2

        catalog_by_id.update(
            {
                row.mutation_id: (
                    row.category,
                    row.target_role,
                    row.expected_rejection_code,
                )
                for row in global_m0_mutation_targets_v2.design_rows()
            }
        )
    mutation_slots = [
        (slot_id, slot)
        for slot_id, slot in slots_by_id.items()
        if slot.get("cohort") == "critical_mutation"
    ]
    if len(mutation_slots) != len(catalog_by_id):
        return "inconclusive", ("mutation_results_missing",)

    seen: set[str] = set()
    for slot_id, slot in mutation_slots:
        prefix = "mutation-"
        if not slot_id.startswith(prefix):
            return "invalid", ("mutation_slot_invalid",)
        mutation_id = slot_id[len(prefix) :]
        expected = catalog_by_id.get(mutation_id)
        run_id = effective_by_slot.get(slot_id)
        if expected is None or run_id is None:
            return "invalid", ("mutation_slot_invalid",)
        leaves = leaves_by_run.get(run_id, ())
        category, target_role, rejection_code = expected
        vector_ids = _expected_mutation_vector_ids_for_profile(
            mutation_id,
            profile=profile,
        )
        target_task_by_mutation = {
            str(item["mutation_id"]): str(item["task_id"])
            for item in generation_slot_descriptors(profile.generation)
            if item.get("slot_kind") == "mutation"
        }
        if len(leaves) != len(vector_ids) * 2:
            return "inconclusive", ("mutation_vector_set_incomplete",)
        definition = {
            "mutation_id": mutation_id,
            "category": category,
            "target_role": target_role,
            "expected_rejection_code": rejection_code,
        }
        if profile.generation != G9:
            target_task_id = target_task_by_mutation.get(mutation_id)
            if target_task_id is None:
                return "invalid", ("mutation_target_task_missing",)
            definition["target_task_id"] = target_task_id
        for index, expected_vector_id in enumerate(vector_ids):
            mutation_input = leaves[index * 2]
            rejection_fact = leaves[index * 2 + 1]
            if (
                mutation_input.get("leaf_kind") != "mutation_input"
                or rejection_fact.get("leaf_kind")
                != "verifier_execution_fact"
            ):
                return "invalid", ("mutation_vector_order_drift",)
            input_payload = mutation_input.get("payload")
            fact_payload = rejection_fact.get("payload")
            if (
                not isinstance(input_payload, Mapping)
                or not isinstance(fact_payload, Mapping)
                or input_payload.get("vector_id") != expected_vector_id
                or fact_payload.get("vector_id") != expected_vector_id
            ):
                return "invalid", ("mutation_vector_order_drift",)
            result = _recompute_mutation_gate(
                definition,
                mutation_input,
                rejection_fact,
                profile=profile,
            )
            if result.status != "pass":
                return result.status, result.reason_codes
        seen.add(mutation_id)
    if seen != set(catalog_by_id):
        return "inconclusive", ("mutation_results_missing",)
    return "pass", ()


def _negative_process_provenance(
    leaf: Mapping[str, object],
) -> tuple[str, str]:
    payload = _mapping(
        leaf.get("payload"),
        "negative process_exit_fact payload",
    )
    _exact(
        payload,
        _NEGATIVE_PROCESS_FIELDS,
        "negative process_exit_fact payload",
    )
    identity = _mapping(
        payload["identity"],
        "negative process identity",
    )
    leaf_identity = _mapping(
        leaf.get("identity"),
        "negative process leaf identity",
    )
    _exact(identity, _IDENTITY_FIELDS, "negative process identity")
    if identity != leaf_identity:
        _fail("Negative process identity does not bind its leaf")

    failure = _mapping(payload["failure"], "negative process failure")
    _exact(
        failure,
        _NEGATIVE_FAILURE_FIELDS,
        "negative process failure",
    )
    origin = failure["origin"]
    reason_code = failure["reason_code"]
    if (
        origin not in {"candidate", "kernel", "launcher", "runner"}
        or not isinstance(reason_code, str)
        or not reason_code
        or reason_code.strip() != reason_code
    ):
        _fail("Negative process failure provenance is invalid")
    _require_digest(
        failure["detail_digest"],
        "negative process failure detail_digest",
    )

    namespace_id = payload["namespace_id"]
    residual = payload["residual_processes"]
    if (
        not isinstance(namespace_id, str)
        or not namespace_id
        or payload["observation_source"]
        not in {"issued_execution", "session_lifecycle"}
        or isinstance(residual, bool)
        or not isinstance(residual, int)
        or residual < 0
        or not isinstance(payload["resource_readback"], Mapping)
    ):
        _fail("Negative process observation is invalid")

    transport_digest = payload["transport_fact_digest"]
    if transport_digest is not None:
        _require_digest(
            transport_digest,
            "negative process transport_fact_digest",
        )
    transport_required = (
        identity.get("channel_mode") == "broker"
        or (
            origin == "runner"
            and reason_code
            in {"rpc_transport_failed", "broker_transport_failed"}
        )
    )
    if transport_required != (transport_digest is not None):
        _fail("Negative process transport provenance conflicts")

    close = _mapping(payload["session_close"], "Session close Fact")
    _exact(close, _SESSION_CLOSE_FIELDS, "Session close Fact")
    close_identity = _mapping(
        close["case_identity"],
        "Session close identity",
    )
    _exact(
        close_identity,
        _IDENTITY_FIELDS,
        "Session close identity",
    )
    unsigned_close = {
        field: close[field] for field in _SESSION_CLOSE_UNSIGNED_FIELDS
    }
    boolean_fields = (
        "cleanup_completed",
        "closed_clean",
        "launcher_stderr_join_completed",
        "launcher_stdout_join_completed",
        "launcher_wait_completed",
        "snapshot_done",
        "stderr_join_completed",
        "stdout_join_completed",
    )
    if (
        close_identity != identity
        or close["namespace_id"] != namespace_id
        or digest_value(unsigned_close) != close["object_digest"]
        or any(type(close[field]) is not bool for field in boolean_fields)
        or close["cleanup_completed"] is not True
        or close["launcher_wait_completed"] is not True
        or close["launcher_stderr_join_completed"] is not True
        or close["launcher_stdout_join_completed"] is not True
        or close["stderr_join_completed"] is not True
        or close["stdout_join_completed"] is not True
        or (
            close["launcher_returncode"] is not None
            and type(close["launcher_returncode"]) is not int
        )
        or (
            close["body_exception"] is not None
            and (
                not isinstance(close["body_exception"], str)
                or not close["body_exception"]
            )
        )
        or not isinstance(close["details"], list)
        or any(not isinstance(item, str) for item in close["details"])
        or isinstance(close["snapshot_done_bytes_sent"], bool)
        or not isinstance(close["snapshot_done_bytes_sent"], int)
        or close["snapshot_done_bytes_sent"] < 0
    ):
        _fail("Negative process Session close Fact conflicts")
    _require_digest(
        close["materialized_input_digest"],
        "Session close materialized_input_digest",
    )
    if residual != 0:
        _fail("Independent replacement provenance has residual processes")
    return str(origin), str(reason_code)


def _crosswalk_replacement_status(
    *,
    excluded_runs: set[str],
    leaves_by_run: Mapping[str, Sequence[Mapping[str, object]]],
    crosswalks: Mapping[str, Mapping[str, object]],
    raw_crosswalk: object,
) -> tuple[str, tuple[str, ...]]:
    if not excluded_runs:
        return "pass", ()
    crosswalk = _mapping(raw_crosswalk, "Trial Crosswalk Authority")
    raw_rows = crosswalk.get("provenance_rows")
    if not isinstance(raw_rows, list):
        return "invalid", ("crosswalk_provenance_rows_invalid",)
    for run_id in sorted(excluded_runs):
        leaves = leaves_by_run.get(run_id, ())
        if any(
            leaf.get("leaf_kind")
            in {"oracle_literal", "mutation_input", "safe_workspace_snapshot"}
            for leaf in leaves
        ):
            _fail("Excluded source contains synthetic business evidence")
        process_facts = [
            leaf
            for leaf in leaves
            if leaf.get("leaf_kind") == "process_exit_fact"
        ]
        if len(process_facts) != 1 or len(leaves) != 1:
            return "inconclusive", ("independent_infra_provenance_missing",)
        try:
            origin, reason_code = _negative_process_provenance(
                process_facts[0]
            )
        except VerifierContractError:
            return "invalid", ("independent_infra_provenance_invalid",)
        matching: list[Mapping[str, object]] = []
        for raw_row in raw_rows:
            row = _mapping(raw_row, "v2 Crosswalk provenance row")
            provenance = _mapping(
                row.get("match"),
                "v2 Crosswalk match",
            )
            if (
                provenance.get("origin") == origin
                and isinstance(provenance.get("reason_codes"), list)
                and reason_code in provenance["reason_codes"]
            ):
                matching.append(row)
        if len(matching) != 1:
            return "invalid", ("failure_provenance_not_unique",)
        decision = _mapping(
            matching[0].get("decision"),
            "v2 Crosswalk matched decision",
        )
        if decision.get("replacement_allowed") is not True:
            return "fail", ("candidate_failure_laundering",)
        if dict(decision) != dict(crosswalks[run_id]):
            return "fail", ("crosswalk_decision_drift",)
    return "pass", ()


def _included_candidate_negative_crosswalk_status(
    *,
    observed_outcomes: Mapping[str, object],
    effective_by_slot: Mapping[str, str],
    leaves_by_run: Mapping[str, Sequence[Mapping[str, object]]],
    raw_case_facts_by_run: Mapping[str, Mapping[str, object]],
    crosswalks: Mapping[str, Mapping[str, object]],
    raw_crosswalk: object,
) -> tuple[str, tuple[str, ...]]:
    """Recompute included Candidate-negative decisions from raw provenance."""

    crosswalk = _mapping(raw_crosswalk, "Trial Crosswalk Authority")
    raw_rows = crosswalk.get("provenance_rows")
    if not isinstance(raw_rows, list):
        return "invalid", ("crosswalk_provenance_rows_invalid",)
    negative_names = {
        "capture_failure",
        "channel_capture_failure",
        "candidate_execution_failure",
    }
    for slot_id, raw_outcome in observed_outcomes.items():
        outcome_name = getattr(raw_outcome, "outcome_name", None)
        if outcome_name not in negative_names:
            continue
        run_id = effective_by_slot.get(slot_id)
        if run_id is None:
            return "invalid", ("candidate_negative_run_missing",)
        if outcome_name == "candidate_execution_failure":
            process = [
                leaf
                for leaf in leaves_by_run.get(run_id, ())
                if leaf.get("leaf_kind") == "process_exit_fact"
            ]
            if len(process) != 1:
                return "invalid", ("candidate_failure_provenance_missing",)
            try:
                origin, reason_code = _negative_process_provenance(process[0])
            except VerifierContractError:
                return "invalid", ("candidate_failure_provenance_invalid",)
            if origin != "candidate":
                return "fail", ("candidate_failure_laundering",)
        else:
            raw_fact = raw_case_facts_by_run.get(run_id)
            if raw_fact is None:
                return "invalid", ("capture_failure_raw_fact_missing",)
            origin = "candidate"
            reason_code = raw_fact.get("failure_reason_code")
            if not isinstance(reason_code, str):
                return "invalid", ("capture_failure_reason_missing",)
        matching: list[Mapping[str, object]] = []
        for raw_row in raw_rows:
            row = _mapping(raw_row, "v2 Crosswalk provenance row")
            match = _mapping(row.get("match"), "v2 Crosswalk match")
            if (
                match.get("origin") == origin
                and isinstance(match.get("reason_codes"), list)
                and reason_code in match["reason_codes"]
            ):
                matching.append(row)
        if len(matching) != 1:
            return "invalid", ("candidate_failure_provenance_not_unique",)
        decision = _mapping(
            matching[0].get("decision"),
            "v2 Candidate-negative decision",
        )
        if (
            decision.get("outcome_inclusion") != "primary"
            or decision.get("episode_judgment") != "fail"
            or decision.get("replacement_allowed") is not False
        ):
            return "fail", ("candidate_failure_laundering",)
        if dict(decision) != dict(crosswalks.get(run_id, {})):
            return "fail", ("crosswalk_decision_drift",)
    return "pass", ()


def _selector_match(
    leaf: Mapping[str, object],
    selector: Mapping[str, object],
) -> bool:
    return all(leaf.get(field) == selector[field] for field in _SELECTOR_FIELDS)


def _merge_context(
    destination: dict[str, object],
    source: Mapping[str, object],
    label: str,
) -> None:
    for key, value in source.items():
        if key not in destination:
            destination[key] = value
        elif isinstance(destination[key], Mapping) and isinstance(value, Mapping):
            child = dict(destination[key])  # type: ignore[arg-type]
            _merge_context(child, value, f"{label}.{key}")
            destination[key] = child
        elif canonical_bytes(destination[key]) != canonical_bytes(value):
            _fail(f"Predicate context conflicts at {label}.{key}")


def _context(leaves: Sequence[Mapping[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for leaf in leaves:
        payload = leaf["payload"]
        if not isinstance(payload, Mapping):
            continue
        fragment = payload.get("predicate_context")
        if fragment is not None:
            _merge_context(
                result,
                _mapping(fragment, "predicate_context"),
                str(leaf["role"]),
            )
    return result


def _trajectory_context(
    leaves: Sequence[Mapping[str, object]],
) -> dict[str, object]:
    roles = tuple(str(leaf["role"]) for leaf in leaves)
    if not leaves:
        _fail("trajectory raw-leaf set is empty")
    identities = tuple(
        _mapping(leaf["identity"], "trajectory identity")
        for leaf in leaves
    )
    channel_modes = {
        identity.get("channel_mode") for identity in identities
    }
    run_ids = {identity.get("run_id") for identity in identities}
    if (
        len(channel_modes) != 1
        or next(iter(channel_modes)) not in {"rpc", "broker"}
        or len(run_ids) != 1
        or not isinstance(next(iter(run_ids)), str)
    ):
        _fail("trajectory raw-leaf identity is inconsistent")
    channel_mode = next(iter(channel_modes))
    expected = (
        (
            "process-exit-fact",
            "materialized-episode-input",
            "workspace-snapshot",
            "bounded-broker-sequence-fact",
        )
        if "bounded-broker-sequence-fact" in roles
        else (
            "process-exit-fact",
            "materialized-episode-input",
            "workspace-snapshot",
            *(("broker-transport-fact",) if channel_mode == "broker" else ()),
        )
    )
    if roles != expected:
        _fail("trajectory raw-leaf set is not channel-complete")
    identity = identities[0]
    trace_id = f"trajectory-{identity['run_id']}"
    return {
        "steps": [
            {
                "step_id": f"trajectory-step-{index:02d}",
                "trace_id": trace_id,
                "span_id": f"trajectory-span-{index:02d}",
                "parent_span_id": None,
                "actor_id": "host-observer",
                "actor_role": "runner",
                "step_role": "observe",
                "tool_or_component_ref": role,
                "execution_status": "completed",
                "state_effect": "read_only",
                "actor_local_sequence": index,
            }
            for index, role in enumerate(roles, start=1)
        ],
        "links": [],
    }


def _gate_result(
    gate: Mapping[str, object],
    run_id: str,
    leaves: Sequence[Mapping[str, object]],
    authority_digests: Mapping[str, str],
    evaluator_a_digest: str,
    verifier_digest: str,
) -> _GateResult:
    selected: list[Mapping[str, object]] = []
    selection_reason: str | None = None
    for raw_selector in gate["ordered_leaf_selectors"]:  # type: ignore[union-attr]
        selector = _mapping(raw_selector, "ordered leaf selector")
        matching = [leaf for leaf in leaves if _selector_match(leaf, selector)]
        if not matching:
            selection_reason = "required_evidence_unavailable"
            continue
        if len(matching) != 1:
            selection_reason = "required_evidence_ambiguous"
            continue
        selected.append(matching[0])
    if selection_reason is None and any(
        leaf["leaf_kind"] == "verifier_execution_fact"
        for leaf in selected
    ):
        _fail("Verifier execution facts cannot feed a business Gate")
    ordered_digests = [str(leaf["leaf_digest"]) for leaf in selected]
    predicate_expression = _mapping(
        gate["predicate_expression"],
        "Gate predicate expression",
    )
    normalized_expression = json.loads(
        canonical_bytes(predicate_expression)
    )
    expression_digest = digest_value(normalized_expression)
    actual: bool | None
    if selection_reason is not None:
        actual = None
        status = "invalid"
        reasons = (selection_reason,)
    else:
        try:
            actual = predicates_v2.evaluate_predicate(
                gate["predicate_expression"],
                (
                    _trajectory_context(selected)
                    if str(gate["gate_id"])
                    in {
                        "rpc-trajectory-evidence-present",
                        "broker-trajectory-evidence-present",
                        "bounded-broker-trajectory-evidence-present",
                    }
                    else _context(selected)
                ),
            )
        except (
            PredicateError,
            CanonicalContractError,
            TypeError,
            ValueError,
        ):
            actual = None
        expected = gate["expected_boolean"]
        if actual is None:
            status = "invalid"
            reasons = ("predicate_evaluation_invalid",)
        elif actual is expected:
            status = "pass"
            reasons = ()
        else:
            status = "fail"
            reasons = ("predicate_mismatch",)
    payload = {
        "actual_boolean": actual,
        "authority_input_digests": {
            role: authority_digests[role]
            for role in sorted(authority_digests)
        },
        "evaluator_a_implementation_digest": evaluator_a_digest,
        "gate_id": gate["gate_id"],
        "ordered_leaf_digests": ordered_digests,
        "predicate_id": gate["predicate_id"],
        "predicate_expression": normalized_expression,
        "predicate_expression_digest": expression_digest,
        "reason_codes": list(reasons),
        "run_id": run_id,
        "status": status,
        "verifier_b_implementation_digest": verifier_digest,
    }
    return _GateResult(
        gate_id=str(gate["gate_id"]),
        claim_type=str(gate["claim_type"]),
        run_id=run_id,
        predicate_id=str(gate["predicate_id"]),
        predicate_expression=normalized_expression,
        predicate_expression_digest=expression_digest,
        actual_boolean=actual,
        status=status,
        reason_codes=reasons,
        ordered_leaf_digests=tuple(ordered_digests),
        object_digest=digest_value(payload),
    )


def _broker_wire_digest(value: object) -> str:
    encoded = json.dumps(
        value,
        allow_nan=False,
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def _validate_persisted_bounded_broker_sequence(
    run_id: str,
    leaves: Sequence[Mapping[str, object]],
) -> None:
    """Close one bounded sequence against the same-Run process fact."""

    sequences = [
        leaf
        for leaf in leaves
        if leaf.get("role") == "bounded-broker-sequence-fact"
        or leaf.get("media_type") == _BOUNDED_BROKER_SEQUENCE_MEDIA
    ]
    processes = [
        leaf for leaf in leaves if leaf.get("role") == "process-exit-fact"
    ]
    if len(sequences) != 1 or len(processes) != 1:
        _fail(
            "Persisted bounded Broker closure requires one Sequence "
            "and one process Fact"
        )
    sequence_leaf = sequences[0]
    process_leaf = processes[0]
    if (
        sequence_leaf.get("leaf_kind") != "host_captured_bytes"
        or sequence_leaf.get("role") != "bounded-broker-sequence-fact"
        or sequence_leaf.get("media_type")
        != _BOUNDED_BROKER_SEQUENCE_MEDIA
        or process_leaf.get("leaf_kind") != "process_exit_fact"
        or process_leaf.get("media_type")
        != "application/vnd.ghb.process-exit+json"
    ):
        _fail("Persisted bounded Broker leaves are not exact")
    identity = _mapping(
        sequence_leaf.get("identity"),
        "bounded Broker Sequence identity",
    )
    process_identity = _mapping(
        process_leaf.get("identity"),
        "bounded Broker process identity",
    )
    if (
        identity != process_identity
        or identity.get("run_id") != run_id
        or identity.get("generation") != G10
        or identity.get("channel_mode") != "broker"
    ):
        _fail("Persisted bounded Broker same-Run binding is invalid")
    sequence_payload = _mapping(
        sequence_leaf.get("payload"),
        "bounded Broker Sequence payload",
    )
    if sequence_payload.get("identity") != identity:
        _fail("Persisted bounded Broker payload identity is invalid")
    from verifier import campaign_contracts_b

    try:
        observation = (
            campaign_contracts_b.reconstruct_bounded_broker_sequence_journal(
                sequence_payload,
                _mapping(
                    process_leaf.get("payload"),
                    "bounded Broker process payload",
                ),
            )
        )
    except campaign_contracts_b.CampaignVerifierError as error:
        _fail(str(error))
    if not observation.process_clean:
        _fail("Persisted bounded Broker process closure is dirty")


def _validate_persisted_broker_closure(
    run_id: str,
    leaves: Sequence[Mapping[str, object]],
) -> None:
    """Independently close every persisted Broker Transport/Event set."""

    bounded = [
        leaf
        for leaf in leaves
        if leaf.get("role") == "bounded-broker-sequence-fact"
        or leaf.get("media_type") == _BOUNDED_BROKER_SEQUENCE_MEDIA
    ]
    if bounded:
        if any(
            leaf.get("role") == "broker-transport-fact"
            or leaf.get("media_type") == _BROKER_TRANSPORT_MEDIA
            or (
                isinstance(leaf.get("role"), str)
                and _BROKER_EVENT_ROLE.fullmatch(str(leaf["role"]))
                is not None
            )
            or leaf.get("media_type") == _BROKER_EVENT_MEDIA
            for leaf in leaves
        ):
            _fail("one-shot and bounded Broker evidence cannot be mixed")
        _validate_persisted_bounded_broker_sequence(run_id, leaves)
        return

    transports = [
        leaf
        for leaf in leaves
        if leaf.get("role") == "broker-transport-fact"
        or leaf.get("media_type") == _BROKER_TRANSPORT_MEDIA
    ]
    events = [
        leaf
        for leaf in leaves
        if (
            isinstance(leaf.get("role"), str)
            and _BROKER_EVENT_ROLE.fullmatch(str(leaf["role"])) is not None
        )
        or leaf.get("media_type") == _BROKER_EVENT_MEDIA
    ]
    if not transports and not events:
        return
    if len(transports) != 1:
        _fail("Persisted Broker closure requires one Transport Fact")
    transport_leaf = transports[0]
    if (
        transport_leaf.get("leaf_kind") != "host_captured_bytes"
        or transport_leaf.get("role") != "broker-transport-fact"
        or transport_leaf.get("media_type") != _BROKER_TRANSPORT_MEDIA
    ):
        _fail("Persisted Broker Transport leaf is not exact")
    identity = _mapping(
        transport_leaf.get("identity"),
        "persisted Broker identity",
    )
    if (
        identity.get("run_id") != run_id
        or identity.get("channel_mode") != "broker"
    ):
        _fail("Persisted Broker Transport identity is invalid")
    transport = _mapping(
        transport_leaf.get("payload"),
        "persisted Broker Transport payload",
    )
    transport_fields = frozenset(
        {
            "broker_event_digests",
            "failure_origin",
            "frame_write_binding_digest",
            "frame_write_invocation_nonce",
            "frame_write_provenance_digest",
            "host_selected_mode",
            "identity",
            "intended_response_frame_digest",
            "intended_response_frame_size",
            "object_digest",
            "reason_code",
            "request_bytes_digest",
            "request_bytes_size",
            "request_state",
            "response_bytes_written",
            "response_state",
        }
    )
    _exact(transport, transport_fields, "persisted Broker Transport")
    if (
        transport["identity"] != identity
        or transport["host_selected_mode"] != "broker"
        or not isinstance(transport["broker_event_digests"], list)
    ):
        _fail("Persisted Broker Transport binding is invalid")
    unsigned_transport = {
        field: transport[field]
        for field in transport_fields
        if field != "object_digest"
    }
    if (
        not isinstance(transport["object_digest"], str)
        or _broker_wire_digest(unsigned_transport)
        != transport["object_digest"]
    ):
        _fail("Persisted Broker Transport digest does not verify")

    event_values: list[Mapping[str, object]] = []
    event_fields = frozenset(
        {
            "disposition",
            "event_id",
            "policy_digest",
            "request_digest",
            "request_kind",
            "result_digest",
        }
    )
    for ordinal, leaf in enumerate(events, start=1):
        role_match = (
            _BROKER_EVENT_ROLE.fullmatch(str(leaf.get("role", "")))
        )
        if (
            leaf.get("leaf_kind") != "host_captured_bytes"
            or leaf.get("media_type") != _BROKER_EVENT_MEDIA
            or role_match is None
            or int(role_match.group(1)) != ordinal
            or leaf.get("identity") != identity
        ):
            _fail("Persisted Broker Event leaf is not exact or ordered")
        payload = _mapping(
            leaf.get("payload"),
            f"persisted Broker Event[{ordinal}] payload",
        )
        _exact(
            payload,
            frozenset({"event", "identity"}),
            f"persisted Broker Event[{ordinal}] payload",
        )
        event = _mapping(
            payload["event"],
            f"persisted Broker Event[{ordinal}]",
        )
        _exact(
            event,
            event_fields,
            f"persisted Broker Event[{ordinal}]",
        )
        disposition = event["disposition"]
        result_digest = event["result_digest"]
        if (
            payload["identity"] != identity
            or disposition != role_match.group(2)
            or not isinstance(event["event_id"], str)
            or re.fullmatch(r"broker-[0-9]{8}", event["event_id"]) is None
            or not isinstance(event["request_kind"], str)
            or not event["request_kind"]
            or not isinstance(event["policy_digest"], str)
            or _DIGEST.fullmatch(event["policy_digest"]) is None
            or not isinstance(event["request_digest"], str)
            or _DIGEST.fullmatch(event["request_digest"]) is None
            or (
                result_digest is not None
                and (
                    not isinstance(result_digest, str)
                    or _DIGEST.fullmatch(result_digest) is None
                )
            )
            or ((disposition == "completed") != (result_digest is not None))
        ):
            _fail("Persisted Broker Event fields are invalid")
        event_values.append(event)

    actual_digests = tuple(
        _broker_wire_digest(event) for event in event_values
    )
    expected_digests = tuple(transport["broker_event_digests"])
    if (
        actual_digests != expected_digests
        or len(set(actual_digests)) != len(actual_digests)
    ):
        _fail("Persisted Broker Events do not close over Transport order")
    request_state = transport["request_state"]
    dispositions = tuple(event["disposition"] for event in event_values)
    if request_state == "no_request_eof":
        if event_values:
            _fail("Persisted zero-call Broker closure contains Events")
        return
    if request_state != "decoded" or dispositions not in {
        ("denied",),
        ("allowed", "completed"),
        ("allowed", "failed"),
    }:
        _fail("Persisted Broker Event lifecycle is invalid")
    if len(event_values) == 2:
        first, second = event_values
        for field in (
            "event_id",
            "policy_digest",
            "request_digest",
            "request_kind",
        ):
            if first[field] != second[field]:
                _fail("Persisted Broker Event lifecycle identity drifted")


PredicateError = predicates_v2.PredicateContractError


def validate_global_m0_review_binding(
    record: Mapping[str, object],
    handoff: object,
) -> ReviewBindingResultB:
    """Independently bind g10 review fields to exact archive bytes."""

    handoff_status = stage_c_handoff_b_v2._held_handoff_b_status(
        handoff
    )
    if handoff_status is not None:
        return ReviewBindingResultB(False, (handoff_status,))
    if not isinstance(record, Mapping):
        return ReviewBindingResultB(False, ("record_not_object",))
    if any(not isinstance(key, str) for key in record):
        return ReviewBindingResultB(False, ("record_key_not_string",))
    reasons: list[str] = []
    supplied = set(record)
    for field in sorted(_I2_G10_FIELDS - supplied):
        reasons.append(f"missing_field:{field}")
    for field in sorted(supplied - _I2_G10_FIELDS):
        reasons.append(f"unknown_field:{field}")
    for field in _REVIEWED_HANDOFF_FIELDS:
        if field not in record:
            continue
        value = record[field]
        if not isinstance(value, str) or _DIGEST.fullmatch(value) is None:
            reasons.append(f"invalid_digest:{field}")
        elif value != handoff.review_digests[field]:  # type: ignore[union-attr]
            reasons.append(f"{field}_mismatch")
    if "record_digest" in record:
        selected_digest = record["record_digest"]
        if (
            not isinstance(selected_digest, str)
            or _DIGEST.fullmatch(selected_digest) is None
        ):
            reasons.append("invalid_digest:record_digest")
        body = {
            key: value
            for key, value in record.items()
            if key != "record_digest"
        }
        try:
            expected_digest = digest_value(body)
        except CanonicalContractError:
            reasons.append("record_not_canonical_json")
        else:
            if selected_digest != expected_digest:
                reasons.append("record_digest_mismatch")
    unique = tuple(dict.fromkeys(reasons))
    return ReviewBindingResultB(not unique, unique)


def _i2(
    record: FrozenI2ReviewRecord | None,
    suite: Mapping[str, object],
    suite_digest: str,
) -> tuple[str, str]:
    if record is None:
        return digest_value(None), "inconclusive"
    if not isinstance(record, FrozenI2ReviewRecord):
        _fail("i2_review_record must be FrozenI2ReviewRecord or None")
    if not isinstance(record.canonical_bytes, bytes):
        _fail("I2 Review Record canonical_bytes must be bytes")
    value = _strict_json(record.canonical_bytes, "I2 Review Record")
    generation = suite.get("generation")
    _exact(
        value,
        _I2_G10_FIELDS if generation == G10 else _I2_FIELDS,
        "I2 Review Record",
    )
    if generation == G10:
        _fail(
            "g10 I2 Review Record requires exact Stage C handoff binding",
            code="global_m0_review_incomplete",
        )
    body = {key: item for key, item in value.items() if key != "record_digest"}
    actual_digest = digest_value(body)
    if (
        _require_digest(record.digest, "I2 Review Record digest")
        != actual_digest
        or value["record_digest"] != actual_digest
    ):
        _fail("I2 Review Record digest mismatch")
    authority = _mapping(suite["authority_digests"], "Suite authority_digests")
    if (
        value["record_type"] != "calibration_i2_review"
        or value["suite_generation"] != suite["generation"]
        or value["suite_manifest_digest"] != suite_digest
        or value["base_sha"] != suite["benchmark_base_commit"]
        or value["head_sha"] != suite["benchmark_head_commit"]
        or value["signature_mode"] != "local-unsigned"
        or value["verdict"] != "pass"
        or value["unresolved_findings"] != []
        or not isinstance(value["reviewer_identity"], str)
        or not value["reviewer_identity"]
        or value["reviewer_identity"].strip()
        != value["reviewer_identity"]
        or not isinstance(value["review_method"], str)
        or not value["review_method"]
        or value["review_method"].strip() != value["review_method"]
        or not isinstance(value["reviewed_at"], str)
        or _TIMESTAMP.fullmatch(value["reviewed_at"]) is None
    ):
        _fail("I2 Review Record verdict or Suite binding is invalid")
    if any(value[field] != authority.get(field) for field in _I2_AUTHORITY_FIELDS):
        _fail("I2 Review Record component digest drifted")
    tasks = value["covered_task_ids"]
    if (
        not isinstance(tasks, list)
        or any(not isinstance(task, str) or _TASK.fullmatch(task) is None for task in tasks)
        or len(tasks) != len(set(tasks))
        or not _CRITICAL_TASKS.issubset(tasks)
    ):
        _fail("I2 Review Record task coverage is invalid")
    return actual_digest, "pass"


def _synthetic_gate_digest(
    *,
    gate_id: str,
    status: str,
    reason_codes: Sequence[str],
    verifier_digest: str,
) -> str:
    return digest_value(
        {
            "actual_boolean": True if status == "pass" else None,
            "gate_id": gate_id,
            "reason_codes": list(reason_codes),
            "status": status,
            "verifier_b_implementation_digest": verifier_digest,
        }
    )


def _a_claim_value(
    *,
    gate_value: Mapping[str, object],
    claim_type: str,
) -> dict[str, object]:
    gate_status = gate_value["status"]
    if gate_status == "invalid":
        status = "invalid"
        reasons = ["gate_invalid"]
    elif gate_status == "inconclusive":
        status = "inconclusive"
        reasons = ["gate_inconclusive"]
    elif gate_status != "pass":
        status = "fail"
        reasons = ["gate_failed"]
    else:
        status = "inconclusive"
        reasons = [
            (
                "requires_evidence_profile_result"
                if claim_type == "trajectory_complete_for_attribution"
                else "requires_generation_gate_conjunction"
            )
        ]
    body = {
        "claim_id": _CLAIM_IDS_BY_TYPE[claim_type],
        "claim_type": claim_type,
        "gate_result_digests": [gate_value["object_digest"]],
        "reason_codes": reasons,
        "status": status,
    }
    return {**body, "object_digest": digest_value(body)}


def _a_result_value(
    gate: _GateResult,
    *,
    authority_digests: Mapping[str, str],
    evaluator_digest: str,
) -> dict[str, object]:
    gate_input_digest = digest_value(
        {
            "policy_digest": authority_digests["instrument_policy"],
            "predicate_id": gate.predicate_id,
            "predicate_expression_digest": (
                gate.predicate_expression_digest
            ),
            "ordered_leaf_digests": list(gate.ordered_leaf_digests),
            "authority_input_digests": {
                role: authority_digests[role]
                for role in sorted(authority_digests)
            },
        }
    )
    gate_body = {
        "actual_boolean": gate.actual_boolean,
        "authority_input_digests": {
            role: authority_digests[role]
            for role in sorted(authority_digests)
        },
        "evaluator_a_implementation_digest": evaluator_digest,
        "gate_id": gate.gate_id,
        "gate_input_digest": gate_input_digest,
        "ordered_leaf_digests": list(gate.ordered_leaf_digests),
        "predicate_id": gate.predicate_id,
        "predicate_expression": dict(gate.predicate_expression),
        "predicate_expression_digest": (
            gate.predicate_expression_digest
        ),
        "reason_codes": list(gate.reason_codes),
        "status": gate.status,
    }
    gate_value = {
        **gate_body,
        "object_digest": digest_value(gate_body),
    }
    claim_value = _a_claim_value(
        gate_value=gate_value,
        claim_type=gate.claim_type,
    )
    result_body = {
        "claim_result_digests": [claim_value["object_digest"]],
        "evaluator_a_implementation_digest": evaluator_digest,
        "gate_result_digests": [gate_value["object_digest"]],
    }
    return {
        "gate_results": [gate_value],
        "claim_results": [claim_value],
        "evaluator_a_implementation_digest": evaluator_digest,
        "object_digest": digest_value(result_body),
    }


def _a_candidate_value(
    *,
    run_id: str,
    slot_id: str,
    trial_descriptor_digest: str,
    suite_digest: str,
    authority_tree_digest: str,
    authority_digests: Mapping[str, str],
    evaluator_digest: str,
    gates: Sequence[_GateResult],
) -> dict[str, object]:
    body = {
        "record_type": "evaluator_a_candidate",
        "run_id": run_id,
        "slot_id": slot_id,
        "trial_descriptor_digest": trial_descriptor_digest,
        "suite_manifest_digest": suite_digest,
        "instrument_policy_digest": authority_digests[
            "instrument_policy"
        ],
        "authority_tree_digest": authority_tree_digest,
        "authority_input_digests": {
            role: authority_digests[role]
            for role in sorted(authority_digests)
        },
        "results": [
            _a_result_value(
                gate,
                authority_digests=authority_digests,
                evaluator_digest=evaluator_digest,
            )
            for gate in gates
        ],
        "evaluator_a_implementation_digest": evaluator_digest,
    }
    return {**body, "object_digest": digest_value(body)}


def _compare_candidate(
    evaluator_a_candidate: object,
    gates: Sequence[_GateResult],
    expected_implementation_digest: str,
    *,
    run_id: str,
    slot_id: str,
    trial_descriptor_digest: str,
    suite_digest: str,
    authority_tree_digest: str,
    authority_digests: Mapping[str, str],
) -> None:
    if not isinstance(evaluator_a_candidate, Mapping):
        _fail("Evaluator A candidate must be a canonical object")
    expected = _a_candidate_value(
        run_id=run_id,
        slot_id=slot_id,
        trial_descriptor_digest=trial_descriptor_digest,
        suite_digest=suite_digest,
        authority_tree_digest=authority_tree_digest,
        authority_digests=authority_digests,
        evaluator_digest=expected_implementation_digest,
        gates=gates,
    )
    if canonical_bytes(evaluator_a_candidate) != canonical_bytes(expected):
        _fail("Evaluator A and Verifier B business results disagree")


def _evaluate_under_lock(
    handle: FormalRootView,
    expected_generation: str,
    expected_suite_digest: str,
    authority_inputs: object,
    i2_review_record: object | None,
    evaluator_a_candidate: object | None,
) -> tuple[_EvidenceEvaluation, VerifiedGenerationClosure]:
    profile = profile_for_generation(expected_generation)
    (
        closure,
        suite,
        closure_values,
        generation_index,
    ) = _verify_generation_closure_under_lock(
        handle,
        expected_generation,
        expected_suite_digest,
    )
    values, authority_digests = _validated_authorities(
        authority_inputs,
        suite,
        expected_suite_digest,
    )
    gates = _validated_policy(values["instrument_policy"], profile)
    _validate_registry(values["predicate_registry"], profile)
    _validate_nonpolicy_authority(values, suite, profile)
    policy_value = _mapping(
        values["instrument_policy"],
        "instrument policy",
    )
    source_model = _validate_source_authorities(
        _mapping(
            policy_value["campaign_requirements"],
            "campaign requirements",
        ).get("source_authorities"),
        profile,
    )
    source_digests = _mapping(
        source_model["aggregate_digests"],
        "source aggregate digests",
    )
    suite_authority = _mapping(
        suite["authority_digests"],
        "Suite authority_digests",
    )
    for kind in _SOURCE_AUTHORITY_FIELDS:
        if source_digests[kind] != suite_authority[f"{kind}_digest"]:
            _fail(f"{kind} aggregate does not match Suite binding")
    if (
        canonical_bytes(source_model["sandbox_content"])
        != canonical_bytes(values["runtime_closure"])
    ):
        _fail("Sandbox source Authority does not match Runtime Closure")
    own_digest = _implementation_digest()
    if suite_authority.get("verifier_b_digest") != own_digest:
        _fail("Verifier B implementation digest does not match the Suite")
    evaluator_digest = _require_digest(
        suite_authority.get("evaluator_a_digest"),
        "Suite evaluator_a_digest",
    )
    try:
        assurance_targets_v2.validate_attestation_target(
            {
                "target_kind": "implementation_independence",
                "evaluator_a_digest": evaluator_digest,
                "verifier_b_digest": own_digest,
            }
        )
    except assurance_targets_v2.AssuranceTargetError as error:
        _fail(str(error), code=error.code)
    (
        leaves_by_run,
        stored_candidates,
        run_indices,
        crosswalks,
        reservations,
        raw_case_facts_by_run,
        workspace_failures_by_run,
    ) = _artifact_values(closure_values, profile=profile)
    raw_included = generation_index["included_run_ids"]
    raw_excluded = generation_index["excluded_run_ids"]
    if (
        not isinstance(raw_included, list)
        or not raw_included
        or not isinstance(raw_excluded, list)
    ):
        _fail("Verifier requires a non-empty included Run set")
    included_runs = set(raw_included)
    excluded_runs = set(raw_excluded)
    completed_runs = included_runs | excluded_runs
    observed_outcomes: Mapping[str, object] = MappingProxyType({})
    if profile.generation == G10:
        actual_entry_ids = frozenset(
            {
                "formal-root.lock",
                closure.generation_index_name,
                *(entry.name for entry in closure.entries),
            }
        )
        held_runs, replacement_relations = _held_run_contract_facts_b(
            closure_values,
            generation_index,
        )
        try:
            observed_outcomes = (
                run_artifact_contract_b_v2.observed_outcomes_from_held_root(
                    profile.run_artifact_contract,
                    actual_entry_ids=actual_entry_ids,
                    held_runs=held_runs,
                    replacement_relations=replacement_relations,
                )
            )
        except run_artifact_contract_b_v2.RunArtifactContractError as error:
            _fail(f"held Formal root violates its RunArtifactContract: {error}")
    policy = _mapping(
        values["instrument_policy"],
        "instrument policy",
    )
    campaign = _mapping(
        policy["campaign_requirements"],
        "campaign requirements",
    )
    effective_by_slot = _campaign_effective_runs(
        campaign,
        reservations,
        included_runs,
        excluded_runs,
        generation_index["replacements"],
    )
    slots_by_id = {
        str(slot["slot_id"]): slot
        for raw_slot in campaign["logical_slots"]  # type: ignore[union-attr]
        for slot in (_mapping(raw_slot, "logical slot"),)
    }
    slot_id_by_run = {
        run_id: slot_id for slot_id, run_id in effective_by_slot.items()
    }
    run_sets = {
        "completed": set(run_indices),
        "CrosswalkDecision": set(crosswalks),
    }
    for label, run_set in run_sets.items():
        if run_set != completed_runs:
            _fail(f"{label} Run set does not exactly match completed Runs")

    required_leaf_runs = set(included_runs)
    if not required_leaf_runs <= set(leaves_by_run):
        _fail("Every effective Run requires observational evidence")
    if not set(leaves_by_run) <= completed_runs:
        _fail("Observational leaf belongs to an unknown Run")

    normal_business_runs = {
        run_id
        for run_id in included_runs
        if slots_by_id[slot_id_by_run[run_id]]["required_gate_ids"]
        and (
            profile.generation != G10
            or observed_outcomes[slot_id_by_run[run_id]].outcome_name
            == "normal_complete"
        )
    }
    if set(stored_candidates) != normal_business_runs:
        _fail(
            "Evaluator A candidate Run set does not exactly match "
            "business-applicable Runs"
        )

    gate_by_id = {str(gate["gate_id"]): gate for gate in gates}
    ordered_gates: list[_GateResult] = []
    for run_id in sorted(normal_business_runs):
        _validate_persisted_broker_closure(
            run_id,
            leaves_by_run[run_id],
        )
        slot = slots_by_id[slot_id_by_run[run_id]]
        task_id = str(slot["task_id"])
        if (
            profile.generation == G10
            and task_id in {"K-O01", "K-O02", "K-C01"}
        ):
            raw_case = raw_case_facts_by_run.get(run_id)
            if raw_case is None:
                _fail("global outcome Run lacks persisted raw Case facts")
            oracle_leaves = [
                leaf
                for leaf in leaves_by_run[run_id]
                if leaf.get("leaf_kind") == "oracle_literal"
                and leaf.get("role") == "oracle-fact"
            ]
            if len(oracle_leaves) != 1:
                _fail("global outcome raw Oracle leaf is not unique")
            source_task = _mapping(
                _mapping(source_model["tasks"], "source Task matrix")[task_id],
                f"{task_id} source Task",
            )
            _verify_global_m0_raw_projection(
                task_id=task_id,
                case_id=_global_outcome_case_id_for_slot(slot),
                source_task=source_task,
                raw_case_facts=raw_case,
                oracle_payload=_mapping(
                    oracle_leaves[0].get("payload"),
                    "global outcome raw Oracle payload",
                ),
            )
        elif task_id in _CRITICAL_TASKS:
            oracle_leaves = [
                leaf
                for leaf in leaves_by_run[run_id]
                if leaf.get("leaf_kind") == "oracle_literal"
                and leaf.get("role") == "oracle-fact"
            ]
            if len(oracle_leaves) != 1:
                _fail("Critical raw Oracle leaf is not unique")
            payload = _mapping(
                oracle_leaves[0].get("payload"),
                "Critical raw Oracle payload",
            )
            tasks = _mapping(
                source_model["tasks"],
                "source Task matrix",
            )
            source_task = _mapping(tasks[task_id], f"{task_id} source Task")
            case_id = _critical_case_id_for_slot(slot)
            bound_facts = _bind_persisted_critical_facts(
                task_id=task_id,
                case_id=case_id,
                source_task=source_task,
                oracle_payload=payload,
                leaves=leaves_by_run[run_id],
            )
            _verify_raw_critical_projection(
                task_id=task_id,
                case_id=case_id,
                source_task=source_task,
                oracle_payload=payload,
                bound_facts=bound_facts,
            )
    for gate in gates:
        gate_id = str(gate["gate_id"])
        applicable_runs = sorted(
            run_id
            for run_id in normal_business_runs
            if gate_id
            in slots_by_id[slot_id_by_run[run_id]]["required_gate_ids"]
        )
        for run_id in applicable_runs:
            leaves = leaves_by_run[run_id]
            ordered_gates.append(
                _gate_result(
                    gate,
                    run_id,
                    leaves,
                    authority_digests,
                    evaluator_digest,
                    own_digest,
                )
            )

    agreement_status = "pass"
    agreement_reasons: tuple[str, ...] = ()
    for run_id in sorted(normal_business_runs):
        run_gates = [
            gate for gate in ordered_gates if gate.run_id == run_id
        ]
        candidate = stored_candidates.get(run_id)
        if candidate is None:
            _fail("Run is missing its Evaluator A candidate Artifact")
        _exact(candidate, _STORED_CANDIDATE_FIELDS, "stored Evaluator A candidate")
        expected_candidate = _a_candidate_value(
            run_id=run_id,
            slot_id=slot_id_by_run[run_id],
            trial_descriptor_digest=str(
                slots_by_id[slot_id_by_run[run_id]][
                    "trial_descriptor_digest"
                ]
            ),
            suite_digest=expected_suite_digest,
            authority_tree_digest=str(suite["authority_tree_digest"]),
            authority_digests=authority_digests,
            evaluator_digest=evaluator_digest,
            gates=run_gates,
        )
        if canonical_bytes(candidate) != canonical_bytes(expected_candidate):
            # A/B disagreement is a required synthetic Gate, not trusted
            # Producer status.  Keep rebuilding the result but block issuance.
            agreement_status = "fail"
            agreement_reasons = ("evaluator_a_verifier_b_mismatch",)
            break
    for run_id in included_runs - normal_business_runs:
        if run_id in stored_candidates:
            agreement_status = "fail"
            agreement_reasons = (
                "nonapplicable_evaluator_a_candidate",
            )
            break
    if evaluator_a_candidate is not None:
        if not normal_business_runs:
            _fail("Evaluator A comparison requires one normal business Run")
        selected_run = sorted(normal_business_runs)[0]
        _compare_candidate(
            evaluator_a_candidate,
            [
                gate
                for gate in ordered_gates
                if gate.run_id == selected_run
            ],
            evaluator_digest,
            run_id=selected_run,
            slot_id=slot_id_by_run[selected_run],
            trial_descriptor_digest=str(
                slots_by_id[slot_id_by_run[selected_run]][
                    "trial_descriptor_digest"
                ]
            ),
            suite_digest=expected_suite_digest,
            authority_tree_digest=str(suite["authority_tree_digest"]),
            authority_digests=authority_digests,
        )

    i2_digest, i2_status = _i2(
        i2_review_record
        if isinstance(i2_review_record, FrozenI2ReviewRecord)
        or i2_review_record is None
        else _fail("invalid I2 input"),
        suite,
        expected_suite_digest,
    )
    mutation_status, mutation_reasons = _mutation_gate_status(
        slots_by_id=slots_by_id,
        effective_by_slot=effective_by_slot,
        leaves_by_run=leaves_by_run,
        profile=profile,
    )
    crosswalk_status, crosswalk_reasons = (
        _crosswalk_replacement_status(
            excluded_runs=excluded_runs,
            leaves_by_run=leaves_by_run,
            crosswalks=crosswalks,
            raw_crosswalk=values["trial_crosswalk"],
        )
    )
    candidate_crosswalk_status, candidate_crosswalk_reasons = (
        _included_candidate_negative_crosswalk_status(
            observed_outcomes=observed_outcomes,
            effective_by_slot=effective_by_slot,
            leaves_by_run=leaves_by_run,
            raw_case_facts_by_run=raw_case_facts_by_run,
            crosswalks=crosswalks,
            raw_crosswalk=values["trial_crosswalk"],
        )
    )
    if crosswalk_status == "pass" and candidate_crosswalk_status != "pass":
        crosswalk_status = candidate_crosswalk_status
        crosswalk_reasons = candidate_crosswalk_reasons
    business_gate_digests = [gate.object_digest for gate in ordered_gates]
    noneligible_outcomes = tuple(
        sorted(
            (
                slot_id,
                outcome.outcome_name,
            )
            for slot_id, outcome in observed_outcomes.items()
            if outcome.outcome_name
            not in {"normal_complete", "mutation_complete", "infra_replacement"}
        )
    )
    generation_gate_statuses: dict[
        str, tuple[str, tuple[str, ...]]
    ] = {
        "authority-integrity": ("pass", ()),
        "campaign-completeness": (
            ("pass" if not noneligible_outcomes else "fail"),
            (() if not noneligible_outcomes else ("candidate_negative_outcome",)),
        ),
        "crosswalk-replacement-integrity": (
            crosswalk_status,
            crosswalk_reasons,
        ),
        "mutation-integrity": (mutation_status, mutation_reasons),
        "evaluator-verifier-agreement": (
            agreement_status,
            agreement_reasons,
        ),
        "post-suite-i2-review": (
            i2_status,
            (
                ()
                if i2_status == "pass"
                else ("pending_external_oracle_review",)
            ),
        ),
    }
    generation_gate_digests = [
        _synthetic_gate_digest(
            gate_id=gate_id,
            status=generation_gate_statuses[gate_id][0],
            reason_codes=generation_gate_statuses[gate_id][1],
            verifier_digest=own_digest,
        )
        for gate_id in _REQUIRED_GENERATION_GATE_IDS
    ]
    gate_digests = [
        *business_gate_digests,
        *generation_gate_digests,
    ]
    instrument_gates = [
        gate
        for gate in ordered_gates
        if gate.claim_type == "instrument_integrity"
    ]
    instrument_statuses = [
        gate.status for gate in instrument_gates
    ] + [
        generation_gate_statuses[gate_id][0]
        for gate_id in _REQUIRED_GENERATION_GATE_IDS
    ]
    if not instrument_gates:
        claim_status = "invalid"
        claim_reasons = ("instrument_gate_missing",)
    elif "invalid" in instrument_statuses:
        claim_status = "invalid"
        claim_reasons = ("required_gate_invalid",)
    elif "fail" in instrument_statuses:
        claim_status = "fail"
        claim_reasons = ("required_gate_failed",)
    elif "inconclusive" in instrument_statuses:
        claim_status = "inconclusive"
        claim_reasons = ("required_gate_inconclusive",)
    else:
        claim_status = "pass"
        claim_reasons = ()
    instrument_gate_digests = [
        gate.object_digest for gate in instrument_gates
    ] + generation_gate_digests
    instrument_claim = digest_value(
        {
            "claim_id": "instrument-integrity",
            "claim_type": "instrument_integrity",
            "gate_result_digests": instrument_gate_digests,
            "reason_codes": list(claim_reasons),
            "status": claim_status,
        }
    )
    trajectory_gates = [
        gate
        for gate in ordered_gates
        if gate.claim_type == "trajectory_complete_for_attribution"
    ]
    trajectory_gate_ids = {
        gate_id
        for gate_id, gate in gate_by_id.items()
        if gate["claim_type"]
        == "trajectory_complete_for_attribution"
    }
    expected_trajectory_runs = {
        run_id
        for run_id in included_runs
        if trajectory_gate_ids
        & set(
            slots_by_id[slot_id_by_run[run_id]][
                "required_gate_ids"
            ]
        )
    }
    trajectory_run_ids = {gate.run_id for gate in trajectory_gates}
    trajectory_pass = (
        bool(trajectory_gates)
        and trajectory_run_ids == expected_trajectory_runs
        and all(gate.status == "pass" for gate in trajectory_gates)
        and all(
            _mapping(value["validity"], "run validity").get(
                "trajectory_evidence_validity"
            )
            == "complete"
            for run_id, value in run_indices.items()
            if run_id in expected_trajectory_runs
        )
    )
    trajectory_claim = digest_value(
        {
            "claim_id": "trajectory-complete-for-attribution",
            "claim_type": "trajectory_complete_for_attribution",
            "gate_result_digests": [
                gate.object_digest for gate in trajectory_gates
            ],
            "reason_codes": [] if trajectory_pass else ["trajectory_incomplete"],
            "status": "pass" if trajectory_pass else "inconclusive",
        }
    )
    claim_digest_by_type = {
        "instrument_integrity": instrument_claim,
        "trajectory_complete_for_attribution": trajectory_claim,
    }
    claim_order = tuple(
        dict.fromkeys(str(gate["claim_type"]) for gate in gates)
    )
    claim_digests = tuple(
        claim_digest_by_type[claim_type] for claim_type in claim_order
    )
    payload = {
        "authority_tree_digest": suite["authority_tree_digest"],
        "generation": expected_generation,
        "i2_review_record_digest": i2_digest,
        "ordered_claim_result_digests": list(claim_digests),
        "ordered_gate_result_digests": gate_digests,
        "suite_manifest_digest": expected_suite_digest,
        "verified_closure_digest": closure.verified_closure_digest,
        "verifier_b_implementation_digest": own_digest,
    }
    result = VerifiedGenerationResult(
        generation=expected_generation,
        suite_manifest_digest=expected_suite_digest,
        verified_closure_digest=closure.verified_closure_digest,
        authority_tree_digest=str(suite["authority_tree_digest"]),
        i2_review_record_digest=i2_digest,
        verifier_b_implementation_digest=own_digest,
        ordered_gate_result_digests=tuple(gate_digests),
        ordered_claim_result_digests=claim_digests,
        object_digest=digest_value(payload),
    )
    local_statuses = {
        **{gate.gate_id: gate.status for gate in ordered_gates},
        **{
            gate_id: status
            for gate_id, (status, _) in generation_gate_statuses.items()
            if gate_id != "post-suite-i2-review"
        },
    }
    failed_local = tuple(
        gate_id
        for gate_id, status in local_statuses.items()
        if status != "pass"
    )
    return (
        _EvidenceEvaluation(
            result=result,
            all_required_pass=claim_status == "pass" and trajectory_pass,
            local_gate_status=LocalGenerationGateStatus(
                local_required_gates_passed=not failed_local,
                failed_gate_ids=failed_local,
                pending_gate_ids=(
                    ()
                    if i2_status == "pass"
                    else ("post-suite-i2-review",)
                ),
            ),
        ),
        closure,
    )


def verify_generation_evidence(
    handle: FormalRootView,
    expected_generation: str,
    expected_suite_digest: str,
    authority_inputs: object,
    i2_review_record: object | None,
    evaluator_a_candidate: object | None = None,
) -> VerifiedGenerationResult:
    with held_verification(handle):
        evaluation, _ = _evaluate_under_lock(
            handle,
            expected_generation,
            expected_suite_digest,
            authority_inputs,
            i2_review_record,
            evaluator_a_candidate,
        )
        return evaluation.result


def verify_local_generation_gates(
    handle: FormalRootView,
    expected_generation: str,
    expected_suite_digest: str,
    authority_inputs: object,
    i2_review_record: object | None,
    evaluator_a_candidate: object | None = None,
) -> LocalGenerationGateStatus:
    """Recompute local Gates from raw formal evidence; never attest or promote."""

    with held_verification(handle):
        evaluation, _ = _evaluate_under_lock(
            handle,
            expected_generation,
            expected_suite_digest,
            authority_inputs,
            i2_review_record,
            evaluator_a_candidate,
        )
        return evaluation.local_gate_status


def validate_attestation(
    value: object,
    *,
    expected_result_digest: str | None = None,
) -> Attestation:
    """Validate the six-key envelope without granting issuance authority."""

    selected = _mapping(value, "Attestation")
    _exact(selected, _ATTESTATION_FIELDS, "Attestation")
    for field in (
        "suite_manifest_digest",
        "generation_index_digest",
        "verified_closure_digest",
        "verified_generation_result_digest",
    ):
        _require_digest(selected[field], f"Attestation.{field}")
    generation = selected["generation"]
    if generation not in _ATTESTATION_GENERATIONS:
        _fail("Attestation generation is not registered")
    expected_index_name = (
        "generation--"
        + hashlib.sha256(generation.encode("utf-8")).hexdigest()
        + "--index.json"
    )
    if selected["generation_index_name"] != expected_index_name:
        _fail("Attestation generation index binding is invalid")
    if (
        expected_result_digest is not None
        and selected["verified_generation_result_digest"]
        != _require_digest(expected_result_digest, "expected_result_digest")
    ):
        _fail("Attestation verified result digest mismatch")
    return Attestation(**dict(selected))  # type: ignore[arg-type]


def _sink_metadata(
    handle: FormalRootView,
    sink: object,
) -> os.stat_result:
    if not isinstance(sink, ExternalAttestationSink):
        _fail("external_output must be ExternalAttestationSink")
    if (
        type(sink.directory_fd) is not int
        or not isinstance(sink.directory_identity, tuple)
        or len(sink.directory_identity) != 2
        or sink.name != _ATTESTATION_NAME
    ):
        _fail("external Attestation sink contract is invalid")
    try:
        metadata = os.fstat(sink.directory_fd)
    except OSError as error:
        raise VerifierContractError("Attestation sink is unavailable") from error
    if (
        not stat.S_ISDIR(metadata.st_mode)
        or stat.S_IMODE(metadata.st_mode) != 0o700
        or metadata.st_uid != handle.owner_uid
        or (metadata.st_dev, metadata.st_ino) != sink.directory_identity
        or sink.directory_identity == handle.root_identity
        or not (
            fcntl.fcntl(sink.directory_fd, fcntl.F_GETFD)
            & fcntl.FD_CLOEXEC
        )
    ):
        _fail("Attestation sink metadata or identity is invalid")
    return metadata


def _write_attestation(
    handle: FormalRootView,
    sink: ExternalAttestationSink,
    attestation: Attestation,
) -> None:
    before = _sink_metadata(handle, sink)
    raw = canonical_bytes(attestation.to_json())
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    flags |= getattr(os, "O_NOFOLLOW", 0)
    flags |= getattr(os, "O_CLOEXEC", 0)
    try:
        descriptor = os.open(
            sink.name,
            flags,
            0o600,
            dir_fd=sink.directory_fd,
        )
    except FileExistsError as error:
        raise VerifierContractError(
            "Attestation target already exists",
            code="attestation_exists",
        ) from error
    except OSError as error:
        raise VerifierContractError("cannot create Attestation") from error
    try:
        remaining = memoryview(raw)
        while remaining:
            written = os.write(descriptor, remaining)
            if written <= 0:
                _fail("Attestation write made no progress")
            remaining = remaining[written:]
        os.fsync(descriptor)
        published = os.fstat(descriptor)
        if (
            not stat.S_ISREG(published.st_mode)
            or stat.S_IMODE(published.st_mode) != 0o600
            or published.st_uid != handle.owner_uid
            or published.st_nlink != 1
            or published.st_size != len(raw)
        ):
            _fail("published Attestation metadata is invalid")
    finally:
        os.close(descriptor)
    os.fsync(sink.directory_fd)
    after = _sink_metadata(handle, sink)
    if (before.st_dev, before.st_ino) != (after.st_dev, after.st_ino):
        _fail("Attestation sink changed during issuance")
    read_flags = os.O_RDONLY
    read_flags |= getattr(os, "O_NOFOLLOW", 0)
    read_flags |= getattr(os, "O_CLOEXEC", 0)
    descriptor = os.open(sink.name, read_flags, dir_fd=sink.directory_fd)
    try:
        observed = b""
        while True:
            chunk = os.read(descriptor, 1024 * 1024)
            if not chunk:
                break
            observed += chunk
    finally:
        os.close(descriptor)
    if observed != raw:
        _fail("published Attestation bytes drifted")


def verify_and_build_attestation(
    handle: FormalRootView,
    authority_inputs: object,
    i2_review_record: object,
    external_output: object,
) -> Attestation:
    if not isinstance(authority_inputs, FrozenAuthorityInputs):
        _fail("authority_inputs must be FrozenAuthorityInputs")
    suite_artifacts = [
        artifact
        for artifact in authority_inputs.artifacts
        if isinstance(artifact, FrozenAuthorityArtifact)
        and artifact.role == "suite_manifest"
    ]
    if len(suite_artifacts) != 1:
        _fail("Authority bundle requires one Suite Manifest")
    suite = _strict_json(
        suite_artifacts[0].canonical_bytes,
        "Suite Authority",
    )
    generation = suite.get("generation")
    if not isinstance(generation, str):
        _fail("Suite generation is invalid")
    suite_digest = digest_value(suite)
    if not isinstance(i2_review_record, FrozenI2ReviewRecord):
        _fail("Attestation requires a frozen passing I2 Review Record")
    with held_verification(handle):
        root_names_before = set(os.listdir(handle.root_fd))
        evaluation, closure = _evaluate_under_lock(
            handle,
            generation,
            suite_digest,
            authority_inputs,
            i2_review_record,
            None,
        )
        try:
            assurance_targets_v2.validate_attestation_target(
                {
                    "target_kind": "campaign_eligibility",
                    "all_required_pass": evaluation.all_required_pass,
                    "attestation_requested": True,
                }
            )
        except assurance_targets_v2.AssuranceTargetError as error:
            _fail(str(error), code=error.code)
        _sink_metadata(handle, external_output)
        attestation = Attestation(
            generation=generation,
            suite_manifest_digest=suite_digest,
            generation_index_name=closure.generation_index_name,
            generation_index_digest=closure.generation_index_digest,
            verified_closure_digest=closure.verified_closure_digest,
            verified_generation_result_digest=evaluation.result.object_digest,
        )
        validate_attestation(
            attestation.to_json(),
            expected_result_digest=evaluation.result.object_digest,
        )
        _write_attestation(handle, external_output, attestation)
        if set(os.listdir(handle.root_fd)) != root_names_before:
            _fail("Formal root changed while external Attestation was issued")
        return attestation


__all__ = (
    "Attestation",
    "ExternalAttestationSink",
    "FormalRootView",
    "FrozenAuthorityArtifact",
    "FrozenAuthorityInputs",
    "FrozenI2ReviewRecord",
    "LockLike",
    "ReviewBindingResultB",
    "VerifiedGenerationClosure",
    "VerifiedGenerationResult",
    "VerifierContractError",
    "validate_critical_mutation_catalog_authority",
    "validate_attestation",
    "validate_global_m0_review_binding",
    "verifier_b_implementation_digest",
    "verify_and_build_attestation",
    "verify_generation_closure",
    "verify_generation_evidence",
)
