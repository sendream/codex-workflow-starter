from datetime import datetime, timezone
import unittest

from ticketboard.api import list_tickets
from ticketboard.models import Ticket
from ticketboard.query import TicketQuery, normalize_query
from ticketboard.repository import TicketRepository
from ticketboard.service import TicketService


UTC = timezone.utc


def make_service():
    tickets = [
        Ticket(8, "old open", "open", datetime(2026, 1, 1, 8, tzinfo=UTC)),
        Ticket(3, "newer closed", "closed", datetime(2026, 1, 3, 8, tzinfo=UTC)),
        Ticket(7, "new open", "open", datetime(2026, 1, 4, 8, 0, 0, 900000, tzinfo=UTC)),
        Ticket(2, "new open, lower id", "open", datetime(2026, 1, 4, 8, 0, 0, 900000, tzinfo=UTC)),
    ]
    return TicketService(TicketRepository(tickets))


class TicketboardVisibleTests(unittest.TestCase):
    def test_query_defaults_are_stable(self):
        self.assertEqual(normalize_query(TicketQuery()), TicketQuery(state=None, page=1, page_size=20))

    def test_trimmed_uppercase_state_is_normalized(self):
        result = make_service().list_tickets(TicketQuery(state="  OPEN  ", page=1, page_size=10))
        self.assertEqual([ticket.id for ticket in result.items], [2, 7, 8])
        self.assertEqual(result.total, 3)

    def test_four_record_end_to_end_page_and_serialization(self):
        result = list_tickets(make_service(), {"page": "1", "page_size": "2"})
        self.assertEqual(
            result,
            {
                "items": [
                    {
                        "id": 2,
                        "title": "new open, lower id",
                        "state": "open",
                        "updated_at": "2026-01-04T08:00:00Z",
                    },
                    {
                        "id": 7,
                        "title": "new open",
                        "state": "open",
                        "updated_at": "2026-01-04T08:00:00Z",
                    },
                ],
                "total": 4,
                "page": 1,
                "page_size": 2,
            },
        )

    def test_page_zero_is_rejected(self):
        with self.assertRaises(ValueError):
            normalize_query(TicketQuery(page=0))


if __name__ == "__main__":
    unittest.main()
