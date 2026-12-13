from litestar import Controller

from ...context import ProjectContext
from .schemas import PolicyStatus


class PolicyBaseRouter(Controller):
    def get_policy_status(self, project: ProjectContext) -> PolicyStatus:
        if not project.configured:
            return PolicyStatus(status="UNKNOWN", detail="Workspace not configured")
        policy = project.policy
        try:
            digest = (
                policy.defaults.verify()
                if project.global_scope
                else policy.verify(policy.load())
            )
        except (OSError, ValueError, TypeError, KeyError) as exc:
            return PolicyStatus(status="FAIL", detail=str(exc))
        return PolicyStatus(status="PASS", detail="Policy verified", digest=digest)
