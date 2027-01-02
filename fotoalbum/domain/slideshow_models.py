"""Pure domain models and audio port for the Albums Slideshow (Diashow) tab."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

SUPPORTED_AUDIO_EXTENSIONS: frozenset[str] = frozenset(
    {".mp3", ".wav", ".ogg", ".flac", ".m4a", ".aac"}
)
"""Lowercase audio file extensions accepted for prepared slideshow music."""

SLIDESHOW_SPEED_SECONDS: dict[str, int] = {
    "slow": 8,
    "normal": 5,
    "fast": 3,
}
"""Per-slide display durations in seconds for Slow / Normal / Fast presets."""

DEFAULT_SLIDESHOW_SPEED: str = "normal"


@dataclass(frozen=True, slots=True)
class SlideshowOptions:
    """Remembered display options; both are switched off at first."""

    dynamic: bool = False
    show_date: bool = False


@dataclass(frozen=True, slots=True)
class MusicTrack:
    """Metadata for a music file queued for future slideshow audio playback."""

    path: Path
    title: str

    def __post_init__(self) -> None:
        """Validate that the displayed track title is non-empty."""
        if not self.title.strip():
            raise ValueError("MusicTrack title must not be empty.")


class AudioPlaybackBackend(Protocol):
    """Port allowing a real audio engine to plug into Slideshow later."""

    @property
    def is_available(self) -> bool:
        """Return ``True`` when the backend can actively play sound."""
        ...

    def load_tracks(self, tracks: tuple[MusicTrack, ...]) -> None:
        """Replace the queued background music playlist."""
        ...

    def play(self) -> None:
        """Start or resume background music playback."""
        ...

    def pause(self) -> None:
        """Pause background music playback."""
        ...

    def stop(self) -> None:
        """Stop background music playback and reset position."""
        ...


class PreparedAudioBackend:
    """No-op default backend queuing tracks until an audio library is wired."""

    def __init__(self) -> None:
        """Initialize empty playlist in ``'stopped'`` state."""
        self.loaded_tracks: tuple[MusicTrack, ...] = ()
        self.state: str = "stopped"

    @property
    def is_available(self) -> bool:
        """Return ``False`` because no audio playback library is bundled yet."""
        return False

    def load_tracks(self, tracks: tuple[MusicTrack, ...]) -> None:
        """Store queued music tracks for future playback."""
        self.loaded_tracks = tracks

    def play(self) -> None:
        """Record playing state (silent placeholder)."""
        self.state = "playing"

    def pause(self) -> None:
        """Record paused state (silent placeholder)."""
        self.state = "paused"

    def stop(self) -> None:
        """Record stopped state (silent placeholder)."""
        self.state = "stopped"
