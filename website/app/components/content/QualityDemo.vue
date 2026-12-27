<script setup lang="ts">
import { demoCopy } from "~/demoCopy";

const languages = [
  { id: "python", label: "Python", icon: "i-simple-icons-python" },
  { id: "javascript", label: "JavaScript", icon: "i-simple-icons-javascript" },
  { id: "typescript", label: "TypeScript", icon: "i-simple-icons-typescript" },
  { id: "vue", label: "Vue 3", icon: "i-simple-icons-vuedotjs" },
  { id: "nuxt", label: "Nuxt", icon: "i-simple-icons-nuxt" },
] as const;
const tools = [
  { id: "ruff", label: "Ruff" },
  { id: "flake8", label: "Flake8" },
  { id: "pylint", label: "Pylint" },
  { id: "black", label: "Black" },
  { id: "mypy", label: "MyPy" },
  { id: "eslint", label: "ESLint + SonarJS" },
  { id: "prettier", label: "Prettier" },
  { id: "tsc", label: "TypeScript Compiler" },
  { id: "vue-tsc", label: "Vue TypeScript Compiler" },
] as const;
const events = [
  "UserPromptSubmit",
  "PreToolUse",
  "PostToolUse",
  "Stop",
  "SessionStart",
] as const;
type Section = "dashboard" | "settings" | "hooks";
type Profile = "strict" | "recommended" | "custom";
type Tool = (typeof tools)[number]["id"];
interface Configuration {
  profile: Profile;
  languages: (typeof languages)[number]["id"][];
  analyzers: Tool[];
  file_timeout: number;
  project_timeout: number;
  stop_attempts: number;
}
const { locale } = useI18n();
const {
  public: { version },
} = useRuntimeConfig();
const words = computed(() => demoCopy[locale.value === "ru" ? "ru" : "en"]);
const defaults: Configuration = {
  profile: "strict",
  languages: ["python", "javascript", "typescript", "vue"],
  analyzers: ["ruff", "flake8", "eslint", "prettier", "vue-tsc"],
  file_timeout: 30,
  project_timeout: 120,
  stop_attempts: 3,
};
const project = "demo-site" as const;
const workspace = ref<"global" | typeof project>(project);
const workspaceName = computed(() =>
  workspace.value === "global" ? words.value.global : project,
);
const section = ref<Section>("settings");
const tab = ref<string | number>("languages");
const configurations = reactive({
  global: structuredClone(defaults),
  [project]: structuredClone(defaults),
});
const saved = reactive(structuredClone(toRaw(configurations)));
const draft = computed(() => configurations[workspace.value]);
const current = computed(() => saved[workspace.value]);
const dirty = computed(
  () => JSON.stringify(draft.value) !== JSON.stringify(current.value),
);
const notice = ref(false);
const preview = ref(false);
const previewTab = ref<string | number>("configuration");
const event = ref<(typeof events)[number]>("PreToolUse");
const valid = computed(
  () => draft.value.languages.length > 0 && draft.value.analyzers.length > 0,
);
const filename = computed(() =>
  workspace.value === "global"
    ? "~/.codex/harness/config/global.toml"
    : ".codex/harness.toml",
);
const configText = computed(() =>
  [
    "schema_version = 1",
    ...Object.entries(draft.value).map(
      ([key, value]) => key + " = " + JSON.stringify(value),
    ),
  ].join("\n"),
);
const changedFields = computed(() =>
  (
    [
      "profile",
      "languages",
      "analyzers",
      "file_timeout",
      "project_timeout",
      "stop_attempts",
    ] as const
  ).filter(
    (key) =>
      JSON.stringify(draft.value[key]) !== JSON.stringify(current.value[key]),
  ),
);
const selectedHook = computed(() => registration(event.value));
const handler = computed(() => selectedHook.value.hooks[0]);
const hookText = computed(() =>
  JSON.stringify(
    {
      hooks: Object.fromEntries(
        events.map((name) => [name, [registration(name)]]),
      ),
    },
    null,
    2,
  ),
);
const sections = computed(() => [
  {
    value: "dashboard" as const,
    label: words.value.dashboard,
    icon: "i-lucide-layout-dashboard",
  },
  {
    value: "settings" as const,
    label: words.value.settings,
    icon: "i-lucide-sliders-horizontal",
  },
  {
    value: "hooks" as const,
    label: words.value.hooks,
    icon: "i-lucide-workflow",
  },
]);
const workspaces = computed(() => [
  {
    value: "global" as const,
    label: words.value.global,
    icon: "i-lucide-globe",
  },
  {
    value: project,
    label: project,
    icon: "i-lucide-folder-git-2",
  },
]);
const tabs = computed(() =>
  (["languages", "profile", "analyzers", "checks"] as const).map((value) => ({
    value,
    label: words.value[value],
  })),
);
const profiles = computed(() =>
  (
    [
      { value: "strict", hint: "strictHint" },
      { value: "recommended", hint: "recommendedHint" },
      { value: "custom", hint: "customHint" },
    ] as const
  ).map(({ value, hint }) => ({
    value,
    label: words.value[value],
    description: words.value[hint],
  })),
);
const previewTabs = computed(() => [
  { value: "configuration", label: words.value.configuration },
  { value: "hooks", label: words.value.hooks },
]);
const fields = computed(() => [
  { key: "file_timeout" as const, label: words.value.fileTimeout },
  { key: "project_timeout" as const, label: words.value.projectTimeout },
  { key: "stop_attempts" as const, label: words.value.attempts },
]);

