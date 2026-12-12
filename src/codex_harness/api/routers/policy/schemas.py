from pydantic import BaseModel

from ....doctor.schema import DoctorStatus


class PolicyStatus(BaseModel):
    status: DoctorStatus
    digest: str | None = None
    detail: str
