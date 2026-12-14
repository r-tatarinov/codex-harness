import os
import signal
import subprocess
from pathlib import Path


class AnalyzerProcess:
    def run(
        self, command: list[str], payload: str | None, root: str | Path, timeout: float
    ) -> subprocess.CompletedProcess[str]:
        with subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            encoding="utf-8",
            cwd=root,
            start_new_session=os.name != "nt",
        ) as process:
            try:
                stdout, stderr = process.communicate(payload, timeout=timeout)
            except subprocess.TimeoutExpired:
                self._terminate(process)
                process.wait(timeout=5)
                raise
            return subprocess.CompletedProcess(
                command, process.returncode, stdout, stderr
            )

    def _terminate(self, process: subprocess.Popen[str]) -> None:
        if os.name != "nt":
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            return
        try:
            subprocess.run(
                ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=5,
                check=False,
            )
        finally:
            process.kill()
