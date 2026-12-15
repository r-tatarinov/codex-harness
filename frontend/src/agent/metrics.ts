import { type Ref, ref } from "vue";
import { useTimeoutPoll } from "@vueuse/core";
import { request } from "../api";
import type { AgentPayloads, Metrics } from "./types";
export function useMetrics(
  scope: AgentPayloads["/resources"],
  period: number,
): { metrics: Ref<Metrics | undefined>; failure: Ref<string> } {
  const metrics = ref<Metrics>();
  const failure = ref("");
  useTimeoutPoll(
    async () => {
      if (document.hidden) return;
      try {
        metrics.value = await request("/resources", scope);
        failure.value = "";
      } catch (error) {
        if (error instanceof Error) failure.value = error.message;
      }
    },
    period,
    { immediateCallback: true },
  );
  return { metrics, failure };
}
