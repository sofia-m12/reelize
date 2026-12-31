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


def models_dir() -> Path:
    path = data_dir() / "models"
    path.mkdir(exist_ok=True)
    return path


def media_of(save_id: int) -> tuple[list[Path], list[Path]]:
    folder = media_dir() / str(save_id)
    files = folder.iterdir() if folder.is_dir() else media_dir().glob(f"{save_id}.*")
    files = sorted(f for f in files if f.suffix != ".part")
    videos = [f for f in files if f.suffix in VIDEO_SUFFIXES]
    images = [f for f in files if f.suffix not in VIDEO_SUFFIXES]
    return videos, images


def read_bytes(path: Path) -> bytes:
    return path.read_bytes()


def save_thumbnail(save_id: int, image: Path) -> None:
    folder = data_dir() / "thumbnails"
    folder.mkdir(exist_ok=True)
    shutil.copyfile(image, folder / f"{save_id}.jpg")


@contextmanager
def work_dir():
    with tempfile.TemporaryDirectory() as tmp:
        yield Path(tmp)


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


def slide_files(folder: Path, number: int) -> list[Path]:
    return [f for f in folder.glob(f"{number:02d}.*") if f.suffix != ".part"]


def delete_files(paths: list[Path]) -> None:
    for path in paths:
        path.unlink()


def use_jpg_suffix(image: Path) -> None:
    if image.read_bytes()[:2] == b"\xff\xd8":
        image.rename(image.with_suffix(".jpg"))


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
