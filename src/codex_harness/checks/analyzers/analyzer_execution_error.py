class AnalyzerExecutionError(RuntimeError):
    def __init__(self, failures: dict[str, Exception]) -> None:
        self.failures = failures
        details = "; ".join(
            f"{name} ({type(error).__name__}): {error}"
            for name, error in failures.items()
        )
        super().__init__(f"Verification incomplete: {details}".replace("\0", "\ufffd"))
