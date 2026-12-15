from ..agent.schemas import Input


class ReportRequest(Input):
    include_unknown: bool = False
