from pydantic import Field

from codex_harness.api.routers.agent.thread_request import ThreadRequest


class FileView(ThreadRequest):
    path: str = Field(min_length=1, max_length=4096)
    tree: bool = False
