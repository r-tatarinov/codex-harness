---
title: "Hooks and baseline comparison"
description: "Understand the two baselines, how Codex receives diagnostics and when a change fails the quality gate."
position: 2
icon: i-lucide-workflow
---

# Hooks and baseline comparison

## From prompt to final check

| Codex event | What Harness does |
| --- | --- |
| `UserPromptSubmit` | Runs the selected project checks, freezes the request baseline and supplies [KISS guidance](cli.md#project-instructions) when it is absent from the retained context. |
| `PreToolUse` | Captures files about to change through `apply_patch` and checks the retry budget. |
| `PostToolUse` | Compares changed files against their state immediately before this patch. |
| `Stop` | Compares the project against the original request baseline, including unchanged consumers. |
| `SessionStart` with `compact` | Restores engineering guidance after context compaction without running analyzers or replacing a baseline. |

Both `PREPARED` and `CHECK_UNAVAILABLE` deliver missing guidance. The latter also reports the failure. Successful file-check statuses remain available in hook diagnostics without adding model context. Regressions and unavailable checks still reach Codex. Guidance delivery uses a bounded incremental index of the native transcript; unreadable or unsupported history falls back to sending the instruction. Setup registers the compact lifecycle hook alongside the four quality gates; review its trust in Codex `/hooks`. Existing four-hook installations continue checking code.

The file stage skips typed ESLint and compiler work. The project stage can detect changes made outside `apply_patch` if Codex delivers both boundary events with stable session, directory and turn identifiers. Deleted files need no file check.

## Reading a regression

With Ruff C901 set to 10, suppose `articles.py` already contains a function called `render_article` with complexity 12. These are independent edits against the same starting point.

| Edit | Result |
| --- | --- |
| 12 → 11 or 12 → 12 | Pass, even though Ruff still reports C901 |
| 12 → 13 | Fail with `` `render_article` is too complex (13 > 10) `` |
| 12 → 11 and an unused `import os` in `export.py` | Fail with F401 in the other file |

Metrics match by file, analyzer, rule and qualified symbol. Crossing a limit for the first time fails. Below-limit increases without diagnostics are invisible. Ordinary findings match by file, analyzer, rule and message. A second occurrence counts as new. Moving a line alone does not.

## Agent corrections

PostToolUse leaves the edit on disk and returns the regression to Codex. The agent can remove the unused import or simplify the function. No additional language model decides the result.

The default file limit is three consecutive failures. A successful comparison resets it. Stop can request up to three continuations against the same request baseline. Unchanged failing input stops repeated continuations. Replayed file events do not consume another attempt.

If an analyzer fails or times out, `CHECK_UNAVAILABLE` lets the agent continue without `PASS` or spending a correction attempt. Confirmed regressions still block completion, and policy or protocol violations remain blocking. An incomplete baseline is never rebuilt from edited files. Start a new request after restoring the tool.
