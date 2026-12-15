<script setup lang="ts">
import { ref, onMounted } from "vue";
import { request } from "../api";
import { t } from "../i18n";
const { workspace } = defineProps<{ workspace: string }>();
const emit = defineEmits<{ change: [enabled: boolean] }>();
const enabled = ref(false);
const loading = ref(false);
const ready = ref(false);
const error = ref("");
async function update(value?: boolean): Promise<void> {
  if (loading.value || (value && !window.confirm(t("projectMemoryWarn"))))
    return;
  loading.value = true;
  error.value = "";
  try {
    const result = await request("/memory/workspace", {
      workspace,
      ...(value === undefined ? {} : { enabled: value }),
    });
    enabled.value = result.enabled;
    ready.value = true;
    emit("change", result.enabled);
  } catch (e) {
    error.value = e instanceof Error ? e.message : t("requestFailed");
  } finally {
    loading.value = false;
  }
}
onMounted(() => update());
</script>
<template>
  <USwitch
    :model-value="enabled"
    :label="t('projectMemory')"
    :description="t('projectMemoryHint')"
    :loading="loading"
    :disabled="!ready || loading"
    @update:model-value="update"
  />
  <p v-if="error" role="alert" class="text-sm text-error">
    {{ error }}
    <UButton size="xs" variant="outline" @click="update()">{{
      t("retry")
    }}</UButton>
  </p>
</template>
