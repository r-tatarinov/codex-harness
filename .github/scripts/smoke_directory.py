import errno
import time
from tempfile import TemporaryDirectory


class SmokeDirectory(TemporaryDirectory):
    def cleanup(self) -> None:
        deadline = time.monotonic() + 5
        while True:
            try:
                super().cleanup()
                return
            except OSError as error:
                if (
                    error.errno != errno.ENOTEMPTY
                    and getattr(error, "winerror", 0) != 32
                ):
                    raise
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.1)
