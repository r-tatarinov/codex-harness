import json
import os
from pathlib import Path
from unittest.mock import patch

from unavailable_guidance_index import UnavailableGuidanceIndex

from codex_harness.checks.atomic_file import AtomicFile
from codex_harness.checks.config import HARNESS_ROOT
from codex_harness.checks.config.defaults import ENGINEERING_GUIDELINES
from codex_harness.hooks.guidance.engineering_guidance import (
    EngineeringGuidance,
)
from codex_harness.hooks.guidance.guidance_index import GuidanceIndex


class GuidanceHistorySmoke:
    ATOMIC_FILE = AtomicFile
    ENGINEERING_GUIDANCE = EngineeringGuidance

    def __init__(self) -> None:
        self.path = Path(os.environ["CODEX_HOME"]) / "sessions" / "history-smoke.jsonl"
        self.event = {
            "session_id": "history",
            "cwd": Path.cwd(),
            "transcript_path": str(self.path),
        }
        self.guidance = self.ENGINEERING_GUIDANCE(
            HARNESS_ROOT / "state" / "history-index"
        )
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
        with patch.object(GuidanceIndex, "FILE", UnavailableGuidanceIndex):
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
                    "output": "x" * (2 * GuidanceIndex.MAX_LINE),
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
                    "output": "x" * (2 * GuidanceIndex.MAX_LINE),
                },
            }
        )
        with patch.object(GuidanceIndex, "MAX_SCAN", 32768):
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
        with patch(
            "codex_harness.hooks.guidance.engineering_guidance.ENGINEERING_GUIDELINES",
            resource,
        ):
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
        self.ATOMIC_FILE(self.path).write_text(json.dumps(header) + "\n")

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
