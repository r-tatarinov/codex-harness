import subprocess

OPERATION_ERRORS = (
    ImportError,
    OSError,
    ValueError,
    TypeError,
    KeyError,
    RuntimeError,
    subprocess.SubprocessError,
)
