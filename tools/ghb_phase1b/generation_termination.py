"""Persistent fail-closed termination state for a Stage-D generation."""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
from datetime import datetime, timezone
from pathlib import Path
from typing import Mapping

from .generation_contract import validate_generation_name


_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_DEFAULT_ROOT = Path("/tmp/ghb-stage-d-generation-termination-v1")


class GenerationTerminationError(ValueError):
    """A generation termination record is malformed or cannot be persisted."""


class GenerationTerminatedError(GenerationTerminationError):
    """The generation has already consumed its terminal failure budget."""


def _canonical_digest(value: object) -> str:
    payload = json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def generation_termination_path(
    generation: str, *, root: Path | None = None
) -> Path:
    """Return one deterministic, generation-scoped terminal record path."""

    try:
        validate_generation_name(generation)
    except (TypeError, ValueError) as error:
        raise GenerationTerminationError(str(error)) from error
    if root is None:
        configured_root = os.environ.get("GHB_STAGE_D_TERMINATION_ROOT")
        base = Path(configured_root) if configured_root else _DEFAULT_ROOT
    else:
        base = Path(root)
    if not base.is_absolute():
        raise GenerationTerminationError("generation termination root must be absolute")
    generation_digest = hashlib.sha256(generation.encode("utf-8")).hexdigest()
    return base / f"{generation_digest}.json"


def _ensure_private_root(root: Path) -> None:
    if root.exists() and (root.is_symlink() or not root.is_dir()):
        raise GenerationTerminationError("generation termination root is unsafe")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    root.chmod(0o700)
    mode = stat.S_IMODE(root.stat().st_mode)
    if mode & 0o077:
        raise GenerationTerminationError("generation termination root must be private")


def assert_generation_open(
    generation: str, *, root: Path | None = None
) -> None:
    """Fail closed when this generation has a persisted terminal record."""

    path = generation_termination_path(generation, root=root)
    if not path.exists():
        return
    if path.is_symlink() or not path.is_file():
        raise GenerationTerminationError("generation termination record is unsafe")
    raise GenerationTerminatedError(
        "experiment generation is terminally stopped after a prior Canary failure"
    )


def record_generation_termination(
    generation: str,
    *,
    authorization_id: str,
    failure_event_digest: str,
    source_digest: str,
    failure_stage: str,
    failure_code: str,
    failure_retryable: bool,
    started_at_utc: str,
    finished_at_utc: str,
    root: Path | None = None,
) -> str:
    """Atomically persist one redacted terminal failure for a generation."""

    if not isinstance(authorization_id, str) or not authorization_id:
        raise GenerationTerminationError("authorization_id is required")
    for label, value in (
        ("failure_event_digest", failure_event_digest),
        ("source_digest", source_digest),
    ):
        if not isinstance(value, str) or _DIGEST.fullmatch(value) is None:
            raise GenerationTerminationError(f"{label} is invalid")
    if not isinstance(failure_stage, str) or not failure_stage:
        raise GenerationTerminationError("failure_stage is required")
    if not isinstance(failure_code, str) or not failure_code:
        raise GenerationTerminationError("failure_code is required")
    if type(failure_retryable) is not bool:
        raise GenerationTerminationError("failure_retryable must be boolean")
    for label, value in (
        ("started_at_utc", started_at_utc),
        ("finished_at_utc", finished_at_utc),
    ):
        if not isinstance(value, str) or not value.endswith("Z"):
            raise GenerationTerminationError(f"{label} must be an RFC3339 UTC timestamp")

    target = generation_termination_path(generation, root=root)
    _ensure_private_root(target.parent)
    body: dict[str, object] = {
        "record_type": "stage_d_generation_termination_v1",
        "experiment_generation": generation,
        "authorization_id": authorization_id,
        "failure_event_digest": failure_event_digest,
        "source_digest": source_digest,
        "failure_stage": failure_stage,
        "failure_code": failure_code,
        "failure_retryable": failure_retryable,
        "started_at_utc": started_at_utc,
        "finished_at_utc": finished_at_utc,
        "terminated_at_utc": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
    }
    record_digest = _canonical_digest(body)
    body["record_digest"] = record_digest
    payload = json.dumps(
        body, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        fd = os.open(target, flags, 0o600)
    except FileExistsError as error:
        raise GenerationTerminatedError(
            "experiment generation is terminally stopped after a prior Canary failure"
        ) from error
    except OSError as error:
        raise GenerationTerminationError("cannot create generation termination record") from error
    try:
        os.write(fd, payload)
        os.fsync(fd)
    except OSError as error:
        raise GenerationTerminationError("cannot persist generation termination record") from error
    finally:
        os.close(fd)
    return record_digest


__all__ = [
    "GenerationTerminationError",
    "GenerationTerminatedError",
    "assert_generation_open",
    "generation_termination_path",
    "record_generation_termination",
]
