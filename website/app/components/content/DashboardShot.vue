<script setup lang="ts">
const { locale } = useI18n();
const image = computed(() => "/screenshots/dashboard-" + locale.value);
</script>
<template>
  <UColorModeImage
    :light="image + '-light.png'"
    :dark="image + '-dark.png'"
    :alt="
      locale === 'ru'
        ? 'Панель проекта с активными анализаторами и четырьмя хуками Codex'
        : 'Project dashboard with active analyzers and four registered Codex hooks'
    "
    width="2160"
    height="1122"
    loading="lazy"
    class="rounded-lg ring ring-default"
  />
</template>
