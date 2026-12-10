# 0.2.0 verification

Observed on Linux x86_64, Python 3.14.4 and user-installed Node 26.13.1. Node 24 was unavailable and was not downloaded. No claim is made for native Windows, WSL or macOS execution. The code includes Windows locking/launcher handling, but those branches still need native verification.

## Development commands

Run these commands from the repository root after installing the checkout. The Python core and JavaScript analyzer runners need separate checks. Follow [AGENTS.md](../AGENTS.md) for additional verification relevant to your changes.

### Python checks

```sh
python -m ruff check checks hooks src
python -m ruff format --check checks hooks src
python -m black --check --target-version py312 checks hooks src
python -m mypy --check-untyped-defs --follow-untyped-imports -p codex_harness
```

MyPy checks the installed package, so reinstall with `python -m pip install ".[init]"` after source changes. These commands do not cover the JavaScript modules.

### JavaScript checks

Use your existing Node installation and an absolute path to a local project containing `eslint`, `@eslint/js`, `eslint-plugin-sonarjs`, `eslint-config-prettier` and `prettier` in `node_modules`. The [analyzer reference](analyzers.md#dependency-versions) lists verified versions. Replace `/absolute/path/to/project` below with that project's root; keep the working directory at the Harness repository root. No package is downloaded or installed by this command.

The following Bash command checks all six shipped `.mjs` modules. It reuses Harness's Strict profile, including `noInlineConfig`, and declares the Node globals used by these modules. Prettier uses each source file's resolved configuration. Both checks are read-only and return a nonzero exit status for findings or execution errors.

```sh
node --input-type=module - /absolute/path/to/project <<'JS'
import { readFile } from 'node:fs/promises';
import { resolver } from './checks/analyzers/frontend/assets/dependencies.mjs';
import { config } from './checks/analyzers/frontend/assets/config.mjs';
const local = resolver(process.argv[2]);
const { ESLint } = await local.load('eslint');
const dependencies = {
  js: await local.load('@eslint/js'),
  sonar: await local.load('eslint-plugin-sonarjs'),
  prettier: await local.load('eslint-config-prettier'),
};
const eslint = new ESLint({
  overrideConfigFile: true,
  overrideConfig: [...config(dependencies, 'strict'), {
    languageOptions: { globals: { process: 'readonly', console: 'readonly' } },
  }],
});
const results = await eslint.lintFiles(['checks/analyzers/frontend/assets/*.mjs']);
console.log((await eslint.loadFormatter('stylish')).format(results));
const prettier = await local.load('prettier');
let failed = results.some(result => result.errorCount || result.warningCount);
for (const result of results) {
  const options = await prettier.resolveConfig(result.filePath, { editorconfig: true });
  if (!await prettier.check(await readFile(result.filePath, 'utf8'), { ...options, filepath: result.filePath })) {
    console.error('Prettier:', result.filePath);
    failed = true;
  }
}
console.log(`Checked ${results.length} JavaScript modules; ${failed ? 'FAIL' : 'PASS'}`);
process.exitCode = failed ? 1 : 0;
JS
```

TypeScript and Vue checks apply to projects analyzed by Harness; its own shipped runners are JavaScript. Runtime adapter changes still need the relevant CLI and hook scenarios required by AGENTS.md.

## Checks performed

After simplifying initialization, the agent repeated source checks, init/doctor scenarios, regression/retry scenarios, wheel checks and hook measurements using the existing environments and upstream tools. Earlier targeted checks of unchanged analyzer failure handling are also recorded below. No repository self-check script, Node development manifest, lockfile, dependency or hook configuration was added. The six Node assets were checked with the packaged Strict configuration directly; this is a separate agent-run check, not automatic coverage by the default Python-only CLI.

- Ruff checks pass for checks, hooks and src. Black `--check --target-version py312` passes for all 104 Python files, invoked one file at a time because sandbox multiprocessing prevented the multi-file invocation from completing.
- MyPy with `--check-untyped-defs --follow-untyped-imports -p codex_harness` passes (106 analyzed files in the installed environment).
- The installed Harness CLI reports no findings across the Python source tree. AST/tokenize audit finds no Python comments/docstrings, mixed definition categories, unresolved internal imports or import cycles. Shared snapshot/regression layers retain no concrete analyzer imports or parallel regression logic.
- All six packaged Node modules pass the agreed Strict ESLint policy with Node globals, plus Prettier check. Effective full configurations exactly match the approved rule manifests for JS, TS and Vue in both profiles. Fast configurations contain no rule marked requiresTypeChecking by its plugin.
- Actual installed PreToolUse/PostToolUse processes verify equal/decreasing/increasing function metrics, line movement, ordinary occurrence increases, existing debt, successful retry reset, the three-failure patch limit and snapshot redelivery without double counting.
- Real mixed Python/JavaScript/TypeScript/Vue scenarios verify Sonar identical-function line normalization, ignored eslint-disable directives, forbidden TypeScript suppression, syntax errors, syntax recovery and explicit policy-change rejection.
- Real request/Stop scenarios retain the first baseline, detect shell changes through errors in unchanged TS consumers and Vue templates, stop unchanged failed input, deny a fourth failing continuation and accept the final correction after the continuation limit. Separate tsc-only checks verify cross-file errors and byte-preservation of the original tsconfig.
- Missing packages, missing Node, analyzer timeout, malformed findings and invalid compiler configuration produce failures. Infrastructure failures remain distinct from source findings. TypeScript EOF diagnostics with column zero are normalized to a valid location.
- Interactive init was exercised in a terminal with Questionary 2.1.1 and Rich 14.3.4. Non-interactive init and byte-stable repeated initialization were exercised on Vue/TypeScript and Nuxt fixtures. No project dependency was fetched by a hook.
- Python-only doctor and its isolated legacy hook smoke pass with Node absent from PATH. Frontend doctor passes local package/configuration probes when Node is available and reports missing Node when absent. Doctor returns UNKNOWN/exit 2 for unconfirmed Codex trust; this is not claimed as live-session activation.
- A wheel was built from a separate clean source copy excluding build/egg-info artifacts, then installed with dependencies into a fresh environment. All 103 discovered submodules import; six Node assets and all five console entry points are present. Installed-wheel tsc, regression, doctor and hook smoke scenarios pass.

No tests directory, test dependencies or permanent ad-hoc audit scripts were added, in accordance with AGENTS.md. Temporary scenarios and fixtures were executed outside the repository. This is targeted runtime verification, not an exhaustive cross-platform test suite.

## Hook performance

The recorded measurements from the initialization simplification are in [hook-benchmark.json](quality/hook-benchmark.json); they precede the follow-up project-stage and snapshot-validation fixes. Each run launches the installed hook executable with real event JSON and an isolated user state directory; it includes interpreter startup, policy verification, analyzer execution, persistence and response serialization. Each fixture has three sequential request/Pre/Post/Stop cycles. One source file changes between Pre and Post. No analyzer daemon or additional cache is used; ordinary OS filesystem caching is not controlled.

The small fixture contains 20 TypeScript and 10 Vue files; the medium fixture contains 200 TypeScript and 100 Vue files. The Nuxt fixture is a minimal prepared application with one component and generated references; its project passes include explicitly authorized `nuxt prepare`. The fixtures share an already-installed local package tree. Timings are local observations, not performance guarantees or a comparison of equally sized Nuxt/Vue projects.

Median seconds, with observed minimum–maximum in parentheses (three runs per fixture):

| Fixture | UserPromptSubmit | PreToolUse | PostToolUse | Stop |
| --- | ---: | ---: | ---: | ---: |
| small | 7.916 (7.763–8.551) | 3.191 (3.181–3.476) | 3.394 (3.272–3.478) | 8.180 (7.756–8.248) |
| medium | 14.397 (13.807–15.040) | 3.264 (3.239–3.520) | 3.454 (3.225–3.529) | 13.647 (13.625–14.362) |
| nuxt-project | 16.660 (16.453–18.128) | 2.879 (2.820–3.112) | 2.924 (2.813–3.003) | 17.341 (16.991–17.598) |

All 36 hook invocations in this series completed successfully. Fixtures ran sequentially without concurrent verification workloads. Previous medians and ranges are retained in the raw report. Small/medium medians decreased; Nuxt file-hook and Stop medians increased by about 8–11%, remaining within the previous observed ranges. The initialization refactor does not change the hook execution path. These uncontrolled local samples do not establish a speedup or a sustained slowdown.

The split keeps type checking out of each patch operation. Complete project checking remains noticeably more expensive and runs at the request boundary and Stop. Hook execution remains synchronous. Increase configured timeouts for larger real projects rather than silently skipping analyzers.

A sandbox-specific nested-pipe issue initially caused vue-tsc to return a failure code without diagnostics. A comparison outside the sandbox confirmed normal compiler output. Compiler output now uses an ephemeral file removed after execution, and the negative cross-file/template scenarios passed inside the sandbox. This does not introduce a cache or service.

## Structural review

ProjectSetup now handles settings, preview and atomic configuration writes with injected policy, hook registration and stack detection components. CLI orchestration owns confirmation, optional installation, verification and final approval. Frontend-specific setup functions live with the adapter and share the same probe with doctor; pure argument transformations remain separate. HookRuntime also shares event composition, PostToolUse reuses the already validated baseline file set, and installation reads package.json once. No new class, service layer or analyzer contract was added.

The agent reviewed these responsibilities separately from numeric lint thresholds. Preview and declined interactive confirmation left project/user-state files unchanged. Repeated init preserved custom settings and unrelated hooks. Python-only init and doctor passed without Node. Missing dependencies and an invalid native ESLint configuration did not create an approval; doctor did not generate missing Nuxt types, while explicitly authorized init did. These are observed scenarios, not a proof of every possible setup combination.

## Corrected findings

| Area | Correction and observed behavior |
| --- | --- |
| Python project checks | Internal stage options are changed only for tools that declare them. Request baseline and Stop pass with Ruff, Flake8, Pylint, Black and MyPy enabled together, without Node. |
| Hook coverage | Init/doctor require apply_patch coverage and unrestricted request events, recognize disabled handlers correctly and inspect effective platform commands. Invalid matchers fail before writes. |
| TypeScript references | Temporary declaration builds avoid TS6310; typed ESLint resolves source imports. Valid composite projects pass, changed exports fail in consumers, and no declarations/build-info are written into the project. |
| Process cleanup | POSIX timeouts terminate the Node process group, including a real delayed child. Windows has taskkill /T and a parent-kill fallback but remains unverified. |
| File analysis | Relative CLI paths and CommonJS work. Symbol parsing uses effective ESLint options only when upstream metrics exist. Custom rules cannot re-enable typed checks in file hooks; literal filename metacharacters are escaped. |
| Project coverage | Stop rechecks corrected consumers excluded from file linting. Doctor detects invalid native ESLint configuration and missing tsconfig references without preparing Nuxt. Authorized init can prepare missing Nuxt types. |
| State validation | Invalid schema versions, continuation counts, fingerprints, findings and non-metric limit names are rejected. Legacy source snapshots remain readable; versioned snapshots require a supported version and a diagnostic list. A corrupted snapshot fails closed, is consumed and leaves retries unchanged. RequestGate receives the canonical regression policy through its constructor. |

## Boundaries and remaining limits

- Approval is a workflow guard, not a sandbox. Installed analyzer code, executable project configurations and generated dependency/type artifacts remain trusted. Additional imported policy files must be listed in policy_files. A process with access to the user's external approval/state directories can modify them.
- Reference checking was verified with source imports and Nuxt's generated graph. Package entry points that require prebuilt workspace artifacts still require those artifacts; Harness does not build arbitrary package scripts or rewrite package exports.
- One explicit root remains the supported scope. External project references and symlinked source trees are rejected. GUI, PWA, Yarn PnP, Stylelint and additional architecture analyzers remain deferred.

## Debian packaging

The packaging targets Debian unstable and follows Debian Policy 4.7.4 and the Debian Python Policy. The binary package is architecture-independent; its external analyzers may contain native code. All five commands install in `/usr/bin`, modules and runtime assets in `/usr/lib/python3/dist-packages`, and the existing rule manifests and references under `/usr/share/doc/codex-harness`. A single man page covers the commands through standard manual-page links.

The maintainer is Roman Tatarinov <r.tatarinov@hotmail.com>. `unstable` in the Debian changelog identifies the intended distribution; it does not mean an upload has occurred. The current 0.2.0 source archive is a local snapshot, not an already published upstream release. No ITP number, Debian team affiliation or sponsorship is claimed.

### Dependency audit

Signed unstable apt indexes checked on 2026-12-10 provide the following versions. Debian revision suffixes are shown where relevant; these are observations, not additional upstream pins.

| Role | Debian package | Sid version | Handling |
| --- | --- | --- | --- |
| Runtime | Python | 3.14.8 default, 3.14.11 interpreter | Harness requires Python 3.12+ |
| Runtime | black | 26.10.1-1+b1 | Matches `>=26,<27` |
| Runtime | python3-flake8 | 7.3.0-3 | Matches `>=7.3,<8` |
| Runtime | python3-flake8-functions | Not in the archive | Separate local `0.1.0-1` package required |
| Runtime | python3-mypy | 2.4.1-1 | Matches `>=2,<3` |
| Runtime | pylint | 4.0.9-1 | Matches `>=4,<5` |
| Runtime | ruff | 0.16.10+ds-3 | Matches `>=0.16,<0.17`; executable without a Python module |
| Optional wizard | python3-questionary | 2.1.1-2 | Recommends, matching `>=2,<3` |
| Optional wizard | python3-rich | 15.0.0-2 | Recommends; installer exercised with Rich 14 and 15 |
| Build | python3-setuptools | 84.2.0-1 | Matches `>=77` |
| Build | debhelper / dh-python | 14.5 / 7.20261030 | Compatibility level 13; pybuild with pybuild-plugin-pyproject |

All six Python analyzers/plugins remain runtime dependencies because they are required by the existing upstream package metadata, even when individual adapters are disabled. The installer extra is translated into Recommends. The Python core itself uses the standard library. `py3dist-overrides` retains upstream analyzer version ranges; `dh_python3` generates the dependency fields and enforces the minimum interpreter version. No pip installation is used in the Debian build or tests.

The separate `python-flake8-functions` source package uses upstream tag `v0.1.0` (`bb48194c350b3a474f487e6a56d8ddcba98fd0d9`) under the MIT license. Its binary package is `python3-flake8-functions`. The tag archive includes upstream tests missing from the PyPI source distribution. Its test dependencies are Debian's pytest and pytest-mock; coverage and upstream lint-only plugins are not needed to execute those tests. Harness adds no Python test framework; its Debian tests exercise installed CLI and hook behavior.

Node is only a Suggests and is not required by Python-only operation or Python package builds. Frontend integrations retain project-local dependencies: Sid's ESLint 6.4 cannot run the agreed flat profiles, and packages for Prettier, typescript-eslint, the Vue/SonarJS ESLint plugins and vue-tsc were not found in the archive. They are neither bundled nor made build dependencies. Debian-only validation therefore covers Python operation and frontend resource delivery; full frontend analyzer scenarios remain the separate verification recorded above.

Official references: [Debian Policy](https://www.debian.org/doc/debian-policy/), [Python Policy](https://www.debian.org/doc/packaging-manuals/python-policy/), [dh_python3 dependency mapping](https://manpages.debian.org/unstable/dh-python/dh_python3.1.en.html), [Sid packages](https://packages.debian.org/unstable/).

### Build and installed-package checks

Prepare standard sbuild/mmdebstrap tooling and a clean unstable rootfs. Build the separate plugin first, then supply its `.deb` to sbuild with `--extra-package`. Build source and binary packages through `dpkg-buildpackage` under sbuild with `--source --arch-all --no-arch-any --no-enable-network`. Network access is needed to prepare the rootfs and obtain Debian dependencies, but not during package compilation or build tests. No host apt source is switched to Sid.

Autopkgtest installs the local binaries into a separate unstable testbed. Its commands create a network namespace, then drop privileges to `AUTOPKGTEST_NORMAL_USER`; `needs-root` is only for network isolation. Harness checks explicit/idempotent init, preservation of unrelated hooks, system command paths, doctor, allowed existing debt, increasing CFQ001 and a subsequent correction. Python scenarios omit Node from the command environment. The plugin checks upstream tests and the installed Flake8 entry point. Codex trust UNKNOWN remains expected and is not treated as confirmed client activation.

With dependencies prepared in the isolated environment, verify installation using:

```sh
apt install ./python3-flake8-functions_0.1.0-1_all.deb ./codex-harness_0.2.0-1_all.deb
codex-harness init --cwd /path/to/test-project --non-interactive --yes
codex-harness doctor --cwd /path/to/test-project --json
```

Compare user/project files before and after package installation, then after explicit init, removal, reinstallation and purge. Installation must not create hook configuration; removal and purge must preserve user configuration, approvals and project files. Use separate remove and purge cycles: after removal without residual system configuration, apt may no longer know an unpublished local package by name.

Rebuild unchanged sources in independent sbuild environments and compare the resulting `.deb` checksums. Retain `.dsc`, original and Debian source archives, `.changes`, `.buildinfo`, sbuild logs and autopkgtest results alongside the binaries. Check source and binary packages with Sid's Lintian. Keep PyPI wheel/sdist checks separate, including venv entry-point selection and Python-module Ruff execution.

### Archive readiness

The name `codex-harness` was not found in Debian or Ubuntu package searches, Debian NEW or the ITP list during this audit; this does not reserve the name. `flake8-functions` must enter Debian before Harness can be installed using official archive dependencies alone. A local successful build with its additional `.deb` does not remove that blocker.

Lintian's initial-upload-without-ITP warning is intentional while filing an ITP is out of scope. Compatibility level 13 is retained for existing Debian/Ubuntu tooling; explicit Priority and Rules-Requires-Root fields document package intent despite pedantic redundancy hints. The man page remains in Debian packaging, and no optional upstream-metadata file or blanket Lintian override is added. Reassess these informational hints during sponsor review.

Before submission, finalize an identifiable public upstream source release and the companion dependency, then arrange the normal ITP/sponsorship process. No package upload, PPA, CI workflow or repository publication is performed by this work. Ubuntu inclusion and compatibility with older Ubuntu releases are separate archive decisions, not consequences of a successful Sid build.
