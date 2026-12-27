import type { Model } from "../types";
export interface ModelChoice {
  model: string;
  effort: string;
}

export interface RoleProfile {
  name: string;
  parallel: number;
  roles: Record<string, ModelChoice | null>;
}

export type Profiles = Record<string, RoleProfile>;
export type Warning =
  | "invalidOrchestration"
  | "missingProfile"
  | "noEligibleModel"
  | "adjustedProfile"
  | "delegationDisabled"
  | "preferenceNotSaved";
export interface ProfileView {
  choice: string;
  selected: string;
  preferred: string;
  inherited: string;
  revision: string;
  profiles: Profiles;
  local: string[];
  active: RoleProfile | null;
  warning: Warning | "";
  manual: ModelChoice | null;
  suggested: Record<string, ModelChoice>;
  models?: Model[];
  primary: string[];
}
export interface TurnProfile {
  name: string;
  requested: ModelChoice;
  manual: boolean;
  warning: Warning | "";
}

export interface AgentNode {
  id: string;
  parent: string;
  name?: string;
  role?: string;
  model?: string;
  effort?: string;
  requested?: string;
  requestedEffort?: string;
  status: string;
  tokens?: number;
  duration?: number;
  task?: string;
  result?: string;
}
export interface ProfileScope {
  workspace: string;
  thread?: string;
}
