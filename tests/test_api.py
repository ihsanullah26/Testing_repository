"""HTTP tests use an isolated lab and exercise the same operations as the presenter."""
import hashlib
import importlib

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("LAB_DATA_DIR", str(tmp_path / "lab"))
    import app
    module = importlib.reload(app)
    with TestClient(module.app) as session:
        yield session


def test_distribution_bytes_match_report(client):
    for scenario in ("clean", "checksum", "key", "replay"):
        response = client.post(f"/api/scenarios/{scenario}")
        assert response.status_code == 200
        report = response.json()["report"]
        artifact = client.get("/download/artifact")
        assert artifact.status_code == 200
        assert hashlib.sha256(artifact.content).hexdigest() == report["downloaded_hash"]
        assert report["published_hash"] in client.get("/download/checksum").text
        for item in ("signature", "key"):
            public = client.get(f"/download/{item}")
            assert public.status_code == 200
            assert public.content
            assert b"PRIVATE KEY" not in public.content
    assert client.get("/download/private").status_code == 404


def test_api_state_history_and_reset(client):
    assert client.post("/api/scenarios/missing").status_code in (400, 404, 422)
    assert client.post("/api/scenarios/compromise").status_code == 200
    result = client.post("/api/verify").json()
    assert result["report"]["results"]["signature"]["status"] == "pass"
    assert result["history"]
    assert client.get("/api/state").json()["scenario"] == "compromise"
    assert client.post("/api/reset").json()["scenario"] == "clean"


def test_upload_is_inert_and_isolated(client, tmp_path):
    marker = tmp_path / "executed"
    contents = f"from pathlib import Path\nPath({str(marker)!r}).touch()\n".encode()
    before = client.get("/api/state").json()
    reply = client.post("/api/upload", files={"file": ("sample.py", contents)})
    assert reply.status_code == 200
    assert not marker.exists()
    assert reply.json()["downloaded_hash"] == hashlib.sha256(contents).hexdigest()
    after = client.get("/api/state").json()
    assert before["report"]["downloaded_hash"] == after["report"]["downloaded_hash"]


@pytest.mark.parametrize("body,status", [(b"", 400), (b"x" * (2 * 1024 * 1024 + 1), 413)])
def test_upload_limits(client, body, status):
    r = client.post("/api/upload", files={"file": ("sample.bin", body)})
    assert r.status_code == status


def test_origin_and_host_boundaries(client):
    assert client.post("/api/reset", headers={"Origin": "https://external.example"}).status_code == 403
    assert client.get("/api/state", headers={"Host": "external.example"}).status_code == 400


def test_live_signing_requires_local_policy(client, monkeypatch):
    monkeypatch.delenv("LAB_LIVE_IDENTITY", raising=False)
    assert client.post("/api/live-sign").status_code == 503
