"""Dialog helper saving filtered People tab pictures to a reference album."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QInputDialog, QMessageBox


def prompt_and_save_people_album(
    window: Any,
    matched_ids: frozenset[int],
) -> bool:
    """Prompt for an album name and create, append to, or replace it."""
    ac = window.album_coordinator
    if ac is None or not matched_ids:
        return False
    t = window._translator.t
    default_name = t("people.default_album_name")
    raw_name, ok = QInputDialog.getText(
        window,
        t("dialog.save_people_album_title"),
        t("dialog.save_people_album_prompt"),
        text=default_name,
    )
    if not ok:
        return False
    name = raw_name.strip()
    if not name:
        window._show_error("error.album_empty_name")
        return False

    existing = next(
        (a for a in ac._service.list_albums() if a.name.casefold() == name.casefold()),
        None,
    )
    if existing is None:
        album = ac._service.create_album(name)
        ac._service.set_album_picture_ids(album.album_id, matched_ids)
    else:
        box = QMessageBox(window)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle(t("dialog.save_people_album_exists_title"))
        box.setText(t("dialog.save_people_album_exists_body", name=existing.name))
        replace_btn = box.addButton(
            t("button.replace_album"), QMessageBox.ButtonRole.AcceptRole
        )
        add_btn = box.addButton(
            t("button.add_to_existing_album"), QMessageBox.ButtonRole.ActionRole
        )
        cancel_btn = box.addButton(
            t("button.cancel"), QMessageBox.ButtonRole.RejectRole
        )
        box.setDefaultButton(replace_btn)
        box.exec()
        clicked = box.clickedButton()
        if clicked == cancel_btn:
            return False
        if clicked == replace_btn:
            ac._service.set_album_picture_ids(existing.album_id, matched_ids)
        elif clicked == add_btn:
            current_ids = ac._service.get_album_picture_ids(existing.album_id)
            ac._service.set_album_picture_ids(
                existing.album_id, current_ids | matched_ids
            )
        album = existing

    ac.refresh()
    window._set_status(
        "status.people_saved_album",
        {"name": album.name, "count": len(matched_ids)},
    )
    return True
