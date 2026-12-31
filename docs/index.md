# Fotoalbum

Fotoalbum is a Python / Qt 6 (`PySide6`) desktop application for browsing and
organizing large picture collections (designed for **up to 45,000 images**).
Step 1 delivers multi-folder scanning, incremental SQLite WAL indexing,
multi-core EXIF parsing and thumbnail generation, a sizable 4:3 preview grid,
a Year/Month timeline scrollbar, and inclusive start/end date filtering.

## Language policy

- **Technical documentation** (comments, Google-style docstrings, `README.md`,
  `CHANGELOG.md`, `docs/index.md`, `docs/architecture.md`,
  `docs/development.md`, `docs/api.md`) is written strictly in **English**.
- **User interface and user help** (`docs/guide.md` and the in-app Help dialog)
  default to **simple, warm German** for elderly users with no IT knowledge.
- **Bilingual GUI** supports **German (`de`, default)** and **English (`en`)**
  via separate Android-style UTF-8 JSON dictionaries under
  `fotoalbum/ui/locales/` with instant live switching.

## Documentation

- [Benutzerhilfe (User guide)](guide.md) — simple German step-by-step help.
- [Architecture](architecture.md) — 45,000-image design decisions, multi-core
  processing, layered architecture, and Step 2 album readiness.
- [Development](development.md) — setup, quality checks, tests, and read-only
  `E:\RENATE_BILDER` testing notes.
- [API reference](api.md) — generated Python API documentation.

## Quick commands

```powershell
.\.venv\Scripts\python.exe main.py
.\.venv\Scripts\python.exe main.py --lang en
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m mypy
.\.venv\Scripts\python.exe -m mkdocs build --strict
```
