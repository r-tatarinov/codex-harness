<script setup lang="ts">
import { computed, onMounted, watch } from "vue";
import { useColorMode } from "@vueuse/core";
import { en, ru } from "@nuxt/ui/locale";
import { useRouter } from "vue-router";
import { canOpenPage } from "./navigation";
import { connection } from "./api";
import {
  connect,
  dirty,
  discardPrompt,
  editDraft,
  initialPage,
  launchAtRoot,
  pendingRoute,
  state,
} from "./app";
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

router.beforeEach((next, from) => {
  if (!ready.value) return true;
  if (!canOpenPage(next.name, state.project.selected)) return "/projects";
  if (phase.value === "running") {
    if (state.operation.global_scope)
      return next.name === "global" || "/global";
    return (
      (next.path === "/installation" && next.query.step === "installation") ||
      "/installation?step=installation"
    );
  }
  if (dirty.value && (next.name === "global") !== (from.name === "global")) {
    pendingRoute.value = next.fullPath;
    discardPrompt.value = "discard";
    return false;
  }
  return true;
});

router.beforeResolve(async (next, from) => {
  if (
    from.name === "global" &&
    next.name !== "global" &&
    ready.value &&
    state.draft.global_scope
  )
    await editDraft(state.project.draft);
});

watch(phase, async (status, previous) => {
  if (ready.value && state.operation.global_scope) return;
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
  if (
    !previous &&
    (launchAtRoot || !state.project.selected) &&
    phase.value !== "running"
  )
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
