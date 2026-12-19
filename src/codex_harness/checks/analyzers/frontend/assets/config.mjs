export const coreRules = {
  "max-lines-per-function": [
    "error",
    { max: 80, skipBlankLines: false, skipComments: false, IIFEs: true },
  ],
  complexity: ["error", { max: 10, variant: "classic" }],
  "max-statements": ["error", 50, { ignoreTopLevelFunctions: false }],
  "max-depth": ["error", { max: 4 }],
  "max-params": ["error", { max: 5, countThis: "except-void" }],
  "max-nested-callbacks": ["error", 3],
  "no-nested-ternary": "error",
  "no-unneeded-ternary": ["error", { defaultAssignment: false }],
  "no-else-return": ["error", { allowElseIf: false }],
  "no-unreachable": "error",
  "no-unused-vars": [
    "error",
    {
      vars: "all",
      args: "all",
      caughtErrors: "all",
      ignoreRestSiblings: false,
    },
  ],
  "no-useless-catch": "error",
  "no-var": "error",
  "prefer-const": [
    "error",
    { destructuring: "all", ignoreReadBeforeAssign: false },
  ],
  eqeqeq: ["error", "always"],
};
export const sonarRules = {
  "sonarjs/cognitive-complexity": ["error", 15],
  "sonarjs/no-identical-functions": ["error", 3],
  "sonarjs/no-duplicated-branches": "error",
  "sonarjs/no-identical-expressions": "error",
  "sonarjs/no-identical-conditions": "error",
  "sonarjs/no-collapsible-if": "error",
};
export const tsRules = Object.fromEntries(
  [
    "no-explicit-any",
    "no-unsafe-assignment",
    "no-unsafe-return",
    "no-unsafe-call",
    "no-unsafe-member-access",
    "no-unsafe-argument",
    "no-unsafe-type-assertion",
    "no-non-null-assertion",
    "no-floating-promises",
    "no-misused-promises",
    "ban-ts-comment",
    "consistent-type-imports",
    "explicit-module-boundary-types",
    "no-unused-vars",
  ].map((n) => ["@typescript-eslint/" + n, "error"]),
);
Object.assign(tsRules, {
  "no-unused-vars": "off",
  "max-params": "off",
  "@typescript-eslint/max-params": ["error", { max: 5, countVoidThis: false }],
  "@typescript-eslint/no-explicit-any": [
    "error",
    { fixToUnknown: false, ignoreRestArgs: false },
  ],
  "@typescript-eslint/no-misused-promises": [
    "error",
    { checksConditionals: true, checksSpreads: true, checksVoidReturn: true },
  ],
  "@typescript-eslint/explicit-module-boundary-types": [
    "error",
    {
      allowArgumentsExplicitlyTypedAsAny: false,
      allowDirectConstAssertionInArrowFunctions: true,
      allowedNames: [],
      allowHigherOrderFunctions: true,
      allowOverloadFunctions: false,
      allowTypedFunctionExpressions: true,
    },
  ],
  "@typescript-eslint/no-unused-vars": [
    "error",
    {
      vars: "all",
      args: "all",
      caughtErrors: "all",
      ignoreRestSiblings: false,
    },
  ],
  "@typescript-eslint/ban-ts-comment": [
    "error",
    {
      "ts-ignore": true,
      "ts-nocheck": true,
      "ts-expect-error": true,
      "ts-check": false,
    },
  ],
  "@typescript-eslint/no-floating-promises": [
    "error",
    { checkThenables: true, ignoreVoid: false, ignoreIIFE: false },
  ],
  "@typescript-eslint/consistent-type-imports": [
    "error",
    {
      prefer: "type-imports",
      fixStyle: "separate-type-imports",
      disallowTypeAnnotations: true,
    },
  ],
});
export const vueRules = {
  "vue/no-unused-components": ["error", { ignoreWhenBindingPresent: false }],
  "vue/component-api-style": ["error", ["script-setup"]],
  "vue/block-lang": [
    "error",
    { script: { lang: "ts", allowNoLang: false, required: false } },
  ],
  "vue/no-mutating-props": ["error", { shallowOnly: false }],
  "vue/no-use-v-if-with-v-for": ["error", { allowUsingIterationVar: false }],
  "vue/define-props-declaration": ["error", "type-based"],
  "vue/define-emits-declaration": ["error", "type-based"],
  ...Object.fromEntries(
    [
      "no-side-effects-in-computed-properties",
      "no-async-in-computed-properties",
      "no-unused-vars",
      "require-v-for-key",
      "no-v-html",
    ].map((n) => ["vue/" + n, "error"]),
  ),
};

