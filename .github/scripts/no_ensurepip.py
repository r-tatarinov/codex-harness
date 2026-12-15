import importlib.abc
import sys
from collections.abc import Sequence
from importlib.machinery import ModuleSpec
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
