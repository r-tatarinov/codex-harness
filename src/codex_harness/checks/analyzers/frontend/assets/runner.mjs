import { readFileSync } from "node:fs";
import { dependencies } from "./dependencies.mjs";
import { lint } from "./lint.mjs";
import { compile } from "./typescript.mjs";

async function formattingFinding(prettier, doc, options) {
  const finding = {
    tool: "prettier",
    code: "PRETTIER_FORMAT",
    message: "File would be reformatted",
    path: doc.path,
    line: 1,
    column: 1,
  };
  try {
    return (await prettier.check(doc.source, {
      ...options,
      filepath: doc.path,
    }))
      ? []
      : [finding];
  } catch (error) {
    if (!error.loc?.start || !(error instanceof SyntaxError)) throw error;
    return [
      {
        ...finding,
        code: "syntax-error",
        message: "Source syntax is invalid",
        line: error.loc.start.line,
        column: error.loc.start.column,
      },
    ];
  }
}

async function run(request) {
  const action = request.action ?? "check";
  if (
    !["check", "format"].includes(action) ||
    (action === "format" && request.tool !== "prettier")
  ) {
    throw new Error("Unsupported formatter action");
  }
  const local = dependencies(request);
  if (request.tool === "eslint") return lint(request, local);
  if (request.tool === "tsc" || request.tool === "vue-tsc")
    return compile(request, local);
  return formatting(request, local, action);
}

async function formatting(request, local, action) {
  const prettier = await local.load("prettier");
  if (request.options.probe) {
    const options = await prettier.resolveConfig(
      `${request.root}/package.json`,
      { editorconfig: true },
    );
    await prettier.check("{}", { ...options, parser: "json" });
    return [];
  }
  const result = [];
  for (const doc of request.documents) {
    const info = await prettier.getFileInfo(doc.path, {
      ignorePath: [
        `${request.root}/.gitignore`,
        `${request.root}/.prettierignore`,
      ],
      resolveConfig: false,
    });
    if (info.ignored) continue;
    const options = await prettier.resolveConfig(doc.path, {
      editorconfig: true,
    });
    if (!info.inferredParser && !options?.parser) continue;
    if (action === "format") {
      result.push({
        path: doc.path,
        source: await prettier.format(doc.source, {
          ...options,
          filepath: doc.path,
        }),
      });
    } else {
      result.push(...(await formattingFinding(prettier, doc, options)));
    }
  }
  return result;
}
try {
  const request = JSON.parse(readFileSync(0, "utf8"));
  console.log(JSON.stringify(await run(request)));
} catch (error) {
  console.error(error.message ?? String(error));
  process.exitCode = 2;
}
