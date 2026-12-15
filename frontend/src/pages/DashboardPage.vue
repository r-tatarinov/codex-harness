<script setup lang="ts">
import { computed } from "vue";
import { useRouter } from "vue-router";
import type { AlertProps, TableColumn } from "@nuxt/ui";
import { dirty, editDraft, reload, reviewPath, run, state } from "../app";
import { t } from "../i18n";
import { stackNames, appliedTools as tools } from "../selection";
import type { Analyzer } from "../types";
import CheckList from "../components/CheckList.vue";
import HookBadge from "../components/HookBadge.vue";

const router = useRouter();
const global = computed(() => state.project.draft.global_scope);
const settings = computed(() => state.project.draft.settings);
const setupLabel = computed(() => {
  if (state.project.configured) return t("changeSetup");
  return global.value ? t("enableGlobal") : t("configureProject");
});
const source = computed(() => {
  if (state.project.standalone) return t("standalone");
  return state.project.overrides.length ? t("overrides") : t("inherited");
});
const missing = computed(() => tools.value.filter((tool) => !tool.available));
const registered = computed(() =>
  state.hooks.filter((hook) => hook.registered),
);
const hookNotice = computed<AlertProps | null>(() => {
  if (state.hooks.some((hook) => hook.conflicts.length)) {
    return {
      color: "warning",
      icon: "i-lucide-shield-alert",
      title: t("hookProblem"),
      description: t("hookProblemHint"),
      actions: [{ label: t("hookRepair"), to: "/hooks" }],
    };
  }
  if (!state.project.configured && !registered.value.length) return null;
  if (state.hooks.every((hook) => hook.registered && !hook.repairable))
    return null;
  return {
    color: "neutral",
    icon: "i-lucide-git-compare",
    title: t("hookUpdates"),
    description: t("hookUpdatesHint"),
    actions: [{ label: t("review"), to: reviewPath }],
  };
});
const checks = computed(
  () => state.diagnostics?.checks ?? state.project.checks,
);
const issues = computed(() =>
  checks.value.filter((check) => check.status !== "PASS"),
);
const columns = computed<TableColumn<Analyzer>[]>(() => {
  const name = { accessorKey: "name", header: t("wTool") };
  if (global.value)
    return [name, { accessorKey: "languages", header: t("wTechnology") }];
  return [
    name,
    { accessorKey: "version", header: t("version") },
    { accessorKey: "available", header: t("status") },
  ];
});

async function inherit(): Promise<void> {
  const defaults = state.project.inherited;
  if (defaults && (await run(() => editDraft(defaults))))
    await router.push(reviewPath);
}
</script>

