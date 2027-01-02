# Demo Pictures

This folder contains 10 **AI-generated** demo photographs created for:

- manual testing of **Fotoalbum** (browsing, albums, Favorites, Slideshow,
  non-destructive rotation, Info & Note, and local face detection),
- automated tests (`tests/test_demo_pictures.py`), and
- generating the bilingual German and English user-guide screenshots
  (`docs/hooks/generate_gui_screenshots.py`).

All people and scenes are completely fictional — there are no third-party
copyright or privacy restrictions. Like the rest of the repository, these
assets are distributed under the **GNU GPL v3.0 or later** (`GPL-3.0-or-later`).

These demo pictures are intentionally **excluded** from the PyInstaller Windows
EXE (`packaging/fotoalbum.spec`) to keep the desktop bundle compact.

## Metadata

Each JPEG carries realistic EXIF timestamps (`DateTimeOriginal`,
`DateTimeDigitized`, `DateTime`) spread across 2019–2025, matching file
modification times, and an English `ImageDescription`. See `manifest.json` for
the full list, orientations, and expected YuNet face counts.

## Regenerating

```powershell
.\.venv\Scripts\python.exe scripts\prepare_demo_pictures.py --source-dir <folder-with-sources>
```
