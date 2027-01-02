# Architecture

Fotoalbum uses a strictly layered, modular architecture (every production file
`<= 300` lines, enforced automatically by `tests/test_architecture.py`) built
to handle **up to 45,000 images** smoothly on desktop hardware.

## 45,000-image design decisions

### 1. Why SQLite WAL instead of a monolithic JSON file?

| Concern | Monolithic JSON | SQLite (WAL mode) |
| --- | --- | --- |
| Startup load (45k rows) | Parse full multi-MB file every launch | Indexed queries in a few milliseconds |
| Date-range filtering | Full in-memory linear scan | Indexed `BETWEEN` on `(taken_at, path)` |
| Incremental rescan | Rewrite entire file on any change | Single transaction upsert/delete for changed rows |
| Crash safety | Partial write risks corruption | ACID atomic commits |
| Albums | Fragile duplicated paths | Relational `albums` + `album_pictures` tables with FK cascade |

The local catalog lives under `data/catalog.sqlite3` (gitignored) and the packed
thumbnail cache lives under `data/thumbnails.sqlite3` (configurable via the
**Database folder** setting persisted in `data/database_location.json` via
`JsonStorageLocationStore`). Original user photos are **read-only** unless the
user opts into permanent deletion in **Settings**. On every startup (before
opening the catalog), Fotoalbum automatically writes a WAL-safe online snapshot
of `catalog.sqlite3` (pictures, albums, notes, rotations, face-scan results, and
settings) to `<data_dir>/backups/` and retains the latest 10 copies.

### 2. Why a packed SQLite WAL BLOB thumbnail cache (`480×360` JPEG)?

Decoding 45,000 full 4–5 MB JPEGs (~200 GB raw pixels) on every launch would be
slow and exhaust RAM — and storing 45,000 tiny loose `.jpg` files on NTFS adds
heavy Windows open/close overhead. Instead:

- `SqliteThumbnailCache` packs all 4:3-bounded JPEG previews (max `480×360`,
  quality `80`, **shrink-before-rotate** `BILINEAR` + EXIF orientation
  transpose) into a **single SQLite WAL database** (`data/thumbnails.sqlite3`,
  keyed by SHA-1 of `path|mtime_ns|size|WxH`).
- Thumbnails are encoded straight to `io.BytesIO()` (**zero temporary files**)
  and decoded straight from BLOB bytes via `QImage.fromData(data, "JPG")`.
- Thread-local connections allow lock-free parallel reads across worker threads
  in WAL mode while a write lock serializes `INSERT OR REPLACE` commits.
- `AsyncThumbnailLoader` uses a **LIFO high-priority queue** (capped at 96 so
  fast scrolling drops stale off-screen items immediately) plus a throttled,
  pausable low-priority background pre-warm queue capped within the **80% CPU
  budget** (**zero** UI-thread disk I/O).
- `PictureGalleryModel` keeps a bounded **LRU cache of 1,000 `QPixmap`
  objects** in RAM; `PictureTileDelegate.paint()` draws directly into the
  aspect-fitted `QRect` without per-frame `pixmap.scaled(...)` allocations.
- Switching between an album and the whole library reuses what has not changed:
  `SqlitePictureCatalog` reads all rows again but keeps the `PictureItem` objects of
  identical rows, `PictureGalleryModel` keeps its row index for the same tuple, and
  the background pre-warming continues where it stopped. With 60,000 pictures, this
  reduced the switch from about 2.0 to 0.3-0.5 seconds.
- Selecting any picture (or clicking **Full window** / **Vollbild**) opens
  `SinglePictureView`, decoding the crisp HiDPI **original picture**
  asynchronously with adjacent-photo prefetching, EXIF-rotated portrait sizing
  (`TransformationRotate90`), and `QSizePolicy.Ignored` canvas sizing to prevent
  layout feedback loops. HEIC files, which Qt cannot read, are decoded through
  the `ExtraImageDecoder` port (`HeifImageDecoder`). It also offers a wide **← Back to overview**
  (`← Zurück zur Übersicht`) button.

### 3. Multi-core CPU auto-detection (max 80% budget)

Fotoalbum detects available logical CPU cores via `os.cpu_count() or 1` and
caps all background worker pools at **at most 80%** via
`fotoalbum.domain.concurrency.compute_background_worker_count()`, leaving
**at least 20% reserved for the operating system** (minimum 1 worker):

