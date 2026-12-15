<script setup lang="ts">
const { locale } = useI18n();
const mode = useColorMode();
const image = computed(() => "/screenshots/agent-" + locale.value);
</script>
<template>
  <figure class="relative min-w-0">
    <a
      :href="image + (mode.value === 'dark' ? '-dark.png' : '-light.png')"
      class="block cursor-zoom-in rounded-lg ring ring-default focus-visible:outline-2 focus-visible:outline-primary"
    >
      <UColorModeImage
        :light="image + '-light.png'"
        :dark="image + '-dark.png'"
        :alt="
          locale === 'ru'
            ? 'Увеличить снимок чата с новым предупреждением Ruff в shipping.py и прежним в catalog.py'
            : 'Enlarge the chat showing a new Ruff warning in shipping.py and an existing one in catalog.py'
        "
        width="1944"
        height="1194"
        loading="lazy"
        fetchpriority="high"
        class="w-full rounded-lg"
      />
    </a>
    <figcaption class="mt-3 text-center text-sm text-muted">
      {{
        locale === "ru"
          ? "В демопроекте Ruff нашёл два лишних импорта. Новое предупреждение только в shipping.py."
          : "Ruff found two unused imports in this demo. Only the warning in shipping.py is new."
      }}
    </figcaption>
  </figure>
</template>
