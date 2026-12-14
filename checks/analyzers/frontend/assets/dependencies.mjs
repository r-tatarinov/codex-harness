import { createRequire } from "node:module";
import { pathToFileURL } from "node:url";
import fs from "node:fs";
import path from "node:path";
import semver from "../vendor/semver/index.js";

export function resolver(root) {
  const require = createRequire(path.join(root, "package.json"));
  return {
    filename(name) {
      return dependencyManifest(require, name, root);
    },
    async load(name) {
      if (!dependencyManifest(require, name, root))
        throw new Error(`Missing project-local dependency ${name}`);
      const module = await import(pathToFileURL(require.resolve(name)).href);
      return module.default ?? module;
    },
    manifest(name) {
      const filename = dependencyManifest(require, name, root);
      if (!filename)
        throw new Error(`Missing project-local dependency ${name}`);
      return JSON.parse(fs.readFileSync(filename, "utf8"));
    },
  };
}

function checkPeers(filename, manifest, root) {
  const require = createRequire(filename);
  for (const [peer, range] of Object.entries(manifest.peerDependencies ?? {})) {
    const dependency = dependencyManifest(require, peer, root);
    if (!dependency && manifest.peerDependenciesMeta?.[peer]?.optional)
      continue;
    if (!dependency)
      throw new Error(
        `Missing peer dependency ${peer} required by ${manifest.name}`,
      );
    const actual = JSON.parse(fs.readFileSync(dependency, "utf8"));
    if (!semver.satisfies(actual.version, range))
      throw new Error(
        `${manifest.name} requires ${peer} ${range}; found ${actual.version}`,
      );
  }
}

function engine(manifest) {
  if (
    manifest.engines?.node &&
    !semver.satisfies(process.version, manifest.engines.node)
  )
    throw new Error(
      `${manifest.name}@${manifest.version} requires Node ${manifest.engines.node}; found ${process.version}`,
    );
}

function dependencyManifest(require, name, root) {
  const filename = (require.resolve.paths(`${name}/package.json`) ?? [])
    .filter(
      (directory) =>
        path.relative(root, directory).split(path.sep)[0] === "node_modules",
    )
    .map((directory) => path.join(directory, name, "package.json"))
    .find((candidate) => fs.existsSync(candidate));
  return filename ? fs.realpathSync(filename) : undefined;
}

function dependencyEngines(filename, seen, root) {
  if (seen.has(filename)) return;
  seen.add(filename);
  const manifest = JSON.parse(fs.readFileSync(filename, "utf8"));
  engine(manifest);
  const require = createRequire(filename);
  for (const name of Object.keys(manifest.dependencies ?? {})) {
    if (name in (manifest.optionalDependencies ?? {})) continue;
    const dependency = dependencyManifest(require, name, root);
    if (!dependency)
      throw new Error(
        `Missing dependency ${name} required by ${manifest.name}`,
      );
    dependencyEngines(dependency, seen, root);
  }
}

export function dependencies(request) {
  const root = request.options.tool_root ?? request.root;
  const local = resolver(root);
  const packages = request.options.packages.filter((name) => name !== "nuxt");
  const missing = packages.filter((name) => !local.filename(name));
  if (missing.length)
    throw new Error(
      `Frontend setup incomplete. Missing analyzer packages: ${missing.join(", ")}. Update the shared tools through the Harness desktop installer or approve project dependencies in Installation. Hooks do not install packages.`,
    );
  const seen = new Set();
  for (const name of packages) {
    const manifest = local.manifest(name);
    engine(manifest);
    checkPeers(local.filename(name), manifest, root);
    if (request.options.probe)
      dependencyEngines(local.filename(name), seen, root);
  }
  if (request.options.packages.includes("nuxt"))
    engine(resolver(request.root).manifest("nuxt"));
  return local;
}
