import subprocess


class PanelBusyError(RuntimeError):
    pass


OPERATION_ERRORS = (
    ImportError,
    OSError,
    ValueError,
    TypeError,
    KeyError,
    RuntimeError,
    subprocess.SubprocessError,
)
