import crypto from "node:crypto";
import { cookies } from "next/headers";
import { NextResponse, after } from "next/server";
import { ACCESS_COOKIE, readAccessCookie } from "@/lib/access";
import {
  SIGNED_IN_DAILY_AGENT_QUESTIONS,
  peekAgentQuota,
  withAgentQuota,
} from "@/lib/agent-quota";
import { buildAgentContext, championSlugFromQuestion, resolveAgentAnswer } from "@/lib/agent-context";
import { runAdvisorTask } from "@/lib/advisor-task";
import type { AgentHistoryMessage } from "@/lib/agent-types";
import { clientIp } from "@/lib/quota";
import { kvGetJson, kvSetJson } from "@/lib/kv";
import { CURRENT_PATCH } from "@/lib/patch";
import { isAdmin, readSession, SESSION_COOKIE } from "@/lib/session";
import { trackEvent } from "@/lib/stats";
import { recordModelUsage, takeUsage } from "@/lib/model-usage";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
export const maxDuration = 90;

// Leave time to return the quota reservation before Vercel stops the handler.
const TIMEOUT_MS = Math.min(80_000, Math.max(10_000, Number(process.env.AGENT_TIMEOUT_MS) || 60_000));
const AGENT_CACHE_TTL_SECONDS = 12 * 60 * 60;
const PUBLIC_ERROR = "The WRTrueMeta agent is temporarily unavailable. Please try again later.";

type Body = {
  question?: unknown;
  pathname?: unknown;
  championSlug?: unknown;
  history?: unknown;
};

type CachedAgentAnswer = {
  answer: string;
  evidence: string[];
  followUps: string[];
  actions: { label: string; href: string }[];
};

function cleanText(value: unknown, limit: number): string {
  if (typeof value !== "string") return "";
  return value.replace(/[\u0000-\u001f\u007f]/g, " ").replace(/\s+/g, " ").trim().slice(0, limit);
}

function cleanHistory(value: unknown): AgentHistoryMessage[] {
  if (!Array.isArray(value)) return [];
  return value.slice(-6).flatMap((entry) => {
    if (!entry || typeof entry !== "object") return [];
    const raw = entry as { role?: unknown; content?: unknown };
    const role = raw.role === "user" || raw.role === "assistant" ? raw.role : null;
    const content = cleanText(raw.content, 600);
    return role && content ? [{ role, content }] : [];
  });
}

function agentCacheKey(question: string, context: ReturnType<typeof buildAgentContext>): string {
  // Include the page, named champion and collection dates so a deploy or fresh
  // regional scrape naturally gets a new answer without storing the full data
  // snapshot in the key itself.
  // v5: answers authored before the switch to Flash Lite use the old cache.
  // The patch is in the key because an answer about "the latest patch" is
  // wrong the moment the next one lands, and the TTL is twelve hours.
  const identity = JSON.stringify({
    v: 5,
    patch: CURRENT_PATCH,
    question: question.toLowerCase().replace(/\s+/g, " ").trim(),
    page: context.page,
    champion: context.championSlug ?? "",
    collected: context.site.regions.map((region) => [region.region, region.collectedOn, region.playerPoolPerChampion]),
  });
  return `cache:agent:answer:${crypto.createHash("sha256").update(identity).digest("hex").slice(0, 32)}`;
}

function modelActions(context: ReturnType<typeof buildAgentContext>) {
  if (context.champion) return [
    { label: "Open champion profile", href: `/champions/${context.champion.slug}` },
    { label: "Open Build Studio", href: `/build?champion=${context.champion.slug}&tab=generate` },
  ];
  if (context.page === "tier list") return [
    { label: "Open tier list", href: "/tier-list" },
    { label: "Read methodology", href: "/methodology" },
  ];
  if (context.page === "leaderboard") return [
    { label: "Open leaderboard", href: "/leaderboard" },
    { label: "Read methodology", href: "/methodology" },
  ];
  if (context.page === "meta overview") return [
    { label: "Open meta overview", href: "/meta" },
    { label: "Compare regions", href: "/regions" },
  ];
  if (context.page === "item catalogue") return [{ label: "Open items", href: "/items" }];
  if (context.page === "runes and spells") return [{ label: "Open runes and spells", href: "/runes-spells" }];
  if (context.page === "Build Studio") return [{ label: "Open Build Studio", href: "/build" }];
  return [
    { label: "Explore tier list", href: "/tier-list" },
    { label: "Read methodology", href: "/methodology" },
  ];
}

