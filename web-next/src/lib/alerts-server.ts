import "server-only";
import { createHash } from "node:crypto";
import webpush from "web-push";
import { kvDelete, kvGetJson, kvSetAdd, kvSetJson } from "@/lib/kv";
import { ALERT_TOPIC_IDS, MAX_FOLLOWED_CHAMPIONS, VAPID_PUBLIC_KEY } from "@/lib/alert-topics";
import { CHANGELOG } from "@/lib/announcement";
import { BUILD_STUDIO_VERSION, OVERLAY_VERSION } from "@/lib/flags";
import { getPosts } from "@/lib/blog";
import siteEu from "@/data/site.json";
import siteNa from "@/data/site_na.json";
import siteSea from "@/data/site_sea.json";
import loadouts from "@/data/cn_loadouts.json";
import pulseEu from "@/data/ladder_pulse.json";
import pulseNa from "@/data/ladder_pulse_na.json";
import pulseSea from "@/data/ladder_pulse_sea.json";
import movers from "@/data/cn_movers.json";
import patchImpact from "@/data/cn_patch_impact.json";
import news from "@/data/news.json";
import roster from "@/data/roster.json";
import newChampions from "@/data/new_champions.json";
import skins from "@/data/wr_skins.json";

/**
 * Browser alerts (Web Push), server side.
 *
 * Subscriptions: one KV record per browser, keyed by a hash of its push
 * endpoint, plus one index record listing the ids. No account and nothing
 * personal: a push endpoint, the topics ticked, the champions followed.
 *
 * Dispatch: the site's data arrives by deploy (the daily job commits and
 * redeploys; boards and loadouts are committed by hand). So "what changed"
 * is read off the data bundled into this deployment and compared with the
 * versions last alerted on, kept in KV. A topic fires once per new version,
 * which makes dispatch idempotent: calling it twice, or from a schedule that
 * runs every hour, cannot send anything twice. The first dispatch ever only
 * records the versions, so turning the feature on does not replay history.
 *
 * Local dev shares the production KV (.env.local), so everything here is
 * namespaced "dev:" outside production.
 */

const NS = process.env.NODE_ENV === "production" ? "" : "dev:";
const SUB = (id: string) => `${NS}alerts:sub:${id}`;
const INDEX = `${NS}alerts:index`;
const STATE = `${NS}alerts:state`;
const LOCK = `${NS}alerts:lock`;
const SITE = "https://wrtruemeta.com";

/** Push services the browsers actually use. Anything else is refused, so the
 *  subscribe endpoint cannot be used to make this server POST to arbitrary
 *  URLs. */
const PUSH_HOSTS = [
  /(^|\.)fcm\.googleapis\.com$/, /(^|\.)push\.services\.mozilla\.com$/,
  /(^|\.)notify\.windows\.com$/, /(^|\.)push\.apple\.com$/,
];

export interface PushSub { endpoint: string; keys: { p256dh: string; auth: string } }
export interface AlertRecord {
  sub: PushSub;
  topics: string[];
  champions: string[];
  created: string;
  updated: string;
}

export const alertsConfigured = () => Boolean(process.env.VAPID_PRIVATE_KEY);

let vapidSet = false;
function vapid(): boolean {
  if (vapidSet) return true;
  const priv = process.env.VAPID_PRIVATE_KEY;
  if (!priv) return false;
  webpush.setVapidDetails("mailto:support@wrtruemeta.com", VAPID_PUBLIC_KEY, priv);
  vapidSet = true;
  return true;
}

export const subId = (endpoint: string) => createHash("sha256").update(endpoint).digest("hex").slice(0, 24);

export function validSub(raw: unknown): PushSub | null {
  const s = raw as PushSub | null;
  if (!s || typeof s.endpoint !== "string" || s.endpoint.length > 1000) return null;
  if (!s.keys || typeof s.keys.p256dh !== "string" || typeof s.keys.auth !== "string") return null;
  let host: string;
  try {
    const url = new URL(s.endpoint);
    if (url.protocol !== "https:") return null;
    host = url.hostname;
  } catch {
    return null;
  }
  if (!PUSH_HOSTS.some((re) => re.test(host))) return null;
  return { endpoint: s.endpoint, keys: { p256dh: s.keys.p256dh.slice(0, 200), auth: s.keys.auth.slice(0, 100) } };
}

const championSlugs = new Set(
  Object.values(roster as Record<string, { slug?: string }>).map((c) => c.slug).filter(Boolean) as string[]);

