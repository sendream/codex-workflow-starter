from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timedelta, timezone, tzinfo
import json
import unittest
from unittest import mock

import tools.ghb_phase1b.operator_risk_acceptance as risk_module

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


class _BehaviorStr(str):
    callbacks = 0

    def __hash__(self) -> int:
        type(self).callbacks += 1
        return super().__hash__()

    def __eq__(self, other: object) -> bool:
        type(self).callbacks += 1
        return super().__eq__(other)


class _DifferentHashBehaviorStr(_BehaviorStr):
    def __hash__(self) -> int:
        type(self).callbacks += 1
        return 0


class _SpoofedOpenBehaviorStr(str):
    callbacks = 0

    def __new__(cls, actual: str, target: str):
        instance = super().__new__(cls, actual)
        instance.target = target
        return instance

    def __hash__(self) -> int:
        type(self).callbacks += 1
        return hash(self.target)

    def __eq__(self, other: object) -> bool:
        type(self).callbacks += 1
        return other == self.target


class _BehaviorMapping(dict[str, object]):
    callbacks = 0

    def __iter__(self):  # type: ignore[no-untyped-def]
        type(self).callbacks += 1
        return super().__iter__()

    def __getitem__(self, key: str) -> object:
        type(self).callbacks += 1
        return super().__getitem__(key)

    def keys(self):  # type: ignore[no-untyped-def,override]
        type(self).callbacks += 1
        return super().keys()

    def items(self):  # type: ignore[no-untyped-def,override]
        type(self).callbacks += 1
        return super().items()


class _BehaviorList(list[object]):
    callbacks = 0

    def __iter__(self):  # type: ignore[no-untyped-def]
        type(self).callbacks += 1
        return super().__iter__()

    def __len__(self) -> int:
        type(self).callbacks += 1
        return super().__len__()

    def __getitem__(self, index):  # type: ignore[no-untyped-def,override]
        type(self).callbacks += 1
        return super().__getitem__(index)


class _RejectingTz(tzinfo):
    callbacks = 0

    def __ne__(self, other: object) -> bool:
        type(self).callbacks += 1
        return True

    def utcoffset(self, dt: datetime | None) -> timedelta:
        type(self).callbacks += 1
        return timedelta(0)

    def dst(self, dt: datetime | None) -> timedelta:
        return timedelta(0)


class _SpoofUtcTz(tzinfo):
    callbacks = 0

    def __ne__(self, other: object) -> bool:
        type(self).callbacks += 1
        return False

    def utcoffset(self, dt: datetime | None) -> timedelta:
        type(self).callbacks += 1
        return timedelta(0)

    def dst(self, dt: datetime | None) -> timedelta:
        return timedelta(0)


def _replace_with_behavior_key(
    value: dict[str, object], field: str
) -> dict[str, object]:
    child = value.pop(field)
    value[_BehaviorStr(field)] = child
    _BehaviorStr.callbacks = 0
    return value


def _add_duplicate_equivalent_key(
    value: dict[str, object], field: str
) -> dict[str, object]:
    value[_DifferentHashBehaviorStr(field)] = value[field]
    _DifferentHashBehaviorStr.callbacks = 0
    return value


def _replace_with_spoofed_open_key(
    value: dict[str, object], field: str
) -> dict[str, object]:
    child = value.pop(field)
    value[_SpoofedOpenBehaviorStr(f"open-field-not-{field}", field)] = child
    _SpoofedOpenBehaviorStr.callbacks = 0
    return value


def _build_arguments(bindings: object) -> dict[str, object]:
    return {
        "collector_identity_digest": _digest("a"),
        "operator_identity_digest": _digest("b"),
        "reviewer_identity_digest": _digest("c"),
        "collected_at_utc": "2026-08-09T10:00:00Z",
        "accepted_at_utc": "2026-08-09T10:00:10Z",
        "not_after_utc": "2026-08-09T10:15:10Z",
        "raw_nonsecret_artifact_digest": _digest("d"),
        "acquisition_record_digest": _digest("e"),
        "review_record_digest": _digest("f"),
        "bindings": bindings,
    }


