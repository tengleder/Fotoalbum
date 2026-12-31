# Development guide

## Language rules

- Technical docs, comments, docstrings, and `CHANGELOG.md`: **English**.
- UI strings and end-user help (`docs/guide.md`, Help dialog): **simple, polite
  German** for elderly users with no IT knowledge.
- Bilingual dictionaries: `fotoalbum/ui/locales/de.json` and `en.json` must
  keep identical keys and format placeholders (`tests/test_i18n.py`).

## Small-module rule

Every production `.py` module under `fotoalbum/` and `main.py` must stay
**<= 200 lines** (`test_production_modules_stay_small` in
`tests/test_architecture.py`).

## Environment setup

```powershell
& "C:\Users\englt\AppData\Local\Python\pythoncore-3.14-64\python.exe" -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install --retries 0 -r requirements-dev.txt -r requirements-docs.txt
```

Note: `C:\ProgramData\pip\pip.ini` configures an unreachable extra index URL
(`pypi.ngc.nvidia.com`). Fotoalbum uses **no** NVIDIA packages; `--retries 0`
avoids retry stalls when installing from PyPI.

## Read-only test picture dataset

```text
E:\RENATE_BILDER
```

Contains ~18,445 `.jpg`/`.JPG` files plus non-picture `.lnk`/`.pdf` entries.
Never modify, move, rename, or delete files inside `E:\RENATE_BILDER`. Local
SQLite catalogs and cached thumbnails live under `K:\Fotoalbum\data/`
(gitignored).

## Quality checks & tests

```powershell
.\.venv\Scripts\python.exe -m compileall -q main.py fotoalbum tests docs/hooks
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m mypy
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m mkdocs build --strict
```

## Documentation screenshots

`docs/hooks/generate_gui_screenshots.py` generates synthetic landscape and
portrait sample JPEGs in a temporary directory, indexes them with SQLite +
`SqliteThumbnailCache`, and captures `docs/images/gui-main-de.png`,
`docs/images/gui-viewer-de.png`, `docs/images/gui-settings-de.png`, and
`docs/images/gui-main-en.png` automatically before each MkDocs build.
