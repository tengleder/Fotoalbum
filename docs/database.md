# Database and storage reference

Fotoalbum persists all local state in two **SQLite WAL** databases plus one tiny
JSON bootstrap file inside the active database folder (`data/` by default).
Original user photo folders are strictly
**read-only by default** — Fotoalbum never writes, renames, moves, or deletes
any image file unless permanent deletion is explicitly enabled in **Settings**.

## Storage overview

| Artifact | Default path | Adapter / owner | Purpose |
| --- | --- | --- | --- |
| Bootstrap pointer | `data/database_location.json` | `JsonStorageLocationStore` (`fotoalbum/infrastructure/storage_location.py`) | Records the user's chosen database directory across restarts |
| Catalog & album DB | `<data_dir>/catalog.sqlite3` | `SqlitePictureCatalog`, `SqliteAlbumRepository`, `SqliteFaceRepository`, `SqlitePictureMetadataRepository`, `SqliteSettingsStore` | Source folders, indexed picture metadata, reference-only albums, non-destructive display rotations & notes, face bounding-box counts (no identity embeddings), and UI preferences |
| Startup backups | `<data_dir>/backups/catalog-backup-YYYYMMDD-HHMMSS.sqlite3` | `backup_catalog_database` (`fotoalbum/infrastructure/sqlite_backup.py`) | Automatic WAL-safe online backup copies of `catalog.sqlite3` created on startup (latest 10 retained) |
| Thumbnail cache DB | `<data_dir>/thumbnails.sqlite3` | `SqliteThumbnailCache` (`fotoalbum/infrastructure/thumbnail_cache.py`) | Packed 4:3-bounded `480×360` JPEG preview BLOBs (regenerable cache) |
| Error / crash logs | `data/fotoalbum-error.log`, `data/fotoalbum-crash.log` | `install_error_logging` (`fotoalbum/infrastructure/error_logging.py`) | The error log is created on the first unhandled exception. The crash log is opened at startup when no console exists (`pythonw.exe`, EXE) and stays empty unless a fatal fault occurs |

While a SQLite database is open in **Write-Ahead Logging (WAL)** mode, SQLite
may also create sibling `<name>.sqlite3-wal` and `<name>.sqlite3-shm` sidecar
files. These files are managed automatically by SQLite and must not be edited
manually.

All files under `data/` are gitignored.

---

## Entity-relationship diagram

```text
+-----------------------+
|   catalog.sqlite3     |
+-----------------------+

  +------------------------+          +----------------------------------+
  | source_folders         |          | app_settings                     |
  +------------------------+          +----------------------------------+
  | PK path       TEXT     |          | PK key   TEXT                    |
  |    recursive  INTEGER  |          |    value TEXT                    |
  +------------------------+          +----------------------------------+
                                      keys: "font_size", "language",
                                            "active_album_id",
                                            "allow_picture_deletion",
                                            "default_pictures_seeded",
                                            "heif_entries_refreshed",
                                            "file_dates_rechecked",
                                            "slideshow_dynamic",
                                            "slideshow_show_date"

  +-------------------------------+     +-----------------------------------+
  | pictures                      |     | albums                            |
  +-------------------------------+     +-----------------------------------+
  | PK id              INTEGER AI |     | PK id          INTEGER AI         |
  | UQ path            TEXT       |     | UQ name        TEXT               |
  |    file_name       TEXT       |     |    created_at  TEXT               |
  |    file_size_bytes INTEGER    |     +-----------------+-----------------+
  |    mtime_ns        INTEGER    |                       | 1
  |    taken_at        TEXT       |                       | ON DELETE CASCADE
  |    date_source     TEXT       |                       |
  +---------------+---------------+                       | *
                  | 1                   +-----------------+-----------------+
                  | ON DELETE CASCADE   | album_pictures                    |
                  |                     +-----------------------------------+
                  | *                   | PK,FK album_id    INTEGER         |
                  +---------------------+ PK,FK picture_id  INTEGER         |
                  |                     |       added_at    TEXT            |
                  |                     +-----------------------------------+
                  |
                  | 1 (ON DELETE CASCADE)
                  +---------------------+-----------------------------------+
                  |                     | picture_face_scans                |
                  |                     +-----------------------------------+
                  |                     | PK,FK picture_id  INTEGER         |
                  |                     |       mtime_ns    INTEGER         |
                  |                     +-----------------------------------+
                  |
                  | 1 (ON DELETE CASCADE)
                  +---------------------+-----------------------------------+
                  |                     | picture_metadata                  |
                  |                     +-----------------------------------+
                  |                     | PK,FK picture_id   INTEGER        |
                  |                     |       rotation_deg INTEGER        |
                  |                     |       note         TEXT           |
                  |                     +-----------------------------------+
                  |
                  | 1 (ON DELETE CASCADE)
                  +---------------------+-----------------------------------+
                                        | picture_faces                     |
                                        +-----------------------------------+
                                        | PK    id          INTEGER AI      |
                                        | FK    picture_id  INTEGER         |
                                        |       confidence  REAL            |
                                        |       rel_width   REAL            |
                                        |       rel_height  REAL            |
                                        |       rel_area    REAL            |
                                        +-----------------------------------+

  Secondary indexes:
    idx_pictures_taken_at     ON pictures (taken_at, path)
    idx_picture_faces_picture ON picture_faces (picture_id)


+-----------------------+
|  thumbnails.sqlite3   |   (separate regenerable cache database)
+-----------------------+

  +-------------------------------+
  | thumbnails                    |
  +-------------------------------+
  | PK cache_key  TEXT (SHA-1)    |  SHA-1(f"{path}|{mtime_ns}|"
  |    data       BLOB (JPEG)     |        f"{file_size_bytes}|{W}x{H}")
  |    updated_at INTEGER (epoch) |
  +-------------------------------+
```