export function cleanTopics(raw: unknown): string[] {
  return Array.isArray(raw) ? [...new Set(raw.filter((t): t is string => typeof t === "string" && ALERT_TOPIC_IDS.has(t)))] : [];
}
export function cleanChampions(raw: unknown): string[] {
  return Array.isArray(raw)
    ? [...new Set(raw.filter((c): c is string => typeof c === "string" && championSlugs.has(c)))].slice(0, MAX_FOLLOWED_CHAMPIONS)
    : [];
}

async function readIndex(): Promise<string[]> {
  return kvGetJson<string[]>(INDEX, []);
}

export async function saveSubscription(sub: PushSub, topics: string[], champions: string[]): Promise<AlertRecord> {
  const id = subId(sub.endpoint);
  const now = new Date().toISOString();
  const prev = await kvGetJson<AlertRecord | null>(SUB(id), null);
  const record: AlertRecord = { sub, topics, champions, created: prev?.created ?? now, updated: now };
  await kvSetJson(SUB(id), record);
  const index = await readIndex();
  if (!index.includes(id)) await kvSetJson(INDEX, [...index, id]);
  return record;
}

export async function getSubscription(endpoint: string): Promise<AlertRecord | null> {
  return kvGetJson<AlertRecord | null>(SUB(subId(endpoint)), null);
}

export async function removeSubscription(endpoint: string): Promise<void> {
  const id = subId(endpoint);
  await kvDelete(SUB(id));
  const index = await readIndex();
  if (index.includes(id)) await kvSetJson(INDEX, index.filter((x) => x !== id));
}

export interface AlertMessage { title: string; body: string; url: string; tag: string }

/** Send to one browser. Returns false when the browser has unsubscribed or the
 *  endpoint is gone (404/410), so the caller can drop it. */
export async function sendTo(sub: PushSub, msg: AlertMessage): Promise<"ok" | "gone" | "error"> {
  if (!vapid()) return "error";
  try {
    await webpush.sendNotification(sub, JSON.stringify(msg), { TTL: 60 * 60 * 24 * 2, urgency: "low" });
    return "ok";
  } catch (error) {
    const code = (error as { statusCode?: number }).statusCode;
    return code === 404 || code === 410 ? "gone" : "error";
  }
}

// ---------------------------------------------------------------- versions

type Board = { collectedOn?: string; champions: { name: string; slug: string; tier?: string; wr?: number; wrDelta?: number | null; tierMoved?: string | null; prevTier?: string | null }[] };
const BOARDS: { topic: string; region: string; data: Board }[] = [
  { topic: "board-eu", region: "EU", data: siteEu as unknown as Board },
  { topic: "board-na", region: "NA", data: siteNa as unknown as Board },
  { topic: "board-sea", region: "SEA", data: siteSea as unknown as Board },
];

type NewsArticle = { title: string; date?: string; url?: string; category?: string };
const isPatchNotes = (a: NewsArticle) => /patch notes/i.test(a.title);

function skinNames(): string[] {
  const out: string[] = [];
  for (const list of Object.values((skins as { champions: Record<string, { name: string }[]> }).champions)) {
    for (const s of list) out.push(s.name);
  }
  return out;
}

function championNames(): string[] {
  return [...Object.keys(roster as Record<string, unknown>),
    ...((newChampions as { champions: { name: string }[] }).champions.map((c) => c.name))];
}

/** The version of every topic in THIS deployment. A change in any value is
 *  what fires its topic. */
export function currentVersions(): Record<string, string> {
  const articles = (news as { articles: NewsArticle[] }).articles ?? [];
  const patch = articles.find(isPatchNotes);
  const other = articles.find((a) => !isPatchNotes(a));
  const patches = Object.keys((patchImpact as { patches: Record<string, unknown> }).patches ?? {});
  const v: Record<string, string> = {
    "site-updates": CHANGELOG[0] ? `${CHANGELOG[0].date}|${CHANGELOG[0].title}` : "",
    "build-studio": BUILD_STUDIO_VERSION,
    "overlay": OVERLAY_VERSION,
    "blog": getPosts()[0]?.slug ?? "",
    "loadouts": String((loadouts as { generatedAt?: string }).generatedAt ?? "").slice(0, 10),
    "top-builds": [pulseEu, pulseNa, pulseSea].map((p) => String((p as { generatedAt?: string }).generatedAt ?? "").slice(0, 10)).join("|"),
    "patch-movers": String((movers as { patch?: string }).patch ?? ""),
    "patch-impact": patches[patches.length - 1] ?? "",
    "patch-notes": patch?.url ?? patch?.title ?? "",
    "riot-news": other?.url ?? other?.title ?? "",
  };
  for (const b of BOARDS) v[b.topic] = b.data.collectedOn ?? "";
  return v;
}

