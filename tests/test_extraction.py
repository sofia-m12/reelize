import json
import subprocess
from pathlib import Path

import httpx
import pytest

import db
import storage
from worker import main as worker
from worker import model

EXTRACTION = {
    "description": "An animated card",
    "collection": "UI components",
    "tags": ["react", "css", "cards", "hover", "extra"],
    "items": [
        {"name": "motion", "kind": "library", "url": None, "role": "recommended"},
        {"name": "Chrome", "kind": "tool", "url": None, "role": "shown_in_screenshot"},
    ],
}


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setattr(worker, "paused_until", 0)
    db.init()
    return tmp_path


def reply(content, status=200):
    body = {"choices": [{"message": {"content": content}}]}
    return httpx.Response(status, json=body, request=httpx.Request("POST", "http://test"))


def fake_model(monkeypatch, *replies):
    requests = []
    queue = list(replies)

    def post(url, **kwargs):
        requests.append(kwargs["json"])
        return queue.pop(0)

    monkeypatch.setattr(httpx, "post", post)
    return requests


def transcribed(*files):
    save_id = db.add_save("https://www.instagram.com/p/abc/", "instagram", None)
    db.set_status(save_id, "transcribed")
    folder = storage.media_dir() / str(save_id)
    folder.mkdir()
    for name in files:
        (folder / name).write_bytes(b"\xff\xd8data")
    return save_id


def good():
    return [reply("const card = 1"), reply(json.dumps(EXTRACTION))]


def test_a_transcribed_save_is_extracted(monkeypatch):
    requests = fake_model(monkeypatch, *good())
    save_id = transcribed("01.jpg", "02.jpg")
    db.add_text(save_id, "caption", "my caption")
    worker.process_next()

    save = db.get_save(save_id)
    assert (save["status"], save["summary"]) == ("extracted", "An animated card")
    assert json.loads(save["tags"]) == ["react", "css", "cards", "hover"]
    assert db.get_collection(save_id) == "UI components"
    assert [(i["name"], i["kind"]) for i in db.get_items(save_id)] == [("motion", "library")]
    assert db.get_text(save_id, "screen") == "const card = 1"
    assert str(requests[0]).count("data:image/jpeg;base64,") == 2
    assert "my caption" in str(requests[1]) and "const card = 1" in str(requests[1])


def test_video_frames_are_sent_and_a_thumbnail_is_kept(monkeypatch, data_dir):
    requests = fake_model(monkeypatch, *good())
    save_id = transcribed()
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=red:s=64x64:d=2",
         str(storage.media_dir() / str(save_id) / "01.mp4")],
        check=True,
    )
    worker.process_next()
    assert str(requests[0]).count("data:image/jpeg;base64,") == 1
    assert (data_dir / "thumbnails" / f"{save_id}.jpg").stat().st_size > 0


def test_an_unknown_collection_is_left_unsorted(monkeypatch):
    fake_model(monkeypatch, reply(""), reply(json.dumps({**EXTRACTION, "collection": "Cats"})))
    save_id = transcribed("01.jpg")
    worker.process_next()
    assert db.get_save(save_id)["status"] == "extracted"
    assert db.get_collection(save_id) is None


def test_output_that_does_not_match_fails_the_save(monkeypatch):
    fake_model(monkeypatch, reply("text"), reply('{"description": 1}'))
    save_id = transcribed("01.jpg")
    worker.process_next()
    assert db.get_save(save_id)["status"] == "failed"


def test_rate_limit_waits_without_failing_or_rereading_the_screen(monkeypatch):
    requests = fake_model(
        monkeypatch, reply("text"), reply("", 429), reply(json.dumps(EXTRACTION))
    )
    save_id = transcribed("01.jpg")
    worker.process_next()
    save = db.get_save(save_id)
    assert save["status"] == "transcribed"
    assert "429" in save["error"]

    assert worker.process_next() is False
    assert len(requests) == 2

    monkeypatch.setattr(worker, "paused_until", 0)
    worker.process_next()
    save = db.get_save(save_id)
    assert (save["status"], save["error"]) == ("extracted", None)
    assert len(requests) == 3


