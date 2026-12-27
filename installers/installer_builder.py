import ast
import hashlib
import json
import os
import plistlib
import re
import shutil
import subprocess
import tempfile
import zipfile
from email.parser import BytesParser
from pathlib import Path


class InstallerBuilder:
    def __init__(self, wheel: Path, output: Path, pip_wheel: Path) -> None:
        self.wheel = wheel.resolve(strict=True)
        self.pip_wheel = pip_wheel.resolve(strict=True)
        self.output = output.resolve()
        self.sources = Path(__file__).parent
        self.version, self.contact = self._metadata(self.wheel, "codex-harness")
        self.pip_version, _ = self._metadata(self.pip_wheel, "pip")

    def build(self, platform: str) -> Path:
        self.output.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(
            prefix="harness-installer-build-"
        ) as temporary:
            root = Path(temporary)
            payload = self._payload(root)
            if platform == "payload":
                destination = self.output / f"codex-harness-{self.version}-setup.pyz"
                shutil.copyfile(payload, destination)
                return destination
            if platform == "linux":
                return self._linux(root, payload)
            if platform == "windows":
                return self._windows(root)
            if platform == "macos":
                return self._macos(root, payload)
            raise ValueError("Unsupported installer platform")

    def _metadata(self, wheel: Path, expected: str) -> tuple[str, str | None]:
        with zipfile.ZipFile(wheel) as archive:
            names = [
                name
                for name in archive.namelist()
                if name.endswith(".dist-info/METADATA")
            ]
            if len(names) != 1:
                raise ValueError("Expected one wheel distribution")
            metadata = BytesParser().parsebytes(archive.read(names[0]))
        if metadata.get("Name", "").lower().replace("_", "-") != expected:
            raise ValueError(f"Expected a {expected} wheel")
        version = metadata.get("Version", "")
        if not re.fullmatch(r"[0-9][A-Za-z0-9.!+-]*", version):
            raise ValueError("Invalid release version")
        return version, metadata.get("Author-email")

    def _payload(self, root: Path) -> Path:
        entries = {
            path.name: path.read_bytes()
            for path in (self.sources / "bootstrap").glob("*.py")
        }
        entries[self.wheel.name] = self.wheel.read_bytes()
        entries[self.pip_wheel.name] = self.pip_wheel.read_bytes()
        entries["LICENSE"] = (self.sources.parent / "LICENSE").read_bytes()
        with zipfile.ZipFile(self.wheel) as archive:
            entries["locking.py"] = archive.read("codex_harness/checks/file_lock.py")
            entries["storage.py"] = archive.read("codex_harness/checks/atomic_file.py")
        release = {
            "version": self.version,
            "contact": self.contact,
            "wheel": self.wheel.name,
            "sha256": hashlib.sha256(entries[self.wheel.name]).hexdigest(),
            "frontend_packages": self._frontend_packages(),
            "pip": {
                "version": self.pip_version,
                "wheel": self.pip_wheel.name,
                "sha256": hashlib.sha256(entries[self.pip_wheel.name]).hexdigest(),
            },
        }
        entries["release.json"] = (json.dumps(release, sort_keys=True) + "\n").encode()
        payload = root / "setup.pyz"
        with zipfile.ZipFile(payload, "w") as archive:
            for name, data in sorted(entries.items()):
                info = zipfile.ZipInfo(name)
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o644 << 16
                archive.writestr(info, data)
        return payload

    def _frontend_packages(self) -> list[str]:
        with zipfile.ZipFile(self.wheel) as archive:
            tree = ast.parse(
                archive.read("codex_harness/checks/analyzers/frontend/packages.py")
            )
        for statement in tree.body:
            if not isinstance(statement, ast.Assign):
                continue
            if not any(
                isinstance(target, ast.Name) and target.id == "PACKAGE_PINS"
                for target in statement.targets
            ):
                continue
            pins = ast.literal_eval(statement.value)
            if not isinstance(pins, dict) or any(
                not isinstance(value, str) or not isinstance(name, str)
                for name, value in pins.items()
            ):
                raise ValueError("Invalid frontend package pins in the release wheel")
            return [f"{name}@{value}" for name, value in sorted(pins.items())]
        raise ValueError("Release wheel does not contain its frontend package pins")

    def _linux(self, root: Path, payload: Path) -> Path:
        staging = root / "linux"
        staging.mkdir()
        shutil.copyfile(payload, staging / "setup.pyz")
        launch = staging / "launch.sh"
        shutil.copyfile(self.sources / "linux.sh", launch)
        launch.chmod(0o755)
        destination = self.output / f"codex-harness-{self.version}-setup.run"
        subprocess.run(
            [
                "makeself",
                "--nox11",
                "--sha256",
                staging.name,
                destination.name,
                "Codex Harness desktop setup",
                "./launch.sh",
            ],
            cwd=root,
            check=True,
        )
        shutil.move(root / destination.name, destination)
        return destination

    def _windows(self, root: Path) -> Path:
        shutil.copyfile(self.sources / "windows.iss", root / "windows.iss")
        shutil.copyfile(self.sources / "wsl-setup.ps1", root / "wsl-setup.ps1")
        compiler = shutil.which("iscc")
        if compiler is None:
            compiler = str(
                Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)"))
                / "Inno Setup 6/ISCC.exe"
            )
        subprocess.run(
            [
                compiler,
                f"/DHarnessVersion={self.version}",
                f"/O{self.output}",
                str(root / "windows.iss"),
            ],
            check=True,
        )
        return self.output / f"codex-harness-{self.version}-setup.exe"

    def _macos(self, root: Path, payload: Path) -> Path:
        staging = root / "macos"
        contents = staging / "Codex Harness Setup.app/Contents"
        executable = contents / "MacOS/setup"
        executable.parent.mkdir(parents=True)
        resources = contents / "Resources"
        resources.mkdir()
        shutil.copyfile(payload, resources / "setup.pyz")
        shutil.copyfile(self.sources / "macos.sh", executable)
        executable.chmod(0o755)
        metadata = plistlib.loads((self.sources / "macos.plist").read_bytes())
        metadata["CFBundleVersion"] = self.version
        metadata["CFBundleShortVersionString"] = self.version
        (contents / "Info.plist").write_bytes(plistlib.dumps(metadata))
        destination = self.output / f"codex-harness-{self.version}-setup.dmg"
        subprocess.run(
            [
                "hdiutil",
                "create",
                "-ov",
                "-format",
                "UDZO",
                "-volname",
                "Codex Harness Setup",
                "-srcfolder",
                str(staging),
                str(destination),
            ],
            check=True,
        )
        return destination
