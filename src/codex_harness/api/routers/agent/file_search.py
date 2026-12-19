from pydantic import Field

from .chat_scope import ChatScope


class FileSearch(ChatScope):
    query: str = Field(max_length=1024)
