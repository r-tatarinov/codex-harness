import hashlib
from pathlib import Path

from ..checks.analyzers.catalog import CONFIGURATIONS
from ..checks.config.validation import ConfigurationValidator
from .project_schema import Draft, ProjectRef


def reference(root: Path) -> ProjectRef:
    path = str(root)
    return ProjectRef(
        id=hashlib.sha256(path.encode()).hexdigest(),
        name=root.name or path,
        root=path,
    )


def validate_python(draft: Draft) -> dict:
    raw = draft.python.model_dump(exclude_none=True)
    ConfigurationValidator(CONFIGURATIONS).validate(raw)
    return raw
