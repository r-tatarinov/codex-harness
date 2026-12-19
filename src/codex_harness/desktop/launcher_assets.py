import base64
import plistlib
import shlex
import struct
import subprocess
from pathlib import Path

from codex_harness import __version__


class LauncherAssets:
    def __init__(self, command: list[str]) -> None:
        self.command = command

    def desktop_entry(self, icon: Path, *, startup: bool = False) -> str:
        arguments = []
        for argument in self.command:
            value = argument.replace("%", "%%")
            for character in ("\\", '"', "`", "$"):
                value = value.replace(character, "\\" + character)
            arguments.append('"' + value + '"')
        return "\n".join(
            [
                "[Desktop Entry]",
                "Type=Application",
                "Name=Codex Harness",
                "Comment=Open the local Codex Harness dashboard",
                "Exec=" + " ".join(arguments),
                f"Icon={icon}",
                "Terminal=false",
                "Categories=Development;",
                "StartupNotify=false" if startup else "StartupNotify=true",
                "",
            ]
        )

    def shell_launcher(self, directory: Path | None = None) -> str:
        script = "#!/bin/sh\n"
        if directory is not None:
            script += "cd " + shlex.quote(str(directory)) + " || exit\n"
        return script + "exec " + shlex.join(self.command) + "\n"

    def startup_metadata(self, log: Path) -> bytes:
        return plistlib.dumps(
            {
                "Label": "net.codex-harness.panel",
                "ProgramArguments": self.command,
                "RunAtLoad": True,
                "StandardOutPath": str(log),
                "StandardErrorPath": str(log),
            }
        )

    def windows_shortcut(self, target: Path, icon: Path) -> str:
        import_command = subprocess.list2cmdline(self.command[1:])
        values = [str(target), self.command[0], import_command, str(icon)]
        filename, executable, arguments, image = [
            "'" + value.replace("'", "''") + "'" for value in values
        ]
        script = f"$ErrorActionPreference='Stop'; $shell=New-Object -ComObject WScript.Shell; $link=$shell.CreateShortcut({filename}); $link.TargetPath={executable}; $link.Arguments={arguments}; $link.IconLocation={image}; $link.Description='Codex Harness desktop launcher'; $link.WindowStyle=7; $link.Save()"
        return base64.b64encode(script.encode("utf-16le")).decode("ascii")

    def windows_background_script(self, stdin: str, stdout: str, stderr: str) -> str:
        executable = "'" + self.command[0].replace("'", "''") + "'"
        arguments = (
            "'" + subprocess.list2cmdline(self.command[1:]).replace("'", "''") + "'"
        )
        output = "'" + stdout.replace("'", "''") + "'"
        errors = "'" + stderr.replace("'", "''") + "'"
        source = "'" + stdin.replace("'", "''") + "'"
        return f"$ErrorActionPreference='Stop'\nStart-Process -FilePath {executable} -ArgumentList {arguments} -NoNewWindow -Wait -RedirectStandardInput {source} -RedirectStandardOutput {output} -RedirectStandardError {errors}\n"

    @staticmethod
    def mac_metadata() -> bytes:
        return plistlib.dumps(
            {
                "CFBundleName": "Codex Harness",
                "CFBundleDisplayName": "Codex Harness",
                "CFBundleIdentifier": "net.codex-harness.desktop",
                "CFBundleExecutable": "codex-harness",
                "CFBundlePackageType": "APPL",
                "CFBundleVersion": __version__,
                "CFBundleShortVersionString": __version__,
                "CFBundleIconFile": "harness.icns",
                "LSUIElement": False,
            }
        )

    @staticmethod
    def windows_icon(png: bytes) -> bytes:
        return (
            struct.pack("<HHHBBBBHHII", 0, 1, 1, 192, 192, 0, 0, 1, 32, len(png), 22)
            + png
        )

    @staticmethod
    def mac_icon(png: bytes) -> bytes:
        chunk = b"ic09" + struct.pack(">I", len(png) + 8) + png
        return b"icns" + struct.pack(">I", len(chunk) + 8) + chunk
