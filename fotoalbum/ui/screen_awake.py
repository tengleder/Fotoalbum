"""Keep the screen switched on while a full-screen slideshow is playing."""

from __future__ import annotations

import ctypes
import sys

_ES_CONTINUOUS = 0x80000000
_ES_SYSTEM_REQUIRED = 0x00000001
_ES_DISPLAY_REQUIRED = 0x00000002


def keep_screen_on(active: bool) -> None:
    """Prevent the screen from switching off, or return to the Windows settings.

    Windows ends the request automatically when the program exits. Other operating
    systems keep their normal behavior.
    """
    if sys.platform == "win32":
        flags = _ES_CONTINUOUS
        if active:
            flags |= _ES_SYSTEM_REQUIRED | _ES_DISPLAY_REQUIRED
        ctypes.windll.kernel32.SetThreadExecutionState(ctypes.c_uint(flags))
