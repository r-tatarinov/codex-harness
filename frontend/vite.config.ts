import ui from "@nuxt/ui/vite";
import vue from "@vitejs/plugin-vue";
import { defineConfig } from "vite";
import { VitePWA } from "vite-plugin-pwa";

export default defineConfig({
  tsconfig: "./tsconfig.json",
  build: {
    outDir: "../src/codex_harness/api/static",
    emptyOutDir: true,
    rolldownOptions: {
      output: {
        codeSplitting: {
          groups: [
            {
              name: "vue",
              test: /node_modules[\\/](?:@vue|vue|vue-router)[\\/]/,
            },
          ],
        },
      },
    },
    license: { fileName: "dependencies-LICENSE.txt" },
  },
  plugins: [
    vue(),
    ui({
      components: { dts: "node_modules/.nuxt-ui/components.d.ts" },
      autoImport: { dts: "node_modules/.nuxt-ui/auto-imports.d.ts" },
      ui: { colors: { primary: "green", neutral: "zinc" } },
      icon: { clientBundle: { scan: { globInclude: ["src/**/*.{ts,vue}"] } } },
    }),
    VitePWA({
      registerType: "prompt",
      injectRegister: false,
      workbox: {
        cleanupOutdatedCaches: true,
        globPatterns: ["**/*.{js,css,html,woff2,svg,png,webmanifest}"],
        navigateFallbackAllowlist: [/^\/$/],
        ignoreURLParametersMatching: [],
      },
      manifest: {
        name: "Codex Harness",
        short_name: "Harness",
        id: "/",
        start_url: "/",
        scope: "/",
        theme_color: "#18181b",
        background_color: "#18181b",
        display: "standalone",
        icons: [
          { src: "/icon-192.png", sizes: "192x192", type: "image/png" },
          { src: "/icon-512.png", sizes: "512x512", type: "image/png" },
          {
            src: "/maskable-512.png",
            sizes: "512x512",
            type: "image/png",
            purpose: "maskable",
          },
        ],
      },
    }),
  ],
});
