<script setup lang="ts">
import type { ContentNavigationItem } from "@nuxt/content";
const navigation = inject<Ref<ContentNavigationItem[]>>("navigation");
const { repository } = useAppConfig();
const { locale, locales } = useI18n();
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
      <span class="max-[360px]:sr-only text-base sm:text-xl"
        >Codex Harness</span
      >
    </template>
    <template #right>
      <LazyUContentSearchButton
        :key="locale"
        hydrate-on-interaction
        class="lg:hidden"
      />
      <nav :aria-label="locale === 'ru' ? 'Язык' : 'Language'" class="flex">
        <LazyUButton
          v-for="{ code, name } in locales"
          :key="code"
          hydrate-on-interaction
          :to="switchLocalePath(code)"
          :locale="false"
          :aria-label="code.toUpperCase() + ' · ' + name"
          :aria-current="code === locale ? 'true' : undefined"
          :active="code === locale"
          active-variant="subtle"
          active-color="primary"
          variant="ghost"
          color="neutral"
          size="sm"
          class="px-1.5"
        >
          <span :lang="code">{{ code.toUpperCase() }}</span>
        </LazyUButton>
      </nav>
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