function registration(name: (typeof events)[number]) {
  const compact = name === "SessionStart";
  const before =
    compact || name === "UserPromptSubmit" || name === "PreToolUse";
  const file = name.includes("ToolUse");
  const seconds = file ? draft.value.file_timeout : draft.value.project_timeout;
  const slots =
    workspace.value === "global" ? tools.length : draft.value.analyzers.length;
  return {
    ...(file ? { matcher: "^apply_patch$" } : {}),
    ...(compact ? { matcher: "^compact$" } : {}),
    hooks: [
      {
        type: "command",
        command: "codex-harness-" + (before ? "pre" : "post") + "-tool",
        timeout: compact ? 10 : seconds * slots + 30,
      },
    ] as const,
  };
}
function save(): void {
  saved[workspace.value] = structuredClone(toRaw(draft.value));
  notice.value = true;
}
function reset(): void {
  configurations[workspace.value] = structuredClone(defaults);
  notice.value = false;
}
function selectTool(id: Tool, enabled: boolean): void {
  const selected = draft.value.analyzers.filter(
    (item) =>
      item !== id &&
      !(
        enabled &&
        ["tsc", "vue-tsc"].includes(id) &&
        ["tsc", "vue-tsc"].includes(item)
      ),
  );
  draft.value.analyzers = enabled ? [...selected, id] : selected;
}
watch(
  draft,
  () => {
    notice.value = false;
  },
  { deep: true },
);
</script>

