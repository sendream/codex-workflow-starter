#!/usr/bin/env python3
"""Measure bounded workflow-source fixtures without invoking a model or business repo.

The report compares the checked-in baseline commit with the current source tree
in disposable temporary overlays.  It intentionally labels selector estimates
as inferred and model token/quality evidence as unavailable.  This makes the
tool useful for catching local workflow tax regressions without pretending to
prove real-task ROI.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import shutil
import statistics
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path
from typing import Any


EXPERIMENT_ROOT = Path(__file__).resolve().parent
REPOSITORY_ROOT = EXPERIMENT_ROOT.parents[1]
DEFAULT_BASELINE_REVISION = "5f2460a38ef9b5e5f18978fed2aed7247e790cc0"
SELECTOR_CASES = {
    "fast": [
        "--task-class",
        "fast",
        "--prompt",
        "rename a documentation label without behavior change",
    ],
    "focused": [
        "--task-class",
        "complex",
        "--risk-tier",
        "standard",
        "--impact-scope",
        "file-linked",
        "--phase",
        "implementation",
    ],
    "assured": [
        "--task-class",
        "release",
        "--risk-tier",
        "release",
        "--impact-scope",
        "external-system",
        "--phase",
        "closeout",
    ],
}
PROFILE_NAMES = ("base", "assist", "full")


def load_json(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise RuntimeError(f"{path} must contain a JSON object")
    return payload


def export_baseline(root: Path, revision: str, destination: Path) -> Path:
    command = [
        "git",
        "archive",
        "--format=tar",
        revision,
        "starter-pack/project",
        "starter-pack/profiles/full/project",
        "starter-pack/workflow.manifest.yaml",
    ]
    result = subprocess.run(command, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
    if result.returncode != 0:
        raise RuntimeError(f"could not export baseline {revision}: {result.stderr.decode('utf-8', 'replace').strip()}")
    with tarfile.open(fileobj=io.BytesIO(result.stdout), mode="r:") as archive:
        members = archive.getmembers()
        for member in members:
            target = destination / member.name
            try:
                target.resolve(strict=False).relative_to(destination.resolve())
            except ValueError as exc:
                raise RuntimeError("baseline archive contains an unsafe path") from exc
        archive.extractall(destination, filter="data")
    return destination / "starter-pack"


def export_candidate(root: Path, destination: Path) -> Path:
    source = root / "starter-pack"
    target = destination / "starter-pack"
    shutil.copytree(source, target)
    return target


def overlay_full_profile(starter_root: Path) -> Path:
    project = starter_root / "project"
    overlay = starter_root / "profiles/full/project"
    if not project.is_dir() or not overlay.is_dir():
        raise RuntimeError("source fixture is missing starter project or full overlay")
    for source in overlay.rglob("*"):
        if not source.is_file():
            continue
        target = project / source.relative_to(overlay)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    return project


def run_selector(project: Path, args: list[str]) -> dict[str, Any]:
    command = [
        sys.executable,
        str(project / ".agents/scripts/context-select.py"),
        "--root",
        str(project),
        *args,
        "--format",
        "json",
    ]
    result = subprocess.run(command, cwd=project, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
    if result.returncode != 0:
        raise RuntimeError(f"selector fixture failed: {result.stderr or result.stdout}")
    payload = json.loads(result.stdout)
    if not isinstance(payload, dict):
        raise RuntimeError("selector fixture did not return a JSON object")
    return payload


def selector_summary(payload: dict[str, Any]) -> dict[str, Any]:
    must_read = payload.get("must_read") if isinstance(payload.get("must_read"), list) else []
    conditional_read = payload.get("conditional_read") if isinstance(payload.get("conditional_read"), list) else []
    budget = payload.get("budget") if isinstance(payload.get("budget"), dict) else {}
    initial = budget.get("initial_load_estimate", budget.get("must_read_tokens", 0))
    forecast = budget.get("forecast_total_estimate", budget.get("estimated_tokens", 0))
    return {
        "must_read_count": len(must_read),
        "conditional_read_count": len(conditional_read),
        "selected_context_count": len(must_read) + len(conditional_read),
        "initial_estimated_tokens": initial,
        "forecast_estimated_tokens": forecast,
        "estimate_status": "inferred",
        "actual_model_read_tokens": "unavailable",
        "selected_gate_card_count": len(payload.get("selected_gate_cards", [])) if isinstance(payload.get("selected_gate_cards"), list) else 0,
    }


def prepare_stop_fixture(starter_root: Path, *, baseline: bool) -> Path:
    project = overlay_full_profile(starter_root)
    state = project / ".agent-state/flags"
    state.mkdir(parents=True, exist_ok=True)
    if baseline:
        (state / "workflow-smoke.last").write_text("fixture baseline marker\n", encoding="utf-8")
    else:
        result = subprocess.run(
            ["sh", str(project / ".agents/scripts/check-workflow-dirty.sh"), "--record-clean"],
            cwd=project,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        if result.returncode != 0:
            raise RuntimeError(f"current source fixture could not record clean fingerprint: {result.stderr or result.stdout}")
    return project


def clean_stop_measurement(project: Path, repeats: int) -> dict[str, Any]:
    dispatcher = project / ".agents/scripts/hook-dispatch.sh"
    samples: list[float] = []
    for _ in range(repeats):
        started = time.monotonic_ns()
        result = subprocess.run(
            ["sh", str(dispatcher), "stop"],
            cwd=project,
            input="{}\n",
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env={**os.environ, "CODEX_WORKFLOW_HOOK_PRESET": "full"},
            check=False,
        )
        if result.returncode != 0:
            raise RuntimeError(f"clean Stop fixture failed: {result.stderr or result.stdout}")
        samples.append((time.monotonic_ns() - started) / 1_000_000)
    telemetry_path = project / ".agent-state/flags/hook-telemetry.last"
    telemetry: dict[str, Any] | str = "unavailable"
    if telemetry_path.is_file():
        raw = load_json(telemetry_path)
        telemetry = {
            field: raw.get(field, "unavailable")
            for field in (
                "event",
                "preset",
                "event_budget_ms",
                "state_bytes_read",
                "scan_scope",
                "lock_outcome",
                "command_duration_ms",
                "result_class",
            )
        }
    ordered = sorted(samples)
    return {
        "sample_count": repeats,
        "median_ms": round(statistics.median(samples), 3),
        "max_ms": round(ordered[-1], 3),
        "telemetry": telemetry,
    }


def comparison_status(baseline: float, candidate: float) -> str:
    return "improved" if candidate < baseline else "non-regression" if candidate == baseline else "regressed"


def measure(root: Path, baseline_revision: str, repeats: int) -> dict[str, Any]:
    if repeats < 4:
        raise ValueError("repeats must be at least 4")
    with tempfile.TemporaryDirectory(prefix="workflow-cost-source-fixtures-") as temporary:
        temp_root = Path(temporary)
        baseline_starter = export_baseline(root, baseline_revision, temp_root / "baseline")
        candidate_starter = export_candidate(root, temp_root / "candidate")
        baseline_project = baseline_starter / "project"
        candidate_project = candidate_starter / "project"

        selectors: dict[str, Any] = {}
        for name, args in SELECTOR_CASES.items():
            selectors[name] = {
                "baseline": selector_summary(run_selector(baseline_project, args)),
                "candidate": selector_summary(run_selector(candidate_project, args)),
            }

        baseline_stop_project = prepare_stop_fixture(baseline_starter, baseline=True)
        candidate_stop_project = prepare_stop_fixture(candidate_starter, baseline=False)
        baseline_stop = clean_stop_measurement(baseline_stop_project, repeats)
        candidate_stop = clean_stop_measurement(candidate_stop_project, repeats)

    # The temporary trees have been cleaned.  Read manifest counts from source
    # trees before return instead of retaining a state directory or raw logs.
    baseline_manifest = subprocess.run(
        ["git", "show", f"{baseline_revision}:starter-pack/workflow.manifest.yaml"],
        cwd=root,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if baseline_manifest.returncode != 0:
        raise RuntimeError("could not read baseline workflow manifest")
    baseline_payload = json.loads(baseline_manifest.stdout)
    candidate_payload = load_json(root / "starter-pack/workflow.manifest.yaml")

    def handler_counts(payload: dict[str, Any]) -> dict[str, int]:
        profiles = payload.get("profiles") if isinstance(payload.get("profiles"), dict) else {}
        output = {"base": 0}
        for profile in ("assist", "full"):
            details = profiles.get(profile) if isinstance(profiles.get(profile), dict) else {}
            hooks = details.get("hooks") if isinstance(details.get("hooks"), dict) else {}
            output[profile] = sum(len(entries) for entries in hooks.values() if isinstance(entries, list))
        return output

    def event_kind_counts(payload: dict[str, Any]) -> dict[str, int]:
        profiles = payload.get("profiles") if isinstance(payload.get("profiles"), dict) else {}
        output = {"base": 0}
        for profile in ("assist", "full"):
            details = profiles.get(profile) if isinstance(profiles.get(profile), dict) else {}
            hooks = details.get("hooks") if isinstance(details.get("hooks"), dict) else {}
            output[profile] = len(hooks)
        return output

    def handler_routes(payload: dict[str, Any]) -> set[str]:
        profiles = payload.get("profiles") if isinstance(payload.get("profiles"), dict) else {}
        output: set[str] = set()
        for profile in ("assist", "full"):
            details = profiles.get(profile) if isinstance(profiles.get(profile), dict) else {}
            hooks = details.get("hooks") if isinstance(details.get("hooks"), dict) else {}
            for hook_event, entries in hooks.items():
                if not isinstance(entries, list):
                    continue
                for entry in entries:
                    if not isinstance(entry, dict):
                        continue
                    matcher = entry.get("matcher", "*")
                    dispatcher_event = entry.get("event", "unknown")
                    output.add(f"{profile}:{hook_event}:{matcher}:{dispatcher_event}")
        return output

    baseline_handlers = handler_counts(baseline_payload)
    candidate_handlers = handler_counts(candidate_payload)
    handler_delta = {
        name: candidate_handlers[name] - baseline_handlers[name]
        for name in PROFILE_NAMES
    }
    baseline_event_kinds = event_kind_counts(baseline_payload)
    candidate_event_kinds = event_kind_counts(candidate_payload)
    event_kind_delta = {
        name: candidate_event_kinds[name] - baseline_event_kinds[name]
        for name in PROFILE_NAMES
    }
    baseline_routes = handler_routes(baseline_payload)
    candidate_routes = handler_routes(candidate_payload)
    increases = {name: delta for name, delta in handler_delta.items() if delta > 0}
    calibration_required = bool(increases)
    if calibration_required:
        increase_summary = ", ".join(
            f"{name} hook handlers increased by {delta}"
            for name, delta in increases.items()
        )
        calibration_reason = (
            f"{increase_summary}; "
            "real-task quality and cost calibration is required before promotion"
        )
    else:
        calibration_reason = "hook handler counts did not increase"
    return {
        "schema_version": 1,
        "type": "workflow-source-fixture-cost-report",
        "report_only": True,
        "baseline_git_revision": baseline_revision,
        "source_scope": "starter-pack source plus disposable temporary overlays only",
        "model_token_usage": "unavailable",
        "business_task_quality": "unavailable",
        "promotion_status": "inconclusive",
        "selector_samples": selectors,
        "hook_event_counts": {
            "baseline": baseline_handlers,
            "candidate": candidate_handlers,
            "delta": handler_delta,
            "added_routes": sorted(candidate_routes - baseline_routes),
            "removed_routes": sorted(baseline_routes - candidate_routes),
            "nonincrease": all(delta <= 0 for delta in handler_delta.values()),
        },
        "hook_event_kind_counts": {
            "baseline": baseline_event_kinds,
            "candidate": candidate_event_kinds,
            "delta": event_kind_delta,
            "nonincrease": all(delta <= 0 for delta in event_kind_delta.values()),
        },
        "candidate_cost_calibration": {
            "status": "required" if calibration_required else "not-required",
            "reason": calibration_reason,
        },
        "clean_stop": {
            "baseline": baseline_stop,
            "candidate": candidate_stop,
            "wall_time_status": comparison_status(baseline_stop["median_ms"], candidate_stop["median_ms"]),
            "baseline_state_bytes_read": "unavailable",
            "candidate_state_bytes_read": candidate_stop["telemetry"].get("state_bytes_read", "unavailable")
            if isinstance(candidate_stop["telemetry"], dict)
            else "unavailable",
        },
        "interpretation": {
            "allowed": "Source-fixture event/count/estimated-context and local wall-clock regression guard only.",
            "not_allowed": "No claim about real model token savings, task quality, repair rate, or business-project adoption.",
        },
    }


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(REPOSITORY_ROOT), help="Workflow source repository root")
    parser.add_argument("--baseline-revision", default=DEFAULT_BASELINE_REVISION)
    parser.add_argument("--repeats", type=int, default=12)
    parser.add_argument("--format", choices=("json", "text"), default="json")
    args = parser.parse_args(argv)
    try:
        report = measure(Path(args.root).resolve(), args.baseline_revision, args.repeats)
    except (OSError, ValueError, RuntimeError, json.JSONDecodeError) as exc:
        output = {"status": "fail", "error": str(exc)}
        print(json.dumps(output, ensure_ascii=False, sort_keys=True) if args.format == "json" else f"status: fail\nerror: {exc}")
        return 1
    if args.format == "json":
        print(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2))
    else:
        print(f"promotion_status: {report['promotion_status']}")
        print(f"hook events: {report['hook_event_counts']}")
        print(f"clean Stop: {report['clean_stop']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
