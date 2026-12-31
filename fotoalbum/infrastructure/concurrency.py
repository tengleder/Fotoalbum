"""CPU-core detection helpers for parallel I/O and thumbnail generation."""

from __future__ import annotations

import os


def detect_worker_count(max_workers: int | None = None) -> int:
    """Return the worker count used for parallel indexing and thumbnail tasks.

    Args:
        max_workers: Optional explicit upper bound. When ``None``, all logical
            CPU cores reported by the operating system are used.

    Returns:
        Positive integer worker count (at least ``1``).
    """
    if max_workers is not None:
        return max(1, max_workers)
    return max(1, os.cpu_count() or 1)