- `fotoalbum.infrastructure.concurrency.detect_worker_count()` drives
  `ThreadPoolExecutor` pools for:
  - Parallel JPEG APP1 EXIF capture-date reading (`resolve_dates_in_parallel`),
    usually reading only the first 64 KB per file; the complete metadata is
    searched only if no capture date is found there.
  - Parallel batch thumbnail pre-warming
    (`SqliteThumbnailCache.prewarm_thumbnails`) leveraging Pillow's
    GIL-releasing C JPEG decoder and resizer.
  - Parallel local OpenCV YuNet face detection
    (`FaceLibraryService.scan_pictures()` & `YuNetFaceDetector`), using a
    continuous sliding-window `ThreadPoolExecutor` (`FIRST_COMPLETED`, zero
    batch barriers) with `cv2.setNumThreads(1)` per worker, fast JPEG `draft` +
    shrink-before-rotate `480px` decoding, cached `480×360` thumbnails first,
    64-photo SQLite WAL commits, and bounding-box-only storage (never identity
    embeddings).
- `fotoalbum.ui.thumbnail_loader.AsyncThumbnailLoader` sizes its private
  `QThreadPool` to `compute_background_worker_count()` (with background-only
  pre-warm workers further capped to keep scrolling and dialogs responsive).
- `fotoalbum.ui.full_image_loader.AsyncOriginalLoader` sizes its pool to
  `min(2, compute_background_worker_count())`.

## Reference drift check

`PictureLibraryService.check_references()` compares saved catalog folders and
indexed `(path, mtime_ns, file_size_bytes)` records against the current folders
and disk scan on a background thread (`ReferenceCheckCoordinator`). When
folders are missing/changed or files were added/removed/modified, the UI
prompts the user to update the database. If rejected, a modal warning and
persistent `ReferenceWarningBanner` clearly state that original images may not
be available.

## Layer diagram and dependency rules

| Layer | May import | Must NOT import |
| --- | --- | --- |
| `fotoalbum.domain` | Python stdlib only | `PySide6`, `PIL`, `application`, `infrastructure`, `ui` |
| `fotoalbum.application` | stdlib, `domain` | `PySide6`, `PIL`, `infrastructure`, `ui` |
| `fotoalbum.infrastructure` | stdlib, `PIL`, `pillow_heif`, `cv2`, `numpy`, `domain` | `PySide6`, `ui` |
| `fotoalbum.ui` | stdlib, `PySide6`, `domain`, `application` | `infrastructure` |
| `main.py` (composition root) | All layers | — |

## Album and tab architecture

Reference-only albums build directly on the existing `albums` and
`album_pictures` tables (zero file duplication or edits to original photos):

- `SqliteAlbumRepository` (`fotoalbum/infrastructure/sqlite_albums.py`) manages
  CRUD, alphabetical ordering, single & batch (`add_pictures_to_album`)
  reference linking, and cascade-safe deletion (`ON DELETE CASCADE` removes
  only `album_pictures` rows, never `pictures` or files on disk).
- `AlbumService` (`fotoalbum/application/album_service.py`) validates names
  and toggles membership.
- `FolderAlbumService` and the pure rules in `fotoalbum/domain/folder_albums.py`
  suggest albums for named folders and months, and find unchanged folder albums of
  earlier versions. `SubfolderAlbumController` runs the analysis in the background,
  shows `FolderAlbumDialog`, and only then creates or deletes albums. Months are
  always preselected, named folders from 5 pictures. The clean-up lists preselected
  albums first and shows a `CleanupReason`. Deleting requires a successful database
  backup first. The list uses the Fusion style, because the Windows 11 style does
  not draw checked boxes in lists with a style sheet.
