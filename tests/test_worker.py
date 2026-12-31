import json
import subprocess
from pathlib import Path

import pytest

import db
import storage
from worker import main as worker

POST = "https://www.instagram.com/p/abc/"
REEL = "https://www.instagram.com/reel/abc/"
VIDEO = {"formats": [{}]}
IMAGE = {"formats": []}
JPEG = b"\xff\xd8data"


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    cookies = tmp_path / "cookies.txt"
    cookies.write_text("cookie")
    monkeypatch.setattr(storage, "COOKIES_FILE", cookies)
    db.init()
    return tmp_path


def fake_ytdlp(monkeypatch, info, files=(), returncode=0, stderr=""):
    def run(command, **kwargs):
        if "-J" in command:
            return subprocess.CompletedProcess(command, 0, json.dumps(info), "")
        folder = Path(command[command.index("-o") + 1]).parent
        for name in files:
            (folder / name).write_bytes(JPEG)
        return subprocess.CompletedProcess(command, returncode, "", stderr)

    monkeypatch.setattr(worker.subprocess, "run", run)


def saved(url, source="instagram"):
    save_id = db.add_save(url, source, None)
    worker.process_next()
    return db.get_save(save_id), db.get_text(save_id, "caption")


def names(folder):
    return sorted(path.name for path in folder.iterdir())


def test_video_is_saved_with_its_caption(monkeypatch, data_dir):
    fake_ytdlp(monkeypatch, {**VIDEO, "description": "hello"}, ["1.mp4"])
    save, caption = saved(REEL)
    assert (save["status"], caption) == ("downloaded", "hello")


def test_slideshow_saves_every_image_despite_exit_code(monkeypatch, data_dir):
    info = {"entries": [IMAGE, IMAGE]}
    fake_ytdlp(monkeypatch, info, ["01.png", "02.png"], returncode=1)
    save, _ = saved(POST)
    assert save["status"] == "downloaded"
    assert names(data_dir / "media" / "1") == ["01.jpg", "02.jpg"]


def test_mixed_post_keeps_videos_and_images(monkeypatch, data_dir):
    info = {"entries": [IMAGE, VIDEO]}
    fake_ytdlp(monkeypatch, info, ["01.jpg", "02.jpg", "02.mp4"])
    saved(POST)
    assert names(data_dir / "media" / "1") == ["01.jpg", "02.mp4"]


def test_single_photo_is_a_one_slide_post(monkeypatch, data_dir):
    fake_ytdlp(monkeypatch, IMAGE, ["01.jpg"])
    save, _ = saved(POST)
    assert save["status"] == "downloaded"


@pytest.mark.parametrize(
    "info, files",
    [({"entries": [IMAGE, IMAGE]}, ["01.jpg"]), ({"entries": [VIDEO]}, ["01.jpg"])],
)
def test_missing_slide_fails_the_save(monkeypatch, info, files):
    fake_ytdlp(monkeypatch, info, files, returncode=1, stderr="ERROR: boom")
    save, caption = saved(POST)
    assert save["status"] == "failed"
    assert "boom" in save["error"]
    assert caption is None


@pytest.mark.parametrize(
    "info",
    [{**IMAGE, "duration": 12.2}, {"entries": [IMAGE, {**IMAGE, "duration": 12.2}]}],
)
def test_video_without_formats_fails(monkeypatch, info):
    fake_ytdlp(monkeypatch, info, ["01.jpg", "02.jpg"])
    save, _ = saved(POST)
    assert save["status"] == "failed"
    assert "no downloadable formats" in save["error"]


def test_reel_without_video_fails(monkeypatch):
    fake_ytdlp(monkeypatch, IMAGE)
    save, _ = saved(REEL)
    assert save["status"] == "failed"


def test_download_error_fails_the_save(monkeypatch):
    fake_ytdlp(monkeypatch, VIDEO, returncode=1, stderr="ERROR: boom")
    save, _ = saved(REEL)
    assert (save["status"], save["error"]) == ("failed", "ERROR: boom")


@pytest.mark.parametrize("content", [None, ""])
def test_instagram_without_cookies_fails_loudly(monkeypatch, data_dir, content):
    cookies = data_dir / "cookies.txt"
    cookies.unlink() if content is None else cookies.write_text(content)
    fake_ytdlp(monkeypatch, VIDEO, ["1.mp4"])
    save, _ = saved(REEL)
    assert save["status"] == "failed"
    assert "cookies.txt is missing or empty" in save["error"]


def test_other_sources_need_no_cookies(monkeypatch, data_dir):
    (data_dir / "cookies.txt").unlink()
    fake_ytdlp(monkeypatch, VIDEO, ["1.mp4"])
    save, _ = saved("https://www.youtube.com/watch?v=abc", "youtube")
    assert save["status"] == "downloaded"


@pytest.mark.live
def test_real_ytdlp_downloads_a_public_video(data_dir):
    (data_dir / "cookies.txt").unlink()
    save, _ = saved("https://www.youtube.com/watch?v=jNQXAC9IVRw", "youtube")
    assert (save["status"], save["error"]) == ("downloaded", None)
    assert (data_dir / "media" / "1.mp4").stat().st_size > 100_000
