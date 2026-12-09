import crypto from "node:crypto";
import { dayKey, kvAdjustBoundedCounter, kvGetNumber } from "@/lib/kv";
import type { SessionUser } from "@/lib/session";
import {
  ANON_DAILY_AGENT_QUESTIONS,
  SIGNED_IN_DAILY_AGENT_QUESTIONS,
} from "@/lib/agent-quota-limits";

export { ANON_DAILY_AGENT_QUESTIONS, SIGNED_IN_DAILY_AGENT_QUESTIONS };

const DAY_SECONDS = 60 * 60 * 24;

export interface AgentQuotaState {
  used: number;
  limit: number;
  remaining: number;
  signedIn: boolean;
  canUnlockBySigningIn: boolean;
  resetAt: number;
  unlimited?: boolean;
}

function nextUtcMidnight(now: Date): number {
  return Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate() + 1);
}

function ipKey(ip: string): string {
  return crypto.createHash("sha256").update(ip).digest("hex").slice(0, 20);
}

function keyFor(user: SessionUser | null, ip: string, date: Date): string {
  return user
    ? `quota:agent:u:${user.sub}:${dayKey(date)}`
    : `quota:agent:ip:${ipKey(ip)}:${dayKey(date)}`;
}

function questionLimit(user: SessionUser | null): number {
  return user ? SIGNED_IN_DAILY_AGENT_QUESTIONS : ANON_DAILY_AGENT_QUESTIONS;
}

function state(used: number, user: SessionUser | null, unlimited: boolean, date: Date): AgentQuotaState {
  const limit = unlimited ? Number.POSITIVE_INFINITY : questionLimit(user);
  const remaining = Math.max(0, limit - used);
  return {
    used,
    limit,
    remaining,
    signedIn: Boolean(user),
    canUnlockBySigningIn: !user && remaining === 0,
    resetAt: nextUtcMidnight(date),
    ...(unlimited ? { unlimited: true } : {}),
  };
}

export async function peekAgentQuota(
  user: SessionUser | null,
  ip: string,
  unlimited = false,
): Promise<AgentQuotaState> {
  const now = new Date();
  const used = await kvGetNumber(keyFor(user, ip, now));
  return state(used, user, unlimited, now);
}

type AnswerAttempt<T> =
  | { kind: "answered"; answer: T; quota: AgentQuotaState }
  | { kind: "limited"; quota: AgentQuotaState }
  | { kind: "failed"; quota?: AgentQuotaState };

/** Reserve a question while AI is working and charge it only if it yields an answer. */
export async function withAgentQuota<T>(
  user: SessionUser | null,
  ip: string,
  unlimited: boolean,
  generate: () => Promise<T | null>,
): Promise<AnswerAttempt<T>> {
  const started = new Date();
  const key = keyFor(user, ip, started);
  let reservation: Awaited<ReturnType<typeof kvAdjustBoundedCounter>>;
  try {
    reservation = await kvAdjustBoundedCounter(key, 1, DAY_SECONDS, unlimited ? undefined : questionLimit(user));
  } catch {
    return { kind: "failed" };
  }
  if (!reservation.changed) {
    return { kind: "limited", quota: state(reservation.used, user, unlimited, started) };
  }

  let answer: T | null = null;
  try { answer = await generate(); } catch { /* a failed request releases its reservation */ }
  if (answer !== null) {
    return { kind: "answered", answer, quota: state(reservation.used, user, unlimited, started) };
  }

  try {
    // Refund the day that reserved the slot, even if the request crossed midnight.
    const { used } = await kvAdjustBoundedCounter(key, -1, DAY_SECONDS);
    const now = new Date();
    const quota = dayKey(started) === dayKey(now)
      ? state(used, user, unlimited, now)
      : await peekAgentQuota(user, ip, unlimited);
    return { kind: "failed", quota };
  } catch {
    return { kind: "failed" };
  }
}

