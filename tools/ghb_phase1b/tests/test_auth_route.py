from __future__ import annotations

import hashlib
import json
import unittest
from collections.abc import Callable, Iterator, Mapping

from tools.ghb_phase1b.auth_route import (
    AuthRouteError,
    auth_route_contract_digest,
    build_auth_route_contract,
    build_e4_auth_route_contract_v2,
    parse_historical_e3_auth_route_contract_v1,
    parse_historical_auth_route_contract,
    validate_e4_auth_route_contract_v2,
    validate_dormant_e4_auth_route_contract,
    validate_auth_route_contract,
)


_AUTH_METADATA_DIGEST = (
    "sha256:244227d53636d5c64fd93a2799fa47c6e333b9fb08e43de61418fa7cb9277d87"
)
_ENDPOINT_DIGEST = "sha256:" + "1" * 64
_PROVIDER_HOME_DIGEST = "sha256:" + "2" * 64
_ROUTE_DIGEST = (
    "sha256:8389165bc6585e33cb03d3428c67c077a35583b65e12b105877888ecd1833f8a"
)


def _valid_auth_metadata() -> dict[str, object]:
    return {
        "record_type": "stage_d_codex_auth_metadata_v1",
        "auth_contract_id": "codex-cli-0.146.0-chatgpt",
        "auth_mode": "chatgpt",
        "auth_metadata_digest": _AUTH_METADATA_DIGEST,
    }


def _valid_contract() -> dict[str, object]:
    return {
        "record_type": "stage_d_auth_egress_route_contract_v1",
        "contract_id": "stage-d-chatgpt-route-v1",
        "experiment_generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e3",
        "provider_id": "openai",
        "endpoint_contract_digest": _ENDPOINT_DIGEST,
        "auth_mode": "chatgpt",
        "auth_metadata_digest": _AUTH_METADATA_DIGEST,
        "provider_home_digest": _PROVIDER_HOME_DIGEST,
        "connect_host": "chatgpt.com",
        "connect_port": 443,
        "sni_host": "chatgpt.com",
        "path_observation": "/backend-api",
        "path_enforced": False,
        "credential_material": "excluded",
        "self_digest": _ROUTE_DIGEST,
    }


def _valid_e4_contract() -> dict[str, object]:
    value = _valid_contract()
    value.update(
        {
            "record_type": "stage_d_auth_egress_route_contract_v2",
            "contract_id": "stage-d-chatgpt-route-v2",
            "experiment_generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e4",
        }
    )
    return _replace_self_digest(value)


