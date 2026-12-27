from pydantic import Field

from codex_harness.api.routers.agent.chat_scope import ChatScope


class ProfileChange(ChatScope):
    choice: str = Field(min_length=1, max_length=64)
    revision: str = Field(pattern="^[a-f0-9]{64}$")
    profiles: dict[str, dict] | None = Field(default=None, max_length=64)
