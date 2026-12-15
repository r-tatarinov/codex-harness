import "@fontsource-variable/public-sans";
import "./main.css";
import ui from "@nuxt/ui/vue-plugin";
import { createApp } from "vue";
import { createRouter, createWebHashHistory } from "vue-router";
import App from "./App.vue";
import { pages } from "./navigation";

const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    { path: "/", redirect: "/chat" },
    {
      path: "/installation",
      redirect: ({ query }) => ({
        path: "/settings",
        query: { tab: query.step },
      }),
    },
    ...pages.map(({ title, component }) => ({
      path: "/" + title,
      name: title,
      component,
    })),
    { path: "/:pathMatch(.*)*", redirect: "/" },
  ],
});

createApp(App).use(router).use(ui).mount("#app");
