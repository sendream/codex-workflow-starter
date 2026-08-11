"""Zero-model checks for a frozen Stage-D model route.

Route readiness is deliberately weaker than authorization: it proves that a
candidate route can be described and that the host can construct the expected
sandbox command.  It may run Codex's local sandbox helper for a zero-model
credential probe, but never starts a model, creates a Trial, or contacts a
provider.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import socket
import stat
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Sequence

from .auth_metadata import AuthMetadataError, read_auth_metadata
from .auth_route import (
    AuthRouteError,
    build_historical_e3_auth_route_contract_v1,
    validate_historical_e3_auth_route_contract_v1,
)
from .codex_bridge import (
    BridgeError,
    build_codex_argv,
    digest_codex_binary,
    digest_codex_home,
    validate_codex_exec_argv,
    validate_live_bridge_argv,
    validate_provider_home_shape,
)
from .network_policy import (
    NetworkPolicyError,
    network_policy_digest,
    network_policy_record,
    validate_network_policy_record,
)
from .egress_guard import (
    EgressGuardError,
    egress_guard_digest,
    egress_guard_record,
    validate_egress_guard_record,
)
from .egress_receipt import EgressReceiptError, open_safe_directory
from .generation_contract import (
    E3_SOL_HIGH_GENERATION,
    SOL_HIGH_MODEL,
    SOL_HIGH_REASONING_EFFORT,
    validate_generation_name,
)
from .sandbox_runtime import (
    SandboxError,
    build_sandbox_argv,
    run_credential_boundary_probe,
    sandbox_available,
)


_MODEL = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{1,127}$")
_GENERATION = re.compile(r"^ghb-stage-d-g10-[a-z0-9][a-z0-9-]{2,95}$")
_EFFORTS = frozenset({"low", "medium", "high", "xhigh", "max"})
ROUTE_READINESS_CHECKS = frozenset(
    {
        "generation_shape",
        "model_shape",
        "effort_shape",
        "executable",
        "codex_home",
        "home_shape",
        "home_digest",
        "configuration",
        "node_runtime",
        "workspace",
        "argv_shape",
        "argv_runtime",
        "argv_route",
        "auth_metadata",
        "auth_route",
        "auth_route_cross_layer",
        "network_policy_v2",
        "egress_guard_v2",
        "sandbox_contract",
        "binary_digest",
        "credential_boundary",
    }
)
_HISTORICAL_ROUTE_READINESS_FIELDS = frozenset(
    {
        "record_type",
        "experiment_generation",
        "model",
        "reasoning_effort",
        "auth_metadata_digest",
        "auth_route_contract_digest",
        "network_policy_digest",
        "egress_guard_digest",
        "passed",
        "checks",
        "failure_code",
        "model_call_count",
        "digest",
    }
)
_DORMANT_E4_ROUTE_READINESS_FIELDS = _HISTORICAL_ROUTE_READINESS_FIELDS | {
    "schema_version"
}
_SHA256 = re.compile(r"^sha256:[0-9a-f]{64}$")
_E4_SOL_HIGH_GENERATION = "ghb-stage-d-g10-gpt-5p6-sol-high-e4"


@dataclass(frozen=True, slots=True)
class _RuntimePathBinding:
    path: Path
    kind: str
    identity: tuple[int, int, int, int]


def _bind_runtime_directory(path: Path) -> _RuntimePathBinding | None:
    descriptor = -1
    try:
        descriptor, _ = open_safe_directory(path)
        value = os.fstat(descriptor)
        if not stat.S_ISDIR(value.st_mode):
            return None
        return _RuntimePathBinding(
            path=path,
            kind="directory",
            identity=(value.st_dev, value.st_ino, value.st_mode, value.st_nlink),
        )
    except (EgressReceiptError, OSError, TypeError, ValueError):
        return None
    finally:
        if descriptor >= 0:
            os.close(descriptor)


def _bind_runtime_executable(path: Path) -> _RuntimePathBinding | None:
    parent_fd = -1
    descriptor = -1
    try:
        if type(path) is not type(Path()) or not path.is_absolute() or path.name in {"", ".", ".."}:
            return None
        parent_fd, _ = open_safe_directory(path.parent)
        descriptor = os.open(
            path.name,
            os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC,
            dir_fd=parent_fd,
        )
        value = os.fstat(descriptor)
        if (
            not stat.S_ISREG(value.st_mode)
            or value.st_nlink != 1
            or value.st_mode & 0o111 == 0
        ):
            return None
        return _RuntimePathBinding(
            path=path,
            kind="executable",
            identity=(value.st_dev, value.st_ino, value.st_mode, value.st_nlink),
        )
    except (EgressReceiptError, OSError, TypeError, ValueError):
        return None
    finally:
        if descriptor >= 0:
            os.close(descriptor)
        if parent_fd >= 0:
            os.close(parent_fd)


def _runtime_binding_is_current(binding: _RuntimePathBinding | None) -> bool:
    if binding is None:
        return False
    rebound = (
        _bind_runtime_executable(binding.path)
        if binding.kind == "executable"
        else _bind_runtime_directory(binding.path)
    )
    return rebound is not None and rebound.identity == binding.identity


def _digest(value: object) -> str:
    payload = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def _validate_pure_route_readiness(
    value: object,
    *,
    record_type: str,
    schema_version: int | None,
    generation: str,
) -> dict[str, object]:
    """Validate one exact-builtins readiness record without host probes."""

    fields = (
        _HISTORICAL_ROUTE_READINESS_FIELDS
        if schema_version is None
        else _DORMANT_E4_ROUTE_READINESS_FIELDS
    )
    if type(value) is not dict or set(value) != fields:
        raise ValueError("route readiness record is invalid")
    result = dict(value)
    expected: dict[str, object] = {
        "record_type": record_type,
        "experiment_generation": generation,
        "model": SOL_HIGH_MODEL,
        "reasoning_effort": SOL_HIGH_REASONING_EFFORT,
        "model_call_count": 0,
    }
    if schema_version is not None:
        expected["schema_version"] = schema_version
    if any(
        type(result[field]) is not type(expected_value)
        or result[field] != expected_value
        for field, expected_value in expected.items()
    ):
        raise ValueError("route readiness record is invalid")
    for field in ("digest",):
        if type(result[field]) is not str or _SHA256.fullmatch(result[field]) is None:
            raise ValueError("route readiness record is invalid")
    checks = result["checks"]
    if (
        type(checks) is not dict
        or set(checks) != ROUTE_READINESS_CHECKS
        or any(type(key) is not str for key in checks)
        or any(type(item) is not bool for item in checks.values())
    ):
        raise ValueError("route readiness record is invalid")
    digest_checks = {
        "auth_metadata_digest": "auth_metadata",
        "auth_route_contract_digest": "auth_route",
        "network_policy_digest": "network_policy_v2",
        "egress_guard_digest": "egress_guard_v2",
    }
    for field, check in digest_checks.items():
        candidate = result[field]
        if candidate is not None and (
            type(candidate) is not str or _SHA256.fullmatch(candidate) is None
        ):
            raise ValueError("route readiness record is invalid")
        if (candidate is not None) is not (checks[check] is True):
            raise ValueError("route readiness record is invalid")
    derived_failure_code = _failure_code(checks)
    derived_passed = derived_failure_code is None and all(checks.values())
    if (
        type(result["passed"]) is not bool
        or result["passed"] is not derived_passed
        or result["failure_code"] != derived_failure_code
    ):
        raise ValueError("route readiness record is invalid")
    body = dict(result)
    supplied = body.pop("digest")
    if supplied != _digest(body):
        raise ValueError("route readiness record is invalid")
    result["checks"] = dict(checks)
    return result


def validate_dormant_e4_route_readiness(value: object) -> dict[str, object]:
    """Validate e4 readiness v3 without admitting or probing a live route."""

    return _validate_pure_route_readiness(
        value,
        record_type="stage-d-route-readiness-v3",
        schema_version=3,
        generation=_E4_SOL_HIGH_GENERATION,
    )


def validate_e4_route_readiness_v3(value: object) -> dict[str, object]:
    """Validate only the explicit e4 route-readiness v3 candidate."""

    return validate_dormant_e4_route_readiness(value)


def validate_dormant_e4_route_readiness_runtime(
    value: object,
    *,
    expected_auth_route_contract_digest: object,
    expected_network_policy_digest: object,
    expected_egress_guard_digest: object,
) -> dict[str, object]:
    """Require a passing zero-model v3 record bound to caller-owned digests."""

    expected = {
        "auth_route_contract_digest": expected_auth_route_contract_digest,
        "network_policy_digest": expected_network_policy_digest,
        "egress_guard_digest": expected_egress_guard_digest,
    }
    if any(type(item) is not str or _SHA256.fullmatch(item) is None for item in expected.values()):
        raise ValueError("dormant e4 runtime readiness binding is invalid")
    result = validate_dormant_e4_route_readiness(value)
    if result["passed"] is not True or any(
        result[field] != digest for field, digest in expected.items()
    ):
        raise ValueError("dormant e4 runtime readiness binding drifted")
    return result


def parse_historical_route_readiness(value: object) -> dict[str, object]:
    """Parse e3 readiness v2 for audit use only."""

    return _validate_pure_route_readiness(
        value,
        record_type="stage-d-route-readiness-v2",
        schema_version=None,
        generation=E3_SOL_HIGH_GENERATION,
    )


@dataclass(frozen=True, slots=True)
class RouteReadiness:
    experiment_generation: str
    model: str
    reasoning_effort: str
    auth_metadata_digest: str | None
    auth_route_contract_digest: str | None
    network_policy_digest: str | None
    egress_guard_digest: str | None
    passed: bool
    checks: Mapping[str, bool]
    failure_code: str | None
    digest: str
    model_call_count: int = 0

    def __post_init__(self) -> None:
        if not isinstance(self.experiment_generation, str) or not self.experiment_generation:
            raise ValueError("readiness generation must be non-empty")
        if not isinstance(self.model, str) or not self.model:
            raise ValueError("readiness model must be non-empty")
        if self.reasoning_effort not in _EFFORTS:
            raise ValueError("readiness effort is invalid")
        if type(self.passed) is not bool:
            raise ValueError("readiness passed must be boolean")
        if not isinstance(self.checks, Mapping) or not self.checks:
            raise ValueError("readiness checks must be a non-empty mapping")
        if set(self.checks) != ROUTE_READINESS_CHECKS:
            raise ValueError("readiness checks are not closed")
        if any(type(value) is not bool for value in self.checks.values()):
            raise ValueError("readiness checks must be boolean")
        if self.passed and self.failure_code is not None:
            raise ValueError("passed readiness cannot have a failure code")
        if not self.passed and (not isinstance(self.failure_code, str) or not self.failure_code):
            raise ValueError("failed readiness requires a failure code")
        if type(self.model_call_count) is not int or self.model_call_count != 0:
            raise ValueError("route readiness must be zero-model")
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", self.digest):
            raise ValueError("readiness digest is invalid")
        for value in (
            self.auth_metadata_digest,
            self.auth_route_contract_digest,
            self.network_policy_digest,
            self.egress_guard_digest,
        ):
            if value is not None and re.fullmatch(r"sha256:[0-9a-f]{64}", value) is None:
                raise ValueError("readiness binding digest is invalid")
        if self.passed and any(
            value is None
            for value in (
                self.auth_metadata_digest,
                self.auth_route_contract_digest,
                self.network_policy_digest,
                self.egress_guard_digest,
            )
        ):
            raise ValueError("passed readiness requires complete route bindings")


def _route_value(argv: Sequence[str], flag: str) -> str | None:
    positions = [index for index, value in enumerate(argv) if value == flag]
    if len(positions) != 1:
        return None
    position = positions[0]
    if position + 1 >= len(argv):
        return None
    value = argv[position + 1]
    return value if isinstance(value, str) and value else None


def _failure_code(checks: Mapping[str, bool]) -> str | None:
    priorities = (
        ("generation_shape", "generation_invalid"),
        ("model_shape", "route_invalid"),
        ("effort_shape", "route_invalid"),
        ("executable", "executable_missing"),
        ("codex_home", "codex_home_missing"),
        ("home_shape", "codex_home_shape_invalid"),
        ("home_digest", "home_digest_unavailable"),
        ("workspace", "workspace_missing"),
        ("argv_shape", "argv_invalid"),
        ("argv_runtime", "argv_runtime_mismatch"),
        ("argv_route", "argv_route_mismatch"),
        ("auth_metadata", "auth_metadata_invalid"),
        ("auth_route", "auth_route_invalid"),
        ("auth_route_cross_layer", "auth_route_cross_layer_mismatch"),
        ("configuration", "configuration_unavailable"),
        ("node_runtime", "node_runtime_unavailable"),
        ("network_policy_v2", "network_policy_invalid"),
        ("egress_guard_v2", "egress_guard_invalid"),
        ("binary_digest", "binary_digest_unavailable"),
        ("sandbox_contract", "sandbox_unavailable"),
        ("credential_boundary", "credential_boundary_unproven"),
    )
    for key, code in priorities:
        if checks.get(key) is False:
            return code
    return None


def check_route_readiness(
    *,
    executable: Path,
    codex_home: Path,
    model: str,
    reasoning_effort: str,
    experiment_generation: str,
    approved_argv: Sequence[str],
    workspace: Path,
) -> RouteReadiness:
    """Check a route without starting a model or creating Trial state."""

    checks: dict[str, bool] = {
        "generation_shape": False,
        "model_shape": bool(
            isinstance(model, str)
            and _MODEL.fullmatch(model) is not None
            and "latest" not in model.lower()
            and model == SOL_HIGH_MODEL
        ),
        "effort_shape": reasoning_effort in _EFFORTS and reasoning_effort == SOL_HIGH_REASONING_EFFORT,
        "executable": False,
        "codex_home": False,
        "home_shape": False,
        "workspace": False,
        "argv_route": False,
        "argv_shape": False,
        "argv_runtime": False,
        "auth_metadata": False,
        "auth_route": False,
        "auth_route_cross_layer": False,
        "network_policy_v2": False,
        "egress_guard_v2": False,
        "sandbox_contract": False,
        "binary_digest": False,
        "home_digest": False,
        "configuration": False,
        "node_runtime": False,
        "credential_boundary": False,
    }
    executable = Path(executable)
    codex_home = Path(codex_home)
    workspace = Path(workspace)
    executable_binding = _bind_runtime_executable(executable)
    home_binding = _bind_runtime_directory(codex_home)
    workspace_binding = _bind_runtime_directory(workspace)
    try:
        validate_generation_name(experiment_generation)
        checks["generation_shape"] = experiment_generation == E3_SOL_HIGH_GENERATION
    except ValueError:
        checks["generation_shape"] = False
    checks["executable"] = executable_binding is not None
    checks["codex_home"] = home_binding is not None
    checks["workspace"] = workspace_binding is not None
    argv_runtime = None
    safe_argv: tuple[str, ...] | None = None
    if type(approved_argv) in {list, tuple}:
        candidate_argv = tuple(approved_argv)
        if all(type(item) is str and bool(item) for item in candidate_argv):
            safe_argv = candidate_argv
    if safe_argv is not None:
        try:
            expected_entrypoint = Path(__file__).resolve().parent / "codex_bridge.py"
            argv_runtime = validate_live_bridge_argv(
                safe_argv,
                approved_executable=safe_argv[0],
                expected_entrypoint=expected_entrypoint,
                strict_route=False,
            )
            checks["argv_shape"] = True
        except (BridgeError, IndexError):
            checks["argv_shape"] = False
        argv_model = _route_value(safe_argv, "--model")
        argv_effort = _route_value(safe_argv, "--reasoning-effort")
        checks["argv_route"] = checks["argv_shape"] and (
            argv_model == model
            and argv_effort == reasoning_effort
            and "latest" not in str(argv_model).lower()
        )
        if argv_runtime is not None:
            checks["argv_runtime"] = (
                argv_runtime.codex_executable == str(executable)
                and argv_runtime.codex_home == str(codex_home)
                and argv_runtime.experiment_generation == experiment_generation
            )
    actual_binary_digest: str | None = None
    if checks["executable"]:
        try:
            actual_binary_digest = digest_codex_binary(executable)
            checks["binary_digest"] = bool(actual_binary_digest)
        except (OSError, ValueError):
            checks["binary_digest"] = False
    if checks["argv_runtime"] and argv_runtime is not None and actual_binary_digest is not None:
        checks["binary_digest"] = checks["binary_digest"] and (
            argv_runtime.codex_binary_digest == actual_binary_digest
        )
    actual_home_digest: str | None = None
    if checks["codex_home"]:
        try:
            validate_provider_home_shape(codex_home)
            checks["home_shape"] = True
            actual_home_digest = digest_codex_home(codex_home)
            checks["home_digest"] = bool(actual_home_digest)
        except (OSError, ValueError):
            checks["home_shape"] = False
            checks["home_digest"] = False
    auth_metadata: dict[str, object] | None = None
    route_contract: dict[str, object] | None = None
    policy_digest_value: str | None = None
    guard_digest_value: str | None = None
    if checks["home_digest"] and actual_home_digest is not None:
        try:
            auth_metadata = read_auth_metadata(
                codex_home,
                provider_home_digest=actual_home_digest,
                codex_home_digest=actual_home_digest,
            )
            checks["auth_metadata"] = True
        except AuthMetadataError:
            checks["auth_metadata"] = False
    if checks["auth_metadata"] and auth_metadata is not None and argv_runtime is not None:
        try:
            route_contract = validate_historical_e3_auth_route_contract_v1(
                build_historical_e3_auth_route_contract_v1(
                    provider_id=argv_runtime.provider_id,
                    endpoint_contract_digest=argv_runtime.endpoint_contract_digest,
                    auth_metadata=auth_metadata,
                    provider_home_digest=actual_home_digest,
                )
            )
            checks["auth_route"] = True
        except AuthRouteError:
            checks["auth_route"] = False
    if route_contract is not None and argv_runtime is not None:
        checks["auth_route_cross_layer"] = all(
            (
                argv_runtime.experiment_generation == route_contract["experiment_generation"],
                argv_runtime.provider_id == route_contract["provider_id"],
                argv_runtime.endpoint_contract_digest == route_contract["endpoint_contract_digest"],
                argv_runtime.auth_mode == route_contract["auth_mode"],
                argv_runtime.auth_metadata_digest == route_contract["auth_metadata_digest"],
                argv_runtime.codex_home_digest == actual_home_digest,
                argv_runtime.provider_home_digest == route_contract["provider_home_digest"],
                argv_runtime.connect_host == route_contract["connect_host"],
                argv_runtime.connect_port == route_contract["connect_port"],
                argv_runtime.sni_host == route_contract["sni_host"],
                argv_runtime.path_observation == route_contract["path_observation"],
                argv_runtime.path_enforced is route_contract["path_enforced"],
                argv_runtime.credential_material == route_contract["credential_material"],
                argv_runtime.auth_route_contract_digest == route_contract["self_digest"],
            )
        )
    if checks["auth_route_cross_layer"] and route_contract is not None:
        try:
            inner_argv = build_codex_argv(
                codex_executable=str(executable),
                codex_home=codex_home,
                schema_path=Path("/tmp/ghb-stage-d-readiness-schema.json"),
                output_path=Path("/tmp/ghb-stage-d-readiness-output.json"),
                auth_route_contract=route_contract,
                model=model,
                reasoning_effort=reasoning_effort,
            )
            validate_codex_exec_argv(
                inner_argv,
                auth_route_contract=route_contract,
                expected_codex_home=codex_home,
            )
            policy = network_policy_record(auth_route_contract=route_contract)
            validate_network_policy_record(
                policy, auth_route_contract=route_contract
            )
            policy_digest_value = network_policy_digest(policy)
            checks["network_policy_v2"] = True
        except (BridgeError, NetworkPolicyError, OSError, ValueError):
            checks["network_policy_v2"] = False
        try:
            guard_record = egress_guard_record(auth_route_contract=route_contract)
            validate_egress_guard_record(
                guard_record, auth_route_contract=route_contract
            )
            guard_digest_value = egress_guard_digest(guard_record)
            checks["egress_guard_v2"] = (
                guard_digest_value == guard_record["self_digest"]
            )
        except (EgressGuardError, TypeError, ValueError):
            checks["egress_guard_v2"] = False
    # Codex Home is the bound configuration root for the zero-model gate.  A
    # Node shebang additionally requires a visible executable Node runtime;
    # non-Node test executables intentionally do not invent that dependency.
    checks["configuration"] = checks["home_digest"] and checks["auth_metadata"]
    requires_node = False
    if checks["executable"]:
        try:
            with executable.open("rb") as stream:
                first_line = stream.read(256).splitlines()[0]
            requires_node = b"node" in first_line.lower() or executable.suffix in {".js", ".mjs", ".cjs"}
        except (OSError, IndexError):
            requires_node = False
    node_path = shutil.which("node") if requires_node else None
    checks["node_runtime"] = not requires_node or bool(
        node_path
        and Path(node_path).is_file()
        and os.access(node_path, os.X_OK)
    )
    checks["executable"] = checks["executable"] and _runtime_binding_is_current(
        executable_binding
    )
    checks["codex_home"] = checks["codex_home"] and _runtime_binding_is_current(
        home_binding
    )
    checks["workspace"] = checks["workspace"] and _runtime_binding_is_current(
        workspace_binding
    )
    if all(
        checks[key]
        for key in (
            "generation_shape",
            "model_shape",
            "effort_shape",
            "executable",
            "codex_home",
            "home_shape",
            "home_digest",
            "workspace",
            "argv_shape",
            "argv_runtime",
            "argv_route",
            "auth_metadata",
            "auth_route",
            "auth_route_cross_layer",
            "network_policy_v2",
            "egress_guard_v2",
            "node_runtime",
        )
    ):
        try:
            checks["credential_boundary"] = run_credential_boundary_probe(
                executable,
            ).passed
        except (SandboxError, OSError, ValueError):
            checks["credential_boundary"] = False
    if (
        checks["executable"]
        and checks["codex_home"]
        and checks["argv_runtime"]
        and checks["auth_route_cross_layer"]
        and checks["network_policy_v2"]
        and checks["egress_guard_v2"]
        and route_contract is not None
        and guard_digest_value is not None
        and checks["workspace"]
        and sandbox_available()
    ):
        try:
            # Construct only; do not execute.  This validates the same bounded
            # command shape used by the live adapter without a provider call.
            # The readiness check constructs the same live argv with a fresh
            # local Unix socket.  It never starts a guard or opens a network
            # connection; the socket only proves that the mount/proxy shape is
            # closed and source-independent.
            with tempfile.TemporaryDirectory(prefix="ghb-readiness-egress-") as raw:
                socket_path = Path(raw) / "guard.sock"
                with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as listener:
                    listener.bind(str(socket_path))
                    build_sandbox_argv(
                        safe_argv,
                        workspace=workspace,
                        egress_guard={
                            "record_type": "stage_d_egress_guard_v2",
                            "socket_path": str(socket_path),
                            "proxy_port": 18080,
                            "auth_route_contract_digest": route_contract[
                                "self_digest"
                            ],
                            "digest": guard_digest_value,
                        },
                    )
            checks["sandbox_contract"] = True
        except (SandboxError, OSError):
            checks["sandbox_contract"] = False
    checks["executable"] = checks["executable"] and _runtime_binding_is_current(
        executable_binding
    )
    checks["codex_home"] = checks["codex_home"] and _runtime_binding_is_current(
        home_binding
    )
    checks["workspace"] = checks["workspace"] and _runtime_binding_is_current(
        workspace_binding
    )
    failure_code = _failure_code(checks)
    passed = failure_code is None and all(checks.values())
    body = {
        "record_type": "stage-d-route-readiness-v2",
        "experiment_generation": experiment_generation,
        "model": model,
        "reasoning_effort": reasoning_effort,
        "auth_metadata_digest": (
            auth_metadata["auth_metadata_digest"] if auth_metadata is not None else None
        ),
        "auth_route_contract_digest": (
            route_contract["self_digest"] if route_contract is not None else None
        ),
        "network_policy_digest": policy_digest_value,
        "egress_guard_digest": guard_digest_value,
        "passed": passed,
        "checks": dict(sorted(checks.items())),
        "failure_code": failure_code,
        "model_call_count": 0,
    }
    return RouteReadiness(
        experiment_generation=experiment_generation,
        model=model,
        reasoning_effort=reasoning_effort,
        auth_metadata_digest=body["auth_metadata_digest"],  # type: ignore[arg-type]
        auth_route_contract_digest=body["auth_route_contract_digest"],  # type: ignore[arg-type]
        network_policy_digest=policy_digest_value,
        egress_guard_digest=guard_digest_value,
        passed=passed,
        checks=body["checks"],  # type: ignore[arg-type]
        failure_code=failure_code,
        digest=_digest(body),
        model_call_count=0,
    )


def write_readiness_report(root: Path, readiness: RouteReadiness) -> Path:
    """Write one canonical report in a dedicated non-Trial directory."""

    root = Path(root)
    if root.exists():
        raise FileExistsError("readiness root must be new")
    root.mkdir(parents=True)
    body = {
        "record_type": "stage-d-route-readiness-v2",
        "experiment_generation": readiness.experiment_generation,
        "model": readiness.model,
        "reasoning_effort": readiness.reasoning_effort,
        "auth_metadata_digest": readiness.auth_metadata_digest,
        "auth_route_contract_digest": readiness.auth_route_contract_digest,
        "network_policy_digest": readiness.network_policy_digest,
        "egress_guard_digest": readiness.egress_guard_digest,
        "passed": readiness.passed,
        "checks": dict(sorted(readiness.checks.items())),
        "failure_code": readiness.failure_code,
        "model_call_count": readiness.model_call_count,
        "digest": readiness.digest,
    }
    path = root / "readiness-report.json"
    path.write_text(
        json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False),
        encoding="utf-8",
    )
    return path


__all__ = [
    "ROUTE_READINESS_CHECKS",
    "RouteReadiness",
    "check_route_readiness",
    "parse_historical_route_readiness",
    "validate_dormant_e4_route_readiness",
    "validate_dormant_e4_route_readiness_runtime",
    "validate_e4_route_readiness_v3",
    "write_readiness_report",
]
