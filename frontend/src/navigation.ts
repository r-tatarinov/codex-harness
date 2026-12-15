export const menu = {
  activity: [
    {
      title: "chat",
      icon: "i-lucide-messages-square",
      component: () => import("./agent/ChatPage.vue"),
    },
    {
      title: "usage",
      icon: "i-lucide-chart-no-axes-combined",
      component: () => import("./usage/UsagePage.vue"),
    },
    {
      title: "resources",
      icon: "i-lucide-cpu",
      component: () => import("./agent/ResourcesPage.vue"),
    },
    {
      title: "dashboard",
      icon: "i-lucide-layout-dashboard",
      component: () => import("./pages/DashboardPage.vue"),
    },
  ],
  quality: [
    {
      title: "analyzers",
      icon: "i-lucide-scan-search",
      component: () => import("./pages/AnalyzersPage.vue"),
    },
    {
      title: "rules",
      icon: "i-lucide-list-checks",
      component: () => import("./pages/RulesPage.vue"),
    },
    {
      title: "profiles",
      icon: "i-lucide-layers",
      component: () => import("./pages/ProfilesPage.vue"),
    },
  ],
  checks: [
    {
      title: "hooks",
      icon: "i-lucide-workflow",
      component: () => import("./pages/HooksPage.vue"),
    },
    {
      title: "diagnostics",
      icon: "i-lucide-activity",
      component: () => import("./pages/DiagnosticsPage.vue"),
    },
  ],
  preferences: [
    {
      title: "billing",
      icon: "i-lucide-wallet",
      component: () => import("./usage/BillingPage.vue"),
    },
    {
      title: "settings",
      icon: "i-lucide-settings-2",
      component: () => import("./pages/SettingsPage.vue"),
    },
  ],
} as const;
export const pages = Object.values(menu).flat();
