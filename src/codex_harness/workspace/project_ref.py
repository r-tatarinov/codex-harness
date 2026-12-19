import hashlib
from pathlib import Path

from pydantic import (
    BaseModel,
)


class ProjectRef(BaseModel):
    id: str
    name: str
    root: str

    @classmethod
    def from_root(cls, root: Path) -> "ProjectRef":
        path = str(root)
        return cls(
            id=hashlib.sha256(path.encode()).hexdigest(),
            name=root.name or path,
            root=path,
        )
