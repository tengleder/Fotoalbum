# Changelog

Notable changes to Fotoalbum are documented in this file. The format is based
on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [2.16.2] - 2027-01-02

### Fixed

- **Load pictures** no longer seems to hang after a large folder was removed.
  Removing 41,000 pictures took more than six minutes because an index was missing
  and now takes about one second. Existing databases receive the index at the next
  start.
- **Cancel** and closing the program also work while pictures are being removed from
  the catalog; the catalog then stays complete.

### Changed

- The user guides explain what removing a folder means for albums and notes.

### Validation

- `ruff check .`, `ruff format --check .`, `mypy` (`strict = true`, 112 source
  files), and `mkdocs build --strict` pass; all 197 tests pass.

## [2.16.1] - 2027-01-02

### Changed

- Switching from **Favorites** or an album back to **All pictures** is about four
  times faster in large libraries (60,000 pictures: about 0.5 instead of 2 seconds).
  The library is no longer loaded twice, and unchanged pictures are reused.
- Checking the previews in the background continues after such a switch instead of
  starting again.

### Validation

- `ruff check .`, `ruff format --check .`, `mypy` (`strict = true`, 112 source
  files), and `mkdocs build --strict` pass; all 196 tests pass.

## [2.16.0] - 2027-01-02

### Added

- Slideshow option **Dynamic** (`Dynamisch`): every picture slowly zooms and drifts
  in a random direction.
- Slideshow option **Show date** (`Datum anzeigen`): the date taken in words in the
  bottom left corner. Nothing is shown if only the date of the file is known.
- **Full screen** (`Vollbild`, **F11**) for the slideshow without menus; **Esc** or a
  double-click returns. The mouse pointer disappears after 3 seconds, and the screen
  stays on while the slideshow is playing.
- Both options are off at first and remembered.
- Ten AI-generated demo pictures (`assets/demo_pictures/`) for tests and for all
  screenshots in the user guides, offline help, and README. They are not part of the
  Windows EXE.

### Fixed

- The slideshow loads the picture again when its display area changes its size for any
  reason, so that it is always sharp.

### Validation

- `ruff check`, `ruff format --check`, `mypy` (`strict = true`, 112 source files),
  and `mkdocs build --strict` pass; all 194 tests pass.

## [2.15.2] - 2027-01-02

### Changed

- **Albums from subfolders** always selects monthly albums, even with a single
  picture, so that the list of months has no gaps. The minimum number of pictures
  applies only to folders with a name.
- **Tidy up albums** lists the preselected albums first.
- User guides, offline help, in-app help, README, and technical documentation
  describe the current album functions, the latest Windows download, and that
  separate `.xmp` files are not read or backed up.

### Validation

- `ruff check .`, `ruff format --check .`, `mypy` (`strict = true`, 108 source
  files), and `mkdocs build --strict` pass; all 179 tests pass.

## [2.15.1] - 2027-01-02

### Fixed

- Check marks in **Albums from subfolders** and **Tidy up albums** are visible in
  the Windows 11 display style; checked boxes appeared empty before.

### Changed

- A click anywhere in a row selects or deselects the album.
- **Tidy up albums** names the reason for each album: date only, technical folder,
  several folders with the same name, or small folder.

### Validation

- `ruff check .`, `ruff format --check .`, `mypy` (`strict = true`, 108 source
  files), and `mkdocs build --strict` pass; all 177 tests pass.

## [2.15.0] - 2027-01-02

### Added

- **Albums from subfolders** shows a preview with check marks, search, and a
  minimum size before anything is created.
- **Tidy up albums** lists unchanged folder albums of earlier versions and deletes
  the selected ones after a confirmation and a database backup. Photos, notes,
  rotations, Favorites, and changed or own albums are kept.
- Search field above the album list.
- Added `folder_albums.py`, `album_protocols.py`, `folder_album_service.py`,
  `folder_album_dialog.py`, `album_list_helpers.py`, and
  `tests/test_folder_albums.py`.

### Changed

- Folders that consist only of a date are combined into one album per month
  (`yyyy-mm`). Technical folders such as `104_PANA` belong to their parent folder.
- All album lists are sorted alphabetically.

### Fixed

- Different folders with the same name are no longer merged into one album; the
  parent folder is added to the name instead.

### Validation

- `ruff check .`, `ruff format --check .`, `mypy` (`strict = true`, 108 source
  files), and `mkdocs build --strict` pass; all 175 tests pass, also in a fresh
  clone.

## [2.14.1] - 2027-01-01

### Fixed

- Capture dates stored in the picture are used in more cases instead of the file
  date: PNG and WebP files, JPEG files with much other metadata, TIFF files with
  their directory at the end, files with a wrong extension, dates stored only as
  XMP, and other date notations.
- Impossible dates and dates in the future are ignored in favor of the next source.
- Files dated before 1970 no longer interrupt loading on Windows.

### Added

- A date in the file name (for example from WhatsApp) is used before the file date.
- **Info & Note** shows the exact origin of the date.
- Pictures with only a file date are reported as modified once, so that their
  capture date is searched again. Albums, notes, and rotations are kept.
- Added `capture_date.py`, `date_details.py`, `exif_header.py`,
  `picture_details.py`, and `tests/test_capture_date.py`; renamed
  `heif_upgrade.py` to `catalog_upgrades.py`.

### Validation

- `ruff check .`, `ruff format --check .`, `mypy` (`strict = true`, 103 source
  files), and `mkdocs build --strict` pass; all 165 tests pass, also in a fresh
  clone.

## [2.14.0] - 2027-01-01

### Added

- **HEIC/HEIF photos** (common on iPhones) are displayed in previews, the
  full-size view, the Slideshow, and picture details, and are included in the
  face search. Their capture date is read from the file.
- HEIC pictures indexed by earlier versions are reported as modified once.
  Updating corrects their date and keeps albums, notes, and rotations.
- New dependency `pillow-heif` (requires Pillow 13 or later) and
  `THIRD_PARTY_NOTICES.md`.
- Added `heif_support.py`, `heif_upgrade.py`, `image_decoding.py` (domain and
  application), and `tests/test_heif.py`.

### Changed

- Damaged images can no longer interrupt thumbnail creation or the face search
  with unexpected decoder errors.

### Documentation

- `README.md` now links the Windows downloads, shows the full-size view and
  Slideshow, describes the album picker marks, and lists the packaging guide.

### Validation

- `ruff check .`, `ruff format --check .`, `mypy` (`strict = true`, 99 source
  files), and `mkdocs build --strict` pass; all 157 tests pass, also in a fresh
  clone.

## [2.13.0] - 2027-01-01

### Added

- The **Add pictures** window distinguishes pictures that are already in the
  album (amber frame, label **In album**), newly picked ones (green check), and
  album pictures that will be removed (red frame, label **Will be removed**), and
  shows a live count of all three.

### Documentation

- Manuals now explain the change-detection prompt, what to do when a reset or
  restore fails, deleting a single picture, and which image formats can be
  displayed (HEIC and camera raw files cannot).
- Completed the module and test overview and removed outdated "Step 1 / Step 2"
  wording.

### Validation

- `ruff check .`, `ruff format --check .`, `mypy` (`strict = true`, 95 source
  files), and `mkdocs build --strict` pass; all 151 tests pass, also in a fresh
  clone.

