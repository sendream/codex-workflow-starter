from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Ticket:
    id: int
    title: str
    state: str
    updated_at: datetime
