from dataclasses import dataclass
from typing import Self

from .model_choice import ModelChoice

ROLES = (
    "coordinator",
    "architecture",
    "planning",
    "exploration",
    "backend",
    "frontend",
    "visual",
    "debugging",
    "lint",
    "testing",
    "refactoring",
    "review",
)
PRIMARY = {"coordinator", "planning"}


@dataclass(frozen=True)
class OrchestrationProfile:
    name: str
    parallel: int
    roles: dict[str, ModelChoice | None]

    def lead(self, mode: str) -> ModelChoice:
        if mode == "plan" and (planner := self.roles["planning"]):
            return planner
        leader = self.roles["coordinator"]
        if not leader:
            raise ValueError("Choose a coordinator")
        return leader

    def guidance(self, *, session: bool = False) -> str:
        groups: dict[ModelChoice, list[str]] = {}
        for role, choice in self.roles.items():
            if role in PRIMARY or not choice:
                continue
            groups.setdefault(choice, []).append(role)
        scope = "Until this profile changes, " if session else "For this turn only, "
        if not groups:
            return scope + "work directly without delegating."
        assignments = "; ".join(
            f"{','.join(names)}={item.model}/{item.effort}"
            for item, names in groups.items()
        )
        return (
            f"{scope}the selected Harness profile requests delegation of independent work "
            f"to at most {self.parallel} concurrent Codex subagents when permitted. Do simple work directly. "
            "Give each a bounded task and distinct files, no further delegation. "
            "For spawn_agent use fork_turns=none, supply context and use the role as task_name. "
            "Profile model/reasoning_effort selections when supported: "
            f"{assignments}. Handle other work yourself. Wait, integrate and verify."
        )

    @classmethod
    def parse(cls, data: object) -> Self:
        if not isinstance(data, dict) or data.keys() != {"name", "parallel", "roles"}:
            raise ValueError("Invalid orchestration profile")
        name, parallel, roles = data["name"], data["parallel"], data["roles"]
        if (
            not isinstance(name, str)
            or not name.strip()
            or len(name) > 60
            or not name.isprintable()
        ):
            raise ValueError("Invalid profile name")
        if type(parallel) is not int or not 1 <= parallel <= 8:
            raise ValueError("Choose between 1 and 8 parallel agents")
        if not isinstance(roles, dict) or roles.keys() != set(ROLES):
            raise ValueError("Invalid orchestration roles")
        choices: dict[str, ModelChoice | None] = {}
        for role in ROLES:
            value = roles[role]
            if value is None and role != "coordinator":
                choices[role] = None
                continue
            choices[role] = ModelChoice.parse(value)
        return cls(name.strip(), parallel, choices)
