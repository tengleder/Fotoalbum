# Development guide

This guide covers repository layout, architecture rules, database pointers,
concurrency, localization, testing, documentation builds, and release steps
for **Fotoalbum**.

## Language and documentation policy

- **Technical documentation** (code comments, Google-style docstrings,
  `README.md`, `CHANGELOG.md`, `docs/index.md`, `docs/architecture.md`,
  `docs/database.md`, `docs/development.md`, `docs/packaging.md`,
  `docs/api.md`): strictly **English**.
- **User interface and end-user help** (`docs/guide.md`,
  `Fotoalbum-Hilfe.html`, and the in-app Help dialog): **simple, polite
  German** designed for elderly users with no IT knowledge. Keep the English
  editions (`docs/guide-en.md`, `Fotoalbum-Help.html`) in sync.
- **Bilingual GUI**: separate Android-style UTF-8 JSON dictionaries live in
  `fotoalbum/ui/locales/de.json` and `fotoalbum/ui/locales/en.json`. Both files
  must keep identical keys and format placeholders (`tests/test_i18n.py`).

## Project structure and module map

| Path | Responsibility |
| --- | --- |
| `main.py` | Composition root and CLI entry point (`--version`, `--lang`) |
| `fotoalbum/__init__.py` | Package metadata and canonical `__version__` string |
| `fotoalbum/domain/` | Pure Python models (`PictureItem`, `Album`, `DateRange`, `AlbumExportResult`, `FullBackupResult`, `RestoreBackupResult`, `face_models.py`, `metadata_models.py`), error hierarchy, `Protocol` ports, `concurrency.py` (80% CPU budget), `slideshow_models.py`, `slideshow_motion.py`, `cloud_files.py`, `capture_date.py`, `folder_albums.py`, `album_protocols.py`, `image_decoding.py`, `reference_check.py`, `timeline.py` |
| `fotoalbum/application/` | Use-case orchestration (`PictureLibraryService`, `AlbumService`, `album_export.py`, `face_service.py`, `metadata_service.py`, `image_decoding.py`, `date_details.py`, `folder_album_service.py`), frozen-safe path/desktop helpers (`runtime_paths.py`), and default paths/config normalization (`config.py`) |
| `fotoalbum/infrastructure/` | SQLite adapters (`sqlite_schema.py`, `sqlite_backup.py`, `sqlite_catalog.py`, `sqlite_albums.py`, `sqlite_faces.py`, `sqlite_metadata.py`, `sqlite_settings.py`, `thumbnail_cache.py`), `database_files.py`, `error_logging.py`, local OpenCV YuNet detector (`face_detector.py`), multi-part `.tar` backup/restore (`backup_paths.py`, `full_backup.py`, `full_restore.py`, `restore_catalog.py`), `storage_location.py`, `filesystem_scanner.py`, `exif_header.py`, `exif_reader.py`, `heif_support.py`, `catalog_upgrades.py`, `concurrency.py` |
| `fotoalbum/ui/` | Qt 6 (`PySide6`) widgets, models, delegates, coordinators: main window (`main_window.py`, `main_window_layout.py`, `controller.py`, `view_state.py`), Viewer (`viewer_bar.py`, `viewer_deletion.py`, `date_filter_bar.py`, `preview_panel.py`, `preview_toolbar.py`, `gallery_model.py`, `gallery_delegate.py`, `gallery_view_factory.py`, `timeline_painter.py`, `timeline_scrollbar.py`), full-size view (`single_picture_view.py`, `single_picture_layout.py`), Albums (`album_viewer_tab.py`, `album_viewer_layout.py`, `album_coordinator.py`, `album_add_dialog.py`, `album_list_helpers.py`, `folder_album_dialog.py`), Settings (`settings_tab.py`, `folder_bar.py`, `database_folder_bar.py`), change detection (`reference_checker.py`, `reference_check_dialog.py`), export (`album_export_dialog.py`, `album_export_controller.py`), subfolder album creation (`subfolder_album_controller.py`), `favorites_controller.py`, `metadata_controller.py`, `picture_info_panel.py`, `picture_details.py`, `window_lifecycle.py`, Slideshow (`slideshow_canvas.py`, `slideshow_tab_layout.py`, `slideshow_tab.py`, `slideshow_helpers.py`, `slideshow_stage.py`, `slideshow_fullscreen.py`, `screen_awake.py`, `slideshow_controller.py`), People face detection (`people_tab_layout.py`, `people_tab.py`, `people_album_save.py`, `people_controller.py`), backup/restore (`backup_panel.py`, `backup_install.py`, `backup_controller.py`), `danger_zone_panel.py`, async loaders (`thumbnail_loader.py`, `full_image_loader.py`), workers (`worker.py`), `storage_switch.py`, `storage_recovery.py`, `help_dialog.py`, `i18n.py`, `styles.py`, and `locales/{de,en}.json` |
| `scripts/build_standalone_help.py` | Builds the single-file offline guides `Fotoalbum-Hilfe.html` (DE) and `Fotoalbum-Help.html` (EN) with Base64-embedded screenshots |
| `scripts/generate_app_icon.py` | Generates `assets/fotoalbum.png` and multi-size `assets/fotoalbum.ico` via Pillow |
| `assets/demo_pictures/` | 10 AI-generated demo JPEGs (2019–2025 EXIF dates, fictional people, 1 portrait) and `manifest.json` for testing and user-guide screenshots (excluded from the Windows EXE) |
| `scripts/prepare_demo_pictures.py` | Resizes source demo images, writes EXIF capture dates, and regenerates `assets/demo_pictures/manifest.json` |
| `scripts/build_exe.py` | Validates inputs, generates Windows `VSVersionInfo`, and runs PyInstaller (`--onedir` / `--onefile`) |
| `packaging/` | PyInstaller spec (`fotoalbum.spec`) and Inno Setup 6 installer script (`fotoalbum.iss`) |
| `docs/` | MkDocs documentation source, `docs/hooks/generate_gui_screenshots.py`, and generated screenshots under `docs/images/` |
| `tests/` | `unittest`/`pytest` suite covering domain logic, SQLite, albums, reference drift, concurrency, i18n parity, offscreen Qt widgets, standalone help, and AST architecture rules |

