<p align="center">
  <img src="https://raw.githubusercontent.com/r-tatarinov/codex-harness/master/assets/codex-harness-banner.svg" alt="Codex Harness: AI coding agent changes pass through deterministic guardrails to controlled code quality" width="900">
</p>

<h1 align="center">Codex Harness</h1>

<p align="center">Deterministic guardrails for AI-generated code.</p>

<p align="center">
  <a href="https://pypi.org/project/codex-harness/"><img src="https://img.shields.io/pypi/v/codex-harness" alt="PyPI version"></a>
  <a href="https://pypi.org/project/codex-harness/"><img src="https://img.shields.io/pypi/pyversions/codex-harness" alt="Python versions"></a>
  <a href="https://github.com/r-tatarinov/codex-harness/blob/master/LICENSE"><img src="https://img.shields.io/pypi/l/codex-harness" alt="License"></a>
</p>

<p align="center">
  <strong><a href="https://github.com/r-tatarinov/codex-harness/blob/master/README.md">English</a></strong> |
  <a href="https://github.com/r-tatarinov/codex-harness/blob/master/README.ru.md">Русский</a>
</p>

Codex Harness checks code-quality regressions while Codex edits **Python, JavaScript, TypeScript, Vue 3 and Nuxt** projects. It uses existing analyzers, compares results with a baseline, and blocks new violations or worsening complexity while allowing existing technical debt.

The **`codex-harness init` installer** detects the project stack, preselects analyzers, lets you choose a quality profile, previews configuration changes and registers Codex hooks. It supports both interactive setup and non-interactive use.

| Project stack | Analyzers |
| --- | --- |
| Python | Ruff and Flake8 by default; optional Pylint, Black and MyPy |
| JavaScript | ESLint with @eslint/js and SonarJS; Prettier |
| TypeScript | ESLint with typescript-eslint and SonarJS; tsc; Prettier |
| Vue 3 | ESLint with typescript-eslint, eslint-plugin-vue and SonarJS; vue-tsc; Prettier |
| Nuxt | Vue checks with Nuxt-generated types and optional, explicitly authorized type preparation |

Mixed projects use the same regression policy. Harness does not implement its own lint rules or complexity calculators.

