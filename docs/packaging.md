# Packaging (Windows EXE)

This guide explains how **Fotoalbum** is prepared for standalone Windows
executable builds (`--onedir` and `--onefile`) using **PyInstaller**, plus an
optional Windows installer using **Inno Setup 6**.

## How frozen builds differ from running from source

All environment-sensitive paths are centralized in
`fotoalbum/application/runtime_paths.py`:

| Purpose | Running from source | Frozen `.exe` (`sys.frozen`) |
| --- | --- | --- |
| Read-only resources (`locales/`, `Fotoalbum-Hilfe.html`, `Fotoalbum-Help.html`, `assets/fotoalbum.ico`, `assets/models/face_detection_yunet_2023mar.onnx`) | Repository root | `sys._MEIPASS` (or executable folder fallback) |
| Default writable data directory (`catalog.sqlite3`, `thumbnails.sqlite3`, `database_location.json`) | `<repo>/data` | `%LOCALAPPDATA%\Fotoalbum\data` on Windows (`~/.fotoalbum/data` elsewhere) |
| Unhandled error / crash logs | `data/fotoalbum-error.log`, `data/fotoalbum-crash.log` | `%LOCALAPPDATA%\Fotoalbum\data\fotoalbum-*.log` |

Why this matters:

- In `--onefile` mode, `sys._MEIPASS` points to a temporary folder that is
  deleted when the app exits. User databases must never be written there.
- In `--onedir` mode installed under `C:\Program Files\`, the installation
  directory is read-only for standard Windows users.
- In `main.py`, `multiprocessing.freeze_support()` is called on startup, the
  Windows taskbar AppUserModelID is set to `tengleder.Fotoalbum`, and the
  bundled `assets/fotoalbum.ico` icon is applied to `QApplication`.

## Why `QtWebEngine` is excluded

`packaging/fotoalbum.spec` intentionally excludes `PySide6.QtWebEngine*`,
`QtPdf*`, `Qt3D*`, `QtQuick*`, `QtQml*`, `QtMultimedia*`, and other unused Qt
modules (plus development tools such as `pytest`, `mypy`, `ruff`, and `mkdocs`).

- This keeps the Windows bundle lean and fast to start instead of bundling
  hundreds of megabytes of Chromium binaries and `QtWebEngineProcess.exe`.
- `HtmlHelpDialog` (`fotoalbum/ui/help_dialog.py`) automatically falls back to
  Qt's built-in `QTextBrowser` when `QtWebEngineWidgets` is absent and keeps
  the **Open in browser** (`Im Browser öffnen`) button for full browser
  rendering.

## Bundled HEIC libraries

`pillow-heif` adds the native libraries libheif, libde265, and x265. Their
licenses are compatible with GPL-3.0-or-later; `THIRD_PARTY_NOTICES.md` and the
license files of `pillow-heif` are part of every bundle.

## Prerequisites

Install the optional build dependency (`pyinstaller`) into the existing
virtual environment:

```powershell
K:\Fotoalbum\.venv\Scripts\python.exe -m pip install --retries 0 -r requirements-build.txt
```

> Note: On machines where `C:\ProgramData\pip\pip.ini` configures an
> unreachable extra index URL, `--retries 0` avoids long pip retry stalls.

Check that all build inputs (spec file, icon, license, locale JSONs, offline
help HTML, and version metadata) are ready without invoking PyInstaller:

```powershell
K:\Fotoalbum\.venv\Scripts\python.exe scripts\build_exe.py --check-only
```

## Regenerating the application icon

The icon assets live under `assets/` (`fotoalbum.png` 256×256 and multi-size
`fotoalbum.ico` with 16, 24, 32, 48, 64, 128, and 256 px entries). To
regenerate them from Pillow vector drawing code:

```powershell
K:\Fotoalbum\.venv\Scripts\python.exe scripts\generate_app_icon.py
```

## Building `Fotoalbum.exe`

`scripts/build_exe.py` reads `__version__` from `fotoalbum/__init__.py`,
generates `build/version_info.txt` for Windows Explorer file properties, and
runs `packaging/fotoalbum.spec`.

### Recommended: `--onedir` (fastest startup, required for installer)

```powershell
K:\Fotoalbum\.venv\Scripts\python.exe scripts\build_exe.py --mode onedir
```

Output: `dist\Fotoalbum\Fotoalbum.exe` (keep all sibling files in
`dist\Fotoalbum\` together).

### Portable: `--onefile` (single executable)

```powershell
K:\Fotoalbum\.venv\Scripts\python.exe scripts\build_exe.py --mode onefile
```

Output: `dist\onefile\Fotoalbum.exe`.

### Build both modes (clean rebuild)

```powershell
K:\Fotoalbum\.venv\Scripts\python.exe scripts\build_exe.py --mode both --clean
```

Pass `--skip-help` only if you intentionally do not want to require
`Fotoalbum-Hilfe.html` and `Fotoalbum-Help.html`.

## Optional: Building a Windows installer (Inno Setup 6)

After building `--mode onedir`, you can compile `packaging/fotoalbum.iss` with
[Inno Setup 6](https://jrsoftware.org/isinfo.php) (`ISCC.exe`):

```powershell
iscc packaging\fotoalbum.iss
```

Output: `dist\installer\Fotoalbum-<version>-Setup.exe`. The version comes from
`#define AppVersion` in the script and can be overridden with
`/DAppVersion=<version>`.

The installer:

- Defaults to **German** with **English** available as a second installer
  language.
- Displays the GNU GPL v3.0 `LICENSE`.
- Supports per-user installation by default (`PrivilegesRequired=lowest`) and
  allows switching to system-wide install via dialog.
- Creates Start Menu entries and an optional unchecked Desktop shortcut.

## Smoke-test checklist for a freshly built EXE

Before sharing a built `.exe` or installer, verify on Windows (ideally also in
a clean folder or Windows Sandbox):

1. Launch `Fotoalbum.exe` — confirm no console window flashes and the custom
   Fotoalbum icon appears in the window title bar and taskbar.
2. Verify the version number in the window title and in Windows Explorer
   **Properties → Details**.
3. Switch languages live between **Deutsch** and **English** under
   **Settings / Einstellungen**.
4. Open **Help / Hilfe** — verify `Fotoalbum-Hilfe.html` opens in German and
   `Fotoalbum-Help.html` opens automatically after switching to English, both
   via `QTextBrowser` with **Open in browser / Im Browser öffnen** working.
5. Confirm default database files are created under
   `%LOCALAPPDATA%\Fotoalbum\data\` (not inside the install folder or temp
   directory).
6. Add a small test picture folder (such as a copy of `assets/demo_pictures/`), run **Load pictures**, scroll thumbnails,
   open a single photo, create/export an album, test **People / Personen** face
   scanning (bundled YuNet ONNX model), and test **Backup & Restore** on
   synthetic test data.
7. Click **Close / Beenden** and verify the process exits cleanly. Under
   `%LOCALAPPDATA%\Fotoalbum\data\` there must be no `fotoalbum-error.log`, and
   `fotoalbum-crash.log` must be empty.
