"""Persistent sharded JPEG thumbnail cache with multi-core pre-warming."""

from __future__ import annotations

import hashlib
import os
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from PIL import Image, ImageOps

from fotoalbum.domain.models import PictureItem
from fotoalbum.domain.protocols import ProgressCallback

from .concurrency import detect_worker_count


class DiskThumbnailCache:
    """Create and reuse small 4:3-bounded JPEG preview thumbnails on disk."""

    def __init__(
        self,
        cache_dir: Path,
        *,
        max_width: int = 320,
        max_height: int = 240,
        jpeg_quality: int = 80,
    ) -> None:
        """Configure the sharded cache directory and thumbnail bounds.

        Args:
            cache_dir: Root directory where thumbnail shards are stored.
            max_width: Maximum generated thumbnail width in pixels.
            max_height: Maximum generated thumbnail height in pixels.
            jpeg_quality: JPEG compression quality (1–95).
        """
        self._cache_dir = cache_dir
        self._max_width = max_width
        self._max_height = max_height
        self._jpeg_quality = jpeg_quality
        self._cache_dir.mkdir(parents=True, exist_ok=True)

    def _thumbnail_path_for(self, picture: PictureItem) -> Path:
        key = (
            f"{picture.path}|{picture.mtime_ns}|{picture.file_size_bytes}|"
            f"{self._max_width}x{self._max_height}"
        )
        digest = hashlib.sha1(key.encode("utf-8")).hexdigest()
        return self._cache_dir / digest[:2] / f"{digest}.jpg"

    def get_cached_thumbnail_path(self, picture: PictureItem) -> Path | None:
        """Return the cached thumbnail path if it already exists on disk."""
        target = self._thumbnail_path_for(picture)
        return target if target.is_file() else None

    def get_or_create_thumbnail(self, picture: PictureItem) -> Path | None:
        """Return the cached thumbnail path, generating it atomically if missing."""
        target = self._thumbnail_path_for(picture)
        if target.is_file():
            return target

        target.parent.mkdir(parents=True, exist_ok=True)
        temp_path: Path | None = None
        try:
            with Image.open(picture.path) as image:
                if hasattr(image, "draft"):
                    image.draft("RGB", (self._max_width, self._max_height))
                transposed = ImageOps.exif_transpose(image)
                if transposed.mode != "RGB":
                    transposed = transposed.convert("RGB")
                transposed.thumbnail(
                    (self._max_width, self._max_height),
                    Image.Resampling.LANCZOS,
                )
                fd, raw_temp = tempfile.mkstemp(
                    dir=target.parent,
                    suffix=".tmp.jpg",
                )
                os.close(fd)
                temp_path = Path(raw_temp)
                transposed.save(
                    temp_path,
                    format="JPEG",
                    quality=self._jpeg_quality,
                    optimize=False,
                )
            os.replace(temp_path, target)
            return target
        except (OSError, ValueError):
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)
            return None

    def prewarm_thumbnails(
        self,
        pictures: tuple[PictureItem, ...],
        *,
        max_workers: int | None = None,
        progress_callback: ProgressCallback | None = None,
    ) -> int:
        """Generate missing thumbnails concurrently across all available CPU cores.

        Args:
            pictures: Pictures whose thumbnails should be warmed.
            max_workers: Optional override for worker thread count.
            progress_callback: Optional callback receiving ``(completed, total)``.

        Returns:
            Number of thumbnails available (created or already cached).
        """
        total = len(pictures)
        if total == 0:
            return 0
        workers = min(total, detect_worker_count(max_workers))
        ready_count = 0
        with ThreadPoolExecutor(max_workers=workers) as executor:
            futures = [
                executor.submit(self.get_or_create_thumbnail, picture)
                for picture in pictures
            ]
            for done, future in enumerate(as_completed(futures), start=1):
                if future.result() is not None:
                    ready_count += 1
                if progress_callback is not None:
                    progress_callback(done, total)
        return ready_count