The source version is **0.2.1**. Published versions are listed on [PyPI](https://pypi.org/project/codex-harness/) and [GitHub Releases](https://github.com/r-tatarinov/codex-harness/releases).

## Quick start

Python 3.12+ is required to run Codex Harness itself, regardless of the project's language. JavaScript, TypeScript, Vue and Nuxt checks additionally require your existing Node.js installation and local project dependencies. Python-only checks do not require Node.js. You also need a Codex client with lifecycle hook support.

Install Codex Harness:

```sh
python -m pip install --upgrade "codex-harness[init]>=0.2.1"
codex-harness init --cwd /path/to/project
codex-harness doctor --cwd /path/to/project
```

These commands require version 0.2.1 or later in your package index. To use this checkout before that version is available, install it with `python -m pip install ".[init]"` from the repository root, then run the same init and doctor commands.

The `[init]` extra adds Questionary and Rich for the interactive wizard. The installer lets you review detected languages, selected analyzers and the profile; **Strict** is preselected for a new project. It shows the proposed configuration and hook changes before asking to apply and approve them. Re-running init preserves existing choices and unrelated hooks without duplicating Harness handlers.

The main menu keeps your choices while you edit languages, analyzers and the profile. In selection lists, use Up/Down to move, Space to toggle and Enter to save the selection and return to the menu. Ctrl+C cancels edits in the current section. Only **Preview and apply changes** writes configuration after confirmation; `--yes` skips that confirmation. After applying, the menu remains open until you choose **Exit**.

After setup, restart Codex, review the hooks and confirm their activation with `/hooks`. An initialized project needs all four events: `UserPromptSubmit`, `PreToolUse`, `PostToolUse` and `Stop`. Doctor can report unconfirmed client trust as `UNKNOWN`; a successful local check does not establish that Codex is delivering events.

### Preview and non-interactive setup

Preview changes without writing:

```sh
codex-harness init --cwd /path/to/project --non-interactive --dry-run
```

Apply the detected defaults after reviewing the preview:

```sh
codex-harness init --cwd /path/to/project --non-interactive --yes
```

For a mixed Python/TypeScript/Vue project, select the tools explicitly:

```sh
codex-harness init --cwd /path/to/project --non-interactive --yes \
  --languages python,javascript,typescript,vue \
  --analyzers ruff,flake8,eslint,prettier,vue-tsc --profile strict
```

Non-interactive setup does not require the `[init]` extra. Select `tsc` for TypeScript or `vue-tsc` for Vue/Nuxt, not both. See the [CLI guide](docs/cli.md) for all settings and setup failure handling.

## Dependencies and project configurations

Installing the Python package installs its Python analyzer dependencies. Only selected analyzers run. **Python-only use does not require Node.js.**

Frontend checks require the user's Node.js installation and local project dependencies. Harness never bundles, installs or upgrades Node, and does not impose a separate Node version requirement. Doctor checks compatibility against the selected analyzers and their dependencies.

Harness reuses local ESLint, Prettier and TypeScript configurations. Mandatory ESLint rules also run in an isolated pass with `noInlineConfig: true`; existing settings cannot silently disable them. Formatting is checked without rewriting source files, and strict compiler settings use temporary configurations without overwriting `tsconfig.json`.

If frontend development dependencies are missing, install them yourself or explicitly authorize the installer:

```sh
codex-harness init --cwd /path/to/project --install-deps
```

The installer detects npm, pnpm or Yarn with `node_modules`; `--package-manager` can override that choice. Existing declared dependency versions are preserved. Hooks never download packages. Yarn PnP and Stylelint are not supported in this release.

Nuxt needs generated types. Prepare them yourself, or authorize the local Nuxt CLI with:

```sh
codex-harness init --cwd /path/to/nuxt-project --prepare-nuxt
```

This authorizes preparation during full project checks and, if types are missing, during init. File hooks and doctor do not prepare Nuxt. The [analyzer reference](docs/analyzers.md) records the verified package versions, complete rule manifests and compiler options.

## How checks run

| Event | Scope and behavior |
| --- | --- |
| `UserPromptSubmit` | Capture the immutable request baseline using full project checks. |
| `PreToolUse` | Capture the baseline for files in an `apply_patch` operation and enforce the file retry limit. |
| `PostToolUse` | Check changed files and compare them with that operation's baseline. |
| `Stop` | Compare full project results with the request baseline, including effects in unchanged consumers. |

File checks use untyped ESLint, SonarJS, Prettier and selected Python analyzers. Project checks use typed ESLint, the applicable TypeScript compiler, Prettier and selected Python analyzers. Type checking is kept out of each patch operation. Stop also detects regressions caused by changes made outside `apply_patch`, provided the request baseline and Stop events were delivered.

### Regression policy

- Existing violations are allowed; new occurrences are blocked. Debt in another file or analyzer cannot offset a new violation.
- An existing over-limit metric may stay equal or decrease. A new over-limit metric or an increase is a regression: for example, 82 → 81 lines is allowed, but 82 → 83 is blocked.
- Moving lines does not itself create a regression. Verified SonarJS messages have embedded line references normalized.
- Formatting gates never fix files. Infrastructure failures, including missing dependencies and timeouts, are reported as failures and do not spend code-correction attempts.

File verification permits three consecutive failed attempts by default and resets the counter after a successful comparison. Stop permits up to three correction continuations by default against the original request baseline; unchanged failed input does not trigger another continuation. Replayed events do not count the same file check twice. PostToolUse cannot undo an edit that has already occurred.

## Configuration and profiles

| Location | Purpose |
| --- | --- |
| `.codex/harness.toml` | Project languages, analyzers, profile, thresholds, exclusions and timeouts |
| `.codex/hooks.json` | Project hook registrations added by init where needed |
| `~/.codex/harness/config/quality.toml` | Python analyzer rules and native options; defaults for legacy Python use |
| Existing ESLint, Prettier and tsconfig files | Native project settings reused by the relevant analyzers |

For initialized projects, the project analyzer list selects which tools run. Global Python settings still define their rules and options. The [packaged defaults](src/codex_harness/defaults/quality.toml) are authoritative; the repository's `config/quality.toml` is only a separate copy.

Frontend profiles:

| Profile | Policy |
| --- | --- |
| **Strict** — default | Agreed complexity and Clean Code rules, strict typed ESLint, Vue rules and strict compiler settings |
| Recommended | Upstream recommended configurations and the project's compiler typing settings |
| Custom | Strict as a starting point, with explicit approved rule overrides |

All profiles use regression comparison rather than requiring existing debt to be fixed. The [analyzer reference](docs/analyzers.md) contains the full rules and Python/frontend metric mapping; language algorithms are not assumed to produce identical counts.

To change selected analyzers, run init again with your choices. To approve deliberate manual policy changes, inspect the digest first:

```sh
codex-harness policy --cwd /path/to/project
codex-harness policy --cwd /path/to/project --approve DISPLAYED_DIGEST
```

Start a new user turn after approval; an existing request baseline retains its original policy identity. Approval covers configuration and dependency manifests and is stored outside the project. Strict rules prohibit TypeScript suppression directives. These mechanisms guard the workflow; they are not a security sandbox against code with the user's filesystem permissions.

## Manual checks and diagnostics

From the relevant project directory, check explicit file paths with its selected analyzers:

```sh
codex-harness-check backend/service.py frontend/src/main.ts frontend/src/App.vue
codex-harness doctor --cwd /path/to/project --json
```

`codex-harness-check` reports current file findings and exits with `1` for findings or execution errors, or `0` when none are reported. It does not walk directories, compare a baseline or run the final project gate. Frontend file checks require project initialization and local dependencies.

`codex-harness-ruff example.py` remains available for a direct Ruff check. Doctor checks installation, hook configuration and applicable dependencies; it does not install packages, prepare Nuxt or approve policy changes. Its exit codes are `0` for PASS, `1` for FAIL and `2` for UNKNOWN. See [CLI diagnostics](docs/cli.md) for hook results and recovery.

## Updating an existing installation

Install the updated package into the same Python environment:

```sh
python -m pip install --upgrade "codex-harness[init]>=0.2.1"
codex-harness doctor --cwd /path/to/project
```

Existing Python projects without init keep their two-hook `apply_patch` flow and user configuration. To enable the project baseline, final gate or frontend analyzers, run init. If existing Harness handlers point to another environment, have insufficient timeouts or use legacy Python-file commands, correct them as reported; init does not silently replace those handlers. Restart Codex and review `/hooks` afterward.

Missing global configuration is created from packaged defaults. Legacy `[python.*]` settings migrate atomically with a `quality.toml.v0.bak` backup; versioned user settings are preserved. See [configuration details](docs/cli.md) before changing an existing policy.

## Development and verification

### Install from source

```sh
git clone https://github.com/r-tatarinov/codex-harness.git
cd codex-harness
python -m pip install ".[init]"
```

Harness contains a Python core and JavaScript modules that run frontend analyzers. Verify both parts using the commands in the verification guide:

- [Python checks](docs/verification.md#python-checks): Ruff, Black and MyPy.
- [JavaScript checks](docs/verification.md#javascript-checks): the shipped Strict ESLint/SonarJS profile and Prettier, using existing local dependencies.

Follow [AGENTS.md](AGENTS.md). The default Python-only CLI does not automatically check the JavaScript modules. The [verification results](docs/verification.md#checks-performed) record observed checks, hook timings and limitations.

The [architecture guide](docs/architecture.md) describes the shared adapters, regression policy, snapshots and hook state. Definitions are in the [glossary](GLOSSARY.md).

Debian packaging and its archive dependencies are described in [Debian verification](docs/verification.md#debian-packaging). The package is not yet available from the official Debian or Ubuntu archives.

## Current limitations

One explicit project root is supported, including in-root TypeScript references. External project references and symlinked source trees are unsupported. Additional imported policy files must be listed in `policy_files`. Hook coverage depends on Codex trust, event delivery and stable session/cwd/turn identifiers; a shared subagent retry budget is not implemented.

Verification ran on Linux with Python 3.14.4 and Node 26.13.1. Node 24, native Windows, WSL and macOS have not been independently exercised. Runtime compatibility is determined by the selected dependencies, not by these recorded test versions. Large project checks may require higher timeouts. GUI, PWA and additional architectural analyzers are outside this release.

## License

[Apache License 2.0](LICENSE). Copyright © 2026 Roman Tatarinov.

Keep README.md and README.ru.md semantically aligned when updating documentation.
