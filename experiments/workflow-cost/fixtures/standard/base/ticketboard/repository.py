from collections.abc import Iterable

from .models import Ticket


class TicketRepository:
    def __init__(self, tickets: Iterable[Ticket]):
        self._tickets = list(tickets)

    def list_tickets(self, state: str | None = None) -> list[Ticket]:
        tickets = self._tickets
        if state is not None:
            tickets = [ticket for ticket in tickets if ticket.state == state]
        return sorted(tickets, key=lambda ticket: (ticket.updated_at, ticket.id))
