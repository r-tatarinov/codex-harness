import { copyFileSync, mkdirSync, readFileSync, readdirSync } from "node:fs";
import { resolve } from "node:path";
import { parse } from "smol-toml";
import { defineNuxtConfig } from "nuxt/config";

const root = resolve(import.meta.dirname, "..");
const { project } = parse(
  readFileSync(resolve(root, "pyproject.toml"), "utf8"),
);
if (
  !project ||
  typeof project !== "object" ||
  !("version" in project) ||
  typeof project.version !== "string"
)
  throw new Error("Missing project version");

const origin = "https://codex-harness.net";
const baseURL = "/";
const domain = origin + baseURL;
const title = "Codex Harness";
const description =
  "Codex Harness checks Codex edits for new issues and brings chat, code review and quality checks into one local workspace.";
const pages = readdirSync(resolve(root, "docs"))
  .filter((name) => name.endsWith(".md"))
  .map((name) => name.slice(0, -3));
pages.push("glossary");
const routes = ["", "/ru"].flatMap((prefix) =>
  ["", ...pages].map((slug) => prefix + "/" + slug),
);

export default defineNuxtConfig({
  modules: [
    "@nuxt/image",
    "@nuxt/ui",
    "@nuxt/content",
    "@nuxtjs/i18n",
    "@nuxtjs/sitemap",
    "nuxt-og-image",
    "nuxt-llms",
    "nuxt-agent-discovery",
  ],
  compatibilityDate: "2026-06-30",
  css: ["~/assets/css/main.css"],
  experimental: {
    prerenderErrorPages: [404],
    defaults: {
      nuxtLink: { prefetchOn: { interaction: true, visibility: false } },
    },
  },
  devtools: { enabled: false },
  app: {
    baseURL,
    head: { link: [{ rel: "icon", href: baseURL + "harness.svg" }] },
  },
  site: { url: origin, name: title, trailingSlash: true },
  runtimeConfig: {
    public: {
      version: project.version,
      domain,
      googleVerification: process.env.GOOGLE_SITE_VERIFICATION ?? "",
      bingVerification: process.env.BING_SITE_VERIFICATION ?? "",
    },
  },
  ui: {
    fonts: false,
    experimental: {
      componentDetection: [
        "PageHero",
        "PageSection",
        "PageCTA",
        "Modal",
        "CommandPalette",
      ],
    },
  },
  image: { provider: "none" },
  hooks: {
    "modules:before"() {
      const siteAssets = resolve(import.meta.dirname, "public");
      const noto = "node_modules/@fontsource/noto-sans";
      const files = {
        "harness.svg": "../frontend/public/harness.svg",
        "nuxt-ui-docs-LICENSE.txt": "LICENSE",
        "fonts/noto-sans-LICENSE.txt": `${noto}/LICENSE`,
        "fonts/public-sans-LICENSE.txt":
          "node_modules/@fontsource-variable/public-sans/LICENSE",
        "fonts/noto-400.woff": `${noto}/files/noto-sans-cyrillic-400-normal.woff`,
        "fonts/noto-700.woff": `${noto}/files/noto-sans-cyrillic-700-normal.woff`,
      };
      mkdirSync(resolve(siteAssets, "fonts"), { recursive: true });
      for (const [name, source] of Object.entries(files)) {
        copyFileSync(
          resolve(import.meta.dirname, source),
          resolve(siteAssets, name),
        );
      }
    },
    "build:manifest"(manifest) {
      for (const asset of Object.values(manifest)) {
        if (asset.resourceType === "script") asset.prefetch = false;
      }
    },
    "content:file:beforeParse"({ file, collection }) {
      if (collection.name === "landing") return;
      const base = collection.name === "ru" ? "/ru/" : "/";
      file.body = file.body
        .replace(/^# .+$/m, "")
        .replace(/\]\(([a-z-]+)\.md(?=[#)])/g, "](" + base + "$1/")
        .replaceAll(
          "https://raw.githubusercontent.com/r-tatarinov/codex-harness/master/assets/screenshots/",
          "/screenshots/",
        );
    },
  },
  icon: {
    mode: "svg",
    provider: "none",
    clientBundle: {
      scan: {
        globInclude: [
          "app/**/*.vue",
          "content/**/*.md",
          "../docs/**/*.md",
          "../GLOSSARY.md",
        ],
      },
    },
  },
  content: {
    build: { markdown: { toc: { searchDepth: 1 } } },
    experimental: { sqliteConnector: "native" },
  },
  i18n: {
    bundle: { fullInstall: false, dropMessageCompiler: true },
    baseUrl: origin,
    defaultLocale: "en",
    strategy: "prefix_except_default",
    detectBrowserLanguage: false,
    locales: [
      { code: "en", language: "en", name: "English" },
      { code: "ru", language: "ru", name: "Русский" },
    ],
  },
  agentDiscovery: {
    robots: { aiPolicy: false },
    discovery: { apiCatalog: false },
    sitemap: { markdown: false },
    skills: false,
  },
  ogImage: { zeroRuntime: true, defaults: { width: 1280, height: 640 } },
  sitemap: {
    zeroRuntime: true,
    autoI18n: false,
    excludeAppSources: true,
    urls: routes,
  },
  llms: {
    domain,
    title,
    description,
    full: { title: "Codex Harness documentation", description },
    sections: [
      { title: "English", contentCollection: "docs" },
      { title: "Русский", contentCollection: "ru" },
    ],
  },
  prerender: {
    routes: [...routes, "/sitemap.xml", "/llms.txt", "/llms-full.txt"],
    crawlLinks: true,
    ignore: ["/200.html"],
  },
  nitro: {
    publicAssets: [
      { dir: resolve(root, "assets/screenshots"), baseURL: "/screenshots" },
    ],
    prerender: { failOnError: true },
  },
});
