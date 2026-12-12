<script setup lang="ts">
import { computed } from "vue";
import { state } from "../app";
import { t } from "../i18n";

const props = defineProps<{ name: string }>();
const tool = computed(() => state.draft.python.tools[props.name]);
const display = computed(
  () =>
    state.catalog.analyzers.find(({ id }) => id === props.name)?.name ??
    props.name,
);
</script>

<template>
  <fieldset v-if="tool" class="grid items-center gap-3 md:grid-cols-[1fr_auto]">
    <legend class="mb-3 text-sm font-medium text-highlighted">
      {{ display }}
    </legend>
    <div class="space-y-3">
      <USwitch
        v-if="!state.draft.global_scope && !state.project.global_enabled"
        v-model="tool.enabled"
        :label="t('legacyEnabled')"
      />
      <USwitch v-model="tool.use_project_config" :label="t('useProject')" />
    </div>
    <UFormField :label="t('timeout')">
      <UInputNumber v-model="tool.timeout_seconds" :min="1" class="w-40" />
    </UFormField>
  </fieldset>
</template>
