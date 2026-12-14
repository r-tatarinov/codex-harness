import re


def parse_report(status: int, output: str) -> dict[str, list[int] | None]:
    findings: dict[str, list[int] | None] = {}
    expected = 0
    for line in output.splitlines():
        if line.startswith("would reformat "):
            findings[line.removeprefix("would reformat ")] = None
            expected = max(expected, 1)
        elif line.startswith("error: "):
            match = re.fullmatch(
                r"error: cannot parse(?: for target version [^:]+)?: (.+):(\d+):(\d+)",
                line,
            )
            if not match:
                raise RuntimeError(line)
            findings[match[1]] = [int(match[2]), int(match[3]) + 1]
            expected = 123
    if status != expected:
        raise RuntimeError(output.strip() or f"Black failed with status {status}")
    return findings
