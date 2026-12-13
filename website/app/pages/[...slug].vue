<script setup lang="ts">
import { withoutTrailingSlash } from "ufo";
import { hydrateOnVisible } from "vue";
import { articleComponents } from "~/prose";

defineOptions({ name: "DocumentationPage" });
definePageMeta({ layout: "docs" });
const { locale } = useI18n();
const russian = locale.value === "ru";
const collection = russian ? "ru" : "docs";
const routePath = withoutTrailingSlash(useRoute().path);
const { repository } = useAppConfig();
const { data: page } = await useAsyncData(routePath, () =>
  queryCollection(collection).path(routePath).first(),
);
if (!page.value) throw createError({ status: 404, fatal: true });
const { data: surround } = await useAsyncData(routePath + "-surround", () =>
  queryCollectionItemSurroundings(collection, routePath, {
    fields: ["description"],
  }).order("position", "ASC"),
);
usePageMetadata(page.value.title, page.value.description);

if (import.meta.client && "scheduler" in window && "yield" in window.scheduler)
  await window.scheduler.yield();

const UPageLinks = defineAsyncComponent({
  loader: () => import("#ui/components/PageLinks.vue"),
  hydrate: hydrateOnVisible(),
});
const UContentSurround = defineAsyncComponent({
  loader: () => import("#ui/components/content/ContentSurround.vue"),
  hydrate: hydrateOnVisible(),
});
const sections = computed(() => {
  const body = page.value?.body;
  if (!body) return [];
  const groups: (typeof body.value)[] = [];
  for (const node of body.value) {
    if (!groups.length || node[0] === "h2" || node[0] === "h3") groups.push([]);
    groups[groups.length - 1]?.push(node);
  }
  return groups.map((value) => ({ ...page.value, body: { ...body, value } }));
});
const links = [
  {
    icon: "i-lucide-external-link",
    label: russian ? "Открыть на GitHub" : "View on GitHub",
    to:
      routePath === "/glossary"
        ? repository + "/blob/master/GLOSSARY.md"
        : repository + "/blob/master/docs" + routePath + ".md",
    target: "_blank",
  },
  {
    icon: "i-simple-icons-markdown",
    label: russian ? "Открыть Markdown" : "Open as Markdown",
    to: useRuntimeConfig().public.domain + "raw" + routePath + ".md",
    target: "_blank",
  },
];
</script>
<template>
  <UPage v-if="page">
    <template #left>
      <UContentToc
        class="lg:order-last"
        :title="russian ? 'На этой странице' : 'On this page'"
        :links="page.body.toc?.links ?? []"
      >
        <template #bottom>
          <div class="hidden lg:block space-y-6">
            <USeparator type="dashed" />
            <UPageLinks
              :title="russian ? 'Исходники' : 'Source'"
              :links="links"
            />
          </div>
        </template>
      </UContentToc>
    </template>
    <UPageHeader
      :title="page.title"
      :description="page.description"
      :headline="russian ? 'Документация' : 'Documentation'"
    />
    <UPageBody>
      <div>
        <LazyContentRenderer
          v-for="(section, index) in sections"
          :key="index"
          :hydrate-on-visible="{ rootMargin: '320px' }"
          :value="section"
          :components="articleComponents"
        />
      </div>
      <USeparator v-if="surround?.length" />
      <UContentSurround v-if="surround?.length" :surround="surround" />
    </UPageBody>
  </UPage>
</template>
