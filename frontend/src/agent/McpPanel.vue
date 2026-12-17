<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { request } from "../api";
import { t } from "../i18n";
import { mcpRevision, prompt } from "./chat";
import type {
  McpChange,
  McpRuntime,
  McpServer,
  McpView,
  McpTarget,
} from "./mcpTypes";

const props = defineProps<{
  workspace: string;
  thread?: string;
  chat?: boolean;
}>();
const scope = computed(() => ({
  workspace: props.workspace,
  ...(props.thread ? { thread: props.thread } : {}),
}));
const view = ref<McpView>();
const inventory = ref<McpRuntime[]>([]);
const loading = ref(false);
const error = ref("");
const notice = ref("");
const search = ref("");
const editing = ref(false);
const reviewing = ref(false);
const name = ref("");
const command = ref("");
const url = ref("");
const args = ref("[]");
const options = ref("{}");
const transport = ref("stdio");
const original = ref<McpServer["settings"]>({});
const existing = ref(false);
const editingTarget = ref<McpTarget>({ kind: "server", name: "" });
const policyOnly = computed(
  () => props.chat || editingTarget.value.kind !== "server",
);
const change = ref<McpChange>();
const plan = ref<{ revision: string; diff: string }>();
const authorization = ref("");
const approvals = computed(() => [
  { value: "inherit", label: t("inheritPermissions") },
  { value: "auto", label: t("mcpAuto") },
  { value: "prompt", label: t("mcpPrompt") },
  { value: "writes", label: t("mcpWrites") },
  { value: "approve", label: t("mcpApprove") },
]);
const chatFields = [
  "enabled",
  "enabled_tools",
  "disabled_tools",
  "default_tools_approval_mode",
  "tools",
  "default_tools_enabled",
];
const servers = computed(() =>
  (view.value?.servers ?? []).filter((server) =>
    server.name.toLowerCase().includes(search.value.toLowerCase()),
  ),
);
async function perform(action: () => Promise<void>): Promise<void> {
  if (loading.value) return;
  loading.value = true;
  error.value = "";
  try {
    await action();
  } catch (e) {
    error.value = e instanceof Error ? e.message : t("requestFailed");
  } finally {
    loading.value = false;
  }
}
async function load(): Promise<void> {
  view.value = await request("/mcp/read", scope.value);
}
function targetKey(target: McpTarget): string {
  return JSON.stringify([target.kind, target.name, target.owner ?? null]);
}
function pending(target: McpTarget) {
  return prompt.value.mcp.find(
    (item) => targetKey(item.target) === targetKey(target),
  );
}
function enabled(server: McpServer): boolean {
  const draft = pending(server.target);
  if (props.chat && !props.thread && draft?.values.enabled !== undefined)
    return draft.values.enabled;
  return server.settings.enabled !== false;
}
const emptyServer: McpServer = {
  name: "",
  target: { kind: "server", name: "" },
  local: true,
  settings: {},
  protected: {},
};
function edit(server: McpServer = emptyServer): void {
  existing.value = !!server.name;
  name.value = server.name;
  editingTarget.value = server.target;
  original.value = server.settings;
  command.value = original.value.command ?? "";
  url.value = original.value.url ?? "";
  transport.value = url.value ? "http" : "stdio";
  args.value = JSON.stringify(original.value.args ?? []);
  const values = Object.fromEntries(
    Object.entries(original.value).filter(([key]) =>
      policyOnly.value
        ? chatFields.includes(key)
        : !["command", "url", "args"].includes(key),
    ),
  );
  options.value = JSON.stringify(values, null, 2);
  editing.value = true;
}
async function save(): Promise<void> {
  const values: unknown = JSON.parse(options.value);
  if (!values || typeof values !== "object" || Array.isArray(values))
    throw new Error(t("mcpJsonObject"));
  const next: Record<string, unknown> = { ...values };
  if (!policyOnly.value) {
    if (transport.value === "stdio") {
      next.command = command.value;
      next.args = JSON.parse(args.value);
    } else next.url = url.value;
  }
  const changed = Object.fromEntries(
    Object.entries(next).filter(
      ([key, value]) =>
        JSON.stringify(value) !== JSON.stringify(original.value[key]),
    ),
  );
  await prepare({
    target: { ...editingTarget.value, name: name.value },
    action: "upsert",
    values: changed,
  });
}
async function prepare(next: McpChange): Promise<void> {
  if (props.chat && !props.thread) {
    const previous = pending(next.target)?.values ?? {};
    prompt.value.mcp = prompt.value.mcp.filter(
      (item) => targetKey(item.target) !== targetKey(next.target),
    );
    if (next.action !== "inherit")
      prompt.value.mcp.push({
        target: next.target,
        values: {
          ...previous,
          ...next.values,
          tools: { ...previous.tools, ...next.values.tools },
        },
      });
    editing.value = false;
    notice.value = t("mcpNewChat");
    return;
  }
  change.value = next;
  plan.value = await request("/mcp/preview", { ...scope.value, ...next });
  reviewing.value = true;
}
async function apply(): Promise<void> {
  if (!change.value || !plan.value) return;
  view.value = await request("/mcp/apply", {
    ...scope.value,
    ...change.value,
    revision: plan.value.revision,
    confirmed: true,
  });
  reviewing.value = false;
  editing.value = false;
  notice.value = t("chatSaved");
}
async function inspect(): Promise<void> {
  inventory.value = (await request("/mcp/catalog", scope.value)).servers;
}
async function reload(): Promise<void> {
  if (!window.confirm(t("mcpReloadConfirm"))) return;
  await request("/mcp/reload", { ...scope.value, confirmed: true });
  notice.value = t("mcpQueued");
}
async function auth(
  server: string,
  operation: "login" | "logout",
): Promise<void> {
  if (operation === "logout" && !window.confirm(t("mcpLogoutConfirm"))) return;
  const result = await request("/mcp/auth", {
    ...scope.value,
    server,
    operation,
    confirmed: true,
  });
  const address = result.authorizationUrl;
  if (address && ["https:", "http:"].includes(new URL(address).protocol))
    authorization.value = address;
  else await inspect();
}
async function remove(server: McpServer): Promise<void> {
  if (!window.confirm(t("mcpDeleteConfirm"))) return;
  await prepare({ target: server.target, action: "delete", values: {} });
}
function toolTarget(server: McpRuntime, connector?: string | null): McpTarget {
  if (connector) return { kind: "app", name: connector };
  if (server.pluginId)
    return { kind: "plugin", owner: server.pluginId, name: server.name };
  return { kind: "server", name: server.name };
}
function editPolicies(target: McpTarget): void {
  const row = view.value?.servers.find(
    (item) => targetKey(item.target) === targetKey(target),
  );
  edit(row ?? { ...emptyServer, name: target.name, target });
}
function policy(target: McpTarget, tool: string): string {
  const draft = props.chat && !props.thread ? pending(target) : undefined;
  const row = view.value?.servers.find(
    (item) => targetKey(item.target) === targetKey(target),
  );
  const tools = draft?.values.tools ?? row?.settings.tools ?? {};
  return tools[tool]?.approval_mode ?? "inherit";
}
async function setToolPolicy(
  target: McpTarget,
  tool: string,
  value: string,
): Promise<void> {
  if (value === "approve" && !window.confirm(t("mcpApproveWarning"))) return;
  await prepare({
    target,
    action: "upsert",
    values: {
      tools: { [tool]: { approval_mode: value === "inherit" ? null : value } },
    },
  });
}
onMounted(() => perform(load));
watch(mcpRevision, () =>
  perform(async () => {
    await load();
    if (inventory.value.length) await inspect();
  }),
);
</script>
<template>
  <div class="space-y-4">
    <p class="text-sm text-muted">
      {{ t(chat ? "mcpChatScope" : "mcpConfigScope") }}
    </p>
    <UAlert v-if="error" color="error" variant="soft" :title="error" />
    <UAlert v-if="notice" color="info" variant="soft" :title="notice" />
    <UAlert
      v-if="view?.approval_policy === 'never'"
      color="warning"
      variant="soft"
      :title="t('mcpNever')"
    />
    <UProgress v-if="loading" :aria-label="t('loading')" />
    <div class="flex flex-wrap gap-2">
      <UInput
        v-model="search"
        :placeholder="t('search')"
        icon="i-lucide-search"
        class="min-w-0 flex-1"
      />
      <UButton
        v-if="!chat"
        icon="i-lucide-plus"
        :disabled="loading"
        @click="edit()"
        >{{ t("mcpAdd") }}</UButton
      >
      <UButton
        color="neutral"
        variant="outline"
        :loading="loading"
        icon="i-lucide-refresh-cw"
        :aria-label="t('refresh')"
        @click="perform(load)"
      />
    </div>
    <p v-if="view && !servers.length" class="text-sm text-muted">
      {{ t("mcpEmpty") }}
    </p>
    <UCard v-for="server in servers" :key="targetKey(server.target)">
      <div class="flex items-start justify-between gap-2">
        <div class="min-w-0">
          <strong class="wrap-anywhere">{{ server.name }}</strong>
          <div>
            <UBadge color="neutral" variant="subtle">{{
              t(server.local ? "mcpLocal" : "mcpInherited")
            }}</UBadge>
          </div>
        </div>
        <USwitch
          :model-value="enabled(server)"
          :disabled="loading"
          :aria-label="server.name"
          @update:model-value="
            perform(() =>
              prepare({
                target: server.target,
                action: 'upsert',
                values: { enabled: $event === true },
              }),
            )
          "
        />
      </div>
      <p class="text-xs text-muted wrap-anywhere mt-2">
        {{ server.settings.url || server.settings.command }}
      </p>
      <p v-if="view?.runtime[server.name]" class="text-sm mt-2">
        {{ view.runtime[server.name]?.status }}
      </p>
      <div class="flex flex-wrap gap-2 mt-3">
        <UButton
          size="sm"
          variant="outline"
          :disabled="loading"
          @click="edit(server)"
          >{{ t("edit") }}</UButton
        >
        <UButton
          v-if="server.local || (chat && !thread && pending(server.target))"
          size="sm"
          color="neutral"
          variant="ghost"
          :disabled="loading"
          @click="
            perform(() =>
              prepare({ target: server.target, action: 'inherit', values: {} }),
            )
          "
          >{{ t("inheritPermissions") }}</UButton
        >
        <UButton
          v-if="!chat && server.local && server.target.kind === 'server'"
          size="sm"
          color="error"
          variant="ghost"
          :disabled="loading"
          @click="perform(() => remove(server))"
          >{{ t("mcpDelete") }}</UButton
        >
      </div>
    </UCard>
    <div class="flex flex-wrap gap-2">
      <UButton
        color="neutral"
        variant="outline"
        :disabled="loading"
        @click="perform(inspect)"
        >{{ t("mcpInspect") }}</UButton><UButton
        :disabled="loading"
        @click="perform(reload)"
        >{{ t("mcpReload") }}</UButton
      >
    </div>
    <UButton
      v-if="authorization"
      :to="authorization"
      target="_blank"
      rel="noopener noreferrer"
      icon="i-lucide-external-link"
      >{{ t("mcpAuthorize") }}</UButton
    >
    <UCard
      v-for="server in inventory"
      :key="server.name + server.environmentId"
    >
      <div class="flex flex-wrap justify-between gap-2">
        <strong class="wrap-anywhere">{{ server.name }}</strong><UBadge
          color="neutral"
          >{{ server.authStatus }}</UBadge
        >
      </div>
      <p v-if="server.pluginId" class="text-sm text-muted mt-2">
        {{ t("mcpPlugin") }} · {{ server.pluginId }}
      </p>
      <p
        v-if="!view?.servers.some((item) => item.name === server.name)"
        class="text-sm text-muted mt-2"
      >
        {{ t("mcpNativePolicy") }}
      </p>
      <UAlert
        v-if="server.toolsError"
        class="mt-2"
        color="warning"
        :title="server.toolsError"
      />
      <div class="flex gap-2 mt-3">
        <UButton
          v-if="server.authStatus === 'notLoggedIn'"
          size="sm"
          :disabled="loading"
          @click="perform(() => auth(server.name, 'login'))"
          >{{ t("mcpLogin") }}</UButton><UButton
          v-if="server.authStatus === 'oAuth'"
          size="sm"
          color="neutral"
          variant="outline"
          :disabled="loading"
          @click="perform(() => auth(server.name, 'logout'))"
          >{{ t("mcpLogout") }}</UButton
        >
      </div>
      <details class="mt-3 text-sm">
        <summary class="cursor-pointer">
          {{ t("mcpTools") }} · {{ Object.keys(server.tools).length }}
        </summary>
        <div
          v-for="(tool, key) in server.tools"
          :key="key"
          class="py-3 border-b border-default"
        >
          <strong class="wrap-anywhere">{{ tool.name }}</strong>
          <p class="text-muted whitespace-pre-wrap">{{ tool.description }}</p>
          <UButton
            v-if="tool.connectorId || server.pluginId"
            class="mt-2"
            size="sm"
            color="neutral"
            variant="outline"
            :disabled="loading"
            @click="editPolicies(toolTarget(server, tool.connectorId))"
            >{{ t("edit") }}</UButton
          >
          <UFormField :label="t('permissionPolicy')" class="mt-2">
            <USelect
              :model-value="
                policy(toolTarget(server, tool.connectorId), tool.name)
              "
              :items="approvals"
              :disabled="
                loading ||
                (toolTarget(server, tool.connectorId).kind === 'server' &&
                  !view?.servers.some((item) => item.name === server.name))
              "
              class="w-full"
              @update:model-value="
                perform(() =>
                  setToolPolicy(
                    toolTarget(server, tool.connectorId),
                    tool.name,
                    $event,
                  ),
                )
              "
            />
          </UFormField>
          <details class="mt-2">
            <summary class="cursor-pointer">JSON</summary>
            <pre class="text-xs whitespace-pre-wrap wrap-anywhere">{{
              JSON.stringify(tool.inputSchema, null, 2)
            }}</pre>
          </details>
        </div>
      </details>
    </UCard>
    <UModal
      v-model:open="editing"
      :title="t('mcpTitle')"
      :dismissible="!loading"
      ><template #body
        ><div class="space-y-4">
          <UAlert v-if="error" color="error" :title="error" />
          <UFormField :label="t('mcpName')"
            ><UInput
              v-model="name"
              :disabled="existing || loading"
              class="w-full"
          /></UFormField>
          <template v-if="!policyOnly"
            ><UFormField :label="t('mcpTransport')"
              ><USelect
                v-model="transport"
                :items="['stdio', 'http']"
                class="w-full" /></UFormField
            ><UFormField v-if="transport === 'stdio'" :label="t('mcpCommand')"
              ><UInput v-model="command" class="w-full" /></UFormField
            ><UFormField v-else :label="t('mcpUrl')"
              ><UInput v-model="url" class="w-full" /></UFormField
            ><UFormField v-if="transport === 'stdio'" :label="t('mcpArgs')"
              ><UTextarea v-model="args" class="w-full font-mono" /></UFormField
          ></template>
          <p class="text-sm text-muted">
            {{ t(policyOnly ? "mcpChatOptionsHint" : "mcpOptionsHint") }}
          </p>
          <p v-if="!chat" class="text-sm text-muted">{{ t("mcpProtected") }}</p>
          <UFormField :label="t('mcpOptions')"
            ><UTextarea v-model="options" :rows="10" class="w-full font-mono"
          /></UFormField></div></template
      ><template #footer
        ><UButton
          :loading="loading"
          :disabled="loading || !name.trim()"
          @click="perform(save)"
          >{{ t("save") }}</UButton
        ></template
      ></UModal
    >
    <UModal
      v-model:open="reviewing"
      :title="t('preview')"
      :dismissible="!loading"
      ><template #body
        ><UAlert v-if="error" color="error" :title="error" />
        <p class="text-sm mb-3">
          {{ t(chat ? "mcpChatScope" : "mcpConfigScope") }}
        </p>
        <pre class="text-xs whitespace-pre-wrap wrap-anywhere">{{
          plan?.diff
        }}</pre></template
      ><template #footer
        ><UButton
          :loading="loading"
          :disabled="loading"
          @click="perform(apply)"
          >{{ t("apply") }}</UButton
        ></template
      ></UModal
    >
  </div>
</template>
