---
title: "Architecture"
description: "Trace a finding through analyzer adapters, snapshot storage, retry handling and the shared regression policy."
position: 8
icon: i-lucide-network
---

# Architecture

Python transformations belong to their domain components: snapshots produce their stored representation, settings derive project execution options, and analyzer processes own tool commands. CLI argument parsing and command execution are separate. PanelClient coordinates lifecycle through PanelConnection for authenticated HTTP and PanelProcess for child processes and readiness; these changes preserve the existing local activation protocol.

The existing AnalyzerAdapter, AnalyzerOrchestrator, ToolFinding, DefaultRegressionPolicy, SnapshotChecker and SnapshotStore remain the quality-control path. Python adapters keep their execution and normalization. Adapter applicability now declares source suffixes, dependency availability and project-only execution; the orchestrator receives adapters and settings explicitly. No separate frontend regression service exists.

Frontend adapters invoke a packaged runner using the user's Node.js. For each analyzer, `FrontendEnvironment` uses the shared directory when it contains all required packages, falling back to the project directory otherwise. Nuxt always resolves from the project. ESLint parsers only attach qualified symbols to numeric upstream diagnostics. File snapshots store normalized before-findings alongside source metadata. Legacy source-only snapshots remain readable. Deleted files need no file analysis, but project compilers still detect broken consumers.

Both hook commands share event dispatch and JSON delivery in `hooks/cli.py`. HookRuntime composes the services. PreToolHook and PostToolHook each capture the affected files once for fingerprinting and analysis, then check for concurrent edits before saving the outcome.

RequestGate uses the same orchestrator and canonical regression policy for an immutable UserPromptSubmit baseline and full Stop comparison. A processing receipt prevents a failed baseline capture from silently becoming a new baseline. Stop permits bounded same-turn continuations. Identical failed input cannot consume another continuation. An analyzer failure yields `CHECK_UNAVAILABLE` when no blocking issue is confirmed. This advisory allows work to continue without `PASS` or a code retry charge. An incomplete baseline remains immutable after edits. Confirmed regressions and policy or protocol violations retain their blocking behavior.

Retry state is scoped by session, resolved working directory and turn. SnapshotStore claims and consumes a file snapshot before committing its verification outcome; operation receipts prevent redelivery from charging the same check twice. An interrupted or invalid operation fails closed instead of creating a replacement baseline. This scope does not implement a shared retry budget across independent subagent sessions.

`GlobalPolicy` owns opt-in user defaults, Codex project trust and the shared digest. `ProjectPolicy` resolves standalone settings or combines detected languages, matching global analyzers and explicit overrides. ProjectFiles defines selected inputs and fingerprints without persistent caching. The installer and doctor reuse these components; they are independent of any GUI. FileLock retains POSIX locks and provides a Windows locking branch. AtomicFile remains the only shared persistence primitive.

Temporary compiler configurations extend the user's original configs and referenced projects. Strict flags and noCheck=false are imposed in the temporary graph, and build-info stays temporary. Single projects use noEmit; referenced projects build declarations only into temporary output directories so dependent projects can be checked without TS6310. Typed ESLint retains each project’s compiler options and resolves source imports directly instead of depending on unbuilt reference outputs. The compiler separately verifies the reference graph. Nuxt preparation is an explicit opt-in side effect of full compiler passes; init may use that pass to prepare missing Nuxt types after explicit --prepare-nuxt consent. No project tsconfig is rewritten.

## Check lifecycle

| Event | Coverage | Checks |
| --- | --- | --- |
| PreToolUse / PostToolUse | Patched files | Untyped ESLint, selected SonarJS rules, Prettier and enabled Python adapters |
| First UserPromptSubmit | Entire selected project | Typed ESLint, applicable compiler, Prettier and enabled Python adapters |
| Stop | Entire selected project | The same policy as the immutable request baseline |