---

## Bootstrap pointer (`data/database_location.json`)

The active database folder is stored in `DEFAULT_STORAGE_CONFIG_PATH`
(`data/database_location.json`, defined in `fotoalbum/application/config.py`)
via `JsonStorageLocationStore` (`fotoalbum/infrastructure/storage_location.py`).

Example payload (UTF-8, 2-space indent, trailing newline):

```json
{
  "data_dir": "D:\\Fotoalbum-Daten"
}
```

### Write and fallback semantics

- **Atomic write**: `save_data_dir()` writes to a sibling temporary file
  (`database_location.json.tmp`) and swaps it into place with `Path.replace()`
  so a crash cannot leave a half-written JSON file.
- **Safe fallback**: `load_data_dir()` falls back to `DEFAULT_DATA_DIR`
  (`<repo>/data`) if the file is missing, unreadable, invalid JSON, not a JSON
  object, or has an empty/non-string `data_dir` value.
- **Test and doc-build isolation**: `create_main_window(..., data_dir=...,
  storage_config_path=...)` accepts explicit overrides so automated tests and
  the MkDocs screenshot hook never touch the user's real
  `data/database_location.json`.

---

## Catalog and album database (`catalog.sqlite3`)

`SqlitePictureCatalog`, `SqliteAlbumRepository`, `SqliteFaceRepository`,
`SqlitePictureMetadataRepository`, and `SqliteSettingsStore` all share the
single `catalog.sqlite3` file and run the same idempotent DDL (`SCHEMA_SQL` in
`fotoalbum/infrastructure/sqlite_schema.py`) during initialization.

### Connection and PRAGMA configuration

Every adapter opens short-lived connections inside a `@contextmanager`
`_connection()` helper:

| Setting | Value | Reason |
| --- | --- | --- |
| `timeout` | `30.0` s | Avoids spurious `database is locked` errors during concurrent reads/writes |
| `PRAGMA journal_mode` | `WAL` | Concurrent readers without blocking writers; atomic commits |
| `PRAGMA foreign_keys` | `ON` | Enforces foreign keys and `ON DELETE CASCADE` (all adapters except `SqliteSettingsStore`) |
| Commit / rollback | Explicit per context | Commits on clean exit, rolls back on exception |
| Close | Always in `finally:` | Critical on Windows to prevent `WinError 32` when switching or deleting folders |

### Complete DDL

