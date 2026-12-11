# CLI and installation

Install with Python 3.12 or later. The installer and frontend integrations require Harness 0.2.0 or later: use `python -m pip install "codex-harness[init]>=0.2.1"` for the menu-based installer, or `python -m pip install ".[init]"` from this repository. The `[init]` extra adds Questionary and Rich for the optional interactive wizard. Omit the extra for non-interactive use; no Node runtime or frontend dependency is bundled.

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

Use `--install-deps` only when you intend to install missing project development dependencies. `--package-manager npm|pnpm|yarn` overrides packageManager/lockfile detection. Multiple conflicting lockfiles require an explicit choice. Node and the package manager must already be installed; Harness never installs either. Existing dependencies are retained. Dependencies/configuration are validated before policy approval; if validation fails, the previewed files remain available for correction but the policy is not approved.

Nuxt requires generated project types. `--prepare-nuxt` explicitly authorizes the installed local Nuxt CLI to prepare types during each full project check. If generated types are initially absent, init also uses the authorized full compiler pass to prepare them before validation. Otherwise prepare types yourself. No Nuxt command runs in file hooks or doctor. Both modes use vue-tsc, including template checking. `--no-prepare-nuxt` removes that consent.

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

Save this as `.codex/harness.toml`. Source exclusions use project-relative fnmatch patterns. Generated/build/dependency directories are excluded from source collection. Compilers still check the entire TypeScript project graph, including consumers outside file-lint exclusions. List additional policy imports in `policy_files`. `rules` overrides require profile `custom` and accept ESLint rule values, including arrays and option tables; thresholds in `limits` retain the rule's other approved options. Use `max-params` to change both the JS and TypeScript limits. Select tsc or vue-tsc, never both. Timeouts apply per analyzer process; registered hook timeouts include the configured analyzer count and overhead.

Global `~/.codex/harness/config/quality.toml` continues to define Python tool options. Project analyzer selection only overrides which tools run. Projects without `.codex/harness.toml` retain the previous Python behavior. No Node command is started for Python-only checks.

### Python configuration

The [packaged defaults](../src/codex_harness/defaults/quality.toml) list the Python tools, rules and limits. Missing values are merged from those defaults; the repository's `config/quality.toml` is not loaded automatically. Each `[tools.NAME]` section supports `enabled`, `use_project_config` and `timeout_seconds`, with tool-specific `rules`, `limits` and `options`. Unknown settings are rejected. Harness passes configured options to the native tool; `use_project_config = false` isolates that tool from its native project configuration. Mandatory metric passes are always isolated, as described in the [analyzer reference](analyzers.md).

For example, set `[verification] max_attempts = 3` to allow three consecutive failed file comparisons. A successful comparison resets this counter; infrastructure failures leave the counter and last code diagnostics unchanged. Project Stop continuations have the separate `stop_attempts` setting above.

Missing global configuration is created exclusively from packaged defaults. Legacy `[python.*]` configuration migrates atomically to the versioned schema and is backed up as `quality.toml.v0.bak`. Existing versioned user settings are not replaced. `CODEX_HOME` affects Codex hook discovery/registration, but Harness state remains under `~/.codex/harness`.

## Approve deliberate changes

```sh
codex-harness policy --cwd /path/to/project
codex-harness policy --cwd /path/to/project --approve DISPLAYED_DIGEST
```

The digest covers project policy, known configuration/lockfiles, explicit policy inputs, dependency manifests, the global Python quality configuration and the installed Harness version. Approval is stored outside the project. Removed configuration cannot silently downgrade an already registered project. A baseline remains bound to its original policy; start a new user turn after changes. This guard does not prevent a process with equivalent filesystem permissions from changing approvals. Executable project configs and package scripts retain their usual trust requirements.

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
