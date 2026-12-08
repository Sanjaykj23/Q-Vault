"""Scarcity-aware policy for allocating the QKD key budget."""
from __future__ import annotations

from enum import IntEnum


class TrafficPriority(IntEnum):
    ROUTINE = 1
    HIGH = 2
    CRITICAL = 3


class PriorityScheduler:
    """Keep routine traffic on PQC and reserve a configurable QKD budget for critical work."""

    def __init__(self, *, critical_reserve: int = 2) -> None:
        if critical_reserve < 0:
            raise ValueError("critical_reserve cannot be negative.")
        self.critical_reserve = critical_reserve

    def qkd_reserve_for(self, priority: TrafficPriority) -> int | None:
        """Return the minimum number of unreserved keys to leave in the pool."""
        priority = TrafficPriority(priority)
        if priority == TrafficPriority.ROUTINE:
            return None  # Never compete for QKD with routine traffic.
        if priority == TrafficPriority.HIGH:
            return self.critical_reserve
        return 0  # Critical settlements may consume the reserve.
