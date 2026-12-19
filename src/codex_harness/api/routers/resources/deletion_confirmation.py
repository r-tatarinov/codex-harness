from codex_harness.api.routers.resources.storage_record import StorageRecord
from codex_harness.workspace.project_schema import ExplicitConsent


class DeletionConfirmation(StorageRecord):
    confirmed: ExplicitConsent
