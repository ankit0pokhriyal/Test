from dataclasses import dataclass
from typing import Any


@dataclass
class Event:
    event_type: str
    line_number: int
    data: Any = None