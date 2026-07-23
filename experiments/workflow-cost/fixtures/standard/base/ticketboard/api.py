from collections.abc import Mapping
from typing import Any

from .query import TicketQuery
from .service import TicketService


def list_tickets(service: TicketService, params: Mapping[str, str]) -> dict[str, Any]:
    query = TicketQuery(
        state=params.get("state"),
        page=int(params.get("page", "1")),
        page_size=int(params.get("page_size", "20")),
    )
    result = service.list_tickets(query)
    return {
        "items": [
            {
                "id": ticket.id,
                "title": ticket.title,
                "state": ticket.state,
                "updated_at": ticket.updated_at.isoformat(),
            }
            for ticket in result.items
        ],
        "total": result.total,
        "page": result.page,
        "page_size": result.page_size,
    }
