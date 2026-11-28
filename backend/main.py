"""
Cinemor Backend Entry Point.

This file allows the Story Service to be started directly
from the backend root directory.

Command:

    py -3.10 -m uvicorn main:app --reload
"""

import sys
from pathlib import Path

# ============================================================
# Backend Paths
# ============================================================

BACKEND_ROOT = Path(__file__).resolve().parent

STORY_SERVICE_PATH = (
    BACKEND_ROOT
    / "services"
    / "story-service"
)

# Make the Story Service importable from the backend root.
if str(STORY_SERVICE_PATH) not in sys.path:
    sys.path.insert(
        0,
        str(STORY_SERVICE_PATH),
    )


# ============================================================
# Story Service Application
# ============================================================

from app.main import app  # noqa: E402


# ============================================================
# CORS
# ============================================================
#
# Configured once, in app/main.py (from CORS_ALLOW_ORIGINS), so it is the same
# whether the server is started as main:app or app.main:app.
#


# ============================================================
# Public Export
# ============================================================

__all__ = [
    "app",
]