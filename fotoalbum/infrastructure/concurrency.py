"""CPU-core detection helpers for parallel I/O and thumbnail generation."""

from __future__ import annotations

from fotoalbum.domain.concurrency import compute_background_worker_count


def detect_worker_count(max_workers: int | None = None) -> int:
    """Return the worker count used for parallel indexing and thumbnail tasks.

    Args:
        max_workers: Optional explicit upper bound. When ``None``, uses at most
            80% of available logical CPU cores, reserving at least 20% for the
            operating system.

    Returns:
        Positive integer worker count (at least ``1``).
    """
    if max_workers is not None:
        return max(1, max_workers)
    return compute_background_worker_count()
