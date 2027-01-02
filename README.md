# Fotoalbum

**Fotoalbum** is a simple, fast, privacy-friendly desktop app for browsing and
organizing large personal photo collections (**45,000+ photos**). It is
thoughtfully designed for everyday users — including elderly family members
with no IT background.

- **Your originals stay safe:** Photo folders are strictly **read-only by
  default** — Fotoalbum never edits, renames, or moves your photos, copies them
  only when you export, back up, or restore, and deletes them only if you
  explicitly turn on deletion in **Settings**.
- **Clear, color-coded design:** Five calm, easy-to-tell-apart tabs guide you
  through the app — **Viewer** (blue), **Albums** (warm amber), **People**
  (teal), **Slideshow** (purple), and **Settings** (slate) — with live
  **German (default)** and **English** switching and comfortable text sizes
  (**10–16 pt**).
- **Fast browsing across decades:** Scroll smoothly through newest-first
  photos, jump to any year or month with the red timeline bar, filter by date
  range, and open sharp full-resolution photos in a single click.
- **Simple, worry-free albums:** Organize photos into bookmark-style albums
  without duplicating files, create albums from existing subfolders, or export
  any album into its own folder to share or copy to a USB stick.
- **Built-in peace of mind:** Automatically skips OneDrive cloud-only files
  without downloading them, saves automatic startup backups of your catalog,
  albums, and notes (keeping the latest 10 copies), and includes easy offline German and
  English user guides right inside the app.

## Download for Windows

