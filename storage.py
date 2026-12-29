"""All file I/O. Every path is built from DATA_DIR (v1: Supabase Storage or R2)."""

import os
import shutil
import tempfile
from contextlib import contextmanager
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

COOKIES_FILE = Path("/cookies.txt")


def data_dir() -> Path:
    path = Path(os.environ.get("DATA_DIR", "/data"))
    path.mkdir(parents=True, exist_ok=True)
    return path


def db_path() -> Path:
    return data_dir() / "reelize.db"


def media_dir() -> Path:
    path = data_dir() / "media"
    path.mkdir(exist_ok=True)
    return path


@contextmanager
def cookies_copy():
    """Yield a writable copy of the cookies file, or None if there are no cookies.

    yt-dlp saves the cookie jar back on exit, which fails on the read-only mount.
    """
    if not COOKIES_FILE.is_file() or COOKIES_FILE.stat().st_size == 0:
        yield None
        return
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "cookies.txt"
        shutil.copyfile(COOKIES_FILE, copy)
        yield copy
