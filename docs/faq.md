---
title: "FAQ and troubleshooting"
description: "Resolve unknown hook trust, missing dependencies and differences between manual checks and Codex results."
position: 7
icon: i-lucide-circle-question-mark
---

# FAQ and troubleshooting

## Why does doctor report UNKNOWN?

Registration alone cannot confirm live event delivery. Restart Codex and review `/hooks` and project trust. Check that the commands point to the environment where Harness is installed. Preserve unrelated handlers when resolving conflicts.

## Why did a file check fail after a passing edit?

`codex-harness-check` lists current findings on explicit paths. A hook reports regressions against its baseline. PREPARED confirms capture, PASS means no regressions, CHECK_FAILED calls for a correction, and NOT_APPLICABLE indicates no matching check.

## What does CHECK_UNAVAILABLE mean?

A tool could not complete its check. The agent may continue without a pass or a spent correction attempt. Run `codex-harness doctor --json`, fix missing dependencies or timeouts and start a new request. An incomplete baseline stays unchanged after edits. Hooks never fetch packages. For Nuxt, generate types locally or explicitly authorize preparation.

## How do I resolve HARNESS_ERROR?

Review the reported policy or protocol violation before retrying. Check the project root, approved configuration and hook registration. Only approve intentional changes after reviewing the diff.

## Can I use Harness without a separate AI service?

Yes. The configured analyzers and the regression policy make the decision. Codex can use the diagnostics to fix code. A running dashboard is optional.

## Which environments have been checked?

Linux with Python 3.12–3.15 and Node.js 24 and 26. Native Windows, WSL and macOS remain unverified. Yarn PnP, Stylelint, external project references and symlinked source trees are outside current support.
