import { ref, shallowReactive } from "vue";
import type { ChatSpeed, ConnectedApp, Model } from "./types";
import type { ProfileView } from "./orchestration/types";
import type { SkillChoice } from "./skillTypes";
import type { McpOverride } from "./mcpTypes";
import type { AccessMode } from "./permissionTypes";
export interface ProfileDraft {
  view: ProfileView | undefined;
  busy: boolean;
  error: string;
  models: Model[];
  selected: string;
  enabled: boolean;
  inherited: boolean;
  saved: string;
}
export const profileDrafts = shallowReactive(new Map<string, ProfileDraft>());

interface PromptDraft {
  profile: string;
  access?: AccessMode;
  selection?: { model: string; effort: string };
  speed?: ChatSpeed;
  mcp: McpOverride[];
  skills: (SkillChoice & { inline?: boolean })[];
  apps: ConnectedApp[];
  text: string;
  files: File[];
  sending: boolean;
  outgoing?: { id: string; text: string; accepted: boolean };
}
function emptyPrompt(): PromptDraft {
  return {
    profile: "inherit",
    text: "",
    files: [],
    skills: [],
    apps: [],
    mcp: [],
    sending: false,
  };
}
const drafts = new Map<string, PromptDraft>();
export const prompt = ref(emptyPrompt());
export function removeSkill(path: string): void {
  const draft = prompt.value;
  const skill = draft.skills.find((entry) => entry.path === path);
  if (skill?.inline) draft.text = withoutMention(draft.text, skill.name);
  draft.skills = draft.skills.filter((entry) => entry.path !== path);
}
export function removeApp(app: ConnectedApp): void {
  const draft = prompt.value;
  draft.text = withoutMention(draft.text, app.slug);
  draft.apps = draft.apps.filter((entry) => entry.id !== app.id);
}
function withoutMention(text: string, name: string): string {
  return text
    .split(/(\s+)/)
    .filter((word) => word !== "$" + name)
    .join("");
}
export function syncMentions(text: string): void {
  const draft = prompt.value;
  if (!draft.skills.length && !draft.apps.length) return;
  const words = new Set(text.split(/\s+/));
  draft.skills = draft.skills.filter(
    (skill) => !skill.inline || words.has("$" + skill.name),
  );
  draft.apps = draft.apps.filter((app) => words.has("$" + app.slug));
}
function hasInput(draft: PromptDraft): boolean {
  return (
    !!draft.text ||
    !!draft.files.length ||
    !!draft.skills.length ||
    !!draft.apps.length ||
    !!draft.selection ||
    !!draft.speed ||
    draft.profile !== "inherit" ||
    !!draft.mcp.length ||
    draft.access !== undefined ||
    !!draft.outgoing
  );
}
export interface AnswerDraft {
  fields: Map<string, { option?: string; text?: string }>;
  busy: boolean;
}
export const answerDrafts = new Map<string, AnswerDraft>();

export function switchDraft(from: string, to: string): void {
  if (hasInput(prompt.value)) drafts.set(from, prompt.value);
  prompt.value = drafts.get(to) ?? emptyPrompt();
  drafts.delete(to);
}

export function discardDraft(id: string): void {
  drafts.delete(id);
  const prefix = "[" + JSON.stringify(id) + ",";
  for (const key of answerDrafts.keys()) {
    if (key.startsWith(prefix)) answerDrafts.delete(key);
  }
}