interface State { versions: Record<string, string>; champions: string[]; skins: string[] }

function tierMoves(board: Board): string[] {
  return board.champions
    .filter((c) => c.tierMoved && c.prevTier && c.tier && c.prevTier !== c.tier)
    .map((c) => `${c.name} ${c.prevTier} to ${c.tier}`);
}

const fmtWr = (c: Board["champions"][number]) =>
  `${c.tier ?? "?"} tier, ${c.wr?.toFixed(1)}%${typeof c.wrDelta === "number" ? ` (${c.wrDelta >= 0 ? "+" : ""}${c.wrDelta.toFixed(1)})` : ""}`;

/** Messages for everything that changed since `prev`. Topic-wide messages go
 *  to everyone on the topic; my-champions messages are per subscriber. */
function changes(prev: State, versions: Record<string, string>) {
  const broadcast: { topic: string; msg: AlertMessage }[] = [];
  const boardsChanged: typeof BOARDS = [];
  const changed = (t: string) => versions[t] && versions[t] !== prev.versions[t];

  if (changed("site-updates")) {
    const e = CHANGELOG[0];
    broadcast.push({ topic: "site-updates", msg: { title: "WrTrueMeta update", body: e.title, url: "/updates", tag: "site-updates" } });
  }
  if (changed("build-studio")) broadcast.push({ topic: "build-studio", msg: { title: `Build Studio ${versions["build-studio"]} is out`, body: "See what is new in the Build Studio.", url: "/build", tag: "build-studio" } });
  if (changed("overlay")) broadcast.push({ topic: "overlay", msg: { title: `Overlay ${versions.overlay}`, body: "A new version of the overlay app is available.", url: "/overlay", tag: "overlay" } });
  if (changed("blog")) {
    const p = getPosts()[0];
    broadcast.push({ topic: "blog", msg: { title: "New article", body: p.title, url: `/blog/${p.slug}`, tag: "blog" } });
  }
  if (changed("loadouts")) broadcast.push({ topic: "loadouts", msg: { title: "Pro loadouts refreshed", body: "China's Legendary-queue builds, runes and spells have been re-read.", url: "/build?tab=ranked", tag: "loadouts" } });
  if (changed("top-builds")) broadcast.push({ topic: "top-builds", msg: { title: "Top-player builds refreshed", body: "The most-built items and runes of each server's top players are updated.", url: "/build?tab=ranked", tag: "top-builds" } });
  if (changed("patch-movers")) broadcast.push({ topic: "patch-movers", msg: { title: `Patch ${versions["patch-movers"]} movers`, body: "The biggest winners and losers of the patch.", url: "/movers", tag: "patch-movers" } });
  if (changed("patch-impact")) broadcast.push({ topic: "patch-impact", msg: { title: `Patch ${versions["patch-impact"]} impact report`, body: "How the buffs and nerfs actually moved win rates.", url: "/patch-impact", tag: "patch-impact" } });

  const articles = (news as { articles: NewsArticle[] }).articles ?? [];
  if (changed("patch-notes")) {
    const a = articles.find(isPatchNotes)!;
    broadcast.push({ topic: "patch-notes", msg: { title: "New Wild Rift patch notes", body: a.title, url: a.url ?? "/updates", tag: "patch-notes" } });
  }
  if (changed("riot-news")) {
    const a = articles.find((x) => !isPatchNotes(x))!;
    broadcast.push({ topic: "riot-news", msg: { title: "Wild Rift news", body: a.title, url: a.url ?? "/", tag: "riot-news" } });
  }

  for (const b of BOARDS) {
    if (!changed(b.topic)) continue;
    boardsChanged.push(b);
    broadcast.push({ topic: b.topic, msg: { title: `${b.region} win rates refreshed`, body: `New win rates and tiers for every champion (${b.data.collectedOn}).`, url: "/tier-list", tag: b.topic } });
    const moves = tierMoves(b.data);
    if (moves.length) {
      const shown = moves.slice(0, 4).join(", ") + (moves.length > 4 ? ` and ${moves.length - 4} more` : "");
      broadcast.push({ topic: "tier-changes", msg: { title: `${b.region}: ${moves.length} tier change${moves.length > 1 ? "s" : ""}`, body: shown, url: "/movers", tag: `tier-changes-${b.region}` } });
    }
  }

  const names = championNames();
  const added = prev.champions.length ? names.filter((n) => !prev.champions.includes(n)) : [];
  for (const n of added) broadcast.push({ topic: "new-champion", msg: { title: "New champion", body: `${n} has arrived in Wild Rift.`, url: "/", tag: `new-champion-${n}` } });

  const skinList = skinNames();
  const newSkins = prev.skins.length ? skinList.filter((s) => !prev.skins.includes(s)) : [];
  if (newSkins.length) {
    broadcast.push({ topic: "new-skins", msg: { title: `${newSkins.length} new skin${newSkins.length > 1 ? "s" : ""}`, body: newSkins.slice(0, 4).join(", ") + (newSkins.length > 4 ? ` and ${newSkins.length - 4} more` : ""), url: "/", tag: "new-skins" } });
  }

  return { broadcast, boardsChanged, names, skinList };
}