## Architecture and coding standards

### Layer dependency rules

One-way dependencies are enforced automatically by AST checks in
`tests/test_architecture.py`:

| Layer | May import | Must NOT import |
| --- | --- | --- |
| `fotoalbum.domain` | Python stdlib only | `PySide6`, `application`, `infrastructure`, `ui` |
| `fotoalbum.application` | stdlib, `domain` | `PySide6`, `infrastructure`, `ui` |
| `fotoalbum.infrastructure` | stdlib, `PIL`, `pillow_heif`, `cv2`, `numpy`, `domain` | `PySide6`, `ui` |
| `fotoalbum.ui` | stdlib, `PySide6`, `domain`, `application` | `infrastructure` |
| `main.py` | All layers | — |

### Small-module rule

Every production `.py` module under `fotoalbum/` and `main.py` must stay
**<= 300 lines** (`MAX_PRODUCTION_MODULE_LINES = 300` in
`tests/test_architecture.py`). When a module approaches this limit, split
cohesive layout builders, dialog helpers, or coordinators into a sibling
module.

### Typing, linting, and docstrings

Configuration lives in `pyproject.toml`:

- **Ruff**: `line-length = 88`, `target-version = "py312"`, rules
  `E, F, I, UP, B, SIM, D` with Google-style docstrings (`D` ignored in
  `tests/*`).
- **Mypy**: `python_version = "3.14"`, `strict = true`,
  `warn_unreachable = true`, checking `main.py` and `fotoalbum/`.

## Database and storage

