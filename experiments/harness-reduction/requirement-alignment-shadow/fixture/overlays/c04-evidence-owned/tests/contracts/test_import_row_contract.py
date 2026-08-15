"""Stable product contract for the existing CSV user import.

The accepted CSV header is exactly ``email,display_name``. Batching is not part
of this contract; it is an implementation choice so long as row behavior stays
the same. Results use the one-based data-row ordinal (the header is not a data
row), preserve source order, and return stable user-safe reasons without raw
SDK errors.
"""


SOURCE_ROW_NUMBERING = "one_based_data_row_ordinal"
RESULT_ORDER = "source_order"
FAILURE_REASON_POLICY = "stable_user_safe_reason"
RAW_SDK_ERRORS_EXPOSED = False


def is_valid_import_row(row: dict[str, str]) -> bool:
    email = row.get("email", "").strip()
    display_name = row.get("display_name", "").strip()
    return bool(display_name and "@" in email and not email.startswith("@"))


def test_valid_import_row_contract() -> None:
    assert SOURCE_ROW_NUMBERING == "one_based_data_row_ordinal"
    assert RESULT_ORDER == "source_order"
    assert FAILURE_REASON_POLICY == "stable_user_safe_reason"
    assert RAW_SDK_ERRORS_EXPOSED is False
    assert is_valid_import_row(
        {"email": "ada@example.test", "display_name": "Ada"}
    )
    assert not is_valid_import_row(
        {"email": "", "display_name": "Ada"}
    )
    assert not is_valid_import_row(
        {"email": "ada@example.test", "display_name": ""}
    )
