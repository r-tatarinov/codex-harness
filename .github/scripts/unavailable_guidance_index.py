from codex_harness.checks.atomic_file import AtomicFile


class UnavailableGuidanceIndex(AtomicFile):
    def write_json(self, value: object) -> None:
        raise OSError("Index is unavailable")
