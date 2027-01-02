import httpx
import pytest

import db
from worker import github
from worker import main as worker


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    db.init()


def extracted(*items):
    save_id = db.add_save("https://www.instagram.com/reel/abc/", "instagram", None)
    rows = [{"kind": "tool", "url": None, **item} for item in items]
    db.save_extraction(save_id, "d", [], "Learning", rows)
    db.set_status(save_id, "extracted")
    return save_id


def fake_github(monkeypatch, status=200, body=None):
    asked = []

    def get(url, **kwargs):
        asked.append(url)
        if status is None:
            raise httpx.ConnectError("offline")
        return httpx.Response(status, json=body or {}, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx, "get", get)
    return asked


@pytest.mark.parametrize(
    "item",
    [
        {"name": "motion", "url": "https://github.com/motiondivision/motion.git"},
        {"name": "motiondivision/motion", "kind": "repo"},
    ],
)
def test_a_repo_gets_its_details(monkeypatch, item):
    body = {
        "stargazers_count": 5,
        "pushed_at": "2026-12-01T00:00:00Z",
        "license": {"spdx_id": "MIT"},
    }
    asked = fake_github(monkeypatch, body=body)
    save_id = extracted(item)
    worker.process_next()
    [row] = db.get_items(save_id)
    assert (row["stars"], row["last_commit"], row["license"]) == (5, "2026-12-01T00:00:00Z", "MIT")
    assert asked == ["https://api.github.com/repos/motiondivision/motion"]
    assert db.get_save(save_id)["status"] == "ready"


def test_a_repo_that_does_not_exist_is_dropped(monkeypatch):
    fake_github(monkeypatch, status=404)
    save_id = extracted({"name": "a/b", "kind": "repo"})
    worker.process_next()
    assert db.get_items(save_id) == []
    assert db.get_save(save_id)["status"] == "ready"


@pytest.mark.parametrize("status", [403, 429, 500, None])
def test_an_outage_keeps_the_item_with_blank_details(monkeypatch, status):
    fake_github(monkeypatch, status=status)
    save_id = extracted({"name": "a/b", "kind": "repo"})
    worker.process_next()
    [row] = db.get_items(save_id)
    assert row["stars"] is None
    assert db.get_save(save_id)["status"] == "ready"


@pytest.mark.parametrize(
    "item",
    [
        {"name": "Next.js/React", "kind": "framework"},
        {"name": "site", "kind": "site", "url": "https://example.com/a/b"},
        {"name": "topics", "url": "https://github.com/topics/react"},
        {"name": "group/project", "kind": "repo", "url": "https://gitlab.com/group/project"},
        {"name": "org/model", "kind": "repo", "url": "huggingface.co/org/model"},
    ],
)
def test_things_that_are_not_repos_are_never_looked_up(monkeypatch, item):
    asked = fake_github(monkeypatch)
    save_id = extracted(item)
    worker.process_next()
    assert asked == []
    assert len(db.get_items(save_id)) == 1


@pytest.mark.live
def test_real_github_returns_repo_details():
    found = github.details("pallets/flask")
    assert found["stars"] > 1000
    assert found["license"] == "BSD-3-Clause"
    assert found["last_commit"].startswith("20")


@pytest.mark.live
def test_real_github_reports_a_missing_repo():
    with pytest.raises(github.NotFound):
        github.details("pallets/this-repo-does-not-exist-8d1f")