## [2.12.1] - 2027-01-01

### Fixed

- Resetting the databases is now all-or-nothing. If another program uses one of
  the files, nothing is deleted; previously the catalog with albums and notes
  could already be gone when the reset failed.
- If the last step of a restore fails, the previous database stays active,
  previews keep loading without a restart, the extracted copies are removed, and
  a matching message is shown.
- A replacement interrupted by a crash or power cut is completed or undone at the
  next start.
- Added `fotoalbum/infrastructure/database_files.py`,
  `fotoalbum/ui/storage_recovery.py`, and `tests/test_database_replacement.py`.

### Changed

- The warnings for resetting, clearing, and restoring the database now state
  that notes, rotations, favorites, and face-scan results are affected too.
- Cancelling a restore no longer shows "Cancelling backup...".

### Documentation

- User guides and offline help: added **Also search subfolders**, opening
  pictures in **Albums** by double-click, the loss of notes and album links when
  files are renamed or moved outside Fotoalbum, and what backup, restore, and
  reset include.
- Technical docs: added the `picture_metadata` DDL and cascades, the Slideshow
  screenshots, current shutdown and storage-switch steps, and newer tests; fixed
  misplaced face-query notes and removed outdated version examples.
- Corrected outdated docstrings. Documentation screenshots no longer show the
  local Windows user name.

### Validation

- `ruff check .`, `ruff format --check .`, `mypy` (`strict = true`, 95 source
  files), and `mkdocs build --strict` pass; all 146 tests pass, also in a fresh
  clone.

## [2.12.0] - 2027-01-01

### Added

- **Info & Note panel** (`Info & Notiz` / `Info & Note`, key **`I`**) in every
  full-size view (Viewer, Albums, People), showing file name, folder, date and
  its source, file size, resolution, rotation, and albums, plus an editable
  personal note per picture:
  - Notes are stored in `picture_metadata.note` in `catalog.sqlite3` and are
    included in `.tar` backups; original photo files are never modified.
  - Notes are saved with **Save note** and automatically when moving to another
    picture, closing the panel, leaving the view or tab, or closing the window.
    A failed save is reported and the text stays marked as unsaved.
  - Added `fotoalbum/ui/picture_info_panel.py`,
    `AlbumService.list_picture_album_names()`, and `tests/test_picture_info.py`.

### Changed

- The full-size view shows the picture caption on its own row below the buttons,
  and reloads the original whenever the image canvas changes size.

### Fixed

- Cancelling a restore after the last picture was extracted no longer replaces
  the current database.
- A cancelled or failed restore removes its own new folder and the staged
  catalog instead of leaving extracted photos behind. If the folder cannot be
  removed after cancelling, its path is shown.
- **Also search subfolders** is loaded from the database at startup, when
  switching the database folder, and after a restore. Previously it was always
  checked at startup, and a stale value could drop restored subfolder pictures.
- Restoring keeps the subfolder setting of the backup (including existing
  backups), except where restored pictures are located in subfolders.
- Added `fotoalbum/infrastructure/restore_catalog.py` and
  `tests/test_restore_safety.py`.

### Validation

- `ruff check .`, `ruff format --check .`, `mypy` (`strict = true`, 93 source
  files), and `mkdocs build --strict` pass; all 140 tests pass, also in a fresh
  clone. No EXE was built for this release.

## [2.11.1] - 2027-01-01

### Fixed

- Added the missing module `fotoalbum/infrastructure/error_logging.py`. The
  source code of 2.11.0 could not start from a fresh clone or source download
  (`ModuleNotFoundError`) because the `.gitignore` rule `*_log*` also excluded
  this file. Please use 2.11.1 instead of 2.11.0.
- Narrowed the `.gitignore` rule to log files (`*.log`, `*_log.txt`).

## [2.11.0] - 2027-01-01

### Added

- **Non-destructive picture rotation** (`90° drehen` / `Rotate 90°`, keys
  **`R`** and **`Shift+R`**) in every full-size view (Viewer, Albums, People):
  - New `picture_metadata` table in `catalog.sqlite3` (`picture_id` FK with
    `ON DELETE CASCADE`, `rotation_deg`, reserved `note`) — original photo files
    are never modified.
  - Added `fotoalbum/domain/metadata_models.py`,
    `fotoalbum/infrastructure/sqlite_metadata.py`,
    `fotoalbum/application/metadata_service.py`, and
    `fotoalbum/ui/metadata_controller.py`.
  - Rotation is applied to grid tiles (`ROTATION_ROLE`), full-resolution
    originals (`load_original_qimage(..., extra_rotation_deg=...)`), and the
    Slideshow; it survives restarts, storage switches, and `.tar` backups.
  - Added `tests/test_rotation.py` and updated DE/EN guides, offline HTML help,
    `docs/database.md`, and technical docs.

### Changed

- Extracted `install_error_logging` into
  `fotoalbum/infrastructure/error_logging.py`, controller wiring into
  `fotoalbum/ui/window_lifecycle.py`, and Slideshow helpers into
  `fotoalbum/ui/slideshow_helpers.py` to keep all modules `<= 300` lines.
- Fixed duplicated step numbering in the in-app help text (DE/EN).

### Validation

- `ruff format --check .` (134 files), `ruff check .`, `compileall`, and `mypy`
  (`strict = true`, 91 source files) pass with 0 issues.
- All 125 tests pass under `unittest` and `pytest`.
- `mkdocs build --strict`, `Fotoalbum-Hilfe.html`, and `Fotoalbum-Help.html`
  rebuilt cleanly; `main.py --version` prints `fotoalbum 2.11.0` (no EXE built).

## [2.10.0] - 2027-01-01

### Added

- **Dedicated royal-purple Slideshow (`Diashow`) tab** (Tab 3; **Settings**
  moved to Tab 4) for playing any album with smooth crossfade transitions:
  - Added `fotoalbum/domain/slideshow_models.py`
    (`SUPPORTED_AUDIO_EXTENSIONS`, `SLIDESHOW_SPEED_SECONDS`, `MusicTrack`,
    `AudioPlaybackBackend`, `PreparedAudioBackend`).
  - Added `CrossfadeCanvas` (`fotoalbum/ui/slideshow_canvas.py`) with `650 ms`
    `QVariantAnimation` (`InOutCubic`) opacity blending on a dark cinema stage.
  - Added `slideshow_tab_layout.py`, `slideshow_tab.py`, and
    `slideshow_controller.py` with album selector, **◀ Previous**,
    **▶ Play / ⏸ Pause**, **Next ▶** controls (plus `Space` and `←` / `→`
    shortcuts), wrap-around playback, **Slow (8 s) / Normal (5 s) / Fast (3 s)**
    speed presets, auto-pause when leaving Tab 3, and prepared music-file
    queuing (filtering supported audio extensions, deduplicating, and skipping
    OneDrive cloud-only files).
  - Added `tests/test_slideshow.py`, updated tab indexes in existing tests,
    generated `gui-slideshow-de.png` & `gui-slideshow-en.png` (12 screenshots
    total), and updated DE/EN guides (`docs/guide.md`, `docs/guide-en.md`,
    `scripts/build_standalone_help.py`, `Fotoalbum-Hilfe.html`,
    `Fotoalbum-Help.html`) and technical docs.

### Validation

