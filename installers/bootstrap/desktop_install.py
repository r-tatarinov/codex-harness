import hashlib
import json
import os
import subprocess
import sys
import tempfile
import zipfile
from dataclasses import asdict
from pathlib import Path

from python_installations import PythonInstallations


class DesktopInstall:
    def __init__(self, archive: Path, installations: PythonInstallations) -> None:
        self.archive = archive
        self.installations = installations
        with zipfile.ZipFile(archive) as payload:
            self.release = json.loads(payload.read("release.json"))
        targets = installations.targets()
        installed = [
            target for target in targets.values() if target.version is not None
        ]
        if len(installed) > 1:
            paths = ", ".join(target.executable for target in installed)
            raise ValueError(
                f"Multiple Harness environments found; select the interpreter in installer options: {paths}"
            )
        if installed:
            self.target = installed[0]
        elif targets:
            self.target = next(iter(targets.values()))
        else:
            raise ValueError("An existing Python 3.12+ installation is required")
        if self.target.version and self.target.managed:
            raise ValueError(
                "This Harness belongs to an OS-managed Python. Update it through the OS package manager; pip will not modify it."
            )
        self.create = self.target.version is None
        self.destination = self._destination()

    def plan(self, frontend: bool, port: int | None) -> dict:
        desktop = self._integration_preview(frontend, port)
        if frontend and (
            desktop["frontend"]["node"] is None or desktop["frontend"]["npm"] is None
        ):
            raise ValueError(
                "Shared frontend tools require existing Node.js and npm; choose Python/UI only or provide a compatible environment"
            )
        return {
            "release": self.release["version"],
            "contact": self.release["contact"],
            "installer_pip": self.release["pip"]["version"],
            "target": asdict(self.target),
            "destination": str(self.destination),
            "create_environment": self.create,
            "frontend_tools": frontend,
            "frontend_packages": (
                self.release.get("frontend_packages", {}) if frontend else {}
            ),
            "port": desktop["port"],
            "desktop": desktop,
            "changes": "Update Harness and its optional UI dependencies; register and start the user activation listener. No second application shortcut is installed.",
            "preserved": "Project files, instruction files, Codex hooks and policy approvals. A disabled listener stays disabled.",
            "frontend_consent": "If selected: download upstream npm tools into Harness storage under their own licenses, including Sonar Source-Available terms. Node.js is never installed or updated.",
        }

    def apply(self, frontend: bool, port: int | None) -> None:
        if self.installations.inspect(self.target.executable) != self.target:
            raise ValueError("The selected Python environment changed after preview")
        if self.target.version:
            self._run(
                [
                    self.target.executable,
                    "-I",
                    "-c",
                    "from packaging.version import Version; import sys; raise SystemExit('Refusing to downgrade Harness' if Version(sys.argv[1]) > Version(sys.argv[2]) else 0)",
                    self.target.version,
                    self.release["version"],
                ]
            )
        with tempfile.TemporaryDirectory(prefix="harness-desktop-update-") as temporary:
            directory = Path(temporary)
            wheel = self._wheel(directory, self.release)
            pip_wheel = self._wheel(directory, self.release["pip"])
            pip_directory = directory / "pip-runtime"
            with zipfile.ZipFile(pip_wheel) as archive:
                archive.extractall(pip_directory)
            self._stop_panel(wheel, port)
            executable = self._environment()
            self._run(
                [
                    executable,
                    "-I",
                    str(pip_directory / "pip"),
                    "--disable-pip-version-check",
                    "install",
                    "--no-input",
                    "--upgrade",
                    str(wheel) + "[init,pwa]",
                ]
            )
            command = [
                executable,
                "-I",
                "-c",
                "from codex_harness.cli import main; raise SystemExit(main())",
                "desktop-setup",
                "--yes",
            ]
            if frontend:
                command.append("--frontend-tools")
            if port is not None:
                command.extend(("--port", str(port)))
            self._run(command)

    def _integration_preview(self, frontend: bool, port: int | None) -> dict:
        with tempfile.TemporaryDirectory(prefix="harness-port-preview-") as temporary:
            wheel = self._wheel(Path(temporary), self.release)
            script = "import json,sys; sys.path.insert(0, sys.argv[1]); from codex_harness.desktop.desktop_setup import DesktopSetup; print(json.dumps(DesktopSetup(int(sys.argv[2]) if sys.argv[2] else None).plan(frontend=sys.argv[3]=='1')))"
            result = subprocess.run(
                [
                    self.target.executable,
                    "-I",
                    "-c",
                    script,
                    str(wheel),
                    str(port) if port is not None else "",
                    "1" if frontend else "0",
                ],
                capture_output=True,
                text=True,
                timeout=10,
                check=True,
            )
            return json.loads(result.stdout)

    def _destination(self) -> Path:
        if self.target.version:
            return Path(self.target.prefix)
        if os.name == "nt":
            return Path(os.environ["LOCALAPPDATA"]) / "codex-harness/venv"
        return Path.home() / ".local/share/codex-harness/venv"

    def _wheel(self, directory: Path, release: dict) -> Path:
        filename = release["wheel"]
        if Path(filename).name != filename or not filename.endswith(".whl"):
            raise ValueError("Invalid installer wheel name")
        with zipfile.ZipFile(self.archive) as payload:
            data = payload.read(filename)
        if hashlib.sha256(data).hexdigest() != release["sha256"]:
            raise ValueError("Installer wheel checksum does not match")
        target = directory / filename
        target.write_bytes(data)
        return target

    def _stop_panel(self, wheel: Path, port: int | None) -> None:
        if not self.target.version:
            return
        script = """import importlib.util
import pathlib
import sys
sys.path.insert(0, sys.argv[1])
if importlib.util.find_spec('codex_harness.desktop.panel_client') is not None:
    from codex_harness.desktop.panel_client import PanelClient
    directory = pathlib.Path.home() / '.codex/harness/ui'
    ports = [int(sys.argv[2])] if sys.argv[2] else [int(p.stem.split('-')[1]) for p in directory.glob('server-*.json') if p.stem.split('-')[1].isdigit()]
    for number in ports:
        PanelClient(number).stop()
"""
        self._run(
            [
                self.target.executable,
                "-I",
                "-c",
                script,
                str(wheel),
                str(port) if port is not None else "",
            ]
        )

    def _environment(self) -> str:
        if not self.create:
            return self.target.executable
        if self.destination.exists():
            raise ValueError(
                f"An existing directory will not be overwritten: {self.destination}"
            )
        self._run(
            [
                self.target.executable,
                "-I",
                "-m",
                "venv",
                "--without-pip",
                str(self.destination),
            ]
        )
        return str(
            self.destination
            / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        )

    def _run(self, command: list[str]) -> None:
        subprocess.run(
            command,
            cwd=Path.home(),
            stdout=sys.stdout,
            stderr=sys.stderr,
            check=True,
            timeout=600,
        )
