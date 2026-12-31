"""Integration tests for multi-folder FileSystemPictureScanner."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fotoalbum.domain.errors import (
    SourceFolderNotFoundError,
    SourcePathNotDirectoryError,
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


if __name__ == "__main__":
    unittest.main()
