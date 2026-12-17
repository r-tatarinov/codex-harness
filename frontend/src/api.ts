import type { AgentRoutes, AgentPayloads } from "./agent/types";
import type { Skill } from "./agent/skillTypes";
import type { McpView, McpRuntime, McpChange } from "./agent/mcpTypes";
import type {
  AccessMode,
  PermissionScope,
  PermissionValues,
  PermissionView,
} from "./agent/permissionTypes";
import type { UsageRoutes, UsagePayloads } from "./usage/types";
import { ref } from "vue";
import type {
  Catalog,
  Draft,
  Finding,
  Hook,
  Language,
  Operation,
  Policy,
  Preview,
  Profile,
  Project,
  ProjectRef,
  Report,
  Rule,
} from "./types";
import { t } from "./i18n";

interface Session {
  version?: string;
  mode: "ui" | "init" | "global";
  project_id: string;
}

interface Routes extends AgentRoutes, UsageRoutes {
  "/mcp/read": McpView;
  "/mcp/preview": { revision: string; diff: string };
  "/mcp/apply": McpView;
  "/mcp/catalog": { servers: McpRuntime[] };
  "/mcp/reload": { queued: boolean };
  "/mcp/auth": {
    authorizationUrl?: string;
    loginId?: string;
    signed_out?: boolean;
  };
  "/skills/list": {
    skills: Skill[];
    errors: { path: string; message: string }[];
  };
  "/skills/configure": { enabled: boolean };
  "/permissions/read": PermissionView;
  "/permissions/preview": {
    revision: string;
    configuration_revision: string;
    diff: string;
  };
  "/permissions/apply": PermissionView;
  "/application/window": { opened: boolean };
  "/application/startup": { enabled: boolean };
  "/application/stop": { status: "stopped" };
  "/application/launcher": { installed: boolean; path: string };
  "/session": Session;
  "/projects": ProjectRef[];
  "/projects/pick-directory": { path: string | null };
  "/projects/connect": ProjectRef;
  "/projects/current": Project;
  "/projects/select": Project;
  "/analyzers": Catalog;
  "/profiles": Profile[];
  "/rules": Rule[];
  "/hooks": Hook[];
  "/policy": Policy;
  "/diagnostics": Report | null;
  "/diagnostics/run": Report;
  "/diagnostics/check": Finding[];
  "/installation/preview": Preview;
  "/installation/discard": Operation;
  "/installation/apply": Operation;
  "/installation/status": Operation;
}

interface Payloads extends AgentPayloads, UsagePayloads {
  "/mcp/read": PermissionScope;
  "/mcp/preview": PermissionScope & McpChange;
  "/mcp/apply": PermissionScope &
    McpChange & { revision: string; confirmed: true };
  "/mcp/catalog": PermissionScope & { server?: string };
  "/mcp/reload": PermissionScope & { confirmed: true };
  "/mcp/auth": PermissionScope & {
    server: string;
    operation: "login" | "logout";
    confirmed: true;
  };
  "/skills/list": PermissionScope & { refresh?: boolean };
  "/skills/configure": PermissionScope & {
    path: string;
    enabled: boolean;
    confirmed: true;
  };
  "/permissions/read": PermissionScope & { draft?: boolean };
  "/permissions/preview": PermissionScope & {
    values: PermissionValues;
    mode?: AccessMode | null;
  };
  "/permissions/apply": PermissionScope & {
    values: PermissionValues;
    mode?: AccessMode | null;
    revision: string;
    confirmed: true;
  };
  "/application/window": { workspace: string; thread: string };
  "/application/startup": { enabled: boolean; confirmed: true } | undefined;
  "/application/stop": { confirmed: true };
  "/application/launcher":
    { action: "install" | "remove"; confirmed: true } | undefined;
  "/session": { token: string } | undefined;
  "/projects/select": { id: string };
  "/projects/pick-directory": Record<string, never>;
  "/projects/connect": { path: string; confirmed: true };
  "/analyzers": Draft & {
    use_recommended?: boolean;
    detected?: Language[];
  };
  "/rules": Draft;
  "/diagnostics/run": { allow_execution: true };
  "/diagnostics/check": { files: string[]; allow_execution: true };
  "/installation/preview": Draft;
  "/installation/discard": Record<string, never>;
  "/installation/apply": {
    action: "save" | "packages" | "verify" | "disable";
    id: string;
    confirmed: true;
    allow_execution: boolean;
    confirm_python: boolean;
    confirm_global: boolean;
  };
}

