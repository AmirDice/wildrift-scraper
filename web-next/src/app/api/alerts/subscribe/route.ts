import { NextResponse } from "next/server";
import { clientIp } from "@/lib/quota";
import { kvIncr } from "@/lib/kv";
import {
  alertsConfigured, cleanChampions, cleanTopics, getSubscription, removeSubscription,
  saveSubscription, validSub,
} from "@/lib/alerts-server";

/**
 * Browser alert subscriptions.
 *
 *   POST   { subscription, topics[], champions[] }  save or update this browser
 *   PUT    { endpoint }                              read back what it is set to
 *   DELETE { endpoint }                              forget this browser
 *
 * The push endpoint is the only identifier; there is no account. Saving is
 * rate limited per IP because every save is a KV write.
 */
export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const PER_IP_DAILY = 60;

async function body(request: Request): Promise<Record<string, unknown> | null> {
  try {
    return (await request.json()) as Record<string, unknown>;
  } catch {
    return null;
  }
}

export async function POST(request: Request) {
  if (!alertsConfigured()) {
    return NextResponse.json({ error: "Alerts are not switched on yet." }, { status: 503 });
  }
  const b = await body(request);
  const sub = validSub(b?.subscription);
  if (!sub) return NextResponse.json({ error: "That is not a browser push subscription." }, { status: 400 });
  const day = new Date().toISOString().slice(0, 10);
  if ((await kvIncr(`alerts:ip:${day}:${clientIp(request)}`, 1, 86_400)) > PER_IP_DAILY) {
    return NextResponse.json({ error: "Too many changes from this connection today." }, { status: 429 });
  }
  const topics = cleanTopics(b?.topics);
  const champions = cleanChampions(b?.champions);
  const record = await saveSubscription(sub, topics, champions);
  return NextResponse.json({ ok: true, topics: record.topics, champions: record.champions });
}

export async function PUT(request: Request) {
  const b = await body(request);
  if (typeof b?.endpoint !== "string") return NextResponse.json({ error: "endpoint required" }, { status: 400 });
  const record = await getSubscription(b.endpoint);
  return NextResponse.json(record ? { found: true, topics: record.topics, champions: record.champions } : { found: false });
}

export async function DELETE(request: Request) {
  const b = await body(request);
  if (typeof b?.endpoint !== "string") return NextResponse.json({ error: "endpoint required" }, { status: 400 });
  await removeSubscription(b.endpoint);
  return NextResponse.json({ ok: true });
}
