# Architecture

The existing AnalyzerAdapter, AnalyzerOrchestrator, ToolFinding, DefaultRegressionPolicy, SnapshotChecker and SnapshotStore remain the quality-control path. Python adapters keep their execution and normalization. Adapter applicability now declares source suffixes, dependency availability and project-only execution; the orchestrator receives adapters and settings explicitly. No separate frontend regression service exists.

Frontend adapters invoke a packaged Node runner using the user's installed node and local project packages. Each tool owns its configuration, diagnostic parsing and failures. ESLint parsers only attach qualified symbols to numeric upstream diagnostics. File snapshots for opted-in projects store normalized before-findings alongside source metadata; legacy source-only snapshots remain readable. Deleted files need no file analysis; project compilers still detect broken consumers.

HookRuntime composes services. PreToolHook and PostToolHook retain operation receipts, snapshot claiming/consumption and retry rules. RequestGate uses the same orchestrator and canonical regression policy for an immutable UserPromptSubmit baseline and full Stop comparison. A processing receipt prevents a failed baseline capture from silently becoming a new baseline. Stop permits bounded same-turn continuations; identical failed input cannot consume another continuation. Infrastructure failures remain distinct from findings and do not charge code retries.

Retry state is scoped by session, resolved working directory and turn. SnapshotStore claims and consumes a file snapshot before committing its verification outcome; operation receipts prevent redelivery from charging the same check twice. An interrupted or invalid operation fails closed instead of creating a replacement baseline. This scope does not implement a shared retry budget across independent subagent sessions.

ProjectPolicy adds opt-in configuration and external approval. ProjectFiles defines selected inputs and fingerprints without persistent caching. The installer and doctor reuse these components; they are independent of any GUI. FileLock retains POSIX locks and provides a Windows locking branch. AtomicFile remains the only shared persistence primitive.

Temporary compiler configurations extend the user's original configs and referenced projects. Strict flags and noCheck=false are imposed in the temporary graph, and build-info stays temporary. Single projects use noEmit; referenced projects build declarations only into temporary output directories so dependent projects can be checked without TS6310. Typed ESLint retains each project’s compiler options and resolves source imports directly instead of depending on unbuilt reference outputs. The compiler separately verifies the reference graph. Nuxt preparation is an explicit opt-in side effect of full compiler passes; init may use that pass to prepare missing Nuxt types after explicit --prepare-nuxt consent. No project tsconfig is rewritten.

## Check lifecycle

| Event | Coverage | Checks |
| --- | --- | --- |
| PreToolUse / PostToolUse | Patched files | Untyped ESLint, selected SonarJS rules, Prettier and enabled Python adapters |
| First UserPromptSubmit | Entire selected project | Typed ESLint, applicable compiler, Prettier and enabled Python adapters |
| Stop | Entire selected project | The same policy as the immutable request baseline |

Project passes detect errors in untouched consumers without paying the full type-checking cost on every patch. Use tsc for TypeScript or vue-tsc for Vue/Nuxt, without redundant compiler runs. Stop permits at most three continuations by default under the same session/cwd/turn; infrastructure errors do not spend correction attempts.

## Policy and boundaries

Project configuration is versioned, but its approval is stored in user state outside the repository. Changing policy requires explicit approval and a new request baseline. This is a workflow guard, not isolation from a process with the user's permissions.

One explicit root is supported, including in-root tsconfig references. npm, pnpm and Yarn node_modules installations are supported. Yarn PnP, Stylelint, GUI, PWA and architectural analyzers are excluded. Node is never bundled, installed or upgraded; Python-only operation never requires it. Gates use local dependencies and never fetch packages. No background services or additional persistent caches are used.

The full profile definitions and numeric comparison semantics are documented in [analyzers](analyzers.md); the machine-readable rule manifests remain the acceptance reference. Existing Python configuration and legacy snapshots remain supported. CLI output and the canonical regression policy are shared across languages.

## Initialization

The CLI composes ProjectSetup with the existing policy, hook registration and stack detection components. ProjectSetup reads settings, previews changes and writes configuration through AtomicFile. Pure argument transformations stay separate from persistence. Frontend installation and probes belong to the adapter package and reuse NodeProcess; doctor uses the same probe without installation or Nuxt preparation.

Initialization preserves the sequence: preview, explicit confirmation, optionally authorized dependency installation, configuration writes, dependency/configuration verification, and approval of the verified policy. An unsuccessful check does not approve the new policy. Existing hook handlers and user settings are preserved. No additional service layer or dependency container is used.
