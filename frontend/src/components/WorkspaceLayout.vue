<script setup lang="ts">
import { computed, ref, watch, watchEffect } from "vue";
import { useRoute, useRouter } from "vue-router";
import {
  dirty,
  loadWorkspaces,
  discardChanges,
  discardPrompt,
  reload,
  reviewPath,
  state,
  switchWorkspace,
  workspaceName,
} from "../app";
import { locale, t } from "../i18n";
import { menu, pages } from "../navigation";
import { updateApp, updateAvailable } from "../pwa";
import {
  attempt,
  confirmChatReset,
  info,
  list,
  resetChat,
} from "../agent/chat";
import ConnectProject from "./ConnectProject.vue";
import ChatHistory from "../agent/ChatHistory.vue";
import WorkspacePicker from "./WorkspacePicker.vue";

watch(() => state.project.id, resetChat, { flush: "sync" });
const route = useRoute();
const router = useRouter();
const open = ref(false);
const pendingWorkspace = ref("");
const adding = ref<"chat" | "workspace">();
const discardOpen = computed({
  get: () => !!discardPrompt.value,
  set: (open) => {
    if (!open) {
      discardPrompt.value = undefined;
      pendingWorkspace.value = "";
    }
  },
});
const content = ref<HTMLElement>();
const title = computed(() =>
  t(pages.find((page) => page.title === route.name)?.title ?? "dashboard"),
);
function navigation(compact: boolean) {
  const groups = compact
    ? [menu.activity, menu.preferences]
    : Object.values(menu);
  return groups.map((group) =>
    group
      .filter(
        ({ title }) =>
          (title !== "billing" || state.project.id === "global") &&
          (title !== "chat" || !compact),
      )
      .map(({ title, icon }) => ({
        label: t(title),
        icon,
        to: "/" + title,
        onSelect: () => {
          open.value = false;
        },
      })),
  );
}
const groups = computed(() => {
  const sections = {
    id: "sections",
    label: t("navigation"),
    items: navigation(false).flat(),
  };
  const actions = [
    {
      label: t("runDoctor"),
      icon: "i-lucide-stethoscope",
      to: "/diagnostics?doctor=run",
    },
    {
      label: t("review"),
      icon: "i-lucide-git-compare",
      to: reviewPath,
    },
    {
      label: t("dependencies"),
      icon: "i-lucide-package-check",
      to: "/settings?tab=dependencies",
    },
  ];
  return [
    sections,
    {
      id: "actions",
      label: t("actions"),
      items: actions,
    },
  ];
});

function focusContent(): void {
  if (!content.value?.contains(document.activeElement)) content.value?.focus();
  content.value?.parentElement?.scrollTo(0, 0);
}

watchEffect(() => {
  document.title =
    title.value + " · " + workspaceName.value + " · Codex Harness";
});

watch(
  [() => route.fullPath, () => state.project.id],
  () => {
    open.value = false;
    focusContent();
  },
  { flush: "post" },
);

async function connected(id: string): Promise<void> {
  const fromChat = adding.value === "chat";
  adding.value = undefined;
  if (!fromChat || (state.project.id !== "global" && state.project.id !== id)) {
    await select(id);
    return;
  }
  resetChat(id);
  await attempt(async () => {
    if (state.project.id === "global") await loadWorkspaces();
    if (info.value) await list();
  });
}

async function select(id: string): Promise<void> {
  if (id === state.project.id) return;
  if (dirty.value && !pendingWorkspace.value) {
    pendingWorkspace.value = id;
    discardPrompt.value = "discard";
    return;
  }
  if (route.name !== "settings" && route.fullPath !== route.path)
    await router.replace(route.path);
  await switchWorkspace(id);
}

async function discard(): Promise<void> {
  if (pendingWorkspace.value) await select(pendingWorkspace.value);
  else if (discardPrompt.value === "reload") await reload();
  else if ((await discardChanges()) && discardPrompt.value === "cancel")
    await router.replace("/dashboard");
  discardOpen.value = false;
}
</script>

