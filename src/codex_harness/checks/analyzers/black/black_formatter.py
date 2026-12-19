import io
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from contextlib import redirect_stderr, redirect_stdout
from functools import partial
from pathlib import Path

import black
from black.files import find_project_root

from .black_parser import BlackParser


class BlackFormatter:
    PARSER = BlackParser

    def __init__(self, workers: int) -> None:
        self.parser = self.PARSER()
        self.workers = workers

    def run(self, options: list[str], paths: list[str]) -> dict[str, list[int] | None]:
        groups: dict[Path | None, list[str]] = {}
        for path in paths:
            root, _ = find_project_root((os.path.dirname(path),))
            groups.setdefault(root, []).append(path)
        findings: dict[str, list[int] | None] = {}
        for files in groups.values():
            findings.update(self._check(options, files))
        return findings

    def format_sources(
        self, options: list[str], documents: list[tuple[str, str]]
    ) -> dict[str, str]:
        format_source = partial(self._format_source, options=options)
        result: dict[str, str] = {}
        if len(documents) < 2:
            for document in documents:
                result.update(format_source(document))
            return result
        with ProcessPoolExecutor(max_workers=min(self.workers, len(documents))) as pool:
            for formatted in pool.map(
                format_source,
                sorted(documents, key=lambda document: len(document[1]), reverse=True),
            ):
                result.update(formatted)
        return result

    def _format_source(
        self, document: tuple[str, str], *, options: list[str]
    ) -> dict[str, str]:
        path, source = document
        arguments = ["--quiet", *options, "--stdin-filename", path, "-"]
        with black.main.make_context("black", arguments, obj={}) as context:
            values = context.params
            self._validate(values)
            report = black.Report(check=True, quiet=True)
            with redirect_stderr(io.StringIO()) as errors:
                sources = self._sources(values, report)
            if report.return_code:
                raise RuntimeError(errors.getvalue().strip())
            if not sources:
                return {}
            with (
                io.BytesIO() as buffer,
                io.TextIOWrapper(io.BytesIO(source.encode("utf-8"))) as stream,
                io.TextIOWrapper(buffer, encoding="utf-8", newline="") as output,
                redirect_stdout(output),
            ):
                previous = sys.stdin
                sys.stdin = stream
                try:
                    black.format_stdin_to_stdout(
                        fast=values["fast"],
                        write_back=black.WriteBack.YES,
                        mode=self._mode(values),
                    )
                finally:
                    sys.stdin = previous
                output.flush()
                return {path: buffer.getvalue().decode("utf-8")}

    def _check(
        self, options: list[str], paths: list[str]
    ) -> dict[str, list[int] | None]:
        arguments = ["--check", "--verbose", "--no-cache", *options]
        with black.main.make_context(
            "black", [*arguments, "--", *paths], obj={}
        ) as context:
            values = context.params
            self._validate(values)
            mode = self._mode(values)
            report = black.Report(check=True, verbose=True)
            with redirect_stderr(io.StringIO()) as log:
                sources = self._sources(values, report)
                findings = self.parser.parse(log.getvalue(), report.return_code)
            check = partial(self._format, mode=mode, fast=values["fast"])
            if len(sources) < 2:
                for path in sources:
                    findings.update(check(path))
                return findings
            with ProcessPoolExecutor(
                max_workers=min(self.workers, len(sources))
            ) as pool:
                for result in pool.map(
                    check,
                    sorted(
                        sources, key=lambda source: source.stat().st_size, reverse=True
                    ),
                    chunksize=1,
                ):
                    findings.update(result)
            return findings

    def _sources(self, values: dict, report: black.Report) -> set[Path]:
        root, _ = find_project_root(
            values["src"], stdin_filename=values["stdin_filename"]
        )
        return black.get_sources(
            root=root,
            src=values["src"],
            quiet=values["quiet"],
            verbose=values["verbose"],
            include=values["include"],
            exclude=values["exclude"],
            extend_exclude=values["extend_exclude"],
            force_exclude=values["force_exclude"],
            report=report,
            stdin_filename=values["stdin_filename"],
        )

    def _format(
        self, path: Path, *, mode: black.Mode, fast: bool
    ) -> dict[str, list[int] | None]:
        report = black.Report(check=True, verbose=True)
        with redirect_stderr(io.StringIO()) as log:
            black.reformat_one(
                path,
                fast=fast,
                write_back=black.WriteBack.CHECK,
                mode=mode,
                report=report,
                no_cache=True,
            )
            return self.parser.parse(log.getvalue(), report.return_code)

    def _validate(self, values: dict) -> None:
        if sys.version_info[:3] == (3, 12, 5):
            raise RuntimeError(
                "Black AST safety checks require Python 3.12.6+ or Python 3.12.4"
            )
        required = values["required_version"]
        if required and required not in {
            black.__version__,
            black.__version__.split(".")[0],
        }:
            raise ValueError(
                f"Black requires version {required}; installed {black.__version__}"
            )
        if values["pyi"] and values["ipynb"]:
            raise ValueError("Black cannot enable both pyi and ipynb")
        if values["enable_unstable_feature"] and not (
            values["preview"] or values["unstable"]
        ):
            raise ValueError("Black unstable features require preview or unstable mode")
        if values["line_ranges"]:
            raise ValueError("Black line ranges cannot cover a complete project check")

    def _mode(self, values: dict) -> black.Mode:
        return black.Mode(
            target_versions=set(values["target_version"]),
            line_length=values["line_length"],
            is_pyi=values["pyi"],
            is_ipynb=values["ipynb"],
            skip_source_first_line=values["skip_source_first_line"],
            string_normalization=not values["skip_string_normalization"],
            magic_trailing_comma=not values["skip_magic_trailing_comma"],
            preview=values["preview"],
            unstable=values["unstable"],
            python_cell_magics=set(values["python_cell_magics"]),
            enabled_features=set(values["enable_unstable_feature"]),
        )
