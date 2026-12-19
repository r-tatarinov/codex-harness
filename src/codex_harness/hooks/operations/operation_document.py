from codex_harness.hooks.hook_input import HookInput
from codex_harness.hooks.hook_result import HookResult
from codex_harness.hooks.hook_status import HookStatus

from .operation_record import OperationRecord


class OperationDocument:
    INPUT = HookInput

    def parse_operation(self, raw: object, scope: str) -> OperationRecord:
        if not isinstance(raw, dict) or raw.get("scope") != scope:
            raise ValueError("Invalid operation scope")
        request = self.INPUT.identifier(raw.get("request"), "operation request")
        policy = self.INPUT.identifier(raw.get("policy"), "operation policy")
        result = self.parse_result(raw.get("result"))
        completed = raw.get("completed")
        files = raw.get("files")
        if type(completed) is not bool or not isinstance(files, dict):
            raise ValueError("Invalid operation completion or file fingerprints")
        if not completed and result.status in (
            HookStatus.PASS,
            HookStatus.CHECK_FAILED,
        ):
            raise ValueError("Verification outcome has no completion marker")
        if result.status == HookStatus.PASS and (not files):
            raise ValueError("PASS has no verified file coverage")
        if completed and result.status == HookStatus.PREPARED:
            raise ValueError("Preparation is not a completed verification")
        for name, fingerprint in files.items():
            self.INPUT.identifier(name, "operation file")
            self.INPUT.validate_fingerprint(fingerprint, "operation file")
        return OperationRecord(scope, request, policy, result, completed, files)

    def parse_result(self, raw: object) -> HookResult:
        if not isinstance(raw, dict):
            raise TypeError("Invalid operation result")
        status = HookStatus(
            self.INPUT.identifier(raw.get("status"), "operation status")
        )
        reason = self.INPUT.identifier(raw.get("reason"), "operation reason")
        return HookResult(status, reason)