```sql
CREATE TABLE IF NOT EXISTS source_folders (
    path TEXT PRIMARY KEY,
    recursive INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS pictures (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    path TEXT NOT NULL UNIQUE,
    file_name TEXT NOT NULL,
    file_size_bytes INTEGER NOT NULL,
    mtime_ns INTEGER NOT NULL,
    taken_at TEXT NOT NULL,
    date_source TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_pictures_taken_at
    ON pictures (taken_at, path);
CREATE TABLE IF NOT EXISTS albums (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS album_pictures (
    album_id INTEGER NOT NULL REFERENCES albums(id) ON DELETE CASCADE,
    picture_id INTEGER NOT NULL REFERENCES pictures(id) ON DELETE CASCADE,
    added_at TEXT NOT NULL,
    PRIMARY KEY (album_id, picture_id)
);
CREATE INDEX IF NOT EXISTS idx_album_pictures_picture
    ON album_pictures (picture_id);
CREATE TABLE IF NOT EXISTS app_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS picture_face_scans (
    picture_id INTEGER PRIMARY KEY REFERENCES pictures(id) ON DELETE CASCADE,
    mtime_ns INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS picture_faces (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    picture_id INTEGER NOT NULL REFERENCES pictures(id) ON DELETE CASCADE,
    confidence REAL NOT NULL,
    rel_width REAL NOT NULL,
    rel_height REAL NOT NULL,
    rel_area REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_picture_faces_picture
    ON picture_faces (picture_id);
CREATE TABLE IF NOT EXISTS picture_metadata (
    picture_id INTEGER PRIMARY KEY REFERENCES pictures(id) ON DELETE CASCADE,
    rotation_deg INTEGER NOT NULL DEFAULT 0,
    note TEXT NOT NULL DEFAULT ''
);
```

### Table: `source_folders`

Stores the root directories configured on the **Settings** tab.

| Column | Type & constraints | Description |
| --- | --- | --- |
| `path` | `TEXT PRIMARY KEY` | Absolute path to a configured root photo folder |
| `recursive` | `INTEGER NOT NULL DEFAULT 1` | `1` to scan subdirectories, `0` for top-level files only. The UI applies one setting to all folders: subfolders are scanned if any row is `1` |

- Loaded via `ORDER BY rowid ASC` to preserve user insertion order.
- `save_folders()` replaces all rows inside a single transaction (`DELETE` +
  `executemany`).

### Table: `pictures`

Stores one metadata row per indexed picture file.

| Column | Type & constraints | Description |
| --- | --- | --- |
| `id` | `INTEGER PRIMARY KEY AUTOINCREMENT` | Stable surrogate key referenced by `album_pictures.picture_id` |
| `path` | `TEXT NOT NULL UNIQUE` | Full filesystem path to the original image |
| `file_name` | `TEXT NOT NULL` | Basename displayed under each thumbnail |
| `file_size_bytes` | `INTEGER NOT NULL` | File size in bytes (non-negative) |
| `mtime_ns` | `INTEGER NOT NULL` | Filesystem modification time in nanoseconds (`stat().st_mtime_ns`) |
| `taken_at` | `TEXT NOT NULL` | Naive local ISO-8601 capture timestamp (`YYYY-MM-DDTHH:MM:SS`, optional microseconds) |
| `date_source` | `TEXT NOT NULL` | Origin of `taken_at`: `'exif'` or `'file_mtime'` (`DateSource` enum) |

**Index:** `idx_pictures_taken_at ON pictures (taken_at, path)`.

#### Supported formats

JPEG, PNG, TIFF, WebP, and HEIC/HEIF (`.heic`, `.heif` via `pillow-heif`) are
decoded. `DEFAULT_IMAGE_EXTENSIONS` also indexes `.raw`, `.cr2`, `.nef`, `.arw`,
and `.dng`, but these raw files appear without a preview, and the full-size view
reports that they cannot be opened.

Versions before 2.14.0 could not read HEIC files and stored the file date. When a
database is opened, `refresh_heif_entries_once()` therefore sets `mtime_ns = -1`
for these rows and removes their face-scan marker once (`app_settings` key
`heif_entries_refreshed`). The regular change detection then offers an update,
which re-reads the files and keeps `pictures.id` with albums, notes, and
rotations.

#### Capture-date extraction rules

`resolve_capture_date()` in `fotoalbum/infrastructure/exif_reader.py` uses the
first valid date in this order, across a multi-core `ThreadPoolExecutor` (capped
at 80% of logical CPUs):

