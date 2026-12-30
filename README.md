# Codex Harness

<p align="center">
  <img src="https://raw.githubusercontent.com/r-tatarinov/codex-harness/master/assets/codex-harness-banner.svg" alt="Codex Harness" width="960">
</p>

<p align="center">
  <a href="https://pypi.org/project/codex-harness/"><img src="https://img.shields.io/pypi/v/codex-harness" alt="PyPI version"></a>
  <a href="https://pypi.org/project/codex-harness/"><img src="https://img.shields.io/pypi/pyversions/codex-harness" alt="Python versions"></a>
  <a href="https://github.com/r-tatarinov/codex-harness/blob/master/LICENSE"><img src="https://img.shields.io/pypi/l/codex-harness" alt="License"></a>
  <a href="https://github.com/r-tatarinov/codex-harness/actions/workflows/verify.yml"><img src="https://github.com/r-tatarinov/codex-harness/actions/workflows/verify.yml/badge.svg?branch=master" alt="CI"></a>
</p>

**Codex Harness compares analyzer results before and after each Codex edit so the agent can fix new issues without getting stuck on old warnings.**

- **Quality checks** — Catch new violations and rising complexity in Python, JavaScript, TypeScript, Vue 3 and Nuxt.
- **[Model orchestration](#model-orchestration)** — The Medium profile uses Sol 6.1 to write code and Astra 6.3 to plan and review it.
- **Chat and code review** — Resume CLI or IDE chats, compare changes and send line comments or findings to Codex.
- **Project settings** — Override shared rules and save notes for future chats.
- **Usage analytics** — Compare token use by role, model, project or session and see remaining limits in chat.
- **Resources** — Track CPU, memory and disk usage. Review old logs and caches before cleanup.

**[Download the installer](https://github.com/r-tatarinov/codex-harness/releases/latest)** · [Quick start](#quick-start) · [Documentation](https://codex-harness.net/) · [PyPI](https://pypi.org/project/codex-harness/) · [Русский](https://github.com/r-tatarinov/codex-harness/blob/master/README.ru.md)

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/r-tatarinov/codex-harness/master/assets/screenshots/agent-en-dark.gif?v=2">
    <img src="https://raw.githubusercontent.com/r-tatarinov/codex-harness/master/assets/screenshots/agent-en-light.gif?v=2" alt="The Medium orchestration profile, backend and frontend changes to article links, and a Ruff fix" width="1440">
  </picture>
</p>

## Quick start

You need Python 3.12+ and a Codex client with hook support. For chat, sign in to Codex Desktop or Codex CLI. Only frontend checks need Node.js.

**Desktop** — Run the [installer for Linux, Windows or macOS](https://github.com/r-tatarinov/codex-harness/releases/latest). Open the local address it shows or use your existing PWA icon.

**PyPI** — In a virtual environment available to Codex, run

```sh
python -m pip install "codex-harness[pwa]"
codex-harness init --global --pwa
```

1. Open **Global → Settings → Languages**, choose the languages to check and select **Save**.
2. If verification or hook registration is pending, review the changes and select **Check and apply**. Restart Codex and confirm the hooks in `/hooks`.
3. In **Chat**, select **Add project → Choose folder**. Pick a trusted project and click **Add and open chat**. Ask Codex for a small edit, then open **Quality**.

Reopen the workspace with `codex-harness ui`. The [terminal setup](#terminal-setup) works without the interface. See the [installation guide](https://codex-harness.net/getting-started/) and [upgrade instructions](#updating-an-existing-installation).

On Debian and Ubuntu, use the desktop installer, pipx or a virtual environment. Leave the system Python under apt control.

## Model orchestration

Harness uses your Codex settings by default. In [**Settings → Orchestration**](https://codex-harness.net/dashboard/#model-orchestration), turn on **Use Harness orchestration**, choose **Low**, **Medium** or **Max** and save.

Select **Create a copy** to set the model and reasoning effort for each role. You can override the global profile for a project or a single chat.

Codex decides when to delegate. Click the profile name above the message field to see each agent’s task, model and result.

## What counts as a regression?

Harness uses static analyzers to compare the original findings (the baseline) with the results after an edit. No additional language model decides whether a check passes.

Ruff reports C901 for `render_article()` in `articles.py`. Its complexity is 12 and the limit is 10. Compare each edit with the same baseline.

| Change | Result |
| --- | --- |
| 12 → 11 | **Pass** — the function improved and can still be over the limit |
| 12 → 12 | **Pass** — existing debt is unchanged |
| 12 → 13 | **Fail** — C901 increased for the same function |
| 12 → 11 plus an unused `import os` in `export.py` | **Fail** — the new F401 is independent of the improvement |

PostToolUse leaves the edit on disk. Codex receives the diagnostic and can remove the unused import or simplify the function within the retry limit.

## Languages and analyzers

| Project stack | Analyzers |
| --- | --- |
| Python | Ruff and Flake8 by default; optional Pylint, Black and MyPy |
| JavaScript | ESLint with @eslint/js and SonarJS; Prettier |
| TypeScript | ESLint with typescript-eslint and SonarJS; tsc; Prettier |
| Vue 3 | ESLint with typescript-eslint, eslint-plugin-vue and SonarJS; vue-tsc; Prettier |
| Nuxt | Vue checks with Nuxt-generated types and optional, explicitly authorized type preparation |

Mixed projects use the same regression policy. Harness does not implement its own lint rules or complexity calculators.

## Agent Workspace

Run `codex-harness ui --cwd /path/to/project` to open a project. Harness starts the App Server using `codex` on `PATH` or the copy bundled with Codex Desktop. The installer shows which executable it found. Pick a model, attach files, review tool requests and compare patches alongside the conversation. Open **Quality** for hook results, **Memory** for notes and **Resources** for processes and storage cleanup. [Workspace guide and limits](https://codex-harness.net/dashboard/).

Type `$` for skills and apps, `@` for files or `/` for commands. Press ↑ and ↓ to recall messages or Ctrl+R to search your prompts in this chat.

New chats inherit the model, reasoning effort and speed from Codex. Use ⚡ beside the model to switch between **Standard** and **Fast** for the current chat. Fast can use more of your plan’s allowance or credits.

Manage MCP connections and tool permissions in **Settings → MCP**, or override them for one chat in its sidebar.

Choose **Read only**, **Default** or **Full access** in Codex permissions. Full access also approves enabled MCP tools, including external writes. Use **Inherit** to follow shared settings. Idle chats are released when their last window closes, so they can be continued in CLI or IDE.

Questions appear above the composer. Send follow-up messages while Codex works, or choose **Implement plan** after planning. Chats can run in parallel; tasks in the same workspace share files.

Chat opens at the latest messages. Switch chats and come back to see the reply as it streams. Scroll up for earlier history. Choose an option or type an answer to a Codex question. If the turn has ended, **Reply and continue** sends your answers in a new turn.

Codex memory is off by default. You can enable it for all Harness chats in a project. It can include information from other projects. Project notes stay separate.

**Usage analytics** breaks down token use by role, model, reasoning effort, workspace and session. Compare dates and open a chat from the report. The global view separates local history from Codex account totals and recorded limit and credit snapshots.

**Subscription & billing** shows available limits, credit balances and reset times in Global. Chat shows the remaining allowance. Spending a saved reset requires a separate confirmation. Manage payments and renewals on OpenAI’s site.

## Local dashboard and PWA

In a configured workspace, `codex-harness ui` opens **Chat**. Select **Dashboard** in the sidebar to review analyzers, hook registrations and diagnostics. First-time setup opens **Settings**. The CLI and PWA share the same configuration. Hooks keep running when you close the interface.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/r-tatarinov/codex-harness/master/assets/screenshots/dashboard-en-dark.png?v=2">
    <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/r-tatarinov/codex-harness/master/assets/screenshots/dashboard-en-light.png?v=2">
    <img src="https://raw.githubusercontent.com/r-tatarinov/codex-harness/master/assets/screenshots/dashboard-en-light.png?v=2" alt="The demo-site workspace inherits the Strict profile and shows five analyzers and five registered Codex hooks" width="900">
  </picture>
</p>

### Everyday use

| Task | Run |
| --- | --- |
| Reopen the workspace from your project directory | `codex-harness ui` |
| Open a specific repository | `codex-harness ui --cwd /path/to/project` |
| Open the setup form for a new or existing project | `codex-harness init --pwa --cwd /path/to/project` |
| Diagnose the current project from the terminal | `codex-harness doctor` |

The top-right menu lists **Global**, recent projects and trusted Codex directories. Search by name or path. Switching workspaces keeps your current section open. To start a project chat, choose a folder or paste a path such as `~/projects/demo-site` under **Add project**. Harness remembers the path without installing packages or granting Codex trust.

Choose **Global** to edit shared defaults. Choose a project to see its effective checks, hook registrations and diagnostics. **Use global settings** on the project dashboard previews removal of its overrides.

**Example — a stricter complexity limit for one project**

1. Select **Global** and keep Ruff's `C901` limit at 10 in **Rules**.
2. Switch to a Python repository that inherits these settings. In **Rules**, search for `C901` and set the limit to 8.
3. Choose **Review changes**. The diff in `.codex/harness.toml` should contain only the override and inheritance metadata. After you apply the change, other projects still inherit 10.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/r-tatarinov/codex-harness/master/assets/screenshots/workspaces-en-dark.png?v=2">
    <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/r-tatarinov/codex-harness/master/assets/screenshots/workspaces-en-light.png?v=2">
    <img src="https://raw.githubusercontent.com/r-tatarinov/codex-harness/master/assets/screenshots/workspaces-en-light.png?v=2" alt="The workspace menu in Rules shows Global and three workspaces while searching for Ruff C901" width="900">
  </picture>
</p>

Use **Analyzers** to inspect versions and missing dependencies, and **Profiles** to compare Strict, Recommended and Custom for frontend checks. **Hooks** lists commands, timeouts and conflicts. In **Diagnostics**, run `doctor` or check selected files for current findings without a baseline comparison.

Open **Settings → Dependencies** to install missing project dependencies or prepare Nuxt types. Each operation requires explicit permission. Review the policy again after dependency changes.

Install the PWA from **Settings** or the browser menu. Unless you disabled activation, the desktop installer starts a small per-user listener immediately and registers it for login. Open your existing PWA icon to start the backend on demand. The listener adds no second icon and runs no analyzers. Keep the same port (default `http://127.0.0.1:8765`). See [access and recovery](https://codex-harness.net/cli/#local-interface).

**Turn off panel** stops the UI backend until the next opening; Codex hooks keep working. **Settings → Start from the existing PWA icon** controls the listener and its OS login registration. CLI equivalents are `codex-harness ui --disable-autostart` and `--enable-autostart`. If activation is disabled, start the panel with `codex-harness ui`. An optional separate system launcher remains available through `ui --install-app`.

## Terminal setup

```sh
python -m pip install --upgrade "codex-harness[init]"
codex-harness init --global
```

Preview global setup with `codex-harness init --global --dry-run`. To configure one repository, run `codex-harness init --cwd /path/to/project`. For non-interactive use, install the base CLI with `python -m pip install codex-harness`.

The `[init]` extra adds Questionary and Rich. The wizard preselects **Strict** for new projects and preserves existing choices and unrelated hooks on subsequent runs. Use Up/Down to move, Space to toggle and Enter to save a selection and return to the menu. Ctrl+C cancels edits in the current section. Only **Preview and apply changes** writes configuration after confirmation. The `--yes` flag skips that confirmation. Choose **Exit** to leave the menu.

### Preview and non-interactive setup

`UserPromptSubmit` gives Codex [engineering guidelines](https://codex-harness.net/cli/#project-instructions) for reviewing its changes, even when an analyzer cannot finish. Harness skips a copy already present in context and restores missing guidance after compaction. Project instructions take priority. Harness leaves `AGENTS.md` and `AGENTS.override.md` untouched.

Preview the settings without writing files.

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

Non-interactive setup does not require the `[init]` extra. Select `tsc` for TypeScript or `vue-tsc` for Vue/Nuxt, not both. See the [CLI guide](https://codex-harness.net/cli/) for all settings and setup failure handling.

## Dependencies and project configurations

Installing the Python package installs its Python analyzer dependencies. Only selected analyzers run. **Python-only use does not require Node.js.**

For each frontend analyzer, Harness first looks for all required packages in `~/.codex/harness/tools/frontend/`. If that set is incomplete, it uses project packages. Nuxt always comes from the project. `doctor` checks compatibility with your Node.js version. Harness never bundles, installs or upgrades Node.js.

Harness reuses local ESLint, Prettier and TypeScript configurations. Mandatory ESLint rules also run in an isolated pass with `noInlineConfig: true`; existing settings cannot silently disable them. Formatting is checked without rewriting source files, and strict compiler settings use temporary configurations without overwriting `tsconfig.json`.

To correct formatting, preview `codex-harness format --cwd /path/to/project -- report.json src/example.py`, then add `--write` to apply it. The command uses the selected Harness formatters. Generated reports remain checked; no packages are installed, baselines replaced or policies automatically approved. [Formatting reference](https://codex-harness.net/cli/#correct-formatting).

On first global setup without Node.js, Harness proposes Python tools only. Existing selections are preserved. For frontend checks, review [SonarJS licensing](https://www.sonarsource.com/license/ssal/) and the shared tools under **Global → Settings → Dependencies** or run `codex-harness init --global --install-deps --dry-run`. After reviewing the plan, replace `--dry-run` with `--non-interactive --yes` to apply it. With approval, npm installs eight pinned packages in Harness storage. Harness verifies the selected tools before approving the policy. Project dependencies stay unchanged.

To install dependencies in the project instead, use the project setup form or run

```sh
codex-harness init --cwd /path/to/project --install-deps
```

The installer detects npm, pnpm or Yarn with `node_modules`; `--package-manager` can override that choice. Existing declared dependency versions are preserved. Hooks never download packages. Yarn PnP and Stylelint are not supported in this release.

Nuxt needs generated types. Prepare them yourself, or authorize the local Nuxt CLI with:

```sh
codex-harness init --cwd /path/to/nuxt-project --prepare-nuxt
```

This authorizes preparation during full project checks and, if types are missing, during init. File hooks and doctor do not prepare Nuxt. The [analyzer reference](https://codex-harness.net/analyzers/) records the verified package versions, complete rule manifests and compiler options.

## How checks run

| Event | Scope and behavior |
| --- | --- |
| `UserPromptSubmit` | Capture the immutable request baseline using full project checks and pass KISS guidance to Codex. |
| `PreToolUse` | Capture the baseline for files in an `apply_patch` operation and enforce the file retry limit. |
| `PostToolUse` | Check changed files and compare them with that operation's baseline. |
| `Stop` | Compare full project results with the request baseline, including effects in unchanged consumers. |
| `SessionStart` (`compact`) | Restore engineering guidance after context compression without repeating project checks. |

File checks use untyped ESLint, SonarJS, Prettier and selected Python analyzers. Project checks use typed ESLint, the applicable TypeScript compiler, Prettier and selected Python analyzers. Type checking is kept out of each patch operation. Stop also detects regressions caused by changes made outside `apply_patch`, provided the request baseline and Stop events were delivered.

Complete project results can be reused at the next prompt or Stop when source content, policy, configuration and tool environments still match. Each request keeps its own immutable baseline. Dependency files are checked by content, including imported Python modules and installed tools; git diff alone is not sufficient. Incomplete results are never reused. Executable configuration, external plugins or dependencies that cannot be safely fingerprinted require a normal full check.

File checks cover physical source files inside the selected project. They skip paths outside the root, source symlinks and generated test reports. Files in the project's own `tmp/` directory remain eligible.

### Regression policy

- Existing violations are allowed; new occurrences are blocked. Debt in another file or analyzer cannot offset a new violation.
- An existing over-limit metric may stay equal or decrease. A new over-limit metric or an increase is a regression: for example, 82 → 81 lines is allowed, but 82 → 83 is blocked.
- Moving lines does not itself create a regression. Verified SonarJS messages have embedded line references normalized.
- Formatting checks leave files unchanged. Confirmed regressions block completion within the retry limits. Policy and hook protocol violations remain blocking.
- If an analyzer is unavailable or times out, `CHECK_UNAVAILABLE` lets the agent continue without claiming `PASS` or spending a correction attempt. Confirmed regressions from other tools still count. Harness keeps an incomplete baseline unchanged after edits. Fix the cause and start a new request for full coverage.

File verification permits three consecutive failed attempts by default and resets the counter after a successful comparison. Stop permits up to three correction continuations by default against the original request baseline; unchanged failed input does not trigger another continuation. Replayed events do not count the same file check twice. PostToolUse cannot undo an edit that has already occurred.

## Configuration and profiles

| Location | Purpose |
| --- | --- |
| `~/.codex/harness/config/global.toml` | Shared analyzer selection, profile and defaults after `init --global` |
| `.codex/harness.toml` | Standalone settings or overrides of the global defaults |
| `.codex/hooks.json` | Project hook registrations added by init where needed |
| `~/.codex/harness/config/quality.toml` | Python analyzer rules and native options; defaults for legacy Python use |
| Existing ESLint, Prettier and tsconfig files | Native project settings reused by the relevant analyzers |

Global checks use the nearest project entry in Codex settings. An untrusted entry takes precedence over a trusted parent. Harness never grants project trust. Existing standalone projects keep their settings. Review the [transition to global settings](https://codex-harness.net/cli/#global-settings) to remove duplicate local registrations. The [packaged defaults](https://github.com/r-tatarinov/codex-harness/blob/master/src/codex_harness/defaults/quality.toml) are authoritative. The repository's `config/quality.toml` is a separate copy.

Frontend profiles:

| Profile | Policy |
| --- | --- |
| **Strict** — default | Agreed complexity and Clean Code rules, strict typed ESLint, Vue rules and strict compiler settings |
| Recommended | Upstream recommended configurations and the project's compiler typing settings |
| Custom | Strict as a starting point, with explicit approved rule overrides |

All profiles use regression comparison rather than requiring existing debt to be fixed. The [analyzer reference](https://codex-harness.net/analyzers/) contains the full rules and Python/frontend metric mapping; language algorithms are not assumed to produce identical counts.

Change the tool selection in **Analyzers** or rerun `codex-harness init`. If you edit policy files manually, inspect the digest before approving it.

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

`codex-harness-check` reports current file findings and exits with `1` for findings or execution errors, or `0` when none are reported. It does not walk directories, compare a baseline or run the final project gate. Frontend file checks require global or project setup.

`codex-harness-ruff example.py` remains available for a direct Ruff check. Doctor checks installation, hook configuration and applicable dependencies; it does not install packages, prepare Nuxt or approve policy changes. Its exit codes are `0` for PASS, `1` for FAIL and `2` for UNKNOWN. See [CLI diagnostics](https://codex-harness.net/cli/) for hook results and recovery.

Use `codex-harness doctor --fix --cwd /path/to/project` to review missing frontend tools, project configuration and hook registrations. Check where packages will be installed before confirming. `--dry-run` previews the plan and `--yes` explicitly approves it for automation.

## Updating an existing installation

Run the [latest installer](https://github.com/r-tatarinov/codex-harness/releases/latest) to update the desktop application.

For Codex in WSL with a Windows browser, choose **WSL** in the Windows installer. It updates the Linux installation and prepares Windows login activation for the existing PWA address.

For an existing Python environment:

```sh
codex-harness ui --stop
python -m pip install --upgrade "codex-harness[init,pwa]"
codex-harness ui
```

## Development and verification

[Development guide](https://codex-harness.net/verification/) · [Architecture](https://codex-harness.net/architecture/)

## Contact

[r.tatarinov@codex-harness.net](mailto:r.tatarinov@codex-harness.net)

## License

[Apache-2.0](https://github.com/r-tatarinov/codex-harness/blob/master/LICENSE)
