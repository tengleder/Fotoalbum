"""Integration tests for multi-folder FileSystemPictureScanner."""

from __future__ import annotations

import os
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fotoalbum.domain.cloud_files import (
    FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS,
    FILE_ATTRIBUTE_RECALL_ON_OPEN,
)
from fotoalbum.domain.errors import (
    SourceFolderNotFoundError,
    SourcePathNotDirectoryError,
    SyncCancelledError,
)
from fotoalbum.infrastructure.filesystem_scanner import FileSystemPictureScanner


class FileSystemScannerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.scanner = FileSystemPictureScanner()

    def test_scans_multiple_folders_deduplicates_and_filters_extensions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sub = root / "nested"
            sub.mkdir()
            (root / "b.JPG").write_bytes(b"12345")
            (root / "a.png").write_bytes(b"123")
            (root / "notes.pdf").write_bytes(b"%PDF")
            (sub / "c.webp").write_bytes(b"1234567")
            (sub / "link.lnk").write_bytes(b"00")

            # Passing both root and nested must deduplicate c.webp cleanly.
            found = self.scanner.scan_folders((root, sub), recursive=True)
            self.assertEqual([f.path.name for f in found], ["a.png", "b.JPG", "c.webp"])

            top_only = self.scanner.scan_folders((root,), recursive=False)
            self.assertEqual([f.path.name for f in top_only], ["a.png", "b.JPG"])

            updates: list[tuple[int, int]] = []
            self.scanner.scan_folders(
                (root, sub),
                recursive=True,
                progress_callback=lambda done, total: updates.append((done, total)),
            )
            self.assertIn((1, 0), updates)
            self.assertEqual(updates[-1], (3, 0))

    def test_missing_or_non_directory_paths_raise_domain_errors(self) -> None:
        with self.assertRaises(SourceFolderNotFoundError):
            self.scanner.scan_folders((Path("missing-fotoalbum-dir"),))
        with tempfile.TemporaryDirectory() as tmp:
            file_path = Path(tmp) / "file.jpg"
            file_path.write_bytes(b"x")
            with self.assertRaises(SourcePathNotDirectoryError):
                self.scanner.scan_folders((file_path,))

    def test_skips_cloud_only_placeholders_and_respects_cancel(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            local = root / "local.jpg"
            cloud = root / "onedrive_cloud.jpg"
            cloud_dir = root / "cloud_folder"
            cloud_dir.mkdir()
            (cloud_dir / "nested.jpg").write_bytes(b"789")
            local.write_bytes(b"123")
            cloud.write_bytes(b"456")

            real_scandir = os.scandir

            class _FakeEntry:
                def __init__(self, real: os.DirEntry[str]) -> None:
                    self._real = real
                    self.name = real.name
                    self.path = real.path

                def is_dir(self, *, follow_symlinks: bool = False) -> bool:
                    return self._real.is_dir(follow_symlinks=follow_symlinks)

                def is_file(self, *, follow_symlinks: bool = False) -> bool:
                    return self._real.is_file(follow_symlinks=follow_symlinks)

                def stat(self, *, follow_symlinks: bool = False) -> object:
                    st = self._real.stat(follow_symlinks=follow_symlinks)
                    if self.name == "cloud_folder":
                        attrs = FILE_ATTRIBUTE_RECALL_ON_OPEN | 0x10
                    elif self.name == "onedrive_cloud.jpg":
                        attrs = FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS | 0x20
                    else:
                        attrs = 0x20
                    return SimpleNamespace(
                        st_size=st.st_size,
                        st_mtime_ns=st.st_mtime_ns,
                        st_file_attributes=attrs,
                    )

            class _FakeCtx:
                def __init__(self, path: Path) -> None:
                    self._inner = real_scandir(path)

                def __enter__(self) -> list[_FakeEntry]:
                    return [_FakeEntry(e) for e in self._inner]

                def __exit__(self, *args: object) -> None:
                    self._inner.close()

            with patch(
                "fotoalbum.infrastructure.filesystem_scanner.os.scandir",
                side_effect=lambda p: _FakeCtx(p),
            ):
                found = self.scanner.scan_folders((root,))
            self.assertEqual([f.path.name for f in found], ["local.jpg"])

            cancel = threading.Event()
            cancel.set()
            with self.assertRaises(SyncCancelledError):
                self.scanner.scan_folders((root,), cancel_event=cancel)


if __name__ == "__main__":
    unittest.main()
