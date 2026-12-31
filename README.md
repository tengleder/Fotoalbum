# Fotoalbum

Desktop Qt 6 (`PySide6`) application for browsing and organizing large picture
collections (engineered for **up to 45,000 images**). Built with strict layered
separation of concerns, small single-responsibility modules (`<= 300` lines),
multi-core EXIF & thumbnail processing, SQLite WAL indexing, persistent disk
thumbnails, bilingual Android-style JSON localization, and MkDocs docs.

## Step 1 features implemented

- Tabbed layout with **Pictures** (`Bilder`) and **Settings** (`Einstellungen`)
  tabs: compact **Picture folders** card, configurable **Database folder**
  (`data/database_location.json` bootstrap with live switching), persisted
  **language**, and **font size (10–16 pt)**.
- Automatic background **reference drift check** comparing folders and files
  against the existing SQLite database; prompts to update and warns clearly if
  rejected that original images might not be available.
- Multi-folder selection (**Add folder...**, **Remove folder**, subfolder toggle).
- Incremental **SQLite WAL catalog** (`data/catalog.sqlite3`, gitignored) sorted
  **latest-first** (`taken_at DESC`) with `app_settings` and Step 2 album
  tables (`albums`, `album_pictures`).
- Fast **64 KB JPEG APP1 EXIF capture-date reader** with parallel multi-core
  indexing capped at **80% of available CPU cores** (reserving at least **20%**
  for the system).
- Packed **SQLite WAL BLOB thumbnail cache** (`data/thumbnails.sqlite3`,
  zero loose NTFS files, `BytesIO` encoding, shrink-before-rotate, EXIF
  orientation transpose) plus multi-core LIFO `QThreadPool` loader decoding
  `QImage.fromData()` off the UI thread.
- Sizable **4:3 preview grid** plus **Full window** (`Vollbild`) sharp preview
  toggle (`QListView` + `QAbstractListModel` + `QStyledItemDelegate`) with
  filename and capture date underneath each image.
- Interactive vertical **Year & Month timeline rail** starting with the newest
  images and featuring a **fat red horizontal marker line with current date**.
- Inclusive **start/end date filter** querying SQLite instantly and showing the
  **selected picture count** (`Selected: X of Y pictures`).
- **Step 2 reference-only albums**: create named albums (auto-set as active
  default), click pictures in the **Pictures** tab to add/remove references
  with green `✓` badges, view/add/remove/rename/delete albums in the **Albums**
  (`Alben`) tab, and auto-generate **Albums from subfolders** (`Alben aus
  Unterordnern`) in one click.

## Language policy

- **Technical documentation**: strictly **English**.
- **User interface & help** ([docs/guide.md](docs/guide.md) and in-app Help):
  **simple, polite German** for elderly users with no IT knowledge.
- **Bilingual GUI**: separate JSON dictionaries (`fotoalbum/ui/locales/de.json`
  and `en.json`) with live switching in the top-right corner.
- **Standalone offline HTML help**: [Fotoalbum-Hilfe.html](Fotoalbum-Hilfe.html)
  (large high-contrast German guide with embedded screenshots, A−/Normal/A+
  text buttons, and print CSS), regenerated via
  `.\.venv\Scripts\python.exe scripts/build_standalone_help.py`.

## Documentation

- [Development guide](docs/development.md) — English developer guide (project
  structure, coding standards, concurrency, i18n, tests, and releases).
- [Database reference](docs/database.md) — SQLite WAL schemas, ER diagram,
  packed thumbnail BLOB cache, storage switching, and backup/migration notes.
- [Architecture](docs/architecture.md) — 45,000-image design decisions and
  layered architecture.
- [API reference](docs/api.md) — generated Python API documentation.
- [Benutzerhilfe (User guide)](docs/guide.md) &
  [Fotoalbum-Hilfe.html](Fotoalbum-Hilfe.html) — simple German user help.

## Quick start

```powershell
.\.venv\Scripts\python.exe main.py
.\.venv\Scripts\python.exe main.py --lang en
.\.venv\Scripts\python.exe main.py --version
```

## Setup

```powershell
& "C:\Users\englt\AppData\Local\Python\pythoncore-3.14-64\python.exe" -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install --retries 0 -r requirements-dev.txt -r requirements-docs.txt
```

## Quality checks & tests

```powershell
.\.venv\Scripts\python.exe -m compileall -q main.py fotoalbum tests docs/hooks
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m mypy
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m mkdocs build --strict
```

Note: `E:\RENATE_BILDER` is used strictly read-only for local verification and
benchmarks. Automated tests use isolated temporary directories and stubs.

## Changelog

See [CHANGELOG.md](./CHANGELOG.md).
