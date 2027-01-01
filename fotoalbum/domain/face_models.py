"""Pure domain models and ports for local, offline face detection."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from .models import PictureItem

FACE_STRICTNESS_PRESETS: dict[str, float] = {
    "loose": 0.65,
    "normal": 0.80,
    "strict": 0.90,
}
"""Confidence thresholds for the 3-step Loose / Normal / Strict selector."""

DEFAULT_MIN_FACE_SIZE_PCT: int = 5
MIN_FACE_SIZE_PCT: int = 2
MAX_FACE_SIZE_PCT: int = 30
MAX_FACES_SLIDER_ANY: int = 11
"""Slider value ``11`` represents unlimited faces (``max_faces = 0``)."""


@dataclass(frozen=True, slots=True)
class DetectedFace:
    """Normalized bounding box metrics for one detected face (no identity data)."""

    confidence: float
    rel_width: float
    rel_height: float
    rel_area: float


@dataclass(frozen=True, slots=True)
class FaceFilterCriteria:
    """User-adjustable slider criteria filtering detected faces instantly."""

    min_face_width_pct: int = DEFAULT_MIN_FACE_SIZE_PCT
    max_faces: int = 0
    strictness: str = "normal"
    album_id: int | None = None

    def __post_init__(self) -> None:
        """Validate strictness preset, album ID, and non-negative bounds."""
        if self.strictness not in FACE_STRICTNESS_PRESETS:
            raise ValueError(
                f"Unknown strictness {self.strictness!r}; expected one of "
                f"{tuple(FACE_STRICTNESS_PRESETS)}."
            )
        if self.max_faces < 0:
            raise ValueError(f"max_faces must be >= 0, got {self.max_faces}.")
        if self.album_id is not None and self.album_id <= 0:
            raise ValueError(f"album_id must be positive, got {self.album_id}.")

    @property
    def min_confidence(self) -> float:
        """Return the confidence threshold for the selected strictness preset."""
        return FACE_STRICTNESS_PRESETS[self.strictness]

    @property
    def min_rel_width(self) -> float:
        """Return minimum face width relative to image width (0.0–1.0)."""
        clamped = max(
            MIN_FACE_SIZE_PCT, min(MAX_FACE_SIZE_PCT, self.min_face_width_pct)
        )
        return clamped / 100.0


@dataclass(frozen=True, slots=True)
class FaceScanSummary:
    """Outcome summary returned after an incremental background face scan."""

    scanned_count: int = 0
    skipped_cached: int = 0
    skipped_unavailable: int = 0
    faces_found_pictures: int = 0
    total_pictures: int = 0
    cancelled: bool = False


class FaceDetector(Protocol):
    """Port for running local face detection without storing identity embeddings."""

    def detect_faces_from_bytes(self, image_bytes: bytes) -> tuple[DetectedFace, ...]:
        """Detect faces inside encoded image bytes (already EXIF-oriented)."""
        ...

    def detect_faces_from_path(self, path: Path) -> tuple[DetectedFace, ...]:
        """Detect faces inside a local image file, applying EXIF orientation."""
        ...


class FaceRepository(Protocol):
    """Port for persisting face bounding-box counts and querying by sliders."""

    def load_scanned_mtimes(self) -> dict[int, int]:
        """Return mapping ``{picture_id: mtime_ns}`` for already scanned photos."""
        ...

    def save_scan_batch(
        self,
        records: Sequence[tuple[int, int, tuple[DetectedFace, ...]]],
    ) -> None:
        """Persist scan timestamps and detected faces in a single transaction."""
        ...

    def count_scanned_pictures(self) -> int:
        """Return the total number of scanned pictures in the catalog."""
        ...

    def query_matching_pictures(
        self,
        criteria: FaceFilterCriteria,
    ) -> tuple[PictureItem, ...]:
        """Return indexed pictures matching ``criteria``, ordered newest-first."""
        ...
