from pydantic import BaseModel


class AccountProfile(BaseModel, strict=True):
    type: str
    email: str | None = None
    planType: str | None = None
    workspaceName: str | None = None
