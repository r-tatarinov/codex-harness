import { request } from "../api";
import { t, type Message } from "../i18n";
import { active, info, target, thread } from "./chat";
import type { SkillChoice } from "./skillTypes";
import type { ConnectedApp } from "./types";

const commands = [
  ["new", "newChat"],
  ["resume", "historySearch"],
  ["history", "searchPrompts"],
  ["model", "modelChat"],
  ["plan", "planChat"],
  ["permissions", "permissionsChat"],
  ["skills", "skillsChat"],
  ["mcp", "mcpTitle"],
  ["mention", "mentionChat"],
  ["goal", "goalChat"],
  ["memory", "memoryChat"],
  ["diff", "changesChat"],
  ["quality", "qualityChat"],
  ["status", "promptStatus"],
  ["compact", "compactChat"],
  ["fork", "forkChat"],
  ["review", "reviewChat"],
  ["settings", "settings"],
  ["help", "promptCommands"],
] as const satisfies readonly [string, Message][];
export type Command = (typeof commands)[number][0];
export interface Suggestion {
  label: string;
  detail: string;
  icon: string;
  command?: Command;
  skill?: SkillChoice;
  app?: ConnectedApp;
  disabled?: boolean;
}

export function available(key: Command): boolean {
  if (key === "plan")
    return !active.value && Boolean(info.value?.modes.includes("plan"));
  if (key === "model") return !active.value;
  if (["compact", "fork", "review"].includes(key))
    return !!thread.value && !active.value;
  if (["goal", "history"].includes(key)) return !!thread.value;
  return true;
}

export function commandOptions(): Suggestion[] {
  return commands.map(([command, title]) => ({
    label: "/" + command,
    detail: t(title),
    command,
    disabled: !available(command),
    icon: "i-lucide-terminal",
  }));
}

export function promptToken(
  input: HTMLTextAreaElement,
): { start: number; end: number; kind: string; query: string } | undefined {
  const caret = input.selectionStart;
  if (caret !== input.selectionEnd) return;
  const before = input.value.slice(0, caret);
  const match = /^\/[\p{L}\p{N}_-]*$|(?<!\S)[$@][^\s$@]*$/u.exec(before);
  if (match?.index === undefined) return;
  const end =
    caret + (/^[^\s$@]*/u.exec(input.value.slice(caret))?.[0].length ?? 0);
  return {
    start: match.index,
    end,
    kind: match[0].charAt(0),
    query: match[0].slice(1),
  };
}

export function filterSuggestions(
  options: Suggestion[],
  query: string,
  loading: boolean,
): Suggestion[] {
  const term = query.toLowerCase();
  const matches = options.filter(
    (item) =>
      item.label.toLowerCase().includes(term) ||
      (!loading && item.detail.toLowerCase().includes(term)),
  );
  return matches.sort(
    (a, b) =>
      Number(b.label.slice(1).toLowerCase().startsWith(term)) -
      Number(a.label.slice(1).toLowerCase().startsWith(term)),
  );
}

export function suggestions(
  kind: string,
  query: string,
  signal: AbortSignal,
): Promise<Suggestion[]>[] {
  const scope = { workspace: target.value, thread: thread.value || null };
  if (kind === "@") {
    if (!scope.thread && scope.workspace === "global")
      return [Promise.reject(new Error(t("noRoot")))];
    return [
      request("/agent/files", { ...scope, query }, signal).then(({ files }) =>
        files.map((file) => ({
          label: file.path,
          detail: "",
          icon: file.directory ? "i-lucide-folder" : "i-lucide-file",
        })),
      ),
    ];
  }
  return [
    request("/skills/list", scope, signal).then(({ skills }) =>
      skills
        .filter((skill) => skill.enabled)
        .map((skill) => ({
          label: "$" + skill.name,
          detail: skill.shortDescription ?? skill.description,
          icon: "i-lucide-sparkles",
          skill: { name: skill.name, path: skill.path },
        })),
    ),
    request("/agent/apps", scope, signal).then(({ apps }) =>
      apps.map((app) => ({
        label: "$" + app.slug,
        detail: app.name + " · " + t("appMention"),
        icon: "i-lucide-blocks",
        app,
      })),
    ),
  ];
}