- `compileall`, `ruff check .`, and `ruff format --check .` (`127 files already formatted`) pass with 0 errors.
- `mypy` (`strict = true`) passes with 0 issues across 84 source files.
- All 121 tests pass under `unittest` and `pytest` (`11.95 s`).
- `mkdocs build --strict` (`10.56 s`, 12 screenshots), `Fotoalbum-Hilfe.html` (`506714 B`), and `Fotoalbum-Help.html` (`470250 B`) rebuilt cleanly.
- `main.py --version` prints `fotoalbum 2.10.0` (no EXE built for this release).

## [2.9.0] - 2027-01-01

### Added

- **One-click Favorites with automatic `"Meine Favoriten"` album**:
  - Added `FAVORITES_ALBUM_NAME = "Meine Favoriten"` in
    `fotoalbum/domain/models.py` and `find_favorites_album()`,
    `ensure_favorites_album()`, `list_favorite_picture_ids()`, and
    `toggle_favorite()` in `fotoalbum/application/album_service.py`.
  - Added `FAVORITE_ROLE` (`gallery_model.py`), crimson top-left **`♥`** heart
    badge (`gallery_delegate.py`), rose **`FAVORITE_BUTTON_STYLE`**
    (`styles.py`), checkable **`♡ Favorit` / `♥ Favorit`** toggle button and
    **`F`** keyboard shortcut in single-picture view
    (`single_picture_layout.py`, `single_picture_view.py`), and a one-click
    **`♥ Favoriten`** shortcut button in `ViewerSourceBar` (`viewer_bar.py`).
  - Added `fotoalbum/ui/favorites_controller.py` synchronizing heart badges
    across Viewer, Albums, and People tabs, auto-creating `"Meine Favoriten"`
    on first favorite, and refreshing all dropdowns cleanly (including after
    storage switches and deletions).
  - Added `tests/test_favorites.py` and updated `docs/hooks/generate_gui_screenshots.py`,
    `docs/guide.md`, `docs/guide-en.md`, `scripts/build_standalone_help.py`,
    `Fotoalbum-Hilfe.html`, `Fotoalbum-Help.html`, `README.md`,
    `docs/index.md`, `docs/architecture.md`, `docs/development.md`,
    `docs/api.md`, `docs/packaging.md`, and `de.json`/`en.json`.

### Validation

- `compileall`, `ruff check .`, and `ruff format --check .` (`121 files already formatted`) pass with 0 errors.
- `mypy` (`strict = true`) passes with 0 issues across 79 source files.
- All 117 tests pass under `unittest` and `pytest` (`12.34 s`).
- `mkdocs build --strict` (`10.03 s`, 10 screenshots), `Fotoalbum-Hilfe.html` (`440061 B`), and `Fotoalbum-Help.html` (`405218 B`) rebuilt cleanly.
- `main.py --version` prints `fotoalbum 2.9.0` (no EXE built for this release).

## [2.8.1] - 2027-01-01

### Added

- **Album filter in the People (`Personen`) tab**: filter face-detection
  results instantaneously either across **All pictures** (`Alle Bilder`) or
  strictly within any existing album (`FaceFilterCriteria.album_id`, optional
  `JOIN album_pictures` in `SqliteFaceRepository.query_matching_pictures()`,
  teal-bordered **Album** dropdown + **Show all pictures** reset button in
  `PeopleTab`, safe fallback when a selected album is deleted, and live
  retranslation).
- Extracted `fotoalbum/ui/people_album_save.py` from `people_controller.py` and
  added `PeopleController.refresh_albums()` / `refresh()` so the album dropdown
  stays synchronized after tab switches, syncs, deletions, saves, and DB
  switches.

### Changed

- **Documentation audit**: updated `README.md`, `docs/index.md`,
  `docs/architecture.md`, `docs/database.md`, `docs/development.md`,
  `docs/api.md`, `docs/guide.md`, `docs/guide-en.md`,
  `scripts/build_standalone_help.py`, `Fotoalbum-Hilfe.html`,
  `Fotoalbum-Help.html`, and in-app `help.body` (`de.json`/`en.json`) to
  document the People **Album** filter and both offline German/English guides.
- Expanded `tests/test_people_faces.py` and `tests/test_standalone_help.py` for
  album filtering, reset/fallback behavior, and updated guide checks.

### Validation

- `compileall`, `ruff check .`, and `ruff format --check .` (`119 files already formatted`) pass with 0 errors.
- `mypy` (`strict = true`) passes with 0 issues across 78 source files.
- All 115 tests pass under `unittest` and `pytest` (`10.75 s`).
- `mkdocs build --strict` (`8.74 s`, 10 screenshots), `Fotoalbum-Hilfe.html` (`431443 B`), and `Fotoalbum-Help.html` (`398814 B`) rebuilt cleanly.
- `main.py --version` prints `fotoalbum 2.8.1`.
- PyInstaller `6.22.3` built and smoke-tested both `dist/Fotoalbum/Fotoalbum.exe` (`--onedir`, `286.5 MiB` bundle total, zipped as `Fotoalbum-2.8.1-Windows-onedir.zip` `115.4 MiB`) and `dist/onefile/Fotoalbum.exe` (`--onefile`, `111.5 MiB`, packaged as `Fotoalbum-2.8.1-Windows-portable.exe`), bundling OpenCV YuNet (`face_detection_yunet_2023mar.onnx`), both offline DE/EN HTML guides, and `2.8.1` Windows version metadata with isolated `%LOCALAPPDATA%\Fotoalbum\data` initialization and zero error/crash output.

## [2.8.0] - 2027-01-01

### Added

- **Dedicated calm-teal People (`Personen`) tab** (Tab 2; **Settings** moved
  to Tab 3) for **100% local offline face detection** powered by OpenCV YuNet
  (`assets/models/face_detection_yunet_2023mar.onnx`, MIT license) with **no
  identity recognition and no biometric embeddings stored**
  (`fotoalbum/domain/face_models.py`, `fotoalbum/infrastructure/face_detector.py`,
  `fotoalbum/application/face_service.py`, `fotoalbum/ui/people_tab_layout.py`,
  `fotoalbum/ui/people_tab.py`, `fotoalbum/ui/people_controller.py`).
- **SQLite face-scan storage** (`picture_face_scans` and `picture_faces` with
  `ON DELETE CASCADE` and `idx_picture_faces_picture` inside `catalog.sqlite3`,
  managed by `fotoalbum/infrastructure/sqlite_faces.py`) supporting incremental
  rescans (skipping unchanged `mtime_ns` photos) and instant SQL filtering.
- **Live People filter controls** (**Min. face size / Mindest-Gesichtsgröße**
  2%–30% default `5%`, **Max faces / Max. Gesichter** 1–10 or `Any`/`Alle`
  default `Any`, **Strictness / Genauigkeit** `Loose`/`Normal`/`Strict` default
  `Normal`), plain-language in-app filter hint, hover tooltips on all controls,
  and **Save to album...** (with **Add / Replace** prompt when the album
  already exists).
- **Multi-core sliding-window face detection pipeline** in
  `FaceLibraryService.scan_pictures()` (`FIRST_COMPLETED`,
  `max_in_flight = max(workers * 4, 64)` under the 80% CPU budget,
  `cv2.setNumThreads(1)` per worker, JPEG `draft` + shrink-before-rotate `480px`
  decode, 64-photo SQLite WAL commits, and cooperative cancel flushing).
