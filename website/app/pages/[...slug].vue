<script setup lang="ts">
defineOptions({ name: "DocumentationPage" });
import { withoutTrailingSlash } from "ufo";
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
    <UPageHeader
      :title="page.title"
      :description="page.description"
      :headline="russian ? 'Документация' : 'Documentation'"
    />
    <UPageBody>
      <ContentRenderer :value="page" />
      <USeparator v-if="surround?.length" />
      <UContentSurround :surround="surround" />
    </UPageBody>
    <template #right>
      <UContentToc
        :title="russian ? 'На этой странице' : 'On this page'"
        :links="page.body.toc?.links"
      >
        <template #bottom>
          <div class="hidden lg:block space-y-6">
            <USeparator type="dashed" /><UPageLinks
              :title="russian ? 'Исходники' : 'Source'"
              :links="links"
            />
          </div>
        </template>
      </UContentToc>
    </template>
  </UPage>
</template>
