# Architecture

Fotoalbum uses a strictly layered, modular architecture (every production file
`<= 200` lines, enforced automatically by `tests/test_architecture.py`) built
to handle **up to 45,000 images** smoothly on desktop hardware and ready for
Step 2 album features.

## 45,000-image design decisions

### 1. Why SQLite WAL instead of a monolithic JSON file?

| Concern | Monolithic JSON | SQLite (WAL mode) |
| --- | --- | --- |
| Startup load (45k rows) | Parse full multi-MB file every launch | Indexed queries in a few milliseconds |
| Date-range filtering | Full in-memory linear scan | Indexed `BETWEEN` on `(taken_at, path)` |
| Incremental rescan | Rewrite entire file on any change | Single transaction upsert/delete for changed rows |
| Crash safety | Partial write risks corruption | ACID atomic commits |
| Step 2 albums | Fragile duplicated paths | Relational `albums` + `album_pictures` tables with FK cascade |

The local catalog lives under `data/catalog.sqlite3` (gitignored). Original
user photos (such as `E:\RENATE_BILDER`) are strictly **read-only**.

### 2. Why lazy persistent disk thumbnails (`320×240` JPEG)?

Decoding 45,000 full 4–5 MB JPEGs (~200 GB raw pixels) on every launch would be
slow and exhaust RAM. Instead:

- `DiskThumbnailCache` generates small 4:3-bounded JPEG previews (max
  `320×240`, quality `80`, EXIF-transposed, LANCZOS-filtered) into sharded
  folders `data/thumbnails/<sha1[:2]>/<sha1>.jpg` (using `path|mtime_ns|size`).
- Files are written atomically via temp file + `os.replace`, so interrupted runs
  never leave corrupt cache entries.
- `PictureGalleryModel` keeps only a bounded **LRU cache of 600 `QPixmap`
  objects** in RAM and loads visible rows lazily via `AsyncThumbnailLoader`.
- `QListView` runs in `IconMode` with `UniformItemSizes=True`,
  `LayoutMode.Batched`, and `BatchSize=200`, keeping scrolling responsive even
  at 45,000 items.

### 3. Multi-core CPU auto-detection

Fotoalbum detects available logical CPU cores via `os.cpu_count() or 1`:

- `fotoalbum.infrastructure.concurrency.detect_worker_count()` drives
  `ThreadPoolExecutor` pools for:
  - Parallel JPEG APP1 EXIF capture-date reading (`resolve_dates_in_parallel`),
    reading only the first 64 KB per file instead of decoding images.
  - Parallel batch thumbnail pre-warming (`DiskThumbnailCache.prewarm_thumbnails`)
    leveraging Pillow's GIL-releasing C JPEG decoder and resizer.
- `fotoalbum.ui.thumbnail_loader.AsyncThumbnailLoader` sizes its private
  `QThreadPool` to `os.cpu_count() or 1` so on-demand thumbnail sizing uses all
  available cores automatically while keeping the Qt UI responsive.

## Layer diagram and dependency rules

| Layer | May import | Must NOT import |
| --- | --- | --- |
| `fotoalbum.domain` | Python stdlib only | `PySide6`, `PIL`, `application`, `infrastructure`, `ui` |
| `fotoalbum.application` | stdlib, `domain` | `PySide6`, `PIL`, `infrastructure`, `ui` |
| `fotoalbum.infrastructure` | stdlib, `PIL`, `domain` | `PySide6`, `ui` |
| `fotoalbum.ui` | stdlib, `PySide6`, `domain`, `application` | `infrastructure` |
| `main.py` (composition root) | All layers | — |

## Step 2 album readiness

Step 1 deliberately prepares the contracts needed for Step 2 without coupling
UI or business logic:

- SQLite already creates `albums(id, name, created_at)` and
  `album_pictures(album_id, picture_id, added_at)` referencing `pictures(id)`
  with `ON DELETE CASCADE`.
- `PictureItem` carries the persistent `picture_id: int | None` column value.
- `PicturePreviewPanel` emits `picture_clicked(PictureItem)` on tile click so
  Step 2 can toggle membership in the active album immediately.

## Bilingual GUI rendering

All user-facing text lives in separate Android-style UTF-8 JSON dictionaries
(`fotoalbum/ui/locales/de.json` and `en.json`). Every domain status/error uses
structured enums (`ScanPhase`) and exception classes (`InvalidDateRangeError`,
`SourceFolderNotFoundError`, etc.).

![Fotoalbum main window in English](images/gui-main-en.png)