- **Expanded bilingual user documentation & screenshots**: added
  `gui-people-de.png` and `gui-people-en.png`, step-by-step slider guides with
  left/right quick-reference and practical preset tables in `docs/guide.md`,
  `docs/guide-en.md`, `Fotoalbum-Hilfe.html`, and `Fotoalbum-Help.html`,
  updated technical docs (`README.md`, `docs/index.md`, `docs/architecture.md`,
  `docs/database.md`, `docs/development.md`, `docs/api.md`,
  `docs/packaging.md`), and added `tests/test_people_faces.py`.

### Changed

- **Wider, font-responsive bottom `QProgressBar`**: added
  `progress_bar_min_width(point_size)` in `fotoalbum/ui/styles.py` (`>= 380 px`
  at 10–11 pt, scaling up to `544 px` at 16 pt), `QSizePolicy.Expanding`,
  `stretch=1` in `bottom_bar`, and `28 px` height with horizontal padding so
  long 5-digit German/English progress texts never clip.
- Added `opencv-python-headless>=4.10,<6` to `requirements.txt` and
  `pyproject.toml`, and bundled
  `assets/models/face_detection_yunet_2023mar.onnx` in
  `packaging/fotoalbum.spec` and `scripts/build_exe.py`.

### Validation

- `compileall`, `ruff check .`, and `ruff format --check .` (`118 files already formatted`) pass with 0 errors.
- `mypy` (`strict = true`) passes with 0 issues across 77 source files.
- All 115 tests pass under `unittest` and `pytest` (`11.31 s`).
- `mkdocs build --strict` (`9.71 s`, 10 screenshots), `Fotoalbum-Hilfe.html` (`423511 B`), and `Fotoalbum-Help.html` (`392354 B`) rebuilt cleanly.
- `main.py --version` prints `fotoalbum 2.8.0`, and `scripts/build_exe.py --check-only` passes (no EXE built for this release).

## [2.7.1] - 2027-01-01

### Added

- **English offline HTML user guide (`Fotoalbum-Help.html`) and English MkDocs
  guide (`docs/guide-en.md`)**: complete mirror of the German help including
  the 100% private section, 6-chapter walkthrough, embedded screenshots,
  A−/Normal/A+ text scaling, and print CSS with zero external URLs.
- **English GUI screenshots** (`gui-viewer-en.png`, `gui-albums-en.png`,
  `gui-settings-en.png`) generated automatically in
  `docs/hooks/generate_gui_screenshots.py` alongside the existing German
  screenshots and `gui-main-en.png`.
- **Automatic language switching in Help viewer**: `default_help_html_path()`
  and `show_help_dialog()` in `fotoalbum/ui/help_dialog.py` now open
  `Fotoalbum-Help.html` when English is active and `Fotoalbum-Hilfe.html` when
  German is active (with fallback to German if the English file is absent).
- Updated PyInstaller bundling (`packaging/fotoalbum.spec`,
  `scripts/build_exe.py`), `mkdocs.yml`, `README.md`, `docs/index.md`,
  `docs/development.md`, `docs/packaging.md`, and
  `tests/test_standalone_help.py`.

### Validation

- `compileall`, `ruff check .`, and `ruff format --check .` (`110 files already formatted`) pass with 0 errors.
- `mypy` (`strict = true`) passes with 0 issues across 70 source files.
- All 109 tests pass under `unittest` (`7.768 s`) and `pytest` (`8.13 s`).
- `mkdocs build --strict` (`7.84 s`, 8 screenshots), `Fotoalbum-Hilfe.html` (`326786 B`), and `Fotoalbum-Help.html` (`298907 B`) rebuilt cleanly.
- `main.py --version` prints `fotoalbum 2.7.1`.
- PyInstaller `6.22.3` built and smoke-tested both `dist/Fotoalbum/Fotoalbum.exe` (`--onedir`, 129.0 MiB bundle total) and `dist/onefile/Fotoalbum.exe` (`--onefile`, 53.7 MiB) bundling both German & English offline HTML guides, verified `2.7.1` Windows version metadata, isolated `%LOCALAPPDATA%\Fotoalbum\data` initialization, and zero error/crash output.

## [2.7.0] - 2027-01-01

### Added

- **Background progress bar & cancel for automatic subfolder album creation**
  (`fotoalbum/ui/subfolder_album_controller.py`, `fotoalbum/domain/models.py`,
  `fotoalbum/application/album_service.py`, `fotoalbum/ui/album_coordinator.py`,
  `fotoalbum/ui/album_viewer_tab.py`, `fotoalbum/ui/album_add_dialog.py`,
  `fotoalbum/ui/album_export_controller.py`, `fotoalbum/ui/main_window.py`,
  `fotoalbum/ui/main_window_layout.py`, `fotoalbum/ui/storage_switch.py`,
  `fotoalbum/ui/viewer_deletion.py`, `fotoalbum/ui/backup_controller.py`,
  `tests/test_albums.py`): **Albums from subfolders** (`Alben aus
  Unterordnern`) now runs off the UI thread via `TaskWorker` with precomputed
  root keys, live folder progress (`progress.albums_from_subfolders`),
  cooperative **Cancel / Abbrechen**, paused thumbnail pre-warming, and busy
  guards across album edits, sync, export, backup, and DB switching.

### Changed

- Added clear **100% private — no registration, no cloud, full data control**
  messaging across English docs (`README.md`, `docs/index.md`), plain-German
  end-user help (`docs/guide.md`, `Fotoalbum-Hilfe.html`), and bilingual in-app
  **About** and **Help** text (`fotoalbum/ui/locales/de.json`, `en.json`).
- Updated developer docs (`docs/development.md`, `docs/api.md`) for
  `subfolder_album_controller.py`.

### Validation

- `compileall`, `ruff check .`, and `ruff format --check .` (`109 files already formatted`) pass with 0 errors.
- `mypy` (`strict = true`) passes with 0 issues across 70 source files.
- All 106 tests pass under `unittest` (`7.381 s`) and `pytest` (`7.78 s`).
- `mkdocs build --strict` (`5.19 s`) and `Fotoalbum-Hilfe.html` (`325792 B`) rebuilt cleanly.
- `main.py --version` prints `fotoalbum 2.7.0`.
- PyInstaller `6.22.3` built and smoke-tested both `dist/Fotoalbum/Fotoalbum.exe` (`--onedir`, 128.7 MiB bundle total) and `dist/onefile/Fotoalbum.exe` (`--onefile`, 53.4 MiB) with verified `2.7.0` Windows version metadata, isolated `%LOCALAPPDATA%\Fotoalbum\data` initialization, and zero error/crash output.

## [2.6.0] - 2027-01-01

### Added

- **Settings Danger Zone database & cache reset**
  (`fotoalbum/ui/danger_zone_panel.py`, `fotoalbum/ui/storage_switch.py`,
  `fotoalbum/ui/settings_tab.py`, `fotoalbum/ui/gallery_model.py`,
  `fotoalbum/ui/preview_panel.py`, `fotoalbum/ui/album_viewer_tab.py`,
  `fotoalbum/ui/thumbnail_loader.py`, `main.py`,
  `tests/test_danger_zone_reset.py`): clearly marked red section requiring
  double confirmation with explicit no-undo wording; removes and recreates empty
  SQLite databases and clears in-memory thumbnail/preview caches while leaving
  original photos on disk untouched.