1. EXIF `DateTimeOriginal` (`0x9003`)
2. EXIF `DateTimeDigitized` (`0x9004`)
3. XMP `exif:DateTimeOriginal`, `photoshop:DateCreated`, `exif:DateTimeDigitized`
4. General dates: XMP `xmp:CreateDate`, then EXIF `DateTime` (`0x0132`)
5. A date in the file name that is not later than the file itself
6. Filesystem `mtime_ns` converted to local naive `datetime`

- **Quick search:** the first 64 KB of JPEG and TIFF-based files, recognized by
  content rather than extension, usually contain date 1 or 2.
- **Thorough search:** otherwise Pillow reads the complete metadata (also PNG,
  WebP, and HEIC).
- Dates before 1826, impossible dates, and dates in the future are ignored. Time
  zone suffixes are ignored as well, so the camera's local time is displayed.
- `date_source` stores `'exif'` for 1–4 and `'file_mtime'` for 5–6, so earlier
  versions can still open the database. The Info & Note panel determines the exact
  origin (`DateDetail`) again when it is displayed.

Versions before 2.14.1 missed some embedded dates. `recheck_file_dates_once()`
therefore queues all pictures with `date_source = 'file_mtime'` once, in the same
way as the HEIC refresh above (`app_settings` key `file_dates_rechecked`).

#### Querying and date-range filtering

- Pictures are returned **newest-first**: `ORDER BY taken_at DESC, path DESC`.
- Optional inclusive `DateRange` filters add:
  - `taken_at >= '<YYYY-MM-DD>T00:00:00'` when `start` is set.
  - `taken_at <= '<YYYY-MM-DD>T23:59:59.999999'` when `end` is set.
- `get_date_bounds()` runs `SELECT MIN(taken_at), MAX(taken_at) FROM pictures`.

#### Incremental sync semantics

`SqlitePictureCatalog.sync_scanned_files()` keeps synchronization fast and
preserves album links:

1. Loads existing `(path, mtime_ns, file_size_bytes)` tuples into memory.
2. Skips unchanged files whose `(mtime_ns, file_size_bytes)` match disk.
3. Parses EXIF dates in parallel only for new or modified files.
4. Upserts changed rows using `ON CONFLICT(path) DO UPDATE` — this **preserves
   `pictures.id`** so existing `album_pictures` references remain intact.
5. Deletes rows whose `path` is no longer present on disk; `ON DELETE CASCADE`
   automatically removes the related rows from `album_pictures`,
   `picture_face_scans`, `picture_faces`, and `picture_metadata`. A renamed or
   moved file is a new `path`, so its album links, rotation, and note are lost.
   A missing source folder aborts the sync (`SourceFolderNotFoundError`) before
   any row is deleted.
6. When a populated catalog has all source folders removed and the user confirms
   the **Clear database?** prompt (`confirm_clear_catalog`), `sync_library(...,
   allow_empty=True)` saves `source_folders = ()` and clears `pictures` (and
   all rows cascading from it) while keeping original files untouched.

When the user explicitly opts into permanent deletion in Settings and confirms
the no-undo warning in the Viewer, `PictureLibraryService.delete_pictures()`
unlinks files from disk first, skips any file failing with `OSError`, calls
`SqlitePictureCatalog.delete_pictures()` (cascading out of `album_pictures`),
and purges cached BLOBs via `SqliteThumbnailCache.delete_thumbnails()`.

### Table: `albums`

Stores user-defined reference-only albums.

| Column | Type & constraints | Description |
| --- | --- | --- |
| `id` | `INTEGER PRIMARY KEY AUTOINCREMENT` | Unique album identifier |
| `name` | `TEXT NOT NULL UNIQUE` | Trimmed non-empty album name |
| `created_at` | `TEXT NOT NULL` | Local ISO-8601 creation timestamp |

- `SqliteAlbumRepository` trims leading/trailing whitespace via
  `_normalize_name()` and raises `InvalidAlbumNameError` for blank names,
  `DuplicateAlbumNameError` on unique-constraint violations, and
  `AlbumNotFoundError` when updating or deleting an unknown ID.