def test_a_missing_key_waits_without_failing(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "")
    save_id = transcribed("01.jpg")
    worker.process_next()
    assert db.get_save(save_id)["status"] == "transcribed"


def test_a_long_slideshow_is_read_in_batches_without_dropping_slides(monkeypatch):
    requests = fake_model(
        monkeypatch, reply("first"), reply("second"), reply(json.dumps(EXTRACTION))
    )
    save_id = transcribed(*(f"{n:02d}.jpg" for n in range(1, 15)))
    worker.process_next()

    sent = [str(r).count("data:image/jpeg;base64,") for r in requests[:2]]
    assert sent == [12, 2]
    assert db.get_text(save_id, "screen") == "first\nsecond"


@pytest.mark.live
def test_real_model_reads_text_from_an_image():
    image = Path(__file__).parent / "fixtures" / "screen.jpg"
    assert "pallets/flask" in model.read_screen([image.read_bytes()]).lower()


@pytest.mark.live
def test_real_model_returns_the_expected_shape():
    texts = {"caption": "Use the motion library to animate React cards", "screen": None}
    found = model.extract(texts, db.collection_names())
    assert found.collection in [*db.collection_names(), "Unsorted"]
    assert any("motion" in item.name.lower() for item in found.items)


@pytest.mark.live
def test_real_model_invents_no_items():
    texts = {"caption": "Three habits that make your UI feel faster"}
    assert model.extract(texts, db.collection_names()).items == []


def test_a_save_waiting_for_the_model_shows_the_error(monkeypatch):
    def unavailable(*args, **kwargs):
        raise model.ModelUnavailable("both models are busy")

    monkeypatch.setattr(model, "complete", unavailable)
    monkeypatch.setattr(worker, "paused_until", 0)
    save_id = transcribed("01.jpg")
    worker.process_next()

    save = db.get_save(save_id)
    assert (save["status"], save["error"]) == ("transcribed", "both models are busy")


def test_a_save_that_keeps_waiting_does_not_block_the_next_one(monkeypatch):
    fake_model(monkeypatch, reply("", 503), *good())
    monkeypatch.setattr(worker, "paused_until", 0)
    stuck = transcribed("01.jpg")
    healthy = transcribed("01.jpg")
    worker.process_next()

    monkeypatch.setattr(worker, "paused_until", 0)
    worker.process_next()
    assert db.get_save(healthy)["status"] == "extracted"
    assert db.get_save(stuck)["status"] == "transcribed"


@pytest.mark.live
def test_real_model_skips_names_from_a_shown_websites_menus():
    screen = (
        "JSON Crack\njsoncrack.com\nVS Code\nChrome\nEmbed\nOpen Source\nUpgrade\n"
        "Editor\nGitHub\n44,609\nVisualize JSON into interactive graphs\nGo to Editor\n"
        "Turns messy JSON into a graph that's easy to read"
    )
    texts = {"caption": "Some websites I wish I knew sooner", "screen": screen}
    found = model.extract(texts, db.collection_names())
    assert [item.name.lower().replace(" ", "") for item in found.items] == ["jsoncrack"]


@pytest.mark.live
def test_real_model_skips_names_from_a_shown_websites_menus():
    screen = (
        "JSON Crack\njsoncrack.com\nVS Code\nChrome\nEmbed\nOpen Source\nUpgrade\n"
        "Editor\nGitHub\n44,609\nVisualize JSON into interactive graphs\nGo to Editor\n"
        "Turns messy JSON into a graph that's easy to read"
    )
    texts = {"caption": "Some websites I wish I knew sooner", "screen": screen}
    found = model.extract(texts, db.collection_names())
    assert [item.name.lower().replace(" ", "") for item in found.items] == ["jsoncrack"]