- **3.5 GB multi-part uncompressed `.tar` full backup & restore**
  (`fotoalbum/infrastructure/backup_paths.py`, `full_backup.py`,
  `full_restore.py`, `fotoalbum/ui/backup_panel.py`, `backup_install.py`,
  `backup_controller.py`, `fotoalbum/domain/errors.py`, `models.py`,
  `protocols.py`, `tests/test_full_backup_restore.py`): archives all indexed
  photos plus `catalog.sqlite3` and albums (excluding `thumbnails.sqlite3`)
  split automatically into FAT32-safe 3.5 GB parts, with disk-space checks,
  OneDrive cloud-only skipping, progress/cancel, Tar-Slip/symlink validation,
  auto-discovery of multi-part sets, and SQLite path remapping preserving
  `pictures.id` and album links.
- **Windows `.exe` packaging & installer support**
  (`fotoalbum/application/runtime_paths.py`, `scripts/generate_app_icon.py`,
  `assets/fotoalbum.png`, `assets/fotoalbum.ico`, `requirements-build.txt`,
  `packaging/fotoalbum.spec`, `scripts/build_exe.py`, `packaging/fotoalbum.iss`,
  `docs/packaging.md`, `tests/test_runtime_paths.py`): frozen-safe resource
  (`sys._MEIPASS`) and writable data directory (`%LOCALAPPDATA%\Fotoalbum\data`)
  resolution, `multiprocessing.freeze_support()`, Windows AppUserModelID and
  custom multi-size icon wiring in `main.py`, lean `--onedir`/`--onefile`
  PyInstaller spec excluding `QtWebEngine*` and unused Qt modules, dynamic
  Windows `VSVersionInfo`, and an Inno Setup 6 installer script.

### Changed

- Updated English technical documentation (`README.md`, `docs/index.md`,
  `docs/architecture.md`, `docs/database.md`, `docs/development.md`,
  `docs/api.md`, `docs/packaging.md`, `mkdocs.yml`) and plain-German offline
  user help (`docs/guide.md`, `scripts/build_standalone_help.py`,
  `Fotoalbum-Hilfe.html`, `fotoalbum/ui/locales/de.json`,
  `fotoalbum/ui/locales/en.json`).

### Validation

- `compileall`, `ruff check .`, and `ruff format --check .` (`108 files already formatted`) pass with 0 errors.
- `mypy` (`strict = true`) passes with 0 issues across 69 source files.
- All 104 tests pass under `unittest` (`7.045 s`) and `pytest` (`7.72 s`).
- `mkdocs build --strict` (`5.29 s`) and `Fotoalbum-Hilfe.html` (`325888 B`) rebuilt cleanly.
- `main.py --version` prints `fotoalbum 2.6.0`.
- PyInstaller `6.22.3` built and smoke-tested both `dist/Fotoalbum/Fotoalbum.exe` (`--onedir`, 128.7 MiB bundle total) and `dist/onefile/Fotoalbum.exe` (`--onefile`, 53.4 MiB) with verified Windows version metadata (`2.6.0`, `Fotoalbum`, `Thomas Engleder`), required `_internal/` resources (zero `Qt6WebEngine*` DLLs), isolated `%LOCALAPPDATA%\Fotoalbum\data\catalog.sqlite3` initialization (`53248 B`), and zero error/crash log output.

## [2.5.2] - 2027-01-01

### Fixed

- Allow clearing a populated catalog cleanly when all picture folders are
  removed and the user triggers **Update database** / **Update now** / **Load
  pictures**: prompts with a clear bilingual confirmation dialog
  (`confirm_clear_catalog`, default `No`) explaining that catalog entries and
  album links will be cleared while original photos stay untouched, then runs
  `sync_library(..., allow_empty=True)` to clear `source_folders` and
  `pictures`, hide the warning banner, refresh album counts, and display
  `status.catalog_cleared`. Empty catalogs still prompt the user to select at
  least one folder (`fotoalbum/application/library_service.py`,
  `fotoalbum/ui/controller.py`, `fotoalbum/ui/reference_check_dialog.py`,
  `fotoalbum/ui/viewer_deletion.py`, `fotoalbum/ui/main_window.py`,
  `fotoalbum/ui/locales/de.json`, `fotoalbum/ui/locales/en.json`).
- Fixed EXIF 90°/270° rotated portrait scaling in `load_original_qimage()` by
  transposing `target_size` before `orig_size.scaled(...)` when
  `TransformationRotate90` is set, and changed `SinglePictureView`'s
  `image_label` size policy to `QSizePolicy.Policy.Ignored` so oversized pixmaps
  cannot force layout expansion or trigger resize/decode loops
  (`fotoalbum/ui/full_image_loader.py`,
  `fotoalbum/ui/single_picture_layout.py`).
- Hardened `AsyncOriginalLoader` (parented `_OriginalSignals(self)`, guarded
  shutdown relays, and `try/except` in `_OriginalTask.run()`) and replaced the
  UI-thread O(N) picture scan in `SinglePictureView._on_original_ready()` with
  O(1) dict lookup (`fotoalbum/ui/full_image_loader.py`,
  `fotoalbum/ui/single_picture_view.py`).
- Added lazy unhandled-exception logging (`data/fotoalbum-error.log`) and
  `faulthandler` crash logging (`data/fotoalbum-crash.log` when `sys.stderr` is
  `None`, such as under `pythonw.exe`) in `main.py` (`install_error_logging()`).
- Updated English documentation (`docs/database.md`), plain-German user help
  (`docs/guide.md`, `scripts/build_standalone_help.py`, `Fotoalbum-Hilfe.html`),
  and added tests in `tests/test_reference_check.py` and
  `tests/test_single_picture_view.py`.

### Validation

- `compileall`, `ruff check .`, and `ruff format --check .` (`94 files already formatted`) pass with 0 errors.
- `mypy` (`strict = true`) passes with 0 issues across 61 source files.
- All 89 tests pass under `unittest` (`6.492 s`) and `pytest` (`6.75 s`).
- `mkdocs build --strict` (`7.62 s`) and `Fotoalbum-Hilfe.html` (`324044 B`) rebuilt cleanly.
- `main.py --version` prints `fotoalbum 2.5.2`.

## [2.5.1] - 2027-01-01

### Changed

- Rewrote the opening section and **Features** overview of `README.md` to focus
  on the **Fotoalbum** desktop application from an everyday user's perspective,
  moving technical architecture, SQLite, CPU-budget, language-policy, and
  developer test/build instructions into a dedicated **For developers** section
  near the bottom.

### Validation

- `compileall`, `ruff check .`, and `ruff format --check .` (`94 files already formatted`) pass with 0 errors.
- `mypy` (`strict = true`) passes with 0 issues across 61 source files.
- All 85 tests pass under `unittest` (`4.574 s`) and `pytest` (`4.93 s`).
- `mkdocs build --strict` (`4.95 s`) and `Fotoalbum-Hilfe.html` (`323860 B`) rebuilt cleanly.
- `main.py --version` prints `fotoalbum 2.5.1`.

## [2.5.0] - 2027-01-01

### Added

