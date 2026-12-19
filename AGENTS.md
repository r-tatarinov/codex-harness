# Codex Harness Engineering Rules

These instructions apply to the entire repository. Preserve them when extending or refactoring the project.

<!-- codex-harness:begin -->

## Engineering methodology

Follow the project's instructions first. Respect the language, framework and existing contracts. Apply these rules to the work in scope.

### Before editing

- Identify each entry point, its consumers and required side effects. Trace validation, normalization, defaults and mutations. Type hints alone cannot validate external input.
- Find the existing owner of the behavior. Check the standard library and current dependencies before adding code.
- Keep private data local. Use synthetic examples in public code, documentation, fixtures and media. Inspect staged changes and artifacts before publishing. Never disclose private paths, projects, conversations, account data or credentials without explicit authorization.

### Design and implementation

- Keep the simplest readable solution that meets current requirements (KISS, YAGNI). Share decisions that must change together (DRY). Keep unrelated decisions separate.
- Group code by domain. Give each component one responsibility. Name types and variables for what they represent and methods for what they do. Avoid vague helpers, forwarding wrappers and artificial file splits.
- Write workflows in execution order. Extract meaningful actions, not individual conditions. Prefer early returns when they preserve independent checks and cleanup. Catch only errors you can handle at that boundary.
- Compose independent collaborators. Use a base class or mixin only for shared behavior. Reuse collaborators for their intended lifetime. Keep request-specific data out of shared state.
- Validate at boundaries. Normalize once. Recheck mutable external state when it can change. Preserve authorization, concurrency checks and cleanup.

### Python

- Keep imports at module scope. Order methods by constructor, instance methods and properties, class methods, then static methods. Within each group, put callers above helpers.
- Access members through `self` or `cls`. Inject services or declare their types as named class constants and construct through the owner. Construct values, exceptions and context managers directly. Assemble components at entry points. Preserve idiomatic ORM and framework APIs.

### Check the contract before simplifying

- `IF active THEN RETURN true ELSE RETURN false` → `RETURN active` only for a boolean.
- `TRY save() CATCH error RETHROW error` → `save()` if propagation is identical and the handler has no side effects.
- `toString(name)` → `name` if already a string requiring no formatting.
- `encodeJson({rules: encodeJson(rules)})` → `encodeJson({rules: rules})` for structured rules.
- `loadConfig() THEN validateConfig(config)` → `loadConfig()` if every load validates identically.
- `FUNCTION run(x) RETURN execute(x)` → call `execute(x)` directly if the wrapper adds no contract or behavior.
- `Parser(output).parse(status)` → `self.parser.parse(output, status)` for a reusable parser.
- `sorted(copy(items))` → `sorted(items)` if sorting returns a new collection. Keep the copy before an in-place sort when callers need the original order.

### Before finishing every task

Review the entire diff against these rules. Check names, ownership, dependencies, method order, nesting, duplication and unnecessary checks, conversions, defaults or exception handlers. Look for a supported input, caller, mutation or side effect that would make each proposed simplification incorrect. Preserve behavior when unsure.

Fix the violations you find. Verify that splitting code reduced overall complexity. Run the project's configured checks and relevant tests. Report only observed results and unresolved limitations.

<!-- codex-harness:end -->

## Source code

- Do not add comments, docstrings, shebangs, or inline suppression directives to Python source. Express intent through precise names, types, and small components. Put necessary explanations in documentation.
- Preserve operational string literals and external-tool arguments, including options that control how analyzers handle comments in user code.
- Keep type hints on component interfaces and functions. Keep classes and methods focused and reasonably sized.
- Keep each method focused on one logical action. Express high-level workflows as calls in execution order. Prefer early returns when they remove nesting without skipping independent checks.
- Order classes from top to bottom with the constructor first, followed by instance methods and properties, then class methods and finally static methods. Within each group, place callers above their implementation details.
- In Python use `self` or `cls` for the class's own methods, attributes and constants. Use `super()` for base behavior. Keep static methods independent of class state.
- Inject collaborators or declare fixed component types as named class constants. Construct them through `self` or `cls` inside methods. Use inheritance or a focused mixin for shared behavior and composition for independent components. Never share mutable request or analysis state across calls. Avoid inline service construction followed by a single call, forwarding wrappers, and inheritance solely for code access.
- Direct construction is appropriate for values, exceptions, context managers and composition at entry points. Preserve idiomatic standard library, ORM and framework APIs such as `User.id`, `User.objects.filter(...)` and `Model.model_validate(...)`.
- Avoid utility classes, static-only classes and God Objects. Use names that express a concrete domain responsibility.

