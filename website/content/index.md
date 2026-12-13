---
title: Codex Harness — Code Quality Hooks for OpenAI Codex CLI
description: Catch new lint violations and complexity regressions in AI-generated Python, JavaScript, TypeScript, Vue and Nuxt code with deterministic Codex hooks.
---

::u-page-hero{class="dark:bg-gradient-to-b from-neutral-900 to-neutral-950"}
---
orientation: horizontal
---
#top
:hero-background

#title
Codex [Harness]{.text-primary}

#description
Deterministic code quality guardrails for OpenAI Codex CLI. Catch new violations and rising complexity in AI-generated code while keeping existing technical debt out of the way.

#links
  :::u-button
  ---
  to: /getting-started/
  size: xl
  trailing-icon: i-lucide-arrow-right
  ---
  Get Started
  :::

  :::u-button
  ---
  icon: i-simple-icons-github
  color: neutral
  variant: outline
  size: xl
  to: https://github.com/r-tatarinov/codex-harness
  target: _blank
  ---
  GitHub
  :::

#default
  :::prose-pre
  ---
  code: |
    python -m pip install \
      "codex-harness[init,pwa]"

    codex-harness init --global --pwa

    codex-harness doctor
  filename: install.sh
  icon: i-lucide-terminal
  ---

  ```sh
  python -m pip install \
    "codex-harness[init,pwa]"

  codex-harness init --global --pwa

  codex-harness doctor
  ```
  :::
::

::u-page-section{class="dark:bg-neutral-950"}
#title
What counts as a regression?

#description
Ruff reports C901 for price() at complexity 12 with a limit of 10. Reducing it to 11 passes. Raising it to 13 fails. A new F401 in another file fails even if price() improves.

#features
  :::u-page-feature
  ---
  as: li
  icon: i-lucide-shield-check
  ---
  #title
  Deterministic checks

  #description
  The same policy compares analyzer results before and after each change. No second LLM decides whether it passes.
  :::

  :::u-page-feature
  ---
  as: li
  icon: i-lucide-git-compare
  ---
  #title
  A baseline for each request

  #description
  Capture existing findings once. The final project check compares against that same baseline through every correction.
  :::

  :::u-page-feature
  ---
  as: li
  icon: i-lucide-code-xml
  ---
  #title
  Keep working with existing debt

  #description
  A function can stay over its limit while you improve it. New violations elsewhere still count.
  :::

  :::u-page-feature
  ---
  as: li
  icon: i-lucide-workflow
  ---
  #title
  Codex lifecycle hooks

  #description
  UserPromptSubmit → PreToolUse → PostToolUse → Stop. Check each patch and catch effects on unchanged consumers at the end.
  :::

  :::u-page-feature
  ---
  as: li
  icon: i-lucide-message-square-code
  ---
  #title
  Feedback for the agent

  #description
  Codex receives diagnostics and can correct the change within the retry limit. PostToolUse leaves the edit in place.
  :::

  :::u-page-feature
  ---
  as: li
  icon: i-lucide-sliders-horizontal
  ---
  #title
  Configurable profiles

  #description
  Choose Strict, Recommended or Custom for frontend checks. Set Python rules separately and override shared limits per project.
  :::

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
Review the checks before you apply them

#description
Run codex-harness ui to switch between global defaults and project settings. Closing the dashboard leaves the hooks running.

#default
:dashboard-shot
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