Each analyzer has one `project_timeout` budget per full pass. Ruff batches explicit paths within a portable argument budget. Flake8 uses one process per project pass; its mandatory CFQ001 pass calls the installed flake8-functions checker directly, avoiding unrelated Flake8 plugins. The upstream checker supplies all measurements; Harness only normalizes diagnostics and associates symbols. Project passes check untouched consumers using `tsc` or `vue-tsc` without running both compilers. Stop permits at most three continuations by default under the same session/cwd/turn.

Black, Pylint and MyPy receive the project file list in one runner per tool. Black groups files by configuration root. Black and Pylint use up to four workers each. MyPy can retry duplicate module names with explicit package bases within the same deadline. Prettier uses up to two short-lived Node processes, resolves configuration once per file and returns findings in input order. A timeout triggers process group cleanup and an infrastructure failure. No analysis service or persistent cache is needed.

## Policy and boundaries

Global approval covers the user defaults, Python configuration and user hook file, independently of the installed package version. Legacy version-bound approvals remain valid only when their digest matches the current protected files for a known released version. Reading an approval does not rewrite it. Automatic checks require a trusted project in the user's Codex configuration. A project with no local settings needs no separate approval file. Explicit overrides require approval outside the project. Request baselines include both the approved policy and the effective settings. Changes require a new request. Standalone project approvals also exclude the package version and accept legacy records by the same exact-input check. Request identities additionally cover packaged Python defaults and the selected frontend rule manifest. Active baselines are never rewritten during compatibility checks.

One explicit root is active at a time, including in-root tsconfig references. npm, pnpm and Yarn with node_modules are supported. Yarn PnP, Stylelint and architectural analyzers are excluded. Node is never bundled, installed or upgraded. Python-only checks require no Node runtime. Hooks never download packages or depend on a running UI. File hooks filter out paths beyond the active root before enforcing the retry limit. Source collection skips symlinks and generated test outputs. The project's own `tmp/` stays in scope. Policy discovery checks configuration names independently of source extensions and rejects symlinks for those files. Explicit `policy_files` must resolve inside the project. Harness hashes their contents.

The full profile definitions and numeric comparison semantics are documented in [analyzers](analyzers.md); the machine-readable rule manifests remain the acceptance reference. Existing Python configuration and legacy snapshots remain supported. CLI output and the canonical regression policy are shared across languages.

## Initialization

Desktop installers preview the Python target and PWA port, verify the SHA-256 digests of the bundled Harness and pip wheels, then run pip from a temporary directory. New environments use `venv --without-pip`. The installer invokes `DesktopSetup` after installing the release wheel. It registers and tests activation unless disabled. Neither pip nor hooks bootstrap the listener. With explicit consent, desktop setup, global initialization or `doctor --fix` uses `SharedToolchain` to install pinned npm packages under `~/.codex/harness/tools/frontend/` and probe them outside user projects.

The CLI and the local UI use `ProjectSetup` with the same project policy, hook registration, stack detector and configuration loader. Both pass immutable `InstallationOptions` into preview. The plan retains these choices alongside previous contents, proposed changes, resolved dependencies and the projected policy digest. The loader previews defaults and legacy migration without writing files.

Under a file lock, the installer rebuilds the plan from the original choices and rejects stale inputs. It probes the selected tools against the proposed settings and rechecks the plan. When global Python options change, the affected adapters validate them on an empty temporary file. The installer uses `AtomicFile` with backups, verifies hook registration and approves only the expected digest.

The graphical form separates saving settings, installing packages, verification and diagnostics. Pending drafts live under the user Harness UI directory. Package installation invalidates the plan. The user must review the new inputs and digest before configuration and approval. A failed operation exposes its last real step. Package managers do not provide a general rollback. Explicit disable removes exact local Harness groups only. Client trust remains a separate Codex decision.

