import { computed, reactive, ref, shallowRef, toRaw, watch } from "vue";
import {
  connection,
  reconnecting,
  request,
  selectProject,
  session,
} from "./api";
import { profileDrafts } from "./agent/drafts";
import { t } from "./i18n";
import type {
  Catalog,
  Draft,
  Hook,
  Operation,
  Policy,
  Preview,
  Project,
  ProjectRef,
  Report,
} from "./types";

interface Workspace {
  project: Project;
  catalog: Catalog;
  hooks: Hook[];
  policy: Policy;
  diagnostics: Report | null;
}

interface State extends Workspace {
  draft: Draft;
  savedCatalog: Catalog;
  preview: Preview | null;
  operation: Operation;
  automaticAnalyzers: boolean;
  busy: boolean;
  checking: boolean;
  error: string;
}

export let state: State;
export const workspaces = shallowRef<ProjectRef[]>([]);
const started = ref(false);
export const discardPrompt = ref<"reload" | "discard" | "cancel">();
export const resuming = ref(false);
export const problem = ref("");
export const initialPage = ref("");
export const launchAtRoot = location.hash === "" || location.hash === "#/";
export const workspaceName = computed(() =>
  state.draft.global_scope ? t("wGlobal") : state.project.name,
);
export const sharedPython = computed(() => !state.project.inherited);
export const inheritedSettings = computed(
  () => state.project.inherited?.settings,
);
export const reviewPath = "/settings?tab=preview";
export const dirty = computed(
  () =>
    started.value &&
    JSON.stringify(state.draft) !==
      JSON.stringify(state.operation.pending_draft ?? state.project.draft),
);
const idle: Operation = {
  global_scope: false,
  status: "idle",
  steps: [],
  error: null,
  digest: null,
  report: null,
  disable: false,
  pending_draft: null,
};

function errorText(error: unknown): string {
  return error instanceof Error ? error.message : t("requestFailed");
}

export async function run(
  task: () => Promise<void>,
  flag: "busy" | "checking" = "busy",
): Promise<boolean> {
  if (state[flag] || state.operation.status === "running") return false;
  state[flag] = true;
  state.error = "";
  try {
    await task();
    return true;
  } catch (error) {
    state.error = errorText(error);
    return false;
  } finally {
    state[flag] = false;
  }
}

async function workspace(project: Project): Promise<Workspace> {
  const [catalog, hooks, diagnostics, policy] = await Promise.all([
    request("/analyzers", project.draft),
    request("/hooks"),
    request("/diagnostics"),
    request("/policy"),
  ]);
  return { project, catalog, hooks, diagnostics, policy };
}

function automaticAnalyzers(project: Project): boolean {
  return (
    !project.draft.global_scope &&
    (!project.configured ||
      (project.global_enabled && !project.overrides.includes("analyzers")))
  );
}

function load(data: Workspace, operation: Operation = idle): void {
  const next: State = {
    ...data,
    automaticAnalyzers:
      automaticAnalyzers(data.project) && !operation.pending_draft,
    draft: structuredClone(operation.pending_draft ?? data.project.draft),
    savedCatalog: data.catalog,
    preview: null,
    operation,
    busy: false,
    checking: false,
    error: "",
  };
  if (started.value) {
    Object.assign(state, next);
    return;
  }
  state = reactive(next);
  started.value = true;
  watch(() => state.draft, clearPreview, { deep: true, flush: "sync" });
}

function clearPreview(): void {
  state.preview = null;
  if (
    state.operation.status === "completed" ||
    state.operation.status === "failed"
  )
    state.operation = { ...idle, pending_draft: state.operation.pending_draft };
}

export async function discardChanges(): Promise<boolean> {
  const discarded = await run(async () => {
    state.operation = await request("/installation/discard", {});
  });
  if (discarded) await editDraft(state.project.draft);
  return discarded;
}

export async function editDraft(draft: Draft): Promise<void> {
  const catalog =
    draft === state.project.draft
      ? state.savedCatalog
      : await request("/analyzers", draft);
  state.automaticAnalyzers = automaticAnalyzers(state.project);
  state.catalog = catalog;
  state.draft = structuredClone(toRaw(draft));
}

export async function reload(): Promise<boolean> {
  if (dirty.value && discardPrompt.value !== "reload") {
    discardPrompt.value = "reload";
    return false;
  }
  return run(async () => {
    if (dirty.value) await request("/installation/discard", {});
    await restoreProject(
      await request("/projects/current"),
      await request("/installation/status"),
    );
  });
}

export async function loadWorkspaces(): Promise<void> {
  workspaces.value = await request("/projects");
}

export async function switchWorkspace(id: string): Promise<boolean> {
  if (state.checking) return false;
  return run(async () => {
    const project = await selectProject(id);
    try {
      await restoreProject(project, await request("/installation/status"));
    } catch (error) {
      connection.value = "changed";
      throw error;
    }
  });
}

export async function refreshCatalog(
  updateRecommended = false,
  change?: Draft,
): Promise<void> {
  await run(async () => {
    state.catalog = await request("/analyzers", {
      ...(change ?? state.draft),
      use_recommended: updateRecommended,
      ...(change && { detected: state.project.detected }),
    });
    if (change) {
      state.draft.language_overrides = change.language_overrides;
      state.draft.settings.languages = state.catalog.languages;
      if (!state.catalog.languages.includes("nuxt"))
        state.draft.settings.prepare_nuxt = false;
    }
    if (updateRecommended) {
      state.draft.settings.analyzers = state.catalog.analyzers
        .filter((tool) => tool.recommended)
        .map((tool) => tool.id);
    }
  });
}