## Module boundaries

- Define data schemas, Protocol contracts, exception classes, implementation classes, and module-level functions in separate modules. The separation applies to definitions, not imports.
- Use dataclass, TypedDict, enum, and type aliases for schemas and value objects. Schema modules may also contain related constants. Validation of a value object's own data and computed properties are allowed; service orchestration and infrastructure lifecycle do not belong in schemas.
- Keep Protocol definitions separate from their implementations. Use Protocol for replaceable component contracts.
- Group modules by domain under `src/codex_harness`. Use one Python class per file, including schemas, exceptions, protocols, installers and CI scripts. Name its module after the class in snake_case. Keep imports at module scope, including optional and platform dependencies. Do not hide imports in methods with importlib.
- In Python, place transformations, parsing, normalization, serialization, validation and presentation with their domain objects or components. Reuse an existing owner before introducing a class. Do not collect unrelated functions in utility or static-only classes. TypeScript and Vue retain idiomatic functions and Composition API.
- Module-level Python functions are reserved for required integration boundaries: console and module entry points, framework dependency providers, callbacks and decorators. Keep domain work in components. A tool runner remains an implementation detail of its adapter, not a parallel checking service.
- Use classes for domain entities, policies, orchestration, lifecycle, persistence, and components with dependencies. Inject service dependencies through constructors; do not add a DI framework or container.
- Keep dependencies directional and imports acyclic. Expose only useful package entry points through explicit exports. Do not add dynamic compatibility exports or wrappers for obsolete internal imports.

## Analyzer architecture

- All external analyzers implement the AnalyzerAdapter contract in `src/codex_harness/checks/analyzers/analyzer_adapter.py`. Ruff, Flake8, Pylint, Black, and MyPy have the same external analyze interface.
- Each adapter owns its tool's execution, configuration details, parsing, and normalization. Tool-specific diagnostic schemas and pure helpers remain inside the tool package.
- Normalize analyzer output into ToolFinding. Do not restore a separate legacy numeric Finding model or parallel tool-specific quality services.
- AnalyzerOrchestrator owns the configured analyzer set and the common execution process. It receives settings and adapters explicitly and returns analyzer-neutral findings.
- Keep concrete tool imports in adapter packages and composition/catalog/registry modules. Shared regression and snapshot layers must not import Ruff or any other concrete analyzer.
- Validate external-tool output and normalize syntax diagnostics inside the responsible adapter. Infrastructure failures must remain distinguishable from source findings.

## Regression policy

- DefaultRegressionPolicy in `src/codex_harness/checks/default_regression_policy.py` is the sole canonical before/after comparison implementation. Its RegressionPolicy contract lives separately in `src/codex_harness/checks/regression_policy.py`.
- Existing technical debt is allowed; new technical debt is a regression. Reducing existing debt is allowed even when a metric remains above its limit.
- Scope ordinary findings by file, tool, code, and message, and account for occurrence counts. Line movement within a file does not create a regression. Debt in one file or tool cannot offset debt in another.
- Scope metrics by file, tool, code, and qualified symbol. Compare values numerically: a new over-limit metric or an increase is a regression; an equal or lower existing value is allowed.
- Keep analyzer-specific aggregation, such as Ruff nesting normalization, inside the adapter. Do not duplicate regression decisions in adapters, hooks, or CLI code.
- Do not reintroduce independent find_regressions or tool-specific check_snapshot implementations.

## Snapshots, hooks, and persistence

- SnapshotChecker owns before/after verification and coordinates an injected AnalyzerOrchestrator, RegressionPolicy, and SnapshotStore.
- SnapshotStore owns snapshot capture, persistence, changed-file filtering, claiming, and consumption. Keep snapshot schemas separate from persisted-document parsers. Deleted files do not introduce new findings and need no analyzer execution.
- Keep PreToolHook and PostToolHook separate from console entry points and pure response formatting. Hooks must not contain analyzer-specific logic.
- Keep successful hook statuses out of model context. Deliver engineering guidance on UserPromptSubmit for active, approved projects on PREPARED and CHECK_UNAVAILABLE. Reuse confirmed context and restore missing guidance after compaction. Context refresh must not rebuild baselines or rerun analyzers. Keep diagnostics and blocking decisions intact without repeating the same reason across model-visible fields.
- RetryStore and RetryScope own turn-scoped retry persistence and locking. Preserve scope identity, retry limits, successful-check reset behavior, and snapshot redelivery handling.
- Consume a claimed snapshot before committing its verification outcome. Infrastructure failures must not advance the retry counter or overwrite the last diagnostics. Replayed PostToolUse events must not count the same snapshot again.
- Keep configuration loading, migration lifecycle, pure mapping transformations, schema validation, and environment policies in their respective components.
- Use AtomicFile for shared atomic persistence. Preserve exclusive default-config creation, legacy backups, versioned user configuration, and cleanup behavior after a committed write.
- Keep confirmed regressions and policy/protocol violations blocking. Analyzer infrastructure failures report CHECK_UNAVAILABLE without denying the task, claiming PASS or consuming correction attempts. Preserve incomplete baselines without silently rebuilding them after edits. The BLE001 exception in pyproject.toml covers only the shared CLI boundary in `src/codex_harness/hooks/cli.py`; do not broaden it, disable analyzer rules globally or restore inline suppressions.

