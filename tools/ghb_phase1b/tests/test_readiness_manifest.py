from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

from tools.ghb_phase1b.readiness_manifest import (
    READINESS_MANIFEST_FIELDS,
    ReadinessManifestError,
    canonical_readiness_manifest_digest,
    parse_historical_readiness_manifest,
    validate_dormant_e4_readiness_manifest,
    validate_dormant_e4_readiness_bundle,
    validate_e4_readiness_manifest_v3,
    validate_historical_readiness_manifest,
    validate_readiness_manifest,
)


def _manifest() -> dict[str, object]:
    body: dict[str, object] = {
        "record_type": "stage-d-readiness-manifest-v2",
        "schema_version": 2,
        "experiment_generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e3",
        "implementation_head": "a" * 40,
        "runtime_commit": "b" * 40,
        "source_digest": "sha256:" + "1" * 64,
        "test_count": 274,
        "executed_count": 273,
        "skip_count": 1,
        "test_command": "python3 -m unittest discover -v -s tools/ghb_phase1b/tests -t .",
        "test_receipt_path": "docs/evidence/20260805-ghb-stage-d-test-receipt.json",
        "test_receipt_digest": "sha256:" + "4" * 64,
        "route_readiness_path": "docs/evidence/20260805-ghb-stage-d-e2-route-readiness.json",
        "route_readiness_digest": "sha256:" + "2" * 64,
        "run_manifest_path": "docs/evidence/20260805-ghb-stage-d-pre-canary-hardening-run-manifest.json",
        "run_manifest_digest": "sha256:" + "3" * 64,
        "authority_deployment_path": "docs/evidence/20260805-ghb-stage-d-authority-deployment-evidence.json",
        "authority_deployment_digest": "sha256:" + "5" * 64,
        "auth_metadata_digest": "sha256:" + "6" * 64,
        "auth_route_contract_digest": "sha256:" + "7" * 64,
        "network_policy_digest": "sha256:" + "8" * 64,
        "egress_guard_digest": "sha256:" + "9" * 64,
        "credential_boundary": True,
        "status": "prepared-not-authorized",
        "provider_calls": 0,
        "credentials_read": False,
        "canary_authorized": False,
        "screen_authorized": False,
        "formal_authorized": False,
        "model_call_count": 0,
    }
    body["digest"] = canonical_readiness_manifest_digest(body)
    return body


def _e4_manifest() -> dict[str, object]:
    value = _manifest()
    value["record_type"] = "stage-d-readiness-manifest-v3"
    value["schema_version"] = 3
    value["experiment_generation"] = "ghb-stage-d-g10-gpt-5p6-sol-high-e4"
    value["digest"] = canonical_readiness_manifest_digest(
        {key: item for key, item in value.items() if key != "digest"}
    )
    return value


def _bind_packet_to_readiness_manifest(
    packet: dict[str, object],
    context: dict[str, object],
    readiness_manifest_digest: str,
) -> tuple[dict[str, object], dict[str, object], str]:
    """Re-sign the pure test fixture after binding its phase manifest to v3 readiness."""

    from tools.ghb_phase1b.authorization import (
        dormant_e4_authorization_scope_digest,
        dormant_e4_packet_self_digest,
    )
    from tools.ghb_phase1b.manifest import dormant_e4_manifest_self_digest
    from tools.ghb_phase1b.operator_risk_acceptance import (
        operator_risk_acceptance_self_digest,
    )
    from tools.ghb_phase1b.tests.test_authorization_packet import _canonical_digest

    packet = json.loads(json.dumps(packet))
    context = json.loads(json.dumps(context))
    manifest = context["manifest"]
    manifest["readiness_manifest_digest"] = readiness_manifest_digest
    manifest["self_digest"] = dormant_e4_manifest_self_digest(manifest)

    risk = context["operator_risk_acceptance"]
    review = context["operator_risk_review"]
    risk["manifest_digest"] = manifest["self_digest"]
    risk_subject = {
        key: item
        for key, item in risk.items()
        if key
        not in {"review_record_digest", "predecessor_review_digest", "self_digest"}
    }
    review["reviewed_risk_subject_digest"] = _canonical_digest(risk_subject)
    review["self_digest"] = _canonical_digest(
        {key: item for key, item in review.items() if key != "self_digest"}
    )
    risk["review_record_digest"] = review["self_digest"]
    risk["predecessor_review_digest"] = review["self_digest"]
    risk["self_digest"] = operator_risk_acceptance_self_digest(risk)

    packet["manifest_digest"] = manifest["self_digest"]
    packet["operator_risk_acceptance_digest"] = risk["self_digest"]
    packet["operator_risk_review_digest"] = review["self_digest"]
    packet["model_digest"] = risk["self_digest"]
    packet["authorization_scope_digest"] = dormant_e4_authorization_scope_digest(packet)
    packet["self_digest"] = dormant_e4_packet_self_digest(packet)
    return packet, context, str(packet["authorization_scope_digest"])


