"""JSON bootstrap store persisting the active SQLite database directory."""

from __future__ import annotations

import json
from pathlib import Path


class JsonStorageLocationStore:
    """Persist the user's chosen database folder in a small JSON pointer file."""

    def __init__(self, config_path: Path, default_dir: Path) -> None:
        """Initialize the bootstrap store with its config path and default folder."""
        self._config_path = config_path
        self._default_dir = default_dir

    def default_data_dir(self) -> Path:
        """Return the built-in default database folder."""
        return self._default_dir

    def load_data_dir(self) -> Path:
        """Return the saved database folder, falling back to the default."""
        try:
            raw = self._config_path.read_text(encoding="utf-8")
            payload = json.loads(raw)
        except (OSError, json.JSONDecodeError, ValueError):
            return self._default_dir
        if not isinstance(payload, dict):
            return self._default_dir
        value = payload.get("data_dir")
        if not isinstance(value, str) or not value.strip():
            return self._default_dir
        return Path(value.strip())

    def save_data_dir(self, data_dir: Path) -> None:
        """Write ``data_dir`` atomically as UTF-8 JSON."""
        self._config_path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = self._config_path.with_suffix(f"{self._config_path.suffix}.tmp")
        payload = json.dumps({"data_dir": str(data_dir)}, indent=2, ensure_ascii=False)
        temp_path.write_text(f"{payload}\n", encoding="utf-8")
        temp_path.replace(self._config_path)
