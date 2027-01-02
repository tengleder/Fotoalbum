# Fotoalbum

Fotoalbum is a Python / Qt 6 (`PySide6`) desktop application for browsing and
organizing large picture collections (designed for **up to 45,000 images**).
It offers multi-folder scanning, a configurable database folder,
background reference-drift checking, incremental SQLite WAL indexing,
multi-core EXIF parsing and thumbnail generation, a sizable 4:3 preview grid,
a Year/Month timeline scrollbar, and inclusive start/end date filtering.
It also provides reference-only albums, one-click album assignment, an Albums
viewer with batch removal and Undo, subfolder-based album creation with monthly
albums and clean-up, album
export to a chosen folder, 3.5 GB multi-part `.tar` full backup & restore
(excluding the thumbnail cache), a double-confirmed Danger Zone database reset,
and an embedded offline HTML user guide (German and English, switching
automatically with the active GUI language). It also includes a dedicated
**People (`Personen`)** tab for 100% local, offline face detection using
OpenCV YuNet with an **Album** filter, instant live sliders (min. face size,
max faces, and Loose/Normal/Strict), and **Save to album...**. One-click
**Favorites** (`♥` button or key `F`) automatically populate the
**`Meine Favoriten`** bookmark album, **non-destructive rotation**
(`Rotate 90°` / `R` / `Shift+R`) persists orientation in `catalog.sqlite3`
without modifying original files, the **Info & Note** panel (`I`) shows picture
details and stores a personal note per picture, and the royal-purple **Slideshow
(`Diashow`)** tab plays any album with smooth crossfade transitions,
Play/Pause/Prev/Next controls, speed presets, optional slow movement, a date
overlay, full screen, and prepared music selection.

## 100% private — your photos stay yours

- **No registration, no account:** Launch and use immediately — no sign-up,
  login, or subscription required.
- **No cloud, fully offline:** All photos, catalogs, albums, and thumbnails
  stay strictly on your own computer. Nothing is uploaded, tracked, or sent to
  any server.
- **Full data control:** You choose where your photos and SQLite databases
  live. Original folders are read-only by default, and everything can be backed
  up in open, standard `.tar` and SQLite formats at any time.
- **Free & open source:** No ads, no telemetry, no vendor lock-in
  (GNU GPL v3.0).

## Language policy

- **Technical documentation** (comments, Google-style docstrings, `README.md`,
  `CHANGELOG.md`, `docs/index.md`, `docs/architecture.md`, `docs/database.md`,
  `docs/development.md`, `docs/packaging.md`, `docs/api.md`) is written strictly
  in **English**.
- **User interface and user help** (`docs/guide.md`, `Fotoalbum-Hilfe.html`,
  and the in-app Help dialog) default to **simple, warm German** for elderly
  users with no IT knowledge. Matching English editions are `docs/guide-en.md`
  and `Fotoalbum-Help.html`.
- **Bilingual GUI** supports **German (`de`, default)** and **English (`en`)**
  via separate Android-style UTF-8 JSON dictionaries under
  `fotoalbum/ui/locales/` with instant live switching.

## Documentation

- [Benutzerhilfe (Deutsch)](guide.md) — simple German step-by-step help.
- [User guide (English)](guide-en.md) — plain-English step-by-step help.
- [Architecture](architecture.md) — 45,000-image design decisions, multi-core
  processing, layered architecture, and album design.
- [Database](database.md) — SQLite WAL schemas, ER diagram, thumbnail BLOB
  cache, PRAGMA settings, live storage switching, and backup notes.
- [Development](development.md) — module map, coding rules, CPU budget, i18n
  workflow, tests, screenshot/help builds, and release checklist.
- [Packaging (Windows EXE)](packaging.md) — PyInstaller `--onedir`/`--onefile`
  builds, frozen path handling, icon generation, and Inno Setup installer.
- [API reference](api.md) — generated Python API documentation.

## Quick commands

```powershell
.\.venv\Scripts\python.exe main.py
.\.venv\Scripts\python.exe main.py --lang en
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m mypy
.\.venv\Scripts\python.exe -m mkdocs build --strict
```