<template>
  <div class="mx-auto w-full max-w-6xl space-y-6">
    <header class="flex flex-wrap items-center justify-between gap-4">
      <div class="min-w-0 space-y-1">
        <div class="flex flex-wrap items-center gap-2">
          <h2 class="text-xl font-semibold text-highlighted wrap-anywhere">
            {{ global ? t("global") : state.project.name }}
          </h2>
          <UBadge
            variant="subtle"
            :color="state.project.configured ? 'neutral' : 'warning'"
          >
            {{
              state.project.configured ? t("wConfigured") : t("notConfigured")
            }}
          </UBadge>
          <UBadge color="neutral" variant="subtle"
            >v{{ state.project.version }}</UBadge
          >
          <UBadge v-if="state.project.inherited" variant="subtle">
            {{ source }}
          </UBadge>
        </div>
        <p v-if="global" class="max-w-prose text-sm text-muted">
          {{ state.project.configured ? t("globalHint") : t("globalSetup") }}
        </p>
        <code v-else class="text-sm text-muted wrap-anywhere">{{
          state.project.root
        }}</code>
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <UButton
          v-if="state.project.inherited && state.project.overrides.length"
          color="neutral"
          variant="outline"
          icon="i-lucide-undo-2"
          :label="t('restoreGlobal')"
          :disabled="state.busy || dirty"
          loading-auto
          @click="inherit"
        />
        <UButton
          color="neutral"
          variant="outline"
          icon="i-lucide-refresh-cw"
          :aria-label="t('refresh')"
          :disabled="state.busy"
          loading-auto
          @click="reload()"
        />
        <UButton
          icon="i-lucide-settings-2"
          :label="setupLabel"
          to="/settings"
        />
      </div>
    </header>

    <UAlert
      v-if="!state.project.configured && !global"
      icon="i-lucide-package-plus"
      color="neutral"
      variant="subtle"
      :title="t('wNew')"
      :description="t('setUpFirst')"
    />

    <UAlert
      v-if="state.project.inherited && state.project.standalone"
      color="warning"
      variant="subtle"
      icon="i-lucide-shield-alert"
      :title="t('standalone')"
      :description="t('standaloneHint')"
      :actions="[
        {
          label: t('review'),
          to: reviewPath,
          color: 'neutral',
          variant: 'outline',
        },
      ]"
    />
    <UAlert v-if="hookNotice" v-bind="hookNotice" variant="subtle" />
    <dl
      class="grid gap-4 rounded-lg bg-elevated/50 p-4 text-sm min-[360px]:grid-cols-2 xl:grid-cols-4"
    >
      <div class="space-y-1">
        <dt class="text-muted">{{ global ? t("scope") : t("wStack") }}</dt>
        <dd class="font-medium text-highlighted">
          {{
            global
              ? t("trustedScope")
              : stackNames(settings.languages) || t("disabled")
          }}
        </dd>
      </div>
      <div class="space-y-1">
        <dt class="text-muted">{{ t("profile") }}</dt>
        <dd>
          <ULink
            to="/profiles"
            class="inline-flex items-center gap-1 font-medium text-highlighted hover:text-primary"
          >
            {{ t(settings.profile) }} <UIcon name="i-lucide-arrow-up-right" />
          </ULink>
        </dd>
      </div>
      <div v-if="global" class="space-y-1">
        <dt class="text-muted">{{ t("wStack") }}</dt>
        <dd class="font-medium text-highlighted">
          {{ stackNames(settings.languages) }}
        </dd>
      </div>
      <div v-else class="space-y-1">
        <dt class="text-muted">{{ t("dependencies") }}</dt>
        <dd>
          <ULink
            to="/settings?tab=dependencies"
            class="inline-flex items-center gap-1 font-medium text-highlighted hover:text-primary"
          >
            <UIcon
              :name="
                missing.length
                  ? 'i-lucide-triangle-alert'
                  : 'i-lucide-circle-check'
              "
              :class="missing.length ? 'text-warning' : 'text-success'"
            />
            {{
              missing.length
                ? t("missing") + " (" + missing.length + ")"
                : t("ready")
            }}
          </ULink>
        </dd>
      </div>
      <div class="space-y-1">
        <dt class="text-muted">{{ t("policy") }}</dt>
        <dd class="flex items-center gap-2">
          <UBadge
            :color="state.policy.status === 'PASS' ? 'success' : 'warning'"
            variant="subtle"
            >{{ state.policy.status }}</UBadge
          >
          <UTooltip v-if="state.policy.digest" :text="state.policy.digest">
            <code class="text-xs">{{ state.policy.digest.slice(0, 12) }}</code>
          </UTooltip>
        </dd>
      </div>
    </dl>

    <UAlert
      v-if="state.policy.status === 'FAIL'"
      icon="i-lucide-shield-alert"
      color="warning"
      variant="subtle"
      :title="state.policy.detail"
      :description="t('policyHint')"
      class="wrap-anywhere"
      :actions="[
        {
          label: t('review'),
          to: reviewPath,
          color: 'neutral',
          variant: 'outline',
        },
      ]"
    />
    <UAlert
      v-if="missing.length || (global && state.savedCatalog.packages.length)"
      icon="i-lucide-package-x"
      color="warning"
      variant="subtle"
      :title="missing.map((tool) => tool.name).join(', ') || t('dependencies')"
      :description="global ? t('wSharedHelp') : t('dependenciesHint')"
      :actions="[
        { label: t('dependencies'), to: '/settings?tab=dependencies' },
      ]"
    />
    <div class="grid gap-7 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
      <section class="min-w-0 space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <h2 class="flex items-center gap-2 font-semibold text-highlighted">
            {{ state.project.configured ? t("analyzers") : t("proposedTools") }}
            <UBadge color="neutral" variant="soft">{{ tools.length }}</UBadge>
          </h2>
          <div class="flex items-center gap-1">
            <UButton
              color="neutral"
              size="sm"
              variant="ghost"
              icon="i-lucide-list-checks"
              :label="t('rules')"
              to="/rules"
            />
            <UButton
              color="neutral"
              size="sm"
              variant="outline"
              :label="t('configure')"
              to="/analyzers"
            />
          </div>
        </div>
        <UTable
          :data="tools"
          :columns="columns"
          :ui="{
            th: 'px-1 sm:px-2',
            td: 'px-1 py-3 whitespace-normal sm:px-2',
          }"
          :aria-label="t('analyzers')"
        >
          <template #name-cell="{ row }">
            <ULink
              v-if="row.original.has_rules"
              :to="{ path: '/rules', query: { analyzer: row.original.id } }"
              class="font-medium text-highlighted hover:text-primary"
              >{{ row.original.name }}</ULink
            >
            <span v-else class="font-medium text-highlighted">{{
              row.original.name
            }}</span>
          </template>
          <template #version-cell="{ row }">
            <code class="text-xs">{{ row.original.version ?? "—" }}</code>
          </template>
          <template #languages-cell="{ row }">
            <span class="text-muted">{{
              stackNames(row.original.languages)
            }}</span>
          </template>
          <template #available-cell="{ row }">
            <UBadge
              variant="soft"
              :color="row.original.available ? 'success' : 'warning'"
            >
              {{ row.original.available ? t("available") : t("missing") }}
            </UBadge>
          </template>
        </UTable>
      </section>

      <section class="space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <h2 class="flex items-center gap-2 font-semibold text-highlighted">
            {{ t("hooks") }}
            <UBadge color="neutral" variant="soft"
              >{{ registered.length }}/{{ state.hooks.length }}</UBadge
            >
          </h2>
          <UButton
            color="neutral"
            size="sm"
            variant="outline"
            :label="t('hookRepair')"
            to="/hooks"
          />
        </div>
        <ul class="divide-y divide-default text-sm">
          <li
            v-for="hook in state.hooks"
            :key="hook.event"
            class="flex flex-wrap items-center justify-between gap-1 py-2.5"
          >
            <code>{{ hook.event }}</code>
            <HookBadge :hook="hook" />
          </li>
        </ul>
        <p class="flex items-center gap-2 text-sm text-muted">
          <UIcon name="i-lucide-info" />{{ t("trust") }}
        </p>
      </section>
    </div>
    <section class="space-y-3 border-t border-default pt-5">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <h2 class="flex items-center gap-2 font-semibold text-highlighted">
          {{ t("latest") }}
          <UBadge v-if="state.diagnostics" variant="subtle" color="neutral">{{
            state.diagnostics.result
          }}</UBadge>
        </h2>
        <UButton
          color="neutral"
          variant="outline"
          icon="i-lucide-stethoscope"
          :label="t('runDoctor')"
          to="/diagnostics?doctor=run"
        />
      </div>
      <p v-if="!state.diagnostics" class="text-sm text-muted">
        {{ t("noReport") }}
      </p>
      <CheckList v-if="issues.length" :checks="issues" />
      <ULink
        v-if="state.diagnostics"
        to="/diagnostics"
        class="inline-flex items-center gap-1 text-sm"
      >
        {{ t("diagnostics") }} <UIcon name="i-lucide-arrow-right" />
      </ULink>
    </section>
  </div>
</template>