## Compatibility and documentation

- Preserve all five console script names and their CLI behavior, output formats, and exit codes.
- Preserve PreToolUse/PostToolUse response formats, snapshot JSON, user configuration, analyzer selection, and quality/regression semantics unless the requested task explicitly changes them.
- Internal imports may change. Migrate all callers and remove superseded implementations instead of retaining a second architecture for compatibility.
- Keep README.md and README.ru.md semantically aligned. Update inaccurate descriptions without filling user documentation with internal implementation details.
- Do not change user configuration or dependencies merely to make repository quality checks pass.

## Verification

- Do not create tests/, add unit or integration tests, restore the deleted test suite, or add test dependencies. Maintain existing CI smoke scenarios in .github/scripts; shell files orchestrate commands and Python files exercise Python behavior. Do not embed Python programs in YAML or shell heredocs.
- Verify changes using Ruff, Black in check mode, MyPy with check_untyped_defs, existing Harness CLI/snapshot checks, and relevant CLI smoke scenarios.
- Audit Python source with tokenize and AST when changing source organization. Prefer existing Harness verification capabilities; temporary inspection scripts may be used when no existing check covers the invariant. Maintain the repository-only architecture check in `.github/scripts/architecture_check.py` and run it through `.github/scripts/quality.sh`. Keep exploratory audits temporary. Do not impose these structural rules on projects checked by Harness.
- Check for cyclic imports, stale internal imports, duplicate regression logic, unused legacy modules, and concrete analyzer dependencies in shared layers.
- For runtime changes, verify existing and new debt, occurrence counts, equal/decreasing/increasing metrics, hook failure responses, snapshot redelivery, and retry limits as relevant.
- For packaging changes, build a wheel from a clean source tree, install it in an isolated environment, and verify imports and console entry points. Do not let stale build artifacts reintroduce removed modules.
- Report the checks actually run and any failures or limitations. Do not claim a check passed unless its result was observed.
- Keep this repository's engineering methodology in sync with `src/codex_harness/defaults/engineering.txt`. Edit the resource first. Harness must never create, edit or remove user or project instruction files.

## Frontend integration

- Preserve the full pinned profiles in docs/quality and the fast/project split. Use upstream rules and numeric diagnostics only; AST traversal associates symbols, never computes metrics.
- Keep Node optional for Python-only use. Never install Node or fetch packages from a hook. Yarn PnP and Stylelint are out of scope.
- Keep mandatory ESLint noInlineConfig enabled. Normalize embedded Sonar line references only for verified rule message templates.
- Request baselines are immutable within session/cwd/turn. Project checks share the canonical regression policy and run synchronously without analysis services. Reuse complete project results across turns only when source and inter-file inputs, effective policy, configurations and tool environments match. Keep each turn's baseline immutable. Incomplete results and contexts with untracked executable configuration require analysis. Bound cache storage and process concurrency. Independent formatting checks may reuse matching per-file results.
- The optional UI uses the official Nuxt UI Dashboard Vue/Vite template, its design tokens and existing components. Keep English and Russian strings together, retain keyboard and mobile access, and use local assets. Avoid custom design systems, decorative gradients and unnecessary animations.
- Keep Litestar and Uvicorn optional. Use feature-specific controllers with HTTP verb methods, named dependencies and explicit route registration. Keep request data out of shared controller instances. Disable schema and documentation routes for the internal API. Share installation, policy and diagnostic logic with the CLI. Keep Vue navigation in the URL fragment and cache only public static files.
- Check frontend changes with the pinned Strict profile, Prettier, TypeScript, vue-tsc and a production build. Exercise the installed wheel with an isolated home and temporary projects.
