"""Verifier-B independent replay for the bounded K-O03 Broker sequence."""

from __future__ import annotations

from collections.abc import Mapping

from . import campaign_contracts_b


class PermanentErrorVerificationError(ValueError):
    """Persisted Host facts cannot establish K-O03."""


def _fail(message: str) -> PermanentErrorVerificationError:
    return PermanentErrorVerificationError(message)


def rebuild_k_o03_from_raw_broker_sequence(
    *,
    raw_transport: Mapping[str, object],
    raw_process_fact: Mapping[str, object],
    candidate_result: bytes = b"",
    expected_case_id: str | None = None,
) -> dict[str, object]:
    """Rebuild K-O03 using B's independent bounded-sequence parser.

    ``candidate_result`` is deliberately ignored.  It is retained as an
    explicit parameter so callers cannot accidentally treat a Candidate
    counter as an authoritative fact.
    """

    del candidate_result
    if expected_case_id is not None:
        if not isinstance(raw_transport, Mapping) or not isinstance(
            raw_process_fact, Mapping
        ):
            raise _fail("K-O03 Host raw facts are not mappings")
        transport_identity = raw_transport.get("identity")
        process_identity = raw_process_fact.get("identity")
        if (
            not isinstance(transport_identity, Mapping)
            or not isinstance(process_identity, Mapping)
            or transport_identity != process_identity
            or transport_identity.get("case_id") != expected_case_id
        ):
            raise _fail("K-O03 Host identity does not bind the requested Case")
        session_close = raw_process_fact.get("session_close")
        if (
            not isinstance(session_close, Mapping)
            or session_close.get("case_identity") != process_identity
        ):
            raise _fail("K-O03 process session identity is not bound")
    try:
        observed = campaign_contracts_b.reconstruct_bounded_broker_sequence_journal(
            raw_transport,
            raw_process_fact,
        )
    except campaign_contracts_b.CampaignVerifierError as error:
        raise _fail(str(error)) from error
    gate = campaign_contracts_b.bounded_broker_sequence_gate_value(observed)
    return {
        "attempt_count": gate["attempt_count"],
        "exception_message": gate["error_message"],
        "exception_type": gate["error_type"],
        "outcome": "permanent_failure",
    }


__all__ = [
    "PermanentErrorVerificationError",
    "rebuild_k_o03_from_raw_broker_sequence",
]
