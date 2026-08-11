"""CLI for the non-authorizing external Completion Authority probe."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Mapping

if __package__ in {None, ""}:
    repository_root = str(Path(__file__).resolve().parents[2])
    if not sys.path or sys.path[0] != repository_root:
        sys.path.insert(0, repository_root)
    __package__ = "tools.ghb_phase1b"

from .authority_deployment import (
    AuthorityDeploymentContract,
    AuthorityDeploymentError,
    attach_external_attestation,
    merge_operator_observation,
    publish_e4_initial_release,
    run_authority_deployment_probe,
    verify_current_external_execution_anchor,
)
from .generation_termination import ExternalCompletionAuthority, get_completion_authority


def _load(path: Path) -> Mapping[str, object]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise AuthorityDeploymentError("authority deployment JSON cannot be read") from error
    if not isinstance(value, Mapping):
        raise AuthorityDeploymentError("authority deployment JSON must be an object")
    return value


def _write_result(path: Path, value: Mapping[str, object]) -> None:
    payload = (
        json.dumps(dict(value), sort_keys=True, indent=2, ensure_ascii=False) + "\n"
    ).encode("utf-8")
    path.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
    temporary = path.parent / f".{path.name}.tmp"
    try:
        with temporary.open("xb") as stream:
            stream.write(payload)
            stream.flush()
            import os

            os.fsync(stream.fileno())
        temporary.replace(path)
        directory_fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    except OSError as error:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass
        raise AuthorityDeploymentError("authority deployment result cannot be written") from error


def main(argv: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if argv is None else argv
    if arguments and arguments[0] == "e4-initial-release":
        operation = argparse.ArgumentParser(description="Publish the fixed e4 initial release")
        operation.add_argument("--fixed-root", required=True, type=Path)
        operation.add_argument("--output", required=True, type=Path)
        args = operation.parse_args(arguments[1:])
        try:
            result = publish_e4_initial_release(fixed_root=args.fixed_root)
            _write_result(args.output, result)
        except (AuthorityDeploymentError, OSError, ValueError) as error:
            operation.error(str(error))
        return 0
    if arguments and arguments[0] in {
        "execution-anchor-current", "execution-anchor-prepare", "execution-anchor-commit"
    }:
        command = arguments[0]
        operation = argparse.ArgumentParser(description=f"Completion Authority {command}")
        operation.add_argument("--output", required=True, type=Path)
        if command == "execution-anchor-current":
            operation.add_argument("--lock-root", required=True, type=Path)
            operation.add_argument("--ledger-root", required=True, type=Path)
            operation.add_argument("--binding", required=True, type=Path)
        elif command == "execution-anchor-prepare":
            operation.add_argument("--expected-previous-head", required=True)
            operation.add_argument("--core", required=True, type=Path)
        else:
            operation.add_argument("--prepare-token", required=True)
            operation.add_argument("--candidate", required=True, type=Path)
        args = operation.parse_args(arguments[1:])
        try:
            if command == "execution-anchor-current":
                result = verify_current_external_execution_anchor(
                    lock_root=args.lock_root,
                    ledger_root=args.ledger_root,
                    expected_binding=_load(args.binding),
                )
            else:
                authority = get_completion_authority()
                if type(authority) is not ExternalCompletionAuthority:
                    raise AuthorityDeploymentError("completion Authority type is invalid")
                if command == "execution-anchor-prepare":
                    core = _load(args.core)
                    if core.get("test_only") is True or core.get("record_type") == (
                        "stage_d_e4_dual_ledger_transition_core_v1"
                    ) or core.get("transition_kind") == "initial-release":
                        raise AuthorityDeploymentError("test-only Authority input is forbidden")
                    result = authority.execution_anchor_prepare(args.expected_previous_head, core)
                else:
                    candidate = _load(args.candidate)
                    if candidate.get("test_only") is True or candidate.get("record_type") == (
                        "stage_d_e4_dual_ledger_transition_candidate_v1"
                    ) or candidate.get("transition_kind") == "initial-release":
                        raise AuthorityDeploymentError("test-only Authority input is forbidden")
                    result = authority.execution_anchor_commit(args.prepare_token, candidate)
            args.output.write_text(
                json.dumps(dict(result), sort_keys=True, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
        except (AuthorityDeploymentError, OSError, ValueError) as error:
            operation.error(str(error))
        return 0

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contract", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument(
        "--operator-observation",
        type=Path,
        help="non-secret restart/rejection observation collected outside this process",
    )
    parser.add_argument(
        "--raw-fact-root",
        type=Path,
        help="operator-owned directory for raw non-secret probe facts",
    )
    parser.add_argument(
        "--source-digest",
        help="current Stage-D source digest required when a passing result is attested",
    )
    parser.add_argument(
        "--runtime-commit",
        help="current runtime commit required when a passing result is attested",
    )
    parser.add_argument("--provider", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(arguments)
    if args.provider:
        parser.error("Provider execution is forbidden")
    try:
        contract = AuthorityDeploymentContract.from_mapping(_load(args.contract))
        result = run_authority_deployment_probe(contract, raw_fact_root=args.raw_fact_root)
        if args.operator_observation is not None:
            result = merge_operator_observation(
                result, _load(args.operator_observation), contract=contract
            )
        if result.get("status") == "pass":
            if args.source_digest is None or args.runtime_commit is None:
                raise AuthorityDeploymentError(
                    "passing authority evidence requires source and runtime binding"
                )
            result = attach_external_attestation(
                result,
                contract=contract,
                source_digest=args.source_digest,
                runtime_commit=args.runtime_commit,
            )
        args.output.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(result, sort_keys=True, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    except (AuthorityDeploymentError, OSError) as error:
        parser.error(str(error))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
