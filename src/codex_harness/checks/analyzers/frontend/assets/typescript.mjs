import fs from "node:fs/promises";
import path from "node:path";
import os from "node:os";
import { execFileSync } from "node:child_process";
import { resolver } from "./dependencies.mjs";

async function execute(file, args, request) {
  const directory = await fs.mkdtemp(path.join(os.tmpdir(), "harness-output-"));
  const filename = path.join(directory, "output.txt");
  const output = await fs.open(filename, "w");
  try {
    let status = 0;
    try {
      execFileSync(process.execPath, [file, ...args], {
        cwd: request.root,
        timeout: request.options.project_timeout * 1000,
        stdio: ["ignore", output.fd, output.fd],
      });
    } catch (error) {
      if (typeof error.status !== "number" || error.signal) throw error;
      status = error.status;
    }
    return {
      status,
      output: await fs.readFile(filename, "utf8"),
    };
  } finally {
    await output.close();
    await fs.rm(directory, { recursive: true, force: true });
  }
}

function insideProject(filename, root) {
  const relative = path.relative(root, filename);
  return (
    relative !== ".." &&
    !relative.startsWith(".." + path.sep) &&
    !path.isAbsolute(relative)
  );
}

function readProject(ts, original, { root, tool }) {
  if (
    !insideProject(original, root) ||
    !insideProject(ts.sys.realpath(original), root)
  )
    throw new Error("External TypeScript project reference is unsupported");
  const read = ts.readConfigFile(original, ts.sys.readFile);
  if (read.error)
    throw new Error(
      ts.flattenDiagnosticMessageText(read.error.messageText, "\n"),
    );
  const extra = [
    {
      extension: ".vue",
      isMixedContent: true,
      scriptKind: ts.ScriptKind.Deferred,
    },
  ];
  const parsed = ts.parseJsonConfigFileContent(
    read.config,
    ts.sys,
    path.dirname(original),
    undefined,
    original,
    undefined,
    tool === "tsc" ? undefined : extra,
  );
  if (parsed.errors.length)
    throw new Error(
      ts.formatDiagnostics(parsed.errors, {
        getCurrentDirectory: () => root,
        getCanonicalFileName: (x) => x,
        getNewLine: () => "\n",
      }),
    );
  if (
    parsed.fileNames.some((name) => !insideProject(ts.sys.realpath(name), root))
  )
    throw new Error(
      "External TypeScript source is unsupported; select a common project root",
    );
  return parsed;
}

function compilerOptions(ts, parsed, context) {
  const { original, target, strict, referenceBuild, root } = context;
  const options = {
    noEmit: true,
    noCheck: false,
    tsBuildInfoFile: target + ".tsbuildinfo",
  };
  if (parsed.options.composite && !parsed.options.rootDir)
    options.rootDir = path.dirname(original);
  if (referenceBuild)
    Object.assign(options, {
      noEmit: false,
      declaration: true,
      emitDeclarationOnly: true,
      noEmitOnError: false,
      declarationMap: false,
      outFile: null,
      outDir: target + ".output",
      declarationDir: target + ".output",
      rootDir: parsed.options.rootDir ?? options.rootDir ?? root,
    });
  if (strict) {
    for (const option of ts.optionDeclarations.filter((o) => o.strictFlag))
      options[option.name] = true;
    Object.assign(options, {
      strict: true,
      noUncheckedIndexedAccess: true,
      exactOptionalPropertyTypes: true,
      noImplicitReturns: true,
      noFallthroughCasesInSwitch: true,
    });
  }
  return options;
}

async function overlayTarget(ts, original, root, directory, index) {
  const relative = path.relative(root, path.dirname(original));
  let output = directory;
  let source = root;
  for (const segment of relative.split(path.sep)) {
    if (!segment && index) break;
    source = path.join(source, segment);
    const local = path.join(source, "node_modules");
    if (!ts.sys.directoryExists(local)) continue;
    if (segment) output = await fs.mkdtemp(path.join(output, "ref-"));
    await fs.symlink(local, path.join(output, "node_modules"), "junction");
  }
  return path.join(output, `project-${index}.json`);
}

