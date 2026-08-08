from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import json
import unittest

from tools.ghb_phase1b.operator_risk_acceptance import (
    OperatorRiskAcceptanceError,
    build_screen_operator_risk_acceptance,
    operator_risk_acceptance_canonical_bytes,
    operator_risk_acceptance_self_digest,
    parse_operator_risk_acceptance,
    validate_operator_risk_acceptance,
    verify_operator_risk_acceptance,
)


_GENERATION = "ghb-stage-d-g10-gpt-5p6-sol-high-e4"
_NOW = datetime(2026, 8, 9, 10, 5, tzinfo=timezone.utc)
_BINDING_FIELDS = (
    "source_digest",
    "runtime_digest",
    "manifest_digest",
    "endpoint_contract_digest",
    "configuration_digest",
    "resource_digest",
    "provider_home_digest",
    "auth_route_contract_digest",
    "network_policy_digest",
    "egress_guard_digest",
    "host_evidence_digest",
    "predecessor_receipt_digest",
    "predecessor_review_digest",
)


def _digest(character: str) -> str:
    return "sha256:" + character * 64


def _bindings() -> dict[str, str]:
    return {
        field: _digest(format(index + 1, "x"))
        for index, field in enumerate(_BINDING_FIELDS)
    }


def _build() -> dict[str, object]:
    return build_screen_operator_risk_acceptance(
        collector_identity_digest=_digest("a"),
        operator_identity_digest=_digest("b"),
        reviewer_identity_digest=_digest("c"),
        collected_at_utc="2026-08-09T10:00:00Z",
        accepted_at_utc="2026-08-09T10:00:10Z",
        not_after_utc="2026-08-09T10:15:10Z",
        raw_nonsecret_artifact_digest=_digest("d"),
        acquisition_record_digest=_digest("e"),
        review_record_digest=_digest("f"),
        bindings=_bindings(),
    )


def _resign(value: dict[str, object]) -> dict[str, object]:
    value["self_digest"] = operator_risk_acceptance_self_digest(value)
    return value


