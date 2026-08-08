from __future__ import annotations

import hashlib
import json
import unittest

from tools.ghb_phase1b.diagnostic_envelope import (
    BRIDGE_FAILURE_PREFIX,
    DiagnosticEnvelopeError,
    build_bridge_failure_envelope,
    parse_bridge_failure_stderr,
    serialize_bridge_failure_envelope,
)
from tools.ghb_phase1b.failure_taxonomy import FailureEvidence


_EMPTY_DIGEST = "sha256:" + hashlib.sha256(b"").hexdigest()
_FIELDS = {
    "record_type",
    "failure_schema",
    "stage",
    "code",
    "retryable",
    "bridge_exit_code",
    "codex_process_return_code",
    "codex_stderr_byte_count",
    "codex_stderr_raw_digest",
    "diagnostic_digest",
}


def _canonical(value: object) -> bytes:
    return json.dumps(
        value,
        allow_nan=False,
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")


def _valid_envelope() -> dict[str, object]:
    body: dict[str, object] = {
        "record_type": "stage_d_bridge_failure_envelope_v2",
        "failure_schema": "stage-d-failure-v1",
        "stage": "provider",
        "code": "unknown_nonzero_exit",
        "retryable": False,
        "bridge_exit_code": 2,
        "codex_process_return_code": 7,
        "codex_stderr_byte_count": 0,
        "codex_stderr_raw_digest": _EMPTY_DIGEST,
    }
    body["diagnostic_digest"] = "sha256:" + hashlib.sha256(_canonical(body)).hexdigest()
    return body


def _wire(value: dict[str, object]) -> bytes:
    return BRIDGE_FAILURE_PREFIX + _canonical(value) + b"\n"


def _refresh_diagnostic_digest(value: dict[str, object]) -> None:
    if "diagnostic_digest" not in value:
        return
    body = dict(value)
    body.pop("diagnostic_digest")
    value["diagnostic_digest"] = "sha256:" + hashlib.sha256(_canonical(body)).hexdigest()


class DiagnosticEnvelopeTests(unittest.TestCase):
    def assertRejected(self, raw: bytes, reason_code: str) -> None:  # noqa: N802
        with self.assertRaises(DiagnosticEnvelopeError) as captured:
            parse_bridge_failure_stderr(raw)
        self.assertEqual(captured.exception.reason_code, reason_code)
        self.assertEqual(captured.exception.args, (reason_code,))
        self.assertNotIn(raw.decode("utf-8", errors="ignore"), str(captured.exception))

    def assertExceptionRetainsNoRaw(  # noqa: N802
        self,
        error: DiagnosticEnvelopeError,
        *,
        raw: bytes,
        secret_marker: bytes,
    ) -> None:
        self.assertIsNone(error.__context__)
        self.assertIsNone(error.__cause__)
        traceback = error.__traceback__
        self.assertIsNotNone(traceback)
        inspected_library_frames = 0
        while traceback is not None:
            if traceback.tb_frame.f_globals.get("__name__") != (
                "tools.ghb_phase1b.diagnostic_envelope"
            ):
                traceback = traceback.tb_next
                continue
            inspected_library_frames += 1
            for name, value in traceback.tb_frame.f_locals.items():
                with self.subTest(frame=traceback.tb_frame.f_code.co_name, local=name):
                    self.assertIsNot(value, raw)
                    if type(value) is bytes:
                        self.assertNotIn(secret_marker, value)
                        self.assertNotEqual(value, raw)
                    elif type(value) is str:
                        self.assertNotIn(secret_marker.decode("ascii"), value)
            traceback = traceback.tb_next
        self.assertGreaterEqual(inspected_library_frames, 2)

    def test_malformed_json_and_utf8_errors_retain_no_raw_or_secret_anywhere(self) -> None:
        secret = b"REVIEW_SECRET_MUST_NOT_SURVIVE"
        cases = (
            BRIDGE_FAILURE_PREFIX + b'{"detail":"' + secret + b'"\n',
            BRIDGE_FAILURE_PREFIX + b'{"detail":"' + secret + b'\xff"}\n',
        )
        for raw in cases:
            with self.subTest(raw_digest=hashlib.sha256(raw).hexdigest()):
                try:
                    parse_bridge_failure_stderr(raw)
                except DiagnosticEnvelopeError as error:
                    self.assertEqual(error.reason_code, "diagnostic_truncated")
                    self.assertEqual(error.args, ("diagnostic_truncated",))
                    self.assertExceptionRetainsNoRaw(
                        error,
                        raw=raw,
                        secret_marker=secret,
                    )
                else:
                    self.fail("malformed diagnostic was accepted")

    def test_build_and_wire_are_exact_canonical_redacted_and_bounded(self) -> None:
        evidence = FailureEvidence(
            "provider", "unknown_nonzero_exit", False, 7, 0, _EMPTY_DIGEST
        )
        envelope = build_bridge_failure_envelope(evidence)
        self.assertEqual(envelope, _valid_envelope())
        self.assertEqual(set(envelope), _FIELDS)
        raw = serialize_bridge_failure_envelope(envelope)
        self.assertEqual(raw, _wire(_valid_envelope()))
        self.assertLessEqual(len(raw), 4096)
        self.assertEqual(parse_bridge_failure_stderr(raw), envelope)

    def test_parser_rejects_wire_framing_mutations_with_fixed_reasons(self) -> None:
        canonical = _wire(_valid_envelope())
        cases = (
            (b"wrong-prefix:" + canonical.removeprefix(BRIDGE_FAILURE_PREFIX), "non_diagnostic_stderr"),
            (b"leading" + canonical, "non_diagnostic_stderr"),
            (canonical + b"trailing", "diagnostic_truncated"),
            (canonical[:-1], "diagnostic_truncated"),
            (canonical + _wire(_valid_envelope()), "multiple_diagnostics"),
            (canonical + b"{}\n", "multiple_diagnostics"),
            (b"x" * 4097, "diagnostic_too_large"),
        )
        for raw, reason in cases:
            with self.subTest(reason=reason, size=len(raw)):
                self.assertRejected(raw, reason)

    def test_parser_rejects_duplicate_noncanonical_and_nonfinite_json(self) -> None:
        envelope = _valid_envelope()
        canonical_json = _canonical(envelope)
        duplicate = canonical_json[:-1] + b',"stage":"provider"}'
        pretty = json.dumps(envelope, sort_keys=True).encode("utf-8")
        nonfinite = canonical_json.replace(b'"bridge_exit_code":2', b'"bridge_exit_code":NaN')
        for payload in (duplicate, pretty, nonfinite):
            with self.subTest(payload=payload[:40]):
                self.assertRejected(
                    BRIDGE_FAILURE_PREFIX + payload + b"\n",
                    "diagnostic_noncanonical",
                )

    def test_parser_rejects_exact_schema_and_type_mutations(self) -> None:
        mutations: list[tuple[str, dict[str, object]]] = []
        for field in sorted(_FIELDS):
            missing = _valid_envelope()
            missing.pop(field)
            _refresh_diagnostic_digest(missing)
            mutations.append((f"missing-{field}", missing))
        extra = _valid_envelope()
        extra["detail"] = "secret=DO_NOT_LEAK"
        _refresh_diagnostic_digest(extra)
        mutations.append(("extra-secret", extra))
        replacements = {
            "record_type": "wrong",
            "failure_schema": "wrong",
            "stage": "invented",
            "code": "invented_failure",
            "retryable": 0,
            "bridge_exit_code": True,
            "codex_process_return_code": False,
            "codex_stderr_byte_count": True,
            "codex_stderr_raw_digest": "sha256:" + "A" * 64,
        }
        for field, replacement in replacements.items():
            mutated = _valid_envelope()
            mutated[field] = replacement
            _refresh_diagnostic_digest(mutated)
            mutations.append((f"bad-{field}", mutated))
        for name, mutated in mutations:
            with self.subTest(mutation=name):
                self.assertRejected(_wire(mutated), "diagnostic_schema_invalid")

    def test_parser_rejects_retryability_count_return_code_and_digest_drift(self) -> None:
        mutations = {
            "retryability": ("retryable", True, "diagnostic_schema_invalid"),
            "noninteger-return": ("codex_process_return_code", 1.5, "diagnostic_schema_invalid"),
            "null-return": ("codex_process_return_code", None, None),
            "negative-count": ("codex_stderr_byte_count", -1, "diagnostic_schema_invalid"),
            "unbounded-count": ("codex_stderr_byte_count", 65537, "diagnostic_schema_invalid"),
            "diagnostic-digest": ("diagnostic_digest", "sha256:" + "f" * 64, "diagnostic_digest_invalid"),
        }
        for name, (field, replacement, reason) in mutations.items():
            mutated = _valid_envelope()
            mutated[field] = replacement
            if name != "diagnostic-digest":
                _refresh_diagnostic_digest(mutated)
            with self.subTest(mutation=name):
                if reason is None:
                    self.assertEqual(parse_bridge_failure_stderr(_wire(mutated)), mutated)
                else:
                    self.assertRejected(_wire(mutated), reason)

    def test_serializer_rejects_non_exact_envelopes_and_oversize_output(self) -> None:
        bad = _valid_envelope()
        bad["bridge_exit_code"] = 3
        with self.assertRaises(DiagnosticEnvelopeError) as captured:
            serialize_bridge_failure_envelope(bad)
        self.assertEqual(captured.exception.reason_code, "diagnostic_schema_invalid")

        oversized = _valid_envelope()
        oversized["padding"] = "x" * 4096
        with self.assertRaises(DiagnosticEnvelopeError):
            serialize_bridge_failure_envelope(oversized)


if __name__ == "__main__":
    unittest.main()
