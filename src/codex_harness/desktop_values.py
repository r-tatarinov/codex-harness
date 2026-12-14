import base64
import plistlib
import shlex
import struct
import subprocess
from pathlib import Path

from . import __version__


def desktop_entry(command: list[str], icon: Path, *, startup: bool = False) -> str:
    arguments = []
    for argument in command:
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


def mac_launcher(command: list[str]) -> str:
    return "#!/bin/sh\nexec " + shlex.join(command) + "\n"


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


def startup_metadata(command: list[str], log: Path) -> bytes:
    return plistlib.dumps(
        {
            "Label": "net.codex-harness.panel",
            "ProgramArguments": command,
            "RunAtLoad": True,
            "StandardOutPath": str(log),
            "StandardErrorPath": str(log),
        }
    )


def windows_icon(png: bytes) -> bytes:
    return (
        struct.pack("<HHHBBBBHHII", 0, 1, 1, 192, 192, 0, 0, 1, 32, len(png), 22) + png
    )


def mac_icon(png: bytes) -> bytes:
    chunk = b"ic09" + struct.pack(">I", len(png) + 8) + png
    return b"icns" + struct.pack(">I", len(chunk) + 8) + chunk


def windows_shortcut(target: Path, command: list[str], icon: Path) -> str:
    import_command = subprocess.list2cmdline(command[1:])
    values = [str(target), command[0], import_command, str(icon)]
    filename, executable, arguments, image = [
        "'" + value.replace("'", "''") + "'" for value in values
    ]
    script = (
        "$ErrorActionPreference='Stop'; "
        "$shell=New-Object -ComObject WScript.Shell; "
        f"$link=$shell.CreateShortcut({filename}); "
        f"$link.TargetPath={executable}; $link.Arguments={arguments}; "
        f"$link.IconLocation={image}; "
        "$link.Description='Codex Harness desktop launcher'; "
        "$link.WindowStyle=7; $link.Save()"
    )
    return base64.b64encode(script.encode("utf-16le")).decode("ascii")
