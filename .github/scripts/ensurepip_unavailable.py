import importlib.abc
import io
import os
import sys
from collections.abc import Sequence
from importlib.machinery import ModuleSpec
from pathlib import Path
from types import ModuleType


class EnsurepipUnavailable(importlib.abc.MetaPathFinder):
    def find_spec(
        self,
        fullname: str,
        path: Sequence[str] | None = None,
        target: ModuleType | None = None,
    ) -> ModuleSpec | None:
        if fullname == "ensurepip" or fullname.startswith("ensurepip."):
            raise ModuleNotFoundError(
                "ensurepip deliberately unavailable", name=fullname
            )
        return None


sys.meta_path.insert(0, EnsurepipUnavailable())
log = os.environ.get("HARNESS_INSTALLER_LOG")
if log and sys.argv[0].endswith(".pyz") and "--preview" not in sys.argv:
    with Path(log).open("a", encoding="utf-8") as stream:
        sys.stdout = io.TextIOWrapper(
            io.FileIO(os.dup(stream.fileno()), "w"),
            encoding="utf-8",
            write_through=True,
        )
        sys.stderr = sys.stdout
