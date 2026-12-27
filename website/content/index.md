---
title: Codex Harness — Code review and quality checks for Codex CLI
description: Catch new warnings in Codex edits. Review diffs, send feedback and track token usage in a local workspace for Python, JavaScript, TypeScript, Vue and Nuxt.
---

::u-page-hero
---
orientation: horizontal
---
#top
:hero-background

#title
Review Codex edits

#description
Codex Harness checks each edit and asks Codex to fix only new issues. [Model orchestration](/dashboard/#model-orchestration) lets you assign planning, coding and review to different models.

#body
  ```sh [venv (Python 3.12+)]
  pip install "codex-harness[pwa]"
  codex-harness init --global --pwa
  ```

#links
  :::u-button
  ---
  to: https://github.com/r-tatarinov/codex-harness/releases/latest
  icon: i-lucide-download
  size: lg
  ---
  Download installer
  :::

  :::u-button
  ---
  to: /getting-started/
  color: neutral
  variant: outline
  size: lg
  ---
  Quick start
  :::

#default
:quality-demo
::

::u-page-section{class="border-y border-default bg-muted/40"}
---
ui:
  container: py-10 sm:py-12 lg:py-16 gap-8 sm:gap-10
---
#title
Agent Workspace

#features
  :::u-page-feature
  ---
  as: li
  icon: i-lucide-shield-check
  ---
  #title
  Quality checks

  #description
  Catch new warnings and rising complexity. Hooks keep checking code when you close the workspace.
  :::

  :::u-page-feature
  ---
  as: li
  icon: i-lucide-network
  to: /dashboard/#model-orchestration
  ---
  #title
  Model orchestration

  #description
  The Medium profile uses Sol 6.1 to write code and Astra 6.3 to plan and review it.
  :::

  :::u-page-feature
  ---
  as: li
  icon: i-lucide-git-compare
  ---
  #title
  Chat and code review

  #description
  Resume CLI or IDE chats. Compare changes side by side and send line comments or findings to Codex.
  :::

  :::u-page-feature
  ---
  as: li
  icon: i-lucide-sliders-horizontal
  ---
  #title
  Rules and memory

  #description
  Set shared rules, adjust them per project and save decisions for future chats.
  :::

  :::u-page-feature
  ---
  as: li
  icon: i-lucide-chart-no-axes-combined
  ---
  #title
  Usage analytics

  #description
  Compare token usage by role, model, project or session. See remaining limits in chat.
  :::

  :::u-page-feature
  ---
  as: li
  icon: i-lucide-activity
  ---
  #title
  Resource monitor

  #description
  Inspect CPU, memory and disk usage. Review old logs and cache files before cleanup.
  :::

#links
  :::u-button
  ---
  color: neutral
  variant: subtle
  size: lg
  to: /dashboard/
  trailingIcon: i-lucide-arrow-right
  ---
  Workspace guide
  :::
::

::u-page-section{class="dark:bg-neutral-950"}
#title
One policy across your stack

#features
  :::u-page-feature
  ---
  as: li
  icon: i-lucide-file-code
  ---
  #title
  Python

  #description
  Ruff and Flake8 run by default. Add MyPy, Pylint or Black as needed. Python checks work without Node.js.
  :::

  :::u-page-feature
  ---
  as: li
  icon: i-lucide-braces
  ---
  #title
  JavaScript

  #description
  ESLint and SonarJS check code and complexity. Prettier checks formatting without rewriting files.
  :::

  :::u-page-feature
  ---
  as: li
  icon: i-lucide-file-type
  ---
  #title
  TypeScript

  #description
  Use typescript-eslint and tsc for project checks. Keep type checking out of the fast patch loop.
  :::

  :::u-page-feature
  ---
  as: li
  icon: i-lucide-panels-top-left
  ---
  #title
  Vue 3

  #description
  Check single-file components with eslint-plugin-vue and catch template type errors with vue-tsc.
  :::

  :::u-page-feature
  ---
  as: li
  icon: i-lucide-layers
  ---
  #title
  Nuxt

  #description
  Reuse generated Nuxt types. Authorize local type preparation explicitly when the project needs it.
  :::

  :::u-page-feature
  ---
  as: li
  icon: i-lucide-monitor
  ---
  #title
  Local dashboard

  #description
  Preview settings, review hooks and run diagnostics in the browser. The CLI and PWA share a single policy.
  :::

#links
  :::u-button
  ---
  color: neutral
  variant: subtle
  size: lg
  to: /analyzers/
  trailingIcon: i-lucide-arrow-right
  ---
  Supported analyzers
  :::
::

::u-page-section{class="dark:bg-neutral-950"}
#title
What counts as a regression?

#description
Ruff measures a function’s complexity at 12 against a limit of 10. Lowering it to 11 passes. Raising it to 13 fails. A new unused import still counts as a regression, even if the function improves.

#links
  :::u-button
  ---
  color: neutral
  variant: subtle
  size: lg
  to: /hooks/
  trailingIcon: i-lucide-arrow-right
  ---
  How the hooks work
  :::
::

::u-page-section{class="dark:bg-gradient-to-b from-neutral-950 to-neutral-900"}
  :::u-page-c-t-a
  ---
  links:
    - label: Documentation
      to: '/getting-started/'
      trailingIcon: i-lucide-arrow-right
    - label: FAQ and troubleshooting
      to: '/faq/'
      variant: subtle
      icon: i-lucide-book-open
  title: Do I need to fix all existing warnings?
  description: No. Start with the current project as your baseline. Preview the changes, confirm the hooks in Codex and make your first edit.
  class: dark:bg-neutral-950
  ---
  :stars-bg
  :::
::
