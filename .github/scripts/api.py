from pathlib import Path
from unittest.mock import patch

from litestar.testing import TestClient

from codex_harness.api import application
from codex_harness.api.browser_session import BrowserSession
from codex_harness.desktop.panel_browser import PanelBrowser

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
    assert client.get("/agent/status").status_code == 401
    assert (
        client.post("/permissions/read", json={"workspace": "global"}).status_code
        == 401
    )
    assert client.post("/skills/list", json={"workspace": "global"}).status_code == 401
    assert client.post("/mcp/read", json={"workspace": "global"}).status_code == 401
    assert client.post("/mcp/catalog", json={"workspace": "global"}).status_code == 401
    assert client.get("/account").status_code == 401
    directory = {"path": str(root), "confirmed": True}
    assert client.post("/projects/pick-directory", json={}).status_code == 401
    assert client.post("/projects/connect", json=directory).status_code == 401
    assert client.post("/usage/report", json={}).status_code == 401
    assert client.post("/resources", json={}).status_code == 401
    assert (
        client.post("/application/window", json={"workspace": "global"}).status_code
        == 401
    )
    login = client.post("/session", json={"token": session.token})
    client.headers["X-Project"] = login.json()["project_id"]
    for path in ("/mcp/reload", "/mcp/auth"):
        payload = {"workspace": "global", "confirmed": 1}
        if path.endswith("auth"):
            payload.update({"server": "fixture", "operation": "login"})
        assert client.post(path, json=payload).status_code == 422
    assert (
        client.post(
            "/permissions/apply",
            json={
                "workspace": "global",
                "values": {},
                "revision": "0" * 64,
                "confirmed": 1,
            },
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/skills/configure",
            json={
                "workspace": "global",
                "path": "/unknown",
                "enabled": False,
                "confirmed": 1,
            },
        ).status_code
        == 422
    )
    first_url = session.launch_url()
    second_url = session.launch_url()
    for url in (first_url, second_url):
        token = url.partition("token=")[2]
        assert client.post("/session", json={"token": token}).status_code == 200
        assert client.post("/session", json={"token": token}).status_code == 401
    with patch.object(PanelBrowser, "open_app", return_value=True) as opened:
        scope_id = client.headers["X-Project"]
        assert client.post(
            "/application/window", json={"workspace": scope_id}
        ).json() == {"opened": True}
        assert "workspace=" + scope_id in opened.call_args.args[0]
        assert (
            client.post("/application/window", json={"workspace": "global"}).status_code
            == 422
        )
        assert opened.call_count == 1
    assert client.post("/projects/pick-directory", json={}).status_code == 403
    assert client.post("/projects/connect", json=directory).status_code == 403
    assert client.get("/account").status_code == 403
    assert client.get("/account/usage").status_code == 403
    for _ in range(2):
        reset = client.post("/account/reset/preview", json={"creditId": None})
        assert reset.status_code == 403
    assert client.post("/usage/report", json={"include_unknown": 1}).status_code == 422
    draft = client.get("/projects/current").json()["draft"]
    assert len(client.get("/profiles").json()) == 3
    preview = client.post("/installation/preview", json=draft).json()
    assert "hooks" in preview["required_actions"]
    save = {
        "id": preview["id"],
        "action": "save",
        "confirmed": True,
        "allow_execution": False,
        "confirm_python": False,
    }
    assert (
        client.post("/installation/apply", json=save).json()["pending_draft"] == draft
    )
    assert client.post("/installation/apply", json=save).status_code == 409
    assert not (root / ".codex").exists()
    assert client.post("/installation/discard", json={}).json()["pending_draft"] is None
    scope = {"workspace": client.headers["X-Project"]}
    assert not client.post("/memory/workspace", json=scope).json()["enabled"]
    client.post("/memory/workspace", json=scope | {"enabled": True})
    assert client.post("/memory/workspace", json=scope).json()["enabled"]
    notes = {"text": "Use the existing project style."}
    assert client.post("/memory/notes", json=scope | notes).json() == notes
    assert client.post("/memory/notes", json=scope).json() == notes
    assert client.post("/memory/notes", json={"workspace": "global"}).status_code == 422
    assert client.post("/resources", json={}).json()["free"] >= 0
    assert client.post("/storage", json=scope).status_code == 200
    assert client.post("/storage", json={"workspace": "global"}).status_code == 422
    assert (
        client.post("/storage/preview", json=scope | {"keys": ["main.py"]}).status_code
        == 422
    )
    assert (
        client.post(
            "/storage/remove", json=scope | {"key": "x", "confirmed": False}
        ).status_code
        == 422
    )
    assert (root / "main.py").exists()
