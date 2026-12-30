from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

import db


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    db.init()


def test_two_claims_on_one_save_give_it_to_only_one():
    save_id = db.add_save("https://example.com/a", "other", None)
    barrier = Barrier(2)

    def claim(_):
        barrier.wait()
        return db.claim_next_queued()

    with ThreadPoolExecutor(2) as pool:
        claims = list(pool.map(claim, range(2)))

    assert [save["id"] for save in claims if save] == [save_id]


def test_restart_requeues_only_interrupted_downloads():
    statuses = ["downloading", "queued", "downloaded", "failed"]
    ids = [db.add_save("https://example.com/a", "other", None) for _ in statuses]
    for save_id, status in zip(ids, statuses):
        db.set_status(save_id, status)

    assert db.requeue_interrupted() == 1
    assert [db.get_save(i)["status"] for i in ids] == ["queued", "queued", "downloaded", "failed"]
