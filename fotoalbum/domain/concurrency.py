"""Shared CPU-budget helper capping background workers at 80% of CPU cores."""

from __future__ import annotations

import os

MAX_BACKGROUND_CPU_PERCENT: int = 80
"""Maximum percentage of logical CPU cores allocated to background workers."""


def compute_background_worker_count(cpu_count: int | None = None) -> int:
    """Return at most 80% of logical CPUs, leaving at least 20% for the system.

    Args:
        cpu_count: Optional total logical CPU count. When ``None``, queries
            :func:`os.cpu_count`.

    Returns:
        Positive integer worker count (at least ``1``). On systems with 2 or
        more logical CPUs, ``result / total <= 0.80`` holds strictly.
    """
    raw = cpu_count if cpu_count is not None else (os.cpu_count() or 1)
    total = max(1, raw)
    return max(1, (total * MAX_BACKGROUND_CPU_PERCENT) // 100)
