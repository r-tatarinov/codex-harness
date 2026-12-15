import { locale, t } from "../i18n";
import type { Limit, Meter } from "./types";

export function number(value: number | null | undefined): string {
  return value === null || value === undefined
    ? "—"
    : value.toLocaleString(locale.value);
}

export function moment(seconds: number | null): string {
  if (seconds === null) return "—";
  return new Date(seconds * 1000).toLocaleString(locale.value, {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

export function interval(minutes: number | null): string {
  if (!minutes) return t("limitsChat");
  const units = [
    [10080, "week"],
    [1440, "day"],
    [60, "hour"],
    [1, "minute"],
  ] as const;
  const [scale, unit] =
    units.find(([scale]) => minutes % scale === 0) ?? units[3];
  return (minutes / scale).toLocaleString(locale.value, {
    style: "unit",
    unit,
    unitDisplay: "short",
  });
}

export function elapsed(milliseconds: number | null): string {
  if (milliseconds === null) return "—";
  if (milliseconds < 1000)
    return milliseconds.toLocaleString(locale.value, {
      style: "unit",
      unit: "millisecond",
    });
  const seconds = Math.floor(milliseconds / 1000);
  const fields = [
    Math.floor(seconds / 3600),
    Math.floor(seconds / 60) % 60,
    seconds % 60,
  ];
  return fields.map((v) => v.toString().padStart(2, "0")).join(":");
}

export function windows(meter: Meter | null | undefined): Limit[] {
  return [meter?.primary, meter?.secondary].filter((entry) => !!entry);
}

export function remaining(limit: Limit): number {
  return Math.max(0, 100 - limit.usedPercent);
}
