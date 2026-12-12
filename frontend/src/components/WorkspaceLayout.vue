<script setup lang="ts">
import { computed, ref, watch, watchEffect } from "vue";
import { useRoute, useRouter } from "vue-router";
import {
  dirty,
  discardChanges,
  discardPrompt,
  pendingRoute,
  reload,
  reviewPath,
  state,
} from "../app";
import { locale, t } from "../i18n";
import { canOpenPage, pages } from "../navigation";
import { updateApp, updateAvailable } from "../pwa";

const route = useRoute();
const router = useRouter();
const open = ref(false);
const discardOpen = computed({
  get: () => !!discardPrompt.value,
  set: (open) => {
    if (!open) {
      discardPrompt.value = undefined;
      pendingRoute.value = "";
    }
  },
});
const content = ref<HTMLElement>();
const title = computed(() =>
  t(pages.find((page) => page.title === route.name)?.title ?? "dashboard"),
);
const links = computed(() =>
  pages
    .filter(({ title }) => canOpenPage(title, state.project.selected))
    .map(({ title, icon }) => ({
      label: t(title),
      icon,
      to: "/" + title,
      onSelect: () => {
        open.value = false;
      },
    })),
);
const groups = computed(() => {
  const sections = {
    id: "sections",
    label: t("navigation"),
    items: links.value,
  };
  if (!state.project.selected) return [sections];
  return [
    sections,
    {
      id: "actions",
      label: t("actions"),
      items: [
        {
          label: t("runDoctor"),
          icon: "i-lucide-stethoscope",
          to: "/diagnostics?doctor=run",
        },
        {
          label: t("dependencies"),
          icon: "i-lucide-package-check",
          to: "/installation?step=dependencies",
        },
        {
          label: t("review"),
          icon: "i-lucide-git-compare",
          to: reviewPath.value,
        },
      ],
    },
  ];
});

function focusContent(): void {
  content.value?.focus();
  content.value?.parentElement?.scrollTo(0, 0);
}

watchEffect(() => {
  document.title = title.value + " · Codex Harness";
});

watch(
  () => route.path,
  () => {
    open.value = false;
    focusContent();
  },
  { flush: "post" },
);

async function discard(): Promise<void> {
  if (discardPrompt.value === "reload") await reload();
  else if (await discardChanges()) {
    if (pendingRoute.value) await router.push(pendingRoute.value);
    else if (discardPrompt.value === "cancel")
      await router.replace("/dashboard");
  }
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
          :to="state.project.selected ? '/dashboard' : '/projects'"
          :aria-label="
            'Codex Harness · ' +
            (state.project.selected ? t('dashboard') : t('projects'))
          "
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
        <UNavigationMenu
          :collapsed="collapsed"
          orientation="vertical"
          :items="[links.slice(0, 4), links.slice(4, 7), links.slice(7)]"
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
          :ui="{ left: 'min-w-0', title: 'truncate' }"
        >
          <template #leading
            ><UDashboardSidebarCollapse class="hidden lg:inline-flex"
          /></template>
          <template #right>
            <UTooltip
              v-if="state.project.selected && route.name !== 'global'"
              :text="state.project.root"
            >
              <UButton
                icon="i-lucide-folder-git-2"
                color="neutral"
                variant="ghost"
                to="/projects"
                :aria-label="t('project') + ' ' + state.project.name"
                class="min-w-0"
              >
                <span class="hidden max-w-48 truncate sm:block">{{
                  state.project.name
                }}</span>
              </UButton>
            </UTooltip>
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
          v-if="
            dirty &&
            route.name !== 'installation' &&
            route.query.tab !== 'preview'
          "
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
          class="min-w-0 space-y-4 outline-none"
        >
          <UAlert
            v-if="
              state.project.selected &&
              state.project.global_enabled &&
              !state.project.trusted &&
              route.name !== 'global'
            "
            color="warning"
            variant="subtle"
            icon="i-lucide-shield-alert"
            :title="t('noAutoTrust')"
          />
          <UAlert
            v-if="state.error"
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
          <RouterView />
        </main>
      </template>
    </UDashboardPanel>
  </UDashboardGroup>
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
      <UButton color="error" :label="t('discard')" @click="discard" />
    </template>
  </UModal>
</template>
