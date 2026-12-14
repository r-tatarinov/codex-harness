import importlib.util

from .checks.config import HARNESS_ROOT
from .errors import OPERATION_ERRORS
from .startup import PanelStartup
from .ui_client import PanelClient


def activate_existing_panel() -> str | None:
    try:
        if not (HARNESS_ROOT / "ui/browser-key").is_file():
            return None
        if not all(
            importlib.util.find_spec(name)
            for name in ("litestar", "uvicorn", "pydantic")
        ):
            return None
        startup = PanelStartup()
        if not startup.enabled:
            return None
        startup.configure()
        client = PanelClient(startup.port)
        client.listen()
    except OPERATION_ERRORS as exc:
        return f"UI activation unavailable: {exc}"
    return None