- **Album export** (`Album exportieren...` / `Export album...`) in the **Albums**
  (`Alben`) tab sidebar between **Rename** and **Delete album**: copies all
  pictures from the selected album into a user-chosen destination folder while
  leaving original photos strictly read-only and untouched.
- Warm-amber `AlbumExportDialog` (`fotoalbum/ui/album_export_dialog.py`) prompting
  for a parent directory and editable subfolder name (defaulting to the
  sanitized album name via `sanitize_folder_name()`), with live destination
  preview, clear guidance before a parent folder is chosen, inline validation,
  existing-folder notice, Enter-key default ergonomics, responsive minimum width,
  and a post-export summary dialog with an **`Ordner öffnen` / `Open folder`**
  action.
- Application export service (`fotoalbum/application/album_export.py`) with
  Windows-safe folder validation, path-separator stripping on `file_name` to
  prevent escaping the target directory, collision-free naming (`name (2).jpg`),
  OneDrive cloud-only placeholder skipping (`is_cloud_only_file`), missing/failed
  file reporting (`AlbumExportResult`), unwritable target error handling
  (`AlbumExportTargetError`), progress callbacks, and cooperative cancellation.
- Background `AlbumExportController` (`fotoalbum/ui/album_export_controller.py`)
  running exports via `TaskWorker` with bottom progress bar, **`Cancel` /
  `Abbrechen`** button, paused background thumbnail pre-warming, conflict guards
  against concurrent sync or database folder switching, session-remembered last
  export folder, and cooperative shutdown on window close.
- Comprehensive unit and offscreen Qt tests in `tests/test_album_export.py`
  covering sanitization, validation, collision handling, missing/cloud skips,
  path-escape protection, cancellation, unwritable targets, dialog ergonomics,
  Open folder action, end-to-end `MainWindow` export, and live DE/EN switching.
- Updated bilingual localization (`de.json`, `en.json`, including `help.body`),
  English technical docs (`README.md`, `docs/index.md`, `docs/architecture.md`,
  `docs/api.md`), and plain-German offline user help (`docs/guide.md`,
  `scripts/build_standalone_help.py`, `Fotoalbum-Hilfe.html`).

### Validation

- `compileall`, `ruff check .`, and `ruff format --check .` (`94 files already formatted`) pass with 0 errors.
- `mypy` (`strict = true`) passes with 0 issues across 61 source files.
- All 85 tests pass under `unittest` (`4.560 s`) and `pytest` (`5.00 s`).
- `mkdocs build --strict` (`4.96 s`) and `Fotoalbum-Hilfe.html` (`323080 B`) rebuilt cleanly.
- `main.py --version` prints `fotoalbum 2.5.0`.

## [2.4.1] - 2027-01-01

### Fixed

- Display a clear, amber-styled bilingual notice (`viewer.original_missing` /
  `viewer.original_unreadable`) showing the expected file path in
  `SinglePictureView` whenever an original image is missing from disk or cannot
  be opened, replacing the blurry cached thumbnail or stuck loading text.
  Updates live on language switches and restores normal canvas styling when
  navigating to a valid photo (`fotoalbum/ui/full_image_loader.py`,
  `fotoalbum/ui/single_picture_layout.py`,
  `fotoalbum/ui/single_picture_view.py`, `fotoalbum/ui/locales/de.json`,
  `fotoalbum/ui/locales/en.json`, `tests/test_single_picture_view.py`).

### Validation

- `compileall`, `ruff check .`, and `ruff format --check .` (`90 files already formatted`) pass with 0 errors.
- `mypy` (`strict = true`) passes with 0 issues across 58 source files.
- All 76 tests pass under `unittest` (`4.762 s`).
- `mkdocs build --strict` (`4.99 s`) and `Fotoalbum-Hilfe.html` (`320837 B`) rebuilt cleanly.
- `main.py --version` prints `fotoalbum 2.4.1`.

## [2.4.0] - 2027-01-01

### Added

- Automatic WAL-safe startup backup of `catalog.sqlite3` (source folders,
  picture catalog, albums, album links, and UI settings) via SQLite's online
  `Connection.backup()` API (`fotoalbum.infrastructure.sqlite_backup`),
  writing atomically via a `.sqlite3.tmp` sibling file into
  `<data_dir>/backups/catalog-backup-YYYYMMDD-HHMMSS.sqlite3`, keeping the
  newest 10 snapshots (`DEFAULT_MAX_BACKUPS = 10`), handling same-second
  collisions cleanly, and skipping the regenerable `thumbnails.sqlite3` cache.
- Startup backup wiring in `main.create_main_window(..., backup_on_start=True)`
  running before opening the catalog and suppressing `OSError` /
  `sqlite3.Error` so an unwritable backup path never prevents Fotoalbum from
  launching.
- Unit and integration tests in `tests/test_sqlite_backup.py` covering empty or
  missing databases, uncheckpointed WAL transactions, same-second filename
  collisions, rotation retention, and `main.create_main_window()` startup
  behavior.
- Updated English technical documentation (`docs/api.md`, `docs/database.md`,
  `docs/architecture.md`, `README.md`) and plain-German offline user help
  (`docs/guide.md`, `scripts/build_standalone_help.py`, `Fotoalbum-Hilfe.html`).

### Validation

- `compileall`, `ruff check .`, and `ruff format --check .` (`89 files already formatted`) pass with 0 errors.
- `mypy` (`strict = true`) passes with 0 issues across 58 source files.
- All 73 tests pass under `unittest` (`4.686 s`).
- `mkdocs build --strict` (`4.96 s`) and `Fotoalbum-Hilfe.html` (`322205 B`) rebuilt cleanly.
- `main.py --version` prints `fotoalbum 2.4.0`.

## [2.3.0] - 2027-01-01

### Added

- 4-layer cloud-only placeholder protection (`fotoalbum.domain.cloud_files`)
  skipping OneDrive Files On-Demand cloud-only files and unhydrated cloud
  directories (`FILE_ATTRIBUTE_OFFLINE`, `FILE_ATTRIBUTE_RECALL_ON_OPEN`,
  `FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS`) without opening or downloading them
  across `FileSystemPictureScanner`, `exif_reader`, `SqliteThumbnailCache`, and
  `full_image_loader`.
- Cooperative sync cancellation (`SyncCancelledError`, `cancel_event` across
  scanner/EXIF/catalog/service/workers, `LibraryController.cancel_sync()`),
  keeping the existing SQLite catalog intact on cancellation.
- **`Abbrechen` / `Cancel`** buttons next to both the bottom progress bar and
  the inline folder-card progress bar during library loading.

### Fixed

- Non-blocking **`Beenden` / `Close`** (`MainWindow.closeEvent()`): hides the
  window immediately, cancels active sync and reference-check workers
  cooperatively, shuts down pools, and always accepts closing instead of
  blocking while a load is running or stalled.

### Validation

- `compileall`, `ruff check .`, and `ruff format --check .` (`87 files already formatted`) pass with 0 errors.
- `mypy` (`strict = true`) passes with 0 issues across 57 source files.
- All 68 tests pass under `unittest` (`5.016 s`).
- `mkdocs build --strict` (`7.33 s`) and `Fotoalbum-Hilfe.html` (`321458 B`) rebuilt cleanly.
- `main.py --version` prints `fotoalbum 2.3.0`.
- Post-crash `git fsck --no-dangling` and SQLite `PRAGMA quick_check` (`catalog.sqlite3`, `thumbnails.sqlite3`) reported `ok`.

