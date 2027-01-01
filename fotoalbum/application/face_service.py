"""Application service for incremental offline face detection and filtering."""

from __future__ import annotations

import threading
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait

from fotoalbum.domain.cloud_files import is_cloud_only_file
from fotoalbum.domain.concurrency import compute_background_worker_count
from fotoalbum.domain.face_models import (
    DetectedFace,
    FaceDetector,
    FaceFilterCriteria,
    FaceRepository,
    FaceScanSummary,
)
from fotoalbum.domain.models import OrganizationSummary, PictureItem
from fotoalbum.domain.protocols import ProgressCallback, ThumbnailProvider

_COMMIT_BATCH_SIZE: int = 64


class FaceLibraryService:
    """Coordinate incremental YuNet face scanning and instant slider queries."""

    def __init__(
        self,
        repository: FaceRepository,
        detector: FaceDetector,
        thumbnails: ThumbnailProvider | None = None,
    ) -> None:
        """Initialize the service with face repository, detector, and cache."""
        self._repository = repository
        self._detector = detector
        self._thumbnails = thumbnails

    def set_backend(
        self,
        repository: FaceRepository,
        thumbnails: ThumbnailProvider | None = None,
    ) -> None:
        """Swap face repository and thumbnail provider after a DB folder switch."""
        self._repository = repository
        self._thumbnails = thumbnails

    def count_scanned_pictures(self) -> int:
        """Return the number of catalog pictures already scanned for faces."""
        return self._repository.count_scanned_pictures()

    def query_people_summary(
        self,
        criteria: FaceFilterCriteria,
        total_catalog_count: int | None = None,
    ) -> OrganizationSummary:
        """Return an :class:`OrganizationSummary` of pictures matching sliders."""
        matched = self._repository.query_matching_pictures(criteria)
        earliest = min((p.taken_at.date() for p in matched), default=None)
        latest = max((p.taken_at.date() for p in matched), default=None)
        total_bytes = sum(p.file_size_bytes for p in matched)
        return OrganizationSummary(
            source_dirs=(),
            pictures=matched,
            total_bytes=total_bytes,
            earliest_date=earliest,
            latest_date=latest,
            total_catalog_count=total_catalog_count,
        )

    def _detect_one(
        self,
        picture: PictureItem,
    ) -> tuple[int, int, tuple[DetectedFace, ...]] | None:
        if picture.picture_id is None:
            return None
        cached_bytes: bytes | None = None
        if self._thumbnails is not None:
            try:
                cached_bytes = self._thumbnails.get_cached_thumbnail_bytes(picture)
            except OSError:
                cached_bytes = None
        if cached_bytes is not None:
            faces = self._detector.detect_faces_from_bytes(cached_bytes)
            return (picture.picture_id, picture.mtime_ns, faces)
        if is_cloud_only_file(picture.path) or not picture.path.is_file():
            return None
        faces = self._detector.detect_faces_from_path(picture.path)
        return (picture.picture_id, picture.mtime_ns, faces)

    def scan_pictures(
        self,
        pictures: tuple[PictureItem, ...],
        *,
        progress_callback: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
        max_workers: int | None = None,
    ) -> FaceScanSummary:
        """Incrementally detect faces for new/changed pictures under 80% CPU cap."""
        indexed = [pic for pic in pictures if pic.picture_id is not None]
        total = len(indexed)
        if total == 0:
            return FaceScanSummary()

        scanned_mtimes = self._repository.load_scanned_mtimes()
        pending: list[PictureItem] = []
        skipped_cached = 0
        for pic in indexed:
            assert pic.picture_id is not None
            if scanned_mtimes.get(pic.picture_id) == pic.mtime_ns:
                skipped_cached += 1
            else:
                pending.append(pic)

        if not pending:
            if progress_callback is not None:
                progress_callback(total, total)
            return FaceScanSummary(
                skipped_cached=skipped_cached,
                total_pictures=total,
            )

        workers = min(
            len(pending),
            (
                max_workers
                if max_workers is not None and max_workers > 0
                else compute_background_worker_count()
            ),
        )
        max_in_flight = max(workers * 4, _COMMIT_BATCH_SIZE)
        progress_step = max(1, min(16, len(pending)))
        completed = skipped_cached
        last_reported = completed
        scanned_count = 0
        skipped_unavailable = 0
        faces_found = 0
        cancelled = False

        if progress_callback is not None:
            progress_callback(completed, total)

        if cancel_event is not None and cancel_event.is_set():
            return FaceScanSummary(
                skipped_cached=skipped_cached,
                total_pictures=total,
                cancelled=True,
            )

        batch_records: list[tuple[int, int, tuple[DetectedFace, ...]]] = []
        pending_iter = iter(pending)
        in_flight: set[Future[tuple[int, int, tuple[DetectedFace, ...]] | None]] = set()
        pool = ThreadPoolExecutor(max_workers=workers)
        try:
            for _ in range(min(max_in_flight, len(pending))):
                if cancel_event is not None and cancel_event.is_set():
                    cancelled = True
                    break
                next_pic = next(pending_iter, None)
                if next_pic is None:
                    break
                in_flight.add(pool.submit(self._detect_one, next_pic))

            while in_flight and not cancelled:
                if cancel_event is not None and cancel_event.is_set():
                    cancelled = True
                    for pending_future in in_flight:
                        pending_future.cancel()
                    break
                done, in_flight = wait(in_flight, return_when=FIRST_COMPLETED)
                for future in done:
                    completed += 1
                    outcome = future.result()
                    if outcome is None:
                        skipped_unavailable += 1
                    else:
                        batch_records.append(outcome)
                        scanned_count += 1
                        if outcome[2]:
                            faces_found += 1

                if len(batch_records) >= _COMMIT_BATCH_SIZE:
                    self._repository.save_scan_batch(batch_records)
                    batch_records.clear()
                    if progress_callback is not None:
                        progress_callback(completed, total)
                        last_reported = completed
                elif progress_callback is not None and (
                    completed - last_reported >= progress_step or completed == total
                ):
                    progress_callback(completed, total)
                    last_reported = completed

                while len(in_flight) < max_in_flight:
                    if cancel_event is not None and cancel_event.is_set():
                        cancelled = True
                        for pending_future in in_flight:
                            pending_future.cancel()
                        break
                    next_pic = next(pending_iter, None)
                    if next_pic is None:
                        break
                    in_flight.add(pool.submit(self._detect_one, next_pic))

            if batch_records:
                self._repository.save_scan_batch(batch_records)
                batch_records.clear()
            if progress_callback is not None and completed != last_reported:
                progress_callback(completed, total)
        finally:
            pool.shutdown(wait=True, cancel_futures=True)

        return FaceScanSummary(
            scanned_count=scanned_count,
            skipped_cached=skipped_cached,
            skipped_unavailable=skipped_unavailable,
            faces_found_pictures=faces_found,
            total_pictures=total,
            cancelled=cancelled,
        )
