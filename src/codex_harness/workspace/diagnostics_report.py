from pydantic import BaseModel

from codex_harness.doctor.check import Check
from codex_harness.doctor.schema import DoctorStatus


class DiagnosticsReport(BaseModel):
    result: DoctorStatus
    checks: tuple[Check, ...]
