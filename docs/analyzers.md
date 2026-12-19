---
title: "Analyzers and reproducible profiles"
description: "Choose Ruff, ESLint, TypeScript and Vue checks, compare frontend profiles and inspect the exact numeric limits."
position: 4
icon: i-lucide-file-search
---

# Analyzers and reproducible profiles

Harness ships node-semver 7.8.6 for its own dependency compatibility checks. Projects need only their selected analyzers and plugins. They do not need to declare `semver` for Harness. Analyzer dependencies may still include their own copies.

The complete effective ESLint configurations, including inherited rules, disabled conflicts and all resolved options, are committed in [Strict](https://github.com/r-tatarinov/codex-harness/blob/master/docs/quality/strict-rules.json), [Recommended](https://github.com/r-tatarinov/codex-harness/blob/master/docs/quality/recommended-rules.json), and [file/project split](https://github.com/r-tatarinov/codex-harness/blob/master/docs/quality/split-rules.json). These machine-readable manifests are the acceptance reference, not just a list of extra rules. The packaged configuration is `src/codex_harness/checks/analyzers/frontend/assets/config.mjs`.

Strict is the default frontend profile. It combines @eslint/js recommended, typescript-eslint strictTypeChecked and stylisticTypeChecked, Vue flat/recommended, the agreed Clean Code and SonarJS rules. Enabled rules are promoted to error. eslint-config-prettier removes formatting conflicts before mandatory rules are applied. Dynamic import is not prohibited. Custom starts from Strict and permits explicit approved overrides. Recommended uses upstream recommended type-checked presets and Vue recommended with formatting conflicts removed. These profiles do not replace global Python analyzer settings.

| Profile | JS file / project | TS file / project | Vue file / project |
| --- | ---: | ---: | ---: |
| Strict | 81 / 81 | 108 / 160 | 217 / 269 |
| Recommended | 63 / 63 | 68 / 91 | 173 / 196 |

File checks use the official disableTypeChecked preset; type-dependent rules remain enabled in project checks. Vue comment-directive is disabled so template comments cannot suppress mandatory findings. noInlineConfig is always true. Strict ban-ts-comment prohibits ts-ignore, ts-nocheck and ts-expect-error; intentional changes require an approved Custom policy.

## Numeric policy

| Python | Frontend | Limit | Difference |
| --- | --- | ---: | --- |
| Flake8 CFQ001 | max-lines-per-function | 80 | Both count physical lines; JS includes IIFEs and preserves comments/blank lines. Decorators and language syntax differ. |
| Ruff C901 | complexity | 10 | ESLint classic variant; branch definitions differ by language. |
| Ruff PLR0915 | max-statements | 50 | Statement classification differs; top-level functions are included. |
| Ruff PLR1702 | max-depth | 4 | ESLint block nesting differs from Python AST nesting. |
| Ruff PLR0912 | No exact selected equivalent | — | Branch count is not cyclomatic or cognitive complexity. |
| No selected Python equivalent | sonarjs/cognitive-complexity | 15 | Sonar's upstream algorithm. |
| No selected Python equivalent | max-nested-callbacks | 3 | Callback nesting, not block nesting. |
| No selected Python equivalent | max-params / @typescript-eslint/max-params | 5 | TypeScript void `this` is excluded. |

Values and limits come from analyzer diagnostics. Parsing an upstream AST supplies qualified symbol identity only. Anonymous callbacks use scope-local ordinals: reordering anonymous siblings can change identity. Top-level metrics belong to the module. New over-limit metrics and increases fail; equal/decreasing debt is allowed. Below-threshold changes do not produce metric diagnostics and are not tracked.

Ordinary findings are counted by file/tool/rule/message. Exact SonarJS message templates for identical functions, duplicated branches and identical conditions have embedded line references normalized. Other numbers remain intact. Compiler checks cover the whole project, including unchanged consumers and Vue templates. Strict temporary compiler overlays enable the agreed strict flags, noCheck=false and Vue strictTemplates; originals are preserved. Temporary build-info is removed after checking, with no persistent compilation cache.

## Python analyzers

Ruff and Flake8 are enabled by default. Ruff runs ordinary configured rules separately from isolated C901, PLR0912, PLR0915 and PLR1702 metric checks, with `--ignore-noqa` for metrics. Flake8 runs flake8-functions for CFQ001 with `--disable-noqa` in isolation and any additional selected rules in its regular pass.

The default Ruff `extend_select` includes PLC0415 for local imports, [C414](https://docs.astral.sh/ruff/rules/unnecessary-double-cast-or-process/) for redundant collection operations, [SIM114](https://docs.astral.sh/ruff/rules/if-with-identical-branches/) for identical branches and [RUF034](https://docs.astral.sh/ruff/rules/if-expr-with-identical-branches/) for identical conditional expressions. Explicit user lists remain unchanged. Review broader design decisions using the optional [project instructions](cli.md#project-instructions).

Pylint, Black and MyPy are optional adapters using their native project configuration when enabled. Black checks formatting without modifying source. Python analyzer selection and options remain in the [versioned global configuration](cli.md#python-configuration); project initialization can override the selected tool set. All five adapters share the same finding model and regression policy as frontend tools.

Black accepts a single `target_version` or a list such as `["py312", "py313"]`. Ruff accepts one target. Harness passes each MyPy error code separately. For Black's `skip_string_normalization`, `skip_magic_trailing_comma`, `preview` and `unstable`, and MyPy's `strict` and `ignore_missing_imports`, `false` omits the flag. The project configuration then applies when enabled, otherwise the tool uses its own default. MyPy options with a reverse flag use that flag for `false`.

## Dependency versions

Compatibility was exercised with these exact local versions:

| Package | Version |
| --- | --- |
| eslint / bundled @eslint/js | 10.16.0 / 10.0.1 |
| typescript-eslint / typescript | 8.75.0 / 6.0.3 |
| eslint-plugin-vue / vue-eslint-parser | 10.13.0 / 10.5.1 |
| eslint-plugin-sonarjs | 4.2.3 |
| vue-tsc | 3.4.1 |
| prettier / bundled eslint-config-prettier | 3.10.2 / 10.2.0 |
| semver | 7.8.6 |
| Vue / Nuxt | 3.5.47 / 4.7.1 |

The installer pins missing project tools to these versions and retains existing declarations; bundled configurations ship with Harness. Keep the project's package-manager lockfile under version control. Doctor checks selected packages, peer requirements and Node engine ranges of required transitive dependencies using semver. It also checks effective rule and configuration loading. Harness has no fixed Node version. Local checks used Node 24.22.1 and 26.13.1. Rerun doctor and gates after dependency changes.

Upstream references: [ESLint configuration](https://eslint.org/docs/latest/use/configure/configuration-files), [typescript-eslint configurations](https://typescript-eslint.io/users/configs), [Vue flat configuration](https://eslint.vuejs.org/user-guide/), [SonarJS](https://github.com/SonarSource/SonarJS), [TypeScript options](https://www.typescriptlang.org/tsconfig/), [Vue language tools](https://github.com/vuejs/language-tools), [Nuxt type checking](https://nuxt.com/docs/4.x/guide/concepts/typescript), [Prettier configuration](https://prettier.io/docs/configuration).

## Compiler and formatter options

Single-project compiler passes set `noEmit: true`; reference graphs use the upstream build mode with `emitDeclarationOnly: true`, `declaration: true`, `noEmitOnError: false` and output/declaration directories under the temporary overlay directory. No JavaScript or declarations are written into the project. Every compiler pass sets `noCheck: false`, uses English non-pretty diagnostics and keeps build-info temporary. Explicit rootDir is preserved; composite defaults retain the original configuration directory, while other declaration builds use the selected project root. Temporary output-path prefixes in diagnostics are normalized. Strict and Custom enable every `strictFlag` option declared by the installed TypeScript compiler. With TypeScript 6.0.3 these are `noImplicitAny`, `strictNullChecks`, `strictFunctionTypes`, `strictBindCallApply`, `strictPropertyInitialization`, `strictBuiltinIteratorReturn`, `noImplicitThis` and `useUnknownInCatchVariables`. They also set `strict`, `noUncheckedIndexedAccess`, `exactOptionalPropertyTypes`, `noImplicitReturns` and `noFallthroughCasesInSwitch` to true. Vue additionally sets `strictTemplates: true`. Recommended retains the project's typing flags. Referenced composite projects retain their effective rootDir. Existing target, module, resolution, library and path-alias settings are inherited.

Prettier calls `resolveConfig` with EditorConfig support, respects the root `.gitignore` and `.prettierignore`, infers the parser from the source path and calls `check` without writing. Harness does not impose a separate formatting style. All upstream style options remain those of the selected local Prettier version and project configuration. A previously unformatted file remains ordinary baseline debt; formatting is a per-file finding, not a count of individual whitespace edits. Explicit [formatting](cli.md#correct-formatting) uses the same Black or Prettier configuration; hooks never rewrite source files automatically.

The mandatory ESLint pass ships the unmodified `@eslint/js` 10.0.1 recommended configuration and `eslint-config-prettier` 10.2.0 configuration with their MIT licenses. These are Harness policy resources and are not required as project dependencies. Existing project ESLint configurations may still import their own copies. ESLint, SonarJS, TypeScript/Vue plugins and compilers, and Prettier run from the approved shared Harness installation, or from a complete project-local installation when shared tools are unavailable. Review missing shared dependencies in Global Settings, or explicitly approve a project installation. Hooks never download packages. Missing packages are reported together; peers resolve from the package that declares them, including pnpm layouts.

Ruff PLR1702 can point to an outer conditional or try block before a nested function. Harness retains function associations where available, then uses the enclosing class or module scope. Numeric measurements still come exclusively from Ruff; existing debt and line shifts remain allowed, while increased scope metrics are regressions.
