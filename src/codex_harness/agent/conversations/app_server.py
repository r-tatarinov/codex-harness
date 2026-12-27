import asyncio
import json
import os
import subprocess
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path
from queue import SimpleQueue

from codex_harness import __version__
from codex_harness.desktop.codex_runtime import CodexRuntime
from codex_harness.desktop.ui_schema import WINDOWS_NO_WINDOW


class AppServer:
    CODEX_RUNTIME = CodexRuntime
    CREATION_FLAGS = WINDOWS_NO_WINDOW if os.name == "nt" else 0
    MAX_LINE = 32 * 1024 * 1024 + 1

    def __init__(self, notify: Callable[[dict], None]) -> None:
        self.notify = notify
        self.process: subprocess.Popen[bytes] | None = None
        self.outbox: SimpleQueue[bytes | None] | None = None
        self.reader: asyncio.Task | None = None
        self.pending: dict[int, asyncio.Future] = {}
        self.sequence = 0
        self.lock = asyncio.Lock()
        self.executable = ""
        self.version = ""
        self.home = Path.home() / ".codex"

    async def connect(self) -> None:
        async with self.lock:
            if self.version:
                return
            self.process = await asyncio.to_thread(self._launch)
            self.outbox = SimpleQueue()
            self.reader = asyncio.create_task(self._read(self.process, self.outbox))
            try:
                info = await self.call(
                    "initialize",
                    clientInfo={"name": "codex_harness", "version": __version__},
                    capabilities={"experimentalApi": True},
                )
                self.home = await asyncio.to_thread(Path(info["codexHome"]).resolve)
                self.send({"method": "initialized"})
                self.version = info["userAgent"]
            finally:
                if not self.version:
                    await self.close()

    def _launch(self) -> subprocess.Popen[bytes]:
        runtime = self.CODEX_RUNTIME()
        if runtime.executable is None:
            raise RuntimeError(runtime.description)
        self.executable = runtime.executable
        try:
            return subprocess.Popen(
                [
                    self.executable,
                    "-c",
                    "thread_unload_delay_secs=0",
                    "app-server",
                    "--listen",
                    "stdio://",
                ],
                cwd=Path.home(),
                creationflags=self.CREATION_FLAGS,
                env=os.environ
                | {"HARNESS_REPORT_CHECKS": "1", "HARNESS_CHAT_ORCHESTRATION": "1"},
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
        except OSError as exc:
            raise RuntimeError(
                f"Cannot start {runtime.description}. Check the executable and its permissions."
            ) from exc

    async def optional(self, method: str, **params: object) -> dict:
        try:
            return await self.call(method, **params)
        except RuntimeError:
            return {}

    async def call(self, method: str, **params: object) -> dict:
        self.sequence += 1
        key = self.sequence
        future = asyncio.get_running_loop().create_future()
        self.pending[key] = future
        try:
            self.send({"id": key, "method": method, "params": params})
            return await asyncio.wait_for(future, 25)
        except TimeoutError as exc:
            raise RuntimeError(
                f"Codex timed out during {method}. Check thread status before retrying."
            ) from exc
        finally:
            self.pending.pop(key, None)

    def send(self, message: dict) -> None:
        if self.outbox is None:
            raise RuntimeError("Codex disconnected")
        self.outbox.put(json.dumps(message, ensure_ascii=False).encode() + b"\n")

    async def _read(
        self, process: subprocess.Popen[bytes], outbox: SimpleQueue[bytes | None]
    ) -> None:
        assert process.stdout
        writer = asyncio.create_task(asyncio.to_thread(self._write, process, outbox))
        try:
            while line := await asyncio.to_thread(
                process.stdout.readline, self.MAX_LINE + 1
            ):
                if len(line) > self.MAX_LINE:
                    raise ValueError("Codex message is too large")
                self._dispatch(json.loads(line))
        except (ValueError, TypeError, OSError, KeyError):
            return
        finally:
            self.version = ""
            self.outbox = None
            outbox.put(None)
            for future in self.pending.values():
                if not future.done():
                    future.set_exception(RuntimeError("Codex disconnected"))
            self.notify({"method": "disconnected"})
            with suppress(ProcessLookupError):
                process.terminate()
            await writer
            await asyncio.to_thread(process.wait)
            process.stdout.close()

    def _dispatch(self, message: dict) -> None:
        if "method" in message:
            self.notify(message)
            return
        future = self.pending.get(message["id"])
        if not future or future.done():
            return
        if error := message.get("error"):
            future.set_exception(RuntimeError(error["message"][:1000]))
        else:
            future.set_result(message.get("result") or {})

    async def close(self) -> None:
        if not self.reader or not self.process:
            return
        if self.outbox is not None:
            self.outbox.put(None)
        try:
            await asyncio.wait_for(asyncio.shield(self.reader), 4)
        except TimeoutError:
            self.process.kill()
            await self.reader

    @staticmethod
    def _write(
        process: subprocess.Popen[bytes], outbox: SimpleQueue[bytes | None]
    ) -> None:
        assert process.stdin
        try:
            with process.stdin as stream:
                while message := outbox.get():
                    stream.write(message)
                    stream.flush()
        except OSError:
            with suppress(ProcessLookupError):
                process.terminate()
