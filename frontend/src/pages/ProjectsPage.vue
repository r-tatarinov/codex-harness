<script setup lang="ts">
import { onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import { request } from "../api";
import { state, dirty, editDraft, run, switchProject } from "../app";
import { t } from "../i18n";
import { stackNames } from "../selection";
import { launchCommand } from "../pwa";
import type { ProjectRef } from "../types";

const projects = ref<ProjectRef[]>([]);
const next = ref<ProjectRef>();
const router = useRouter();

onMounted(async () => {
  await run(async () => {
    projects.value = await request("/projects");
  });
});

async function select(): Promise<void> {
  const target = next.value;
  next.value = undefined;
  if (!target || !(await switchProject(target.id))) return;
  if (!state.project.configured) await router.replace("/installation");
}

async function inherit(): Promise<void> {
  const defaults = state.project.inherited;
  if (defaults && (await run(() => editDraft(defaults))))
    await router.push("/installation?step=preview");
}
</script>

<template>
  <div class="mx-auto w-full max-w-5xl space-y-6">
    <section
      v-if="state.project.selected"
      class="space-y-3 border-b border-default pb-5"
    >
      <div class="flex flex-wrap items-center gap-2">
        <h2 class="text-lg font-semibold text-highlighted wrap-anywhere">
          {{ state.project.name }}
        </h2>
        <UBadge
          v-if="state.project.global_enabled"
          color="neutral"
          variant="subtle"
        >
          {{ state.project.overrides.length ? t("overrides") : t("inherited") }}
        </UBadge>
      </div>
      <code class="block text-sm text-muted wrap-anywhere">{{
        state.project.root
      }}</code>
      <UAlert
        v-if="state.project.global_enabled && state.project.standalone"
        color="warning"
        variant="subtle"
        :title="t('standalone')"
        :description="t('standaloneHint')"
        :actions="[
          {
            label: t('review'),
            to: '/installation?step=preview',
            color: 'neutral',
            variant: 'outline',
          },
        ]"
      />
      <p v-else class="max-w-prose text-sm text-muted">
        {{ state.project.global_enabled ? t("overrideHint") : t("globalHint") }}
      </p>
      <p v-if="state.project.global_enabled" class="text-sm wrap-anywhere">
        {{ t(state.project.draft.settings.profile) }} ·
        {{ state.project.draft.settings.analyzers.join(", ") || t("wNoTools") }}
      </p>
      <p
        v-if="state.project.global_enabled && state.project.overrides.length"
        class="text-sm text-muted wrap-anywhere"
      >
        {{ t("overrides") }} ·
        <code>{{ state.project.overrides.join(", ") }}</code>
      </p>
      <div class="flex flex-wrap gap-2">
        <UButton
          v-if="state.project.global_enabled"
          icon="i-lucide-folder-cog"
          :label="t('editOverrides')"
          to="/installation?step=stack"
        />
        <UButton
          v-else
          icon="i-lucide-globe"
          :label="t('global')"
          to="/global"
        />
        <template v-if="state.project.global_enabled">
          <UButton
            v-for="name in ['analyzers', 'rules', 'settings'] as const"
            :key="name"
            color="neutral"
            variant="outline"
            :label="t(name)"
            :to="'/' + name"
          />
        </template>
        <UButton
          v-if="state.project.global_enabled && state.project.overrides.length"
          color="neutral"
          variant="outline"
          icon="i-lucide-undo-2"
          :label="t('restoreGlobal')"
          :disabled="state.busy || dirty"
          @click="inherit"
        />
        <UButton
          color="neutral"
          variant="ghost"
          :label="t('dashboard')"
          to="/dashboard"
        />
      </div>
    </section>
    <section class="space-y-2">
      <h2 class="font-semibold text-highlighted">
        {{ state.project.global_enabled ? t("projects") : t("recent") }}
      </h2>
      <p class="text-sm text-muted">
        {{ state.project.global_enabled ? t("trustedList") : t("recentHint") }}
      </p>
      <USkeleton v-if="state.busy" class="h-16 w-full" />
      <ul v-else class="divide-y divide-default">
        <li
          v-for="project in projects"
          :key="project.id"
          class="flex flex-wrap items-center justify-between gap-3 py-4"
        >
          <div class="min-w-0">
            <h3 class="font-medium text-highlighted wrap-anywhere">
              {{ project.name }}
            </h3>
            <code class="text-sm text-muted wrap-anywhere">{{
              project.root
            }}</code>
            <p
              v-if="
                project.id === state.project.id && state.project.detected.length
              "
              class="mt-1 text-sm"
            >
              {{ t("wAutoDetected") }} ·
              {{ stackNames(state.project.detected) }}
            </p>
          </div>
          <UBadge
            v-if="project.id === state.project.id"
            variant="subtle"
            icon="i-lucide-check"
            >{{ t("active") }}</UBadge
          >
          <UButton
            v-else
            color="neutral"
            variant="outline"
            :label="t('switchTo')"
            :aria-label="t('switchTo') + ' ' + project.name"
            @click="next = project"
          />
        </li>
      </ul>
    </section>
    <section class="space-y-3 border-t border-default pt-6">
      <h2 class="font-semibold text-highlighted">{{ t("addProject") }}</h2>
      <p class="text-sm text-muted">{{ t("addHint") }}</p>
      <code class="block rounded-md bg-elevated p-3 text-sm wrap-anywhere"
        >{{ launchCommand }} --cwd /path/to/project</code
      >
      <p class="text-sm text-muted">{{ t("trustedProject") }}</p>
    </section>
    <UModal
      :open="!!next"
      :title="t('switchTo')"
      :description="t('switchHint')"
      @update:open="next = undefined"
    >
      <template #body>
        <code class="text-sm wrap-anywhere">{{ next?.root }}</code>
        <UAlert
          v-if="dirty"
          color="warning"
          variant="subtle"
          :title="t('discardAsk')"
          class="mt-3"
        />
      </template>
      <template #footer>
        <UButton
          color="neutral"
          variant="outline"
          :label="t('cancel')"
          @click="next = undefined"
        />
        <UButton :label="t('switchTo')" @click="select" />
      </template>
    </UModal>
  </div>
</template>
