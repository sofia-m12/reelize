import json
import logging
import subprocess
import time
from pathlib import Path
from urllib.parse import urlsplit

import db
import storage
from worker import transcribe

POLL_SECONDS = 2
TIMEOUT_SECONDS = 120

log = logging.getLogger("worker")


def run(command: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(command, capture_output=True, text=True, timeout=TIMEOUT_SECONDS)


def error_of(result: subprocess.CompletedProcess) -> str:
    errors = [line for line in result.stderr.splitlines() if line.startswith("ERROR")]
    return "\n".join(errors) or result.stderr[-1000:]


def find_slides(url: str, source: str, info: dict) -> list[dict] | None:
    entries = info.get("entries")
    if source != "instagram":
        if entries is not None:
            raise RuntimeError("Playlists are not supported")
        return None
    if entries is not None:
        return list(entries)
    if info.get("formats") or info.get("url"):
        return None
    if urlsplit(url).path.startswith(("/reel/", "/reels/")):
        raise RuntimeError("No video found in this reel")
    return [info]


def download(save_id: int, url: str, source: str) -> str | None:
    with storage.cookies_copy() as cookies:
        if source == "instagram" and cookies is None:
            raise RuntimeError(
                "cookies.txt is missing or empty: export your Instagram cookies "
                "to it, then run docker compose restart worker"
            )
        command = ["yt-dlp", "--no-playlist", "--no-progress", "-S", "res:1080"]
        if source == "instagram":
            command.append("--ignore-no-formats-error")
        if cookies:
            command += ["--cookies", str(cookies)]
        probe = run(command + ["-J", "--", url])
        if probe.returncode != 0:
            raise RuntimeError(error_of(probe))
        info = json.loads(probe.stdout)
        slides = find_slides(url, source, info)
        if any(s.get("duration") and not s.get("formats") for s in slides or []):
            raise RuntimeError("Instagram returned a video with no downloadable formats")
        with storage.temp_file(probe.stdout) as info_file:
            command += [
                "--load-info-json", str(info_file),
                "--no-clean-info-json",
                "--force-overwrites",
                "--merge-output-format", "mp4",
            ]
            if slides is None:
                download_video(save_id, command)
            else:
                download_slides(save_id, command, slides)
    return info.get("description")


def download_video(save_id: int, command: list[str]) -> None:
    result = run(command + ["-o", storage.video_template(save_id)])
    if result.returncode != 0:
        raise RuntimeError(error_of(result))
    if not storage.has_video(save_id):
        raise RuntimeError("yt-dlp finished but saved no video")


def finish_slides(folder: Path, is_video: list[bool]) -> list[int]:
    missing = []
    for number, video in enumerate(is_video, 1):
        files = storage.slide_files(folder, number)
        merged = [f for f in files if f.name == f"{number:02d}.mp4"]
        images = [f for f in files if f.suffix not in storage.VIDEO_SUFFIXES]
        if not (merged if video else images):
            missing.append(number)
        elif video:
            storage.delete_files([f for f in files if f not in merged])
        else:
            storage.use_jpg_suffix(images[0])
    return missing


def download_slides(save_id: int, command: list[str], slides: list[dict]) -> None:
    folder = storage.new_slides_dir(save_id)
    name = "%(playlist_index)02d" if len(slides) > 1 else "01"
    result = run(command + ["--write-thumbnail", "-o", storage.slide_template(folder, name)])
    missing = finish_slides(folder, [bool(s.get("formats")) for s in slides])
    if missing or not slides:
        raise RuntimeError(f"Missing slides {missing}: {error_of(result)}")


def transcribe_save(save) -> None:
    videos, _ = storage.media_of(save["id"])
    if videos:
        text = "\n".join(transcribe.transcribe(video) for video in videos).strip()
        db.add_text(save["id"], "transcript", text)


STAGES = {"downloaded": (transcribe_save, "transcribed")}


def download_next() -> bool:
    save = db.claim_next_queued()
    if save is None:
        return False
    log.info("save %s: downloading %s", save["id"], save["url"])
    try:
        if caption := download(save["id"], save["url"], save["source"]):
            db.add_text(save["id"], "caption", caption)
    except Exception as exc:
        fail(save["id"], exc)
    else:
        advance(save["id"], "downloaded")
    return True


def run_next_stage() -> bool:
    save = db.next_with_status(list(STAGES))
    if save is None:
        return False
    stage, next_status = STAGES[save["status"]]
    try:
        stage(save)
    except Exception as exc:
        fail(save["id"], exc)
    else:
        advance(save["id"], next_status)
    return True


def advance(save_id: int, status: str) -> None:
    db.set_status(save_id, status)
    log.info("save %s: %s", save_id, status)


def fail(save_id: int, exc: Exception) -> None:
    log.error("save %s: failed: %s", save_id, exc)
    db.set_status(save_id, "failed", str(exc))


def process_next() -> bool:
    return download_next() or run_next_stage()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    db.init()
    if requeued := db.requeue_interrupted():
        log.info("requeued %s interrupted save(s)", requeued)
    log.info("waiting for saves")
    while True:
        if not process_next():
            time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    main()
