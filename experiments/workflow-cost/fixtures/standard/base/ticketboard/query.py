from dataclasses import dataclass


@dataclass(frozen=True)
class TicketQuery:
    state: str | None = None
    page: int = 1
    page_size: int = 20


def normalize_query(query: TicketQuery) -> TicketQuery:
    """Return a query ready for the repository (known-incomplete baseline)."""

    return query