const scriptFiles = ["**/*.{js,jsx,mjs,cjs,ts,tsx,mts,cts,vue}"];
const typedFiles = ["**/*.{ts,tsx,mts,cts,vue}"];

function typedPresets(ts, profile) {
  if (!ts) return [];
  if (profile === "recommended") return ts.configs.recommendedTypeChecked;
  return [...ts.configs.strictTypeChecked, ...ts.configs.stylisticTypeChecked];
}

function vueLayers(dependencies) {
  const { vue, vueParser, ts } = dependencies;
  if (!vue) return [];
  return [
    ...vue.configs["flat/recommended"].map((c) => ({
      ...c,
      files: ["**/*.vue"],
    })),
    {
      files: ["**/*.vue"],
      languageOptions: {
        parser: vueParser,
        parserOptions: { parser: ts.parser },
      },
    },
  ];
}

function strictLayers(dependencies, profile) {
  if (profile === "recommended") return [];
  const layers = [
    { files: scriptFiles, rules: { ...coreRules, ...sonarRules } },
  ];
  if (dependencies.ts) layers.push({ files: typedFiles, rules: tsRules });
  if (dependencies.vue) layers.push({ files: ["**/*.vue"], rules: vueRules });
  return layers;
}

function errorLevels(layer) {
  if (!layer.rules) return layer;
  const rules = Object.fromEntries(
    Object.entries(layer.rules).map(([id, value]) => {
      const setting = Array.isArray(value) ? value : [value];
      return [
        id,
        setting[0] === 0 || setting[0] === "off"
          ? setting
          : [2, ...setting.slice(1)],
      ];
    }),
  );
  return { ...layer, rules };
}

export function config(
  dependencies,
  profile = "strict",
  stage = "file",
  root = process.cwd(),
  overrides = {},
) {
  const { js, ts, vue, sonar, prettier } = dependencies;
  const layers = [
    {
      ignores: [
        "**/node_modules/**",
        "**/.nuxt/**",
        "**/.output/**",
        "**/dist/**",
      ],
    },
    {
      files: scriptFiles,
      ...js.configs.recommended,
      languageOptions: { parserOptions: { ecmaFeatures: { jsx: true } } },
    },
    ...typedPresets(ts, profile).map((c) => ({ ...c, files: typedFiles })),
    ...vueLayers(dependencies),
    {
      files: typedFiles,
      languageOptions: {
        parserOptions: {
          projectService: true,
          tsconfigRootDir: root,
          extraFileExtensions: [".vue"],
        },
      },
    },
    prettier,
    {
      linterOptions: {
        noInlineConfig: true,
        reportUnusedDisableDirectives: "off",
      },
      plugins: { sonarjs: sonar },
    },
    ...strictLayers(dependencies, profile),
  ];
  if (vue)
    layers.push({
      files: ["**/*.vue"],
      rules: { "vue/comment-directive": "off" },
    });
  const result = [...layers.map(errorLevels), ...overrideLayers(overrides)];
  if (ts && stage === "file") result.push(ts.configs.disableTypeChecked);
  return result;
}

function overrideLayers(overrides) {
  return Object.entries(overrides).map(([id, value]) => ({
    files: id.startsWith("vue/") ? ["**/*.vue"] : scriptFiles,
    ...(id.startsWith("@typescript-eslint/") ? { files: typedFiles } : {}),
    rules: { [id]: value },
  }));
}
