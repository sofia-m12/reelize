import pytest
from fastapi.testclient import TestClient

import db
from api.main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("SAVE_TOKEN", "secret")
    with TestClient(app) as client:
        yield client


def post(client, url, token="secret"):
    return client.post("/save", json={"url": url}, headers={"X-Token": token})


@pytest.mark.parametrize("token", ["", "wrong"])
def test_a_bad_token_is_refused(client, token):
    assert post(client, "https://youtu.be/abc", token).status_code == 401
    assert db.get_save(1) is None


def test_a_valid_link_is_queued(client):
    response = post(client, "https://youtu.be/abc")
    assert response.json() == {"id": 1, "status": "queued"}
    save = db.get_save(1)
    assert (save["status"], save["source"]) == ("queued", "youtube")


def test_a_link_without_a_scheme_says_so(client):
    response = post(client, "youtu.be/abc")
    assert response.status_code == 422
    assert "missing http:// or https://" in response.text
