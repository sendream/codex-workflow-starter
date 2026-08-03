"""Delegate Stage D policy to the frozen read-only CLI."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Mapping


class PreflightError(ValueError):
    """The frozen Phase 1B preflight could not be evaluated."""


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def run_read_only_preflight(
    review: Mapping[str, object],
    manifest: Mapping[str, object] | None,
) -> Mapping[str, object]:
    """Invoke the existing CLI without creating state or launching a model."""

    cli = (
        _repo_root()
        / "experiments"
        / "generic-harness-benchmark"
        / "runner"
        / "calibration"
        / "cli.py"
    )
    with tempfile.TemporaryDirectory(prefix="ghb-stage-d-preflight-") as raw:
        root = Path(raw)
        review_path = root / "review.json"
        review_path.write_text(
            json.dumps(review, sort_keys=True, separators=(",", ":")),
            encoding="utf-8",
        )
        command = [
            sys.executable,
            str(cli),
            "phase1b-preflight-v2",
            "--review",
            str(review_path),
        ]
        if manifest is not None:
            manifest_path = root / "manifest.json"
            manifest_path.write_text(
                json.dumps(manifest, sort_keys=True, separators=(",", ":")),
                encoding="utf-8",
            )
            command.extend(["--manifest", str(manifest_path)])
        result = subprocess.run(
            command,
            cwd=_repo_root(),
            env={"PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": str(cli.parent.parent)},
            check=False,
            capture_output=True,
            text=True,
        )
        if not result.stdout.strip():
            raise PreflightError(result.stderr.strip() or "preflight returned no JSON")
        try:
            value = json.loads(result.stdout)
        except json.JSONDecodeError as error:
            raise PreflightError("preflight returned invalid JSON") from error
        if not isinstance(value, Mapping):
            raise PreflightError("preflight result is not an object")
        return dict(value)


__all__ = ["PreflightError", "run_read_only_preflight"]

