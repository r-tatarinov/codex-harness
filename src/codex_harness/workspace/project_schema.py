from typing import Annotated, Literal

from pydantic import BeforeValidator, Field, StrictBool, TypeAdapter

ExplicitConsent = Annotated[
    Literal[True], BeforeValidator(TypeAdapter(StrictBool).validate_python)
]

PackageManager = Literal["npm", "pnpm", "yarn"]
ProfileName = Literal["strict", "recommended", "custom"]
Language = Literal["python", "javascript", "typescript", "vue", "nuxt"]
Timeout = Annotated[int, Field(gt=0, le=2_147_483)]
