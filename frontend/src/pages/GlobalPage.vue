<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { editDraft, previewChanges, run, state } from "../app";
import AnalyzerSelection from "../components/AnalyzerSelection.vue";
import InstallationPreview from "../components/InstallationPreview.vue";
import InstallationResult from "../components/InstallationResult.vue";
import ProfileChoice from "../components/ProfileChoice.vue";
import { t } from "../i18n";
import RulesPage from "./RulesPage.vue";
import SettingsPage from "./SettingsPage.vue";

const route = useRoute();
const router = useRouter();
const ready = ref(false);
const tabs = computed(() => [
  { value: "profile", label: t("profile"), icon: "i-lucide-layers" },
  { value: "analyzers", label: t("analyzers"), icon: "i-lucide-scan-search" },
  { value: "rules", label: t("rules"), icon: "i-lucide-list-checks" },
  { value: "settings", label: t("settings"), icon: "i-lucide-settings-2" },
]);
const tab = computed(() => String(route.query.tab ?? "profile"));
const result = computed(() => state.operation.global_scope);

async function show(value: string | number): Promise<void> {
  await router.replace({ path: "/global", query: { tab: value } });
}

async function edit(): Promise<void> {
  ready.value = await run(() => editDraft(state.project.global_draft));
}

onMounted(async () => {
  if (state.operation.status !== "running") await edit();
});

watch([tab, ready], async () => {
  if (ready.value && tab.value === "preview" && !result.value)
    await previewChanges();
});
</script>

<template>
  <div class="mx-auto w-full max-w-5xl space-y-5">
    <template v-if="result">
      <InstallationResult />
      <UButton
        v-if="state.operation.status !== 'running'"
        :label="t('global')"
        color="neutral"
        variant="outline"
        @click="show('profile').then(edit)"
      />
    </template>
    <template v-else-if="!ready || !state.draft.global_scope">
      <USkeleton v-if="state.busy" class="h-52" />
      <UButton v-else :label="t('open')" @click="edit" />
    </template>
    <template v-else-if="tab === 'preview'">
      <h2 class="text-xl font-semibold text-highlighted">{{ t("preview") }}</h2>
      <InstallationPreview
        v-if="state.preview"
        :key="state.preview.id"
        :plan="state.preview"
        @back="show('profile')"
      />
      <USkeleton v-else-if="state.busy" class="h-52" />
      <div v-else class="flex flex-wrap gap-2">
        <UButton
          :label="t('back')"
          color="neutral"
          variant="outline"
          @click="show('profile')"
        />
        <UButton :label="t('retry')" @click="previewChanges" />
      </div>
    </template>
    <template v-else>
      <header class="flex flex-wrap items-start justify-between gap-3">
        <div class="min-w-0 max-w-prose space-y-2">
          <div class="flex flex-wrap items-center gap-2">
            <h2 class="text-lg font-semibold text-highlighted">
              {{ t("trustedScope") }}
            </h2>
            <UBadge
              variant="subtle"
              :color="state.project.global_enabled ? 'success' : 'neutral'"
            >
              {{
                state.project.global_enabled ? t("enabled") : t("notConfigured")
              }}
            </UBadge>
          </div>
          <p class="text-sm text-muted">{{ t("globalHint") }}</p>
        </div>
        <UButton
          icon="i-lucide-git-compare"
          :label="
            state.project.global_enabled ? t('review') : t('enableGlobal')
          "
          :disabled="state.busy || !state.draft.settings.analyzers.length"
          @click="show('preview')"
        />
      </header>
      <UTabs
        class="hidden sm:flex"
        :model-value="tab"
        :items="tabs"
        variant="link"
        :content="false"
        @update:model-value="show"
      />
      <USelect
        class="w-full sm:hidden"
        :model-value="tab"
        :items="tabs"
        :aria-label="t('global')"
        @update:model-value="show"
      />
      <template v-if="tab === 'analyzers'">
        <p class="text-sm text-muted">{{ t("globalTools") }}</p>
        <AnalyzerSelection />
      </template>
      <RulesPage v-else-if="tab === 'rules'" />
      <SettingsPage v-else-if="tab === 'settings'" />
      <ProfileChoice v-else />
    </template>
  </div>
</template>
