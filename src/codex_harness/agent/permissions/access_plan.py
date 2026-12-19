import hashlib
import json
from dataclasses import dataclass

from codex_harness.agent.mcp.mcp_document import McpDocument

from .permission_document import PermissionDocument
from .permission_snapshot import PermissionSnapshot


@dataclass
class AccessPlan:
    snapshot: PermissionSnapshot
    permissions: PermissionDocument
    proposed: str
    mcp: McpDocument
    mcp_previous: str
    mcp_proposed: str
    revision: str
    diff: str

    @property
    def confirmation(self) -> str:
        return hashlib.sha256(
            json.dumps([self.revision, self.proposed, self.mcp_proposed]).encode()
        ).hexdigest()