def _replace_self_digest(value: dict[str, object]) -> dict[str, object]:
    body = dict(value)
    body.pop("self_digest", None)
    encoded = json.dumps(
        body,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")
    value["self_digest"] = "sha256:" + hashlib.sha256(encoded).hexdigest()
    return value


def _replace_auth_metadata_digest(value: dict[str, object]) -> dict[str, object]:
    projection = {
        field: value[field]
        for field in ("record_type", "auth_contract_id", "auth_mode")
    }
    encoded = json.dumps(
        projection,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")
    value["auth_metadata_digest"] = "sha256:" + hashlib.sha256(encoded).hexdigest()
    return value


class _LookupFailureMapping(Mapping[str, object]):
    def __init__(self, keys: tuple[str, ...]) -> None:
        self._keys = keys

    def __getitem__(self, key: str) -> object:
        raise RuntimeError("controlled-sensitive-callback-text")

    def __iter__(self) -> Iterator[str]:
        return iter(self._keys)

    def __len__(self) -> int:
        return len(self._keys)


class AuthRouteTests(unittest.TestCase):
    def test_explicit_e3_history_and_e4_candidate_entrypoints_do_not_reinterpret_live(self) -> None:
        e4 = _valid_e4_contract()
        e3 = _valid_contract()
        self.assertEqual(validate_e4_auth_route_contract_v2(e4), e4)
        self.assertEqual(parse_historical_e3_auth_route_contract_v1(e3), e3)
        with self.assertRaises(AuthRouteError):
            validate_e4_auth_route_contract_v2(e3)
        with self.assertRaises(AuthRouteError):
            parse_historical_e3_auth_route_contract_v1(e4)
        built = build_e4_auth_route_contract_v2(
            provider_id="openai",
            endpoint_contract_digest=_ENDPOINT_DIGEST,
            auth_metadata=_valid_auth_metadata(),
            provider_home_digest=_PROVIDER_HOME_DIGEST,
        )
        self.assertEqual(built, e4)

    def test_e4_route_v2_is_dormant_and_e3_route_v1_is_historical(self) -> None:
        e4 = _valid_e4_contract()
        historical = _valid_contract()

        self.assertEqual(validate_dormant_e4_auth_route_contract(e4), e4)
        self.assertEqual(parse_historical_auth_route_contract(historical), historical)
        with self.assertRaises(AuthRouteError):
            validate_dormant_e4_auth_route_contract(historical)
        with self.assertRaises(AuthRouteError):
            parse_historical_auth_route_contract(e4)
        with self.assertRaises(AuthRouteError):
            validate_auth_route_contract(e4)

    def test_dormant_and_historical_routes_are_closed_and_canonical(self) -> None:
        for validator, baseline in (
            (validate_dormant_e4_auth_route_contract, _valid_e4_contract()),
            (parse_historical_auth_route_contract, _valid_contract()),
        ):
            with self.subTest(validator=validator.__name__, mutation="extra"):
                candidate = dict(baseline)
                candidate["execution_allowed"] = True
                _replace_self_digest(candidate)
                with self.assertRaises(AuthRouteError):
                    validator(candidate)
            with self.subTest(validator=validator.__name__, mutation="digest"):
                candidate = dict(baseline)
                candidate["self_digest"] = "sha256:" + "0" * 64
                with self.assertRaises(AuthRouteError):
                    validator(candidate)

    def test_new_route_boundaries_reject_mapping_callbacks(self) -> None:
        hostile = _LookupFailureMapping(tuple(_valid_contract()))
        for validator in (
            validate_dormant_e4_auth_route_contract,
            parse_historical_auth_route_contract,
        ):
            with self.subTest(validator=validator.__name__):
                self._assert_callback_failure_is_normalized(lambda: validator(hostile))

    def _assert_callback_failure_is_normalized(
        self, callback: Callable[[], object]
    ) -> None:
        try:
            callback()
        except AuthRouteError as error:
            if str(error) != "Stage D auth route contract is invalid":
                raise self.failureException(
                    "public Mapping failure did not use the fixed error"
                ) from None
            if "controlled-sensitive-callback-text" in str(error):
                raise self.failureException(
                    "public Mapping failure disclosed callback text"
                ) from None
            return
        except Exception:
            raise self.failureException(
                "public Mapping callback failure was not normalized"
            ) from None
        self.fail("public Mapping callback failure was accepted")

    def test_builds_the_hand_checked_exact_e3_route(self) -> None:
        contract = build_auth_route_contract(
            provider_id="openai",
            endpoint_contract_digest=_ENDPOINT_DIGEST,
            auth_metadata=_valid_auth_metadata(),
            provider_home_digest=_PROVIDER_HOME_DIGEST,
        )

        self.assertEqual(contract, _valid_contract())
        self.assertEqual(contract["connect_host"], "chatgpt.com")
        self.assertIs(contract["path_enforced"], False)
        self.assertEqual(validate_auth_route_contract(contract), contract)

    def test_digest_matches_the_hand_checked_canonical_fixture(self) -> None:
        contract = _valid_contract()

        self.assertEqual(auth_route_contract_digest(contract), _ROUTE_DIGEST)
        contract["self_digest"] = "producer-supplied-value-is-not-trusted"
        self.assertEqual(auth_route_contract_digest(contract), _ROUTE_DIGEST)

    def test_missing_or_extra_fields_are_rejected(self) -> None:
        valid = _valid_contract()
        for field in tuple(valid):
            with self.subTest(missing=field):
                candidate = dict(valid)
                del candidate[field]
                if field != "self_digest":
                    _replace_self_digest(candidate)
                with self.assertRaises(AuthRouteError):
                    validate_auth_route_contract(candidate)

        candidate = _valid_contract()
        candidate["allowed_connect_hosts"] = ["chatgpt.com"]
        _replace_self_digest(candidate)
        with self.assertRaises(AuthRouteError):
            validate_auth_route_contract(candidate)

    def test_every_fixed_route_value_fails_closed_when_drifted(self) -> None:
        mutations: tuple[tuple[str, object], ...] = (
            ("record_type", "stage_d_auth_egress_route_contract_v2"),
            ("contract_id", "stage-d-chatgpt-route-v2"),
            ("experiment_generation", "ghb-stage-d-g10-gpt-5p6-sol-high-e2"),
            ("provider_id", "other-provider"),
            ("auth_mode", "api_key"),
            ("connect_host", "other.example"),
            ("connect_port", 8443),
            ("sni_host", "other.example"),
            ("path_observation", "/v1/responses"),
            ("path_enforced", True),
            ("credential_material", "included"),
        )
        for field, wrong_value in mutations:
            with self.subTest(field=field):
                candidate = _valid_contract()
                candidate[field] = wrong_value
                _replace_self_digest(candidate)
                with self.assertRaises(AuthRouteError):
                    validate_auth_route_contract(candidate)

    def test_fixed_scalar_types_are_exact(self) -> None:
        mutations: tuple[tuple[str, object], ...] = (
            ("connect_port", 443.0),
            ("path_enforced", 0),
        )
        for field, wrong_value in mutations:
            with self.subTest(field=field):
                candidate = _valid_contract()
                candidate[field] = wrong_value
                _replace_self_digest(candidate)
                with self.assertRaises(AuthRouteError):
                    validate_auth_route_contract(candidate)

    def test_wildcard_and_second_host_are_rejected(self) -> None:
        candidates: tuple[object, ...] = (
            "*.openai.com",
            ["chatgpt.com", "api.openai.com"],
        )
        for connect_host in candidates:
            with self.subTest(connect_host=connect_host):
                candidate = _valid_contract()
                candidate["connect_host"] = connect_host
                _replace_self_digest(candidate)
                with self.assertRaises(AuthRouteError):
                    validate_auth_route_contract(candidate)

    def test_chatgpt_auth_cannot_be_combined_with_api_host(self) -> None:
        candidate = _valid_contract()
        candidate["connect_host"] = "api.openai.com"
        candidate["sni_host"] = "api.openai.com"
        _replace_self_digest(candidate)

        with self.assertRaises(AuthRouteError):
            validate_auth_route_contract(candidate)

    def test_binding_digests_must_be_lowercase_sha256_values(self) -> None:
        invalid_digests = (
            ("endpoint_contract_digest", "sha256:" + "1" * 63),
            ("auth_metadata_digest", "sha256:" + "G" * 64),
            ("provider_home_digest", "2" * 64),
        )
        for field, wrong_value in invalid_digests:
            with self.subTest(field=field):
                candidate = _valid_contract()
                candidate[field] = wrong_value
                _replace_self_digest(candidate)
                with self.assertRaises(AuthRouteError):
                    validate_auth_route_contract(candidate)

    def test_invalid_self_digest_is_rejected(self) -> None:
        for wrong_value in ("not-a-digest", "sha256:" + "0" * 64):
            with self.subTest(wrong_value=wrong_value):
                candidate = _valid_contract()
                candidate["self_digest"] = wrong_value
                with self.assertRaises(AuthRouteError):
                    validate_auth_route_contract(candidate)

    def test_builder_rejects_self_consistent_wrong_auth_metadata_identity(self) -> None:
        mutations: tuple[tuple[str, object], ...] = (
            ("record_type", "stage_d_codex_auth_metadata_v2"),
            ("auth_contract_id", "another-auth-contract"),
            ("auth_mode", "api_key"),
        )
        for field, wrong_value in mutations:
            with self.subTest(field=field):
                metadata = _valid_auth_metadata()
                metadata[field] = wrong_value
                _replace_auth_metadata_digest(metadata)
                with self.assertRaises(AuthRouteError):
                    build_auth_route_contract(
                        provider_id="openai",
                        endpoint_contract_digest=_ENDPOINT_DIGEST,
                        auth_metadata=metadata,
                        provider_home_digest=_PROVIDER_HOME_DIGEST,
                    )

    def test_builder_rejects_auth_metadata_digest_mismatch_or_extra_field(self) -> None:
        mutations: tuple[tuple[str, object], ...] = (
            ("auth_metadata_digest", "sha256:" + "0" * 64),
            ("unexpected", "field"),
        )
        for field, wrong_value in mutations:
            with self.subTest(field=field):
                metadata = _valid_auth_metadata()
                metadata[field] = wrong_value
                with self.assertRaises(AuthRouteError):
                    build_auth_route_contract(
                        provider_id="openai",
                        endpoint_contract_digest=_ENDPOINT_DIGEST,
                        auth_metadata=metadata,
                        provider_home_digest=_PROVIDER_HOME_DIGEST,
                    )

    def test_builder_rejects_invalid_explicit_bindings(self) -> None:
        arguments = {
            "provider_id": "openai",
            "endpoint_contract_digest": _ENDPOINT_DIGEST,
            "auth_metadata": _valid_auth_metadata(),
            "provider_home_digest": _PROVIDER_HOME_DIGEST,
        }
        mutations = (
            ("provider_id", "other-provider"),
            ("endpoint_contract_digest", "invalid"),
            ("provider_home_digest", "invalid"),
        )
        for field, wrong_value in mutations:
            with self.subTest(field=field):
                candidate = dict(arguments)
                candidate[field] = wrong_value
                with self.assertRaises(AuthRouteError):
                    build_auth_route_contract(**candidate)

    def test_non_canonical_json_values_are_rejected(self) -> None:
        candidate = _valid_contract()
        candidate["connect_port"] = float("nan")

        with self.assertRaises(AuthRouteError):
            auth_route_contract_digest(candidate)

    def test_public_mapping_callback_failures_use_the_fixed_error(self) -> None:
        self._assert_callback_failure_is_normalized(
            lambda: auth_route_contract_digest(
                _LookupFailureMapping(("record_type",))
            )
        )
        self._assert_callback_failure_is_normalized(
            lambda: validate_auth_route_contract(
                _LookupFailureMapping(tuple(_valid_contract()))
            )
        )
        self._assert_callback_failure_is_normalized(
            lambda: build_auth_route_contract(
                provider_id="openai",
                endpoint_contract_digest=_ENDPOINT_DIGEST,
                auth_metadata=_LookupFailureMapping(tuple(_valid_auth_metadata())),
                provider_home_digest=_PROVIDER_HOME_DIGEST,
            )
        )


if __name__ == "__main__":
    unittest.main()
