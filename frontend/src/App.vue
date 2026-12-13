<script setup lang="ts">
import { computed, onMounted, watch } from "vue";
import { useColorMode } from "@vueuse/core";
import { en, ru } from "@nuxt/ui/locale";
import { useRouter } from "vue-router";
import { connection } from "./api";
import { connect, initialPage, launchAtRoot, state } from "./app";
import { locale } from "./i18n";
import { checkUpdate } from "./pwa";
import ConnectionScreen from "./components/ConnectionScreen.vue";
import WorkspaceLayout from "./components/WorkspaceLayout.vue";

const router = useRouter();
const theme = useColorMode();
const ready = computed(() => connection.value === "ready");
const phase = computed(() => (ready.value ? state.operation.status : "idle"));

watch(
  locale,
  (language) => {
    document.documentElement.lang = language;
  },
  { immediate: true },
);

watch(
  theme,
  (mode) => {
    document
      .querySelector('meta[name="theme-color"]')
      ?.setAttribute("content", mode === "dark" ? "#18181b" : "#ffffff");
  },
  { immediate: true },
);

router.beforeEach(
  (next) =>
    phase.value !== "running" ||
    (next.path === "/installation" && next.query.step === "installation") ||
    "/installation?step=installation",
);

watch(phase, async (status, previous) => {
  if (status === "running") {
    await router.replace("/installation?step=installation");
  } else if (
    status === "completed" &&
    (previous === "running" ||
      router.currentRoute.value.query.step === "installation")
  ) {
    await router.replace("/installation?step=completion");
  }
});

watch(initialPage, async (path, previous) => {
  if (!previous && launchAtRoot && phase.value !== "running")
    await router.replace(path);
});

watch(connection, async (status, previous) => {
  if (status === "ready" && previous === "offline") await checkUpdate();
});

onMounted(async () => {
  await router.isReady();
  await connect();
});
</script>

<template>
  <UApp :locale="locale === 'ru' ? ru : en">
    <WorkspaceLayout v-if="ready" />
    <ConnectionScreen v-else />
  </UApp>
</template>