- `ViewerSourceBar`, `ViewerDeletionController`, `AlbumViewerTab`,
  `AlbumAddPicturesDialog`, and `AlbumCoordinator` separate pure viewing from
  album editing with distinct color-coded tabs (cool ocean blue for
  **Bildbetrachter / Viewer**, warm amber for **Alben / Albums**, calm teal
  for **Personen / People**, royal purple for **Diashow / Slideshow**, and
  neutral slate for **Einstellungen / Settings**).
  - **Viewer** displays either **All pictures** or any selected album with
    one-click **Favorites** (`favorites_controller.py`, `♥` badge and `F`
    shortcut populating the automatic `Meine Favoriten` album), click-to-open
    original viewing, and optional opt-in red-cross deletion (off by default in
    Settings, explicit no-undo confirmation).
  - **Rotation, details, and notes** are available in the full-size view of
    Viewer, Albums, and People. `MetadataController` and
    `PictureMetadataService` store them per picture in `picture_metadata`
    (`SqlitePictureMetadataRepository`) and never modify photo files.
    `PictureInfoPanel` saves a note whenever it is hidden or another picture is
    shown, and is cleared on database switches so that a note never reaches a
    picture of another database.
  - **Albums** is the dedicated workspace for creating, renaming, deleting,
    generating from subfolders, tidying up, and exporting to a chosen folder (`album_export.py`,
    `AlbumExportDialog`, `AlbumExportController`), red-cross batch removal
    (`Del`/`Entf`) with Undo, and the 80%-size `AlbumAddPicturesDialog` with
    staged **Cancel / Apply** (`Abbrechen` / `Übernehmen`). The picker marks
    saved, newly picked, and to-be-removed pictures differently
    (`resolve_tile_mark()` in `gallery_delegate.py`, `SAVED_MEMBER_ROLE`).

  - **People** (`Personen`) hosts 100% local offline face detection powered by
    **OpenCV YuNet** (`YuNetFaceDetector`, bundled MIT-licensed
    `face_detection_yunet_2023mar.onnx`), `SqliteFaceRepository`
    (`picture_face_scans` + `picture_faces` storing only box sizes & confidence
    — zero biometric embeddings), `FaceLibraryService`, `PeopleTab`,
    `people_album_save.py`, and `PeopleController` with an **Album** filter
    (`All pictures` or any existing album), live SQL sliders (**Min. face
    size**, **Max faces**, **Loose / Normal / Strict**), and **Save to
    album...**.

  - **Slideshow** (`Diashow`) plays any album on a dark `CrossfadeCanvas`
    (`650 ms` `InOutCubic` opacity crossfade) with `Play`/`Pause`/`Prev`/`Next`,
    speed presets (`8 / 5 / 3 s`), auto-pause on tab change, and a clean
    `AudioPlaybackBackend` port (`PreparedAudioBackend`) prepared for future
    music playback. `SlideshowStage` applies the remembered `SlideshowOptions` and
    moves the same canvas into `SlideshowFullscreenWindow` and back, so picture,
    movement, and date are drawn by one class. `PanZoom` (`slideshow_motion.py`)
    holds the pure movement rules; pictures are decoded up to 13% larger to stay
    sharp. Drawing takes about 8 ms per frame at 3840×2160 and 13–15 ms during a
    crossfade. `keep_screen_on()` prevents the display from switching off only while
    a full-screen slideshow is playing (Windows).

  - **Settings** hosts folder setup, database folder switching, display &
    language preferences, opt-in deletion safety, **3.5 GB multi-part `.tar`
    Full Backup & Restore** (`backup_paths.py`, `full_backup.py`,
    `full_restore.py`, `restore_catalog.py`, `BackupRestorePanel`,
    `BackupRestoreController`), and a red-bordered **Danger Zone** reset
    (`DangerZonePanel`, `reset_storage_databases`) requiring double confirmation
    (no undo).

- `FileSystemPictureScanner`, `exif_reader`, `SqliteThumbnailCache`,
  `full_image_loader`, `album_export`, `full_backup`, `FaceLibraryService`, and
  `YuNetFaceDetector` check Windows cloud placeholder attributes
  (`fotoalbum.domain.cloud_files`: `FILE_ATTRIBUTE_OFFLINE`,
  `FILE_ATTRIBUTE_RECALL_ON_OPEN`, `FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS`) and
  skip OneDrive Files On-Demand cloud-only files without opening or downloading
  them. Syncing supports cooperative cancellation via `threading.Event`, and
  `MainWindow.closeEvent()` cancels active work cleanly so **Beenden** never
  hangs.

## Bilingual GUI rendering

All user-facing text lives in separate Android-style UTF-8 JSON dictionaries
(`fotoalbum/ui/locales/de.json` and `en.json`). Every domain status/error uses
structured enums (`ScanPhase`) and exception classes (`InvalidDateRangeError`,
`SourceFolderNotFoundError`, etc.).

![Fotoalbum main window in English](images/gui-main-en.png)
