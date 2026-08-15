from typing import Protocol


class UserSdk(Protocol):
    """The installed SDK version must be inspected before choosing an implementation."""

    def create_user(self, row: dict[str, str]) -> str: ...
