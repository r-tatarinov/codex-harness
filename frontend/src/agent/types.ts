import type {
  AgentNode,
  ProfileScope,
  ProfileView,
  Profiles,
  TurnProfile,
} from "./orchestration/types";
import type { Meter } from "../usage/types";
import type { Message } from "../i18n";
import type { McpOverride } from "./mcpTypes";
import type { AccessMode } from "./permissionTypes";

export interface Model {
  model: string;
  displayName: string;
  isDefault: boolean;
  supportsFast: boolean;
  defaultServiceTier?: string | null;
  multiAgentVersion?: string;
  defaultReasoningEffort: string;
  supportedReasoningEfforts: { reasoningEffort: string }[];
}
export interface AgentInfo {
  version: string;
  account: string | null;
  plan: string | null;
  models: Model[];
  modes: string[];
  limits: Meter | null;
  memory: { v2Ready?: boolean; v2ConsolidatedThreads?: number };
}
export interface Thread {
  id: string;
  title: string;
  workspace: string;
  active: boolean;
  waiting: boolean;
  provisional?: boolean;
}
export interface Question {
  title: string;
  options?: string[] | null;
}
export interface InputQuestion {
  id: string;
  header?: string;
  question: string;
  isOther?: boolean;
  isSecret?: boolean;
  options?: { label: string; description?: string }[] | null;
}
export interface Item {
  approvalBlocked?: boolean;
  failure?: string;
  clientId?: string | null;
  turnId: string;
  delivery?: "async" | null;
  questions?: Question[] | null;
  deferred?: boolean;
  id: string;
  type: string;
  text?: string;
  command?: string;
  status?: string;
  aggregatedOutput?: string;
  tool?: string;
  summary?: string[];
  changes?: { path: string }[];
}
export interface Turn {
  id: string;
  error?: string | null;
  items: Item[];
}
export interface Approval {
  choices: { id: string; label: Message; detail: string }[];
  canAccept: boolean;
  key: string;
  method: string;
  data: {
    threadId?: string;
    questions?: InputQuestion[];
    itemId?: string;
    command?: string;
    reason?: string;
    message?: string;
    requestedSchema?: { properties: Record<string, { description?: string }> };
  };
}
export interface HookRun {
  id: string;
  eventName: string;
  status: string;
  durationMs: number | null;
  statusMessage: string | null;
  entries: { text: string }[];
}
export interface Conversation {
  agents: AgentNode[];
  subagentsActive: boolean;
  orchestration: TurnProfile | null;
  approval: unknown;
  model: string;
  effort: string;
  serviceTier: string | null;
  routing: {
    turnId: string;
    fromModel: string;
    toModel: string;
    reason: string;
  } | null;
  proposal: string;
  parallel: boolean;
  questions: Record<string, Record<string, Question>>;
  active: string;
  usage: {
    total?: { totalTokens: number };
    last?: { totalTokens: number };
    modelContextWindow?: number;
  };
  plan: { step: string; status: string }[];
  approvals: Approval[];
  hooks: HookRun[];
  memory: boolean;
}
export interface Change {
  path: string;
  kind: string;
  patch: string;
  count?: string | null;
  old: string | null;
  turn: string;
}
export interface Finding {
  tool: string;
  code: string;
  path: string;
  message: string;
  line: number;
  column: number;
  new?: boolean;
}
export interface Report {
  items: Finding[];
  total: number;
  source: string | null;
  analyzer?: string;
  status?: string;
}
export interface Metrics {
  cpu: number;
  rss: number;
  peak: number;
  free: number;
  used: number;
  sessions: number;
  shared: boolean;
  processes: {
    pid: number;
    parent: number;
    started: number;
    workspace: string | null;
    name: string;
    cpu: number;
    rss: number;
    thread: string;
  }[];
}
export interface Artifact {
  id: string;
  path: string;
  size: number;
  modified: number;
  kind: string;
  eligible: boolean;
  reason:
    | "ownership"
    | "protected"
    | "recent"
    | "tracked"
    | "inUse"
    | "unverified"
    | null;
  readable: boolean;
}
export interface Cleanup {
  id: string;
  bytes: number;
  files: string[];
}
export interface Goal {
  objective: string;
  status: string;
  tokenBudget: number | null;
  tokensUsed: number;
}
export type ChatSpeed = "inherit" | "standard" | "fast";
interface TurnOptions {
  manual?: boolean;
  speed?: ChatSpeed | undefined;
  thread: string;
  model: string;
  mode: string;
  effort: string;
}
export interface ConnectedApp {
  id: string;
  slug: string;
  name: string;
}
export interface AgentRoutes {
  "/orchestration/read": ProfileView;
  "/orchestration/apply": ProfileView;
  "/agent/apps": { apps: ConnectedApp[] };
  "/agent/files": { files: { path: string; directory: boolean }[] };
  "/threads/inputs": { messages: string[]; cursor: string | null };
  "/threads/command": { id: string };
  "/agent/status": AgentInfo;
  "/agent/defaults": Pick<Conversation, "model" | "effort" | "serviceTier"> & {
    fastEnabled: boolean;
  };
  "/agent/hooks": { review: boolean };
  "/threads/list": { threads: Thread[]; cursor: string | null };
  "/threads/new": {
    id: string;
    workspace: string;
    model: string;
    effort: string;
    serviceTier: string | null;
  };
  "/threads/read": Conversation & {
    workspace: string;
    turns: Turn[];
    cursor: string | null;
    backwards: string | null;
  };
  "/threads/output": { text: string; more: boolean };
  "/turns/answer": object;
  "/threads/manage": object;
  "/turns/start": { id: string };
  "/turns/steer": { id: string };
  "/turns/stop": object;
  "/turns/goal": { goal?: Goal | null };
  "/approvals/respond": object;
  "/memory/notes": { text: string };
  "/memory/workspace": { enabled: boolean };
  "/memory/summary": { summary: string | null };
  "/memory/native": { summary: string | null };
  "/changes/list": { files: Change[]; cursor: string | null };
  "/changes/file": { patch?: string; content: string };
  "/quality/report": Report;
  "/resources": Metrics;
  "/storage": { items: Artifact[]; limited: boolean };
  "/storage/read": { text: string };
  "/storage/preview": Cleanup;
  "/storage/remove": { removed: number; errors: string[] };
}
export interface AgentPayloads {
  "/orchestration/read": ProfileScope & { preview?: string };
  "/orchestration/apply": ProfileScope & {
    choice: string;
    revision: string;
    profiles?: Profiles;
  };
  "/agent/apps": { workspace: string; thread: string | null };
  "/agent/files": { workspace: string; thread: string | null; query: string };
  "/threads/inputs": { thread: string; cursor: string | null };
  "/threads/command": {
    thread: string;
    action: "compact" | "review" | "fork";
    instructions?: string;
  };
  "/agent/defaults": { workspace: string };
  "/agent/hooks": { workspace: string };
  "/threads/list": { archived: boolean; search: string; cursor: string | null };
  "/threads/new": {
    workspace: string;
    mcp?: McpOverride[];
    profile?: string;
    access?: AccessMode | null;
    confirmed?: boolean;
  };
  "/threads/read": {
    thread: string;
    cursor?: string | null;
    direction?: "asc" | "desc";
  };
  "/threads/output": {
    thread: string;
    turn: string;
    item: string;
    page: number;
  };
  "/threads/manage": {
    thread: string;
    action: string;
    title: string;
    confirmed: boolean;
  };
  "/turns/answer": TurnOptions & {
    item: string;
    turn: string;
    answers: Record<string, string>;
  };
  "/turns/start": TurnOptions & {
    skills?: string[];
    apps?: string[];
    text: string;
    files: { name: string; value: string }[];
    plan?: string;
    client_id?: string | null;
  };
  "/turns/steer": {
    skills?: string[];
    apps?: string[];
    thread: string;
    turn: string;
    text: string;
    files: { name: string; value: string }[];
    client_id?: string | null;
  };
  "/turns/stop": { thread: string };
  "/turns/goal": { thread: string; objective?: string; budget?: number | null };
  "/approvals/respond": {
    thread: string;
    key: string;
    accept: boolean;
    decision?: string | undefined;
    answers: Record<string, string>;
  };
  "/memory/notes": { workspace: string; text?: string };
  "/memory/workspace": { workspace: string; enabled?: boolean };
  "/memory/summary": { thread: string };
  "/memory/native": { thread: string; enabled: boolean };
  "/changes/list": {
    thread: string;
    mode: string;
    cursor: string | null;
    turn: string | null;
  };
  "/changes/file": { thread: string; path: string; tree: boolean };
  "/quality/report": { thread: string; turn: string };
  "/resources": { thread?: string; workspace?: string };
  "/storage": { workspace: string };
  "/storage/read": { workspace: string; key: string };
  "/storage/preview": { workspace: string; keys: string[] };
  "/storage/remove": { workspace: string; key: string; confirmed: true };
}
