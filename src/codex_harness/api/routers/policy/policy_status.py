from pydantic import BaseModel

from codex_harness.doctor.schema import DoctorStatus


class PolicyStatus(BaseModel):
    status: DoctorStatus
    digest: str | None = None
    detail: str
