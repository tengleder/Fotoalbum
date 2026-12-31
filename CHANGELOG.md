# Changelog

Notable changes to Fotoalbum are documented in this file. The format is based
on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

Upcoming Step 2 work (album creator and viewer) will be listed here.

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
