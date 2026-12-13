<script setup lang="ts">
const { locale } = useI18n();

const collection = computed(() => (locale.value === "ru" ? "ru" : "docs"));
const { data: navigation } = await useAsyncData(
  () => "navigation-" + locale.value,
  () =>
    queryCollectionNavigation(collection.value, ["icon"]).order(
      "position",
      "ASC",
    ),
  {
    transform(tree) {
      const ru = locale.value === "ru";
      const pages = ru ? (tree[0]?.children ?? []) : tree;
      return [
        {
          title: ru ? "Начало работы" : "Getting started",
          path: "setup",
          children: pages.slice(0, 2),
        },
        {
          title: ru ? "Проверки и настройки" : "Quality checks",
          path: "quality",
          children: pages.slice(2, 7),
        },
        {
          title: ru ? "Справка" : "Reference",
          path: "reference",
          children: pages.slice(7),
        },
      ];
    },
  },
);
const { open } = useContentSearch();
const {
  data: files,
  execute,
  status,
} = useLazyAsyncData(
  () => "search-" + locale.value,
  () => queryCollectionSearchSections(collection.value),
  { server: false, immediate: false },
);
watch(open, async (visible) => {
  if (visible && !files.value) await execute();
});
provide("navigation", navigation);
useHead(() => ({
  htmlAttrs: { lang: locale.value },
  meta: [{ name: "twitter:card", content: "summary_large_image" }],
}));
useSeoMeta({
  titleTemplate: "%s · Codex Harness",
  ogSiteName: "Codex Harness",
});
</script>

<template>
  <UApp>
    <NuxtLoadingIndicator />
    <AppHeader />
    <UMain
      ><NuxtLayout><NuxtPage /></NuxtLayout
    ></UMain>
    <AppFooter />
    <ClientOnly>
      <LazyUContentSearch
        :loading="status === 'pending'"
        :files="files"
        :navigation="navigation"
      />
    </ClientOnly>
  </UApp>
</template>
