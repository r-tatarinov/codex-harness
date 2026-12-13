---
title: "Configuration and profiles"
description: "Choose shared defaults, project overrides and a frontend profile without replacing existing tool configurations."
position: 3
icon: i-lucide-sliders-horizontal
---

# Configuration and profiles

## Start with the narrowest scope

Run `codex-harness init` in one trusted project. Use `init --global` when you want a common policy for trusted projects. Global setup leaves project files alone. Existing standalone projects keep their settings until you review their migration.

| File | Purpose |
| --- | --- |
| `~/.codex/harness/config/global.toml` | Shared analyzer pool and defaults |
| `.codex/harness.toml` | Standalone policy or project overrides |
| `.codex/hooks.json` | Local hook registrations where needed |
| `~/.codex/harness/config/quality.toml` | Python rules, tool options and limits |

## Choose a frontend profile

**Strict** is the default for new projects. It checks complexity, typed ESLint rules and strict compiler settings. **Recommended** follows upstream presets and keeps the project's typing flags. **Custom** starts from Strict and accepts explicit rule overrides. All three compare against a baseline.

## Tighten a limit in one project

In an inherited Python project, change C901 from 10 to 8 in **Rules**. The project override belongs in `.codex/harness.toml`. Keep the rest of the generated file.

```toml
[python.tools.ruff.limits]
C901 = 8
```

Other projects still inherit 10. Review the diff before applying. If you edit policy files by hand, inspect the digest and approve only the value you reviewed.

```sh
codex-harness policy
codex-harness policy --approve DISPLAYED_DIGEST
```

Start a new request. An active request keeps its original policy identity. Approval covers configuration and dependency manifests. Include additional imported configuration in `policy_files`. See [CLI options](cli.md) and [analyzer limits](analyzers.md).
