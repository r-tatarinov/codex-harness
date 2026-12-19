import re


class BlackParser:
    SYNTAX_REPORTS = (
        re.compile(
            "error: cannot parse(?: for target version [^:]+)?: (?P<path>.+):(?P<line>\\d+):(?P<column>\\d+)"
        ),
        re.compile(
            "error: cannot format (?P<path>.+): Cannot parse(?: for target version [^:]+)?: (?P<line>\\d+):(?P<column>\\d+): .*"
        ),
    )

    def parse(self, output: str, status: int) -> dict[str, list[int] | None]:
        findings = self._findings(output)
        expected = 1 if findings else 0
        if any(location is not None for location in findings.values()):
            expected = 123
        if status != expected:
            raise RuntimeError(output.strip() or f"Black failed with status {status}")
        return findings

    def _findings(self, output: str) -> dict[str, list[int] | None]:
        findings: dict[str, list[int] | None] = {}
        for line in output.splitlines():
            if line.startswith("would reformat "):
                findings[line.removeprefix("would reformat ")] = None
                continue
            if not line.startswith("error: "):
                continue
            path, location = self._syntax_error(line)
            findings[path] = location
        return findings

    def _syntax_error(self, line: str) -> tuple[str, list[int]]:
        for pattern in self.SYNTAX_REPORTS:
            match = pattern.fullmatch(line)
            if match is not None:
                return (match["path"], [int(match["line"]), int(match["column"]) + 1])
        raise RuntimeError(line)
