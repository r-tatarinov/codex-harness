import json
import os
import runpy
import shlex
import sys
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from guidance_history_smoke import GuidanceHistorySmoke

from codex_harness.checks.analyzers.analyzer_orchestrator import AnalyzerOrchestrator
from codex_harness.checks.analyzers.black.black_adapter import BlackAdapter
from codex_harness.checks.analyzers.flake8.flake8_adapter import Flake8Adapter
from codex_harness.checks.config import HARNESS_ROOT
from codex_harness.checks.config.defaults import ENGINEERING_GUIDELINES
from codex_harness.hooks.retries.retry_store import RetryStore


class HookSmoke:
    RETRY_STORE = RetryStore

    def __init__(self) -> None:
        self.hooks = json.loads(Path(".codex/hooks.json").read_text())["hooks"]
        self.retries = self.RETRY_STORE(HARNESS_ROOT / "state", {})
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
        self.response: dict = {}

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
        interrupted.pop("input")
        interrupted.pop("analyzer", None)
        request.write_text(json.dumps({**interrupted, "status": "processing"}))
        assert "startup" in self.invoke("Stop", "CHECK_UNAVAILABLE")
        self.invoke("UserPromptSubmit", "CHECK_UNAVAILABLE")
        assert "input" not in json.loads(request.read_text())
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
        self.guidance()

    def guidance(self) -> None:
        transcript = Path(os.environ["CODEX_HOME"]) / "sessions" / "guidance.jsonl"
        transcript.parent.mkdir(parents=True, exist_ok=True)
        header = {"type": "session_meta", "payload": {"id": "guidance"}}
        transcript.write_text(json.dumps(header) + "\n")
        self.event.update(
            transcript_path=str(transcript),
            session_id="guidance",
            turn_id="guidance-first",
            source="compact",
        )
        self.invoke("SessionStart", "NOT_APPLICABLE")
        text = ENGINEERING_GUIDELINES.read_text("utf-8").strip()
        self.invoke("UserPromptSubmit", "PREPARED")
        assert self.response["hookSpecificOutput"]["additionalContext"] == text
        self.invoke("UserPromptSubmit", "PREPARED")
        assert self.response["hookSpecificOutput"]["additionalContext"] == text
        self.append_context(transcript, text)
        with transcript.open("a") as file:
            file.write(json.dumps({"type": "token_usage_record", "payload": {}}) + "\n")
            file.write(json.dumps({"type": "world_state", "payload": {}}) + "\n")
        self.event["turn_id"] = "guidance-second"
        self.invoke("UserPromptSubmit", "PREPARED")
        assert "additionalContext" not in self.response["hookSpecificOutput"]
        baseline = self.retries.scope(self.event).path / "request.json"
        original = baseline.read_bytes()
        for _ in range(2):
            with transcript.open("a") as file:
                file.write(json.dumps({"type": "compacted", "payload": {}}) + "\n")
            with patch.object(
                AnalyzerOrchestrator,
                "analyze_files",
                side_effect=AssertionError("Compaction must not analyze"),
            ):
                self.invoke("SessionStart", "PREPARED")
            assert self.response["hookSpecificOutput"]["additionalContext"] == text
            assert baseline.read_bytes() == original
            self.append_context(transcript, text)
            self.invoke("UserPromptSubmit", "PREPARED")
            assert "additionalContext" not in self.response["hookSpecificOutput"]
        with transcript.open("a") as file:
            file.write(
                json.dumps(
                    {"type": "event_msg", "payload": {"type": "thread_rolled_back"}}
                )
                + "\n"
            )
        self.invoke("UserPromptSubmit", "PREPARED")
        assert self.response["hookSpecificOutput"]["additionalContext"] == text
        self.event["turn_id"] = "unavailable"

    def append_context(self, transcript: Path, text: str) -> None:
        item = {
            "type": "message",
            "role": "developer",
            "content": [{"type": "input_text", "text": text}],
        }
        with transcript.open("a") as file:
            file.write(json.dumps({"type": "response_item", "payload": item}) + "\n")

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

    def invoke(self, name: str, expected: str) -> str:
        (command,) = shlex.split(self.hooks[name][0]["hooks"][0]["command"])
        event = {**self.event, "hook_event_name": name}
        if name == "SessionStart":
            event.pop("turn_id", None)
        payload = json.dumps(event)
        output = StringIO()
        with patch("sys.stdin", StringIO(payload)), redirect_stdout(output):
            try:
                runpy.run_path(command, run_name="__main__")
            except SystemExit as result:
                assert result.code == 0, result
        response = json.loads(output.getvalue())
        self.response = response
        if name == "Stop":
            assert "hookSpecificOutput" not in response
        specific = response.get("hookSpecificOutput", {})
        message = (
            response.get("reason")
            or response.get("stopReason")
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
        if name in {"PreToolUse", "PostToolUse"}:
            assert ("additionalContext" in specific) == (
                expected == "CHECK_UNAVAILABLE"
            ), response
        return message


HookSmoke().run()
GuidanceHistorySmoke().run()
