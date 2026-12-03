import { NextResponse } from "next/server";
import { draftOutlook } from "@/lib/draft-outlook";

/**
 * Draft win estimate and duo synergy, for /draft, the second screen and the
 * phone overlay alike, so all three show the same number.
 *
 *   POST /api/v1/draft-outlook
 *   { me, myRole, allies: [slug], enemies: [slug], bans: [slug] }
 */
const SLUG = /^[a-z0-9-]{2,40}$/;
const list = (v: unknown) =>
  Array.isArray(v) ? v.filter((s): s is string => typeof s === "string" && SLUG.test(s)).slice(0, 10) : [];

export async function POST(request: Request) {
  let body: Record<string, unknown>;
  try {
    body = (await request.json()) as Record<string, unknown>;
  } catch {
    return NextResponse.json({ error: "JSON body required" }, { status: 400 });
  }
  const me = typeof body.me === "string" && SLUG.test(body.me) ? body.me : null;
  const myRole = typeof body.myRole === "string" ? body.myRole.slice(0, 12) : null;
  return NextResponse.json(draftOutlook({
    me, myRole, allies: list(body.allies), enemies: list(body.enemies), bans: list(body.bans),
  }));
}
