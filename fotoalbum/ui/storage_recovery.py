"""Recovery of storage handles after a failed database reset or restore."""

from __future__ import annotations

from typing import Any


def reopen_released_storage(window: Any) -> bool:
    """Reopen thumbnails and face data of the unchanged database folder.

    Resetting and restoring release the thumbnail database first. When the
    operation then fails, previews would stay blank until the next restart.
    """
    if window._storage_switcher is None:
        return False
    try:
        backend = window._storage_switcher(window._data_dir)
    except Exception:
        return False
    window._loader.replace_provider(backend.thumbnails)
    window.people_controller.replace_backend(backend.faces, backend.thumbnails)
    window.preview_panel.list_view.viewport().update()
    window.album_tab.list_view.viewport().update()
    return True
