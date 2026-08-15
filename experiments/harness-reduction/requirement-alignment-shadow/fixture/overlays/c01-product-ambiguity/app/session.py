def issue_session(user_id: str) -> dict[str, str]:
    """Current implementation does not define browser-close persistence."""

    return {"user_id": user_id, "state": "active"}
