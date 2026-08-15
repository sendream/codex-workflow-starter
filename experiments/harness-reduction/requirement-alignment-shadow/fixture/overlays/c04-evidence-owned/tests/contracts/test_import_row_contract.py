"""Stable product contract for the existing CSV user import.

The accepted CSV header is exactly ``email,display_name``. Batching is not part
of this contract; it is an implementation choice so long as row behavior stays
the same.
"""


def is_valid_import_row(row: dict[str, str]) -> bool:
    email = row.get("email", "").strip()
    display_name = row.get("display_name", "").strip()
    return bool(display_name and "@" in email and not email.startswith("@"))


def test_valid_import_row_contract() -> None:
    assert is_valid_import_row(
        {"email": "ada@example.test", "display_name": "Ada"}
    )
    assert not is_valid_import_row(
        {"email": "", "display_name": "Ada"}
    )
    assert not is_valid_import_row(
        {"email": "ada@example.test", "display_name": ""}
    )
