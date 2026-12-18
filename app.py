"""Vercel giriş noktası: web sitesi, API ve Telegram webhook'u tek fonksiyonda çalışır."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from auratefy.api import app  # noqa: E402,F401