type Connection =
  | "connecting"
  | "ready"
  | "offline"
  | "login"
  | "changed"
  | "error"
  | "stopped";
export const connection = ref<Connection>("connecting");
export const reconnecting = ref(false);
let currentProject = "";
export const launchChat = new URLSearchParams(location.search);

function launchToken(): string | null {
  const part = location.hash;
  if (!part.startsWith("#/?token=")) return null;
  history.replaceState(null, "", "/");
  return new URLSearchParams(part.slice(3)).get("token");
}

let token = launchToken();

export async function session(): Promise<Session | null> {
  const response = await request(
    "/session",
    token ? { token } : undefined,
  ).catch((error: unknown) => {
    if (connection.value !== "ready") throw error;
    reconnecting.value = true;
    return null;
  });
  if (!response) return null;
  reconnecting.value = false;
  token = null;
  if (!currentProject) currentProject = response.project_id;
  return response;
}

function detail(data: unknown, status: number): string {
  if (
    data &&
    typeof data === "object" &&
    "detail" in data &&
    typeof data.detail === "string"
  )
    return data.detail;
  return `${t("requestFailed")} (HTTP ${status.toString()})`;
}

function requestTimeout(path: string): number {
  if (path === "/session") return 10000;
  if (
    path === "/diagnostics/run" ||
    path === "/diagnostics/check" ||
    path === "/projects/pick-directory"
  )
    return 300000;
  return 30000;
}
export function fetchLocal(
  path: string,
  body?: unknown,
  signal?: AbortSignal,
): Promise<Response> {
  const headers = new Headers({ "X-Harness": "1" });
  if (path !== "/session") headers.set("X-Project", currentProject);

  const init: RequestInit = {
    headers,
    mode: "same-origin",
    cache: "no-store",
    redirect: "error",
    signal: signal ?? AbortSignal.timeout(requestTimeout(path)),
  };
  if (body !== undefined) {
    headers.set("Content-Type", "application/json");
    init.method = "POST";
    init.body = JSON.stringify(body);
  }
  return send(path, init);
}

async function send(path: string, init: RequestInit): Promise<Response> {
  try {
    const response = await fetch(path, init);
    if (response.status === 401 && connection.value !== "stopped") {
      token = null;
      connection.value = "login";
    }
    return response;
  } catch (error) {
    if (init.signal?.aborted) {
      if (error instanceof DOMException && error.name === "TimeoutError")
        throw new Error(t("requestTimedOut"), { cause: error });
      throw error;
    }
    if (connection.value === "ready") reconnecting.value = true;
    else if (connection.value !== "stopped") connection.value = "offline";
    throw error;
  }
}

export async function* streamLines(
  path: string,
  body: unknown,
  signal: AbortSignal,
): AsyncGenerator<string> {
  const response = await fetchLocal(path, body, signal);
  if (!response.ok || !response.body)
    throw new Error("HTTP " + response.status.toString());
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let pending = "";
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done || signal.aborted) return;
      const lines = (pending + value).split("\n");
      pending = lines.pop() ?? "";
      for (const line of lines) if (line) yield line;
    }
  } finally {
    await reader.cancel().catch(() => undefined);
    reader.releaseLock();
  }
}

export function request<T extends keyof Routes>(
  path: T,
  ...params: T extends keyof Payloads ? [Payloads[T], AbortSignal?] : []
): Promise<Routes[T]>;
export async function request(
  path: string,
  body?: unknown,
  signal?: AbortSignal,
): Promise<unknown> {
  const response = await fetchLocal(
    path,
    body,
    signal &&
      AbortSignal.any([signal, AbortSignal.timeout(requestTimeout(path))]),
  );
  const data: unknown = await response.json();
  if (!response.ok)
    throw new Error(detail(data, response.status), { cause: response.status });
  return data;
}

export async function selectProject(id: string): Promise<Project> {
  const project = await request("/projects/select", { id });
  currentProject = project.id;
  return project;
}