<template>
  <button
    type="button"
    class="sr-only focus:not-sr-only focus:fixed focus:start-3 focus:top-3 focus:z-50 focus:rounded focus:bg-default focus:p-3"
    @click="focusContent"
  >
    {{ t("skip") }}
  </button>

  <UDashboardGroup unit="rem" storage="local">
    <UDashboardSidebar
      id="harness"
      v-model:open="open"
      collapsible
      resizable
      :min-size="14"
      :default-size="15"
      :max-size="20"
      :collapsed-size="4"
      class="bg-elevated/25"
      :ui="{ footer: 'lg:border-t lg:border-default' }"
    >
      <template #header="{ collapsed }">
        <RouterLink
          to="/dashboard"
          :aria-label="'Codex Harness · ' + t('dashboard')"
          class="flex items-center gap-2.5 px-1 text-base font-semibold text-highlighted"
        >
          <img src="/harness.svg" alt="" width="30" height="30" />
          <span v-if="!collapsed">Codex Harness</span>
        </RouterLink>
      </template>

      <template #default="{ collapsed }">
        <UDashboardSearchButton
          :collapsed="collapsed"
          class="bg-transparent ring-default"
        />
        <ChatHistory
          v-if="route.name === 'chat' && !collapsed"
          :key="state.project.id"
          @select="open = false"
          @connect="
            open = false;
            adding = 'chat';
          "
        />
        <UNavigationMenu
          :collapsed="collapsed"
          orientation="vertical"
          :items="navigation(route.name === 'chat' && !collapsed)"
          :aria-label="t('navigation')"
          tooltip
        />
      </template>

      <template #footer="{ collapsed }">
        <div class="flex min-w-0 items-center gap-2 text-sm text-muted">
          <UIcon name="i-lucide-hard-drive" class="size-4 text-primary" />
          <template v-if="!collapsed"
            >{{ t("local")
            }}<code class="text-xs"
              >v{{ state.project.version }}</code
            ></template
          >
        </div>
      </template>
    </UDashboardSidebar>
    <UDashboardSearch :groups="groups" />
    <UDashboardPanel id="workspace">
      <template #header>
        <UDashboardNavbar
          :title="title"
          :ui="{
            root: 'max-sm:px-2',
            title:
              'max-sm:whitespace-normal max-sm:text-sm max-sm:leading-tight',
            right: 'max-sm:gap-0',
          }"
        >
          <template #leading
            ><UDashboardSidebarCollapse class="hidden lg:inline-flex"
          /></template>
          <template #right>
            <WorkspacePicker
              @select="confirmChatReset() && select($event)"
              @connect="adding = 'workspace'"
            />
            <UButton
              color="neutral"
              variant="ghost"
              :label="locale.toUpperCase()"
              :aria-label="t('language') + ' ' + locale.toUpperCase()"
              @click="locale = locale === 'en' ? 'ru' : 'en'"
            />
            <UColorModeButton />
          </template>
        </UDashboardNavbar>
        <UDashboardToolbar
          v-if="dirty && route.name !== 'settings'"
          :ui="{ root: 'gap-1', left: 'min-w-0' }"
        >
          <template #left>
            <span class="text-sm font-medium text-warning">
              <span class="max-sm:sr-only">{{ t("unsaved") }}</span>
              <span aria-hidden="true" class="sm:hidden">{{ t("draft") }}</span>
            </span>
          </template>
          <template #right>
            <UButton
              color="neutral"
              variant="ghost"
              icon="i-lucide-undo-2"
              :aria-label="t('discard')"
              :disabled="state.busy"
              @click="discardPrompt = 'discard'"
            >
              <span class="hidden sm:inline">{{ t("discard") }}</span>
            </UButton>
            <UButton :to="reviewPath" :disabled="state.busy">
              <span class="sm:hidden">{{ t("preview") }}</span>
              <span class="hidden sm:inline">{{ t("review") }}</span>
            </UButton>
          </template>
        </UDashboardToolbar>
      </template>
      <template #body>
        <main
          ref="content"
          tabindex="-1"
          :aria-label="title"
          class="min-w-0 outline-none"
          :class="
            route.name === 'chat' ? 'h-full flex flex-col gap-2' : 'space-y-4'
          "
        >
          <UAlert
            v-if="state.project.inherited && !state.project.trusted"
            color="warning"
            variant="subtle"
            icon="i-lucide-shield-alert"
            :title="t('noAutoTrust')"
          />
          <UAlert
            v-if="state.error && route.name !== 'settings'"
            icon="i-lucide-circle-alert"
            color="error"
            variant="subtle"
            :title="state.error"
            class="wrap-anywhere"
            close
            @update:open="state.error = ''"
          />
          <UAlert
            v-if="updateAvailable"
            color="info"
            variant="subtle"
            icon="i-lucide-cloud-download"
            :title="t('update')"
          >
            <template #actions>
              <UButton
                :label="t('updateNow')"
                :disabled="
                  dirty || state.busy || state.operation.status === 'running'
                "
                @click="updateApp()"
              />
            </template>
          </UAlert>
          <RouterView :key="state.project.id" />
        </main>
      </template>
    </UDashboardPanel>
  </UDashboardGroup>
  <ConnectProject
    v-if="adding"
    :chat="adding === 'chat'"
    @close="adding = undefined"
    @connected="connected"
  />
  <UModal
    v-model:open="discardOpen"
    :title="t('discardAsk')"
    :description="state.draft.global_scope ? t('global') : state.project.root"
  >
    <template #footer>
      <UButton
        color="neutral"
        variant="outline"
        :label="t('cancel')"
        @click="discardOpen = false"
      />
      <UButton
        color="error"
        :label="t('discard')"
        loading-auto
        @click="discard"
      />
    </template>
  </UModal>
</template>
