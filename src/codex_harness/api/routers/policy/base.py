from litestar import Controller

from ...context import ProjectContext
from .schemas import PolicyStatus


class PolicyBaseRouter(Controller):
    def get_policy_status(self, project: ProjectContext) -> PolicyStatus:
        if not project.configured:
            return PolicyStatus(status="UNKNOWN", detail="Project not configured")
        policy = project.policy
        try:
            settings = policy.load()
            digest = policy.verify(settings)
        except (OSError, ValueError, TypeError, KeyError) as exc:
            return PolicyStatus(status="FAIL", detail=str(exc))
        return PolicyStatus(status="PASS", detail="Policy verified", digest=digest)