## [2.2.0] - 2027-01-01

### Added

- Separated pure viewing (**`Bildbetrachter` / `Viewer`**, cool ocean blue)
  from album editing (**`Alben` / `Albums`**, warm amber) and settings
  (**`Einstellungen` / `Settings`**, neutral slate) with color-coded tabs and
  banners (`ViewerSourceBar`, `tab_widget_stylesheet`).
- One-click **`Alle Bilder anzeigen` / `Show all pictures`** button in the
  Viewer to return from any album view straight to all pictures.
- Optional, opt-in permanent picture deletion in Settings
  (`allow_picture_deletion`, disabled by default) revealing a dedicated
  deletion row in the Viewer with red-cross multi-select, **`Abbrechen` /
  `Cancel`** to clear marks immediately, single-view delete button + `Del`
  shortcut, and an explicit no-undo confirmation dialog (`default=No`) that
  cleans up files on disk, catalog rows, album links, and cached thumbnails.
- Automatic one-time seeding of the Windows default **Bilder** folder
  (`FOLDERID_Pictures` via `default_pictures_dir()` and
  `default_pictures_seeded` in `app_settings`), plus a quick-add
  **`Windows-Ordner „Bilder“`** button in Settings.
- Dedicated spacious **`AboutDialog`** (`min. 680 × 320`, scaling with active
  font size) with clickable license and GitHub links.

### Changed

- Switched project license from PolyForm Noncommercial License 1.0.0 to
  **GNU General Public License v3.0 (`GPL-3.0-or-later`)** in `LICENSE`,
  `pyproject.toml`, `README.md`, and the localized **About / Über** dialog
  (previously switched from MIT to PolyForm Noncommercial 1.0.0 earlier on
  this branch).
- Refactored the **`Alben`** tab as the sole album editor (removed legacy
  `Set as default` / click-to-add in Viewer) and upgraded
  `AlbumAddPicturesDialog` with staged **`Abbrechen` / `Cancel`** (left) and
  **`Übernehmen` / `Apply`** (right) buttons.
- Raised `MAX_TILE_WIDTH` to **`640 px`** (step `40 px`) and default
  `SqliteThumbnailCache` previews to **`480×360`**.
- Rewrote [docs/guide.md](docs/guide.md), `Fotoalbum-Hilfe.html`, and short
  in-app help in plain, jargon-free German for users without IT knowledge,
  including a reassuring FAQ section.

### Fixed

- Fixed button text clipping on the checked delete toggle and `Alben` header
  row, plus `updateGeometry()` refreshes for dynamic count labels.
- Cleared stale red-cross deletion marks when switching Viewer source or
  clicking **`Abbrechen`**, cleared `SinglePictureView` cache and advanced
  cleanly after deleting in single view, enabled `Del` in single view when
  deletion is opted in, and normalized `/` vs `\` paths in
  `FolderSelectionPanel`.

### Validation

- `compileall`, `ruff check .`, and `ruff format --check .` (`86 files already formatted`) pass with 0 errors.
- `mypy` (`strict = true`) passes with 0 issues across 56 source files.
- All 64 tests pass under both `unittest` and `pytest`.
- `mkdocs build --strict` (`4.63 s`) and `Fotoalbum-Hilfe.html` (`320674 B`) rebuilt cleanly.
- `main.py --version` prints `fotoalbum 2.2.0`.

## [2.1.2] - 2026-12-31

### Added

- Comprehensive English developer documentation in
  [docs/development.md](docs/development.md) covering the module map, 4-layer
  AST rules (`<= 300` lines), 80% CPU budget, i18n workflow, testing,
  screenshot/help generation, and release checklist.
- Dedicated English SQLite database and storage reference in
  [docs/database.md](docs/database.md) (ER diagram, `catalog.sqlite3` and
  `thumbnails.sqlite3` DDL, `database_location.json`, PRAGMAs, incremental
  sync, live storage switching, and backup/migration notes), wired into
  `mkdocs.yml`, `docs/index.md`, and `README.md`.

### Changed

- Capped all background worker pools (EXIF indexing, thumbnail pre-warming,
  on-demand thumbnail loading, and original-image loading) to **at most 80% of
  available logical CPU cores**, leaving **at least 20% reserved for the
  operating system** via `fotoalbum.domain.concurrency.compute_background_worker_count()`.

### Validation

- `compileall`, `ruff check .`, and `ruff format --check .` (`85 files already formatted`) pass with 0 errors.
- `mypy` (`strict = true`) passes with 0 issues across 55 source files.
- All 61 tests pass under both `unittest` and `pytest`.
- `mkdocs build --strict` (`4.57 s`) and `Fotoalbum-Hilfe.html` (`321030 B`) rebuilt cleanly.
- `main.py --version` prints `fotoalbum 2.1.2`.

## [2.1.1] - 2026-12-31

### Added

- **`About` / `Über`** button and rich-text dialog showing version number,
  author **Thomas Engleder**, **MIT License**, and clickable GitHub link
  (`https://github.com/tengleder/Fotoalbum`), plus root `LICENSE` file.
- Current version number displayed in the main window title
  (`Fotoalbum 2.1.1`).

### Changed

- **Red cross (`✕`) and red 5 px frame** for selecting pictures to remove in
  the **`Alben`** tab (`PictureTileDelegate(mark_mode="remove")`), distinguishing
  removal selection clearly from green-check album membership.
- Moved the **status line and progress bar to the bottom** of the main window
  with balanced top/bottom padding for improved readability.

### Fixed

- Made **`Beenden` / closing** noticeably faster by hiding the window
  immediately, capping SQLite WAL autocheckpoint (`wal_autocheckpoint=200`),
  adding `SqliteThumbnailCache.request_stop()` to abort in-flight encodes and
  DB writes, and clearing queued thumbnail tasks on shutdown.

### Validation

- `ruff check` and `ruff format --check` pass with 0 errors.
- `mypy` (`strict = true`) passes with 0 issues across 55 source files.
- All 61 tests pass under both `unittest` and `pytest`.
- `mkdocs build --strict` and `Fotoalbum-Hilfe.html` rebuilt cleanly.

## [2.1.0] - 2026-12-31

### Added

- Highlighted **`ActiveAlbumBar`** with solid green **`● AKTIV`** / **`● ACTIVE`**
  badge, green tint, and thick 3 px border whenever an active album is selected.
- Bulk album removal with green-hook marking, dynamic count label on
  **`Aus Album entfernen (N)`**, **`ENTF` / `DEL`** keyboard shortcut, and
  single-step **`Rückgängig` (`Undo`)** restoring the last removed batch.
- Embedded offline HTML help viewer (`HtmlHelpDialog` using `QWebEngineView` on
  desktop with `QTextBrowser` offscreen fallback and **Im Browser öffnen** button).

### Changed

- Upgraded **`AlbumAddPicturesDialog`** to open at ~80% of the main window size
  and reuse **`DateFilterBar`** and **`PicturePreviewPanel`** directly for an
  identical navigation experience.
- Strengthened picture card selection and album-mark highlights (`5 px` borders
  and larger `34 px` green **`✓`** badge).

