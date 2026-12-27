from pydantic import Field

from codex_harness.api.routers.agent.chat_scope import ChatScope


class ProfileQuery(ChatScope):
    preview: str | None = Field(default=None, min_length=1, max_length=64)