class _BehaviorManifest(dict[str, object]):
    def __init__(self, value: dict[str, object]) -> None:
        super().__init__(value)
        self.callback_count = 0

    def __iter__(self):
        self.callback_count += 1
        raise RuntimeError("manifest mapping callback must not run")

    def items(self):
        self.callback_count += 1
        raise RuntimeError("manifest mapping callback must not run")


class ReadinessManifestTests(unittest.TestCase):
    def test_current_v2_validation_is_literal_e3_when_live_selector_moves(self) -> None:
        from tools.ghb_phase1b import readiness_manifest as readiness_module

        value = _manifest()
        with mock.patch.object(
            readiness_module,
            "LIVE_SOL_HIGH_GENERATION",
            "ghb-stage-d-g10-gpt-5p6-sol-high-e4",
        ):
            try:
                result = validate_readiness_manifest(
                    value, expected_implementation_head="a" * 40
                )
            except ReadinessManifestError:
                result = None
        self.assertIsNotNone(result)
        assert result is not None
        self.assertEqual(result["experiment_generation"], "ghb-stage-d-g10-gpt-5p6-sol-high-e3")

    def test_historical_e3_v2_parser_does_not_follow_a_future_live_alias(self) -> None:
        parser_globals = parse_historical_readiness_manifest.__globals__
        historical = _manifest()
        with mock.patch.dict(
            parser_globals,
            {
                "LIVE_SOL_HIGH_GENERATION": (
                    "ghb-stage-d-g10-gpt-5p6-sol-high-e4"
                )
            },
        ):
            try:
                parsed = parse_historical_readiness_manifest(historical)
            except ReadinessManifestError:
                parsed = None
            self.assertEqual(parsed, historical)
            with self.assertRaises(ReadinessManifestError):
                parse_historical_readiness_manifest(_e4_manifest())

    def test_dormant_e4_readiness_bundle_binds_phase_packet_risk_and_decisions(self) -> None:
        from tools.ghb_phase1b.tests.test_authorization_packet import _dormant_packet_case
        from tools.ghb_phase1b.tests.test_route_readiness import _e4_readiness

        packet, context, _scope = _dormant_packet_case("screen")
        phase_manifest = context["manifest"]
        route = _e4_readiness()
        route.update(
            {
                "auth_route_contract_digest": phase_manifest["auth_route_contract_digest"],
                "network_policy_digest": phase_manifest["network_policy_digest"],
                "egress_guard_digest": phase_manifest["egress_guard_digest"],
            }
        )
        route["digest"] = canonical_readiness_manifest_digest(
            {key: item for key, item in route.items() if key != "digest"}
        )
        readiness = _e4_manifest()
        readiness.update(
            {
                "source_digest": phase_manifest["source_digest"],
                "route_readiness_digest": route["digest"],
                "auth_route_contract_digest": phase_manifest["auth_route_contract_digest"],
                "network_policy_digest": phase_manifest["network_policy_digest"],
                "egress_guard_digest": phase_manifest["egress_guard_digest"],
            }
        )
        readiness["digest"] = canonical_readiness_manifest_digest(
            {key: item for key, item in readiness.items() if key != "digest"}
        )
        packet, context, scope = _bind_packet_to_readiness_manifest(
            packet, context, str(readiness["digest"])
        )
        verification_time = datetime(2026, 8, 9, 0, 8, tzinfo=timezone.utc)
        result = validate_dormant_e4_readiness_bundle(
            route_readiness=route,
            readiness_manifest=readiness,
            authorization_packet=packet,
            validation_context=context,
            expected_authorization_scope_digest=scope,
            verification_time_utc=verification_time,
        )
        self.assertEqual(result["operator_risk_acceptance_digest"], packet["operator_risk_acceptance_digest"])
        self.assertEqual(result["decision_contracts_digest"], packet["decision_contracts_digest"])
        self.assertIs(result["execution_locked"], True)

        forged_self_digest = dict(packet)
        forged_self_digest["self_digest"] = "sha256:" + "0" * 64
        with self.assertRaises(ReadinessManifestError):
            validate_dormant_e4_readiness_bundle(
                route_readiness=route,
                readiness_manifest=readiness,
                authorization_packet=forged_self_digest,
                validation_context=context,
                expected_authorization_scope_digest=scope,
                verification_time_utc=verification_time,
            )

        drifted_packet, drifted_context, _drifted_scope = _dormant_packet_case("screen")
        drifted_packet, drifted_context, _drifted_scope = (
            _bind_packet_to_readiness_manifest(
                drifted_packet,
                drifted_context,
                "sha256:" + "f" * 64,
            )
        )
        with self.assertRaises(ReadinessManifestError):
            validate_dormant_e4_readiness_bundle(
                route_readiness=route,
                readiness_manifest=readiness,
                authorization_packet=drifted_packet,
                validation_context=drifted_context,
                expected_authorization_scope_digest=_drifted_scope,
                verification_time_utc=verification_time,
            )

        drifted = dict(packet)
        drifted["decision_contracts_digest"] = "sha256:" + "0" * 64
        with self.assertRaises(ReadinessManifestError):
            validate_dormant_e4_readiness_bundle(
                route_readiness=route,
                readiness_manifest=readiness,
                authorization_packet=drifted,
                validation_context=context,
                expected_authorization_scope_digest=scope,
                verification_time_utc=verification_time,
            )

        class BehaviorString(str):
            def __new__(cls, value: str):
                result = super().__new__(cls, value)
                result.callback_count = 0
                return result

            def __eq__(self, other: object) -> bool:
                self.callback_count += 1
                return super().__eq__(other)

            __hash__ = str.__hash__

        hostile = BehaviorString(str(packet["decision_contracts_digest"]))
        callback_packet = dict(packet)
        callback_packet["decision_contracts_digest"] = hostile
        with self.assertRaises(ReadinessManifestError):
            validate_dormant_e4_readiness_bundle(
                route_readiness=route,
                readiness_manifest=readiness,
                authorization_packet=callback_packet,
                validation_context=context,
                expected_authorization_scope_digest=scope,
                verification_time_utc=verification_time,
            )
        self.assertEqual(hostile.callback_count, 0)

    def test_e3_v2_manifest_is_historical_and_dormant_e4_requires_v3(self) -> None:
        historical = _manifest()
        e4 = _e4_manifest()

        self.assertEqual(parse_historical_readiness_manifest(historical), historical)
        self.assertEqual(validate_e4_readiness_manifest_v3(e4), e4)
        with self.assertRaises(ReadinessManifestError):
            validate_dormant_e4_readiness_manifest(historical)
        with self.assertRaises(ReadinessManifestError):
            parse_historical_readiness_manifest(e4)
        with self.assertRaises(ReadinessManifestError):
            validate_readiness_manifest(e4)

    def test_new_manifest_boundaries_are_closed_canonical_and_callback_free(self) -> None:
        for validator, baseline in (
            (validate_dormant_e4_readiness_manifest, _e4_manifest()),
            (parse_historical_readiness_manifest, _manifest()),
        ):
            with self.subTest(validator=validator.__name__, mutation="extra"):
                candidate = dict(baseline)
                candidate["execution_allowed"] = True
                candidate["digest"] = canonical_readiness_manifest_digest(
                    {key: item for key, item in candidate.items() if key != "digest"}
                )
                with self.assertRaises(ReadinessManifestError):
                    validator(candidate)
            hostile = _BehaviorManifest(baseline)
            with self.subTest(validator=validator.__name__, mutation="callback"):
                with self.assertRaises(ReadinessManifestError):
                    validator(hostile)
                self.assertEqual(hostile.callback_count, 0)

    def test_root_validation_rejects_ancestor_runtime_even_when_source_matches(self) -> None:
        value = _manifest()
        current = "c" * 40
        value["implementation_head"] = "a" * 40
        value["runtime_commit"] = "a" * 40
        value["digest"] = canonical_readiness_manifest_digest(
            {key: item for key, item in value.items() if key != "digest"}
        )
        completed = subprocess.CompletedProcess([], 0, stdout=(current + "\n").encode(), stderr=b"")
        def source_digest(_root: object, commit: str) -> str:
            return value["source_digest"] if commit == "a" * 40 else "sha256:" + "9" * 64
        with mock.patch("tools.ghb_phase1b.readiness_manifest._git", return_value=completed), \
             mock.patch(
                 "tools.ghb_phase1b.readiness_manifest._source_digest_at_commit",
                 side_effect=source_digest,
             ):
            with self.assertRaises(ReadinessManifestError):
                validate_readiness_manifest(value, root=__import__("pathlib").Path.cwd())

    def test_tracked_e2_readiness_manifest_is_historical_parse_only(self) -> None:
        path = (
            __import__("pathlib").Path(__file__).parents[2]
            / ".."
            / "docs"
            / "evidence"
            / "20260805-ghb-stage-d-e2-readiness-manifest.json"
        ).resolve()
        value = json.loads(path.read_text(encoding="utf-8"))
        validate_historical_readiness_manifest(value)
        with self.assertRaises(ReadinessManifestError):
            validate_readiness_manifest(value)

    def test_valid_manifest_is_closed_and_recomputable(self) -> None:
        value = _manifest()
        self.assertEqual(set(value), READINESS_MANIFEST_FIELDS)
        validate_readiness_manifest(value, expected_implementation_head="a" * 40)

    def test_missing_run_manifest_binding_is_rejected(self) -> None:
        value = _manifest()
        value.pop("run_manifest_digest")
        with self.assertRaises(ReadinessManifestError):
            validate_readiness_manifest(value)

    def test_authorizing_state_is_rejected(self) -> None:
        value = _manifest()
        value["canary_authorized"] = True
        value["digest"] = canonical_readiness_manifest_digest(
            {key: item for key, item in value.items() if key != "digest"}
        )
        with self.assertRaises(ReadinessManifestError):
            validate_readiness_manifest(value)

    def test_live_manifest_requires_route_bindings_and_zero_model(self) -> None:
        baseline = _manifest()
        expected = {
            "expected_experiment_generation": baseline["experiment_generation"],
            "expected_auth_metadata_digest": baseline["auth_metadata_digest"],
            "expected_auth_route_contract_digest": baseline["auth_route_contract_digest"],
            "expected_network_policy_digest": baseline["network_policy_digest"],
            "expected_egress_guard_digest": baseline["egress_guard_digest"],
        }
        mutations = (
            ("experiment_generation", "ghb-stage-d-g10-gpt-5p6-sol-high-e2"),
            ("auth_metadata_digest", "sha256:" + "a" * 64),
            ("auth_route_contract_digest", "sha256:" + "a" * 64),
            ("network_policy_digest", "sha256:" + "a" * 64),
            ("egress_guard_digest", "sha256:" + "a" * 64),
            ("model_call_count", 1),
        )
        for field, replacement in mutations:
            with self.subTest(field=field):
                value = _manifest()
                value[field] = replacement
                value["digest"] = canonical_readiness_manifest_digest(
                    {key: item for key, item in value.items() if key != "digest"}
                )
                with self.assertRaises(ReadinessManifestError):
                    validate_readiness_manifest(value, **expected)

    def test_head_drift_is_rejected(self) -> None:
        value = _manifest()
        with self.assertRaises(ReadinessManifestError):
            validate_readiness_manifest(value, expected_implementation_head="c" * 40)

    def test_root_validation_recomputes_route_body_digest(self) -> None:
        source = (
            __import__("pathlib").Path(__file__).parents[2]
            / ".."
            / "docs"
            / "evidence"
        ).resolve()
        with tempfile.TemporaryDirectory() as raw:
            root = __import__("pathlib").Path(raw)
            route_name = "route.json"
            run_name = "run.json"
            manifest_name = "manifest.json"
            route = json.loads((source / "20260805-ghb-stage-d-e2-route-readiness.json").read_text())
            run = json.loads((source / "20260805-ghb-stage-d-pre-canary-hardening-run-manifest.json").read_text())
            manifest = json.loads(
                (
                    source / "20260805-ghb-stage-d-e2-readiness-manifest.json"
                ).read_text()
            )
            route["model_call_count"] = 1
            (root / route_name).write_text(json.dumps(route, separators=(",", ":")))
            (root / run_name).write_text(json.dumps(run, separators=(",", ":")))
            manifest["route_readiness_path"] = route_name
            manifest["run_manifest_path"] = run_name
            manifest["digest"] = canonical_readiness_manifest_digest(
                {key: item for key, item in manifest.items() if key != "digest"}
            )
            (root / manifest_name).write_text(json.dumps(manifest, separators=(",", ":")))
            with self.assertRaises(ReadinessManifestError):
                validate_historical_readiness_manifest(
                    json.loads((root / manifest_name).read_text()), root=root
                )

    def test_root_validation_rejects_runtime_commit_source_digest_drift(self) -> None:
        source = (
            __import__("pathlib").Path(__file__).parents[2]
            / ".."
            / "docs"
            / "evidence"
        ).resolve()
        with tempfile.TemporaryDirectory() as raw:
            root = __import__("pathlib").Path(raw)
            for name in (
                "20260805-ghb-stage-d-e2-route-readiness.json",
                "20260805-ghb-stage-d-pre-canary-hardening-run-manifest.json",
                "20260805-ghb-stage-d-authority-deployment-evidence.json",
            ):
                shutil.copy2(source / name, root / name)
            manifest = json.loads(
                (
                    source / "20260805-ghb-stage-d-e2-readiness-manifest.json"
                ).read_text()
            )
            manifest["runtime_commit"] = "f7977d98d1ac91f7414d10cafbd0d82c648ebc19"
            manifest["digest"] = canonical_readiness_manifest_digest(
                {key: item for key, item in manifest.items() if key != "digest"}
            )
            with self.assertRaises(ReadinessManifestError):
                validate_historical_readiness_manifest(manifest, root=root)


if __name__ == "__main__":
    unittest.main()
