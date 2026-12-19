from codex_harness.api.routers.agent.chat_scope import ChatScope


class SkillScope(ChatScope):
    refresh: bool = False
