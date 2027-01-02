r"""Prepare AI-generated demo pictures with realistic EXIF capture dates.

Usage::

    .venv\Scripts\python.exe scripts\prepare_demo_pictures.py --source-dir <dir>

``<dir>`` must contain one image per key in :data:`DEMO_PICTURES`
(``mountain_lake.png``, ``mountain_lake_123456.jpg``, ...). Each picture is
resized to at most 1600 px on its long side, saved as JPEG with
``DateTimeOriginal`` into ``assets/demo_pictures/``, and listed in
``assets/demo_pictures/manifest.json``.
"""

from __future__ import annotations

import argparse
import json
import os
from datetime import datetime
from pathlib import Path

from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parents[1]
TARGET_DIR = PROJECT_ROOT / "assets" / "demo_pictures"
MAX_SIDE = 1600
JPEG_QUALITY = 84

# (source key, target file name, capture date, subject, expected faces)
DEMO_PICTURES: tuple[tuple[str, str, datetime, str, int], ...] = (
    ("garden_party", "Gartenfest_2025.jpg", datetime(2025, 7, 12, 16, 40),
     "Group of friends at a summer garden party", 7),
    ("grandparents", "Oma_Opa_Enkel_2025.jpg", datetime(2025, 5, 18, 15, 10),
     "Grandparents with their grandchild on a garden bench", 3),
    ("cat", "Katze_Fensterbank_2024.jpg", datetime(2024, 11, 3, 10, 20),
     "Tabby cat on a sunny windowsill", 0),
    ("family_portrait", "Familie_im_Park_2024.jpg", datetime(2024, 6, 9, 14, 30),
     "Family of four in a park", 4),
    ("sunflowers", "Sonnenblumen_2023.jpg", datetime(2023, 8, 15, 12, 5),
     "Sunflower field under a blue sky", 0),
    ("orchid", "Orchidee_2023.jpg", datetime(2023, 3, 2, 9, 45),
     "White orchid on a windowsill", 0),
    ("old_town", "Altstadt_2022.jpg", datetime(2022, 9, 24, 11, 15),
     "Cobblestone street in a European old town", 0),
    ("city_night", "Skyline_Nacht_2022.jpg", datetime(2022, 4, 30, 21, 40),
     "City skyline at night by a river", 0),
    ("coastline", "Kueste_Leuchtturm_2021.jpg", datetime(2021, 8, 6, 17, 20),
     "Rocky coastline with a lighthouse", 0),
    ("mountain_lake", "Bergsee_2019.jpg", datetime(2019, 7, 21, 13, 0),
     "Alpine mountain lake in summer", 0),
)  # fmt: skip

_EXIF_IFD = 0x8769
_SOURCE_EXTS: tuple[str, ...] = (".png", ".jpg", ".jpeg", ".webp")


def _find_source(source_dir: Path, key: str) -> Path:
    for ext in _SOURCE_EXTS:
        candidate = source_dir / f"{key}{ext}"
        if candidate.is_file():
            return candidate
    matches = sorted(
        path
        for ext in _SOURCE_EXTS
        for path in source_dir.glob(f"{key}_*{ext}")
        if path.is_file()
    )
    if matches:
        return matches[-1]
    raise FileNotFoundError(f"No source image for '{key}' in {source_dir}")


def _write_demo_picture(
    source: Path, target: Path, taken_at: datetime, subject: str
) -> tuple[int, int]:
    stamp = taken_at.strftime("%Y:%m:%d %H:%M:%S")
    with Image.open(source) as opened:
        image = opened.convert("RGB")
    image.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.LANCZOS)
    exif = Image.Exif()
    exif[0x010E] = subject  # ImageDescription
    exif[0x0131] = "AI-generated demo picture (Fotoalbum)"  # Software
    exif[0x0132] = stamp  # DateTime
    exif_ifd = exif.get_ifd(_EXIF_IFD)
    exif_ifd[0x9003] = stamp  # DateTimeOriginal
    exif_ifd[0x9004] = stamp  # DateTimeDigitized
    image.save(target, format="JPEG", quality=JPEG_QUALITY, optimize=True, exif=exif)
    ts = taken_at.timestamp()
    os.utime(target, (ts, ts))
    return image.size


def main() -> int:
    """Convert all source images and write the manifest."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, required=True)
    args = parser.parse_args()
    TARGET_DIR.mkdir(parents=True, exist_ok=True)
    manifest: list[dict[str, object]] = []
    for key, name, taken_at, subject, expected_faces in DEMO_PICTURES:
        target = TARGET_DIR / name
        width, height = _write_demo_picture(
            _find_source(args.source_dir, key), target, taken_at, subject
        )
        orientation = "portrait" if height > width else "landscape"
        manifest.append(
            {
                "file": name,
                "taken_at": taken_at.isoformat(timespec="minutes"),
                "subject": subject,
                "orientation": orientation,
                "people": expected_faces > 0,
                "expected_faces": expected_faces,
            }
        )
        size_kb = target.stat().st_size // 1024
        print(f"{name}: {width}x{height} ({orientation}), {size_kb} KB")
    (TARGET_DIR / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