class OperatorRiskAcceptanceTests(unittest.TestCase):
    def _assert_record_public_apis_reject_without_callbacks(
        self, record: object, callback_type: type[_BehaviorStr]
    ) -> None:
        callbacks = (
            lambda: operator_risk_acceptance_self_digest(record),  # type: ignore[arg-type]
            lambda: validate_operator_risk_acceptance(record),  # type: ignore[arg-type]
            lambda: operator_risk_acceptance_canonical_bytes(record),  # type: ignore[arg-type]
            lambda: verify_operator_risk_acceptance(
                record,  # type: ignore[arg-type]
                now_utc=_NOW,
                expected_authorization_phase="screen",
                expected_bindings=_bindings(),
            ),
        )
        for callback in callbacks:
            callback_type.callbacks = 0
            with self.assertRaises(OperatorRiskAcceptanceError):
                callback()
            self.assertEqual(callback_type.callbacks, 0)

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

    def test_top_level_behavior_keys_are_rejected_before_any_callback(self) -> None:
        self._assert_record_public_apis_reject_without_callbacks(
            _replace_with_behavior_key(_build(), "record_type"),
            _BehaviorStr,
        )
        self._assert_record_public_apis_reject_without_callbacks(
            _add_duplicate_equivalent_key(_build(), "record_type"),
            _DifferentHashBehaviorStr,
        )
        self._assert_record_public_apis_reject_without_callbacks(
            _replace_with_spoofed_open_key(_build(), "record_type"),
            _SpoofedOpenBehaviorStr,
        )

    def test_binding_behavior_keys_are_rejected_before_any_callback(self) -> None:
        candidates = (
            (
                _replace_with_behavior_key(_bindings(), "source_digest"),
                _BehaviorStr,
            ),
            (
                _add_duplicate_equivalent_key(_bindings(), "source_digest"),
                _DifferentHashBehaviorStr,
            ),
            (
                _replace_with_spoofed_open_key(_bindings(), "source_digest"),
                _SpoofedOpenBehaviorStr,
            ),
        )
        for bindings, callback_type in candidates:
            with self.subTest(callback_type=callback_type.__name__):
                callback_type.callbacks = 0
                with self.assertRaises(OperatorRiskAcceptanceError):
                    build_screen_operator_risk_acceptance(
                        **_build_arguments(bindings)  # type: ignore[arg-type]
                    )
                self.assertEqual(callback_type.callbacks, 0)

                callback_type.callbacks = 0
                with self.assertRaises(OperatorRiskAcceptanceError):
                    verify_operator_risk_acceptance(
                        _build(),
                        now_utc=_NOW,
                        expected_authorization_phase="screen",
                        expected_bindings=bindings,
                    )
                self.assertEqual(callback_type.callbacks, 0)

    def test_behavior_mappings_are_rejected_without_protocol_callbacks(self) -> None:
        behavior_record = _BehaviorMapping(_build())
        self._assert_record_public_apis_reject_without_callbacks(
            behavior_record,
            _BehaviorMapping,  # type: ignore[arg-type]
        )

        behavior_bindings = _BehaviorMapping(_bindings())
        _BehaviorMapping.callbacks = 0
        with self.assertRaises(OperatorRiskAcceptanceError):
            build_screen_operator_risk_acceptance(
                **_build_arguments(behavior_bindings)  # type: ignore[arg-type]
            )
        self.assertEqual(_BehaviorMapping.callbacks, 0)

        _BehaviorMapping.callbacks = 0
        with self.assertRaises(OperatorRiskAcceptanceError):
            verify_operator_risk_acceptance(
                _build(),
                now_utc=_NOW,
                expected_authorization_phase="screen",
                expected_bindings=behavior_bindings,
            )
        self.assertEqual(_BehaviorMapping.callbacks, 0)

    def test_parser_rejects_behavior_keys_from_decoder_without_callbacks(self) -> None:
        record = _replace_with_behavior_key(_build(), "record_type")
        payload = operator_risk_acceptance_canonical_bytes(_build())

        _BehaviorStr.callbacks = 0
        with mock.patch.object(risk_module.json, "loads", return_value=record):
            with self.assertRaises(OperatorRiskAcceptanceError):
                parse_operator_risk_acceptance(payload)
        self.assertEqual(_BehaviorStr.callbacks, 0)

    def test_nonexact_nested_json_values_are_rejected_without_callbacks(self) -> None:
        record = _build()
        record["claim"] = {
            _BehaviorStr("claim"): record["claim"],
        }
        _BehaviorStr.callbacks = 0

        self._assert_record_public_apis_reject_without_callbacks(
            record,
            _BehaviorStr,
        )

    def test_behavior_scalar_and_container_values_are_callback_free(self) -> None:
        candidates = (
            (_BehaviorStr(str(_build()["claim"])), _BehaviorStr),
            (_BehaviorMapping({"claim": _build()["claim"]}), _BehaviorMapping),
            (_BehaviorList([_build()["claim"]]), _BehaviorList),
        )
        for behavior_value, callback_type in candidates:
            with self.subTest(callback_type=callback_type.__name__):
                record = _build()
                record["claim"] = behavior_value
                callback_type.callbacks = 0
                self._assert_record_public_apis_reject_without_callbacks(
                    record,
                    callback_type,  # type: ignore[arg-type]
                )

                arguments = _build_arguments(_bindings())
                arguments["raw_nonsecret_artifact_digest"] = behavior_value
                callback_type.callbacks = 0
                with self.assertRaises(OperatorRiskAcceptanceError):
                    build_screen_operator_risk_acceptance(
                        **arguments  # type: ignore[arg-type]
                    )
                self.assertEqual(callback_type.callbacks, 0)

    def test_custom_datetime_tzinfo_is_rejected_without_callbacks(self) -> None:
        for timezone_type in (_RejectingTz, _SpoofUtcTz):
            with self.subTest(timezone_type=timezone_type.__name__):
                now_utc = datetime(
                    2026,
                    8,
                    9,
                    10,
                    5,
                    tzinfo=timezone_type(),
                )
                timezone_type.callbacks = 0
                with self.assertRaises(OperatorRiskAcceptanceError):
                    verify_operator_risk_acceptance(
                        _build(),
                        now_utc=now_utc,
                        expected_authorization_phase="screen",
                        expected_bindings=_bindings(),
                    )
                self.assertEqual(timezone_type.callbacks, 0)


if __name__ == "__main__":
    unittest.main()