Fotoalbum stores local state inside a user-configurable database directory
(`data/` by default) using two SQLite WAL databases and one JSON bootstrap
pointer:

- `data/database_location.json` — active database folder pointer.
- `<data_dir>/catalog.sqlite3` — `source_folders`, `pictures`, `albums`,
  `album_pictures`, `app_settings`, `picture_face_scans`, `picture_faces`
  (box sizes & confidence only — never identity embeddings), and
  `picture_metadata` (non-destructive display rotations & notes).
- `<data_dir>/thumbnails.sqlite3` — packed `480×360` JPEG preview BLOB cache.

See the dedicated [Database reference](database.md) for the ER diagram, exact
SQL DDL, PRAGMA settings, incremental sync semantics, live folder switching,
and backup/migration guidance.

## Concurrency, CPU budget, and shutdown

### 80% maximum CPU budget

All background worker pools share a single policy in
`fotoalbum.domain.concurrency`:

- `MAX_BACKGROUND_CPU_PERCENT = 80`
- `compute_background_worker_count(cpu_count=None)` returns
  `max(1, (total * 80) // 100)`, reserving **at least 20%** of logical CPU
  cores for the operating system (minimum 1 worker).

### Worker pools

| Component | Pool type | Sizing / behavior |
| --- | --- | --- |
| `exif_reader.resolve_dates_in_parallel()` | `ThreadPoolExecutor` | `detect_worker_count(max_workers)` (64 KB header reads, complete metadata only if needed) |
| `SqliteThumbnailCache.prewarm_thumbnails()` | `ThreadPoolExecutor` | `detect_worker_count(max_workers)` (GIL-releasing Pillow JPEG encode) |
| `FaceLibraryService.scan_pictures()` | `ThreadPoolExecutor` | `compute_background_worker_count()`; continuous sliding-window scheduling (`FIRST_COMPLETED`, `max_in_flight = max(workers * 4, 64)`), `cv2.setNumThreads(1)` per OpenCV worker, JPEG `draft` + shrink-before-rotate `480px` decode, cached `480×360` thumbnails first, committing 64-photo WAL batches |
| `AsyncThumbnailLoader` | `QThreadPool` | `compute_background_worker_count()`; LIFO visible queue (cap 96) + throttled idle background pre-warm (`max(1, min(4, workers // 4))`, pausable via `set_background_paused()`) |
| `AsyncOriginalLoader` | `QThreadPool` | `min(2, compute_background_worker_count())` for full-resolution viewing & neighbor prefetch |
| `TaskWorker` (`worker.py`) | `QThread` | Runs library sync, album export, subfolder album creation, local face detection, and `.tar` backup/restore off the UI thread with cooperative cancel and throttled progress (~100 emissions) |
| `SimpleWorker` (`reference_checker.py`) | `QThread` | Runs non-blocking disk-vs-catalog reference drift checks with generation-based cancellation |

### Clean shutdown sequence

`MainWindow.closeEvent()` (`shutdown_main_window` in `window_lifecycle.py`) hides
the window first, so waiting for workers is not visible to the user:

1. `self.hide()` immediately so the window disappears without lag.
2. Cancel and wait (up to 2 s) for any active library sync, album export,
   subfolder album creation (`AlbumCoordinator.shutdown()`), `.tar`
   backup/restore (`BackupRestoreController.shutdown()`), and local face scan
   (`PeopleController.shutdown()`). A cancelled restore may take up to 30 s to
   remove the photos it already extracted.
3. Cancel and wait (up to 1 s) for `ReferenceCheckCoordinator`.
4. Shut down the original-image loaders of `album_tab`, `people_tab`,
   `slideshow_tab`, and `preview_panel`.
5. `AsyncThumbnailLoader.shutdown(2000)`: clears queued tasks, calls
   `SqliteThumbnailCache.request_stop()` (setting `_stop_event` so active
   encodes/writes abort immediately), waits up to 2 s, and closes all
   thread-local SQLite connections.
