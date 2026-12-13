<script setup lang="ts">
import { landingComponents } from "~/prose";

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
  <LazyContentRenderer
    v-if="page"
    hydrate-on-idle
    :value="page"
    :prose="false"
    :components="landingComponents"
  />
</template>
