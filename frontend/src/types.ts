export type Language = "python" | "javascript" | "typescript" | "vue" | "nuxt";
export type ProfileName = "strict" | "recommended" | "custom";
export type Manager = "npm" | "pnpm" | "yarn";
export type Status = "PASS" | "FAIL" | "UNKNOWN";
export type Json =
  string | number | boolean | null | Json[] | { [key: string]: Json };

export interface Settings {
  languages: Language[];
  analyzers: string[];
  profile: ProfileName;
  exclude: string[];
  policy_files: string[];
  prepare_nuxt: boolean;
  file_timeout: number;
  project_timeout: number;
  stop_attempts: number;
  rules: Record<string, Json>;
  limits: Record<string, number>;
}

export interface PythonTool {
  enabled: boolean;
  use_project_config: boolean;
  timeout_seconds: number;
  plugins?: string[] | null;
  rules?: Record<string, string[]> | null;
  limits?: Record<string, number> | null;
  options?: Record<string, string | boolean | number | string[]> | null;
}

export interface PythonConfig {
  schema_version: number;
  verification: { max_attempts: number };
  tools: Record<string, PythonTool>;
}

export interface Draft {
  global_scope: boolean;
  language_overrides: Partial<Record<Language, boolean>> | null;
  settings: Settings;
  python: PythonConfig;
  install_deps: boolean;
  package_manager: Manager | null;
  disable: boolean;
  revision: string;
}

export interface ProjectRef {
  id: string;
  name: string;
  root: string;
}

export interface Project extends ProjectRef {
  version: string;
  system: string;
  python_version: string;
  executable: string;
  codex: string | null;
  node: string | null;
  managers: Manager[];
  configured: boolean;
  global_enabled: boolean;
  standalone: boolean;
  trusted: boolean;
  overrides: string[];
  inherited: Draft | null;
  detected: Language[];
  draft: Draft;
  defaults: PythonConfig;
  checks: Check[];
}

export interface Analyzer {
  has_rules: boolean;
  id: string;
  name: string;
  languages: Language[];
  version: string | null;
  available: boolean;
  applicable: boolean;
  recommended: boolean;
  dependencies: Record<string, string | null>;
  missing: string[];
  conflicts: string[];
}

export interface Catalog {
  languages: Language[];
  analyzers: Analyzer[];
  packages: string[];
  manager: Manager | null;
  shared_root: string | null;
  conflict: boolean;
}

export interface Rule {
  enabled: boolean;
  description: string | null;
  code: string;
  analyzer: string;
  languages: Language[];
  section: "rules" | "limits" | "options";
  key: string;
  scope: "python" | "project";
  kind: "number" | "switch" | "list" | "choice" | "eslint" | "readonly";
  choices: string[];
  inherits_when_off: boolean;
  default: Json;
  value: Json;
  modified: boolean;
  mandatory: boolean;
}

export interface Profile {
  default: boolean;
  id: ProfileName;
  rules: Record<string, number>;
  limits: Record<string, number>;
}

export interface Hook {
  event: string;
  command: string | null;
  expected_command: string;
  expected_timeout: number;
  repairable: boolean;
  timeout: number | null;
  registered: boolean;
  sources: string[];
  conflicts: string[];
}

export interface Check {
  name: string;
  status: Status;
  detail: string;
}

export interface Report {
  result: Status;
  checks: Check[];
}

export interface Policy {
  status: Status;
  digest: string | null;
  detail: string;
}

export interface Finding {
  tool: string;
  code: string;
  message: string;
  path: string;
  line: number;
  column: number;
}

export interface Preview {
  blockers: string[];
  package_files: string[];
  id: string;
  diffs: Record<string, string>;
  digest: string | null;
  packages: string[];
  package_manager: Manager | null;
  warnings: string[];
  required_actions: string[];
  requires_execution: boolean;
  changes_python: boolean;
}

export interface Operation {
  global_scope: boolean;
  status: "idle" | "running" | "failed" | "completed";
  steps: string[];
  pending_draft: Draft | null;
  error: string | null;
  digest: string | null;
  report: Report | null;
  disable: boolean;
}
