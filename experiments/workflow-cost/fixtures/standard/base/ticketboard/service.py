from dataclasses import dataclass

from .models import Ticket
from .query import TicketQuery, normalize_query
from .repository import TicketRepository


@dataclass(frozen=True)
class TicketPage:
    items: list[Ticket]
    total: int
    page: int
    page_size: int


class TicketService:
    def __init__(self, repository: TicketRepository):
        self._repository = repository

    def list_tickets(self, query: TicketQuery) -> TicketPage:
        query = normalize_query(query)
        tickets = self._repository.list_tickets(query.state)
        start = query.page * query.page_size
        items = tickets[start : start + query.page_size]
        return TicketPage(
            items=items,
            total=len(items),
            page=query.page,
            page_size=query.page_size,
        )
