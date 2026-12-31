# Changelog

Notable changes to Fotoalbum are documented in this file. The format is based
on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

Upcoming Step 2 work (album creator and viewer) will be listed here.

## [0.1.0] - 2026-12-31

### Added

- Initialized Git repository on `main`, `.gitignore` (ignoring `.venv/`,
  `data/`, `site/`, and caches), Python 3.14 `.venv`, split requirements files
  (`requirements.txt`, `requirements-dev.txt`, `requirements-docs.txt`), and
  `pyproject.toml` configuring Ruff, Mypy (`strict = true`), and Pytest.
- Built layered, modular `fotoalbum/` package (every production module
  `<= 200` lines, enforced via AST tests):
  - `fotoalbum.domain`: `AppConfig`, `DateRange`, `DateSource`, `PictureItem`,
    `OrganizationSummary`, `ScanPhase`, `ScanStatus`, domain errors,
    `TimelineTick` / `build_timeline_ticks()` / `date_at_fraction()`, and
    protocol ports (`PictureScanner`, `PictureCatalog`, `ThumbnailProvider`,
    `SettingsStore`).
  - `fotoalbum.application`: `DEFAULT_TEST_DATA_DIR`, `DEFAULT_DATA_DIR`,
    `DEFAULT_CONFIG`, `build_config()`, and `PictureLibraryService` with
    `total_catalog_count` reporting.
  - `fotoalbum.infrastructure`: CPU-core auto-detection (`concurrency.py`),
    fast parallel 64 KB JPEG APP1 EXIF date reader (`exif_reader.py`),
    `os.scandir` multi-folder scanner (`filesystem_scanner.py`), SQLite WAL
    catalog sorted latest-first with Step-2-ready `albums` / `album_pictures`
    tables (`sqlite_schema.py`, `sqlite_catalog.py`), UI settings persistence
    (`sqlite_settings.py`), and sharded atomic `320×240` disk thumbnail cache
    with multi-core pre-warming (`thumbnail_cache.py`).
  - `fotoalbum.ui`: tabbed **Pictures** (`Bilder`) and **Settings**
    (`Einstellungen`) layout, folder selector, live **10–16 pt font-size**
    selector (persisted in SQLite), **Full window** (`Vollbild`) sharp preview
    toggle (`full_image_loader.py`), sizable 4:3 card delegate & virtualized
    `QListView` (`gallery_model.py`, `gallery_delegate.py`,
    `gallery_view_factory.py`), multi-core `AsyncThumbnailLoader`,
    interactive latest-first Year/Month timeline rail with a **fat red marker
    line and current-date pill** (`timeline_painter.py`,
    `timeline_scrollbar.py`), inclusive date-range filter with **selected image
    count** (`date_filter_bar.py`), Step-2 `picture_clicked` signal, plain-language
    Help dialog, and Android-style bilingual dictionaries (`de.json`, `en.json`).
  - `main.py`: composition root and CLI entry point supporting `--version` and
    `--lang {de,en}`.
- Added focused automated test suite covering domain models, timeline math,
  EXIF reading, multi-folder scanning, SQLite latest-first catalog & settings
  persistence, thumbnail cache, gallery model/delegate, multi-core loader,
  controller, worker throttling, view state, main window tabs/controls, i18n
  parity, and 4-layer AST + 200-line module-size boundaries.
- Added MkDocs + `mkdocstrings` documentation (English technical docs; simple
  German user help in `docs/guide.md` for elderly users) and an automated
  pre-build hook capturing live German, Settings, and English screenshots.

### Validation

- `ruff check .` and `ruff format --check .` pass with 0 errors.
- `mypy` (`strict = true`) passes with 0 issues across 39 source files.
- All 42 tests pass under both `unittest` and `pytest`.
- `mkdocs build --strict` completes cleanly.
