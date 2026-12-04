"""The Ryagram mark for the desktop app's own page (walk 5 finding A1, CONNECT 12-03): the tab icon and the logo beside the name.
It is the 128 px frame of the site icon (favicon.ico at the root of the site, SHA-256 of the file starts 24a3e60f5c9dc59c), byte for byte, no redraw; tests/test_app_icon.py compares it with that file when the file is beside the tests.
Standard library only; nothing here reads a file or the network.
"""
from __future__ import annotations

import base64

PNG_128_SHA256 = "2990c6d93c3585926ec64c6678a74f3b744cdd83aa042351bfc8d238f4d2511b"
_PNG_128_B64 = (
    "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"
)


def png() -> bytes:
    return base64.b64decode("".join(_PNG_128_B64))
