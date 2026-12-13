---
title: "Getting started"
description: "Install Codex Harness, preview your first project policy and verify hook activation in OpenAI Codex CLI."
position: 1
icon: i-lucide-rocket
---

# Getting started

Codex Harness is an independent open-source tool by Roman Tatarinov. It runs static analyzers around Codex edits and reports regressions to the agent. Existing findings form the baseline. You can adopt checks in a legacy repository without cleaning up every old warning.

## Try a Python project

Use Python 3.12 or later in an environment available to Codex. From a trusted Python repository, preview setup without writing project settings.

```sh
python -m pip install "codex-harness[init,pwa]"
codex-harness init --non-interactive --dry-run
```

Check the proposed analyzers, limits and hook commands. Run the interactive installer to review and apply the changes.

```sh
codex-harness init
```

Use Space to select, Enter to keep a choice and **Preview and apply changes** to confirm. Restart Codex, review the four events in `/hooks` and start a new request.

## See a finding

In a disposable Python project, create a file containing an unused import. Run the file check from the same directory.

```sh
printf 'import os\n' > harness_example.py
codex-harness-check harness_example.py
```

With the default Ruff rules, expect F401 and exit status 1. Remove the unused import and repeat. A clean file returns 0. This command reports current findings. For a baseline comparison, ask Codex to edit an existing file in a new turn and inspect the hook results.

## Choose a setup

- Install the base package for unattended use, `[init]` for the terminal menu or `[pwa]` for the dashboard.
- Run `codex-harness init --global --pwa` to configure trusted projects together. Use `codex-harness ui` to reopen the dashboard.
- Python checks and the packaged dashboard require no Node.js. Frontend analysis uses Node.js and dependencies installed in the target project.

Run `codex-harness doctor` to diagnose missing tools. Review the [CLI guide](cli.md) for flags and the [hook lifecycle](hooks.md) for comparison rules.
