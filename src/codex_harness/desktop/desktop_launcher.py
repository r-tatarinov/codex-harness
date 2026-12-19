import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from codex_harness import __version__
from codex_harness.checks.atomic_file import AtomicFile
from codex_harness.checks.config import HARNESS_ROOT
from codex_harness.checks.file_lock import FileLock

from .launcher_assets import LauncherAssets
from .launcher_status import LauncherStatus
from .ui_schema import WINDOWS_NO_WINDOW, WINDOWS_POWERSHELL


class DesktopLauncher:
    ASSETS = LauncherAssets
    FILE = AtomicFile

    def __init__(self, port: int = 8765, *, startup: bool = False) -> None:
        self.port = port
        self.startup = startup
        self.directory = HARNESS_ROOT / "ui"
        self.receipt = self.FILE(
            self.directory / ("startup.json" if startup else "desktop.json")
        )
        self._static = Path(__file__).parents[1] / "api/static"
        self._paths = self._destinations()
        self.target = self._paths[0]

    def status(self) -> LauncherStatus:
        return {
            "installed": self.receipt.path.exists() and self._owned(),
            "path": str(self.target),
        }

    def install(self) -> Path:
        self.directory.mkdir(mode=448, parents=True, exist_ok=True)
        with FileLock(self.directory / "desktop.lock").held():
            return self._install()

    def uninstall(self) -> Path:
        self.directory.mkdir(mode=448, parents=True, exist_ok=True)
        with FileLock(self.directory / "desktop.lock").held():
            if not self.receipt.path.exists():
                return self.target
            if not self._owned():
                raise ValueError(
                    "Desktop launcher changed; keep it or remove it manually"
                )
            for path in self._paths:
                path.unlink(missing_ok=True)
            self.receipt.path.unlink()
            if sys.platform == "darwin" and (not self.startup):
                for directory in (
                    "Contents/MacOS",
                    "Contents/Resources",
                    "Contents",
                    "",
                ):
                    folder = self.target.parent.parent.parent / directory
                    if folder.is_dir() and (not any(folder.iterdir())):
                        folder.rmdir()
        return self.target

    def _install(self) -> Path:
        command = self._command()
        if self.receipt.path.exists():
            if not self._owned():
                raise ValueError(
                    "Desktop launcher changed; review it before reinstalling"
                )
            record = self.receipt.read_json()
            if record["command"] == command and record["version"] == __version__:
                return self.target
        elif any(path.exists() or path.is_symlink() for path in self._paths):
            raise ValueError(
                f"Existing launcher files would be replaced: {self.target}"
            )
        for path in self._paths:
            if path.resolve() != path:
                raise ValueError(f"Symlinked launcher path is unsupported: {path}")
            path.parent.mkdir(parents=True, exist_ok=True)
        self._write(command)
        self.receipt.write_json(
            {"command": command, "version": __version__, "files": self._fingerprints()}
        )
        return self.target

    def _destinations(self) -> tuple[Path, ...]:
        if self.startup:
            return self._startup_destinations()
        if sys.platform == "darwin":
            bundle = Path.home().resolve() / "Applications/Codex Harness.app/Contents"
            return (
                bundle / "MacOS/codex-harness",
                bundle / "Info.plist",
                bundle / "Resources/harness.icns",
            )
        if os.name == "nt":
            programs = (
                Path(os.environ["APPDATA"]).resolve()
                / "Microsoft/Windows/Start Menu/Programs"
            )
            icons = Path(os.environ["LOCALAPPDATA"]).resolve() / "codex-harness"
            return (programs / "Codex Harness.lnk", icons / "harness.ico")
        applications = Path(
            os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")
        ).resolve()
        return (
            applications / "applications/codex-harness.desktop",
            applications / "icons/hicolor/192x192/apps/codex-harness.png",
        )

    def _startup_destinations(self) -> tuple[Path, ...]:
        if sys.platform == "darwin":
            return (
                Path.home().resolve()
                / "Library/LaunchAgents/net.codex-harness.panel.plist",
            )
        if os.name == "nt":
            programs = (
                Path(os.environ["APPDATA"]).resolve()
                / "Microsoft/Windows/Start Menu/Programs/Startup"
            )
            return (
                programs / "Codex Harness.lnk",
                self.directory.resolve() / "startup.ico",
            )
        configuration = Path(
            os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")
        ).resolve()
        return (configuration / "autostart/codex-harness.desktop",)

    def _command(self) -> list[str]:
        executable = Path(sys.executable)
        if os.name == "nt":
            windowed = executable.with_name("pythonw.exe")
            if windowed.is_file():
                executable = windowed
        return [
            str(executable),
            "-c",
            "from codex_harness.cli import main; raise SystemExit(main())",
            "ui",
            "--activation-listener" if self.startup else "--background",
            "--port",
            str(self.port),
        ]

    def _write(self, command: list[str]) -> None:
        with tempfile.TemporaryDirectory(dir=self._paths[-1].parent) as temporary:
            staged = tuple(Path(temporary) / path.name for path in self._paths)
            self._prepare(command, staged)
            if self.receipt.path.exists():
                if not self._owned():
                    raise ValueError("Desktop launcher changed during installation")
            elif any(path.exists() or path.is_symlink() for path in self._paths):
                raise ValueError("Launcher files appeared during installation")
            for source, target in zip(staged, self._paths, strict=True):
                destination = self.FILE(target)
                destination.write_bytes(source.read_bytes())
            if os.name != "nt":
                self.target.chmod(493)

    def _prepare(self, command: list[str], staged: tuple[Path, ...]) -> None:
        assets = self.ASSETS(command)
        launcher = self.FILE(staged[0])
        if self.startup and sys.platform == "darwin":
            staged[0].write_bytes(
                assets.startup_metadata(self.directory / "activation.log")
            )
            return
        if sys.platform == "darwin":
            launcher.write_text(assets.shell_launcher())
            staged[1].write_bytes(assets.mac_metadata())
            staged[2].write_bytes(
                assets.mac_icon((self._static / "icon-512.png").read_bytes())
            )
            return
        if os.name == "nt":
            staged[1].write_bytes(
                assets.windows_icon((self._static / "icon-192.png").read_bytes())
            )
            self._write_windows(assets, staged[0])
            return
        if self.startup:
            launcher.write_text(
                assets.desktop_entry(self._static / "icon-192.png", startup=True)
            )
            return
        launcher.write_text(assets.desktop_entry(self._paths[1]))
        shutil.copyfile(self._static / "icon-192.png", staged[1])

    def _write_windows(self, assets: LauncherAssets, target: Path) -> None:
        script = assets.windows_shortcut(target, self._paths[1])
        subprocess.run(
            [
                str(Path(os.environ["SystemRoot"]) / WINDOWS_POWERSHELL),
                "-NoProfile",
                "-NonInteractive",
                "-EncodedCommand",
                script,
            ],
            check=True,
            timeout=20,
            stdout=subprocess.DEVNULL,
            creationflags=WINDOWS_NO_WINDOW,
        )

    def _owned(self) -> bool:
        record = self.receipt.read_json()
        if not isinstance(record, dict) or set(record) != {
            "command",
            "version",
            "files",
        }:
            raise ValueError("Invalid launcher receipt")
        return record["files"] == self._fingerprints()

    def _fingerprints(self) -> dict[str, str | None]:
        result = {}
        for path in self._paths:
            digest = None
            if path.is_file() and path.resolve() == path:
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
            result[str(path)] = digest
        return result
