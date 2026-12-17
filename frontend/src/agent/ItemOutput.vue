<script setup lang="ts">
import { onMounted, ref } from "vue";
import { request } from "../api";
import { t } from "../i18n";
import { thread } from "./chat";
import type { Item } from "./types";
const { item } = defineProps<{ item: Item }>();
const current = thread.value;
const output = ref<{ text: string; more: boolean }>();
const page = ref(0);
const loading = ref(false);
const error = ref("");
async function load(next: number): Promise<void> {
  if (loading.value) return;
  loading.value = true;
  error.value = "";
  try {
    output.value = await request("/threads/output", {
      thread: current,
      turn: item.turnId,
      item: item.id,
      page: next,
    });
    page.value = next;
  } catch (reason) {
    error.value = reason instanceof Error ? reason.message : t("requestFailed");
  } finally {
    loading.value = false;
  }
}
onMounted(() => load(0));
</script>
<template>
  <UAlert v-if="error" color="error" :title="error"
    ><template #actions
      ><UButton :label="t('retryChat')" @click="load(page)" /></template
  ></UAlert>
  <UProgress v-if="loading" size="xs" :aria-label="t('loading')" />
  <pre class="whitespace-pre-wrap overflow-auto max-h-[60dvh] mt-1 text-xs">{{
    output?.text
  }}</pre>
  <div class="mt-2 flex gap-2">
    <UButton
      size="xs"
      variant="outline"
      :disabled="!page || loading"
      @click="load(page - 1)"
      >{{ t("outputPrevious") }}</UButton
    >
    <UButton
      size="xs"
      variant="outline"
      :disabled="!output?.more || loading"
      @click="load(page + 1)"
      >{{ t("outputNext") }}</UButton
    >
  </div>
</template>