**[Download the latest version](https://github.com/tengleder/Fotoalbum/releases/latest)**
— no Python or installation required:

- **`Fotoalbum-…-Windows-portable.exe`**: a single file, just start it.
- **`Fotoalbum-…-Windows-onedir.zip`**: extract everything into one folder, then
  start `Fotoalbum.exe`. It starts faster; keep all files together.

**Please note:** not every version is published as a Windows download. The latest
download is currently **2.14.1**. Tidying up albums, monthly albums, the folder
preview, and the album search need version 2.15 or later; the dynamic view, date
overlay, and full screen of the slideshow need version 2.16. Both are currently
available only [from source](#run-from-source). The [changelog](CHANGELOG.md) lists
what each version contains.

The files are not digitally signed, so Windows SmartScreen may show a warning at
the first start. You can compare the download with `SHA256SUMS.txt`.

New to Fotoalbum? Read the [German guide](docs/guide.md) or the
[English guide](docs/guide-en.md). Both are also available inside the app.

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

## Screenshots

All photos and people shown here are AI-generated and fictional
([demo pictures](assets/demo_pictures/README.md)).

| Viewer (`Bildbetrachter`, blue) | Albums (`Alben`, warm amber) |
| --- | --- |
| ![Fotoalbum Viewer tab in German](docs/images/gui-main-de.png) | ![Fotoalbum Albums tab in German](docs/images/gui-albums-de.png) |

| Viewer with active date filter (English) | People (`Personen`, teal) |
| --- | --- |
| ![Fotoalbum main window in English](docs/images/gui-main-en.png) | ![Fotoalbum People tab in German](docs/images/gui-people-de.png) |

| Full-size view (`Großansicht`) | Slideshow (`Diashow`, purple) |
| --- | --- |
| ![Fotoalbum full-size view in German](docs/images/gui-viewer-de.png) | ![Fotoalbum Slideshow tab in German](docs/images/gui-slideshow-de.png) |

| Full-screen slideshow with date | Settings (`Einstellungen`, slate) |
| --- | --- |
| ![Slideshow in full screen with the date taken](docs/images/gui-fullscreen-de.png) | ![Fotoalbum Settings tab in German](docs/images/gui-settings-de.png) |

## Features

### Viewing (`Viewer` / `Bildbetrachter` tab — blue)

- Switch smoothly between **All pictures** (`Alle Bilder`) and any existing
  album, with one-click **`Show all pictures`** (`Alle Bilder anzeigen`) and
  **`♥ Favorites`** (`♥ Favoriten`) buttons.
- One-click **Favorites** (`♡ Favorite` / `♥ Favorite` or key **`F`**) in
  full-size view adds a crimson **`♥`** badge to grid tiles and automatically
  manages the **`Meine Favoriten`** album (usable in Viewer, Albums, Export,
  and the People album filter).
- Resizable **4:3 preview grid** (up to **640 px** wide tiles) showing the
  filename and capture date under every photo, sorted **newest-first** with no
  cropped heads or edges.
- Sharp **full-resolution single-photo view** with smooth navigation using
  **`← Back to overview`**, **`← Previous` / `Next →`**, or the **`Left` /
  `Right` / `Esc`** keys, non-destructive **`Rotate 90°`** (**`R`** /
  **`Shift+R`**, persisted in SQLite across all grids, viewers, and Slideshow
  without modifying original files), plus a clear notice with the expected file
  path if a photo has been moved, deleted, or cannot be opened.
- **`Info & Note`** panel (key **`I`**) in the full-size view with picture
  details, album membership, and an automatically saved personal note per
  picture (stored in SQLite, never in the photo file).
- Interactive vertical **Year & Month timeline** along the right edge with a
  **thick red horizontal line and date label** showing exactly where you are.
- Inclusive **start/end date filter** displaying the matching count
  (`Selected: X of Y pictures`).
- **Optional permanent picture deletion** (turned off by default in Settings):
  reveals a dedicated deletion bar with red-cross multi-select, **`Delete
  selected`**, **`Cancel`** (`Abbrechen`) to clear marks immediately, a
  single-photo delete button with **`Del`** shortcut, and an explicit
  **no-undo** confirmation dialog (`No` selected by default).

### Albums (`Albums` / `Alben` tab — warm amber)

- Create named albums that work like **bookmarks** — no photo is duplicated,
  moved, or altered.
- **Albums from subfolders** (`Alben aus Unterordnern`) with a preview: named
  folders become albums, date folders are always combined into one album per month
  (`2014-05`), even for a single photo.
- **Tidy up albums** (`Alben aufräumen`) removes unchanged, unneeded folder albums
  after a preview and a database backup. Preselected albums are listed first with
  the reason; photos, notes, and changed albums are kept.
- All albums are listed **alphabetically**, with a search field.
- Spacious **Add pictures** dialog reusing the same date filter, timeline, and
  preview navigation as the **Viewer**. Pictures already in the album (`In
  album`), newly picked ones (green check), and those that `Will be removed` are
  marked differently, with a live count. **`Cancel`** (left) discards changes,
  **`Apply`** (right) saves your selection.
- **Batch removal** with bold **red cross (`✕`) and frame** markers,
  **`Del` / `Entf`** shortcut, and single-step **Undo** (`Rückgängig`).
- Rename and safe delete (removes album entries only — original photos on disk
  are never deleted).
- **Export album** (`Album exportieren...`): prompts for a target folder
  (defaulting the new subfolder name to the album name) and copies all album
  photos in the background with progress and cancel support, automatic
  duplicate-name protection, OneDrive cloud-only skipping, and an **`Open
  folder`** (`Ordner öffnen`) button when finished.

### People (`People` / `Personen` tab — teal)

- **100% local face detection** powered by **OpenCV YuNet** (MIT-licensed
  ONNX model bundled directly with the app — no cloud, no identity recognition,
  no biometric embeddings stored).
- Click **`Find people`** (`Personen suchen`) to scan your photos
  incrementally in the background with a progress bar and **`Cancel`** button.
- Use the **Album** dropdown (with one-click **`Show all pictures`** reset)
  and live sliders (**Min. face size** default `5%`, **Max faces** default
  `Any`, and **Loose / Normal / Strict** default `Normal`) to filter photos
  instantaneously with zero re-scanning.
- Click **`Save to album...`** (`Als Album speichern...`) to save the
  filtered photos into a normal reference-only album (new or add/replace an
  existing album).

### Slideshow (`Slideshow` / `Diashow` tab — purple)

- Play any album (including **`Meine Favoriten`**) with smooth **650 ms
  crossfade** blending on a dark cinema stage.
- Large **← Previous**, **► Play / Pause**, and **Next →** controls
  (plus **`Space`** and **`Left` / `Right`** arrow keys), **Slow (8 s) /
  Normal (5 s) / Fast (3 s)** speed selector, wrap-around playback, and
  automatic pause when switching tabs.
- **`Dynamic`** (`Dynamisch`): optional slow random zoom and drift of each picture.
- **`Show date`** (`Datum anzeigen`): optional, easy-to-read date taken in the
  bottom left corner; hidden if the date taken is unknown.
- **`Full screen`** (`Vollbild`, **`F11`**): only the picture and its date, without
  menus; **`Esc`** or a double-click returns. The screen stays on while playing.
- **Prepared music queue:** Select local audio files (`.mp3`, `.wav`, `.ogg`,
  `.flac`, `.m4a`, `.aac`) via an injectable `AudioPlaybackBackend` port
  (OneDrive cloud-only files skipped automatically; real audio playback ready
  for a future update).

### Settings, Safety & Accessibility (`Settings` / `Einstellungen` tab — slate)

- Multi-folder setup (**Add folder...**, one-click **Windows Pictures
  folder**, **Remove folder**, subfolder toggle) with automatic one-time
  seeding of your default Windows **Pictures** folder and clear loading
  progress bars.
- Configurable **Database folder** with live switching, a reset-to-default
  button, and automatic **startup backups** of your picture catalog, albums, and
  notes (retaining the latest **10** copies).
- Displays **JPG, PNG, TIFF, WebP, and HEIC** (iPhone) photos. Camera raw files are
  indexed but currently cannot be displayed. Separate `.xmp` sidecar files are not
  read, exported, or backed up.
- Automatic background **change detection** comparing your folders and photos
  against the saved catalog; offers to update and shows a clear warning dialog
  and persistent amber banner if skipped.
- Live **German (`de`, default)** / **English (`en`)** language switching,
  accessible **font size (10–16 pt)**, and the opt-in **Allow deleting
  pictures in Viewer** safety checkbox remembered across restarts.
- Readable bottom **status line and progress bar** with a **`Cancel`** button
  during long-running tasks, version number in the window title, top-right
  **About**, **Help**, and **Close** (`Beenden`) buttons,
  embedded offline HTML help viewer (automatically matching German or English),
  and fast non-blocking exit.
- Automatic **OneDrive / cloud-only protection**: skips cloud-only files and
  folders without opening or downloading them.
- **Full backup & restore (`.tar`)**: back up all indexed photos plus your
  catalog, albums, notes, and rotations (excluding the thumbnail cache) into
  uncompressed `.tar` file(s) automatically split into **3.5 GB FAT32-safe
  parts** — with disk-space checks, progress, cancel, OneDrive cloud-only
  protection, and a safe **Restore backup...** flow that extracts photos into a
  new subfolder, replaces the current catalog, and removes its files again when
  cancelled. Backups contain your photos and personal notes, so keep this in mind
  before passing them on.
- **Danger Zone reset**: a clearly marked red section at the bottom of
  **Settings** lets you reset all databases and clear the entire image cache
  after **double confirmation** (explicitly **no undo**; original photos on
  disk stay untouched).
- **All-or-nothing database changes**: if a reset or restore fails, for example
  because another program uses a file, the previous database stays active.

## Run from source

Requires **Python 3.12+** (tested on Python 3.14 on Windows).

```powershell
# Get the source code
git clone https://github.com/tengleder/Fotoalbum.git
cd Fotoalbum

# Create a virtual environment
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip

# Install runtime dependencies
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# Run Fotoalbum (with console, or windowless via pythonw.exe)
.\.venv\Scripts\python.exe main.py
.\.venv\Scripts\pythonw.exe main.py
.\.venv\Scripts\python.exe main.py --lang en
.\.venv\Scripts\python.exe main.py --version
```

## Documentation

| Document | Language | Description |
| --- | --- | --- |
| [Benutzerhilfe (User guide, DE)](docs/guide.md) | German | Simple, polite German step-by-step guide for elderly users |
| [User guide (EN)](docs/guide-en.md) | English | Plain-English step-by-step guide matching the German edition |
| [Fotoalbum-Hilfe.html](Fotoalbum-Hilfe.html) | German | Standalone offline single-file HTML guide (embedded screenshots, A−/Normal/A+, print CSS); download it to view it |
| [Fotoalbum-Help.html](Fotoalbum-Help.html) | English | Standalone offline English HTML guide (shown in the app when the language is English); download it to view it |
| [Development guide](docs/development.md) | English | Project layout, architecture rules, CPU budget, i18n workflow, testing, and release checklist |
| [Database reference](docs/database.md) | English | ER diagram, exact SQLite DDL (`catalog.sqlite3`, `thumbnails.sqlite3`), `database_location.json`, PRAGMAs, sync, switching, and backups |
| [Architecture](docs/architecture.md) | English | 45,000-image design decisions, multi-core processing, layer rules, and album architecture |
| [Packaging](docs/packaging.md) | English | Building the Windows EXEs and the optional installer |
| [API reference](docs/api.md) | English | Python API reference; its content is generated by `mkdocs build` (see below) |
| [Changelog](CHANGELOG.md) | English | Release history and validation summaries |

## For developers

### Performance & architecture

- Built with **Python 3.12+ / Qt 6 (`PySide6`)**, **Pillow**, **pillow-heif**
  (HEIC), and **OpenCV YuNet** (`opencv-python-headless` + bundled MIT-licensed ONNX model) using
  strict one-way 4-layer boundaries (`domain` ← `application` & `infrastructure`
  ← `ui` ← `main.py`) with `<= 300` lines per production module, enforced by AST
  tests (`tests/test_architecture.py`).
- Incremental **SQLite WAL catalog** (`catalog.sqlite3`) with fast **64 KB JPEG
  APP1 EXIF** capture-date parsing, relational album tables (`albums`,
  `album_pictures` with `ON DELETE CASCADE`), and automatic online startup
  backups under `<data_dir>/backups/`.
- Packed **SQLite WAL BLOB thumbnail cache** (`thumbnails.sqlite3`, `480×360`
  JPEGs encoded in memory via `BytesIO`, zero loose NTFS files,
  shrink-before-rotate, EXIF orientation transpose), LIFO `QThreadPool`
  decoding off the UI thread, and a 1,000-item in-memory `QPixmap` LRU cache.
- All background worker pools are capped at **at most 80% of available logical
  CPU cores**, reserving **at least 20%** for the operating system.

### Language policy

- **Technical documentation** (code comments, docstrings, `README.md`,
  `CHANGELOG.md`, and developer docs under `docs/`): strictly **English**.
- **User interface & end-user help** (`docs/guide.md`, `Fotoalbum-Hilfe.html`,
  and in-app Help dialog): **simple, polite German** by default, with matching
  English editions (`docs/guide-en.md`, `Fotoalbum-Help.html`).
- **Bilingual GUI**: separate Android-style UTF-8 JSON dictionaries
  (`fotoalbum/ui/locales/de.json` and `en.json`). Switch languages live under
  **Settings (`Einstellungen`) → Display and language** or via `--lang en|de`.

### Quality checks, tests & local docs

```powershell
# Install development + documentation dependencies
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt -r requirements-docs.txt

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

# Regenerate the standalone offline German and English HTML guides
.\.venv\Scripts\python.exe scripts/build_standalone_help.py
```

Automated tests always run against isolated temporary directories with generated
images and the bundled AI demo pictures — real photo archives are never modified.

### Packaging Windows EXEs

See [docs/packaging.md](docs/packaging.md) for preparing and building
standalone Windows executables (`--onedir` / `--onefile`) with PyInstaller
(`packaging/fotoalbum.spec`, `scripts/build_exe.py`) and the optional Inno
Setup 6 installer (`packaging/fotoalbum.iss`).

## Contributors

- **[tengleder](https://github.com/tengleder)**: author and maintainer
- **[Gemini](https://gemini.google.com)** (Google): AI-assisted development,
  including most of the current code
- **[Claude](https://claude.com/claude-code)** (Anthropic): AI-assisted development

## License & Author

Released under the [GNU General Public License v3.0](LICENSE)
(`GPL-3.0-or-later`) — free, open-source software with strong copyleft. See
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for bundled components.

Copyright © 2026–2027 Thomas Engleder (<https://github.com/tengleder/Fotoalbum>)
