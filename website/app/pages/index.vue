<script setup lang="ts">
defineOptions({ name: "LandingPage" });
const { locale } = useI18n();
const { data: page } = await useAsyncData("landing-" + locale.value, () =>
  queryCollection("landing")
    .path(locale.value === "ru" ? "/ru" : "/")
    .first(),
);
if (!page.value) throw createError({ status: 404, fatal: true });
useHead({ titleTemplate: "%s" });
usePageMetadata(page.value.title, page.value.description, true);
</script>
<template>
  <ContentRenderer
    v-if="page"
    :value="page"
    :prose="false"
    :components="{ a: 'prose-a', pre: 'prose-pre' }"
  />
</template>