function championMessage(boards: typeof BOARDS, followed: string[]): AlertMessage | null {
  const lines: string[] = [];
  for (const b of boards) {
    for (const slug of followed) {
      const c = b.data.champions.find((x) => x.slug === slug);
      if (c) lines.push(`${c.name} (${b.region}): ${fmtWr(c)}`);
    }
  }
  if (!lines.length) return null;
  return { title: "Your champions", body: lines.slice(0, 5).join("\n") + (lines.length > 5 ? `\n+${lines.length - 5} more` : ""), url: "/", tag: "my-champions" };
}

export interface DispatchResult { first: boolean; fired: string[]; sent: number; gone: number; errors: number; subscribers: number }

/** Compare this deployment's data with what was last alerted on and send the
 *  difference. `dryRun` computes without sending or saving. */
export async function dispatch(dryRun = false): Promise<DispatchResult> {
  const versions = currentVersions();
  const prev = await kvGetJson<State | null>(STATE, null);
  if (!prev) {
    // First run: remember where things stand, send nothing.
    if (!dryRun) await kvSetJson(STATE, { versions, champions: championNames(), skins: skinNames() } satisfies State);
    return { first: true, fired: [], sent: 0, gone: 0, errors: 0, subscribers: 0 };
  }
  const { broadcast, boardsChanged, names, skinList } = changes(prev, versions);
  const fired = [...new Set(broadcast.map((b) => b.topic)), ...(boardsChanged.length ? ["my-champions"] : [])];
  if (dryRun) return { first: false, fired, sent: 0, gone: 0, errors: 0, subscribers: 0 };

  // Save first: if sending dies halfway, a retry must not resend what went.
  await kvSetJson(STATE, { versions, champions: names, skins: skinList } satisfies State);
  if (!broadcast.length && !boardsChanged.length) return { first: false, fired, sent: 0, gone: 0, errors: 0, subscribers: 0 };

  const index = await readIndex();
  let sent = 0, gone = 0, errors = 0;
  const dead: string[] = [];
  for (const id of index) {
    const rec = await kvGetJson<AlertRecord | null>(SUB(id), null);
    if (!rec) { dead.push(id); continue; }
    const msgs = broadcast.filter((b) => rec.topics.includes(b.topic)).map((b) => b.msg);
    if (rec.topics.includes("my-champions") && rec.champions.length) {
      const m = championMessage(boardsChanged, rec.champions);
      if (m) msgs.push(m);
    }
    for (const msg of msgs.slice(0, 6)) {
      const r = await sendTo(rec.sub, { ...msg, url: msg.url.startsWith("http") ? msg.url : SITE + msg.url });
      if (r === "ok") sent++;
      else if (r === "gone") { gone++; dead.push(id); break; }
      else errors++;
    }
  }
  if (dead.length) {
    for (const id of dead) await kvDelete(SUB(id));
    await kvSetJson(INDEX, index.filter((x) => !dead.includes(x)));
  }
  return { first: false, fired, sent, gone, errors, subscribers: index.length };
}

/** One dispatch at a time: two overlapping runs would both see the old state. */
export async function withLock<T>(fn: () => Promise<T>): Promise<T | null> {
  // SADD is atomic: only one caller sees "added". The 5-minute expiry frees
  // the lock if a run dies without reaching finally.
  if (!(await kvSetAdd(LOCK, "held", 300))) return null;
  try {
    return await fn();
  } finally {
    await kvDelete(LOCK);
  }
}