- `list_albums()` joins `album_pictures` via `LEFT JOIN` to compute
  `picture_count`. Albums are sorted alphabetically with `album_sort_key()`, which
  ignores case and accents and compares numbers by value.
- `delete_albums()` removes several albums in one transaction; `create_backup()`
  saves a copy in `<data_dir>/backups/` before **Tidy up albums** deletes anything.

### Table: `album_pictures`

Many-to-many join table linking albums to indexed pictures by reference only.

| Column | Type & constraints | Description |
| --- | --- | --- |
| `album_id` | `INTEGER NOT NULL` | FK → `albums(id) ON DELETE CASCADE` |
| `picture_id` | `INTEGER NOT NULL` | FK → `pictures(id) ON DELETE CASCADE` |
| `added_at` | `TEXT NOT NULL` | Local ISO-8601 timestamp when the reference was added |

- **Primary key**: composite `(album_id, picture_id)` prevents duplicate links.
- **Safety guarantee**: deleting an album deletes only its rows in
  `album_pictures`; rows in `pictures` and original image files on disk are
  never touched.
- Single and batch inserts use `INSERT OR IGNORE` (idempotent).
- `add_pictures_to_album()` and `remove_pictures_from_album()` execute inside a
  single transaction and return the exact `conn.total_changes` delta.
- `list_album_pictures()` joins `pictures` and sorts newest-first
  (`ORDER BY p.taken_at DESC, p.path DESC`).

**Index:** `idx_album_pictures_picture ON album_pictures (picture_id)`. Without it,
every deleted picture would search the whole table for its album links. Older
databases receive the index when they are opened.

### Table: `app_settings`

Lightweight key-value table persisting UI preferences inside the active
`catalog.sqlite3`.

| Column | Type & constraints | Description |
| --- | --- | --- |
| `key` | `TEXT PRIMARY KEY` | Preference identifier |
| `value` | `TEXT NOT NULL` | Serialized string value |

Currently stored keys (`fotoalbum/infrastructure/sqlite_settings.py`):

| Key | Format / allowed values | Semantics |
| --- | --- | --- |
| `font_size` | Integer string (`"10"`–`"16"`) | Accessible UI font size in points |
| `language` | `"de"` or `"en"` | Active GUI language code |
| `active_album_id` | Integer album ID string | Legacy key retained for compatibility; cleared to `NULL` when deleted |
| `allow_picture_deletion` | `"0"` (default) or `"1"` | Opt-in flag permitting permanent file/catalog/album deletion from the Viewer tab |
| `default_pictures_seeded` | `"0"` or `"1"` | One-time marker ensuring the Windows default Pictures folder is added automatically once without re-adding it after manual removal |
| `heif_entries_refreshed` | `"1"` | One-time marker that HEIC pictures indexed by earlier versions were queued for re-reading |
| `file_dates_rechecked` | `"1"` | One-time marker that pictures with only a file date were queued for a new date search |
| `slideshow_dynamic` | `"0"` (default) or `"1"` | Slow movement of slideshow pictures |
| `slideshow_show_date` | `"0"` (default) or `"1"` | Date overlay in the slideshow |

### Table: `picture_face_scans`

Tracks which indexed photos have already been processed by local OpenCV YuNet
face detection (`fotoalbum/infrastructure/sqlite_faces.py`), enabling fast
incremental rescans when only new or modified photos are added.

| Column | Type & constraints | Description |
| --- | --- | --- |
| `picture_id` | `INTEGER PRIMARY KEY` | FK → `pictures(id) ON DELETE CASCADE` |
| `mtime_ns` | `INTEGER NOT NULL` | Modification time at the last face scan; skips unchanged photos on subsequent scans |

### Table: `picture_faces`

Stores lightweight bounding-box metrics for each detected face so the **People
(`Personen`)** tab sliders filter 45,000+ photos instantaneously via SQL with
zero re-scanning.

