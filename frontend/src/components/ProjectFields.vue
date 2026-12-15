<script setup lang="ts">
import { computed, ref, toRaw } from "vue";
import { state, sharedPython } from "../app";
import { t } from "../i18n";
const settings = computed(() => state.draft.settings);
const resetOpen = ref(false);
function restore(): void {
  const base = state.project.inherited?.python ?? state.project.defaults;
  state.draft.python = structuredClone(toRaw(base));
  resetOpen.value = false;
}
</script>
<template>
  <div class="space-y-4">
    <div class="grid gap-4 sm:grid-cols-3">
      <UFormField :label="t('fileTimeout')" name="file_timeout">
        <UInputNumber v-model="settings.file_timeout" :min="1" class="w-full" />
      </UFormField>
      <UFormField :label="t('projectTimeout')" name="project_timeout">
        <UInputNumber
          v-model="settings.project_timeout"
          :min="1"
          class="w-full"
        />
      </UFormField>
      <UFormField :label="t('stopAttempts')" name="stop_attempts">
        <UInputNumber
          v-model="settings.stop_attempts"
          :min="1"
          class="w-full"
        />
      </UFormField>
    </div>
    <UFormField :label="t('exclusions')" name="exclude" :help="t('addEntry')">
      <UInputTags
        v-model="settings.exclude"
        add-on-blur
        class="w-full font-mono"
      />
    </UFormField>
    <UFormField
      v-if="!state.draft.global_scope"
      :label="t('policyFiles')"
      name="policy_files"
      :help="t('addEntry')"
    >
      <UInputTags
        v-model="settings.policy_files"
        add-on-blur
        class="w-full font-mono"
      />
    </UFormField>
    <h2 class="font-semibold text-highlighted">
      {{ sharedPython ? t("globalPython") : t("localPython") }}
    </h2>
    <UAlert
      v-if="sharedPython"
      color="warning"
      variant="subtle"
      :title="t('globalWarning')"
      :description="t('pythonHint')"
    />
    <UFormField :label="t('patchAttempts')">
      <UInputNumber
        v-model="state.draft.python.verification.max_attempts"
        :min="1"
      />
    </UFormField>
    <div class="flex flex-wrap items-center gap-2">
      <UButton
        to="/rules"
        icon="i-lucide-list-checks"
        :label="t('rules')"
        color="neutral"
        variant="outline"
      />
      <UButton
        icon="i-lucide-rotate-ccw"
        :label="t('restore')"
        color="neutral"
        variant="ghost"
        @click="resetOpen = true"
      />
    </div>
    <UModal
      v-model:open="resetOpen"
      :title="sharedPython ? t('restorePython') : t('inheritPython')"
      :description="sharedPython ? t('restorePythonHint') : t('overrideHint')"
    >
      <template #footer>
        <UButton
          :label="t('cancel')"
          color="neutral"
          variant="outline"
          @click="resetOpen = false"
        />
        <UButton :label="t('restore')" color="error" @click="restore" />
      </template>
    </UModal>
  </div>
</template>
