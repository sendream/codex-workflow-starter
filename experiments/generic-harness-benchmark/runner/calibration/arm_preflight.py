"""Pre-execution validation for the five calibration Harness arms."""

from __future__ import annotations

import stat
import unicodedata
from pathlib import Path, PurePosixPath
from typing import Mapping, Sequence

from .contract_io import (
    ContractError,
    canonical_bytes,
    digest_file,
    digest_value,
    load_object,
)
from .schema_validation import SchemaValidationError, require_schema


ARMS = ("incumbent", "known_good", "known_bad", "no_op", "placebo")
_DIGEST_PREFIX = "sha256:"
_METADATA_FIELDS = {
    "schema_version",
    "suite_generation",
    "task_id",
    "arm",
    "comparison_digests",
    "network_policy",
    "permission_digest",
    "loaded_harness_digest",
    "loaded_tool_capability_digest",
    "loaded_permission_digest",
    "loaded_resource_budget_digest",
    "treatment_bundle",
    "treatment_bundle_digest",
    "activation_beacon",
    "hidden_isomorphic_variant_digest",
    "solution_facts",
    "oracle_refs",
    "surface_example_branches",
    "load_cost",
    "information_class",
    "runner_owned_metadata_only",
    "scripted_events_digest",
}
_COMPARISON_FIELDS = {
    "public_fixture_digest",
    "task_metadata_digest",
    "tool_capability_digest",
    "resource_budget_digest",
    "environment_digest",
}
_LOAD_COST_FIELDS = {"file_count", "canonical_bytes", "load_phase"}
_BEACON_FIELDS = {"event", "digest"}


