import { ref } from "vue";
import type {
  Catalog,
  Draft,
  Finding,
  Hook,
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

interface Routes {
  "/application/startup": { enabled: boolean };
  "/application/stop": { status: "stopped" };
  "/application/launcher": { installed: boolean; path: string };
  "/session": Session;
  "/projects": ProjectRef[];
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

interface Payloads {
  "/application/startup": { enabled: boolean; confirmed: true } | undefined;
  "/application/stop": { confirmed: true };
  "/application/launcher":
    { action: "install" | "remove"; confirmed: true } | undefined;
  "/session": { token: string } | undefined;
  "/projects/select": { id: string };
  "/analyzers": Draft & { use_recommended?: boolean };
  "/rules": Draft;
  "/diagnostics/run": { allow_execution: true };
  "/diagnostics/check": { files: string[]; allow_execution: true };
  "/installation/preview": Draft;
  "/installation/discard": Record<string, never>;
  "/installation/apply": {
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
let currentProject = "";

function launchToken(): string | null {
  const part = location.hash;
  if (!part.startsWith("#/?token=")) return null;
  history.replaceState(null, "", "/");
  return new URLSearchParams(part.slice(3)).get("token");
}

let token = launchToken();

export async function session(): Promise<Session> {
  const response = await request("/session", token ? { token } : undefined);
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

async function fetchLocal(path: string, body?: unknown): Promise<Response> {
  const headers = new Headers({ "X-Harness": "1" });
  if (path !== "/session") headers.set("X-Project", currentProject);
  const init: RequestInit = {
    headers,
    mode: "same-origin",
    cache: "no-store",
    redirect: "error",
    signal: AbortSignal.timeout(30000),
  };
  if (path === "/session") init.signal = AbortSignal.timeout(10000);
  if (path === "/diagnostics/run" || path === "/diagnostics/check")
    init.signal = AbortSignal.timeout(300000);
  if (body !== undefined) {
    headers.set("Content-Type", "application/json");
    init.method = "POST";
    init.body = JSON.stringify(body);
  }
  try {
    return await fetch(path, init);
  } catch (error) {
    if (error instanceof DOMException && error.name === "TimeoutError")
      throw new Error(t("requestTimedOut"), { cause: error });
    if (connection.value !== "stopped") connection.value = "offline";
    throw error;
  }
}

export function request<T extends keyof Routes>(
  path: T,
  ...params: T extends keyof Payloads ? [Payloads[T]] : []
): Promise<Routes[T]>;
export async function request(path: string, body?: unknown): Promise<unknown> {
  const response = await fetchLocal(path, body);
  if (response.status === 401 && connection.value !== "stopped") {
    token = null;
    connection.value = "login";
  }
  const data: unknown = await response.json();
  if (!response.ok) throw new Error(detail(data, response.status));
  return data;
}

export async function selectProject(id: string): Promise<Project> {
  const project = await request("/projects/select", { id });
  currentProject = project.id;
  return project;
}
