---
title: "CLI and installation"
description: "Run the interactive installer, configure local and global hooks, approve policy changes and diagnose a project."
position: 5
icon: i-lucide-terminal
---

# CLI and installation

Harness runs on Python 3.12 or later. Install `codex-harness` for non-interactive use, `codex-harness[init]` for the terminal menu, or `codex-harness[init,pwa]` for both installers. The release wheel includes the dashboard assets. Building the interface from a checkout requires [one extra build step](verification.md#dashboard-and-distribution).

## Local interface

```sh
python -m pip install "codex-harness[pwa]"
codex-harness init --pwa --cwd /path/to/project
codex-harness ui --cwd /path/to/project --no-browser --port 8765
```

Choose one launcher. `init --global --pwa` opens the global wizard. `init --pwa` opens the project wizard even for an initialized project. `ui` opens the dashboard for the current project or **Global** if no project is recognized. Home, Codex home and filesystem roots always use the global workspace. Use `--cwd` to open a project explicitly. All launchers accept `--no-browser` and `--port`. Leave the process running while using the app. Stop it with Ctrl+C.

The default origin is `http://127.0.0.1:8765`. If a browser cannot open, follow the private one-use link in the terminal. Do not share that link. For remote use, forward the same loopback port to the local browser. If the port is occupied, stop the other process or change `--port`. A different port creates a separate app origin.

- The workspace menu in the top right lists **Global**, up to 20 recently opened directories and trusted Codex projects, even before setup. Search by name or path. Switching keeps the section open, asks before discarding edits and changes the active workspace for all tabs. Other tabs must reload. Switching neither grants trust nor changes where hooks run.
- **Installation**, **Analyzers**, **Profiles**, **Rules** and **Settings** edit a single draft for the selected workspace. Review changes and confirm the target before applying them. Custom starts from Strict. In standalone mode, Python rule edits affect the shared quality configuration and need separate confirmation.
- Only allow execution for projects you trust. Local analyzer configuration, package installation and Nuxt preparation can run third-party code. Dependency installation may change manifests and lockfiles. Review the resulting policy again before approval. An interrupted or failed installation can leave changes on disk. Reload, inspect the files and generate a new preview before retrying.
- **Hooks** shows the four events, their registration files and conflicts. Setup can increase an insufficient timeout on an exact local Harness registration. Disabling removes only recognized local registrations, retaining configuration, packages and unrelated hooks. Inherited or customized registrations require manual review. Restart Codex, confirm `/hooks` and start a new request after a policy change.
- **Diagnostics** runs doctor with permission. Global diagnostics inspect installation, shared policy, user hooks and storage, and exercise the hooks in isolation. Select a project for dependency checks and manual file checks. File checks take project-relative paths and report current findings without a baseline comparison. Copying a report includes check names and statuses only.
- **Settings** offers English and Russian, system/light/dark display and browser installation when supported. An installed app can reopen its static shell offline. Restart `codex-harness ui` on the same origin to resume. After the browser session expires, use a new launch link. Reload when an app update is offered after saving your work.

## Global settings

```sh
codex-harness init --global --dry-run
codex-harness init --global --non-interactive --yes
```

Use `init --global` for the terminal menu or `init --global --pwa` for the graphical wizard. Review and approve the user hooks and defaults once. Automatic checks run in current and future projects marked `trust_level = "trusted"` in the user Codex `config.toml`. A closer untrusted entry takes precedence. Project tools may execute code. Review trust in Codex and restart it after changing hooks.

Harness stores defaults in `~/.codex/harness/config/global.toml` and uses the user's Codex hooks. The global analyzer list is a pool. Python, JavaScript and mixed projects use the matching tools. Select both compilers here to use `tsc` for TypeScript and `vue-tsc` for Vue or Nuxt. Frontend packages stay local. Dependency installation, Nuxt preparation, additional policy files and instructions remain project decisions.

An inherited project needs no local initialization. Select it in the workspace menu or use `init --cwd PATH` for exceptions. Only differences are saved in `.codex/harness.toml` with `inherit_global = true`. Lists replace the corresponding global list. Rule and limit tables override individual keys, for example `C901` under `[python.tools.ruff.limits]`. **Use global settings** on the project dashboard previews a return to inheritance. An existing configuration keeps its schema and inheritance markers.

Global setup leaves standalone configurations and project hook files untouched. If a project already registered hooks, review `init --cwd PATH --dry-run` and apply the project plan once. It converts the settings to differences and removes exact local duplicates. Check customized registrations manually. Select **Global** or rerun `init --global` to review changes to shared policy.

## Initialize

```sh
codex-harness init --cwd /path/to/project
codex-harness init --cwd /path/to/project --non-interactive --dry-run
codex-harness init --cwd /path/to/project --non-interactive --yes \
  --languages python,javascript,typescript,vue \
  --analyzers ruff,flake8,eslint,prettier,vue-tsc --profile strict
```

The wizard detects the stack, preselects languages/analyzers, selects the profile and displays the exact configuration/hook changes before applying them. Optional interactive dependencies are unnecessary for non-interactive use. Existing project choices are retained unless explicitly overridden. Re-running init does not duplicate handlers or replace unrelated hooks. Conflicting duplicate Harness handlers, another installation path, insufficient existing timeouts or asynchronous gates require an explicit configuration correction. Changed files receive `.bak` backups.

Interactive setup uses a main menu. Up/Down moves through choices, Space toggles a checkbox, and Enter keeps the selection in the current draft and returns to the menu. Ctrl+C inside a section discards that section's edits; other draft choices remain. Exit from the main menu asks before discarding unapplied edits. Preview offers a return to the menu or explicit application; `--yes` skips the application confirmation. Successful application returns to the menu, and applying the same settings again in that session does not repeat installation or Nuxt preparation.

For new projects, changing languages updates suggested analyzers until you edit the analyzer selection yourself. Existing configurations and explicit `--analyzers` values are preserved. **Select defaults for chosen languages** deliberately replaces the selection and re-enables automatic suggestions. Invalid selections can be corrected without restarting; custom rule overrides are never silently removed when changing profiles. Changes remain in memory until application. An application failure may leave configuration files or dependencies changed, as reported by the installer; correct the issue and retry or run doctor.

Use `--install-deps` only when you intend to install missing project development dependencies. `--package-manager npm|pnpm|yarn` overrides packageManager/lockfile detection. Multiple conflicting lockfiles require an explicit choice. Node and the package manager must already be installed; Harness never installs either. Existing dependencies are retained. Harness checks the proposed settings before writing configuration. A failed validation leaves the policy unapproved. Check the project for changes made by package managers or Nuxt before retrying.

Nuxt requires generated project types. `--prepare-nuxt` explicitly authorizes the installed local Nuxt CLI to prepare types during each full project check. If generated types are initially absent, init also uses the authorized full compiler pass to prepare them before validation. Otherwise prepare types yourself. No Nuxt command runs in file hooks or doctor. Both modes use vue-tsc, including template checking. `--no-prepare-nuxt` removes that consent.

### Project instructions

The terminal menu and the PWA's Environment step leave the project's root `AGENTS.md` unchanged by default. Disabling Harness also leaves it in place. Unattended runs edit it only with an explicit `--instructions` choice.

```sh
codex-harness init --cwd /path/to/project --instructions install --dry-run
codex-harness init --cwd /path/to/project --instructions install --non-interactive --yes
```

`install` creates the file if missing or updates one English block between `<!-- codex-harness:begin -->` and `<!-- codex-harness:end -->`. Use `remove` in both commands to review and remove only that block. The file stays in place. `keep` skips edits, including updates. Project instructions take priority. The preview shows the block diff without copying surrounding instructions. Ambiguous markers require manual review.

Harness leaves an existing `AGENTS.override.md` and global instructions alone. It skips installation with a warning when a root override is present, creating instructions would hide a configured fallback, or the proposed file exceeds the detected `project_doc_max_bytes` limit. [Codex discovers instructions](https://learn.chatgpt.com/docs/agent-configuration/agents-md) from the project root down to the working directory. Nested instructions and the combined size limit can affect the final result. Start a new Codex session after changing instructions.

## Project configuration

```toml
schema_version = 1
profile = "strict"
languages = ["javascript", "typescript", "vue"]
analyzers = ["eslint", "prettier", "vue-tsc"]
exclude = ["coverage/*"]
policy_files = ["config/shared-eslint.mjs"]
prepare_nuxt = false
file_timeout = 30
project_timeout = 120
stop_attempts = 3

[rules]

[limits]
"complexity" = 10
```

Save this as `.codex/harness.toml`. Source exclusions use project-relative fnmatch patterns. Generated/build/dependency directories are excluded from source collection. Compilers still check the entire TypeScript project graph, including consumers outside file-lint exclusions. List additional policy imports in `policy_files`. `rules` overrides require profile `custom` and accept ESLint rule values, including arrays and option tables; thresholds in `limits` retain the rule's other approved options. Use `max-params` to change both the JS and TypeScript limits. Select tsc or vue-tsc, never both. Timeouts apply per analyzer process. User hooks reserve time for the full analyzer catalog so projects can add tools. If a custom project timeout exceeds that budget, raise the corresponding global timeout and review both plans.

Global `~/.codex/harness/config/quality.toml` defines Python rules and options. With both global and project setup absent, Harness retains the previous Python behavior. No Node command is started for Python-only checks.

### Python configuration

The [packaged defaults](https://github.com/r-tatarinov/codex-harness/blob/master/src/codex_harness/defaults/quality.toml) list the Python tools, rules and limits. Missing values are merged from those defaults; the repository's `config/quality.toml` is not loaded automatically. Each `[tools.NAME]` section supports `enabled`, `use_project_config` and `timeout_seconds`, with tool-specific `rules`, `limits` and `options`. Unknown settings are rejected. Harness passes configured options to the native tool; `use_project_config = false` isolates that tool from its native project configuration. Mandatory metric passes are always isolated, as described in the [analyzer reference](analyzers.md).

For example, set `[verification] max_attempts = 3` to allow three consecutive failed file comparisons. A successful comparison resets this counter; infrastructure failures leave the counter and last code diagnostics unchanged. Project Stop continuations have the separate `stop_attempts` setting above.

Missing global configuration is created exclusively from packaged defaults. Legacy `[python.*]` configuration migrates atomically to the versioned schema and is backed up as `quality.toml.v0.bak`. Versioned settings are retained unless explicitly edited in the interface. `CODEX_HOME` affects Codex hook discovery/registration, but Harness state remains under `~/.codex/harness`.

## Approve deliberate changes

```sh
codex-harness policy --cwd /path/to/project
codex-harness policy --cwd /path/to/project --approve DISPLAYED_DIGEST
```

The standalone project digest covers project policy, known configuration/lockfiles, explicit policy inputs, dependency manifests, the global Python quality configuration and the installed Harness version. Shared settings and local overrides have separate approvals outside the project. During a request the baseline also covers the resolved settings, stack and policy inputs. Removed configuration cannot silently downgrade an already registered project. A baseline remains bound to its original policy; start a new user turn after changes. This guard does not prevent a process with equivalent filesystem permissions from changing approvals. Executable project configs and package scripts retain their usual trust requirements.

## Diagnose and check

```sh
codex-harness doctor --cwd /path/to/project --json
codex-harness-check src/example.ts src/Component.vue
codex-harness-ruff example.py
```

Doctor is read-only for user configuration, reports missing/incompatible local tools, probes rules/configuration and retains the isolated Python hook smoke checks. It does not install dependencies, prepare Nuxt or approve policies. Exit status 2 means incomplete confirmation such as Codex trust UNKNOWN, not a fully confirmed installation. Manual `codex-harness-check` uses the file stage and reports current findings (exit 1 for findings/errors); it is not the final project gate.

The five existing console names remain unchanged. `codex-harness-pre-tool` handles PreToolUse and UserPromptSubmit; `codex-harness-post-tool` handles PostToolUse and Stop. Both consume Codex JSON on stdin. Init registers all four events; review activation and trust using Codex `/hooks`.

### Hook results and recovery

| Result | Meaning and action |
| --- | --- |
| `PREPARED` | Baseline captured; the operation or request may proceed. |
| `PASS` | Comparison found no regressions. Existing baseline debt may remain. |
| `CHECK_FAILED` | Fix the reported new debt within the correction limit. PostToolUse does not undo the edit. |
| `HARNESS_ERROR` | Resolve the dependency, configuration, policy or state error; this is not a successful check and does not spend a code-correction attempt. |
| `NOT_APPLICABLE` | No applicable check for this event or operation; it does not establish project-wide quality. |

If doctor reports conflicting handlers, remove only the obsolete Harness registration or correct its command, matcher, synchronous mode and timeout before repeating init. Keep unrelated hooks. Review hooks again in Codex after registration changes; doctor cannot confirm live event delivery from configuration alone. Replayed PostToolUse events do not spend another attempt. Stop compares against the original request baseline and stops rather than repeatedly continuing on unchanged failing input or after the configured continuation limit.
