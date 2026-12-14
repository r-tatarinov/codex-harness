---
title: "Dashboard and local PWA"
description: "Configure hooks in the browser, switch projects and reopen the dashboard after an offline session."
position: 6
icon: i-lucide-monitor
---

# Dashboard and local PWA

## Open the installer

```sh
python -m pip install "codex-harness[pwa]"
codex-harness init --global --pwa
```

Review selected analyzers and the configuration diff. Only authorize dependency installation or Nuxt type preparation in trusted projects. Review the new plan after installing dependencies. Restart Codex and check `/hooks`.

## Manage a workspace

```sh
codex-harness ui
codex-harness ui --cwd /path/to/project
```

Use the top-right menu to switch between **Global**, recent directories and trusted Codex projects. Switching keeps your section open. Each server has one active workspace, so reload other tabs.

![Workspace menu with a project rule override](https://raw.githubusercontent.com/r-tatarinov/codex-harness/master/assets/screenshots/workspaces-en-light.png)

Inspect **Analyzers**, **Profiles**, **Rules** and **Hooks**. Use **Diagnostics** for doctor or a current file check. **Use global settings** previews removal of project overrides. Closing the dashboard leaves the hooks active.

When hook updates are available, choose **Review changes** to preview missing registrations and timeout increases. If the dashboard reports a conflict, open **Hooks** to check the affected command and its configuration file. [Setup rules](cli.md#initialize) explain which registrations need manual review.

## Reconnect

### System icon

Choose **Settings → Create Harness launcher**, or run `codex-harness ui --install-app`. Linux creates a desktop entry, Windows a Start menu shortcut, and macOS an application in `~/Applications`. The Harness icon starts the backend when needed and reuses an existing server on the same port. No OS login autostart is installed.

**Turn off panel** asks for confirmation, warns about unsaved edits and stops the backend for all panel windows. Active operations must finish first. Open the Harness icon to start it again. Closing a window only closes the interface. Neither action disables Codex hooks.

The CLI equivalents are `codex-harness ui --background` and `codex-harness ui --stop`. Use `ui --uninstall-app` to remove only the system launcher.

### Browser PWA

Use **Settings** or the browser's installation menu to install the PWA where supported. The cached shell can reopen offline. Start `codex-harness ui` on the same origin (default `http://127.0.0.1:8765`) to edit settings or run checks. Use `--no-browser` for a private one-use link or `--port` to choose another port. Keep the link private. The documentation site cannot access your project.

After opening the private link once, the same browser profile remembers its sign-in for 30 days. Opening the dashboard renews that period. Closing the browser, launching the installed PWA or restarting the backend on the same port preserves the sign-in. A new profile, cleared cookies or an expired sign-in requires a fresh private link. The PWA cannot start the backend itself. If it is stopped, start it and the app reconnects automatically.

Open the Harness system icon to obtain a fresh sign-in link. For updates, follow the [upgrade instructions](cli.md#upgrade). `codex-harness --version` shows the installed package version.