<template>
  <section
    id="quality-demo"
    class="@container/demo relative isolate min-w-0 text-left lg:translate-x-2 lg:-translate-y-1"
    aria-label="Codex Harness"
  >
    <div
      aria-hidden="true"
      class="pointer-events-none absolute inset-0 -z-10 hidden translate-x-3 translate-y-3 rounded-xl border border-default bg-muted/50 lg:block lg:rotate-1"
    />
    <div
      class="relative overflow-hidden rounded-xl border border-default bg-default shadow-xl shadow-neutral-950/5 dark:shadow-black/20"
    >
      <header
        class="flex min-h-14 flex-wrap items-center justify-between gap-3 border-b border-default px-4 py-2 sm:px-5"
      >
        <div class="flex items-center gap-2.5">
          <img src="/harness.svg" width="26" height="26" alt="" /><span
            class="text-sm font-semibold text-highlighted"
            >Codex Harness</span
          ><UBadge color="neutral" variant="subtle" size="sm"
            >v{{ version }}</UBadge
          >
        </div>
        <div class="flex items-center gap-2">
          <USelect
            v-model="workspace"
            :items="workspaces"
            :aria-label="words.workspace"
            variant="ghost"
            class="min-w-36"
            size="sm"
          /><UColorModeButton size="sm" />
        </div>
      </header>
      <div
        class="grid h-[500px] min-h-0 @min-[600px]/demo:grid-cols-[64px_minmax(0,1fr)] @min-[900px]/demo:grid-cols-[150px_minmax(0,1fr)]"
      >
        <aside
          class="flex min-w-0 flex-col border-b border-default bg-muted/25 @min-[600px]/demo:border-b-0 @min-[600px]/demo:border-r"
        >
          <nav
            :aria-label="words.workspace"
            class="flex gap-1 overflow-x-auto p-2 @min-[600px]/demo:flex-col"
          >
            <UButton
              v-for="item in sections"
              :key="item.value"
              :label="item.label"
              v-bind="{ title: item.label }"
              :ui="{
                label:
                  '@min-[600px]/demo:sr-only @min-[900px]/demo:not-sr-only',
              }"
              :icon="item.icon"
              :active="section === item.value"
              active-variant="soft"
              :variant="section === item.value ? 'soft' : 'ghost'"
              :color="section === item.value ? 'primary' : 'neutral'"
              :aria-current="section === item.value ? 'page' : undefined"
              class="shrink-0 justify-start px-3 py-2"
              @click="section = item.value"
            />
          </nav>
          <div
            class="mt-auto hidden items-center gap-2 border-t border-default p-4 text-xs text-muted @min-[900px]/demo:flex"
          >
            <UIcon
              name="i-lucide-hard-drive"
              class="size-4 text-primary"
            /><span>Local</span><span class="font-mono">v{{ version }}</span>
          </div>
        </aside>
        <div class="flex min-h-0 min-w-0 flex-col">
          <div
            class="flex items-center justify-between gap-3 border-b border-default px-4 py-4 sm:px-7"
          >
            <h2 class="text-sm font-semibold text-highlighted">
              {{ words[section] }}
            </h2>
            <span class="text-xs text-muted">{{ workspaceName }}</span>
          </div>
          <div class="min-h-0 min-w-0 grow overflow-y-auto px-4 py-4 sm:px-5">
            <div v-if="section === 'settings'" class="space-y-4">
              <div>
                <h3 class="text-lg font-semibold text-highlighted">
                  {{ workspaceName }}
                </h3>
                <p class="mt-1 text-xs text-muted">
                  {{
                    workspace === "global"
                      ? words.globalHint
                      : words.projectHint
                  }}
                </p>
              </div>
              <UTabs
                v-model="tab"
                :items="tabs"
                :content="false"
                variant="link"
                :ui="{
                  list: 'w-full justify-start overflow-x-auto',
                  trigger: 'shrink-0 grow-0 px-3 text-xs sm:text-sm',
                }"
              />
              <div v-if="tab === 'languages'" class="space-y-3">
                <p class="text-sm text-muted">{{ words.languageHint }}</p>
                <div class="grid gap-x-6 @min-[600px]/demo:grid-cols-2">
                  <div
                    v-for="language in languages"
                    :key="language.id"
                    class="flex items-center gap-3 border-b border-default py-3"
                  >
                    <UIcon
                      :name="language.icon"
                      class="size-6 shrink-0 text-muted"
                    />
                    <USwitch
                      :label="language.label"
                      :description="words.stack[language.id]"
                      :model-value="draft.languages.includes(language.id)"
                      class="min-w-0 grow"
                      :ui="{
                        root: 'flex-row-reverse justify-between gap-3',
                        wrapper: 'ms-0 me-auto',
                      }"
                      @update:model-value="
                        (enabled) => {
                          draft.languages = enabled
                            ? [...draft.languages, language.id]
                            : draft.languages.filter(
                                (id) => id !== language.id,
                              );
                        }
                      "
                    />
                  </div>
                </div>
              </div>
              <URadioGroup
                v-else-if="tab === 'profile'"
                v-model="draft.profile"
                :items="profiles"
                variant="table"
                :legend="words.profile"
                :ui="{ legend: 'sr-only' }"
              />
              <div v-else-if="tab === 'analyzers'" class="space-y-3">
                <div
                  class="flex flex-wrap justify-between gap-2 text-sm text-muted"
                >
                  <p>{{ words.analyzerHint }}</p>
                  <span>{{ draft.analyzers.length }} {{ words.selected }}</span>
                </div>
                <div class="grid gap-x-6 @min-[600px]/demo:grid-cols-2">
                  <USwitch
                    v-for="tool in tools"
                    :key="tool.id"
                    :label="tool.label"
                    :description="words.tools[tool.id]"
                    :model-value="draft.analyzers.includes(tool.id)"
                    class="border-b border-default py-3"
                    @update:model-value="
                      (enabled) => selectTool(tool.id, enabled)
                    "
                  />
                </div>
              </div>
              <div v-else class="divide-y divide-default">
                <UFormField
                  v-for="field in fields"
                  :key="field.key"
                  :label="field.label"
                  class="py-4"
                  :ui="{
                    root: 'grid items-center gap-3 sm:grid-cols-[1fr_auto]',
                    container: 'mt-0',
                  }"
                  ><UInputNumber
                    :model-value="draft[field.key]"
                    :min="1"
                    class="w-36"
                    :aria-label="field.label"
                    @update:model-value="
                      draft[field.key] = $event ?? current[field.key]
                    "
                /></UFormField>
              </div>
            </div>
            <div v-else-if="section === 'hooks'" class="space-y-5">
              <p class="text-sm text-muted">{{ words.hookHint }}</p>
              <div
                class="grid gap-5 @min-[600px]/demo:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)]"
              >
                <div class="divide-y divide-default border-y border-default">
                  <button
                    v-for="name in events"
                    :key="name"
                    class="flex w-full items-center justify-between gap-2 px-3 py-4 text-left text-xs hover:bg-elevated focus-visible:outline-2 focus-visible:outline-primary sm:text-sm"
                    :class="event === name ? 'bg-primary/5' : ''"
                    :aria-pressed="event === name"
                    @click="event = name"
                  >
                    <span class="flex items-center gap-2"
                      ><UIcon
                        :name="
                          event === name
                            ? 'i-lucide-circle-dot'
                            : 'i-lucide-circle'
                        "
                        class="size-4 shrink-0"
                        :class="event === name ? 'text-primary' : 'text-dimmed'"
                      /><code>{{ name }}</code></span
                    ><UBadge
                      color="success"
                      variant="subtle"
                      size="sm"
                      icon="i-lucide-check"
                      ><span class="@max-[759px]/demo:sr-only">{{
                        words.registered
                      }}</span></UBadge
                    >
                  </button>
                </div>
                <div class="min-w-0 rounded-lg border border-default p-4">
                  <h3 class="font-mono text-sm font-semibold text-highlighted">
                    {{ event }}
                  </h3>
                  <p class="mt-2 text-sm leading-6 text-muted">
                    {{ words.purposes[event] }}
                  </p>
                  <dl class="mt-4 space-y-3 text-xs">
                    <div>
                      <dt class="mb-1 text-muted">{{ words.command }}</dt>
                      <dd
                        class="break-all rounded bg-muted px-3 py-2 font-mono"
                      >
                        {{ handler.command }}
                      </dd>
                    </div>
                    <div class="flex justify-between gap-3">
                      <dt class="text-muted">{{ words.timeout }}</dt>
                      <dd class="font-mono">{{ handler.timeout }} s</dd>
                    </div>
                    <div
                      v-if="selectedHook.matcher"
                      class="flex justify-between gap-3"
                    >
                      <dt class="text-muted">matcher</dt>
                      <dd class="font-mono">{{ selectedHook.matcher }}</dd>
                    </div>
                  </dl>
                </div>
              </div>
              <div class="flex items-start gap-2 text-xs leading-5 text-muted">
                <UIcon
                  name="i-lucide-shield-question-mark"
                  class="mt-0.5 size-4 shrink-0"
                />
                <p>
                  <span class="font-medium text-default"
                    >{{ words.trust }}.</span
                  >
                  {{ words.trustHint }}
                </p>
              </div>
            </div>
            <div v-else class="space-y-6">
              <div class="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h3 class="text-lg font-semibold text-highlighted">
                    {{ workspaceName }}
                  </h3>
                  <p class="mt-1 text-xs text-muted">{{ words.current }}</p>
                </div>
                <UButton
                  icon="i-lucide-sliders-horizontal"
                  :label="words.openSettings"
                  size="sm"
                  @click="section = 'settings'"
                />
              </div>
              <dl class="grid gap-4 rounded-lg bg-muted/50 p-4 sm:grid-cols-3">
                <div>
                  <dt class="text-xs text-muted">{{ words.profile }}</dt>
                  <dd class="mt-1 text-sm font-medium text-highlighted">
                    {{ words[current.profile] }}
                  </dd>
                </div>
                <div>
                  <dt class="text-xs text-muted">{{ words.analyzers }}</dt>
                  <dd class="mt-1 text-sm font-medium text-highlighted">
                    {{ current.analyzers.length }}
                  </dd>
                </div>
                <div>
                  <dt class="text-xs text-muted">{{ words.hooks }}</dt>
                  <dd class="mt-1 text-sm font-medium text-primary">
                    {{ events.length }} / {{ events.length }}
                  </dd>
                </div>
              </dl>
              <div class="flex flex-wrap gap-2">
                <UBadge
                  v-for="language in languages.filter((item) =>
                    current.languages.includes(item.id),
                  )"
                  :key="language.id"
                  :icon="language.icon"
                  color="neutral"
                  variant="subtle"
                  >{{ language.label }}</UBadge
                >
              </div>
              <div class="grid gap-6 lg:grid-cols-2">
                <div>
                  <h4 class="mb-2 text-sm font-medium">
                    {{ words.analyzers }}
                  </h4>
                  <ul class="divide-y divide-default border-t border-default">
                    <li
                      v-for="tool in tools.filter((item) =>
                        current.analyzers.includes(item.id),
                      )"
                      :key="tool.id"
                      class="py-2.5 text-sm"
                    >
                      {{ tool.label }}
                    </li>
                  </ul>
                </div>
                <div>
                  <h4 class="mb-2 text-sm font-medium">{{ words.hooks }}</h4>
                  <button
                    v-for="name in events"
                    :key="name"
                    class="flex w-full justify-between gap-2 border-t border-default py-2.5 text-left text-xs hover:text-primary focus-visible:outline-2 focus-visible:outline-primary"
                    @click="
                      event = name;
                      section = 'hooks';
                    "
                  >
                    <code>{{ name }}</code><UIcon
                      name="i-lucide-check"
                      class="size-4 text-primary"
                    />
                  </button>
                  <p class="mt-3 text-xs text-muted">{{ words.trust }}</p>
                </div>
              </div>
            </div>
          </div>
          <footer
            class="flex flex-wrap items-center justify-between gap-3 border-t border-default px-4 py-3 sm:px-7"
          >
            <span
              class="min-h-5 text-xs"
              :class="dirty ? 'text-warning' : 'text-primary'"
              role="status"
              aria-live="polite"
              ><span v-if="dirty" class="inline-flex items-center gap-1.5"
                ><span class="size-1.5 rounded-full bg-warning" />{{
                  words.unsaved
                }}</span
              ><span v-else-if="notice" class="inline-flex items-center gap-1.5"
                ><UIcon name="i-lucide-check" class="size-3.5" />{{
                  words.saved
                }}</span
              ></span
            >
            <div class="flex flex-wrap items-center gap-2">
              <UButton
                :label="words.reset"
                variant="ghost"
                color="neutral"
                size="sm"
                @click="reset"
              /><UButton
                :label="words.preview"
                icon="i-lucide-file-diff"
                variant="outline"
                color="neutral"
                size="sm"
                @click="preview = true"
              /><UButton
                v-if="section === 'settings'"
                :label="words.save"
                icon="i-lucide-check"
                :disabled="!dirty || !valid"
                size="sm"
                @click="save"
              />
            </div>
          </footer>
        </div>
      </div>
    </div>
    <UModal
      v-model:open="preview"
      :title="words.preview"
      :description="filename"
      :ui="{ content: 'sm:max-w-2xl' }"
      ><template #body
        ><div class="space-y-4">
          <div class="flex flex-wrap gap-1.5">
            <UBadge
              v-for="field in changedFields"
              :key="field"
              color="warning"
              variant="subtle"
              class="font-mono"
              >{{ field }}</UBadge><span
              v-if="!dirty"
              class="text-xs text-muted"
              >{{ words.noChanges }}</span
            >
          </div>
          <UTabs v-model="previewTab" :items="previewTabs" :content="false" />
          <pre
            class="max-h-[50dvh] overflow-auto rounded-lg bg-muted p-4 text-xs leading-6 text-highlighted"
          ><code>{{ previewTab === 'hooks' ? hookText : configText }}</code></pre>
        </div></template
      ></UModal
    >
  </section>
</template>
