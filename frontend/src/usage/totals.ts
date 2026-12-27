import { t } from "../i18n";
import { elapsed, number } from "./format";
import type { DailyRow, UsageSession } from "./types";
import type { Period } from "./period";

export const metrics = {
  tokens: "totalTokens",
  input: "inputTokens",
  output: "outputTokens",
  cached: "cachedTokens",
  reasoning: "reasoningTokens",
  turns: "userTurns",
  calls: "modelCalls",
  sessions: "sessionCount",
  duration: "taskDuration",
  average: "averageDuration",
} as const;
export const dimensions = {
  model: "modelChat",
  workspace: "workspace",
  effort: "effortLabel",
  agent: "roleLabel",
  session: "sessionChat",
} as const;
export type Metric = keyof typeof metrics;
export type Dimension = keyof typeof dimensions;
export type Filters = Record<Dimension, string[]>;
export type Row = DailyRow & { workspace: string; session: string };
export interface Series {
  label: string;
  values: (number | null)[];
}
export const filterKeys = [
  "model",
  "workspace",
  "session",
  "effort",
  "agent",
] as const;

export function rowsFrom(sessions: UsageSession[]): Row[] {
  return sessions.flatMap((s) =>
    s.rows.map((row) => ({ ...row, session: s.id, workspace: s.workspace })),
  );
}
export function selectRows(rows: Row[], filters: Filters): Row[] {
  const active = filterKeys.filter((key) => filters[key].length);
  return rows.filter((row) =>
    active.every((key) => filters[key].includes(row[key])),
  );
}

export function display(metric: Metric, value: number | null): string {
  if (metric === "duration" || metric === "average") return elapsed(value);
  return number(value);
}

export function summarize(rows: Row[]): Record<Metric, number | null> {
  let timed = 0;
  let duration = 0;
  let turns = 0;
  let calls = 0;
  const sessions = new Set<string>();
  const tokens: Record<
    "tokens" | "input" | "output" | "cached" | "reasoning",
    number | null
  > = {
    tokens: null,
    input: null,
    output: null,
    cached: null,
    reasoning: null,
  };
  for (const row of rows) {
    sessions.add(row.session);
    turns += row.turns;
    calls += row.calls;
    duration += row.duration;
    timed += row.timed;
    for (const field of [
      "tokens",
      "input",
      "output",
      "cached",
      "reasoning",
    ] as const) {
      if (row[field] !== undefined)
        tokens[field] = (tokens[field] ?? 0) + row[field];
    }
  }
  return {
    ...tokens,
    turns: rows.length ? turns : null,
    calls: rows.length ? calls : null,
    sessions: sessions.size || null,
    duration: timed ? duration : null,
    average: timed ? Math.round(duration / timed) : null,
  };
}

export function inRange(rows: Row[], period: Period, previous = false): Row[] {
  return rows.filter((row) => period.days.get(row.day)?.previous === previous);
}

export function seriesFor<T extends { day: string }>(
  rows: T[],
  period: Period,
  name: (row: T) => string,
  value: (entries: T[]) => number | null,
): Series[] {
  const current = new Map<string, T[][]>();
  const previous = new Map<string, T[][]>();
  for (const row of rows) {
    const slot = period.days.get(row.day);
    if (!slot) continue;
    const groups = slot.previous ? previous : current;
    const title =
      name(row) + (slot.previous ? " · " + t("previousPeriod") : "");
    let entries = groups.get(title);
    if (!entries) {
      entries = period.columns.map(() => []);
      groups.set(title, entries);
    }
    entries[slot.index]?.push(row);
  }
  const series = [];
  for (const [label, entries] of [...current, ...previous]) {
    const values = entries.map((group) => (group.length ? value(group) : null));
    if (values.some((v) => v !== null)) series.push({ label, values });
  }
  return series;
}
