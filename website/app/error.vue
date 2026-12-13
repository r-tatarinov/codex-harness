<script setup lang="ts">
import type { NuxtError } from "#app";

defineOptions({ name: "ErrorPage" });
defineProps<{ error: NuxtError }>();
const UError = defineAsyncComponent(() => import("#ui/components/Error.vue"));
useSeoMeta({ title: "Page not found · Codex Harness", robots: "noindex" });
</script>
<template>
  <UApp :toaster="null">
    <UError :error="error" :clear="{ label: 'Codex Harness', to: '/' }">
      <template v-if="error.statusCode === 404" #statusMessage>
        Page not found / Страница не найдена
      </template>
    </UError>
    <LazyAppFooter />
  </UApp>
</template>
