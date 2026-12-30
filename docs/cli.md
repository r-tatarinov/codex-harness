---
title: "CLI and installation"
description: "Run the interactive installer, configure local and global hooks, approve policy changes and diagnose a project."
position: 5
icon: i-lucide-terminal
---

# CLI and installation

Harness runs on Python 3.12 or later. Install `codex-harness` for non-interactive use, `codex-harness[init]` for the terminal menu, or `codex-harness[init,pwa]` for both installers. The release wheel includes the dashboard assets. Building the interface from a checkout requires [one extra build step](verification.md#dashboard-and-distribution).

## Local interface

For desktop setup use the [release installer](https://github.com/r-tatarinov/codex-harness/releases) for Linux (`.run`), Windows (`.exe`) or macOS (`.dmg`). It updates Harness or creates a per-user environment using installed Python 3.12+. From 0.3.9, a temporary bundled copy of pip handles installation even when the target has no pip, `ensurepip` or uv. Python dependencies may still require network access. Review the target, original PWA port and optional shared tools. If several environments or previous origins are found, select the intended Python executable and port. Linux accepts `sh codex-harness-0.5.1-setup.run -- --preview --python /path/to/python --port 8765`. Omit `--preview` to review and confirm interactively. OS-managed installations must be updated through their package manager.

[Model orchestration](dashboard.md#model-orchestration) is optional. In a CLI session the prompt hook suggests assignments. The CLI controls the main model.

The installer, `codex-harness init` and `codex-harness doctor` show the selected Codex executable. Harness looks for `codex` on `PATH` first, then in the installed desktop app. Preview does not launch Codex or change your account. In WSL, install Harness and Codex in the same Linux environment.

For a manual pip installation use the commands below.

`codex-harness --version` or `codex-harness -V` prints the installed version without starting diagnostics or reading configuration.

```sh
python -m pip install "codex-harness[pwa]"
codex-harness init --pwa --cwd /path/to/project
codex-harness ui --cwd /path/to/project --no-browser --port 8765
```

`init --global --pwa` opens the global settings form. `init --pwa` opens the project settings form, preserving existing choices. `ui` opens [Chat](dashboard.md) for a configured project or **Global** when no project is recognized. Initial setup opens Settings. Home, Codex home and filesystem roots use Global. Use `--cwd` for an explicit project, `--no-browser` to print a private launch link, and `--port` to change the origin. Ctrl+C stops the foreground panel; the activation listener remains available unless disabled.

The default origin is `http://127.0.0.1:8765`. If a browser cannot open, follow the private one-use link in the terminal. Do not share that link. For remote use, forward the same loopback port to the local browser. If the port is occupied, stop the other process or change `--port`. A different port creates a separate app origin.

- The workspace menu in the top right lists **Global**, up to 20 recently opened directories and trusted Codex projects, even before setup. Search by name or path. Switching keeps the section open, asks before discarding edits and changes the active workspace for all tabs. Other tabs must reload. Switching neither grants trust nor changes where hooks run.
- **Usage analytics** shows local activity for the selected workspace. Global also includes account reports and **Subscription & billing**. See the [usage guide](dashboard.md#usage-analytics).
- **Analyzers**, **Profiles**, **Rules** and **Settings** edit a single draft for the selected workspace. Save applies settings that require no additional checks. When verification is required, use **Check and apply** on the saved draft. Custom starts from Strict. In standalone mode, Python rule edits affect the shared quality configuration and need separate confirmation.
- Only allow execution for projects you trust. Local analyzer configuration, package installation and Nuxt preparation can run third-party code. Dependency installation may change manifests and lockfiles. Review the resulting policy again before approval. An interrupted or failed installation can leave changes on disk. Reload, inspect the files and generate a new preview before retrying.
- **Hooks** shows the registered events, their files, pending updates and conflicts. Choose **Review changes** on the dashboard to preview a hook update. Disabling removes only recognized local registrations, retaining configuration, packages and unrelated hooks. Restart Codex, confirm `/hooks` and start a new request after a policy change.
- **Diagnostics** runs doctor with permission. Global diagnostics inspect installation, shared policy, user hooks and storage, and exercise the hooks in isolation. Select a project for dependency checks and manual file checks. File checks take project-relative paths and report current findings without a baseline comparison. Copying a report includes check names and statuses only.
- **Settings** offers English and Russian, system/light/dark display and browser installation when supported. An installed app can reopen its static shell offline. Restart `codex-harness ui` on the same origin to resume. After the browser session expires, use a new launch link. Reload when an app update is offered after saving your work.

## Global settings

```sh
codex-harness init --global --install-deps --dry-run
codex-harness init --global --install-deps --non-interactive --yes
```

Review the first command's plan before running the second. With frontend checks selected, `--install-deps` authorizes npm to install or update eight pinned packages in `~/.codex/harness/tools/frontend/`. No project dependencies change. Global setup probes the selected tools before saving. Without Node.js, first setup proposes Python analyzers only. Existing choices are preserved.

Use `init --global` for the terminal menu or `init --global --pwa` for the graphical settings form. Review and approve the user hooks and defaults once. Automatic checks run in current and future projects marked `trust_level = "trusted"` in the user Codex `config.toml`. A closer untrusted entry takes precedence. Project tools may execute code. Review trust in Codex and restart it after changing hooks.

To preview a language selection, run `codex-harness init --global --languages python,typescript,vue --dry-run`. All five technologies are allowed by default. A project can override individual languages with `language_overrides = { javascript = false, vue = true }` alongside `inherit_global = true`. Other languages follow detection and global defaults. An explicit project `languages` list keeps the fixed selection. Choose either form. An enabled language needs a matching analyzer. Vue checks may read TypeScript dependencies even when diagnostics for standalone TypeScript files are disabled. The Nuxt switch controls Nuxt configuration and eligibility for type preparation. Preparing types still requires project consent.

Harness stores defaults in `~/.codex/harness/config/global.toml` and uses the user's Codex hooks. The global analyzer list is a pool. Python, JavaScript and mixed projects use the matching tools. Select both compilers here to use `tsc` for TypeScript and `vue-tsc` for Vue or Nuxt. An analyzer uses the shared set when all its required packages are present. Otherwise it uses the project installation. Nuxt always comes from the project. Project dependencies, Nuxt preparation and additional policy files remain project decisions.

An inherited project needs no local initialization. Select it in the workspace menu or use `init --cwd PATH` for exceptions. Only differences are saved in `.codex/harness.toml` with `inherit_global = true`. Lists replace the corresponding global list. Rule and limit tables override individual keys, for example `C901` under `[python.tools.ruff.limits]`. **Use global settings** on the project dashboard previews a return to inheritance. An existing configuration keeps its schema and inheritance markers.

Global setup leaves standalone configurations and project hook files untouched. If a project already registered hooks, review `init --cwd PATH --dry-run` and apply the project plan once. It converts the settings to differences and removes exact local duplicates. Check customized registrations manually. Select **Global** or rerun `init --global` to review changes to shared policy.

## Desktop launcher

```sh
codex-harness ui --install-app
codex-harness ui --background
codex-harness ui --stop
codex-harness ui --uninstall-app
```

The existing browser PWA starts the backend through a small per-user loopback listener. UI launch registers it at OS login: Linux uses an autostart entry, Windows the Startup folder, and macOS a LaunchAgent. The listener runs no analyzers and adds no second icon. Settings control automatic activation; CLI equivalents are `ui --enable-autostart` and `ui --disable-autostart`. Desktop setup starts and tests activation immediately unless previously disabled. A wheel installation alone cannot start a missing listener. CLI-only installations do not start it. The optional `--install-app` system launcher remains available separately.

`--background` reuses a running panel or starts one without keeping a terminal open. It accepts `--cwd`, `--port` and `--no-browser`. Reopening it issues a fresh private link without restarting the server. An occupied foreign port is an error. `--stop` stops only the panel on the selected port and succeeds if it is already stopped. Installation or other active operations prevent shutdown. Codex hooks continue working.

The install/remove commands accept `--port`; they reject `--cwd` and `--no-browser`. Repeated installation is idempotent. Removal preserves the package, projects and browser PWA. Modified launcher files require manual review.

## Upgrade

For 0.3.2 and earlier, stop the foreground panel with Ctrl+C or use its existing service manager. Those versions do not have `ui --stop`. The commands below apply after installing a version with panel management.

Save drafts and run the desktop installer to keep using your existing PWA icon immediately. For manual upgrades, use the original Python environment with `python -m pip install --upgrade "codex-harness[init,pwa]"` or `uv pip install --python /path/to/environment/bin/python --upgrade "codex-harness[init,pwa]"`. Check `codex-harness --version`. Existing activation refreshes the backend after active work finishes. On the first upgrade to activation, opening the UI registers it. A wheel installation alone cannot do this; the old browser PWA icon cannot start Python without an already registered listener. Unchanged global and project policies remain approved; legacy approvals are accepted only when all protected inputs match. Changed rules invalidate old request baselines. Save drafts before accepting a frontend update. If the Python environment moves, run the UI from its new installation to update owned startup files.

## Initialize

```sh
codex-harness init --cwd /path/to/project
codex-harness init --cwd /path/to/project --non-interactive --dry-run
codex-harness init --cwd /path/to/project --non-interactive --yes \
  --languages python,javascript,typescript,vue \
  --analyzers ruff,flake8,eslint,prettier,vue-tsc --profile strict
```

The wizard detects the stack, preselects languages and analyzers, selects the profile and previews configuration and hook changes. Non-interactive use requires no interactive dependencies. Existing project choices are retained unless explicitly overridden.

On first setup and subsequent runs, `init` fills in missing events without duplicating registrations. It raises a short timeout only for a single valid, synchronous Harness handler in its own group in the target `hooks.json`. Longer timeouts, other handler fields and unrelated hooks are preserved. Use `init --global` for user hooks. A project setup cannot rewrite inherited hooks. Resolve ambiguous duplicates, disabled or asynchronous handlers, other installation paths and short timeouts in shared groups manually. Changed files receive `.bak` backups.

Interactive setup uses a main menu. Up/Down moves through choices, Space toggles a checkbox, and Enter keeps the selection in the current draft and returns to the menu. Ctrl+C inside a section discards that section's edits; other draft choices remain. Exit from the main menu asks before discarding unapplied edits. Preview offers a return to the menu or explicit application; `--yes` skips the application confirmation. Successful application returns to the menu, and applying the same settings again in that session does not repeat installation or Nuxt preparation.

For new projects, changing languages updates suggested analyzers until you edit the analyzer selection yourself. Existing configurations and explicit `--analyzers` values are preserved. **Select defaults for chosen languages** deliberately replaces the selection and re-enables automatic suggestions. Invalid selections can be corrected without restarting; custom rule overrides are never silently removed when changing profiles. Changes remain in memory until application. An application failure may leave configuration files or dependencies changed, as reported by the installer; correct the issue and retry or run doctor.

Without `--global`, `--install-deps` authorizes installation of missing development dependencies in the project. `--package-manager npm|pnpm|yarn` overrides packageManager/lockfile detection. Multiple conflicting lockfiles require an explicit choice. Node and the package manager must already be installed; Harness never installs either. Existing dependencies are retained. Harness checks the proposed settings before writing configuration. A failed validation leaves the policy unapproved. Check the project for changes made by package managers or Nuxt before retrying.

Nuxt requires generated project types. `--prepare-nuxt` explicitly authorizes the installed local Nuxt CLI to prepare types during each full project check. If generated types are initially absent, init also uses the authorized full compiler pass to prepare them before validation. Otherwise prepare types yourself. No Nuxt command runs in file hooks or diagnostic doctor. Explicit repairs retain the project’s existing Nuxt preparation consent. Both modes use vue-tsc, including template checking. `--no-prepare-nuxt` removes that consent.

### Project instructions

In an active project with an approved policy, [UserPromptSubmit](https://learn.chatgpt.com/docs/hooks#userpromptsubmit) supplies KISS, YAGNI and DRY guidance for reviewing the diff. It asks Codex to check names, responsibilities, dependencies, data contracts and side effects. Python guidance also covers module-level imports, method order and access through `self` and `cls`. Project instructions take priority. These recommendations add no new analyzer rules.

If a check is unavailable, Codex receives the diagnostic and any missing guidance together. After context compression, `SessionStart` with source `compact` restores missing guidance without repeating checks.

Harness leaves user and project instruction files untouched, including any block installed by a previous version. No `AGENTS.md` file is required. Remove `--instructions install` and `--instructions remove` from older scripts. Both actions are rejected before setup. A skipped or blocked prompt receives no guidance.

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

Save this as `.codex/harness.toml`. Source exclusions use project-relative fnmatch patterns. Harness skips build outputs, dependencies, `.tox`, `.nox`, `.pytest_cache`, `.playwright-mcp`, `playwright-report` and `test-results` during source collection. The patch hooks ignore paths outside the project. Files under the project's own `tmp/` remain eligible. Source exclusions do not waive policy checks.

Compilers still check the entire TypeScript project graph, including consumers outside file-lint exclusions. List additional policy imports in `policy_files`. `rules` overrides require profile `custom` and accept ESLint rule values, including arrays and option tables; thresholds in `limits` retain the rule's other approved options. Use `max-params` to change both the JS and TypeScript limits. Select tsc or vue-tsc, never both.

`file_timeout` covers frontend file checks. Python file checks use each tool's `timeout_seconds`. Each analyzer gets one `project_timeout` for its full pass, shared by all files and batches. User hooks reserve time for the full analyzer catalog so projects can add tools. If a custom project timeout exceeds that budget, raise the corresponding global timeout and review both plans.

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

The standalone project digest covers project policy, known configuration/lockfiles, explicit policy inputs, dependency manifests and the global Python quality configuration. The package version is excluded from approval. Shared settings and local overrides have separate approvals outside the project. During a request the baseline also covers the resolved settings, stack, policy inputs and packaged analyzer rule defaults. A change to those defaults invalidates an active baseline without revoking approval of unchanged user configuration. Removed configuration cannot silently downgrade an already registered project. A baseline remains bound to its original policy; start a new user turn after changes. This guard does not prevent a process with equivalent filesystem permissions from changing approvals. Executable project configs and package scripts retain their usual trust requirements.

## Correct formatting

```sh
codex-harness format --cwd /path/to/project -- report.json src/example.py
codex-harness format --cwd /path/to/project --write -- report.json src/example.py
```

The first command previews a diff without writing. `--write` applies formatting with the project's enabled Black and Prettier, using the same installed tools and configuration as checks. Paths are relative to `--cwd`. No packages are installed. Only explicitly named files inside the project are eligible; configured exclusions and formatter ignore rules remain in effect. Requests containing `AGENTS.md` or `AGENTS.override.md` are rejected before formatting. Prettier respects the root `.gitignore` and `.prettierignore`.

Generated JSON, YAML and other reports remain checked unless explicitly ignored. Formatting findings include this command so the agent can correct them. Invalid syntax requires a source or data correction. Formatting preserves file permissions and line endings selected by the formatter. All requested files are prepared before writing; a syntax error prevents that batch from being written. Changed files or settings require a fresh preview. An I/O failure during writing may leave earlier files formatted; the command reports completed writes.

Success means formatting completed, not that every quality check passed. The command does not approve policy, rebuild baselines or reset correction attempts. Hooks run the existing regression checks afterward. Formatting a protected configuration can require the normal policy review and a new Codex request.

## Diagnose and check

```sh
codex-harness doctor --cwd /path/to/project --json
codex-harness-check src/example.ts src/Component.vue
codex-harness-ruff example.py
```

Doctor is read-only for user configuration, reports missing or incompatible tools, probes rules/configuration and retains the isolated Python hook smoke checks. It does not install dependencies, prepare Nuxt or approve policies. Exit status 2 means incomplete confirmation such as Codex trust UNKNOWN, not a fully confirmed installation. Manual `codex-harness-check` uses the file stage and reports current findings (exit 1 for findings/errors); it is not the final project gate.

The five existing console names remain unchanged. `codex-harness-pre-tool` handles PreToolUse, UserPromptSubmit and SessionStart with source compact; `codex-harness-post-tool` handles PostToolUse and Stop. Both consume Codex JSON on stdin. Init registers the four quality gates and the compact context hook; review activation and trust using Codex `/hooks`.

Run `codex-harness doctor --fix --cwd PATH --dry-run` to review registrations, configuration, digest and package destination. Omit `--dry-run` to confirm interactively or use `--yes` for explicit approval. Repair keeps analyzer choices and profiles and verifies tools before approving policy. `--json` is diagnostic only.

Desktop setup and eligible repairs offer shared tools. After approval, your existing npm installs exact versions in `~/.codex/harness/tools/frontend/` without changing project dependencies. Review [SonarJS terms](https://www.sonarsource.com/license/ssal/) before enabling it with AI agents. Node.js is never installed or updated. Hooks never download packages. For project installation use `--package-manager npm|pnpm|yarn` with `doctor --fix` or `init --install-deps`. This can change project manifests and lockfiles.

### Hook results and recovery

| Result | Meaning and action |
| --- | --- |
| `PREPARED` | Baseline captured; the operation or request may proceed. |
| `PASS` | Comparison found no regressions. Existing baseline debt may remain. |
| `CHECK_FAILED` | Fix confirmed regressions within the correction limit. They still block completion if another analyzer is unavailable. PostToolUse leaves edits on disk. |
| `CHECK_UNAVAILABLE` | An analyzer could not complete its check. The agent can continue. This advisory never counts as `PASS` or consumes a correction attempt. |
| `HARNESS_ERROR` | A policy or protocol violation blocks the operation. Check the approved inputs and hook event data. |
| `NOT_APPLICABLE` | No applicable check for this event or operation; it does not establish project-wide quality. |

For missing tools, analyzer failures or timeouts, run `codex-harness doctor --cwd PATH` and inspect the affected tool. After edits, Harness never replaces an incomplete baseline with the edited state. Start a new request after recovery.

For conflicting handlers, correct only the affected Harness command, matcher, mode or timeout and repeat initialization. Keep unrelated hooks. Review `/hooks` in Codex. Replayed PostToolUse events do not spend another attempt. Stop limits repeated continuations on unchanged input.
