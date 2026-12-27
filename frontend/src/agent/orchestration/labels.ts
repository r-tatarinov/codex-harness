import { t } from "../../i18n";
import { orchestrationMessages } from "./messages";
import type { AgentNode, Profiles } from "./types";

function isLabel(key: string): key is keyof typeof orchestrationMessages {
  return Object.hasOwn(orchestrationMessages, key);
}

export function agentLabel(key: string, prefix = "role_"): string {
  const id = prefix + key;
  return isLabel(id) ? t(id) : key;
}
export function agentName(agent: AgentNode): string {
  const role = agent.role?.split("/").at(-1);
  return role ? agentLabel(role) : (agent.name ?? t("role_subagent"));
}

export function profileItems(
  profiles: Profiles,
): { value: string; label: string }[] {
  return Object.entries(profiles).map(([value, profile]) => ({
    value,
    label: profile.name,
  }));
}
