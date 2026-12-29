"""Worker: downloads queued saves. Run as `python -m worker.main`."""

import logging
import subprocess
import time

import db
import storage

POLL_SECONDS = 2
TIMEOUT_SECONDS = 300

log = logging.getLogger("worker")


def download(save_id: int, url: str) -> None:
    """Fetch the video into DATA_DIR/media/<id>.<ext>; raise with yt-dlp's error."""
    with storage.cookies_copy() as cookies:
        command = [
            "yt-dlp",
            "--no-playlist",
            "--no-progress",
            "--force-overwrites",
            "-S", "res:1080",  # plenty to read on-screen code; skips 4K files
            "--merge-output-format", "mp4",
            "-o", str(storage.media_dir() / f"{save_id}.%(ext)s"),
        ]
        if cookies:
            command += ["--cookies", str(cookies)]
        command += ["--", url]
        result = subprocess.run(
            command, capture_output=True, text=True, timeout=TIMEOUT_SECONDS
        )
    if result.returncode != 0:
        errors = [line for line in result.stderr.splitlines() if line.startswith("ERROR")]
        raise RuntimeError("\n".join(errors) or result.stderr[-1000:])
    # yt-dlp exits 0 when it finds nothing to download, e.g. a photo post.
    if not any(storage.media_dir().glob(f"{save_id}.*")):
        raise RuntimeError("yt-dlp finished but saved no video")


def process_next() -> bool:
    save = db.claim_next_queued()
    if save is None:
        return False
    log.info("save %s: downloading %s", save["id"], save["url"])
    try:
        download(save["id"], save["url"])
    except Exception as exc:
        log.error("save %s: failed: %s", save["id"], exc)
        db.set_status(save["id"], "failed", str(exc))
    else:
        db.set_status(save["id"], "downloaded")
        log.info("save %s: downloaded", save["id"])
    return True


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
