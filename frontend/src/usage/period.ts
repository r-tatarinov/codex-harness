import {
  parseDate,
  startOfMonth,
  startOfWeek,
  type CalendarDate,
} from "@internationalized/date";
import { locale } from "../i18n";

export const presets = [
  "today",
  "yesterday",
  "last7",
  "last30",
  "thisMonth",
  "allTime",
] as const;
export type Preset = (typeof presets)[number];
export type Group = "dayGroup" | "weekGroup" | "monthGroup";
export interface Dates {
  start: string;
  end: string;
}
export interface Column extends Dates {
  previous?: Dates;
}
export interface Period {
  columns: Column[];
  days: Map<string, { index: number; previous: boolean }>;
  range: Dates;
  previous?: Dates;
}

export function quickDates(
  preset: Preset,
  today: string,
  earliest: string,
): Dates {
  const end = parseDate(today);
  switch (preset) {
    case "allTime":
      return { start: earliest, end: today };
    case "thisMonth":
      return { start: startOfMonth(end).toString(), end: today };
    case "yesterday": {
      const day = end.subtract({ days: 1 }).toString();
      return { start: day, end: day };
    }
    default: {
      const days = { today: 0, last7: 6, last30: 29 };
      return {
        start: end.subtract({ days: days[preset] }).toString(),
        end: today,
      };
    }
  }
}

function bucket(date: CalendarDate, group: Group): CalendarDate {
  if (group === "weekGroup") return startOfWeek(date, "en-GB");
  if (group === "monthGroup") return startOfMonth(date);
  return date;
}

export function timeline(range: Dates, group: Group, compare: boolean): Period {
  const start = parseDate(range.start);
  const end = parseDate(range.end);
  const result: Period = { range, columns: [], days: new Map() };
  const length = end.compare(start) + 1;
  if (compare)
    result.previous = {
      start: start.subtract({ days: length }).toString(),
      end: start.subtract({ days: 1 }).toString(),
    };
  let current = "";
  let column: Column | undefined;
  for (let date = start; date.compare(end) <= 0; date = date.add({ days: 1 })) {
    const key = bucket(date, group).toString();
    const day = date.toString();
    if (!column || current !== key) {
      column = { start: day, end: day };
      result.columns.push(column);
      current = key;
    }
    const index = result.columns.length - 1;
    column.end = day;
    result.days.set(day, { index, previous: false });
    if (!compare) continue;
    const previous = date.subtract({ days: length }).toString();
    column.previous = {
      start: column.previous?.start ?? previous,
      end: previous,
    };
    result.days.set(previous, { index, previous: true });
  }
  return result;
}

export function dateLabel(iso: string, year = true): string {
  return new Date(iso + "T00:00:00Z").toLocaleDateString(locale.value, {
    timeZone: "UTC",
    day: "numeric",
    month: "short",
    year: year ? "numeric" : undefined,
  });
}
export function rangeLabel(dates: Dates): string {
  if (dates.start === dates.end) return dateLabel(dates.start);
  return (
    dateLabel(dates.start, dates.start.slice(0, 4) !== dates.end.slice(0, 4)) +
    " – " +
    dateLabel(dates.end)
  );
}
export function columnLabel(column: Column): string {
  const current = rangeLabel(column);
  return column.previous
    ? current + " / " + rangeLabel(column.previous)
    : current;
}
