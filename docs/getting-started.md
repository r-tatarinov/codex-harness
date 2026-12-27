---
title: "Getting started"
description: "Install Codex Harness, open a project chat and check your first Codex edit for new warnings. Choose the desktop installer or terminal setup."
position: 1
icon: i-lucide-rocket
---

# Getting started

Codex Harness compares analyzer results before and after a Codex edit. Existing warnings form the baseline. You need Python 3.12+ and a Codex client with hook support.

## Start with the workspace

1. Run the [installer for your platform](https://github.com/r-tatarinov/codex-harness/releases/latest), then open the local address it shows. For a virtual environment, follow the [PyPI instructions](dashboard.md#open-the-installer).
2. In **Global → Settings → Languages**, choose the languages to check and select **Save**. If prompted, review the changes and select **Check and apply**.
3. Restart Codex and confirm the hooks in `/hooks`. The workspace shows registrations. Only Codex can confirm that the hooks are active.
4. Sign in to Codex Desktop or Codex CLI, open **Chat → Add project → Choose folder** and select a trusted project. Ask for a small edit and open **Quality** to compare the results.

Global setup leaves project files and dependencies untouched. To configure one project from the terminal, follow the example below.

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

Use Space to select, Enter to keep a choice and **Preview and apply changes** to confirm. Restart Codex, review the Harness events in `/hooks` and start a new request.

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
- Python checks and the packaged dashboard work without Node.js. Frontend analysis uses Node.js and [shared or project tools](analyzers.md).

Run `codex-harness doctor` to diagnose missing tools. Review the [CLI guide](cli.md) for flags and the [hook lifecycle](hooks.md) for comparison rules.