6. Accept the close event.

Background thumbnail pre-warming is also paused via
`set_background_paused(True)` around folder picker dialogs and active syncs
so Windows stays responsive.

## Localization (i18n) workflow

1. Add every new key to **both** `fotoalbum/ui/locales/de.json` and
   `fotoalbum/ui/locales/en.json` with identical `{placeholder}` names.
2. Keep German text warm, concise, and jargon-free for elderly users.
3. Read strings via `translator.t("section.key", param=value)` and refresh
   them inside each widget's `retranslate_ui(translator)` method so live
   language switching works without restarting.
4. Run `pytest tests/test_i18n.py` to confirm key parity, placeholder parity,
   and non-empty entries.

## Environment setup

On Windows, always invoke the virtual environment interpreter explicitly
(`.\.venv\Scripts\python.exe`), not bare `python`:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install --retries 0 -r requirements-dev.txt -r requirements-docs.txt
```

Note: `C:\ProgramData\pip\pip.ini` configures an unreachable extra index URL
(`pypi.ngc.nvidia.com`). Fotoalbum uses **no** NVIDIA packages; `--retries 0`
avoids retry stalls when installing from PyPI.

## Testing and read-only dataset

### Read-only test picture dataset

```text
E:\RENATE_BILDER
```

Contains ~18,445 `.jpg`/`.JPG` files plus non-picture `.lnk`/`.pdf` entries.
Never modify, move, rename, or delete files inside `E:\RENATE_BILDER`. Local
SQLite catalogs and cached thumbnails live under `K:\Fotoalbum\data/`
(gitignored).

### Test suite conventions

- Tests live in `tests/test_*.py` and run cleanly under both `unittest` and
  `pytest`.
- Every test uses isolated `tempfile.TemporaryDirectory()` directories and
  explicit `data_dir` overrides so the real `data/` folder and
  `database_location.json` are never touched.
- GUI tests set `QT_QPA_PLATFORM=offscreen`. Under `offscreen`,
  `HtmlHelpDialog` automatically uses `QTextBrowser` instead of
  `QWebEngineView` (`fotoalbum/ui/help_dialog.py`).
- Key guardrails:
  - `tests/test_architecture.py` — 4-layer AST imports & `<= 300` line limit.
  - `tests/test_i18n.py` — `de.json` / `en.json` key & placeholder parity.
  - `tests/test_sqlite_catalog.py`, `tests/test_albums.py`,
    `tests/test_thumbnail_cache.py`, `tests/test_storage_location.py` — SQLite
    schemas, cascade deletes, CPU cap, BLOB cache, and storage switching.
  - `tests/test_gallery_model.py` — grid model, loaders, and continued background
    pre-warming.
  - `tests/test_people_faces.py` — YuNet ONNX loading, SQLite face filtering,
    cascade delete, incremental cache/cancel, and People tab live sliders.
  - `tests/test_rotation.py`, `tests/test_picture_info.py` — rotation, picture
    details, note auto-save, and isolation between databases.
  - `tests/test_full_backup_restore.py`, `tests/test_restore_safety.py` —
    multi-part backup, restore, cancellation, cleanup, and subfolder setting.
  - `tests/test_database_replacement.py` — failed resets and restores keep the
    previous databases and previews usable.
  - `tests/test_exif_reader.py`, `tests/test_capture_date.py` — date notations,
    order of sources, all file formats, and the one-time re-check.
  - `tests/test_heif.py` — HEIC display, capture dates, damaged files, and the
    one-time refresh of known pictures.
  - `tests/test_folder_albums.py` — folder and month rules, preview, clean-up with
    backup, album search, alphabetical order, and visible check marks in every
    installed Qt style.
  - `tests/test_album_picker_marks.py` — saved, new, and removed pictures in the
    album picker.
  - `tests/test_reference_check.py`, `tests/test_danger_zone_reset.py`,
    `tests/test_sqlite_backup.py` — change detection, reset, startup backups.
  - `tests/test_favorites.py`, `tests/test_slideshow.py`,
    `tests/test_slideshow_options.py` — Favorites album, Slideshow playback,
    movement, date overlay, full screen, and remembered options.
  - `tests/test_demo_pictures.py` — EXIF dates, orientation, and detected faces of
    the AI demo pictures, which are not part of the Windows EXE.
  - `tests/test_standalone_help.py` — validates both generated
    `Fotoalbum-Hilfe.html` (DE) and `Fotoalbum-Help.html` (EN) guides and
    language-aware Help dialog switching.

## Quality checks and build commands

```powershell
.\.venv\Scripts\python.exe -m compileall -q main.py fotoalbum tests docs/hooks scripts
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m mypy
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m mkdocs build --strict
```

## Documentation screenshots and standalone HTML help

### Automatic MkDocs screenshots

`docs/hooks/generate_gui_screenshots.py` runs during `on_pre_build` on every
`mkdocs build`. It copies the AI demo pictures into a temporary directory, indexes
them into temporary SQLite databases, runs the real local face detection, and
captures fourteen screenshots (seven German, seven English):

- `docs/images/gui-main-de.png` / `gui-main-en.png` — Viewer overview (EN with
  active date filter)
- `docs/images/gui-viewer-de.png` / `gui-viewer-en.png` — full-resolution single-picture view
- `docs/images/gui-albums-de.png` / `gui-albums-en.png` — Albums tab
- `docs/images/gui-people-de.png` / `gui-people-en.png` — People tab with live face-detection sliders
- `docs/images/gui-slideshow-de.png` / `gui-slideshow-en.png` — Slideshow tab
- `docs/images/gui-fullscreen-de.png` / `gui-fullscreen-en.png` — full-screen slideshow with date
- `docs/images/gui-settings-de.png` / `gui-settings-en.png` — Settings tab (`1360×760`)

### Standalone offline HTML help (DE & EN)

After rebuilding MkDocs (so `docs/images/*.png` are up to date), regenerate
both single-file offline user guides (`Fotoalbum-Hilfe.html` and
`Fotoalbum-Help.html`):

```powershell
.\.venv\Scripts\python.exe scripts/build_standalone_help.py
```

Both files embed screenshots as Base64 data URIs with zero external network
dependencies and are displayed automatically inside Fotoalbum's Help viewer
(`HtmlHelpDialog`) matching the active GUI language.

## Release checklist

1. Update `__version__` in `fotoalbum/__init__.py`, `version` in
   `pyproject.toml`, and `#define AppVersion` in `packaging/fotoalbum.iss`.
2. Add the new version section and validation summary to `CHANGELOG.md`.
3. Run `.\.venv\Scripts\python.exe -m mkdocs build --strict` so all fourteen
   screenshots reflect the new version title and all links validate.
4. Run `.\.venv\Scripts\python.exe scripts/build_standalone_help.py` so both
   `Fotoalbum-Hilfe.html` and `Fotoalbum-Help.html` embed the fresh screenshots.
5. Run all quality checks (`compileall`, `ruff check`, `ruff format --check`,
   `mypy`, `unittest`, `pytest`, and `main.py --version`).
6. Commit all changes, test a fresh `git clone` (`main.py --version` and
   `pytest`) to catch files hidden by `.gitignore`, create an annotated bare
   semver tag (`git tag -a X.Y.Z -m "Release X.Y.Z"`), and push `main` and the
   tag. Every commit names Gemini and Claude as co-authors (`Co-Authored-By`).
7. Windows EXEs are optional for each release. If they are wanted, build them from a
   clean clone of the tag (see [Packaging](packaging.md)), test both variants, and
   publish them with `SHA256SUMS.txt` as a GitHub release. Update the version in the
   **Download for Windows** section of `README.md`.
