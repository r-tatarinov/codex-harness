<script setup lang="ts">
import publicSans from "@fontsource-variable/public-sans/files/public-sans-latin-wght-normal.woff2?url";

const { locale } = useI18n();
if (import.meta.server) {
  const { baseURL } = useRuntimeConfig().app;
  const fonts = [publicSans];
  if (locale.value === "ru")
    fonts.push(
      baseURL + "fonts/noto-400.woff",
      baseURL + "fonts/noto-700.woff",
    );
  useHead({
    link: fonts.map((href) => ({
      rel: "preload",
      as: "font",
      href,
      crossorigin: "anonymous" as const,
    })),
  });
}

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

if (import.meta.client) await yieldToBrowser();

const { open } = useContentSearch();
const UContentSearch = defineAsyncComponent(
  () => import("#ui/components/content/ContentSearch.vue"),
);
const searchMounted = ref(false);
const stopSearchShortcut = defineShortcuts({
  meta_k: { usingInput: true, handler: () => (open.value = true) },
});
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
  if (!visible) return;
  stopSearchShortcut();
  searchMounted.value = true;
  if (!files.value) await execute();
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
  <UApp :toaster="null">
    <NuxtLoadingIndicator />
    <LazyAppHeader hydrate-on-visible />
    <UMain>
      <NuxtLayout>
        <NuxtPage />
      </NuxtLayout>
    </UMain>
    <LazyAppFooter :key="locale" hydrate-on-visible />

    <UContentSearch
      v-if="searchMounted"
      :loading="status === 'pending'"
      :files="files ?? []"
      :navigation="navigation ?? []"
    />
  </UApp>
</template>
