import subprocess
from pathlib import Path

SECONDS_PER_FRAME = 2
MAX_FRAMES = 12
MAX_HEIGHT = 1280


def extract(video: Path, folder: Path) -> list[Path]:
    filters = f"fps=1/{SECONDS_PER_FRAME},mpdecimate,scale=-2:'min({MAX_HEIGHT},ih)'"
    result = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(video),
            "-vf",
            filters,
            "-fps_mode",
            "vfr",
            "-q:v",
            "3",
            str(folder / f"{video.stem}-%04d.jpg"),
        ],
        capture_output=True,
        text=True,
        timeout=120,
    )
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {result.stderr[-500:]}")
    return spread(sorted(folder.glob(f"{video.stem}-*.jpg")), MAX_FRAMES)


def spread(items: list, limit: int) -> list:
    if len(items) <= limit:
        return items
    return [items[i * len(items) // limit] for i in range(limit)]


def sharpest(images: list[Path]) -> Path:
    return max(images, key=lambda image: image.stat().st_size)
