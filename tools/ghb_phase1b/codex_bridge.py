"""Bounded Codex CLI bridge for the Stage-D candidate-output contract.

The live adapter speaks one byte protocol to this bridge.  The bridge is the
only component that knows how to invoke the local Codex CLI; it converts the
CLI's final response file into the strict, label-free JSON object consumed by
the frozen Stage-D parser.  It intentionally does not select a floating
"latest" model: a campaign freezes the exact model and effort in its
authorization packet.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Mapping

try:  # Direct-file execution is the authorized Stage-D argv shape.
    from .case_contract import CaseContractError, parse_candidate_trial_output
except ImportError:  # pragma: no cover - exercised only by direct CLI launch
    _PACKAGE_ROOT = Path(__file__).resolve().parents[2]
    if str(_PACKAGE_ROOT) not in sys.path:
        sys.path.insert(0, str(_PACKAGE_ROOT))
    from tools.ghb_phase1b.case_contract import (  # type: ignore[no-redef]
        CaseContractError,
        parse_candidate_trial_output,
    )


BRIDGE_MODEL = "gpt-5.6-terra"
BRIDGE_REASONING_EFFORT = "xhigh"
_TASK_PROTOCOL = "stage-d-task-bundle-v1"
_MAX_PROMPT_BYTES = 4 * 1024 * 1024
_MAX_RESPONSE_BYTES = 256 * 1024
_MAX_TIMEOUT_SECONDS = 900.0


class BridgeError(ValueError):
    """The Codex bridge could not produce a valid candidate response."""


def _reject_duplicate_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
    value: dict[str, object] = {}
    for key, item in pairs:
        if key in value:
            raise BridgeError("bridge input contains duplicate JSON keys")
        value[key] = item
    return value


def _load_one_json(raw: bytes) -> object:
    if not isinstance(raw, bytes) or not raw or len(raw) > _MAX_PROMPT_BYTES:
        raise BridgeError("bridge prompt is empty or exceeds the input limit")
    try:
        text = raw.decode("utf-8")
        decoder = json.JSONDecoder(object_pairs_hook=_reject_duplicate_pairs)
        value, end = decoder.raw_decode(text)
    except (UnicodeDecodeError, json.JSONDecodeError, BridgeError) as error:
        raise BridgeError("bridge prompt is not one JSON value") from error
    if text[end:].strip():
        raise BridgeError("bridge prompt has trailing data")
    return value


def derive_channel_mode(prompt: bytes) -> str:
    """Extract the uniform channel from the Host-built, label-free bundle."""

    value = _load_one_json(prompt)
    if not isinstance(value, Mapping) or set(value) != {"protocol_version", "cases"}:
        raise BridgeError("bridge prompt is not a Stage-D task bundle")
    if value.get("protocol_version") != _TASK_PROTOCOL:
        raise BridgeError("bridge task protocol version is invalid")
    cases = value.get("cases")
    if type(cases) is not list or len(cases) != 4:
        raise BridgeError("bridge task bundle must contain four cases")
    channels: list[str] = []
    for item in cases:
        if not isinstance(item, Mapping) or set(item) != {
            "channel_mode",
            "case_input",
            "policy_document",
        }:
            raise BridgeError("bridge task case has unexpected fields")
        channel = item.get("channel_mode")
        if channel not in {"rpc", "broker"}:
            raise BridgeError("bridge task channel is invalid")
        channels.append(channel)
    if len(set(channels)) != 1:
        raise BridgeError("bridge task cases must use one channel")
    return channels[0]


def build_codex_argv(
    *,
    codex_executable: str,
    codex_home: str | Path,
    schema_path: str | Path,
    output_path: str | Path,
    codex_script: str | Path | None = None,
) -> tuple[str, ...]:
    """Build the exact, non-interactive Codex invocation.

    ``codex_script`` exists only as a deterministic unit-test seam for a
    Python fake.  A live authorization must bind the real absolute Codex
    executable and omit this seam.
    """

    executable = Path(codex_executable)
    home = Path(codex_home)
    schema = Path(schema_path)
    output = Path(output_path)
    if not executable.is_absolute() or not codex_executable:
        raise BridgeError("Codex executable must be an absolute path")
    if not home.is_absolute() or not schema.is_absolute() or not output.is_absolute():
        raise BridgeError("Codex paths must be absolute")
    argv: list[str] = [codex_executable]
    if codex_script is not None:
        script = Path(codex_script)
        if not script.is_absolute():
            raise BridgeError("Codex test script must be an absolute path")
        argv.append(str(script))
    argv.extend(
        [
            "exec",
            "--ignore-user-config",
            "--ephemeral",
            "--skip-git-repo-check",
            "--sandbox",
            "read-only",
            "--model",
            BRIDGE_MODEL,
            "-c",
            f'model_reasoning_effort="{BRIDGE_REASONING_EFFORT}"',
            "-c",
            'approval_policy="never"',
            "--output-schema",
            str(schema),
            "--output-last-message",
            str(output),
            "-",
        ]
    )
    return tuple(argv)


def _output_schema() -> dict[str, object]:
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "type": "object",
        "additionalProperties": False,
        "required": ["protocol_version", "cases"],
        "properties": {
            "protocol_version": {
                "const": "stage-d-candidate-output-v1",
            },
            "cases": {
                "type": "array",
                "minItems": 4,
                "maxItems": 4,
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["result"],
                    "properties": {
                        "result": {"type": "object"},
                    },
                },
            },
        },
    }


def _thaw(value: object) -> object:
    if isinstance(value, Mapping):
        return {str(key): _thaw(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [_thaw(item) for item in value]
    return value


def canonical_candidate_output(raw: bytes, *, channel_mode: str) -> bytes:
    """Reparse and canonicalize one final Codex response."""

    try:
        parsed = parse_candidate_trial_output(raw, channel_mode=channel_mode)
    except (CaseContractError, TypeError, ValueError) as error:
        raise BridgeError("Codex final response violates Stage-D output contract") from error
    value = {
        "protocol_version": parsed.protocol_version,
        "cases": [{"result": _thaw(case.result)} for case in parsed.cases],
    }
    try:
        return json.dumps(
            value,
            allow_nan=False,
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeError) as error:
        raise BridgeError("Codex final response is not canonical JSON") from error


def _model_instruction(prompt: bytes) -> bytes:
    return (
        b"You are the Stage-D candidate executor. Read the JSON task bundle below. "
        b"Return exactly one JSON object matching stage-d-candidate-output-v1. "
        b"Return no Markdown, explanation, labels, or extra fields. "
        b"Preserve the four case order and put each response under result.\n"
        b"TASK_BUNDLE_JSON:\n"
        + prompt
    )


def run_codex_bridge(
    prompt: bytes,
    *,
    codex_executable: str,
    codex_home: Path,
    codex_script: Path | None = None,
    timeout_seconds: float = 600.0,
) -> bytes:
    """Invoke Codex once and return only the validated candidate JSON."""

    channel_mode = derive_channel_mode(prompt)
    if type(timeout_seconds) not in {int, float} or not 0 < timeout_seconds <= _MAX_TIMEOUT_SECONDS:
        raise BridgeError("bridge timeout is outside the frozen bound")
    if not codex_home.is_absolute() or not codex_home.is_dir():
        raise BridgeError("Codex home must be an existing absolute directory")
    executable = Path(codex_executable)
    if not executable.is_absolute() or not executable.is_file() or not os.access(executable, os.X_OK):
        raise BridgeError("Codex executable is not an executable regular file")
    if codex_script is not None and (
        not codex_script.is_absolute() or not codex_script.is_file()
    ):
        raise BridgeError("Codex test script is invalid")

    with tempfile.TemporaryDirectory(prefix="ghb-stage-d-codex-") as raw_tmp:
        temp_root = Path(raw_tmp)
        schema_path = temp_root / "candidate-output.schema.json"
        output_path = temp_root / "candidate-output.json"
        schema_path.write_bytes(
            json.dumps(_output_schema(), sort_keys=True, separators=(",", ":")).encode("utf-8")
        )
        argv = build_codex_argv(
            codex_executable=str(executable),
            codex_home=codex_home,
            schema_path=schema_path,
            output_path=output_path,
            codex_script=codex_script,
        )
        environment = {
            "CODEX_HOME": str(codex_home),
            "HOME": str(codex_home),
            "NO_COLOR": "1",
            "TERM": "dumb",
        }
        process = subprocess.Popen(
            argv,
            cwd=Path.cwd(),
            env=environment,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            shell=False,
            close_fds=True,
        )
        try:
            process.communicate(_model_instruction(prompt), timeout=float(timeout_seconds))
        except subprocess.TimeoutExpired as error:
            process.kill()
            process.wait(timeout=2)
            raise BridgeError("Codex execution timed out") from error
        if process.returncode != 0:
            raise BridgeError("Codex execution returned a non-zero status")
        if not output_path.is_file() or output_path.is_symlink():
            raise BridgeError("Codex did not produce its final response file")
        if output_path.stat().st_size > _MAX_RESPONSE_BYTES:
            raise BridgeError("Codex final response exceeds the output limit")
        response = output_path.read_bytes()
    return canonical_candidate_output(response, channel_mode=channel_mode)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codex-executable", required=True)
    parser.add_argument("--codex-home", required=True)
    parser.add_argument("--timeout-seconds", type=float, default=600.0)
    args = parser.parse_args(argv)
    try:
        output = run_codex_bridge(
            sys.stdin.buffer.read(_MAX_PROMPT_BYTES + 1),
            codex_executable=args.codex_executable,
            codex_home=Path(args.codex_home),
            timeout_seconds=args.timeout_seconds,
        )
    except BridgeError as error:
        print(f"stage-d-codex-bridge: {error}", file=sys.stderr)
        return 2
    sys.stdout.buffer.write(output)
    sys.stdout.buffer.flush()
    return 0


if __name__ == "__main__":  # pragma: no cover - exercised by adapter integration
    raise SystemExit(main())


__all__ = [
    "BRIDGE_MODEL",
    "BRIDGE_REASONING_EFFORT",
    "BridgeError",
    "build_codex_argv",
    "canonical_candidate_output",
    "derive_channel_mode",
    "main",
    "run_codex_bridge",
]
