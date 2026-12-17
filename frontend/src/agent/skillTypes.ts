export interface SkillChoice {
  name: string;
  path: string;
}
export interface Skill extends SkillChoice {
  scope: "user" | "repo" | "system" | "admin";
  description: string;
  shortDescription?: string | null;
  enabled: boolean;
  pluginId?: string | null;
  interface?: {
    displayName?: string | null;
    shortDescription?: string | null;
  } | null;
  dependencies?: {
    tools: { type: string; value: string; description?: string | null }[];
  } | null;
}
