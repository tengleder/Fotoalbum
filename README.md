# Fotoalbum

Desktop **Python 3.12+ / Qt 6 (`PySide6`)** application for browsing and
organizing large picture collections (engineered for **up to 45,000 images**).
Built with strict layered separation of concerns, small single-responsibility
modules (`<= 300` lines), SQLite WAL indexing, packed BLOB thumbnails, an 80%
CPU background-worker budget, bilingual Android-style JSON localization, and
offline user help designed for elderly users with no IT knowledge.

Original photo folders are strictly **read-only by default** — Fotoalbum
never edits, copies, renames, moves, or deletes your image files unless you
explicitly opt into deletion in **Settings**.

## Screenshots

| Viewer (`Bildbetrachter`, blue) | Albums (`Alben`, warm amber) |
| --- | --- |
| ![Fotoalbum Viewer tab in German](docs/images/gui-main-de.png) | ![Fotoalbum Albums tab in German](docs/images/gui-albums-de.png) |

| Viewer with active date filter (English) |
| --- |
| ![Fotoalbum main window in English](docs/images/gui-main-en.png) |

## Features

### Pure Viewing (`Viewer` / `Bildbetrachter` tab — blue)

- Switch smoothly between **All pictures** (`Alle Bilder`) and any existing
  album, with a one-click **`Show all pictures`** (`Alle Bilder anzeigen`)
  reset button.
- Sizable **4:3 preview grid** (up to **640 px** wide tiles, step `40 px`,
  backed by `480×360` SQLite preview BLOBs) displaying filename and capture
  date underneath each image, sorted **latest-first** (`taken_at DESC`).
- Sharp, HiDPI **original-picture viewer** (`SinglePictureView`) with async
  decoding, adjacent-photo prefetching, **`← Back to overview`** button,
  **`← Previous` / `Next →`** navigation, and **`Left` / `Right` / `Esc`**
  keyboard shortcuts.
- Interactive vertical **Year & Month timeline rail** starting with the newest
  images and highlighting the current position with a **thick red horizontal
  line and date label**.
- Inclusive **start/end date filter** querying SQLite directly (or scoped to
  the viewed album) and displaying the **selected picture count**
  (`Selected: X of Y pictures`).
- **Optional permanent picture deletion** (disabled by default in Settings):
  reveals a dedicated deletion row with red-cross multi-select, **`Delete
  selected`**, **`Cancel`** (`Abbrechen`) to clear marks immediately, single-view
  delete button + **`Del`** shortcut, and an explicit **no-undo** confirmation
  dialog (`default=No`) that removes files from disk, catalog rows, album links,
  and cached thumbnails.

### Dedicated Album Editor (`Albums` / `Alben` tab — warm amber)

- Create named albums storing **references only** (zero file duplication or
  modifications to original photos).
- One-click **Albums from subfolders** (`Alben aus Unterordnern`) generation
  based on each picture's immediate subfolder name.
- **80%-size Add pictures dialog** reusing the exact same date filter,
  timeline, and preview navigation as the **Viewer**, with staged **`Cancel`**
  (left, discards edits) and **`Apply`** (right, commits diff) buttons.
- **Batch removal** with bold **red cross (`✕`) and red 5 px frame** markers,
  **`Del` / `Entf`** keyboard shortcut, and single-step **Undo**
  (`Rückgängig`).
- Rename and cascade-safe delete (removes album references only, never image
  files).
- **Export album** (`Album exportieren...`): prompts for a target folder
  (defaulting the new subfolder name to the sanitized album name) and copies
  all album photos in the background with progress and cooperative
  cancellation, skipping OneDrive cloud-only placeholders and preserving
  original files untouched.

### Settings, Safety & Accessibility (`Settings` / `Einstellungen` tab — slate)

- Multi-folder selection (**Add folder...**, one-click **Windows Pictures
  folder**, **Remove folder**, subfolder toggle) with automatic one-time
  seeding of the OS default Pictures folder (`FOLDERID_Pictures` on Windows)
  and live scan/indexing progress bars.
- Configurable **Database folder** persisted in `data/database_location.json`
  with **live backend switching**, automatic **startup backups** of
  `catalog.sqlite3` (pictures, albums, and settings) in `<data_dir>/backups/`
  keeping the latest **10** copies, and a reset-to-default button.
- Automatic background **reference drift check** comparing folders and files
  against the catalog; prompts to update and displays a clear warning dialog
  and persistent amber banner if rejected.
- Live **German (`de`, default)** / **English (`en`)** language switching,
  accessible **font size (10–16 pt)**, and the opt-in **Allow deleting
  pictures in Viewer** safety checkbox persisted across restarts.
