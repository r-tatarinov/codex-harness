<script setup lang="ts">
import { computed, onMounted, ref, shallowRef, toRaw, watch } from "vue";
import { useRoute } from "vue-router";
import type { TableColumn } from "@nuxt/ui";
import { request } from "../api";
import { run, sharedPython, state } from "../app";
import RuleEditor from "../components/RuleEditor.vue";
import { t } from "../i18n";
import { setValue, summaryValue } from "../ruleValues";
import { stackNames, technologyFilters } from "../selection";
import type { Draft, Json, Rule } from "../types";

const route = useRoute();
const rules = shallowRef<Rule[]>([]);
const editor = shallowRef<Rule>();
const query = ref("");
const technology = ref("all");
const analyzer = ref("all");
const status = ref("all");
const page = ref(1);
const pageSize = 15;

const statuses = computed(() => [
  { value: "all", label: t("wAllStates") },
  { value: "enabled", label: t("enabled") },
  { value: "disabled", label: t("disabled") },
  { value: "modified", label: t("wChanged") },
  { value: "limits", label: t("wLimit") },
  { value: "readonly", label: t("wReadOnly") },
]);
const analyzers = computed(() => [
  { value: "all", label: t("wAllAnalyzers") },
  ...state.catalog.analyzers
    .filter((tool) => tool.has_rules)
    .map((tool) => ({
      value: tool.id,
      label: tool.name,
    })),
]);
const columns = computed<TableColumn<Rule>[]>(() => [
  { accessorKey: "code", header: t("wRule") },
  {
    accessorKey: "default",
    header: t("wDefault"),
    meta: {
      class: { th: "hidden w-1/5 lg:table-cell", td: "hidden lg:table-cell" },
    },
  },
  {
    accessorKey: "value",
    header: t("wCurrent"),
    meta: { class: { th: "w-1/4" } },
  },
  { id: "action", header: "", meta: { class: { th: "w-12" } } },
]);

function matchesStatus(rule: Rule): boolean {
  switch (status.value) {
    case "enabled":
      return rule.enabled;
    case "disabled":
      return !rule.enabled;
    case "modified":
      return rule.modified;
    case "limits":
      return rule.section === "limits";
    case "readonly":
      return rule.kind === "readonly";
    default:
      return true;
  }
}

const filtered = computed(() => {
  const match = query.value.trim().toLowerCase();
  return rules.value.filter(
    (rule) =>
      (analyzer.value === "all" || analyzer.value === rule.analyzer) &&
      (technology.value === "all" ||
        rule.languages.some((language) => language === technology.value)) &&
      matchesStatus(rule) &&
      [rule.code, rule.key, rule.analyzer, rule.description]
        .join(" ")
        .toLowerCase()
        .includes(match),
  );
});

const rows = computed(() =>
  filtered.value.slice((page.value - 1) * pageSize, page.value * pageSize),
);
const returning = computed(() => {
  if (route.query.from === "tools") return "/analyzers";
  if (route.query.from === "analyzers") return "/installation?step=analyzers";
  if (route.query.from === "profile") return "/installation?step=profile";
  return undefined;
});

watch(
  () => route.query.analyzer,
  (value) => {
    analyzer.value = typeof value === "string" ? value : "all";
  },
  { immediate: true },
);

watch([query, analyzer, technology, status], () => {
  page.value = 1;
});

async function load(): Promise<void> {
  await run(async () => {
    rules.value = await request("/rules", state.draft);
  });
}

async function commit(draft: Draft, reopen?: Rule): Promise<void> {
  await run(async () => {
    rules.value = await request("/rules", draft);
    state.draft = draft;
    editor.value = rules.value.find(
      (row) =>
        row.code === reopen?.code &&
        row.analyzer === reopen.analyzer &&
        row.section === reopen.section &&
        row.languages.join() === reopen.languages.join(),
    );
    page.value = Math.min(
      page.value,
      Math.max(1, Math.ceil(filtered.value.length / pageSize)),
    );
  });
}

async function update(value: Json): Promise<void> {
  if (!editor.value) return;
  const draft = structuredClone(toRaw(state.draft));
  setValue(draft, editor.value, value);
  await commit(draft);
}

async function customize(): Promise<void> {
  const draft = structuredClone(toRaw(state.draft));
  draft.settings.profile = "custom";
  await commit(draft, editor.value);
}

watch(
  () => state.draft,
  async () => {
    if (!state.busy) await load();
  },
  { flush: "sync" },
);
onMounted(load);
</script>

