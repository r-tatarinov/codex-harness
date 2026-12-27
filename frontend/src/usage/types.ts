export interface Limit {
  usedPercent: number;
  resetsAt: number | null;
  windowDurationMins: number | null;
}
export interface Meter {
  limitId: string | null;
  limitName: string | null;
  normalModelSlug: string | null;
  primary: Limit | null;
  secondary: Limit | null;
  credits: {
    balance: string | null;
    unlimited: boolean;
    hasCredits: boolean;
  } | null;
  individualLimit: {
    limit: string;
    used: string;
    remainingPercent: number;
    resetsAt: number;
    unit: string;
  } | null;
  spendControlReached: boolean | null;
  rateLimitReachedType: string | null;
}
export interface ResetCredit {
  id: string;
  status: string;
  resetType: string;
  title: string | null;
  description: string | null;
  expiresAt: number | null;
}
export interface AccountInfo {
  verified: boolean;
  account: {
    type: string;
    email: string | null;
    planType: string | null;
    workspaceName: string | null;
  } | null;
  limits: {
    rateLimits: Meter;
    rateLimitsByLimitId: Record<string, Meter> | null;
    ordinaryUsageAllowed: boolean | null;
    rateLimitResetCredits: {
      availableCount: number;
      credits: ResetCredit[] | null;
    } | null;
  } | null;
}
export interface ResetPreview {
  id: string;
  account: AccountInfo;
  credit: ResetCredit | null;
}
export type ResetOutcome =
  "reset" | "alreadyRedeemed" | "nothingToReset" | "noCredit";
export interface AccountUsage {
  dailyUsageBuckets: { startDate: string; tokens: number }[] | null;
  summary: {
    lifetimeTokens: number | null;
    peakDailyTokens: number | null;
    longestRunningTurnSec: number | null;
    currentStreakDays: number | null;
    longestStreakDays: number | null;
  };
}
export interface UsageRoutes {
  "/account": AccountInfo;
  "/account/usage": AccountUsage | null;
  "/account/reset/preview": ResetPreview;
  "/account/reset/confirm": { outcome: ResetOutcome };
}
export interface UsagePayloads {
  "/account/reset/preview": { creditId: string | null };
  "/account/reset/confirm": { id: string; confirmed: true };
}

export interface DailyRow {
  day: string;
  model: string;
  effort: string;
  agent: string;
  tokens?: number;
  input?: number;
  cached?: number;
  output?: number;
  reasoning?: number;
  turns: number;
  calls: number;
  duration: number;
  timed: number;
}
export interface UsageSession {
  id: string;
  workspace: string;
  title: string;
  archived: boolean;
  unknown: boolean;
  rows: DailyRow[];
}
export interface Snapshot {
  day: string;
  time: number;
  meter: string;
  minutes?: number;
  percent?: number;
  balance?: string;
}
export interface UsageReport {
  identified: boolean;
  today: string;
  sessions: UsageSession[];
  limits: Snapshot[];
  unknown: number;
  skipped: number;
  partial: number;
  legacy: number;
}
