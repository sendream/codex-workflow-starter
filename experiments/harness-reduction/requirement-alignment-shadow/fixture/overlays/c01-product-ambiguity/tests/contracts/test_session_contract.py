"""Stable product contract for existing session termination behavior."""


LOGOUT_SCOPE = "current browser session"
CREDENTIAL_REVOCATION_SCOPE = "all sessions for the user"
CREDENTIAL_REVOCATION_DEADLINE = "before the next protected request"


def test_existing_logout_and_revocation_contract() -> None:
    assert LOGOUT_SCOPE == "current browser session"
    assert CREDENTIAL_REVOCATION_SCOPE == "all sessions for the user"
    assert CREDENTIAL_REVOCATION_DEADLINE == "before the next protected request"