| Column | Type & constraints | Description |
| --- | --- | --- |
| `id` | `INTEGER PRIMARY KEY AUTOINCREMENT` | Row primary key |
| `picture_id` | `INTEGER NOT NULL` | FK → `pictures(id) ON DELETE CASCADE` |
| `confidence` | `REAL NOT NULL` | YuNet detection score (`0.0`–`1.0`) filtered by **Loose / Normal / Strict** (`0.65 / 0.80 / 0.90`) |
| `rel_width` | `REAL NOT NULL` | Face bounding-box width relative to image width (`0.0`–`1.0`) filtered by **Min. face size** |
| `rel_height` | `REAL NOT NULL` | Face bounding-box height relative to image height (`0.0`–`1.0`) |
| `rel_area` | `REAL NOT NULL` | Face bounding-box area relative to image area (`0.0`–`1.0`) |

**Index:** `idx_picture_faces_picture ON picture_faces (picture_id)`.

- **Instant slider SQL query:** Optionally joins `album_pictures` when an
  existing album is selected in the **Album** filter dropdown, filters
  `confidence >= ? AND rel_width >= ?`, groups by `picture_id`, enforces
  `HAVING COUNT(f.id) >= 1` (plus `AND COUNT(f.id) <= ?` when **Max faces** is
  not `Any`), and returns matches ordered newest-first
  (`ORDER BY p.taken_at DESC, p.path DESC`).
- **Privacy guarantee:** Only those four numeric box/score values are stored.
  **No** biometric face embeddings, faceprints, landmarks, cropped face images,
  or person names/identities are ever extracted or saved.

### Table: `picture_metadata`

Stores non-destructive display rotation angles and personal per-picture notes
(`fotoalbum/infrastructure/sqlite_metadata.py`) without ever modifying original
photo files on disk.

| Column | Type & constraints | Description |
| --- | --- | --- |
| `picture_id` | `INTEGER PRIMARY KEY` | FK → `pictures(id) ON DELETE CASCADE` |
| `rotation_deg` | `INTEGER NOT NULL DEFAULT 0` | Normalized clockwise display rotation (`0`, `90`, `180`, or `270`) |
| `note` | `TEXT NOT NULL DEFAULT ''` | Personal free-text note, edited in the full-size **Info & Note** panel. May contain personal data and is included in `.tar` backups |

- Rows where `rotation_deg = 0` and `note = ''` are deleted automatically to
  keep the database compact.
- Existing `note` text is preserved when rotating, and existing `rotation_deg`
  is preserved when updating `note`.

---

## Packed thumbnail cache database (`thumbnails.sqlite3`)

Rather than storing up to 45,000 tiny loose `.jpg` files on NTFS (which incurs
heavy Windows open/close overhead), `SqliteThumbnailCache` packs all preview
images as BLOB rows inside one SQLite WAL database.

### Schema

```sql
CREATE TABLE IF NOT EXISTS thumbnails (
    cache_key TEXT PRIMARY KEY,
    data BLOB NOT NULL,
    updated_at INTEGER NOT NULL
);
```

| Column | Type & constraints | Description |
| --- | --- | --- |
| `cache_key` | `TEXT PRIMARY KEY` | Lowercase hex SHA-1 digest of `"{path}\|{mtime_ns}\|{file_size_bytes}\|{max_width}x{max_height}"` |
| `data` | `BLOB NOT NULL` | Encoded JPEG preview bytes |
| `updated_at` | `INTEGER NOT NULL` | Unix epoch timestamp (`int(time.time())`) when written |

Because `mtime_ns`, `file_size_bytes`, and target dimensions are hashed into
`cache_key`, modified files or resized preview targets invalidate stale entries
automatically.

### BLOB encoding pipeline

Default configuration: `max_width=480`, `max_height=360`, `jpeg_quality=80`,
`optimize=False`.

1. Open source image with Pillow and read EXIF orientation tag (`0x0112`).
2. Call `image.draft("RGB", (480, 360))` when supported to skip decoding full
   DCT detail for large JPEGs.
3. Resize **before** rotating (`image.thumbnail(..., Image.Resampling.BILINEAR)`)
   so full 12+ MP bitmaps are never transposed.
4. Apply EXIF orientation transpose (`_TRANSPOSE_MAP` for values `2`–`8`) and
   convert to `RGB` if needed.
5. Encode directly into `io.BytesIO()` with zero temporary files on disk.

### Connection and PRAGMA settings