<template>
  <div class="mx-auto w-full max-w-6xl space-y-4">
    <div class="flex flex-wrap items-center gap-2">
      <UButton
        v-if="returning"
        :to="returning"
        icon="i-lucide-arrow-left"
        color="neutral"
        variant="outline"
        :label="
          returning === '/analyzers' ? t('analyzers') : t('wReturnWizard')
        "
      />
      <UButton
        icon="i-lucide-layers"
        :to="state.draft.global_scope ? '/global?tab=profile' : '/profiles'"
        variant="subtle"
        color="neutral"
        :label="t(state.draft.settings.profile)"
      />
      <span class="text-sm text-muted" role="status"
        >{{ t("rules") }} {{ filtered.length }} / {{ rules.length }}</span
      >
    </div>
    <div role="search" class="flex flex-wrap gap-2" spellcheck="false">
      <UInput
        v-model="query"
        :placeholder="t('wSearchRule')"
        :aria-label="t('wSearchRule')"
        name="rule"
        type="search"
        icon="i-lucide-search"
        class="min-w-52 grow"
      />
      <USelect
        v-model="analyzer"
        :aria-label="t('wTool')"
        :items="analyzers"
        class="min-w-32 grow sm:grow-0"
      />
      <USelect
        v-model="technology"
        :aria-label="t('wTechnology')"
        :items="technologyFilters"
        class="min-w-32 grow sm:grow-0"
      />
      <USelect
        v-model="status"
        :aria-label="t('status')"
        :items="statuses"
        class="min-w-32 grow sm:grow-0"
      />
    </div>
    <UButton
      v-if="state.error && !editor"
      :label="t('retry')"
      variant="outline"
      @click="load"
    />
    <UTable
      sticky="header"
      :caption="t('rules')"
      :data="rows"
      :columns="columns"
      :loading="state.busy"
      :empty="t('noResults')"
      class="max-h-[65dvh]"
      :ui="{
        base: 'table-fixed',
        th: 'px-2 whitespace-normal wrap-anywhere',
        td: 'py-3 px-2 whitespace-normal',
        caption: 'sr-only',
      }"
    >
      <template #code-cell="{ row }">
        <UButton
          class="max-w-full p-0 text-start font-mono text-sm text-highlighted"
          :ui="{ label: 'whitespace-normal wrap-anywhere' }"
          color="neutral"
          variant="link"
          :label="row.original.code"
          @click="editor = row.original"
        />
        <p
          v-if="row.original.description"
          class="text-xs text-muted wrap-anywhere"
        >
          {{ row.original.description }}
        </p>
        <p class="text-xs text-muted wrap-anywhere">
          {{ row.original.analyzer }} · {{ stackNames(row.original.languages) }}
        </p>
        <div class="flex flex-wrap gap-1">
          <UBadge
            v-if="
              state.draft.global_scope ||
              (row.original.scope === 'python' && sharedPython)
            "
            size="sm"
            color="neutral"
            variant="subtle"
            >{{ t("wGlobal") }}</UBadge
          >
          <UBadge v-if="row.original.modified" size="sm" variant="subtle">{{
            t("wChanged")
          }}</UBadge>
          <UBadge
            v-if="!row.original.enabled && !row.original.inherits_when_off"
            size="sm"
            color="neutral"
            variant="soft"
            >{{ t("disabled") }}</UBadge
          >
        </div>
      </template>
      <template #default-cell="{ row }">
        <code class="line-clamp-2 text-xs text-muted wrap-anywhere">{{
          summaryValue(row.original, row.original.default)
        }}</code>
      </template>
      <template #value-cell="{ row }">
        <code class="line-clamp-2 text-xs text-highlighted wrap-anywhere">{{
          summaryValue(row.original, row.original.value)
        }}</code>
      </template>
      <template #action-cell="{ row }">
        <UButton
          :icon="
            row.original.kind === 'readonly'
              ? 'i-lucide-eye'
              : 'i-lucide-pencil'
          "
          :aria-label="
            (row.original.kind === 'readonly' ? t('open') : t('edit')) +
            ' ' +
            row.original.code
          "
          color="neutral"
          variant="ghost"
          @click="editor = row.original"
        />
      </template>
    </UTable>
    <UPagination
      v-if="filtered.length > pageSize"
      v-model:page="page"
      :items-per-page="pageSize"
      :total="filtered.length"
      :sibling-count="1"
      :show-edges="false"
      size="sm"
      class="flex justify-center"
    />
    <RuleEditor
      v-if="editor"
      :key="state.draft.settings.profile"
      :rule="editor"
      @close="editor = undefined"
      @save="update"
      @customize="customize"
    />
  </div>
</template>
