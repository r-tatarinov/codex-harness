<script setup lang="ts">
defineOptions({ name: "ErrorPage" });
import type { NuxtError } from "#app";
defineProps<{ error: NuxtError }>();
useSeoMeta({ title: "Page not found · Codex Harness", robots: "noindex" });
</script>
<template>
  <UApp
    ><UError
      :error="error"
      description="Page not found / Страница не найдена"
      :clear="{ label: 'Codex Harness', to: '/' }" /><AppFooter
  /></UApp>
</template>
