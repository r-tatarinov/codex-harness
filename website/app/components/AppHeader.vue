<script setup lang="ts">
import type { ContentNavigationItem } from "@nuxt/content";
const navigation = inject<Ref<ContentNavigationItem[]>>("navigation");
const { repository } = useAppConfig();
const { locale } = useI18n();
const localePath = useLocalePath();
const switchLocalePath = useSwitchLocalePath();
const logo = useRuntimeConfig().app.baseURL + "harness.svg";

await yieldToBrowser();
</script>
<template>
  <UHeader :ui="{ center: 'flex-1' }" :to="localePath('/')">
    <LazyUContentSearchButton
      :key="locale"
      hydrate-on-interaction
      :collapsed="false"
      class="w-full"
    />
    <template #title>
      <img :src="logo" class="size-7" width="28" height="28" alt="" />
      <span class="text-base sm:text-xl">Codex Harness</span>
    </template>
    <template #right>
      <LazyUContentSearchButton
        :key="locale"
        hydrate-on-interaction
        class="lg:hidden"
      />
      <UButton
        :to="switchLocalePath(locale === 'ru' ? 'en' : 'ru')"
        :locale="false"
        :aria-label="locale === 'ru' ? 'EN · English' : 'RU · Русский'"
        variant="ghost"
        color="neutral"
      >
        {{ locale === "ru" ? "EN" : "RU" }}
      </UButton>
      <LazyUColorModeButton hydrate-on-visible />
      <LazyUButton
        hydrate-on-visible
        icon="i-simple-icons-github"
        :to="repository"
        aria-label="GitHub"
        color="neutral"
        variant="ghost"
        class="hidden sm:inline-flex"
      />
    </template>
    <template #body>
      <UContentNavigation
        v-if="navigation"
        highlight
        :navigation="navigation"
      />
    </template>
  </UHeader>
</template>
