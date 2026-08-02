#!/usr/bin/env python3
"""Stable JSON CLI for the local zero-model calibration lane."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


sys.dont_write_bytecode = True
RUNNER_ROOT = Path(__file__).resolve().parents[1]
if str(RUNNER_ROOT) not in sys.path:
    sys.path.insert(0, str(RUNNER_ROOT))

from calibration.deterministic import (  # noqa: E402
    preflight_phase1a,
    run_historical_replay,
    run_phase1a,
    verify_phase1a_attestation,
)
from calibration.predicates import (  # noqa: E402
    registry_bindings,
    validate_registry,
)
from calibration.revocation import GenerationRevoked  # noqa: E402
from calibration.runtime_closure import (  # noqa: E402
    RuntimeClosureError,
    freeze_runtime_closure,
)
from calibration import v2_lane  # noqa: E402
from calibration.attestation_rebuild_review_v2 import (  # noqa: E402
    AttestationRebuildReviewError,
    validate_attestation_rebuild_review,
)
from calibration.phase1b_authorization_v2 import (  # noqa: E402
    Phase1BAuthorizationError,
    check_phase1b_authorization,
)
from calibration.evidence_manifest_v2 import (  # noqa: E402
    EvidenceManifestError,
    build_evidence_manifest,
    load_manifest_spec,
    write_evidence_manifest,
)
from shared.canonical import digest_value  # noqa: E402


def _emit(value: object) -> None:
    print(
        json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
    )


def _path(value: str) -> Path:
    return Path(value).expanduser()


def _json_file(path: Path) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ValueError(f"JSON input is unavailable: {path}") from error


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)

    for name in (
        "preflight",
        "phase1a",
        "verify-attestation",
        "historical-replay",
    ):
        command = commands.add_parser(name)
        command.add_argument("--source-root", required=True, type=_path)
        command.add_argument("--state-root", required=True, type=_path)

    for name in ("phase1a-v2", "verify-phase1a-v2"):
        command = commands.add_parser(name)
        command.add_argument("--source-root", required=True, type=_path)
        command.add_argument("--state-root", required=True, type=_path)
        command.add_argument("--report-root", required=True, type=_path)
        command.add_argument(
            "--runtime-bundle-root",
            required=True,
            type=_path,
        )

    binding = commands.add_parser("bind-predicate-registry")
    binding.add_argument("--source-root", required=True, type=_path)
    binding.add_argument("--check", action="store_true", required=True)

    freeze_runtime = commands.add_parser("freeze-runtime-closure")
    freeze_runtime.add_argument("--source-root", required=True, type=_path)
    freeze_runtime.add_argument("--output", required=True, type=_path)
    evidence_manifest = commands.add_parser("build-evidence-manifest-v2")
    evidence_manifest.add_argument(
        "--evidence-root", required=True, type=_path
    )
    evidence_manifest.add_argument("--spec", required=True, type=_path)
    evidence_manifest.add_argument("--output", required=True, type=_path)
    phase1b = commands.add_parser("phase1b-preflight-v2")
    phase1b.add_argument("--review", required=True, type=_path)
    phase1b.add_argument("--manifest", required=False, type=_path)
    rebuild = commands.add_parser("validate-attestation-rebuild-review-v2")
    rebuild.add_argument("--input", required=True, type=_path)
    return parser


def main(argv: list[str] | None = None) -> int:
    arguments = _parser().parse_args(argv)
    try:
        if arguments.command == "preflight":
            result = preflight_phase1a(
                source_root=arguments.source_root,
                state_root=arguments.state_root,
            )
        elif arguments.command == "phase1a":
            result = run_phase1a(
                source_root=arguments.source_root,
                state_root=arguments.state_root,
            )
        elif arguments.command == "verify-attestation":
            result = verify_phase1a_attestation(
                source_root=arguments.source_root,
                state_root=arguments.state_root,
            )
        elif arguments.command == "historical-replay":
            result = run_historical_replay(
                source_root=arguments.source_root,
                state_root=arguments.state_root,
            )
        elif arguments.command == "phase1a-v2":
            result = v2_lane.run_phase1a_v2(
                arguments.source_root / "calibration" / "v2",
                state_root=arguments.state_root,
                report_root=arguments.report_root,
                runtime_bundle_root=arguments.runtime_bundle_root,
            )
        elif arguments.command == "verify-phase1a-v2":
            result = v2_lane.verify_phase1a_v2(
                arguments.source_root / "calibration" / "v2",
                state_root=arguments.state_root,
                report_root=arguments.report_root,
                runtime_bundle_root=arguments.runtime_bundle_root,
            )
        elif arguments.command == "freeze-runtime-closure":
            source_root = arguments.source_root.resolve()
            output = arguments.output.resolve()
            expected_output = (
                source_root
                / "calibration"
                / "v2"
                / "sandbox-runtime-closure.yaml"
            )
            if output != expected_output:
                raise RuntimeClosureError(
                    "runtime closure output must be the v2 calibration path",
                    code="output_path_invalid",
                )
            closure = freeze_runtime_closure(arguments.output)
            result = {
                "output": str(arguments.output),
                "runtime_closure_digest": digest_value(closure),
                "valid": True,
                "visible_executables": closure["visible_executables"],
            }
        elif arguments.command == "build-evidence-manifest-v2":
            spec = load_manifest_spec(arguments.spec)
            artifacts = spec.get("artifacts")
            if type(artifacts) is not list:
                raise EvidenceManifestError(
                    "evidence manifest artifact list is invalid"
                )
            manifest = build_evidence_manifest(
                evidence_root=arguments.evidence_root,
                implementation_commit=str(
                    spec.get("implementation_commit", "")
                ),
                suite_generation=str(spec.get("suite_generation", "")),
                artifacts=artifacts,
            )
            write_evidence_manifest(arguments.output, manifest)
            result = {
                "evidence_manifest": str(arguments.output),
                "evidence_manifest_digest": digest_value(manifest),
                "valid": True,
            }
        elif arguments.command == "phase1b-preflight-v2":
            review = _json_file(arguments.review)
            manifest = (
                _json_file(arguments.manifest)
                if arguments.manifest is not None
                else None
            )
            result = check_phase1b_authorization(review, manifest)
        elif arguments.command == "validate-attestation-rebuild-review-v2":
            result = validate_attestation_rebuild_review(
                _json_file(arguments.input)
            )
        else:
            registry_path = (
                arguments.source_root
                / "calibration"
                / "predicate-registry.yaml"
            )
            loaded = validate_registry(registry_path)
            result = {
                "valid": True,
                "predicate_count": len(loaded),
                "bindings": registry_bindings(),
            }
        _emit(result)
        if isinstance(result, dict) and result.get("valid") is False:
            return 1
        return 0
    except GenerationRevoked as error:
        _emit(error.as_report())
        return 1
    except RuntimeClosureError as error:
        _emit(error.as_report())
        return 1
    except EvidenceManifestError as error:
        _emit({"error": str(error), "valid": False})
        return 1
    except (Phase1BAuthorizationError, AttestationRebuildReviewError) as error:
        _emit({"error": str(error), "valid": False})
        return 1
    except Exception as error:
        print(
            json.dumps(
                {
                    "error_type": type(error).__name__,
                    "error": str(error),
                },
                ensure_ascii=False,
                sort_keys=True,
            ),
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