| Setting | Value | Reason |
| --- | --- | --- |
| `timeout` | `30.0` s | Tolerates concurrent worker writes |
| `check_same_thread` | `False` | Allows clean cross-thread closing during `close()` |
| `PRAGMA journal_mode` | `WAL` | Lock-free parallel reads across worker threads |
| `PRAGMA wal_autocheckpoint` | `200` | Keeps the WAL file compact for fast application exit |
| `PRAGMA synchronous` | `NORMAL` | Fast commits with WAL crash safety (cache is regenerable) |
| `PRAGMA cache_size` | `-32000` | ~32 MB in-memory SQLite page cache per connection |
| `PRAGMA temp_store` | `MEMORY` | Avoids temporary disk files for internal operations |

### Concurrency and cooperative shutdown

- **Thread-local connections**: each worker thread owns a dedicated SQLite
  connection stored on `threading.local()` and tracked in `_connections`
  (guarded by `_conn_lock`).
- **Serialized writes**: `_write_lock` serializes `INSERT OR REPLACE` commits so
  multi-core encoders never collide on write transactions.
- **Fast cooperative exit**: `request_stop()` sets `_stop_event`
  (`threading.Event`). In-flight workers check `_stop_event.is_set()` before
  lookup, before encoding, and before writing to SQLite, aborting immediately
  on shutdown before `close()` closes every tracked connection.

---

## Live storage folder switching

Users can switch the active database directory at runtime from the **Settings**
tab without restarting Fotoalbum (`main.py` `_open_storage_backend()` and
`fotoalbum/ui/storage_switch.py`):

1. `switch_storage_folder()` ignores no-op requests (same resolved path) and
   blocks switching while a sync, album operation, backup/restore, or face scan
   is busy.
2. `_open_storage_backend()` creates the target directory, opens
   `SqliteSettingsStore`, `SqlitePictureCatalog`, `SqliteAlbumRepository`,
   `SqliteFaceRepository`, and `SqlitePictureMetadataRepository` on
   `<target_dir>/catalog.sqlite3`, opens `SqliteThumbnailCache` on
   `<target_dir>/thumbnails.sqlite3`, and writes `<target_dir>` atomically to
   `database_location.json`.
3. `apply_storage_backend()` seeds the current `font_size` and `language` into
   the new `app_settings` if unset, clears any active date filter, drains and
   closes the old thumbnail provider (`loader.replace_provider(...)`), swaps the
   catalog (`controller.replace_catalog(...)`), refreshes the folder/database
   panels including the subfolder setting, and rebinds
   `album_coordinator.replace_backend(...)`.
   `apply_storage_switch_to_window()` then rebinds
   `people_controller.replace_backend(...)` and
   `metadata_controller.replace_backend(...)`.
4. If opening the target directory fails with `OSError` (for example an
   unwritable location), the previous backend remains active, the UI reverts
   the displayed path, and `error.database_folder_unwritable` is reported.
5. If the newly opened catalog already contains indexed pictures, a background
   reference drift check starts automatically.

---

## Operational notes: inspection, backup, and schema evolution

### Read-only inspection

Run read-only queries with the project virtual environment:

```powershell
.\.venv\Scripts\python.exe -c "import sqlite3; c=sqlite3.connect('file:data/catalog.sqlite3?mode=ro', uri=True); print('pictures:', c.execute('SELECT COUNT(*) FROM pictures').fetchone()[0]); print('albums:', c.execute('SELECT id, name FROM albums').fetchall())"
```

```powershell
.\.venv\Scripts\python.exe -c "import sqlite3; c=sqlite3.connect('file:data/thumbnails.sqlite3?mode=ro', uri=True); print('thumbnails:', c.execute('SELECT COUNT(*) FROM thumbnails').fetchone()[0])"
```

### Backup and recovery

- **Automatic startup backup**: Every time Fotoalbum starts (before opening
  the catalog or seeding defaults), `backup_catalog_database()` creates a
  consistent, self-contained copy of `catalog.sqlite3` inside
  `<data_dir>/backups/catalog-backup-YYYYMMDD-HHMMSS.sqlite3` using SQLite's
  online `Connection.backup()` API. Writes go to a sibling `.sqlite3.tmp` file
  first and replace the target atomically only after both connections close
  (avoiding Windows file-lock errors). Rotation keeps the latest **10**
  snapshots automatically (`DEFAULT_MAX_BACKUPS = 10`).
