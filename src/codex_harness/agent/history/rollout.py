import json
import math
import re
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from typing import BinaryIO, ClassVar

from codex_harness.agent.usage.session_usage import SessionUsage
from codex_harness.agent.usage.turn_usage import TurnUsage
from codex_harness.agent.usage.usage_thread import UsageThread


class Rollout:
    EVENTS = re.compile(
        rb'"type"\s*:\s*"(?:turn_context|token_usage_record|token_count|task_started|task_complete|turn_aborted|SubAgentActivity)"'
    )
    TOKEN_FIELDS: ClassVar = {
        "total_tokens": "tokens",
        "input_tokens": "input",
        "cached_input_tokens": "cached",
        "output_tokens": "output",
        "reasoning_output_tokens": "reasoning",
    }
    MAX_LINE = 1024 * 1024

    def __init__(self, thread: UsageThread) -> None:
        self.thread = thread
        self.result = SessionUsage()
        self.turns: dict[str, TurnUsage] = {}
        self.responses: set[str] = set()
        self.current = ""
        self.previous = 0

    def read(
        self, stream: BinaryIO, identity: tuple[str | None, str | None]
    ) -> SessionUsage | None:
        header = json.loads(stream.readline(self.MAX_LINE * 8))
        if header["type"] != "session_meta":
            raise ValueError("Missing Codex history metadata")
        if not self._owns(header["payload"], identity):
            return None
        for line in self._records(stream):
            try:
                self._accept(json.loads(line))
            except (ValueError, KeyError, TypeError, OverflowError, AttributeError):
                self.result.partial = True
        for turn in self.turns.values():
            self._finish(turn)
        return self.result

    def _owns(self, meta: dict, identity: tuple[str | None, str | None]) -> bool:
        if meta["id"] != self.thread.id or Path(meta["cwd"]) != self.thread.root:
            raise ValueError("Mismatched Codex history metadata")
        owners = meta.get("creator_user_id"), meta.get("creator_account_id")
        if any(owner and owner != current for owner, current in zip(owners, identity)):
            return False
        self.result.unknown = not all(owners)
        return True

    def _records(self, stream: BinaryIO) -> Iterator[bytes]:
        while line := stream.readline(self.MAX_LINE):
            if len(line) < self.MAX_LINE or line.endswith(b"\n"):
                if self.EVENTS.search(line, 0, 384):
                    yield line
                elif not line.endswith(b"\n"):
                    self.result.partial = True
                continue
            if self.EVENTS.search(line, 0, 384):
                self.result.partial = True
            while line and not line.endswith(b"\n"):
                line = stream.readline(self.MAX_LINE)

    def _accept(self, entry: dict) -> None:
        body = entry["payload"]
        kind = body["type"] if entry["type"] == "event_msg" else entry["type"]
        if kind == "item_completed":
            self._child(body)
            return
        stamp = datetime.fromisoformat(entry["timestamp"]).astimezone()
        day = stamp.date().isoformat()
        key = body.get("turn_id") or self.current
        if kind == "token_count":
            self._limits(day, stamp.timestamp(), body.get("rate_limits"))
            self._snapshot(day, body.get("info"))
            return
        if not key:
            self.result.partial = True
            return
        turn = self.turns.setdefault(key, TurnUsage(day))
        if kind in {"task_started", "turn_context"}:
            self.current = key
            if kind == "task_started":
                turn.started = True
            else:
                model, effort = body.get("model") or "", body.get("effort") or ""
                if not isinstance(model, str) or not isinstance(effort, str):
                    raise ValueError("Invalid turn context")
                turn.model, turn.effort = model, effort
        elif kind == "token_usage_record":
            self._record(day, body, turn)
        elif kind in {"task_complete", "turn_aborted"}:
            duration = body.get("duration_ms")
            if type(duration) is int and duration >= 0:
                turn.duration = duration

    def _child(self, body: dict) -> None:
        item = body["item"]
        if (
            body.get("thread_id") != self.thread.id
            or item["type"] != "SubAgentActivity"
        ):
            return
        key = item["agent_thread_id"]
        if not isinstance(key, str) or not key:
            raise ValueError("Invalid subagent identifier")
        self.result.children.add(key)

    def _record(self, day: str, body: dict, turn: TurnUsage) -> None:
        if body["thread_id"] != self.thread.id:
            return
        response = body["response_id"]
        if not isinstance(response, str) or not response:
            self.result.partial = True
            return
        if response in self.responses:
            return
        usage = body["usage"]
        if self._tokens(day, turn, usage, body.get("model")):
            self.responses.add(response)
            turn.recorded = True

    def _snapshot(self, day: str, info: dict | None) -> None:
        if not info or self.thread.fork or self.thread.parent:
            return
        total = info["total_token_usage"]["total_tokens"]
        if type(total) is not int or total < self.previous:
            self.result.partial = True
            return
        if total == self.previous:
            return
        difference = total - self.previous
        self.previous = total
        turn = self.turns.get(self.current)
        if turn and turn.recorded:
            return
        last = info["last_token_usage"]
        if difference != last["total_tokens"]:
            self.result.partial = True
            return
        self.turns.setdefault(self.current, TurnUsage(day)).snapshots.append(
            (day, last)
        )

    def _finish(self, turn: TurnUsage) -> None:
        if not turn.recorded and turn.snapshots:
            self.result.legacy = True
            for day, usage in turn.snapshots:
                self._tokens(day, turn, usage)
        if (
            self.thread.parent
            or not turn.started
            or (self.thread.fork and not turn.recorded)
        ):
            return
        row = self._row(turn.day, turn.model, turn.effort)
        row["turns"] += 1
        if turn.duration is not None:
            row["timed"] += 1
            row["duration"] += turn.duration

    def _tokens(
        self, day: str, turn: TurnUsage, usage: dict, model: str | None = None
    ) -> bool:
        if (
            type(usage.get("total_tokens")) is not int
            or usage["total_tokens"] <= 0
            or (model is not None and not isinstance(model, str))
        ):
            self.result.partial = True
            return False
        row = self._row(day, model or turn.model, turn.effort)
        for key, name in self.TOKEN_FIELDS.items():
            value = usage.get(key)
            if type(value) is int and value >= 0:
                row[name] = row.get(name, 0) + value
            else:
                self.result.partial = True
        row["calls"] += 1
        return True

    def _row(self, day: str, model: str, effort: str) -> dict:
        return self.result.rows.setdefault(
            (day, model, effort),
            {
                "day": day,
                "agent": self.thread.agent,
                "model": model,
                "effort": effort,
                "calls": 0,
                "turns": 0,
                "duration": 0,
                "timed": 0,
            },
        )

    def _limits(self, day: str, stamp: float, limits: dict | None) -> None:
        if not limits or self.result.unknown or self.thread.fork:
            return
        meter = limits.get("limit_id") or "codex"
        if not isinstance(meter, str):
            raise TypeError("Invalid limit name")
        for key in ("primary", "secondary"):
            window = limits.get(key)
            if window:
                self._window(day, stamp, meter, key, window)
        credits = limits.get("credits")
        if credits and not credits.get("unlimited"):
            balance = credits.get("balance")
            if isinstance(balance, str) and balance.strip():
                self.result.limits[day, meter] = {
                    "day": day,
                    "time": stamp,
                    "meter": meter,
                    "balance": balance,
                }

    def _window(
        self, day: str, stamp: float, meter: str, key: str, window: dict
    ) -> None:
        value = window.get("used_percent")
        if (
            not isinstance(value, (int, float))
            or isinstance(value, bool)
            or not math.isfinite(value)
            or value < 0
        ):
            return
        minutes = window.get("window_minutes")
        snapshot = {"day": day, "time": stamp, "meter": meter, "percent": value}
        if type(minutes) is int and minutes > 0:
            snapshot["minutes"] = minutes
        else:
            snapshot["meter"] = f"{meter} · {key}"
        self.result.limits[day, f"{meter} · {minutes or key}"] = snapshot
