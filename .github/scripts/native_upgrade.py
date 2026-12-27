import json
import os
import socket
import subprocess
import sys
from pathlib import Path
from urllib.request import ProxyHandler, Request, build_opener

from desktop_environment import DesktopEnvironment
from smoke_directory import SmokeDirectory


class NativeUpgrade:
    DESKTOP_ENVIRONMENT = DesktopEnvironment

    def __init__(self, root: Path) -> None:
        self.root = root
        self.artifacts = Path("native-dist").resolve()
        self.wheel = next(Path("dist").resolve().glob("*.whl"))
        self.platform = os.environ["INSTALLER_PLATFORM"]
        self.payload = next(self.artifacts.glob("*.pyz"))
        environment = root / "python environment"
        subprocess.run([sys.executable, "-m", "venv", str(environment)], check=True)
        python = environment / (
            "Scripts/python.exe" if os.name == "nt" else "bin/python"
        )
        self.environment = self.DESKTOP_ENVIRONMENT(root, python, 600)
        self.project = root / "project"
        self.mount = root / "mounted installer"
        with socket.socket() as available:
            available.bind(("127.0.0.1", 0))
            self.port = available.getsockname()[1]
        self.flags = ("--port", str(self.port))
        self.state = self.environment.ui / f"server-{self.port}.json"
        self.protected: dict[Path, bytes] = {}

    def run(self) -> None:
        try:
            self.prepare_old_installation()
            self.remove_installation_tools()
            self.capture_configuration()
            self.install_native()
            self.verify_upgrade()
        except BaseException:
            self.environment.logs()
            log = self.root / "installer.log"
            if log.exists():
                print(log.read_text(errors="replace")[-16000:])
            output = self.root / "updater.log"
            if output.exists():
                print(output.read_text(errors="replace")[-16000:])
            raise
        finally:
            self.environment.cleanup(self.port)
            if self.mount.is_dir():
                subprocess.run(["hdiutil", "detach", str(self.mount)], check=True)
        print(
            self.platform,
            "native upgrade, original cold origin, shared tools and preserved configuration passed",
        )

    def prepare_old_installation(self) -> None:
        self.project.mkdir()
        (self.project / "main.py").write_text(
            "def answer():\n    return 42\n", encoding="utf-8"
        )
        (self.project / "AGENTS.md").write_text(
            "User engineering instructions\n", encoding="utf-8"
        )
        (self.project / "AGENTS.override.md").write_text(
            "User override instructions\n", encoding="utf-8"
        )
        self.environment.run(
            [
                str(self.environment.python),
                "-m",
                "pip",
                "install",
                "codex-harness[pwa]==0.3.3",
            ]
        )
        self.environment.cli(
            "init",
            "--cwd",
            str(self.project),
            "--non-interactive",
            "--yes",
            "--languages",
            "python",
            "--analyzers",
            "ruff",
        )
        self.environment.cli("ui", "--background", "--no-browser", *self.flags)
        self.environment.run(
            [
                str(self.environment.python),
                "-I",
                "-c",
                "import sys; sys.path.insert(0, sys.argv[1]); from codex_harness.desktop.panel_client import PanelClient; PanelClient(int(sys.argv[2])).stop()",
                str(self.wheel),
                str(self.port),
            ]
        )
        assert not self.state.exists()
        assert not list(self.environment.ui.glob("activation-*.json"))

    def remove_installation_tools(self) -> None:
        python = str(self.environment.python)
        self.environment.run([python, "-I", "-m", "pip", "uninstall", "--yes", "pip"])
        site = Path(
            self.environment.run(
                [
                    python,
                    "-I",
                    "-c",
                    "import sysconfig; print(sysconfig.get_path('purelib'))",
                ]
            ).stdout.strip()
        )
        guard = Path(__file__).with_name("ensurepip_unavailable.py")
        (site / "harness_no_ensurepip.py").write_bytes(guard.read_bytes())
        (site / "harness_no_ensurepip.pth").write_text(
            "import harness_no_ensurepip\n", encoding="utf-8"
        )
        self.verify_pip_absent()
        assert (
            self.environment.run(
                [python, "-I", "-m", "ensurepip", "--version"], check=False
            ).returncode
            != 0
        )

    def capture_configuration(self) -> None:
        self.protected = {
            path: path.read_bytes()
            for path in (
                *self.project.rglob("*"),
                *(self.environment.home / ".codex").rglob("*"),
            )
            if path.is_file() and not path.is_relative_to(self.environment.ui)
        }

    def install_native(self) -> None:
        arguments = [
            "--python",
            str(self.environment.python),
            "--frontend-tools",
            "--yes",
        ]
        if self.platform == "linux":
            self.environment.run(
                [str(next(self.artifacts.glob("*.run"))), "--", *arguments]
            )
            return
        if self.platform == "windows":
            self.environment.env["HARNESS_INSTALLER_LOG"] = str(
                self.root / "updater.log"
            )
            self.environment.run(
                [
                    str(next(self.artifacts.glob("*.exe"))),
                    "/VERYSILENT",
                    "/SUPPRESSMSGBOXES",
                    "/NORESTART",
                    f"/PYTHON={self.environment.python}",
                    "/FRONTEND=1",
                    f"/LOG={self.root / 'installer.log'}",
                ]
            )
            return
        image = next(self.artifacts.glob("*.dmg"))
        subprocess.run(
            [
                "hdiutil",
                "attach",
                "-nobrowse",
                "-readonly",
                "-mountpoint",
                str(self.mount),
                str(image),
            ],
            check=True,
        )
        launcher = self.mount / "Codex Harness Setup.app/Contents/MacOS/setup"
        self.environment.run([str(launcher), *arguments])

    def verify_upgrade(self) -> None:
        assert not self.state.exists(), "Installer must finish with the backend stopped"
        self.verify_pip_absent()
        assert all(path.read_bytes() == value for path, value in self.protected.items())
        assert (self.environment.ui / f"activation-{self.port}.json").is_file()
        origin = f"http://127.0.0.1:{self.port}"
        http = build_opener(ProxyHandler({}))
        with http.open(origin + "/", timeout=30) as response:
            assert response.status == 200
        request = Request(
            origin + "/session", headers={"Origin": origin, "X-Harness": "1"}
        )
        with http.open(request, timeout=20) as response:
            assert response.status == 200
            assert "HttpOnly" in response.headers["Set-Cookie"]
        assert self.state.is_file()
        self.environment.cli("ui", "--stop", *self.flags)
        assert not self.state.exists()
        self.verify_hooks()
        preview = self.environment.run(
            [
                str(self.environment.python),
                "-I",
                str(self.payload),
                "--python",
                str(self.environment.python),
                "--frontend-tools",
                "--preview",
            ]
        )
        plan = json.loads(preview.stdout)
        assert plan["port"] == self.port
        installed = json.loads(
            self.environment.cli("desktop-setup", "--dry-run", *self.flags)
        )
        assert plan["desktop"]["codex"] == installed["codex"]
        assert "r.tatarinov@codex-harness.net" in plan["contact"]
        assert (
            self.environment.cli("--version").strip()
            == f"codex-harness {plan['release']}"
        )

    def verify_hooks(self) -> None:
        result = self.environment.run(
            [*self.environment.command, "doctor", "--json", "--cwd", str(self.project)],
            check=False,
        )
        assert result.returncode in (0, 2), result.stdout
        report = json.loads(result.stdout)
        checks = {item["name"]: item["status"] for item in report["checks"]}
        for name in ("Entry points", "Project policy", "Runtime smoke"):
            assert checks[name] == "PASS", report

    def verify_pip_absent(self) -> None:
        self.environment.run(
            [
                str(self.environment.python),
                "-I",
                "-c",
                "import importlib.util; assert importlib.util.find_spec('pip') is None",
            ]
        )


with SmokeDirectory(prefix="harness-native-upgrade-") as temporary:
    NativeUpgrade(Path(temporary).resolve()).run()