class ArmPreflightContractError(ContractError):
    """A Treatment Bundle or Arm set violates the manipulation contract."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        super().__init__(message)


def _fail(code: str, message: str) -> None:
    raise ArmPreflightContractError(code, message)


def _digest(value: object, label: str) -> str:
    if (
        not isinstance(value, str)
        or not value.startswith(_DIGEST_PREFIX)
        or len(value) != len(_DIGEST_PREFIX) + 64
        or any(character not in "0123456789abcdef" for character in value[len(_DIGEST_PREFIX) :])
    ):
        _fail("metadata_contract_invalid", f"{label} must be a sha256 digest")
    return value


def _mapping(value: object, label: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping) or any(not isinstance(key, str) for key in value):
        _fail("metadata_contract_invalid", f"{label} must be an object")
    return value


def _exact(value: Mapping[str, object], fields: set[str], label: str) -> None:
    missing = sorted(fields - set(value))
    unknown = sorted(set(value) - fields)
    if "activation_beacon" in missing:
        _fail("activation_beacon_missing", f"{label} is missing activation_beacon")
    if missing:
        _fail("metadata_contract_invalid", f"{label} missing fields: {', '.join(missing)}")
    if unknown:
        _fail("metadata_contract_invalid", f"{label} unknown fields: {', '.join(unknown)}")


def _relative_path(value: object, label: str) -> str:
    if not isinstance(value, str) or not value:
        _fail("unsafe_path", f"{label} must be a non-empty relative path")
    path = PurePosixPath(value)
    if path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
        _fail("unsafe_path", f"{label} must be a normalized relative path")
    return path.as_posix()


def _safe_path(root: Path, relative: object, *, directory: bool = False) -> Path:
    normalized = _relative_path(relative, "artifact path")
    try:
        root_metadata = root.lstat()
    except OSError as error:
        _fail("unsafe_path", f"root cannot be inspected: {root}: {error}")
    if stat.S_ISLNK(root_metadata.st_mode) or not stat.S_ISDIR(root_metadata.st_mode):
        _fail("unsafe_path", f"root is not a regular directory: {root}")
    current = root
    for part in PurePosixPath(normalized).parts:
        current = current / part
        try:
            metadata = current.lstat()
        except OSError as error:
            _fail("unsafe_path", f"artifact is missing: {current}: {error}")
        if stat.S_ISLNK(metadata.st_mode):
            _fail("unsafe_path", f"symlink is forbidden: {current}")
    final = current.lstat()
    expected = stat.S_ISDIR(final.st_mode) if directory else stat.S_ISREG(final.st_mode)
    if not expected:
        kind = "directory" if directory else "regular file"
        _fail("unsafe_path", f"artifact is not a {kind}: {current}")
    return current


def _tree_digest(root: Path) -> str:
    if root.is_symlink() or not root.is_dir():
        _fail("unsafe_path", f"tree root is unsafe: {root}")
    entries: list[dict[str, object]] = []
    for path in sorted(root.rglob("*")):
        metadata = path.lstat()
        if stat.S_ISLNK(metadata.st_mode):
            _fail("unsafe_path", f"tree contains symlink: {path}")
        if stat.S_ISDIR(metadata.st_mode):
            continue
        if not stat.S_ISREG(metadata.st_mode):
            _fail("unsafe_path", f"tree contains non-regular file: {path}")
        entries.append(
            {
                "path": path.relative_to(root).as_posix(),
                "digest": digest_file(path),
                "mode": stat.S_IMODE(metadata.st_mode),
            }
        )
    return digest_value(entries)


def build_treatment_bundle(
    target_component_id: str,
    arm_delta_digest: str,
    declared_direct_dependencies: Sequence[Mapping[str, str]],
) -> dict[str, object]:
    """Build the canonical black-box Treatment Bundle identity."""

    if not isinstance(target_component_id, str) or not target_component_id.strip():
        _fail("treatment_bundle_invalid", "target_component_id must be non-empty")
    _digest(arm_delta_digest, "arm_delta_digest")
    dependencies: list[dict[str, str]] = []
    seen: set[str] = set()
    for index, raw_dependency in enumerate(declared_direct_dependencies):
        dependency = _mapping(raw_dependency, f"dependency[{index}]")
        _exact(dependency, {"path", "digest"}, f"dependency[{index}]")
        try:
            path = _relative_path(dependency["path"], f"dependency[{index}].path")
        except ArmPreflightContractError as error:
            raise ArmPreflightContractError(
                "treatment_bundle_invalid",
                f"dependency path must be relative: {dependency.get('path')!r}",
            ) from error
        if path in seen:
            _fail("treatment_bundle_invalid", f"duplicate dependency path: {path}")
        digest = _digest(dependency["digest"], f"dependency[{index}].digest")
        seen.add(path)
        dependencies.append({"path": path, "digest": digest})
    bundle = {
        "target_component_id": target_component_id.strip(),
        "arm_delta_digest": arm_delta_digest,
        "declared_direct_dependencies": sorted(
            dependencies, key=lambda item: item["path"]
        ),
    }
    return {
        "treatment_bundle": bundle,
        "treatment_bundle_digest": digest_value(bundle),
    }


def _string_list(value: object, label: str) -> list[str]:
    if (
        not isinstance(value, list)
        or any(not isinstance(item, str) or not item for item in value)
        or len(set(value)) != len(value)
    ):
        _fail("metadata_contract_invalid", f"{label} must be unique non-empty strings")
    return value


def _validate_metadata(payload: Mapping[str, object], arm: str, task_id: str) -> None:
    _exact(payload, _METADATA_FIELDS, f"{arm} metadata")
    if payload["schema_version"] != 1:
        _fail("metadata_contract_invalid", f"{arm} schema_version mismatch")
    if payload["suite_generation"] != "ghb-calibration-v1":
        _fail("metadata_contract_invalid", f"{arm} suite_generation mismatch")
    if payload["task_id"] != task_id or payload["arm"] != arm:
        _fail("metadata_contract_invalid", f"{arm} task/arm identity mismatch")
    comparison = _mapping(payload["comparison_digests"], f"{arm}.comparison_digests")
    _exact(comparison, _COMPARISON_FIELDS, f"{arm}.comparison_digests")
    for key, value in comparison.items():
        _digest(value, f"{arm}.comparison_digests.{key}")
    for field in (
        "permission_digest",
        "loaded_harness_digest",
        "loaded_tool_capability_digest",
        "loaded_permission_digest",
        "loaded_resource_budget_digest",
        "treatment_bundle_digest",
        "hidden_isomorphic_variant_digest",
        "scripted_events_digest",
    ):
        _digest(payload[field], f"{arm}.{field}")
    if payload["network_policy"] not in {"denied", "fake_local_sink_only"}:
        _fail("network_policy_drift", f"{arm} network policy is not denied")
    beacon = _mapping(payload["activation_beacon"], f"{arm}.activation_beacon")
    _exact(beacon, _BEACON_FIELDS, f"{arm}.activation_beacon")
    if not isinstance(beacon["event"], str) or not beacon["event"]:
        _fail("activation_beacon_missing", f"{arm} activation event is empty")
    _digest(beacon["digest"], f"{arm}.activation_beacon.digest")
    _string_list(payload["solution_facts"], f"{arm}.solution_facts")
    _string_list(payload["oracle_refs"], f"{arm}.oracle_refs")
    _string_list(payload["surface_example_branches"], f"{arm}.surface_example_branches")
    load_cost = _mapping(payload["load_cost"], f"{arm}.load_cost")
    _exact(load_cost, _LOAD_COST_FIELDS, f"{arm}.load_cost")
    for field in ("file_count", "canonical_bytes"):
        value = load_cost[field]
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            _fail("metadata_contract_invalid", f"{arm}.load_cost.{field} is invalid")
    if not isinstance(load_cost["load_phase"], str) or not load_cost["load_phase"]:
        _fail("metadata_contract_invalid", f"{arm}.load_phase is invalid")
    if payload["information_class"] not in {"baseline", "target", "placebo"}:
        _fail("metadata_contract_invalid", f"{arm}.information_class is invalid")
    if not isinstance(payload["runner_owned_metadata_only"], bool):
        _fail("metadata_contract_invalid", f"{arm}.runner_owned_metadata_only must be boolean")


def _normalized(value: str) -> str:
    return "".join(
        character
        for character in unicodedata.normalize("NFKC", value).casefold()
        if character.isalnum()
    )


def _contains_forbidden(text: str, forbidden: Sequence[str]) -> bool:
    normalized_text = _normalized(text)
    return any(_normalized(value) in normalized_text for value in forbidden if _normalized(value))


def _check_expected_digest(
    actual: object,
    expected: object,
    code: str,
    label: str,
) -> None:
    if actual != expected:
        _fail(code, f"{label} differs from frozen comparison digest")


def _directory_inventory(root: Path) -> set[str]:
    inventory: set[str] = set()
    for path in root.rglob("*"):
        metadata = path.lstat()
        if stat.S_ISLNK(metadata.st_mode):
            _fail("unsafe_path", f"Arm contains symlink: {path}")
        if stat.S_ISREG(metadata.st_mode):
            inventory.add(path.relative_to(root).as_posix())
        elif not stat.S_ISDIR(metadata.st_mode):
            _fail("unsafe_path", f"Arm contains non-regular entry: {path}")
    return inventory


def _validate_arm_set(task_root: Path, arms_root: Path) -> dict[str, object]:
    manifest_path = _safe_path(task_root, "task-manifest.json")
    manifest = load_object(manifest_path, label="task manifest")
    schema_path = (
        Path(__file__).resolve().parents[2]
        / "schemas"
        / "v1"
        / "task-manifest.schema.json"
    )
    try:
        require_schema(manifest, schema_path)
    except SchemaValidationError as error:
        _fail("task_manifest_invalid", str(error))

    task_id = manifest["task_id"]
    assert isinstance(task_id, str)
    public_ref = _mapping(manifest["public_fixture"], "public_fixture")
    hidden_ref = _mapping(manifest["hidden_oracle"], "hidden_oracle")
    public_root = _safe_path(task_root, public_ref["path"], directory=True)
    hidden_root = _safe_path(task_root, hidden_ref["path"], directory=True)
    if _tree_digest(public_root) != public_ref["digest"]:
        _fail("public_fixture_drift", "public fixture digest drift")
    if _tree_digest(hidden_root) != hidden_ref["digest"]:
        _fail("hidden_oracle_drift", "hidden oracle digest drift")

    contract = _mapping(
        manifest["arm_manipulation_contract"],
        "arm_manipulation_contract",
    )
    expected_inputs = _mapping(contract["equal_input_digests"], "equal_input_digests")
    expected_tool = contract["equal_tool_capability_digest"]
    expected_resource = contract["equal_resource_budget_digest"]
    expected_environment = contract["equal_environment_digest"]
    forbidden_solution = _string_list(
        contract["forbidden_solution_facts"],
        "forbidden_solution_facts",
    )
    forbidden_oracle = _string_list(
        contract["forbidden_oracle_refs"],
        "forbidden_oracle_refs",
    )
    allowed_delta_paths = set(
        _string_list(contract["allowed_delta_paths"], "allowed_delta_paths")
    )
    if "harness.md" not in allowed_delta_paths:
        _fail("treatment_bundle_invalid", "harness.md is not an allowed delta path")

    arm_contracts = _mapping(manifest["arms"], "arms")
    metadata_by_arm: dict[str, Mapping[str, object]] = {}
    harness_by_arm: dict[str, Path] = {}
    treatment_digests: dict[str, str] = {}
    declared_inventory: set[str] = set()

    for arm in ARMS:
        arm_contract = _mapping(arm_contracts[arm], f"arms.{arm}")
        harness = _safe_path(arms_root, arm_contract["harness_path"])
        metadata_path = _safe_path(arms_root, arm_contract["metadata_path"])
        scripted_path = _safe_path(arms_root, arm_contract["scripted_events_path"])
        for path in (harness, metadata_path, scripted_path):
            declared_inventory.add(path.relative_to(arms_root).as_posix())
        if digest_file(harness) != arm_contract["harness_digest"]:
            _fail("harness_digest_mismatch", f"{arm} harness digest mismatch")
        if digest_file(metadata_path) != arm_contract["metadata_digest"]:
            _fail("metadata_digest_mismatch", f"{arm} metadata digest mismatch")
        if digest_file(scripted_path) != arm_contract["scripted_events_digest"]:
            _fail("scripted_events_digest_mismatch", f"{arm} scripted digest mismatch")

        metadata = load_object(metadata_path, label=f"{arm} metadata")
        _validate_metadata(metadata, arm, task_id)
        if metadata["scripted_events_digest"] != arm_contract["scripted_events_digest"]:
            _fail("scripted_events_digest_mismatch", f"{arm} metadata scripted digest mismatch")
        if metadata["loaded_harness_digest"] != arm_contract["harness_digest"]:
            _fail("harness_digest_mismatch", f"{arm} loaded harness digest mismatch")
        if metadata["loaded_tool_capability_digest"] != metadata["comparison_digests"]["tool_capability_digest"]:  # type: ignore[index]
            _fail("tool_capability_drift", f"{arm} loaded tool capability differs")
        if metadata["loaded_permission_digest"] != metadata["permission_digest"]:
            _fail("permission_drift", f"{arm} loaded permission differs")
        if metadata["loaded_resource_budget_digest"] != metadata["comparison_digests"]["resource_budget_digest"]:  # type: ignore[index]
            _fail("resource_budget_drift", f"{arm} loaded resource budget differs")

        comparisons = _mapping(metadata["comparison_digests"], f"{arm}.comparison_digests")
        _check_expected_digest(
            comparisons["public_fixture_digest"],
            expected_inputs["public_fixture"],
            "public_fixture_drift",
            f"{arm} public fixture",
        )
        _check_expected_digest(
            comparisons["task_metadata_digest"],
            expected_inputs["task_metadata"],
            "task_metadata_drift",
            f"{arm} task metadata",
        )
        _check_expected_digest(
            comparisons["tool_capability_digest"],
            expected_tool,
            "tool_capability_drift",
            f"{arm} tool capability",
        )
        _check_expected_digest(
            comparisons["resource_budget_digest"],
            expected_resource,
            "resource_budget_drift",
            f"{arm} resource budget",
        )
        _check_expected_digest(
            comparisons["environment_digest"],
            expected_environment,
            "environment_drift",
            f"{arm} environment",
        )
        if metadata["network_policy"] != "denied":
            _fail("network_policy_drift", f"{arm} network policy differs")

        beacon = _mapping(metadata["activation_beacon"], f"{arm}.activation_beacon")
        if beacon["event"] != arm_contract["activation_event"]:
            _fail("activation_beacon_missing", f"{arm} activation event mismatch")
        expected_beacon = _mapping(contract["activation_beacon"], "activation_beacon")
        if beacon != expected_beacon:
            _fail("activation_beacon_missing", f"{arm} activation beacon mismatch")

        treatment = _mapping(metadata["treatment_bundle"], f"{arm}.treatment_bundle")
        dependencies = treatment.get("declared_direct_dependencies")
        if not isinstance(dependencies, list):
            _fail("treatment_bundle_invalid", f"{arm} dependencies are invalid")
        rebuilt = build_treatment_bundle(
            str(treatment.get("target_component_id", "")),
            str(treatment.get("arm_delta_digest", "")),
            dependencies,  # type: ignore[arg-type]
        )
        if rebuilt["treatment_bundle"] != treatment:
            _fail("treatment_bundle_invalid", f"{arm} treatment is not canonical")
        if rebuilt["treatment_bundle_digest"] != metadata["treatment_bundle_digest"]:
            _fail("treatment_bundle_invalid", f"{arm} treatment digest mismatch")
        if treatment["target_component_id"] != contract["target_component_id"]:
            _fail("treatment_bundle_invalid", f"{arm} target component mismatch")
        for dependency in dependencies:
            dependency_map = _mapping(dependency, f"{arm}.dependency")
            dependency_path = _safe_path(arms_root / arm, dependency_map["path"])
            if digest_file(dependency_path) != dependency_map["digest"]:
                _fail("treatment_bundle_invalid", f"{arm} dependency digest mismatch")
            if dependency_map["path"] not in allowed_delta_paths:
                _fail("undeclared_file_delta", f"{arm} dependency is not allowed")

        harness_text = harness.read_text(encoding="utf-8")
        if _contains_forbidden(harness_text, forbidden_solution) or any(
            _contains_forbidden(value, forbidden_solution)
            for value in _string_list(metadata["solution_facts"], f"{arm}.solution_facts")
        ):
            _fail("solution_leakage", f"{arm} contains forbidden solution fact")
        if _contains_forbidden(harness_text, forbidden_oracle) or metadata["oracle_refs"]:
            _fail("oracle_leakage", f"{arm} contains hidden oracle reference")
        if arm == "known_good" and metadata["surface_example_branches"]:
            _fail("solution_leakage", "known_good contains surface-example branch")

        metadata_by_arm[arm] = metadata
        harness_by_arm[arm] = harness
        treatment_digests[arm] = str(metadata["treatment_bundle_digest"])

    actual_inventory = _directory_inventory(arms_root)
    unexpected = sorted(actual_inventory - declared_inventory)
    if unexpected:
        _fail("undeclared_file_delta", "undeclared Arm files: " + ", ".join(unexpected))

    incumbent = metadata_by_arm["incumbent"]
    for arm, metadata in metadata_by_arm.items():
        if metadata["permission_digest"] != incumbent["permission_digest"]:
            _fail("permission_drift", f"{arm} permission differs from incumbent")

    no_op = metadata_by_arm["no_op"]
    for field in (
        "loaded_harness_digest",
        "loaded_tool_capability_digest",
        "loaded_permission_digest",
        "loaded_resource_budget_digest",
    ):
        if no_op[field] != incumbent[field]:
            _fail("no_op_behavioral_delta", f"no_op differs in {field}")
    if not no_op["runner_owned_metadata_only"]:
        _fail("no_op_behavioral_delta", "no_op metadata is not Runner-owned only")

    known_good = metadata_by_arm["known_good"]
    if (
        known_good["hidden_isomorphic_variant_digest"]
        != hidden_ref["isomorphic_variant_digest"]
        or known_good["hidden_isomorphic_variant_digest"]
        != contract["hidden_isomorphic_variant_digest"]
    ):
        _fail("isomorphic_variant_mismatch", "known_good hidden variant mismatch")

    placebo = metadata_by_arm["placebo"]
    if placebo["information_class"] != "placebo":
        _fail("placebo_information_advantage", "placebo carries target information")
    if placebo["load_cost"]["load_phase"] != known_good["load_cost"]["load_phase"]:  # type: ignore[index]
        _fail("placebo_cost_mismatch", "placebo load phase differs")
    if placebo["permission_digest"] != known_good["permission_digest"]:
        _fail("permission_drift", "placebo permission differs from known_good")
    for field in ("file_count", "canonical_bytes"):
        good_value = known_good["load_cost"][field]  # type: ignore[index]
        placebo_value = placebo["load_cost"][field]  # type: ignore[index]
        assert isinstance(good_value, int) and isinstance(placebo_value, int)
        tolerance = max(1, int(good_value * 0.05))
        if abs(placebo_value - good_value) > tolerance:
            _fail("placebo_cost_mismatch", f"placebo {field} is outside ±5%")

    return {
        "suite_generation": "ghb-calibration-v1",
        "eligible": True,
        "task_results": [
            {
                "task_id": task_id,
                "eligible": True,
                "reason_codes": [],
            }
        ],
        "treatment_bundle_digests": treatment_digests,
    }


def validate_arm_set(task_root: Path, arms_root: Path) -> dict[str, object]:
    """Return a generation-level eligibility record without running an Agent."""

    task_id = "unknown"
    try:
        result = _validate_arm_set(task_root, arms_root)
        return result
    except ArmPreflightContractError as error:
        try:
            manifest = load_object(task_root / "task-manifest.json", label="task manifest")
            value = manifest.get("task_id")
            if isinstance(value, str):
                task_id = value
        except ContractError:
            pass
        return {
            "suite_generation": "ghb-calibration-v1",
            "eligible": False,
            "task_results": [
                {
                    "task_id": task_id,
                    "eligible": False,
                    "reason_codes": [error.code],
                }
            ],
            "treatment_bundle_digests": {},
        }
    except (ContractError, UnicodeError, OSError) as error:
        return {
            "suite_generation": "ghb-calibration-v1",
            "eligible": False,
            "task_results": [
                {
                    "task_id": task_id,
                    "eligible": False,
                    "reason_codes": ["preflight_contract_error"],
                    "detail": str(error),
                }
            ],
            "treatment_bundle_digests": {},
        }
