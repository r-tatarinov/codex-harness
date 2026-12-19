from typing import Annotated

from pydantic import Field

Answers = dict[str, Annotated[str, Field(max_length=16384)]]
