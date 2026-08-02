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
from calibration import global_m0_contract  # noqa: E402
from verifier import global_m0_contract_b  # noqa: E402
from verifier.stage_c_handoff_b_v2 import (  # noqa: E402
    open_stage_c_handoff as open_stage_c_handoff_b,
)
from calibration.stage_c_handoff_v2 import (  # noqa: E402
    StageCHandoffInputs,
    build_stage_c_handoff,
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


def _logical_json(root: Path, relative: str) -> object:
    path = root / Path(relative)
    if not path.is_file():
        raise ValueError(f"handoff logical file is unavailable: {relative}")
    return _json_file(path)


def _verify_global_m0_handoff(
    *,
    archive: Path,
    review_path: Path,
    attestation_directory: Path,
) -> dict[str, object]:
    """Read-only g10 Gate verification over one Verifier-B handoff.

    This command deliberately does not issue an Attestation.  It proves that
    the held archive, pre-I2 result and independent review satisfy the finite
    conjunction; Task 70 supplies the separate atomic publication seam.
    """

    sink = Path(attestation_directory)
    if not sink.is_dir():
        raise ValueError("Attestation output directory is not a directory")
    if any(sink.iterdir()):
        raise ValueError("Attestation output directory must start empty")
    review = _json_file(review_path)
    with open_stage_c_handoff_b(Path(archive)) as handoff:
        if handoff.manifest.get("generation") != global_m0_contract.G10:
            raise ValueError("handoff generation is not g10")
        if review.get("reviewed_handoff_archive_digest") != handoff.archive_digest:
            raise ValueError("review does not bind the handoff archive")
        if review.get("reviewed_handoff_manifest_digest") != handoff.manifest_digest:
            raise ValueError("review does not bind the handoff manifest")
        pre = _logical_json(
            handoff.logical_root,
            "results/pre-i2-global-m0-result.json",
        )
        global_m0_contract_b.validate_g10_result(pre)
        if any(
            pre.get(field) is not False
            for field in (
                "global_m0_independent_established",
                "attestation_allowed",
                "phase1b_ready",
            )
        ):
            raise ValueError("pre-I2 result is not the blocked g10 result")
        if review.get("reviewed_pre_i2_result_digest") != digest_value(pre):
            raise ValueError("review does not bind the pre-I2 result")
        report = _logical_json(
            handoff.logical_root,
            "formal/report/phase1a-hardening-report.json",
        )
        if not isinstance(report, dict):
            raise ValueError("Phase 1A report is not an object")
        if review.get("reviewed_phase1a_report_digest") != digest_value(report):
            raise ValueError("review does not bind the Phase 1A report")
        index_paths = sorted(
            handoff.logical_root.joinpath("formal/state").glob(
                "generation--*--index.json"
            )
        )
        if len(index_paths) != 1:
            raise ValueError("g10 handoff must contain one Generation Index")
        index = _json_file(index_paths[0])
        if not isinstance(index, dict):
            raise ValueError("Generation Index is not an object")
        replacements = index.get("replacements")
        if not isinstance(replacements, list):
            raise ValueError("Generation Index replacements are unavailable")
        result = global_m0_contract_b.evaluate_global_m0_gate(
            pre_i2_result=pre,
            review_record=review,
            total_slots=report.get("total_logical_slot_count"),
            mutation_vectors=report.get("critical_mutation_vector_count"),
            candidate_negative_replacement_count=len(replacements),
        )
        return {
            **result,
            "handoff_archive_digest": handoff.archive_digest,
            "handoff_manifest_digest": handoff.manifest_digest,
            "attestation_output_directory_unchanged": True,
            "valid": True,
        }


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
    handoff = commands.add_parser("build-stage-c-handoff-v2")
    for name in (
        "evidence-root", "pre-i2-result", "report-root", "review-instructions",
        "review-profile", "runtime-bundle-root", "source-bundle", "source-manifest",
        "state-root", "output",
    ):
        handoff.add_argument(f"--{name}", required=True, type=_path)
    handoff.add_argument("--verified-closure-digest", required=True)
    handoff.add_argument("--generation", required=True)
    verify_global = commands.add_parser("verify-global-m0-v2")
    verify_global.add_argument("--handoff-archive", required=True, type=_path)
    verify_global.add_argument("--review-record", required=True, type=_path)
    verify_global.add_argument(
        "--attestation-output-directory", required=True, type=_path
    )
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
        elif arguments.command == "build-stage-c-handoff-v2":
            build = build_stage_c_handoff(
                StageCHandoffInputs(
                    evidence_root=arguments.evidence_root,
                    generation=arguments.generation,
                    pre_i2_result=arguments.pre_i2_result,
                    report_root=arguments.report_root,
                    review_instructions=arguments.review_instructions,
                    review_profile=arguments.review_profile,
                    runtime_bundle_root=arguments.runtime_bundle_root,
                    source_bundle=arguments.source_bundle,
                    source_manifest=arguments.source_manifest,
                    state_root=arguments.state_root,
                    verified_closure_digest=arguments.verified_closure_digest,
                ),
                arguments.output,
            )
            result = {
                "archive": str(arguments.output),
                "archive_digest": build.archive_digest,
                "manifest_digest": build.manifest_digest,
                "review_digests": dict(build.review_digests),
                "valid": True,
            }
        elif arguments.command == "verify-global-m0-v2":
            result = _verify_global_m0_handoff(
                archive=arguments.handoff_archive,
                review_path=arguments.review_record,
                attestation_directory=arguments.attestation_output_directory,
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
    except (ValueError, OSError) as error:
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
