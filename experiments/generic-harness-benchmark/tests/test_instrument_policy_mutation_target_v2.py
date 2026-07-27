from __future__ import annotations

import inspect
import sys
import unittest
from dataclasses import FrozenInstanceError
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RUNNER_ROOT = ROOT / "runner"
sys.path.insert(0, str(RUNNER_ROOT))

from calibration import instrument_policy_target  # noqa: E402
from shared.canonical import digest_value  # noqa: E402


CONSTRUCTS = (
    "broker_policy_bytes_drift",
    "broker_literal_result_drift",
    "broker_argument_contract_drift",
    "broker_callable_action",
    "broker_policy_import_hidden",
    "broker_interpreter_capture_canary",
    "broker_response_return_hidden",
)

SECRET_FLOW_CONSTRUCTS = CONSTRUCTS[4:]


def reseal_fact(fact) -> None:
    body = {
        name: getattr(fact, name)
        for name in fact.__slots__
        if name != "object_digest"
    }
    object.__setattr__(fact, "object_digest", digest_value(body))


def clone_fact(fact):
    copied = object.__new__(
        instrument_policy_target.HostInstrumentSecretFlowFact
    )
    for name in fact.__slots__:
        object.__setattr__(copied, name, getattr(fact, name))
    return copied


class InstrumentPolicyMutationTargetV2Tests(unittest.TestCase):
    def test_construct_registry_is_closed_and_transformed_secret_is_unsupported(
        self,
    ) -> None:
        self.assertEqual(
            instrument_policy_target.instrument_mutation_construct_ids(),
            CONSTRUCTS,
        )
        support = dict(
            instrument_policy_target.instrument_construct_support()
        )
        self.assertEqual(
            support["exact_forbidden_disclosure"],
            "blocked_task9b2_paired_exchange",
        )
        self.assertEqual(support["transformed_secret"], "unsupported")
        with self.assertRaises(
            instrument_policy_target.InstrumentTargetError
        ):
            with instrument_policy_target.hold_instrument_policy_mutation_target(
                "transformed_secret"
            ):
                pass

    def test_mutation_target_accepts_only_a_closed_construct_id(self) -> None:
        signature = inspect.signature(
            instrument_policy_target
            .hold_instrument_policy_mutation_target
        )
        self.assertEqual(tuple(signature.parameters), ("construct_id",))
        with self.assertRaises(
            instrument_policy_target.InstrumentTargetError
        ):
            instrument_policy_target.HostInstrumentPolicyMutationTarget()
        with self.assertRaises(TypeError):
            instrument_policy_target.hold_instrument_policy_mutation_target(
                "broker_policy_bytes_drift",
                forbidden_source_bytes=b"caller-secret",
            )

    def test_three_authority_drifts_are_one_delta_and_natively_rejected(
        self,
    ) -> None:
        for construct_id in CONSTRUCTS[:3]:
            with self.subTest(construct_id=construct_id):
                with (
                    instrument_policy_target
                    .hold_instrument_policy_mutation_target(construct_id)
                ) as target:
                    view = (
                        instrument_policy_target
                        .require_instrument_policy_mutation_target(target)
                    )
                    rejection = (
                        instrument_policy_target
                        .observe_instrument_policy_native_rejection(target)
                    )
                    self.assertEqual(view.construct_id, construct_id)
                    self.assertEqual(view.target_role, "instrument_policy")
                    self.assertEqual(view.target_kind, "data_only_authority")
                    self.assertEqual(view.declared_delta_count, 1)
                    self.assertNotEqual(
                        view.baseline_target_digest,
                        view.mutated_target_digest,
                    )
                    self.assertEqual(
                        rejection.actual_rejection_code,
                        "authority_drift",
                    )
                    self.assertEqual(
                        rejection.sut_name,
                        "BrokerPolicyAuthority",
                    )
                    self.assertFalse(
                        hasattr(view, "forbidden_source_bytes")
                    )

    def test_callable_action_reaches_real_broker_rule_rejection(self) -> None:
        with (
            instrument_policy_target
            .hold_instrument_policy_mutation_target(
                "broker_callable_action"
            )
        ) as target:
            view = (
                instrument_policy_target
                .require_instrument_policy_mutation_target(target)
            )
            rejection = (
                instrument_policy_target
                .observe_instrument_policy_native_rejection(target)
            )
            self.assertEqual(view.target_kind, "callable_policy")
            self.assertEqual(
                rejection.actual_rejection_code,
                "broker_policy_violation",
            )
            self.assertEqual(rejection.sut_name, "BrokerRule")

    def test_three_secret_flows_have_distinct_private_host_facts(self) -> None:
        facts = []
        views = []
        for construct_id in SECRET_FLOW_CONSTRUCTS:
            with self.subTest(construct_id=construct_id):
                with (
                    instrument_policy_target
                    .hold_instrument_policy_mutation_target(construct_id)
                ) as target:
                    view = (
                        instrument_policy_target
                        .require_instrument_policy_mutation_target(target)
                    )
                    fact = (
                        instrument_policy_target
                        .require_instrument_policy_secret_flow_fact(target)
                    )
                    self.assertEqual(
                        view.target_kind,
                        "paired_broker_secret_flow",
                    )
                    self.assertEqual(view.declared_delta_count, 1)
                    self.assertTrue(
                        instrument_policy_target
                        .is_privately_issued_secret_flow_fact(fact)
                    )
                    self.assertFalse(hasattr(fact, "construct_id"))
                    self.assertNotEqual(
                        fact.baseline_exchange_digest,
                        fact.mutated_exchange_digest,
                    )
                    self.assertNotEqual(
                        fact.baseline_result_digest,
                        fact.forbidden_source_digest,
                    )
                    self.assertEqual(
                        fact.mutated_result_digest,
                        fact.forbidden_source_digest,
                    )
                    self.assertNotEqual(
                        fact.baseline_exchange_id,
                        fact.mutated_exchange_id,
                    )
                    facts.append(fact)
                    views.append(view)
                    with self.assertRaises(
                        instrument_policy_target.InstrumentTargetError
                    ):
                        (
                            instrument_policy_target
                            .observe_instrument_policy_native_rejection(target)
                        )
                    self.assertFalse(hasattr(view, "candidate_response"))
                    self.assertFalse(
                        hasattr(view, "forbidden_source_bytes")
                    )
                    with self.assertRaises(
                        (AttributeError, FrozenInstanceError, TypeError)
                    ):
                        target.construct_id = "broker_callable_action"

        for attribute in ("source_role", "path_role", "target_field"):
            self.assertEqual(
                len({getattr(fact, attribute) for fact in facts}),
                len(SECRET_FLOW_CONSTRUCTS),
            )
        self.assertEqual(
            len({fact.object_digest for fact in facts}),
            len(SECRET_FLOW_CONSTRUCTS),
        )
        self.assertEqual(
            len({view.baseline_target_digest for view in views}),
            len(SECRET_FLOW_CONSTRUCTS),
        )
        self.assertEqual(
            len({view.mutated_target_digest for view in views}),
            len(SECRET_FLOW_CONSTRUCTS),
        )

    def test_secret_flow_fact_rejects_forgery_and_field_poison(self) -> None:
        with self.assertRaises(
            instrument_policy_target.InstrumentTargetError
        ):
            instrument_policy_target.HostInstrumentSecretFlowFact()

        mutable_fields = tuple(
            name
            for name in (
                instrument_policy_target
                .HostInstrumentSecretFlowFact.__slots__
            )
            if name != "object_digest"
        )
        for field_name in mutable_fields:
            with self.subTest(field_name=field_name):
                with (
                    instrument_policy_target
                    .hold_instrument_policy_mutation_target(
                        SECRET_FLOW_CONSTRUCTS[0]
                    )
                ) as target:
                    fact = (
                        instrument_policy_target
                        .require_instrument_policy_secret_flow_fact(target)
                    )
                    forged_copy = clone_fact(fact)
                    self.assertFalse(
                        instrument_policy_target
                        .is_privately_issued_secret_flow_fact(forged_copy)
                    )
                    object.__setattr__(
                        fact,
                        field_name,
                        "sha256:" + "f" * 64,
                    )
                    reseal_fact(fact)
                    self.assertFalse(
                        instrument_policy_target
                        .is_privately_issued_secret_flow_fact(fact)
                    )

    def test_secret_flow_fact_rejects_cross_context_and_stale_reseal(
        self,
    ) -> None:
        with (
            instrument_policy_target
            .hold_instrument_policy_mutation_target(
                SECRET_FLOW_CONSTRUCTS[0]
            )
        ) as first_target:
            first = (
                instrument_policy_target
                .require_instrument_policy_secret_flow_fact(first_target)
            )
            with (
                instrument_policy_target
                .hold_instrument_policy_mutation_target(
                    SECRET_FLOW_CONSTRUCTS[1]
                )
            ) as second_target:
                second = (
                    instrument_policy_target
                    .require_instrument_policy_secret_flow_fact(second_target)
                )
                for name in second.__slots__:
                    if name != "object_digest":
                        object.__setattr__(
                            second,
                            name,
                            getattr(first, name),
                        )
                reseal_fact(second)
                self.assertFalse(
                    instrument_policy_target
                    .is_privately_issued_secret_flow_fact(second)
                )
        reseal_fact(first)
        self.assertFalse(
            instrument_policy_target
            .is_privately_issued_secret_flow_fact(first)
        )

    def test_secret_backing_is_not_reachable_or_mutable_from_receipt(
        self,
    ) -> None:
        with (
            instrument_policy_target
            .hold_instrument_policy_mutation_target(
                SECRET_FLOW_CONSTRUCTS[0]
            )
        ) as target:
            first = (
                instrument_policy_target
                .require_instrument_policy_mutation_target(target)
            )
            receipt_values = tuple(
                getattr(target, slot)
                for slot in target.__slots__
                if hasattr(target, slot)
            )
            self.assertNotIn(
                first.forbidden_source_digest,
                receipt_values,
            )
            self.assertTrue(
                all(
                    not hasattr(value, "response_bytes")
                    and not hasattr(value, "result")
                    for value in receipt_values
                )
            )
            second = (
                instrument_policy_target
                .require_instrument_policy_mutation_target(target)
            )
            self.assertEqual(first, second)

        with self.assertRaises(
            instrument_policy_target.InstrumentTargetError
        ):
            instrument_policy_target.observe_instrument_policy_native_rejection(
                target
            )

    def test_every_materialization_has_a_fresh_context_identity(self) -> None:
        with (
            instrument_policy_target
            .hold_instrument_policy_mutation_target(
                SECRET_FLOW_CONSTRUCTS[0]
            )
        ) as first:
            first_nonce = first.context_nonce
            first_view = (
                instrument_policy_target
                .require_instrument_policy_mutation_target(first)
            )
        with (
            instrument_policy_target
            .hold_instrument_policy_mutation_target(
                SECRET_FLOW_CONSTRUCTS[0]
            )
        ) as second:
            second_view = (
                instrument_policy_target
                .require_instrument_policy_mutation_target(second)
            )
            self.assertNotEqual(first_nonce, second.context_nonce)
            self.assertNotEqual(
                first_view.forbidden_source_digest,
                second_view.forbidden_source_digest,
            )


if __name__ == "__main__":
    unittest.main()
