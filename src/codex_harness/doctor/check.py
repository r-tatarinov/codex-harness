from dataclasses import dataclass

from codex_harness.doctor.schema import DoctorStatus


@dataclass(frozen=True)
class Check:
    name: str
    status: DoctorStatus
    detail: str
