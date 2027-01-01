"""Helpers handling backup/restore completion and atomic catalog install."""

from __future__ import annotations

import contextlib
import shutil
from pathlib import Path
from typing import Any

from fotoalbum.domain.models import FullBackupResult, RestoreBackupResult
from fotoalbum.domain.protocols import CatalogInstaller

from .backup_panel import (
    format_byte_size,
    show_backup_result_dialog,
    show_restore_result_dialog,
    warn_insufficient_disk_space,
)
from .storage_recovery import reopen_released_storage
from .storage_switch import (
    StorageSwitchOutcome,
    apply_storage_backend,
    apply_storage_switch_to_window,
)


def check_free_space(
    window: Any,
    target_dir: Path,
    needed_bytes: int,
) -> bool:
    """Warn the user and return ``False`` if ``target_dir`` lacks free space."""
    if needed_bytes <= 0:
        return True
    probe = target_dir if target_dir.is_dir() else target_dir.parent
    while not probe.is_dir() and probe.parent != probe:
        probe = probe.parent
    try:
        free = shutil.disk_usage(probe).free
    except OSError:
        return True
    if free < needed_bytes:
        warn_insufficient_disk_space(window, window._translator, needed_bytes, free)
        return False
    return True


def handle_backup_succeeded(
    window: Any,
    payload: FullBackupResult,
    *,
    shutting_down: bool,
) -> None:
    """Report backup completion status and open the summary dialog."""
    if payload.cancelled:
        window._set_status("status.backup_cancelled", {})
        return
    size_text = format_byte_size(payload.archive_size_bytes)
    if payload.skipped_count > 0:
        window._set_status(
            "status.backup_done_partial",
            {
                "copied": payload.backed_up_pictures,
                "skipped": payload.skipped_count,
                "parts": payload.part_count,
            },
        )
    else:
        window._set_status(
            "status.backup_done",
            {
                "copied": payload.backed_up_pictures,
                "parts": payload.part_count,
                "size": size_text,
            },
        )
    if not shutting_down:
        show_backup_result_dialog(window, window._translator, payload)


def handle_restore_succeeded(
    window: Any,
    payload: RestoreBackupResult,
    installer: CatalogInstaller,
    *,
    cancel_requested: bool,
) -> None:
    """Swap in the staged restored catalog, clear caches, and notify user.

    A cancel request that arrives after extraction finished still wins as long as
    the live database has not been replaced.
    """
    staged = payload.staged_catalog_path
    if payload.cancelled or staged is None or cancel_requested:
        if staged is not None:
            with contextlib.suppress(OSError):
                staged.unlink(missing_ok=True)
            # Created by this restore only, so it never contains other files.
            shutil.rmtree(payload.restore_dir, ignore_errors=True)
        if payload.restore_dir.exists():
            window._set_status(
                "status.restore_cancelled_leftovers", {"path": str(payload.restore_dir)}
            )
        else:
            window._set_status("status.restore_cancelled", {})
        return
    window._ref_checker.cancel_pending()
    window._ref_checker.wait_for_idle(2000)
    window._loader.release_provider()
    try:
        backend = installer(window._data_dir, staged)
    except OSError:
        with contextlib.suppress(OSError):
            staged.unlink(missing_ok=True)
        # The previous database is still active, so these copies are unused.
        shutil.rmtree(payload.restore_dir, ignore_errors=True)
        reopen_released_storage(window)
        window._show_error("error.restore_install_failed")
        return
    window.preview_panel.clear_image_cache()
    window.album_tab.clear_image_cache()
    summary, _k, _p = apply_storage_backend(
        backend,
        font_point_size=window._font_point_size,
        language=window._translator.language,
        date_filter_bar=window.date_filter_bar,
        loader=window._loader,
        controller=window._controller,
        folder_panel=window.folder_panel,
        database_panel=window.database_panel,
        album_coordinator=window.album_coordinator,
    )
    apply_storage_switch_to_window(
        window,
        StorageSwitchOutcome(
            backend=backend,
            summary=summary,
            status_key="status.restore_done",
            status_params={
                "pictures": payload.restored_pictures,
                "albums": payload.restored_albums,
            },
            new_dir=backend.data_dir,
            allow_deletion=backend.settings_store.load_allow_picture_deletion(),
        ),
    )
    show_restore_result_dialog(window, window._translator, payload)
