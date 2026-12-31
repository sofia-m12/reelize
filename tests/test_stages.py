import subprocess

import pytest

import db
import storage
from worker import main as worker
from worker import transcribe


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    db.init()
    return tmp_path


def downloaded(*files):
    save_id = db.add_save("https://www.instagram.com/reel/abc/", "instagram", None)
    db.set_status(save_id, "downloaded")
    for name in files:
        path = storage.media_dir() / name.format(id=save_id)
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(b"data")
    return save_id


def fake_whisper(monkeypatch, result=lambda path: f"words from {path.name}"):
    monkeypatch.setattr(worker.transcribe, "transcribe", result)


def test_downloaded_video_is_transcribed(monkeypatch):
    fake_whisper(monkeypatch)
    save_id = downloaded("{id}.mp4")
    worker.process_next()
    assert db.get_save(save_id)["status"] == "transcribed"
    assert db.get_text(save_id, "transcript") == "words from 1.mp4"


def test_slideshow_transcribes_only_its_videos(monkeypatch):
    fake_whisper(monkeypatch)
    save_id = downloaded("{id}/01.jpg", "{id}/02.mp4", "{id}/03.mp4")
    worker.process_next()
    assert db.get_text(save_id, "transcript") == "words from 02.mp4\nwords from 03.mp4"


def test_photos_advance_without_a_transcript(monkeypatch):
    fake_whisper(monkeypatch)
    save_id = downloaded("{id}/01.jpg")
    worker.process_next()
    assert db.get_save(save_id)["status"] == "transcribed"
    assert db.get_text(save_id, "transcript") is None


def test_transcription_error_fails_the_save(monkeypatch):
    def boom(path):
        raise RuntimeError("bad audio")

    fake_whisper(monkeypatch, boom)
    save_id = downloaded("{id}.mp4")
    worker.process_next()
    save = db.get_save(save_id)
    assert (save["status"], save["error"]) == ("failed", "bad audio")


def test_video_without_an_audio_track_has_an_empty_transcript(data_dir):
    clip = data_dir / "silent.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=red:s=64x64:d=1", str(clip)],
        check=True,
    )
    assert transcribe.transcribe(clip) == ""
