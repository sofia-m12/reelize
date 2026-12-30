import os
import shutil
import tempfile
from contextlib import contextmanager
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

COOKIES_FILE = Path("/cookies.txt")
VIDEO_SUFFIXES = {".mp4", ".webm", ".mkv", ".mov"}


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


def video_template(save_id: int) -> str:
    return str(media_dir() / f"{save_id}.%(ext)s")


def has_video(save_id: int) -> bool:
    return any(media_dir().glob(f"{save_id}.*"))


def slide_template(folder: Path, number: str) -> str:
    return str(folder / f"{number}.%(ext)s")


def new_slides_dir(save_id: int) -> Path:
    path = media_dir() / str(save_id)
    shutil.rmtree(path, ignore_errors=True)
    path.mkdir()
    return path


def finish_slides(folder: Path, is_video: list[bool]) -> list[int]:
    missing = []
    for number, video in enumerate(is_video, 1):
        files = [f for f in folder.glob(f"{number:02d}.*") if f.suffix != ".part"]
        merged = folder / f"{number:02d}.mp4"
        images = [f for f in files if f.suffix not in VIDEO_SUFFIXES]
        if not (merged in files if video else images):
            missing.append(number)
        elif video:
            for extra in files:
                if extra != merged:
                    extra.unlink()
        elif images[0].read_bytes()[:2] == b"\xff\xd8":
            images[0].rename(images[0].with_suffix(".jpg"))
    return missing


@contextmanager
def temp_file(content: str):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "info.json"
        path.write_text(content)
        yield path


@contextmanager
def cookies_copy():
    if not COOKIES_FILE.is_file() or COOKIES_FILE.stat().st_size == 0:
        yield None
        return
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "cookies.txt"
        shutil.copyfile(COOKIES_FILE, copy)
        yield copy