async function identity(request: Request) {
  const store = await cookies();
  const user = readSession(store.get(SESSION_COOKIE)?.value);
  const access = readAccessCookie(store.get(ACCESS_COOKIE)?.value);
  return { user, ip: clientIp(request), unlimited: Boolean(access?.unlimited || isAdmin(user)) };
}

export async function GET(request: Request) {
  const { user, ip, unlimited } = await identity(request);
  const quota = await peekAgentQuota(user, ip, unlimited);
  return NextResponse.json({ quota }, { headers: { "Cache-Control": "private, no-store, max-age=0" } });
}

export async function POST(request: Request) {
  let body: Body;
  try { body = await request.json(); } catch {
    return NextResponse.json({ error: "Invalid request." }, { status: 400 });
  }
  const question = cleanText(body.question, 500);
  if (!question) return NextResponse.json({ error: "Ask a question first." }, { status: 400 });
  const pathname = cleanText(body.pathname, 160) || "/";
  const championSlug = cleanText(body.championSlug, 60).toLowerCase().replace(/[^a-z0-9-]/g, "");
  // A named champion wins over the page champion: asking about Caitlyn while
  // reading Jinx should not silently ground the answer in Jinx's data.
  const context = buildAgentContext(pathname, championSlugFromQuestion(question) || championSlug, question);

  const grounded = resolveAgentAnswer(question, context);
  if (grounded) {
    after(() => trackEvent("agent_data_answered"));
    return NextResponse.json(grounded, { headers: { "Cache-Control": "private, no-store, max-age=0" } });
  }

  const cacheKey = agentCacheKey(question, context);
  const cached = await kvGetJson<CachedAgentAnswer | null>(cacheKey, null);
  if (cached?.answer) {
    const { user, ip, unlimited } = await identity(request);
    const quota = await peekAgentQuota(user, ip, unlimited);
    after(() => trackEvent("agent_cache_hit"));
    return NextResponse.json({ ...cached, source: "model", quota }, { headers: { "Cache-Control": "private, no-store, max-age=0" } });
  }

  const { user, ip, unlimited } = await identity(request);
  const history = cleanHistory(body.history);
  const attempt = await withAgentQuota(user, ip, unlimited, async () => {
    const result = await runAdvisorTask({ task: "site-agent", question, context, history }, "web.site_agent", TIMEOUT_MS);
    if (!result.ok) return null;
    const usage = takeUsage(result.data);
    after(() => recordModelUsage("agent", usage));
    const answer = cleanText(result.data.answer, 2_400);
    return answer ? { answer, data: result.data } : null;
  });
  if (attempt.kind === "limited") {
    after(() => trackEvent("agent_limit_reached"));
    const hours = Math.max(1, Math.ceil((attempt.quota.resetAt - Date.now()) / 3_600_000));
    return NextResponse.json({
      error: attempt.quota.canUnlockBySigningIn
        ? `Your free AI question is used. Sign in for ${SIGNED_IN_DAILY_AGENT_QUESTIONS} per day, or try again in ~${hours}h. Site-data questions remain unlimited.`
        : `Daily AI question limit reached (${attempt.quota.limit}/day). It resets in ~${hours}h. Site-data questions remain unlimited.`,
      quota: attempt.quota,
    }, { status: 429, headers: { "Cache-Control": "private, no-store, max-age=0" } });
  }

  if (attempt.kind === "failed") {
    return NextResponse.json({ error: PUBLIC_ERROR, quota: attempt.quota }, {
      status: 502,
      headers: { "Cache-Control": "private, no-store, max-age=0" },
    });
  }

  const { answer, data } = attempt.answer;
  after(() => trackEvent("agent_model_answered"));
  const response = {
    answer,
    source: "model",
    evidence: Array.isArray(data.evidence)
      ? data.evidence.map((entry) => cleanText(entry, 240)).filter(Boolean).slice(0, 4)
      : [],
    followUps: Array.isArray(data.followUps)
      ? data.followUps.map((entry) => cleanText(entry, 160)).filter(Boolean).slice(0, 3)
      : [],
    actions: modelActions(context),
    quota: attempt.quota,
  };
  const cacheEntry: CachedAgentAnswer = {
    answer,
    evidence: response.evidence,
    followUps: response.followUps,
    actions: response.actions,
  };
  after(async () => {
    try { await kvSetJson(cacheKey, cacheEntry, AGENT_CACHE_TTL_SECONDS); } catch { /* caching is best effort */ }
  });
  return NextResponse.json(response, { headers: { "Cache-Control": "private, no-store, max-age=0" } });
}