The hook entry point reads the [packaged engineering guidelines](https://github.com/r-tatarinov/codex-harness/blob/master/src/codex_harness/defaults/engineering.txt) only for a prepared `UserPromptSubmit` response. It returns them in `hookSpecificOutput.additionalContext` and keeps the baseline status in `systemMessage`. The installer has no access to instruction files through its plan or API. Project instructions stay under the user's control.

## Optional local UI

`ui` and `init --pwa` load the optional Litestar application and Uvicorn on one loopback origin. `application.py` builds application state and `includes_routes` registers the feature controllers explicitly. Each feature keeps HTTP verb methods in `router.py`, shared behavior in `base.py` and request or response models in `schemas.py`. Named dependencies supply the active project and application resources per request. Controller instances hold no request state.

The internal HTTP routes use direct paths. Schema and documentation endpoints are disabled. Vue Router uses URL fragments and the static router serves only the bundled files. Strict Pydantic validation applies to request bodies.

The launch link carries a one-use secret in its fragment. The client clears it before navigation and exchanges it for an HttpOnly, SameSite session signed with a local key. Host, Origin and custom request headers are checked. CLI and hooks do not access the UI session.

One workspace is active per server. Both `POST /projects/pick-directory` and `POST /projects/connect` require an authenticated session and a verified local user. The first opens a system dialog and returns only the selected path or `null` on cancellation. The second requires explicit confirmation. It checks the directory and project boundary before recording a recent root. It does not grant Codex trust. `POST /projects/select` accepts `global` or an identifier from recent and trusted roots. The server checks the active workspace header and draft scope before applying changes. A switch clears the preview and diagnostics and restores a saved draft only when its workspace and configuration revision match. Global diagnostics skip project discovery and file checks. The local list under `~/.codex/harness/ui/` stores only recent project paths.

Blocking operations run in the server thread pool. One installation runs at a time, with an in-memory status that survives browser reloads while the server runs. Long operations hold the active project stable. The service worker precaches the public application shell only. The browser stores appearance and language separately from Harness policy. The UI does not retain a history of diagnostic reports.

A stdlib-only activation listener holds the loopback socket and hands it to a fresh Uvicorn child on demand. A per-user login entry restores the listener without a second app icon. Backend shutdown does not poll HTTP and therefore cannot wake itself; panel windows share a stop notification. Package updates refresh idle backends without terminating active operations. Local session bootstrap can verify the exact TCP client owner through Linux procfs, macOS lsof or Windows TCP/process ownership; unverifiable connections retain the private-link flow. Hooks import no UI frameworks. Hooks do not register or start the panel; UI lifecycle never delays a quality gate. Request fingerprints use the enabled adapters’ input suffixes; Python-only projects never inspect frontend dependencies.

Blocking file locks wait at most 30 seconds. Node timeout cleanup waits for the terminated parent, without waiting indefinitely for a detached descendant to close inherited output pipes. HTTP requests have a 30-second client deadline (five minutes for explicit diagnostics and ten seconds for session bootstrap); a timeout does not imply cancellation of a server operation.

## Agent Workspace

The optional Litestar application starts a single Codex App Server on demand over stdio. The browser uses authenticated local routes and a bounded event stream per open chat. Codex stores threads. Harness resolves their working directories against the active workspace and keeps only live turn state, scoped notes and review references. Closing a stream does not interrupt a turn. On connection or queue overflow the server sends the in-progress items for that thread, then subsequent deltas. The browser merges these with a page of history by item ID. Completed items leave the live buffer.

Child hooks opt in to per-turn reports via `HARNESS_REPORT_CHECKS`. Reports reuse the canonical comparison, contain up to 5,000 findings and have no authority over retries or baseline decisions. Process sampling uses psutil. Storage removal accepts a short-lived preview identifier and checks the same files again. CLI and hooks do not import the optional UI.

Usage analytics resolves active and archived threads through `thread/list`. It reads only matching Codex rollout files, streams progress and returns daily aggregates. File identity and account scope bound reuse in process memory. Distinct response records take precedence over verified legacy counter deltas. Account usage and limit snapshots remain separate. No history database or background collector is required.

Account and reset routes require Global. Confirmation binds a short-lived preview to the account, selected reset and observed limits. The backend rechecks the snapshot under a lock and passes the preview UUID to Codex as the idempotency key. No credentials enter the browser.