- Readable bottom **status line and progress bar** (with **`Cancel` /
  `Abbrechen`** button during sync), version number in the window title
  (`Fotoalbum 2.5.0`), top-right **About**, **Help**, and **Quit** buttons,
  spacious `AboutDialog` with clickable license and GitHub links, embedded
  offline HTML help viewer (`QWebEngineView` with `QTextBrowser` offscreen
  fallback), and fast non-blocking cooperative exit.
- Automatic **OneDrive / cloud-only placeholder protection**: skips cloud-only
  Files On-Demand files and unhydrated cloud directories without opening or
  downloading them.

### Performance & Architecture

- Incremental **SQLite WAL catalog** (`catalog.sqlite3`) with fast **64 KB JPEG
  APP1 EXIF** capture-date parsing and relational album tables (`albums`,
  `album_pictures` with `ON DELETE CASCADE`).
- Packed **SQLite WAL BLOB thumbnail cache** (`thumbnails.sqlite3`, zero loose
  NTFS files, in-memory `BytesIO` encoding, shrink-before-rotate, EXIF
  orientation transpose) plus LIFO high-priority `QThreadPool` decoding off the
  UI thread and a 1,000-item in-memory `QPixmap` LRU cache.
- All background worker pools are capped at **at most 80% of available logical
  CPU cores**, reserving **at least 20%** for the operating system.
- Strict one-way 4-layer architecture (`domain` ← `application` &
  `infrastructure` ← `ui` ← `main.py`) with `<= 300` lines per production
  module, enforced by AST tests.

## Documentation

| Document | Language | Description |
| --- | --- | --- |
| [Development guide](docs/development.md) | English | Project layout, architecture rules, CPU budget, i18n workflow, testing, and release checklist |
| [Database reference](docs/database.md) | English | ER diagram, exact SQLite DDL (`catalog.sqlite3`, `thumbnails.sqlite3`), `database_location.json`, PRAGMAs, sync, switching, and backups |
| [Architecture](docs/architecture.md) | English | 45,000-image design decisions, multi-core processing, and Step 2 album architecture |
| [API reference](docs/api.md) | English | Auto-generated Python API reference (`mkdocstrings`) |
| [Benutzerhilfe (User guide)](docs/guide.md) | German | Simple, polite German step-by-step guide for elderly users |
| [Fotoalbum-Hilfe.html](Fotoalbum-Hilfe.html) | German | Standalone offline single-file HTML guide (embedded screenshots, A−/Normal/A+, print CSS) |
| [Changelog](CHANGELOG.md) | English | Release history and validation summaries |

## Language policy

- **Technical documentation** (code comments, docstrings, `README.md`,
  `CHANGELOG.md`, and developer docs under `docs/`): strictly **English**.
- **User interface & end-user help** (`docs/guide.md`, `Fotoalbum-Hilfe.html`,
  and in-app Help dialog): **simple, polite German** by default.
- **Bilingual GUI**: separate Android-style UTF-8 JSON dictionaries
  (`fotoalbum/ui/locales/de.json` and `en.json`). Switch languages live under
  **Settings (`Einstellungen`) → Display and language** or via `--lang en|de`.
  Top-right buttons provide **About**, **Help**, and **Quit**.

## Installation & Quick start

Requires **Python 3.12+** (tested on Python 3.14 on Windows).

```powershell
# Create a virtual environment
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip

# Runtime only
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# Or full development + documentation environment
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt -r requirements-docs.txt
```

Run Fotoalbum:

```powershell
.\.venv\Scripts\python.exe main.py
.\.venv\Scripts\python.exe main.py --lang en
.\.venv\Scripts\python.exe main.py --version
```

## Quality checks, tests & local docs

```powershell
.\.venv\Scripts\python.exe -m compileall -q main.py fotoalbum tests docs/hooks scripts
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m mypy
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m pytest

# Build static documentation (regenerates docs/images/*.png automatically)
.\.venv\Scripts\python.exe -m mkdocs build --strict

# Preview docs locally in your browser
.\.venv\Scripts\python.exe -m mkdocs serve

# Regenerate the standalone offline German HTML help
.\.venv\Scripts\python.exe scripts/build_standalone_help.py
```

Automated tests always run against isolated temporary directories and synthetic
images — real photo archives are never modified.

## License & Author

Released under the [GNU General Public License v3.0](LICENSE)
(`GPL-3.0-or-later`) — free, open-source software with strong copyleft.

Copyright © 2026 Thomas Engleder (<https://github.com/tengleder/Fotoalbum>)
