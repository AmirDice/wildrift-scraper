import { NextResponse } from "next/server";
import { kvSetAdd } from "@/lib/kv";
import { getSubscription, sendTo, subId } from "@/lib/alerts-server";

/**
 * POST { endpoint } -- send one test notification to this browser.
 *
 * Only to an endpoint that is already subscribed (so this cannot relay pushes
 * to strangers), and once a minute per browser.
 */
export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function POST(request: Request) {
  let endpoint: unknown;
  try {
    endpoint = ((await request.json()) as { endpoint?: unknown }).endpoint;
  } catch {
    return NextResponse.json({ error: "invalid JSON body" }, { status: 400 });
  }
  if (typeof endpoint !== "string") return NextResponse.json({ error: "endpoint required" }, { status: 400 });
  const record = await getSubscription(endpoint);
  if (!record) return NextResponse.json({ error: "Turn alerts on first." }, { status: 404 });
  if (!(await kvSetAdd(`alerts:test:${subId(endpoint)}`, "sent", 60))) {
    return NextResponse.json({ error: "One test a minute. Try again shortly." }, { status: 429 });
  }
  const result = await sendTo(record.sub, {
    title: "Alerts are on",
    body: "This is how WrTrueMeta alerts will look.",
    url: "https://wrtruemeta.com/alerts",
    tag: "test",
  });
  if (result !== "ok") {
    return NextResponse.json({ error: result === "gone" ? "This browser is no longer subscribed. Turn alerts off and on again." : "The push service refused it. Try again later." }, { status: 502 });
  }
  return NextResponse.json({ ok: true });
}
