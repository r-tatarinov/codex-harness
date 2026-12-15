from pathlib import Path

from litestar.testing import TestClient

from codex_harness.api import application
from codex_harness.api.access import BrowserSession

root = Path.home() / "project"
root.mkdir()
(root / "main.py").touch()
session = BrowserSession(Path.home() / "ui", 8765, "ui")
static = Path(application.__file__).with_name("static")
app = application.create_app(root, session, static)
origin = f"http://{session.host}"
with TestClient(app, base_url=origin) as client:
    for path in ("/", "/manifest.webmanifest", "/sw.js"):
        assert client.get(path).status_code == 200
    for path in ("/schema", "/docs", "/openapi.json"):
        assert client.get(path).status_code == 404
    client.headers.update({"Origin": origin, "X-Harness": "1"})
    assert client.get("/session").status_code == 401
    login = client.post("/session", json={"token": session.token})
    client.headers["X-Project"] = login.json()["project_id"]
    draft = client.get("/projects/current").json()["draft"]
    assert len(client.get("/profiles").json()) == 3
    assert client.post("/installation/preview", json=draft).status_code == 200
    assert not (root / ".codex").exists()
