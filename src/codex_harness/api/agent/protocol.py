import asyncio
import json
import os
import shutil
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path

from ... import __version__


class AppServer:
    def __init__(self, notify: Callable[[dict], None]) -> None:
        self.notify = notify
        self.process: asyncio.subprocess.Process | None = None
        self.reader: asyncio.Task | None = None
        self.pending: dict[int, asyncio.Future] = {}
        self.sequence = 0
        self.lock = asyncio.Lock()
        self.version = ""
        self.home = Path.home() / ".codex"

    async def connect(self) -> None:
        async with self.lock:
            if self.version:
                return
            executable = shutil.which("codex")
            if not executable:
                raise RuntimeError("Codex CLI not found on PATH")
            self.process = await asyncio.create_subprocess_exec(
                executable,
                "app-server",
                "--listen",
                "stdio://",
                cwd=Path.home(),
                env=os.environ | {"HARNESS_REPORT_CHECKS": "1"},
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
                limit=32 * 1024 * 1024,
            )
            self.reader = asyncio.create_task(self._read(self.process))
            try:
                info = await self.call(
                    "initialize",
                    clientInfo={"name": "codex_harness", "version": __version__},
                    capabilities={"experimentalApi": True},
                )
                self.send({"method": "initialized"})
                self.home = await asyncio.to_thread(Path(info["codexHome"]).resolve)
                self.version = info["userAgent"]
            finally:
                if not self.version:
                    await self.close()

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
        if (
            not self.process
            or not self.process.stdin
            or self.process.returncode is not None
        ):
            raise RuntimeError("Codex disconnected")
        self.process.stdin.write(
            json.dumps(message, ensure_ascii=False).encode() + b"\n"
        )

    async def _read(self, process: asyncio.subprocess.Process) -> None:
        assert process.stdout
        try:
            while line := await process.stdout.readline():
                self._dispatch(json.loads(line))
        except (ValueError, TypeError, OSError, KeyError):
            return
        finally:
            self.version = ""
            for future in self.pending.values():
                if not future.done():
                    future.set_exception(RuntimeError("Codex disconnected"))
            self.notify({"method": "disconnected"})
            if process.returncode is None:
                with suppress(ProcessLookupError):
                    process.terminate()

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
        process = self.process
        if process and process.stdin:
            process.stdin.close()
            try:
                await asyncio.wait_for(process.wait(), 4)
            except TimeoutError:
                process.kill()
                await process.wait()
        if self.reader:
            await self.reader
