---
title: "Dashboard and local PWA"
description: "Configure hooks in the browser, switch projects and reopen the dashboard after an offline session."
position: 6
icon: i-lucide-monitor
---

# Dashboard and local PWA

## Open the installer

Choose Linux `.run`, Windows `.exe` or macOS `.dmg` in [Releases](https://github.com/r-tatarinov/codex-harness/releases). Review the Python 3.12+ environment, port and optional shared tools. Shared tools use existing Node.js and npm without changing project dependencies. Open the address shown after setup or your existing PWA icon and choose **Global → Installation**.

For a manual installation from PyPI, run

```sh
python -m pip install "codex-harness[pwa]"
codex-harness init --global --pwa
```

Without Node.js, first global setup suggests Python tools only. Existing selections are preserved. For frontend checks, open **Dependencies**, review the shared directory, package versions and SonarJS terms, then authorize installation if needed. Harness uses your npm and verifies the selected tools before saving. A failed check leaves the proposed policy unapproved.

Review the diff, confirm the global settings, restart Codex and check `/hooks`. In a project, installing local packages and preparing Nuxt types require separate permission. Review the new plan after project dependency changes.

## Manage a workspace

```sh
codex-harness ui
codex-harness ui --cwd /path/to/project
```

Use the top-right menu to switch between **Global**, recent directories and trusted Codex projects. Switching keeps your section open. Each server has one active workspace, so reload other tabs.

![Workspace menu with a project rule override](https://raw.githubusercontent.com/r-tatarinov/codex-harness/master/assets/screenshots/workspaces-en-light.png)

Inspect **Analyzers**, **Profiles**, **Rules** and **Hooks**. Use **Diagnostics** for doctor or a current file check. **Use global settings** previews removal of project overrides. Closing the dashboard leaves the hooks active.

If a hook reports `CHECK_UNAVAILABLE`, select the project in **Diagnostics** and run `doctor`. Work can continue with incomplete coverage. After fixing the tool, start a new request to capture a complete baseline.

When hook updates are available, choose **Review changes** to preview missing registrations and timeout increases. If the dashboard reports a conflict, open **Hooks** to check the affected command and its configuration file. [Setup rules](cli.md#initialize) explain which registrations need manual review.

## Reconnect

Install the PWA through **Settings** or your browser. Keep the original port (default `http://127.0.0.1:8765`). If several origins are detected, choose the port used by your existing icon. Desktop setup starts the listener immediately and registers it for login unless previously disabled. It starts the backend on demand without a second shortcut or background analysis.

**Turn off panel** stops the backend for all panel windows after confirmation. Active operations must finish first. Open the PWA again to restart it. Closing a window only closes the interface; hooks keep working. **Start from the existing PWA icon** in Settings controls the listener and its OS login entry. CLI: `ui --enable-autostart`, `ui --disable-autostart`, and `ui --stop`. With activation disabled, start `codex-harness ui` manually. The optional `ui --install-app` system launcher is independent of the browser PWA.

Local sign-in is restored automatically only when the OS verifies that the browser's loopback connection belongs to the same user. Host, Origin and request checks still apply. If ownership cannot be verified (for example through a proxy), use the private one-use link printed by `codex-harness ui --no-browser`. Keep it private. Session cookies last 30 days and renew on use. The documentation site cannot access your project.

The cached shell reconnects when the backend returns. A pip upgrade alone cannot start a missing listener. Run `codex-harness ui` once after a manual upgrade or use the [desktop installer](cli.md#upgrade).
