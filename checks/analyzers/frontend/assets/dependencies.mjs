import { createRequire } from "node:module";
import { pathToFileURL } from "node:url";
import fs from "node:fs";
import path from "node:path";
import semver from "../vendor/semver/index.js";

export function resolver(root) {
  const require = createRequire(path.join(root, "package.json"));
  return {
    require,
    from(name, dependency) {
      return createRequire(require.resolve(`${name}/package.json`))(dependency);
    },
    async load(name) {
      if (!fs.existsSync(path.join(root, "node_modules", name, "package.json")))
        throw new Error(`Missing project-local dependency ${name}`);
      const module = await import(pathToFileURL(require.resolve(name)).href);
      return module.default ?? module;
    },
    manifest(name) {
      return JSON.parse(
        fs.readFileSync(
          path.join(root, "node_modules", name, "package.json"),
          "utf8",
        ),
      );
    },
  };
}

function checkPeers(name, manifest, context) {
  const { request, local } = context;
  for (const [peer, range] of Object.entries(manifest.peerDependencies ?? {})) {
    const exists = fs.existsSync(
      path.join(request.root, "node_modules", peer, "package.json"),
    );
    if (!exists && manifest.peerDependenciesMeta?.[peer]?.optional) continue;
    const actual = local.manifest(peer);
    if (!semver.satisfies(actual.version, range))
      throw new Error(
        `${name} requires ${peer} ${range}; found ${actual.version}`,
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

function dependencyManifest(require, name) {
  const filename = (require.resolve.paths(`${name}/package.json`) ?? [])
    .map((directory) => path.join(directory, name, "package.json"))
    .find((candidate) => fs.existsSync(candidate));
  if (!filename) throw new Error(`Missing dependency ${name}`);
  return fs.realpathSync(filename);
}

function dependencyEngines(filename, seen) {
  if (seen.has(filename)) return;
  seen.add(filename);
  const manifest = JSON.parse(fs.readFileSync(filename, "utf8"));
  engine(manifest);
  const require = createRequire(filename);
  for (const name of Object.keys(manifest.dependencies ?? {})) {
    if (name in (manifest.optionalDependencies ?? {})) continue;
    dependencyEngines(dependencyManifest(require, name), seen);
  }
}

export function dependencies(request) {
  const local = resolver(request.root);
  const seen = new Set();
  for (const name of request.options.packages) {
    const manifest = local.manifest(name);
    engine(manifest);
    checkPeers(name, manifest, { request, local });
    if (request.options.probe)
      dependencyEngines(dependencyManifest(local.require, name), seen);
  }
  return local;
}
