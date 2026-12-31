# Changelog

Notable changes to Fotoalbum are documented in this file. The format is based
on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

Upcoming Step 2 work (album creator and viewer) will be listed here.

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
