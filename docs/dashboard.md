---
title: "Agent Workspace and local PWA"
description: "Chat with Codex, review changes and hooks, compare token usage and check subscription limits in the local PWA."
position: 6
icon: i-lucide-monitor
---

# Agent Workspace and local PWA

## Open the installer

Choose Linux `.run`, Windows `.exe` or macOS `.dmg` in [Releases](https://github.com/r-tatarinov/codex-harness/releases). Review the Python 3.12+ environment, port and optional shared tools. Shared tools use existing Node.js and npm without changing project dependencies. Open the address shown after setup or your existing PWA icon and choose **Global → Settings**.

For Codex inside WSL and a Windows browser, choose **WSL** in the Windows installer. It updates the Linux environment and registers activation at Windows login for the selected distribution. Keep the existing PWA port. Activation loads the Bash user environment; Bash and Windows interoperability are required. A pip or uv upgrade alone cannot register Windows startup.

For a manual installation from PyPI, run

```sh
python -m pip install "codex-harness[pwa]"
codex-harness init --global --pwa
```

Without Node.js, first global setup suggests Python tools only. Existing selections are preserved. For frontend checks, open **Dependencies**, review the shared directory, package versions and SonarJS terms, then authorize installation if needed. Package installation uses your npm and leaves policy approval pending.

Open **Settings** and switch tabs to edit one draft. **Languages** controls checks for detected technologies. In a workspace, choose **Default**, **Enable** or **Disable** per language. **Reset languages** restores inheritance. Review the selected tools under **Analyzers**, including Python options in each tool’s details. **Quality gates** controls timeouts, retries and exclusions. **Environment** shows runtime details. Use **Preview** to inspect the diff. **Save** applies ordinary settings directly. Changes requiring checks or hook registration are stored as a local draft. Review the diff and use **Check and apply** to activate them. The current policy remains in effect until then. Run **Diagnostics** separately. After hook changes, restart Codex and check `/hooks`. In a project, installing local packages and preparing Nuxt types require separate permission. Review the new plan after project dependency changes.

## Manage a workspace

```sh
codex-harness ui
codex-harness ui --cwd /path/to/project
```

Use the top-right menu to switch between **Global**, recent directories and trusted Codex projects. Switching keeps your section open. Each server has one active workspace, so reload other tabs.

![Workspace menu with a project rule override](https://raw.githubusercontent.com/r-tatarinov/codex-harness/master/assets/screenshots/workspaces-en-light.png?v=2)

Inspect **Analyzers**, **Profiles**, **Rules** and **Hooks**. Use **Diagnostics** for doctor or a current file check. **Use global settings** previews removal of project overrides. Closing the dashboard leaves the hooks active.

If a hook reports `CHECK_UNAVAILABLE`, select the project in **Diagnostics** and run `doctor`. Work can continue with incomplete coverage. After fixing the tool, start a new request to capture a complete baseline.

When hook updates are available, choose **Review changes** to preview missing registrations and timeout increases. If the dashboard reports a conflict, open **Hooks** to check the affected command and its configuration file. [Setup rules](cli.md#initialize) explain which registrations need manual review.

## Work with Codex

Sign in to Codex and open **Chat**. Harness starts a local App Server using `codex` on `PATH` or the executable bundled with Codex Desktop, including the ChatGPT desktop app. Check **Settings → Environment** for the selected path. If your app does not include a compatible executable, install Codex CLI. The rest of the dashboard works without it.

Codex manages the account, models, sandbox, tools and hooks. Model requests need a provider connection. Experimental goals, memory and thread operations depend on the Codex version and your account.

In **Global**, expand a workspace or start a general chat in its own empty directory under `~/.codex/harness/chats/`. General chats use a restricted workspace sandbox. Selecting a project narrows history to that workspace. Search, rename, archive, restore or confirm permanent deletion in the chat menu. Codex owns the history. Deleting a conversation does not remove its working directory.

Click **Add project** below **New chat**. Use **Choose folder** to pick the root in the system dialog or enter a path such as `~/projects/demo-site`. Check the path and click **Add and open chat**. In **Global**, this opens a new chat in the project group alongside its CLI and IDE threads. From a project, it switches workspaces. The top-right menu also offers **Add project** and keeps your current section open. Harness remembers the directory without changing project files or Codex trust.

The dialog runs on the computer running Harness. On Linux it uses Zenity or KDialog. If there is no graphical desktop or picker, enter the path manually. Use a directory you own, without symbolic links. Home, system roots and Codex data are excluded. If Harness cannot verify the local browser user, run `codex-harness ui --cwd PATH` on the host.

Choose a model and reasoning effort. Attach up to eight text files or images (640 KiB total), use Plan for planning or set a Goal and token budget when supported. Review command and tool requests before approving. Switching chats leaves the task running. When you return, the panel restores the text already received and continues showing the live reply. Stop interrupts the selected turn. Chats can run concurrently, including in the same workspace. A warning identifies another running chat in that workspace; changes in the shared working tree may overlap.

Chat opens at the latest messages and loads earlier history as you scroll up. The browser keeps a bounded window instead of the whole conversation. Commands and large messages have paginated output. **New messages** returns to the live reply. Restoring a minimized window follows the reply if you were at the bottom, or keeps your place in history.

Your message appears immediately with its delivery status. **Open in app window** opens the selected chat in a separate Chrome, Chromium or Edge window without browser tabs. Other chats keep running.

New chats inherit the model, reasoning effort and speed from Codex, including workspace overrides. Existing chats restore their session settings. Changes beside the message field apply only to the current chat. If a saved model is no longer available, select another one. The chat shows when Codex reroutes a request to a different model.

Open ⚡ beside the model or use `/model` to choose **Standard** or **Fast** starting with your next message. Choose **Use Codex setting** to restore the configured speed. Fast is available on supported models and can use more of your plan’s allowance or credits.

**Codex permissions** offers **Read only**, **Default** and **Full access**, with **Inherit** for shared settings. Full access also approves all enabled MCP tools, including external writes. Global and workspace changes apply to CLI and IDE too; chat changes apply on the next turn. Preview changes before applying. Finish active workspace tasks before changing the project configuration. General chats keep their filesystem restrictions.

For a new chat, choose and save its access mode before sending the first message. This does not change workspace settings or create an empty session.

**MCP** in Settings manages stdio and HTTP servers: add, edit, enable, delete, inspect tools or sign in with OAuth. Stored secrets stay hidden and are preserved unless explicitly replaced. Saving configuration does not start commands; **Connect / reload** refreshes connections separately. The chat sidebar offers chat, workspace and global scopes. Chat overrides apply on the next turn and leave shared settings unchanged. For a new chat, choose MCP settings before sending its first message; Codex cannot reload an already-created session until it has persisted history. Plugin and connected-app tools use their native policy namespaces. Allowing a tool without approval covers every operation exposed by that tool, including writes.

In the message box, type `$` to find enabled skills and connected apps, or `@` to find files and folders in this chat’s directory. A file mention inserts a relative path. Use the paperclip to attach contents. Type `/` at the start of a message to search commands. Use ↑ and ↓ to highlight a result, Enter or Tab to choose it and Esc to dismiss. Shift+Enter inserts a line break.

- `/model`, `/plan`, `/permissions`, `/skills` and `/mcp` control the current chat. `/help` lists all commands.
- Confirm `/compact` to summarize context or `/fork` to branch into a new conversation. A general chat gets a separate working directory. With `/review`, choose uncommitted changes or enter review instructions before starting.
- Outside the menu, ↑ and ↓ recall your messages from this chat. Moving past the newest message restores your draft. Ctrl+R or the history button searches earlier messages. Load more to search further back. Attachments are not sent again.

Open **Skills** in the chat sidebar to see global, project, built-in and managed skills discovered by Codex. Search the catalog, inspect descriptions and dependencies, or add an enabled skill to your next message. Availability switches use Codex settings and also affect CLI and IDE sessions; they do not install or remove skill files. The same catalog is available in **Settings → Skills**. **Codex permissions** in the sidebar switches between chat, project and shared settings without leaving the conversation.

Unsent text, attachments and question choices survive chat and workspace switches in the same tab. Reloading clears unsent drafts. Questions and options appear above the composer. **Send answers** replies during a turn; **Reply and continue** starts a new turn if Codex has finished. Command approvals remain separate decisions.

You can send another message while Codex is working. It steers the active turn; **Stop task** interrupts it separately. If the turn ends before delivery, the message stays in the composer for you to send again. A completed proposed plan offers **Implement plan** and **Do not implement**. Implementation starts a normal turn; declining leaves the chat in planning mode.

- **Changes** shows recorded patches from the last turn or session in chronological pages. Select a line and add a comment to the next prompt. Source shows the current file. Working tree includes terminal edits, user edits and other sessions without assigning authorship. Git is required for this view. Symbolic links, sensitive paths, binary and large files are restricted.
- **Quality** shows observed hook runs and available baseline or comparison results for the latest turn. Open a finding to inspect the line or add it to the prompt. Missing reports do not mean success. Check trust with `/hooks`.
- **Memory** sends saved workspace notes and explicitly shared global notes in future turns. Save an answer from the chat or edit the notes directly. Use **Use Codex memory in this project** in Settings → Memory or Chat to opt in for every Harness chat in that project. This switch saves immediately, takes effect on the next turn and defaults to off. Native Codex memory may include other workspaces. The CLI may return no summary. Earlier messages retain their original context.
- **Resources** samples visible processes and disk usage. Session and workspace totals cover attributable terminals and opened session files. Shared RSS and CPU are global. Peaks cover observed samples. Scan storage on demand. Only recognized inactive Harness logs and Ruff cache files older than seven days are deletion candidates, with preview, confirmation and a fresh safety check. Temporary files and build outputs are read-only. Where ownership cannot be verified cleanup is unavailable.

Open a process to inspect its parent and observed children or follow a verified session link. Scan storage, select eligible files and review the paths and total before confirming. Open a protected row to see why removal is unavailable. Session history is managed in Chat.

## Model orchestration

Model orchestration was checked with Codex CLI 0.179.0.

Open **Settings → Orchestration** in Global or a workspace. Harness leaves Codex in control until you turn on **Use Harness orchestration** and save. Choose a profile beside the chat input to override it for one chat. **Inherit** follows the workspace, then Global. **Codex defaults** opts out even if a parent profile is enabled.

| Profile | Coordinator            | Plan mode              | Concurrent subagents |
| ------- | ---------------------- | ---------------------- | -------------------- |
| Low     | Sol 6.1 · low          | Sol 6.1 · medium       | 1                    |
| Medium  | Sol 6.1 · high         | Astra 6.3 · high       | 2                    |
| Max     | Astra 6.3 · persistent | Astra 6.3 · persistent | 3                    |

Medium is the initial choice. Low suits quick edits, Medium puts complex reviews on Astra, and Max uses Astra for every role. Max requests high effort for exploration and linting and Persistent for the other ten roles, including the coordinator.

Use **Create a copy** to name a profile, select models and reasoning levels, turn off roles and set a parallel limit from 1 to 8. Each workspace keeps its own draft while you switch tabs. **Save** applies the changes to subsequent turns. **Reset** reloads the saved settings.

A manual model or effort selection stays pinned to the chat. Use **Follow profile** to clear it. A branch created with `/fork` inherits those choices and remembers the original Codex model for when you turn orchestration off.

The coordinator handles simple tasks and may delegate independent work. Codex decides which subagents actually run. Subagents consume tokens and share the working tree. Codex permissions, sandbox and lower concurrency limits still apply. The built-in profiles use only Sol 6.1 and Astra 6.3. If a level or model is unavailable, check the adjustment shown in Settings. If neither model is available, choose a model manually or switch to **Codex defaults**.

Expand the row above the message field to see the last turn's agents, reported models, status and available results. **Usage analytics** groups attributed calls by role within the parent session. The standalone `/review` command takes the review model, while Codex controls its reasoning effort.

In CLI and IDE sessions, the Harness prompt hook can suggest role assignments in active projects. It cannot change the running model or guarantee that Codex will delegate. Profiles stay in `~/.codex/harness/config/` and leave Codex configuration and project instructions untouched.

## Usage analytics

Open **Usage analytics** to see local activity in the current workspace. **Global** includes connected workspaces and general chats. The report reads indexed Codex sessions, including archives. Chats with no confirmed owner are excluded by default. Include them only if you recognize the local history. Chats tied to a different account stay excluded.

Choose dates, day, week or month grouping and an optional comparison with the preceding period of equal length. Select a metric to plot it. Filter by model, reasoning effort, workspace or session, split the chart into series and click a legend item to hide it. Select a breakdown row to list its sessions, then select a session to open Chat.

- Cached input and reasoning output are already included in the token totals. One user turn can involve multiple observed model calls. Attributed subagent calls count towards the parent session. Durations use timed turns only.
- **Account** displays the daily history and summary returned by Codex. These totals may include other devices. Local filters apply only to local activity.
- **Limits & credits** uses the last available account snapshot per interval. Gaps indicate missing observations. A balance change alone cannot identify a purchase or charge. Harness does not estimate subscription costs from API prices.

## Subscription & billing

In **Global**, check the plan, remaining usage, reset countdowns and available credits. Chat shows the main windows in every workspace. Refresh to check a window after its reset time. Availability depends on your CLI and account.

**Review reset** opens a preview. If only a count is available, Codex chooses the reset. **Use one reset** spends a saved reset after a fresh check. If the result is uncertain, check [Codex usage](https://chatgpt.com/codex/settings/usage) before acting again. Harness never automatically retries a reset.

Confirm the external link to manage credits or open [ChatGPT billing settings](https://help.openai.com/en/articles/9039756-managing-billing-for-chatgpt-and-the-api-platform) for subscription status, invoices and renewal options. Check the signed-in account on the destination page. The panel cannot show a full transaction history or renewal date when Codex omits them.

## Reconnect

Install the PWA through **Settings** or your browser. Keep the original port (default `http://127.0.0.1:8765`). If several origins are detected, choose the port used by your existing icon. Desktop setup starts the listener immediately and registers it for login unless previously disabled. It starts the backend on demand without a second shortcut or background analysis.

**Turn off panel** stops the backend for all panel windows after confirmation. Active operations must finish first. Open the PWA again to restart it. Closing a window only closes the interface; hooks keep working. **Start from the existing PWA icon** in Settings controls the listener and its OS login entry. CLI: `ui --enable-autostart`, `ui --disable-autostart`, and `ui --stop`. With activation disabled, start `codex-harness ui` manually. The optional `ui --install-app` system launcher is independent of the browser PWA.

Local sign-in is restored automatically only when the OS verifies that the browser's loopback connection belongs to the same user. Host, Origin and request checks still apply. If ownership cannot be verified (for example through a proxy), use the private one-use link printed by `codex-harness ui --no-browser`. Keep it private. Session cookies last 30 days and renew on use. The documentation site cannot access your project.

The cached shell reconnects when the backend returns. A pip upgrade alone cannot start a missing listener. Run `codex-harness ui` once after a manual upgrade or use the [desktop installer](cli.md#upgrade).
