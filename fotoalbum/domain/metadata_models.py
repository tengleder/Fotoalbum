"""Domain models and repository protocol for per-picture rotation and notes."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

VALID_ROTATIONS: tuple[int, ...] = (0, 90, 180, 270)


def normalize_rotation_deg(degrees: int) -> int:
    """Normalize an angle to ``0``, ``90``, ``180``, or ``270`` degrees clockwise."""
    return (int(degrees) // 90 * 90) % 360


@dataclass(frozen=True, slots=True)
class PictureMetadata:
    """Non-destructive display rotation and user note stored per picture ID."""

    picture_id: int
    rotation_deg: int = 0
    note: str = ""


class PictureMetadataRepository(Protocol):
    """Port for persisting display rotation and user notes in the catalog DB."""

    def load_all_rotations(self) -> dict[int, int]:
        """Return ``{picture_id: rotation_deg}`` for all rotated pictures."""
        ...

    def get_metadata(self, picture_id: int) -> PictureMetadata:
        """Return stored rotation and note for ``picture_id`` (defaults if unset)."""
        ...

    def set_rotation(self, picture_id: int, rotation_deg: int) -> int:
        """Persist normalized clockwise rotation while preserving any note."""
        ...

    def set_note(self, picture_id: int, note: str) -> str:
        """Persist a free-text note while preserving any rotation."""
        ...