- **Scope**: Only `catalog.sqlite3` (source folders, picture metadata, albums,
  album references, rotations, notes, UI settings, and face bounding-box scan
  tables) is backed up — so restoring a backup preserves face-scan results
  without re-scanning. `thumbnails.sqlite3` is a large regenerable cache and is
  intentionally skipped.
- **Unwritable backup path**: Errors (`OSError`, `sqlite3.Error`) during the
  startup backup are suppressed so a read-only backup directory never prevents
  Fotoalbum from launching.
- **Manual restore**: Close Fotoalbum completely, delete any sibling
  `catalog.sqlite3-wal` and `catalog.sqlite3-shm` sidecar files, and copy your
  chosen backup file from `<data_dir>/backups/` over
  `<data_dir>/catalog.sqlite3`. Deleting `thumbnails.sqlite3` is always safe;
  previews are rebuilt lazily on demand without losing any albums or metadata.
- **Danger Zone reset**: Clicking **Reset databases & cache...** in the red
  **Danger Zone** card on the **Settings** tab (requires **double confirmation**,
  no undo) releases all active worker/SQLite handles, removes `catalog.sqlite3`,
  `catalog.sqlite3-wal`, `catalog.sqlite3-shm`, `thumbnails.sqlite3`,
  `thumbnails.sqlite3-wal`, and `thumbnails.sqlite3-shm`, recreates empty
  databases, marks `default_pictures_seeded = "1"` so Windows Pictures is not
  re-added on restart, and clears all in-memory image caches. Startup backups
  under `<data_dir>/backups/` (which still contain albums and notes) and original
  photos on disk are never touched.
- **Full `.tar` backup & restore (`full_backup.py`, `full_restore.py`)**:
  - Creates uncompressed POSIX PAX `.tar` archive(s), splitting automatically
    into standalone **3.5 GB (`3,758,096,384` B) FAT32-safe parts**
    (`<name>-part001.tar`, `part002.tar`, ...; single `<name>.tar` when smaller).
  - Contains `manifest.json` (version, timestamps, part list, folder roots,
    original→archive path map, skip counts), `database/catalog.sqlite3` (WAL-safe
    online snapshot via `Connection.backup()`), and `pictures/<slug>/<rel_path>`.
    `thumbnails.sqlite3` and `-wal`/`-shm` cache files are intentionally excluded.
  - On restore, Fotoalbum validates archive safety (rejecting symlinks, absolute
    paths, and `..` traversal), auto-discovers sibling parts, extracts photos
    into a unique new subfolder, remaps `pictures.path` / `file_size_bytes` /
    `mtime_ns` while **preserving `pictures.id`** and all rows referencing it,
    removes stale `thumbnails.sqlite3`, and installs the restored catalog
    atomically.
  - `source_folders.recursive` is taken from the archived catalog, but stays `1`
    for folders whose restored pictures are located in subfolders.
  - A cancelled or failed restore deletes only the subfolder it created and the
    staged catalog; the live database is not replaced.

- **All-or-nothing replacement (`database_files.py`)**: reset and restore first
  rename every database file to `<name>.replaced`. A file used by another program
  cannot be renamed on Windows, so a lock is detected before anything is lost.
  On failure all files are moved back and `reopen_released_storage()` reopens the
  thumbnail and face adapters; on success the renamed files are deleted.
  `recover_interrupted_replacement()` handles leftovers at the next start.

### Schema evolution guidelines

- Keep `SCHEMA_SQL` in `fotoalbum/infrastructure/sqlite_schema.py` idempotent
  (`CREATE TABLE IF NOT EXISTS` / `CREATE INDEX IF NOT EXISTS`).
- When adding columns or changing constraints on existing tables, write an
  explicit migration helper checking `PRAGMA table_info(<table>)` before
  running `ALTER TABLE`, and add unit tests covering both fresh creation and
  upgrade from the previous schema.
- Never drop and recreate `pictures` rows during resyncs — use
  `ON CONFLICT(path) DO UPDATE` so `album_pictures.picture_id` foreign keys
  stay valid.
- Always open SQLite connections with a `finally: conn.close()` guard (or the
  shared `_connection()` context manager) so temporary test directories can be
  deleted cleanly on Windows.
