<script setup lang="ts">
import { computed } from "vue";
import { refreshCatalog, savedDraft, sharedPython, state } from "../app";
import { t } from "../i18n";
import { purpose, stackNames } from "../selection";
import type { Analyzer } from "../types";
import PythonToolFields from "./PythonToolFields.vue";

const props = defineProps<{ tools?: Analyzer[] }>();
const chosen = computed(() => state.draft.settings.analyzers);
const tools = computed(
  () =>
    props.tools ??
    state.catalog.analyzers.filter(
      (tool) => tool.applicable || chosen.value.includes(tool.id),
    ),
);

function conflicts(tool: Analyzer): string[] {
  return tool.conflicts.filter((id) => chosen.value.includes(id));
}

function incompatible(tool: Analyzer): boolean {
  if (chosen.value.includes(tool.id)) return false;
  return !tool.applicable || !!conflicts(tool).length;
}

async function toggle(tool: Analyzer): Promise<void> {
  if (incompatible(tool) || state.busy) return;
  state.automaticAnalyzers = false;
  state.draft.install_deps = false;
  state.draft.settings.analyzers = chosen.value.includes(tool.id)
    ? chosen.value.filter((id) => id !== tool.id)
    : [...chosen.value, tool.id];
  await refreshCatalog();
}

async function recommend(): Promise<void> {
  state.automaticAnalyzers = true;
  state.draft.install_deps = false;
  await refreshCatalog(true);
}
</script>

<template>
  <div class="space-y-3">
    <div class="flex flex-wrap items-center justify-between gap-2">
      <span class="text-sm text-muted" role="status">
        {{ t("wSelectedTools") }}
        <strong class="text-highlighted">{{ chosen.length }}</strong>
      </span>
      <UButton
        color="neutral"
        variant="ghost"
        icon="i-lucide-rotate-ccw"
        :label="t('wResetTools')"
        :disabled="state.busy"
        class="max-w-full"
        :ui="{ label: 'whitespace-normal text-start' }"
        @click="recommend"
      />
    </div>
    <div
      v-if="tools.length"
      class="divide-y divide-default border-y border-default"
    >
      <div v-for="tool in tools" :key="tool.id" class="space-y-2 py-4">
        <div class="flex flex-wrap items-start justify-between gap-x-4 gap-y-2">
          <UCheckbox
            :name="tool.id"
            :label="tool.name"
            :description="purpose(tool)"
            :model-value="chosen.includes(tool.id)"
            :disabled="state.busy || incompatible(tool)"
            @update:model-value="toggle(tool)"
          >
            <template #label>
              <span class="flex flex-wrap items-center gap-2">
                <span class="font-semibold text-highlighted">{{
                  tool.name
                }}</span>
                <span
                  v-if="tool.version && !state.draft.global_scope"
                  class="font-mono text-xs font-normal text-muted"
                  >{{ tool.version }}</span
                >
                <UBadge
                  v-if="tool.recommended"
                  size="sm"
                  color="neutral"
                  variant="subtle"
                >
                  {{ t("recommended") }}
                </UBadge>
                <UBadge
                  v-if="
                    (state.draft.global_scope
                      ? state.project.global_enabled
                      : state.project.configured) &&
                    savedDraft.settings.analyzers.includes(tool.id)
                  "
                  size="sm"
                  variant="subtle"
                >
                  {{ t("active") }}
                </UBadge>
              </span>
            </template>
          </UCheckbox>
          <UBadge
            v-if="!state.draft.global_scope"
            variant="soft"
            :icon="
              tool.available ? 'i-lucide-check' : 'i-lucide-triangle-alert'
            "
            :color="tool.available ? 'success' : 'warning'"
            class="max-sm:ms-6"
          >
            {{ tool.available ? t("available") : t("missing") }}
          </UBadge>
        </div>
        <p v-if="!tool.applicable" class="ms-6 text-sm text-warning">
          {{ t("wStackMismatch") }}
        </p>
        <p v-if="conflicts(tool).length" class="ms-6 text-sm text-warning">
          {{ t("wToolConflict") }} {{ conflicts(tool).join(", ") }}
        </p>
        <UCollapsible class="ms-6">
          <template #default="{ open }">
            <UButton
              :aria-label="
                tool.name +
                ' · ' +
                stackNames(tool.languages) +
                ' · ' +
                t('wDetails')
              "
              :trailing-icon="
                open ? 'i-lucide-chevron-up' : 'i-lucide-chevron-down'
              "
              :label="stackNames(tool.languages) + ' · ' + t('wDetails')"
              color="neutral"
              variant="link"
              size="sm"
              class="max-w-full p-0 text-muted"
              :ui="{ label: 'whitespace-normal text-start' }"
            />
          </template>
          <template #content>
            <div class="space-y-3 py-3 text-sm">
              <div v-if="!state.draft.global_scope" class="space-y-1">
                <h3 class="font-medium">{{ t("dependencies") }}</h3>
                <dl class="max-w-lg divide-y divide-default font-mono text-xs">
                  <div
                    v-for="(version, name) in tool.dependencies"
                    :key="name"
                    class="flex justify-between gap-2 py-1.5 wrap-anywhere"
                  >
                    <dt>{{ name }}</dt>
                    <dd>{{ version ?? "—" }}</dd>
                  </div>
                </dl>
              </div>
              <p
                v-if="!state.draft.global_scope && tool.missing.length"
                class="text-warning wrap-anywhere"
              >
                {{ t("missing") }} <code>{{ tool.missing.join(", ") }}</code>
              </p>
              <template v-if="props.tools && state.draft.python.tools[tool.id]">
                <UAlert
                  v-if="sharedPython"
                  icon="i-lucide-globe"
                  color="warning"
                  variant="soft"
                  :title="t('globalWarning')"
                />
                <PythonToolFields :name="tool.id" />
              </template>
              <div class="flex flex-wrap gap-2">
                <p v-if="!tool.has_rules" class="text-sm text-muted">
                  {{ t("wNativeRules") }}
                </p>
                <UButton
                  v-else
                  icon="i-lucide-list-checks"
                  :label="t('rules')"
                  color="neutral"
                  variant="outline"
                  :to="{
                    path: state.draft.global_scope ? '/global' : '/rules',
                    query: {
                      tab: state.draft.global_scope ? 'rules' : undefined,
                      analyzer: tool.id,
                      from: props.tools ? 'tools' : 'analyzers',
                    },
                  }"
                />
                <UButton
                  v-if="props.tools"
                  to="/settings"
                  icon="i-lucide-settings-2"
                  :label="t('settings')"
                  color="neutral"
                  variant="ghost"
                />
              </div>
            </div>
          </template>
        </UCollapsible>
      </div>
    </div>
    <p v-else class="text-sm text-muted">{{ t("noResults") }}</p>
    <p v-if="!chosen.length" class="text-sm text-error">{{ t("wNoTools") }}</p>
  </div>
</template>
