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
from codex_harness.checks.analyzers.orchestrator import AnalyzerOrchestrator
from codex_harness.checks.config import HARNESS_ROOT
from codex_harness.checks.config.defaults import ENGINEERING_GUIDELINES
from codex_harness.checks.storage import AtomicFile
from codex_harness.hooks.guidance import EngineeringGuidance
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


class UnavailableGuidanceIndex(AtomicFile):
    def write_json(self, value: object) -> None:
        raise OSError("Index is unavailable")


class GuidanceHistorySmoke:
    def __init__(self) -> None:
        self.path = Path(os.environ["CODEX_HOME"]) / "sessions" / "history-smoke.jsonl"
        self.event = {
            "session_id": "history",
            "cwd": Path.cwd(),
            "transcript_path": str(self.path),
        }
        self.guidance = EngineeringGuidance(HARNESS_ROOT / "state" / "history-index")
        self.text = ENGINEERING_GUIDELINES.read_text("utf-8").strip()

    def run(self) -> None:
        self.cursor_recovery()
        self.large_records()
        self.changed_instructions()
        self.untrusted_history()
        print(
            "Guidance history: cursor recovery, bounded reads, oversized records, changed instructions and safe fallback passed"
        )

    def cursor_recovery(self) -> None:
        self.reset()
        assert self.guidance.context(self.event) == self.text
        self.append_message(self.text)
        assert self.guidance.context(self.event) == ""
        for path in self.guidance.directory.glob("*.json"):
            path.write_text("invalid JSON")
        assert self.guidance.context(self.event) == ""
        with patch.object(EngineeringGuidance, "FILE", UnavailableGuidanceIndex):
            assert self.guidance.context(self.event) == self.text
        self.reset()
        assert self.guidance.context(self.event) == self.text
        self.append_message(self.text)
        self.append(
            {
                "type": "compacted",
                "payload": {"replacement_history": [self.message(self.text)]},
            }
        )
        assert self.guidance.context(self.event) == ""
        self.append({"type": "compacted", "payload": {"replacement_history": []}})
        assert self.guidance.context(self.event) == self.text

    def large_records(self) -> None:
        self.reset()
        self.append_message(self.text)
        assert self.guidance.context(self.event) == ""
        self.append(
            {
                "type": "response_item",
                "payload": {
                    "type": "function_call_output",
                    "output": "x" * (2 * EngineeringGuidance.MAX_LINE),
                },
            }
        )
        self.append_message(self.text)
        assert self.guidance.context(self.event) == ""
        for path in self.guidance.directory.glob("*.json"):
            path.unlink()
        self.append(
            {
                "type": "response_item",
                "payload": {
                    "type": "function_call_output",
                    "output": "x" * (2 * EngineeringGuidance.MAX_LINE),
                },
            }
        )
        with patch.object(EngineeringGuidance, "MAX_SCAN", 32768):
            assert self.guidance.context(self.event) == self.text
            self.append_message(self.text)
            assert self.guidance.context(self.event) == ""

    def changed_instructions(self) -> None:
        self.reset()
        self.append_message(self.text)
        assert self.guidance.context(self.event) == ""
        resource = HARNESS_ROOT / "updated-guidance.txt"
        updated = self.text + "\nUpdated synthetic guidance."
        resource.write_text(updated)
        with patch("codex_harness.hooks.guidance.ENGINEERING_GUIDELINES", resource):
            assert self.guidance.context(self.event) == updated
            self.append_message(updated)
            assert self.guidance.context(self.event) == ""

    def untrusted_history(self) -> None:
        self.reset()
        self.append_message(self.text)
        assert (
            self.guidance.context(self.event | {"session_id": "another-session"})
            == self.text
        )
        assert (
            self.guidance.context(self.event | {"transcript_path": None}) == self.text
        )
        self.append({"type": "unknown_history_format", "payload": {}})
        assert self.guidance.context(self.event) == self.text
        if os.name != "nt":
            link = self.path.with_name("linked-history.jsonl")
            link.symlink_to(self.path)
            assert (
                self.guidance.context(self.event | {"transcript_path": str(link)})
                == self.text
            )

    def reset(self) -> None:
        header = {"type": "session_meta", "payload": {"id": "history"}}
        AtomicFile(self.path).write_text(json.dumps(header) + "\n")

    def append_message(self, text: str) -> None:
        self.append({"type": "response_item", "payload": self.message(text)})

    def message(self, text: str) -> dict:
        return {
            "type": "message",
            "role": "developer",
            "content": [{"type": "input_text", "text": text}],
        }

    def append(self, value: dict) -> None:
        with self.path.open("a") as file:
            file.write(json.dumps(value) + "\n")


HookSmoke().run()
GuidanceHistorySmoke().run()
