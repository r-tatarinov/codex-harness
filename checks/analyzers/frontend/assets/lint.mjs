import path from "node:path";
import fs from "node:fs/promises";
import { typedConfiguration } from "./typescript.mjs";
import { config, coreRules, sonarRules, tsRules } from "./config.mjs";
import { hasMetrics, metric, symbols } from "./symbols.mjs";

async function lintDependencies(request, local) {
  const typed = request.options.languages.some((n) =>
    ["typescript", "vue", "nuxt"].includes(n),
  );
  const hasVue = request.options.languages.some((n) =>
    ["vue", "nuxt"].includes(n),
  );
  return {
    js: await local.load("@eslint/js"),
    sonar: await local.load("eslint-plugin-sonarjs"),
    prettier: await local.load("eslint-config-prettier"),
    ts: typed ? await local.load("typescript-eslint") : null,
    vue: hasVue ? await local.load("eslint-plugin-vue") : null,
    vueParser: hasVue ? await local.load("vue-eslint-parser") : null,
  };
}

function limitSetting(id, limit) {
  const setting = coreRules[id] ?? sonarRules[id] ?? tsRules[id];
  if (!Array.isArray(setting)) throw new Error(`Unknown metric limit: ${id}`);
  const options =
    typeof setting[1] === "object" ? { ...setting[1], max: limit } : limit;
  return ["error", options, ...setting.slice(2)];
}

function policyLayers(request, deps) {
  const overrides = JSON.parse(request.options.rules_json ?? "{}");
  const layers = config(
    deps,
    request.options.profile,
    request.options.stage,
    request.root,
    overrides,
  );
  for (const [id, limit] of Object.entries(
    JSON.parse(request.options.limits_json ?? "{}"),
  )) {
    layers.push({
      files:
        id === "max-params"
          ? ["**/*.{js,jsx,mjs,cjs}"]
          : ["**/*.{js,jsx,mjs,cjs,ts,tsx,mts,cts,vue}"],
      rules: { [id]: limitSetting(id, limit) },
    });
    if (id === "max-params" && deps.ts)
      layers.push({
        files: ["**/*.{ts,tsx,mts,cts,vue}"],
        rules: {
          "@typescript-eslint/max-params": limitSetting(
            "@typescript-eslint/max-params",
            limit,
          ),
        },
      });
  }
  if (request.typeProjects)
    layers.push({
      files: ["**/*.{ts,tsx,mts,cts,vue}"],
      languageOptions: {
        parserOptions: { projectService: false, project: request.typeProjects },
      },
    });
  return layers;
}

function sourceSymbols(document, effective) {
  const { parser, parserOptions, ecmaVersion, sourceType } =
    effective.languageOptions;
  const options = {
    ...parserOptions,
    range: true,
    loc: true,
    ecmaVersion,
    sourceType,
    filePath: document.path,
    project: false,
    projectService: false,
  };
  const parsed = (parser.parseForESLint ?? parser.parse)(
    document.source,
    options,
  );
  return symbols(parsed.ast ?? parsed);
}

function normalize(document, message, index) {
  if (
    message.fatal &&
    /project service|TSConfig|parserOptions|was not found/i.test(
      message.message,
    )
  )
    throw new Error(message.message);
  return {
    tool: "eslint",
    code: message.ruleId ?? "syntax-error",
    message: message.message,
    path: document.path,
    line: Math.max(1, message.line ?? 1),
    column: Math.max(1, message.column ?? 1),
    ...metric(message, document.source, index),
  };
}

async function documentMessages(document, context) {
  const { mandatory, project, request } = context;
  const output = await mandatory.lintText(document.source, {
    filePath: document.path,
    warnIgnored: true,
  });
  if (
    !output.length ||
    output[0].messages.some((m) => m.message.includes("File ignored"))
  )
    throw new Error(`Required file ignored: ${document.path}`);
  const messages = output[0].messages;
  const result = [...messages];
  if (project && request.options.stage === "project") {
    const [extra] = await project.lintText(document.source, {
      filePath: document.path,
    });
    for (const message of extra?.messages ?? []) {
      if (
        !messages.some(
          (m) =>
            m.ruleId === message.ruleId &&
            m.line === message.line &&
            m.column === message.column,
        )
      )
        result.push(message);
    }
  }
  return result;
}

async function checkDocument(document, context) {
  const messages = await documentMessages(document, context);
  const index =
    hasMetrics(messages) && !messages.some((m) => m.fatal)
      ? sourceSymbols(
          document,
          await context.mandatory.calculateConfigForFile(document.path),
        )
      : [];
  return messages.map((message) => normalize(document, message, index));
}

async function probeConfiguration(mandatory, project, deps, root) {
  const extensions = ["js"];
  if (deps.ts) extensions.push("ts");
  if (deps.vue) extensions.push("vue");
  for (const ext of extensions) {
    const filename = path.join(root, `harness-probe.${ext}`);
    await mandatory.calculateConfigForFile(filename);
    if (project) await project.calculateConfigForFile(filename);
  }
}

async function projectGlobals(project, request, layers) {
  if (project) {
    for (const document of request.documents) {
      const native = await project.calculateConfigForFile(document.path);
      if (native?.languageOptions?.globals)
        layers.push({
          files: [
            path
              .relative(request.root, document.path)
              .split(path.sep)
              .join("/")
              .replace(/([*?[\]{}()!+@])/g, "\\$1"),
          ],
          languageOptions: { globals: native.languageOptions.globals },
        });
    }
  }
}

async function lintDocuments(request, local) {
  const { ESLint } = await local.load("eslint");
  const deps = await lintDependencies(request, local);
  const layers = policyLayers(request, deps);
  const project =
    request.project_config && request.options.project_eslint
      ? new ESLint({ cwd: request.root, allowInlineConfig: false })
      : null;
  await projectGlobals(project, request, layers);
  const mandatory = new ESLint({
    cwd: request.root,
    overrideConfigFile: true,
    allowInlineConfig: false,
    overrideConfig: layers,
  });
  if (request.options.probe) {
    await probeConfiguration(mandatory, project, deps, request.root);
    return [];
  }
  const results = [];
  for (const document of request.documents)
    results.push(
      ...(await checkDocument(document, {
        mandatory,
        project,
        request,
      })),
    );
  return results;
}

export async function lint(request, local) {
  const typed = request.options.languages.some((n) =>
    ["typescript", "vue", "nuxt"].includes(n),
  );
  if (request.options.probe) {
    await lintDocuments(
      { ...request, options: { ...request.options, stage: "project" } },
      local,
    );
    return lintDocuments(request, local);
  }
  if (request.options.stage !== "project" || !typed)
    return lintDocuments(request, local);
  const configuration = await typedConfiguration(request, local);
  try {
    return await lintDocuments(
      { ...request, typeProjects: configuration.projects },
      local,
    );
  } finally {
    await fs.rm(configuration.directory, { recursive: true, force: true });
  }
}
