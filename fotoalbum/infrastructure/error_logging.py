"""Lazy error and crash logging hooks safe for GUI runs under ``pythonw.exe``."""

from __future__ import annotations

import contextlib
import faulthandler
import sys
import threading
import traceback
from datetime import datetime
from pathlib import Path
from types import TracebackType
from typing import IO


def install_error_logging(log_dir: Path) -> IO[str] | None:
    """Install lazy exception hooks and ``faulthandler`` for ``pythonw.exe``."""
    error_log = log_dir / "fotoalbum-error.log"

    def _write_exception(
        prefix: str,
        exc_type: type[BaseException],
        exc_value: BaseException,
        exc_tb: TracebackType | None,
    ) -> None:
        if issubclass(exc_type, KeyboardInterrupt):
            return
        with contextlib.suppress(OSError):
            log_dir.mkdir(parents=True, exist_ok=True)
            timestamp = datetime.now().isoformat(timespec="seconds")
            with error_log.open("a", encoding="utf-8") as handle:
                handle.write(f"\n[{timestamp}] {prefix}\n")
                traceback.print_exception(exc_type, exc_value, exc_tb, file=handle)

    prev_excepthook = sys.excepthook

    def _handle_excepthook(
        exc_type: type[BaseException],
        exc_value: BaseException,
        exc_tb: TracebackType | None,
    ) -> None:
        _write_exception("Unhandled exception", exc_type, exc_value, exc_tb)
        if sys.stderr is not None:
            prev_excepthook(exc_type, exc_value, exc_tb)

    sys.excepthook = _handle_excepthook
    prev_thread_hook = threading.excepthook

    def _handle_thread_hook(args: threading.ExceptHookArgs) -> None:
        if args.exc_value is not None:
            name = args.thread.name if args.thread is not None else "unknown"
            _write_exception(
                f"Unhandled thread exception ({name})",
                args.exc_type,
                args.exc_value,
                args.exc_traceback,
            )
        if sys.stderr is not None:
            prev_thread_hook(args)

    threading.excepthook = _handle_thread_hook
    if sys.stderr is not None:
        return None
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
        crash_handle = (log_dir / "fotoalbum-crash.log").open("a", encoding="utf-8")
        faulthandler.enable(file=crash_handle)
        return crash_handle
    except OSError:
        return None