async function overlays(ts, original, directory, request, seen = new Map()) {
  if (seen.has(original)) return seen.get(original);
  const parsed = readProject(ts, original, request);
  const target = await overlayTarget(
    ts,
    original,
    request.root,
    directory,
    seen.size,
  );
  seen.set(original, target);
  const references = [];
  for (const reference of parsed.projectReferences ?? []) {
    const config = reference.path.endsWith(".json")
      ? reference.path
      : path.join(reference.path, "tsconfig.json");
    references.push({
      path: await overlays(ts, config, directory, request, seen),
    });
  }
  const strict = request.options.profile !== "recommended";
  await fs.writeFile(
    target,
    JSON.stringify({
      extends: original,
      files: parsed.fileNames,
      include: [],
      references:
        request.lintProject && parsed.fileNames.length ? [] : references,
      compilerOptions: compilerOptions(ts, parsed, {
        original,
        target,
        strict,
        referenceBuild: request.referenceBuild,
        root: request.root,
      }),
      vueCompilerOptions: strict ? { strictTemplates: true } : undefined,
    }),
  );
  return target;
}

async function prepareNuxt(request) {
  if (!request.options.prepare_nuxt) return;
  const local = resolver(request.root);
  const manifest = local.manifest("nuxt");
  const bin =
    typeof manifest.bin === "string" ? manifest.bin : manifest.bin.nuxt;
  const result = await execute(
    path.join(path.dirname(local.filename("nuxt")), bin),
    ["prepare"],
    request,
  );
  if (result.status) throw new Error(result.output);
}

function compilerFindings(result, request, directory) {
  const findings = [];
  for (const line of result.output.split(/\r?\n/).filter(Boolean)) {
    const match = line.match(/^(.*?)\((\d+),(\d+)\): error (TS\d+): (.*)$/);
    if (match)
      findings.push({
        tool: request.tool,
        code: match[4],
        message: match[5].replaceAll(directory, "<harness-types>"),
        path: path.resolve(request.root, match[1]),
        line: Number(match[2]),
        column: Number(match[3]),
      });
    else if (/^\s/.test(line) && findings.length)
      findings.at(-1).message +=
        " " + line.trim().replaceAll(directory, "<harness-types>");
    else
      throw new Error(`Compiler infrastructure/configuration failure: ${line}`);
  }
  if (result.status && !findings.length)
    throw new Error("Compiler failed without diagnostics");
  if (findings.some((f) => f.path.startsWith(directory)))
    throw new Error(
      "Invalid generated compiler configuration: " + result.output,
    );
  return findings;
}

export async function compile(request, local) {
  const ts = await local.load("typescript");
  const original = path.join(request.root, "tsconfig.json");
  if (!request.options.probe) await prepareNuxt(request);
  const directory = await fs.mkdtemp(path.join(os.tmpdir(), "harness-ts-"));
  try {
    const referenceBuild = Boolean(
      readProject(ts, original, request).projectReferences?.length,
    );
    const target = await overlays(ts, original, directory, {
      ...request,
      referenceBuild,
    });
    if (request.options.probe) return [];
    const name = request.tool === "tsc" ? "typescript" : "vue-tsc";
    const manifest = local.manifest(name);
    const binary =
      typeof manifest.bin === "string"
        ? manifest.bin
        : manifest.bin[request.tool];
    const result = await execute(
      path.join(path.dirname(local.filename(name)), binary),
      ["--build", target, "--pretty", "false", "--locale", "en"],
      request,
    );
    return compilerFindings(result, request, directory);
  } finally {
    await fs.rm(directory, { recursive: true, force: true });
  }
}

export async function typedConfiguration(request, local) {
  const ts = await local.load("typescript");
  const directory = await fs.mkdtemp(
    path.join(os.tmpdir(), "harness-eslint-ts-"),
  );
  const seen = new Map();
  try {
    await overlays(
      ts,
      path.join(request.root, "tsconfig.json"),
      directory,
      { ...request, lintProject: true },
      seen,
    );
    return { directory, projects: [...seen.values()] };
  } catch (error) {
    await fs.rm(directory, { recursive: true, force: true });
    throw error;
  }
}
