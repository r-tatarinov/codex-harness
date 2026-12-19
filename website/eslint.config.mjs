import js from "@eslint/js";
import prettier from "eslint-config-prettier";
import sonar from "eslint-plugin-sonarjs";
import vue from "eslint-plugin-vue";
import ts from "typescript-eslint";
import vueParser from "vue-eslint-parser";
import { config } from "../src/codex_harness/checks/analyzers/frontend/assets/config.mjs";

export default config(
  { js, prettier, sonar, ts, vue, vueParser },
  "strict",
  "project",
  import.meta.dirname,
);