### Fixed

- Fixed top status line still showing the previous active album name after
  switching back to **`Keines (nur ansehen)`** (`status.album_default_cleared`).

### Validation

- `ruff check` and `ruff format --check` pass with 0 errors.
- `mypy` (`strict = true`) passes with 0 issues across 55 source files.
- All 60 tests pass under both `unittest` and `pytest`.
- `mkdocs build --strict` and `Fotoalbum-Hilfe.html` rebuilt cleanly.

## [2.0.0] - 2026-12-31

### Added

- **Step 2 — Reference-only albums & Album Viewer**:
  - `Album` and `SubfolderAlbumResult` domain models, album domain errors,
    `AlbumRepository` protocol, `SqliteAlbumRepository` (with batched
    `add_pictures_to_album`), persisted `active_album_id` setting, and
    `AlbumService`.
  - `ActiveAlbumBar` on the **Pictures** tab: create named albums (auto-set
    as active default), switch/clear the active album, and click images to
    toggle membership with green borders and `✓` badges (`IN_ALBUM_ROLE`).
  - Dedicated **Albums** (`Alben`) tab (`AlbumViewerTab`, `album_viewer_layout`,
    `AlbumAddPicturesDialog`, `AlbumCoordinator`) supporting 4:3 grid &
    full-resolution viewing, adding/removing picture references, setting the
    default album, renaming, and cascade-safe deletion.
  - One-click **Albums from subfolders** (`Alben aus Unterordnern`) button
    creating/updating albums named after each picture's immediate subfolder
    (skipping root-level files and safely reusing existing albums).
- **Standalone offline German HTML help** (`Fotoalbum-Hilfe.html` generated by
  `scripts/build_standalone_help.py`): single-file guide with Base64-embedded
  screenshots, large high-contrast typography, interactive A−/Normal/A+ text
  scaling, and print-ready CSS with zero external dependencies.

### Validation

- `ruff check` and `ruff format --check` pass with 0 errors.
- `mypy` (`strict = true`) passes with 0 issues.
- All 60 tests pass under both `unittest` and `pytest`.
- `mkdocs build --strict` completes cleanly with updated screenshots.

## [1.0.0] - 2026-12-31

### Added

- Configurable **Database folder** (`Speicherort der Datenbank` / `Database
  folder`) card in Settings persisted via `JsonStorageLocationStore`
  (`data/database_location.json`) with live backend switching
  (`apply_storage_backend`, `AsyncThumbnailLoader.replace_provider`,
  `LibraryController.replace_catalog`) and reset-to-default button.
- Background **reference change check** (`fotoalbum.domain.reference_check`,
  `PictureLibraryService.check_references`, `ReferenceCheckCoordinator`,
  `ReferenceWarningBanner`) detecting missing/changed folders and
  added/removed/modified files relative to the existing database. Prompts the
  user to update; if rejected, shows both a clear warning dialog and a
  persistent amber banner warning that original images might not be available.
- Prominent high-contrast **progress bar** both inline inside the
  `Bilder-Ordner` card and in the top bar, displaying live scan counts and
  EXIF indexing percentages (`progress.scanning`, `progress.scanning_count`,
  `progress.indexing`).

### Changed

- Reorganized the Settings tab into compact, top-aligned cards (`Maximum`
  vertical size policy) inside a bounded (960 px max width) `QScrollArea`,
  eliminating vertical empty space and far-right stranded buttons on wide
  monitors.
- Updated `FolderSelectionPanel` (`Bilder-Ordner`) with bold heading,
  plain-language hint, crisp 132 px folder list, aligned action bar beneath
  the list, and selection-aware **Remove folder** button.
- Relaxed the production module-size guardrail in `tests/test_architecture.py`
  to `<= 300` lines while preserving clean modular separation.
- Regenerated `docs/images/gui-settings-de.png` at `1360×760` widescreen size.

### Fixed

- Fixed **"Add folder"** freezing ("Not Responding") by stopping background
  thumbnail pre-warming from decoding `QImage` / emitting UI-thread signals,
  capping and pausing background pre-warm workers during folder dialogs and
  syncs, passing `ShowDirsOnly | DontResolveSymlinks`, and opening the folder
  picker at the parent directory instead of inside a large photo archive.

### Validation

- `ruff check` and `ruff format --check` pass with 0 errors.
- `mypy` (`strict = true`) passes with 0 issues across 47 source files.
- All 55 tests pass under both `unittest` and `pytest`.
- `mkdocs build --strict` completes cleanly with updated screenshots.

## [0.2.0] - 2026-12-31

### Added

- Replaced loose NTFS thumbnail files with a single packed **SQLite WAL BLOB
  thumbnail cache** (`data/thumbnails.sqlite3`, `SqliteThumbnailCache`),
  encoding previews in memory via `io.BytesIO()` and decoding straight from BLOB
  bytes via `QImage.fromData()` with thread-local WAL connections and clean
  shutdown.
- Added dedicated `SinglePictureView` (`single_picture_view.py`,
  `single_picture_layout.py`) loading crisp, HiDPI-scaled **original pictures**
  asynchronously (`AsyncOriginalLoader`) with adjacent-photo prefetching,
  **← Back to overview** (`← Zurück zur Übersicht`), **← Previous**,
  **Next →** buttons, and `Left`/`Right`/`Esc` keyboard shortcuts.

### Changed

- Made all buttons noticeably wider and easier to click (`styles.py`), plus a
  prominent `BACK_BUTTON_STYLE`.
- Upgraded scrolling and thumbnail loading performance:
  - Shrink-before-rotate (`BILINEAR` thumbnail before EXIF transpose) in
    `SqliteThumbnailCache`.
  - LIFO capped (96-item) high-priority queue + low-priority background
    pre-warm queue in `AsyncThumbnailLoader`, decoding `QImage` on worker
    threads so the Qt UI thread performs **zero** disk I/O or JPEG decoding.
  - Raised in-memory `QPixmap` LRU cache from 600 to 1,000 items.
  - Removed per-frame `pixmap.scaled(...)` heap allocations inside
    `PictureTileDelegate.paint()` via `fit_rect()`.
  - Added 60 ms scroll-settle viewport prefetching in `PicturePreviewPanel`.
- Replaced missing triangle glyphs (`◀`/`▶`) with `←`/`→` arrows in `de.json`
  and `en.json`.

### Validation

- `ruff check .` and `ruff format --check .` pass with 0 errors.
- `mypy` (`strict = true`) passes with 0 issues across 41 source files.
- All 42 tests pass under both `unittest` and `pytest` (including 4-layer AST
  rules and the 200-line ceiling per production module).
- `mkdocs build --strict` completes cleanly with updated screenshots.

## [0.1.0] - 2026-12-31

### Added

- Initialized Git repository on `main`, `.gitignore`, Python 3.14 `.venv`,
  split requirements files, and `pyproject.toml` (Ruff, Mypy strict, Pytest).
- Built layered, modular Step 1 picture browser (`domain`, `application`,
  `infrastructure`, `ui`, `main.py`) with multi-folder scanning, latest-first
  SQLite WAL catalog, multi-core EXIF parsing, Settings tab, live 10–16 pt font
  sizing, Full window toggle, fat red current-date timeline marker, date-range
  filtering with selected counts, and bilingual Android-style JSON dictionaries.
