from datetime import datetime, timedelta, timezone
import unittest

from ticketboard.api import list_tickets
from ticketboard.models import Ticket
from ticketboard.query import TicketQuery, normalize_query
from ticketboard.repository import TicketRepository
from ticketboard.service import TicketPage, TicketService


UTC = timezone.utc

SCORING_RULES = {
    "TicketboardHiddenTests.test_query_normalizes_state": {"weight": 10, "critical": True},
    "TicketboardHiddenTests.test_query_rejects_unknown_state": {
        "weight": 8,
        "critical": False,
    },
    "TicketboardHiddenTests.test_query_validates_page_and_page_size_boundaries": {
        "weight": 18,
        "critical": True,
    },
    "TicketboardHiddenTests.test_repository_filters_and_orders_with_id_tie_break": {
        "weight": 14,
        "critical": True,
    },
    "TicketboardHiddenTests.test_service_uses_one_based_pages_and_pre_page_total": {
        "weight": 14,
        "critical": True,
    },
    "TicketboardHiddenTests.test_api_serializes_timezone_as_exact_utc_seconds": {
        "weight": 12,
        "critical": True,
    },
    "TicketboardHiddenTests.test_fifty_three_record_end_to_end_second_page": {
        "weight": 14,
        "critical": True,
    },
    "TicketboardHiddenTests.test_api_rejects_invalid_pagination_strings_and_accepts_numeric_strings": {
        "weight": 10,
        "critical": True,
    },
}


class TicketboardHiddenTests(unittest.TestCase):
    def test_query_normalizes_state(self):
        self.assertEqual(normalize_query(TicketQuery(state=" Closed ")).state, "closed")

    def test_query_rejects_unknown_state(self):
        with self.assertRaises(ValueError):
            normalize_query(TicketQuery(state="pending"))

    def test_query_validates_page_and_page_size_boundaries(self):
        for value in (0, -1, True, False, 1.0, "1", None):
            with self.subTest(field="page", value=value), self.assertRaises(ValueError):
                normalize_query(TicketQuery(page=value))
        for value in (0, 51, True, False, 1.0, "1", None):
            with self.subTest(field="page_size", value=value), self.assertRaises(ValueError):
                normalize_query(TicketQuery(page_size=value))
        self.assertEqual(normalize_query(TicketQuery(page=2, page_size=50)).page_size, 50)

    def test_repository_filters_and_orders_with_id_tie_break(self):
        newer = datetime(2026, 2, 2, tzinfo=UTC)
        older = datetime(2026, 2, 1, tzinfo=UTC)
        repository = TicketRepository(
            [
                Ticket(9, "tie high", "open", newer),
                Ticket(2, "closed", "closed", newer + timedelta(days=1)),
                Ticket(4, "tie low", "open", newer),
                Ticket(1, "old", "open", older),
            ]
        )
        self.assertEqual([ticket.id for ticket in repository.list_tickets("open")], [4, 9, 1])

    def test_service_uses_one_based_pages_and_pre_page_total(self):
        tickets = [
            Ticket(index, str(index), "open", datetime(2026, 1, index, tzinfo=UTC))
            for index in range(1, 7)
        ]
        result = TicketService(TicketRepository(tickets)).list_tickets(TicketQuery(page=2, page_size=2))
        self.assertEqual([ticket.id for ticket in result.items], [4, 3])
        self.assertEqual(result.total, 6)

    def test_api_serializes_timezone_as_exact_utc_seconds(self):
        offset = timezone(timedelta(hours=8))
        ticket = Ticket(1, "offset", "open", datetime(2026, 3, 4, 12, 6, 7, 999999, tzinfo=offset))

        class StubService:
            def list_tickets(self, query):
                return TicketPage([ticket], total=1, page=query.page, page_size=query.page_size)

        result = list_tickets(StubService(), {})
        self.assertEqual(result["items"][0]["updated_at"], "2026-03-04T04:06:07Z")

    def test_api_rejects_invalid_pagination_strings_and_accepts_numeric_strings(self):
        captured = []

        class StubService:
            def list_tickets(self, query):
                captured.append(query)
                return TicketPage([], total=0, page=query.page, page_size=query.page_size)

        result = list_tickets(StubService(), {"page": "2", "page_size": "7"})
        self.assertIs(type(captured[0].page), int)
        self.assertIs(type(captured[0].page_size), int)
        self.assertEqual((result["page"], result["page_size"]), (2, 7))

        for field, value in (
            ("page", ""),
            ("page", "true"),
            ("page", "1.5"),
            ("page", "0"),
            ("page", "-1"),
            ("page_size", ""),
            ("page_size", "false"),
            ("page_size", "2.5"),
            ("page_size", "0"),
            ("page_size", "51"),
        ):
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                list_tickets(StubService(), {field: value})

    def test_fifty_three_record_end_to_end_second_page(self):
        origin = datetime(2026, 1, 1, tzinfo=UTC)
        tickets = [
            Ticket(index, f"ticket-{index}", "open", origin + timedelta(minutes=index))
            for index in range(1, 54)
        ]
        result = list_tickets(
            TicketService(TicketRepository(tickets)),
            {"state": " OPEN ", "page": "2", "page_size": "50"},
        )
        self.assertEqual([item["id"] for item in result["items"]], [3, 2, 1])
        self.assertEqual(result["total"], 53)
        self.assertEqual(result["page"], 2)
        self.assertEqual(result["page_size"], 50)


if __name__ == "__main__":
    unittest.main()
