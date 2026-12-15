import json
import os
import runpy
import shlex
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from codex_harness.checks.analyzers.black.adapter import BlackAdapter
from codex_harness.checks.analyzers.flake8.adapter import Flake8Adapter
from codex_harness.checks.config import HARNESS_ROOT
from codex_harness.hooks.retry_state import RetryStore


class HookSmoke:
    def __init__(self) -> None:
        self.hooks = json.loads(Path(".codex/hooks.json").read_text())["hooks"]
        self.retries = RetryStore(HARNESS_ROOT / "state", {})
        self.source = Path("probe.py")
        self.event = {
            "cwd": str(Path.cwd()),
            "session_id": "ci",
            "turn_id": "unavailable",
            "tool_name": "apply_patch",
            "tool_use_id": "edit",
            "tool_input": {
                "command": "*** Begin Patch\n*** Update File: probe.py\n@@\n-value = 1\n+value = 2\n*** End Patch"
            },
        }

    def run(self) -> None:
        self.unavailable("UserPromptSubmit")
        self.unavailable("PreToolUse")
        self.source.write_text("value = 2\n")
        self.unavailable("PostToolUse")
        self.unavailable("PostToolUse")
        self.invoke("Stop", "CHECK_UNAVAILABLE")
        request = self.retries.scope(self.event).path / "request.json"
        interrupted = json.loads(request.read_text())
        interrupted.pop("reason")
        request.write_text(json.dumps({**interrupted, "status": "processing"}))
        assert "interrupted" in self.invoke("Stop", "CHECK_UNAVAILABLE")
        self.invoke("UserPromptSubmit", "CHECK_UNAVAILABLE")
        assert json.loads(request.read_text())["input"] == interrupted["input"]
        assert self.retries.scope(self.event).load().consecutive_failed_attempts == 0
        os.environ["HARNESS_REPORT_CHECKS"] = "1"
        self.event["turn_id"] = "prepared"
        self.invoke("UserPromptSubmit", "PREPARED")
        self.invoke("PreToolUse", "PREPARED")
        self.source.write_text("value = 3\n")
        self.unavailable("PostToolUse")
        self.unavailable("Stop")
        assert self.retries.scope(self.event).load().consecutive_failed_attempts == 0
        self.event["tool_use_id"] = "regression"
        self.invoke("PreToolUse", "PREPARED")
        self.source.write_text("import os\n")
        self.unavailable("PostToolUse", "CHECK_FAILED")
        self.unavailable("PostToolUse", "CHECK_FAILED")
        self.unavailable("Stop", "CHECK_FAILED")
        scope = self.retries.scope(self.event)
        assert scope.load().consecutive_failed_attempts == 1
        for stage in ("file", "project"):
            report = json.loads((scope.path / f"{stage}-results.json").read_text())
            assert report["status"] == "incomplete"
            assert report["items"][0]["new"]
            assert any(row["code"] == "F401" and row["new"] for row in report["items"])

    def invoke(self, name: str, expected: str) -> str:
        (command,) = shlex.split(self.hooks[name][0]["hooks"][0]["command"])
        payload = json.dumps({**self.event, "hook_event_name": name})
        output = StringIO()
        with patch("sys.stdin", StringIO(payload)), redirect_stdout(output):
            try:
                runpy.run_path(command, run_name="__main__")
            except SystemExit as result:
                assert result.code == 0, result
        response = json.loads(output.getvalue())
        specific = response.get("hookSpecificOutput", {})
        message = (
            response.get("reason")
            or response.get("systemMessage")
            or specific["additionalContext"]
        )
        blocked = (
            specific.get("permissionDecision") == "deny"
            or response.get("decision") == "block"
            or response.get("continue") is False
        )
        assert message.startswith(expected + ": ") and blocked == (
            expected == "CHECK_FAILED"
        ), response
        return message

    def unavailable(self, name: str, expected: str = "CHECK_UNAVAILABLE") -> None:
        with (
            patch.object(Flake8Adapter, "analyze", side_effect=TimeoutError("timeout")),
            patch.object(
                BlackAdapter, "analyze", side_effect=ModuleNotFoundError("missing")
            ),
        ):
            message = self.invoke(name, expected)
        assert "TimeoutError" in message and "ModuleNotFoundError" in message, message
        if expected == "CHECK_FAILED":
            assert "F401" in message, message


HookSmoke().run()