export async function prepareNuxt(enabled: boolean): Promise<void> {
  state.draft.settings.prepare_nuxt = enabled;
  await refreshCatalog();
}

export async function previewChanges(
  action?: "packages" | "disable" | "verify",
): Promise<boolean> {
  return run(async () => {
    state.preview = null;
    const draft = JSON.stringify(state.draft);
    const preview = await request("/installation/preview", {
      ...(action === "disable" ? state.project.draft : state.draft),
      disable: action === "disable",
      install_deps: action === "packages",
    });
    if (draft !== JSON.stringify(state.draft))
      throw new Error(t("draftChanged"));
    state.preview = preview;
  });
}

export async function applyChanges(
  action: "save" | "packages" | "verify" | "disable",
): Promise<boolean> {
  const plan = state.preview;
  if (!plan) return false;
  return run(async () => {
    state.preview = null;
    const operation = await request("/installation/apply", {
      id: plan.id,
      action,
      confirmed: true,
      allow_execution: action === "verify" || action === "packages",
      confirm_python: plan.changes_python,
      confirm_global: state.draft.global_scope,
    });
    await updateOperation(operation);
  });
}

async function restoreProject(
  project: Project,
  operation: Operation,
): Promise<void> {
  const snapshot = await workspace(project);
  const draft = operation.pending_draft;
  const catalog = draft ? await request("/analyzers", draft) : snapshot.catalog;
  load(snapshot, operation);
  state.catalog = catalog;
}

let progressTimeout: number | undefined;

async function updateOperation(operation: Operation): Promise<void> {
  window.clearTimeout(progressTimeout);
  if (
    operation.status === "completed" ||
    (operation.pending_draft && state.operation.status === "running")
  ) {
    await restoreProject(await request("/projects/current"), operation);
    return;
  }
  state.operation = operation;
  if (operation.status === "running") {
    progressTimeout = window.setTimeout(pollOperation, 550);
  }
}

function pollOperation(): void {
  request("/installation/status").then(updateOperation).catch(failed);
}

function failed(error: unknown): void {
  if (["offline", "login", "stopped"].includes(connection.value)) return;
  problem.value = errorText(error);
  connection.value = "error";
}

let connecting = false;
let heartbeat: number | undefined;
const panelChannel = new BroadcastChannel("codex-harness-panel");

export function panelStopped(): void {
  window.clearTimeout(heartbeat);
  connection.value = "stopped";
}

panelChannel.addEventListener("message", (event: MessageEvent<unknown>) => {
  if (event.data === "stopped") panelStopped();
});

function preserveDraft(operation: Operation): boolean {
  return (
    dirty.value &&
    !(state.operation.status === "running" && operation.status === "completed")
  );
}

async function synchronize(): Promise<void> {
  const current = await session();
  if (!current || connection.value === "stopped") return;
  const { mode, project_id, version = state.project.version } = current;
  if (started.value && state.project.id !== project_id) {
    connection.value = "changed";
    return;
  }
  if (connection.value === "ready" && state.project.version === version) return;
  await loadPanel(mode);
}

async function loadPanel(mode: string): Promise<void> {
  const operation = await request("/installation/status");
  if (operation.status === "running") {
    resuming.value = true;
    connection.value = "connecting";
    return;
  }
  const project = await request("/projects/current");
  if (!preserveDraft(operation)) {
    await restoreProject(project, operation);
  } else {
    state.project = project;
    state.operation = operation;
    state.preview = null;
  }
  initialPage.value = defaultPage(mode, operation);
  resuming.value = false;
  if (connection.value !== "stopped") connection.value = "ready";
}

function defaultPage(mode: string, operation: Operation): string {
  if (resuming.value || operation.pending_draft) return "/settings";
  return mode === "ui" && state.project.configured ? "/chat" : "/settings";
}

function pollInterval(): number {
  if (connection.value === "ready" && !reconnecting.value) return 12000;
  return resuming.value && connection.value === "connecting" ? 550 : 3000;
}

export async function connect(): Promise<void> {
  if (
    connecting ||
    connection.value === "changed" ||
    connection.value === "stopped"
  )
    return;
  window.clearTimeout(heartbeat);
  connecting = true;
  try {
    if (!started.value || !state.busy) await synchronize();
  } catch (error) {
    failed(error);
  } finally {
    connecting = false;
    if (!["error", "stopped"].includes(connection.value) && !document.hidden) {
      heartbeat = window.setTimeout(() => {
        connect().catch(failed);
      }, pollInterval());
    }
  }
}

function reopenPanel(): void {
  if (document.hidden) return;
  if (connection.value === "stopped") connection.value = "connecting";
  connect().catch(failed);
}

document.addEventListener("visibilitychange", reopenPanel);
window.addEventListener("focus", reopenPanel);

export async function stopPanel(): Promise<boolean> {
  return run(async () => {
    await request("/application/stop", { confirmed: true });
    panelChannel.postMessage("stopped");
    panelStopped();
  });
}

function warnOnClose(event: BeforeUnloadEvent): void {
  if (state.operation.status !== "running") event.preventDefault();
}

watch(
  () => dirty.value || profileDrafts.size > 0,
  (value) => {
    if (value) window.addEventListener("beforeunload", warnOnClose);
    else window.removeEventListener("beforeunload", warnOnClose);
  },
);
