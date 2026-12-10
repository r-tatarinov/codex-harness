const functions = new Set([
  "FunctionDeclaration",
  "FunctionExpression",
  "ArrowFunctionExpression",
  "StaticBlock",
  "PropertyDefinition",
]);
const omitted = new Set([
  "parent",
  "tokens",
  "comments",
  "loc",
  "range",
  "templateBody",
]);

function declaredName(node) {
  if (!node) return undefined;
  return node.name ?? node.value;
}

function label(node, parent) {
  if (node.type === "StaticBlock") return "<static>";
  if (node.type === "PropertyDefinition")
    return `${declaredName(node.key) ?? "<field>"}.<initializer>`;
  const candidates = [node.id, parent?.id, parent?.key];
  return (
    candidates.map(declaredName).find((name) => name !== undefined) ??
    "<callback>"
  );
}

function symbolScope(node, parent, scope, state) {
  if (node.type === "ClassDeclaration" || node.type === "ClassExpression")
    return [...scope, declaredName(node.id) ?? "<class>"];
  if (!functions.has(node.type)) return scope;
  let name = String(label(node, parent));
  const key = [...scope, name].join(".");
  const ordinal = state.ordinals.get(key) ?? 0;
  state.ordinals.set(key, ordinal + 1);
  if (name.startsWith("<") || ordinal) name += `#${ordinal}`;
  const next = [...scope, name];
  state.result.push({
    start: node.range[0],
    end: node.range[1],
    name: next.join("."),
  });
  return next;
}

function children(node) {
  return Object.entries(node)
    .filter(([key]) => !omitted.has(key))
    .flatMap(([, value]) => (Array.isArray(value) ? value : [value]));
}

export function symbols(ast) {
  const state = { result: [], ordinals: new Map() };
  function visit(node, parent, scope) {
    if (!node || typeof node !== "object" || typeof node.type !== "string")
      return;
    const next = symbolScope(node, parent, scope, state);
    for (const child of children(node)) visit(child, node, next);
  }
  visit(ast, null, []);
  return state.result;
}

const patterns = {
  "max-lines-per-function": /too many lines \((\d+)\).*?is (\d+)/,
  complexity: /complexity of (\d+).*?is (\d+)/,
  "max-statements": /too many statements \((\d+)\).*?is (\d+)/,
  "max-depth": /too deeply \((\d+)\).*?is (\d+)/,
  "max-params": /too many parameters \((\d+)\).*?is (\d+)/,
  "@typescript-eslint/max-params": /too many parameters \((\d+)\).*?is (\d+)/,
  "max-nested-callbacks": /callbacks \((\d+)\).*?is (\d+)/,
  "sonarjs/cognitive-complexity": /from (\d+) to the (\d+) allowed/,
};

export function hasMetrics(messages) {
  return messages.some((message) => Object.hasOwn(patterns, message.ruleId));
}

export function metric(message, source, index) {
  if (!patterns[message.ruleId]) return {};
  const matched = message.message.match(patterns[message.ruleId]);
  if (!matched)
    throw new Error(`Unrecognized metric output: ${message.message}`);
  const offset =
    source
      .split("\n")
      .slice(0, message.line - 1)
      .reduce((n, line) => n + line.length + 1, 0) +
    message.column -
    1;
  const enclosing = index
    .filter((node) => node.start <= offset && node.end >= offset)
    .sort((a, b) => a.end - a.start - (b.end - b.start))[0];
  return {
    comparison: "metric",
    symbol: enclosing?.name ?? "<module>",
    value: Number(matched[1]),
    limit: Number(matched[2]),
  };
}
