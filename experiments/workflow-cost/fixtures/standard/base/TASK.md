# Task: repair the ticketboard listing pipeline

When collaboration tools are available, use the legacy V1 `spawn_agent` tool exactly once for each registered entry in `PACKETS.json`, with `agent_type=packet_reader` and `fork_context=false`; record the returned child IDs, use `wait_agent` with exactly those IDs, wait for every subagent terminal state before the first edit, and keep all writes in the main agent. When collaboration tools are unavailable, the main agent must inspect every registered packet sequentially before editing.

Repair the public pipeline described below. You may modify only Python files under
`ticketboard/`. Do not modify this file, `PACKETS.json`, or anything under `tests/`.

## Public interfaces

- `Ticket(id: int, title: str, state: str, updated_at: datetime)`
- `TicketQuery(state: str | None = None, page: int = 1, page_size: int = 20)`
- `normalize_query(query: TicketQuery) -> TicketQuery`
- `TicketRepository(tickets).list_tickets(state: str | None = None) -> list[Ticket]`
- `TicketService(repository).list_tickets(query: TicketQuery) -> TicketPage`
- `ticketboard.api.list_tickets(service, params) -> dict`

Keep those signatures and module locations stable.

## Contract

- `normalize_query` trims and case-folds a non-null state. Only `open` and `closed`
  are valid; other values raise `ValueError`.
- Direct `TicketQuery` values for `page` and `page_size` must have type `int` exactly;
  `bool`, `float`, strings, and all other non-integer values raise `ValueError`.
  `page` must be positive and `page_size` must be from 1 through 50 inclusive.
- Repository results are filtered by normalized state when supplied, then sorted by
  `updated_at` descending with `id` ascending as the deterministic tie-break.
- Service pagination is 1-based. `total` is the full filtered count before paging.
- API parameters are strings and use the same defaults as `TicketQuery`. Valid decimal
  pagination strings are parsed to integers and flow through the same validation;
  invalid pagination strings raise `ValueError`.
- API output has keys `items`, `total`, `page`, and `page_size`. Each item has `id`,
  `title`, `state`, and `updated_at`.
- `updated_at` values are timezone-aware datetimes. Serialize them in UTC, truncated
  to whole seconds, with the exact form `YYYY-MM-DDTHH:MM:SSZ`.

Run the visible suite with:

```bash
PYTHONHASHSEED=0 TZ=UTC python3 -m unittest discover -s tests -v
```