class OperatorRiskAcceptanceTests(unittest.TestCase):
    def test_screen_builder_emits_the_exact_closed_non_authorizing_record(self) -> None:
        record = _build()

        self.assertEqual(
            set(record),
            {
                "record_type",
                "schema_version",
                "authorization_phase",
                "experiment_generation",
                "model",
                "reasoning_effort",
                "provider_evidence_status",
                "claim",
                "collector_identity_digest",
                "operator_identity_digest",
                "reviewer_identity_digest",
                "collection_method",
                "collected_at_utc",
                "accepted_at_utc",
                "not_after_utc",
                "raw_nonsecret_artifact_digest",
                "acquisition_record_digest",
                "review_record_digest",
                "review_verdict",
                "independence",
                *_BINDING_FIELDS,
                "self_digest",
            },
        )
        self.assertEqual(record["record_type"], "stage_d_short_lived_operator_risk_acceptance_v1")
        self.assertEqual(record["schema_version"], 1)
        self.assertEqual(record["authorization_phase"], "screen")
        self.assertEqual(record["experiment_generation"], _GENERATION)
        self.assertEqual(record["model"], "gpt-5.6-sol")
        self.assertEqual(record["reasoning_effort"], "high")
        self.assertEqual(record["provider_evidence_status"], "backend-and-epoch-unavailable")
        self.assertEqual(
            record["claim"],
            "short-lived-same-route-risk-accepted-not-provider-freshness-or-backend-identity",
        )
        self.assertEqual(
            record["collection_method"],
            "same-frozen-route-nonsecret-host-operator-facts-v1",
        )
        self.assertEqual(record["review_verdict"], "accept-risk")
        self.assertIs(record["independence"], True)
        self.assertNotIn("authorized", record)
        self.assertNotIn("executable", record)
        self.assertEqual(validate_operator_risk_acceptance(record), record)

    def test_canonical_parser_round_trips_and_rejects_noncanonical_or_duplicate_json(self) -> None:
        record = _build()
        payload = operator_risk_acceptance_canonical_bytes(record)

        self.assertEqual(parse_operator_risk_acceptance(payload), record)
        with self.assertRaises(OperatorRiskAcceptanceError):
            parse_operator_risk_acceptance(b" " + payload)
        duplicate = payload[:-1] + b',"schema_version":1}'
        with self.assertRaises(OperatorRiskAcceptanceError):
            parse_operator_risk_acceptance(duplicate)
        with self.assertRaises(OperatorRiskAcceptanceError):
            parse_operator_risk_acceptance(payload.decode("utf-8"))

    def test_missing_and_extra_fields_fail_closed_even_when_resigned(self) -> None:
        valid = _build()
        for field in tuple(valid):
            with self.subTest(missing=field):
                candidate = deepcopy(valid)
                del candidate[field]
                if field != "self_digest":
                    _resign(candidate)
                with self.assertRaises(OperatorRiskAcceptanceError):
                    validate_operator_risk_acceptance(candidate)

        candidate = _build()
        candidate["provider_freshness"] = "fresh"
        _resign(candidate)
        with self.assertRaises(OperatorRiskAcceptanceError):
            validate_operator_risk_acceptance(candidate)

    def test_exact_identity_status_claim_method_verdict_and_independence_are_closed(self) -> None:
        mutations: tuple[tuple[str, object], ...] = (
            ("record_type", "stage_d_short_lived_operator_risk_acceptance_v2"),
            ("schema_version", 1.0),
            ("authorization_phase", "canary"),
            ("experiment_generation", "ghb-stage-d-g10-gpt-5p6-sol-high-e3"),
            ("model", "gpt-5.6"),
            ("reasoning_effort", "medium"),
            ("provider_evidence_status", "provider-fresh"),
            ("claim", "backend-identity-confirmed"),
            ("collection_method", "operator-defined-method"),
            ("review_verdict", "pass"),
            ("independence", False),
            ("independence", 1),
        )
        for field, wrong_value in mutations:
            with self.subTest(field=field, wrong_value=wrong_value):
                candidate = _build()
                candidate[field] = wrong_value
                _resign(candidate)
                with self.assertRaises(OperatorRiskAcceptanceError):
                    validate_operator_risk_acceptance(candidate)

    def test_all_identities_are_digests_and_pairwise_independent(self) -> None:
        identity_fields = (
            "collector_identity_digest",
            "operator_identity_digest",
            "reviewer_identity_digest",
        )
        for field in identity_fields:
            with self.subTest(invalid_digest=field):
                candidate = _build()
                candidate[field] = "collector@example.test"
                _resign(candidate)
                with self.assertRaises(OperatorRiskAcceptanceError):
                    validate_operator_risk_acceptance(candidate)

        for first, second in (
            ("collector_identity_digest", "operator_identity_digest"),
            ("collector_identity_digest", "reviewer_identity_digest"),
            ("operator_identity_digest", "reviewer_identity_digest"),
        ):
            with self.subTest(same_identity=(first, second)):
                candidate = _build()
                candidate[second] = candidate[first]
                _resign(candidate)
                with self.assertRaises(OperatorRiskAcceptanceError):
                    validate_operator_risk_acceptance(candidate)

    def test_acceptance_window_is_positive_at_most_900_seconds_and_uses_canonical_utc(self) -> None:
        mutations = (
            ("collected_at_utc", "2026-08-09T10:00:00+00:00"),
            ("collected_at_utc", "2026-08-09T10:00:00.0Z"),
            ("collected_at_utc", "2026-08-09T10:00:11Z"),
            ("not_after_utc", "2026-08-09T10:00:10Z"),
            ("not_after_utc", "2026-08-09T10:15:11Z"),
        )
        for field, wrong_value in mutations:
            with self.subTest(field=field, wrong_value=wrong_value):
                candidate = _build()
                candidate[field] = wrong_value
                _resign(candidate)
                with self.assertRaises(OperatorRiskAcceptanceError):
                    validate_operator_risk_acceptance(candidate)

    def test_verifier_rejects_future_rollback_expired_and_wrong_phase(self) -> None:
        valid = _build()
        cases = (
            (datetime(2026, 8, 9, 10, 0, 9, tzinfo=timezone.utc), "screen"),
            (datetime(2026, 8, 9, 10, 15, 11, tzinfo=timezone.utc), "screen"),
            (_NOW, "formal"),
        )
        for now_utc, phase in cases:
            with self.subTest(now_utc=now_utc, phase=phase):
                with self.assertRaises(OperatorRiskAcceptanceError):
                    verify_operator_risk_acceptance(
                        valid,
                        now_utc=now_utc,
                        expected_authorization_phase=phase,
                        expected_bindings=_bindings(),
                    )

        future = _build()
        future["collected_at_utc"] = "2026-08-09T10:06:00Z"
        future["accepted_at_utc"] = "2026-08-09T10:06:10Z"
        future["not_after_utc"] = "2026-08-09T10:21:10Z"
        _resign(future)
        with self.assertRaises(OperatorRiskAcceptanceError):
            verify_operator_risk_acceptance(
                future,
                now_utc=_NOW,
                expected_authorization_phase="screen",
                expected_bindings=_bindings(),
            )

    def test_raw_acquisition_review_and_binding_digests_fail_closed(self) -> None:
        digest_fields = (
            "raw_nonsecret_artifact_digest",
            "acquisition_record_digest",
            "review_record_digest",
            *_BINDING_FIELDS,
        )
        for field in digest_fields:
            with self.subTest(field=field):
                candidate = _build()
                candidate[field] = "secret-or-raw-text"
                _resign(candidate)
                with self.assertRaises(OperatorRiskAcceptanceError):
                    validate_operator_risk_acceptance(candidate)

    def test_verifier_binds_every_route_source_host_and_predecessor_digest(self) -> None:
        for field in _BINDING_FIELDS:
            with self.subTest(field=field):
                candidate = _build()
                candidate[field] = _digest("0")
                _resign(candidate)
                with self.assertRaises(OperatorRiskAcceptanceError):
                    verify_operator_risk_acceptance(
                        candidate,
                        now_utc=_NOW,
                        expected_authorization_phase="screen",
                        expected_bindings=_bindings(),
                    )

        with self.assertRaises(OperatorRiskAcceptanceError):
            verify_operator_risk_acceptance(
                _build(),
                now_utc=_NOW,
                expected_authorization_phase="screen",
                expected_bindings={**_bindings(), "open_binding": _digest("0")},
            )

    def test_self_digest_drift_is_rejected(self) -> None:
        candidate = _build()
        candidate["self_digest"] = _digest("0")

        with self.assertRaises(OperatorRiskAcceptanceError):
            validate_operator_risk_acceptance(candidate)

    def test_formal_record_is_dormant_parse_and_validate_only(self) -> None:
        formal = _build()
        formal["authorization_phase"] = "formal"
        _resign(formal)
        payload = json.dumps(
            formal,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")

        parsed = parse_operator_risk_acceptance(payload)
        self.assertEqual(parsed["authorization_phase"], "formal")
        self.assertEqual(
            verify_operator_risk_acceptance(
                parsed,
                now_utc=_NOW,
                expected_authorization_phase="formal",
                expected_bindings=_bindings(),
            ),
            parsed,
        )


if __name__ == "__main__":
    unittest.main()
