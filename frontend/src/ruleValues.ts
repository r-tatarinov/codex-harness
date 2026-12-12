import type { Draft, Json, Rule } from "./types";
import { t } from "./i18n";

export function severityOf(value: Json): number {
  const first: Json | undefined = Array.isArray(value) ? value[0] : value;
  if (first === "off" || first === 0) return 0;
  if (first === "warn" || first === 1) return 1;
  return 2;
}

function displayValue(value: Json): string {
  if (value === null) return "—";
  if (typeof value === "boolean") return value ? t("enabled") : t("disabled");
  if (typeof value === "string") return value;
  return JSON.stringify(value);
}

export function summaryValue(rule: Rule, value: Json): string {
  if (rule.inherits_when_off && value === false) return t("wInherited");
  if (rule.kind === "list" && Array.isArray(value)) {
    return value.map(displayValue).join(", ") || "—";
  }
  if (rule.kind !== "eslint") return displayValue(value);
  const labels = [t("wOff"), t("wWarning"), t("wError")];
  const options = Array.isArray(value) ? value.slice(1).map(displayValue) : [];
  return [labels[severityOf(value)], ...options].join(" · ");
}

export function setValue(draft: Draft, rule: Rule, value: Json): void {
  let target: Record<string, Json>;
  const tool =
    rule.scope === "python" ? draft.python.tools[rule.analyzer] : undefined;
  if (rule.scope === "python" && !tool) throw new Error(t("draftChanged"));
  if (tool) {
    target = tool[rule.section] ??= {};
  } else {
    if (rule.section === "options") throw new Error(t("wReadOnly"));
    target = draft.settings[rule.section];
  }
  if (value === null) {
    Reflect.deleteProperty(target, rule.key);
    if (tool && !Object.keys(target).length) tool[rule.section] = null;
    return;
  }
  target[rule.key] = value;
}
