import json
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

from python_target import PythonTarget

PROBE = "import importlib.metadata as m,json,sys,sysconfig,pathlib; d=next(iter(m.distributions(name='codex-harness')),None); print(json.dumps({'executable':sys.executable,'prefix':sys.prefix,'scripts':sysconfig.get_path('scripts'),'version':d.version if d else None,'managed':sys.prefix==sys.base_prefix and (pathlib.Path(sysconfig.get_path('stdlib'))/'EXTERNALLY-MANAGED').exists(),'supported':sys.version_info>=(3,12)}))"


class PythonInstallations:
    def __init__(self, explicit: str | None) -> None:
        self.explicit = explicit
        if os.name == "nt":
            self.user_environment = (
                Path(os.environ["LOCALAPPDATA"]) / "codex-harness/venv"
            )
            self.user_python = self.user_environment / "Scripts/python.exe"
        else:
            self.user_environment = Path.home() / ".local/share/codex-harness/venv"
            self.user_python = self.user_environment / "bin/python"

    def targets(self) -> dict[str, PythonTarget]:
        found = {}
        for candidate in self._candidates():
            target = self.inspect(candidate)
            if target is not None:
                found[target.prefix] = target
        return found

    def inspect(self, executable: str) -> PythonTarget | None:
        try:
            result = subprocess.run(
                [executable, "-I", "-c", PROBE],
                capture_output=True,
                text=True,
                timeout=5,
                check=True,
            )
        except (OSError, subprocess.SubprocessError):
            return None
        raw = json.loads(result.stdout)
        if not raw.pop("supported"):
            return None
        return PythonTarget(**raw)

    def _candidates(self) -> tuple[str, ...]:
        if self.explicit:
            return (self.explicit,)
        found: list[str] = []
        launcher = shutil.which("codex-harness")
        if launcher:
            path = Path(launcher).resolve()
            found.extend(
                (
                    str(path.parent / "python.exe"),
                    str(path.parent.parent / "python.exe"),
                    str(path.parent / "python"),
                )
            )
            if os.name != "nt":
                with path.open("rb") as stream:
                    first = stream.readline(4096).decode("utf-8", errors="replace")
                if first.startswith("#!"):
                    arguments = shlex.split(first[2:])
                    if len(arguments) == 1 and Path(arguments[0]).name.startswith(
                        "python"
                    ):
                        found.insert(0, arguments[0])
        if (self.user_environment / "pyvenv.cfg").is_file():
            found.append(str(self.user_python))
        found.append(sys.executable)
        return tuple(dict.fromkeys(found))
