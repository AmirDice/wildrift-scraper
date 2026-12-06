import { NextResponse } from "next/server";
import { alertsConfigured, currentVersions, dispatch, withLock } from "@/lib/alerts-server";

/**
 * Send the alerts this deployment's data calls for.
 *
 *   POST /api/alerts/dispatch         compare, send, remember
 *   GET  /api/alerts/dispatch         dry run: which topics WOULD fire, and the
 *                                     versions they are read from
 *
 * Called every hour by .github/workflows/alerts-dispatch.yml. Needs no secret:
 * a topic fires once per new data version, so an extra call -- from anyone --
 * finds nothing new and sends nothing. The lock stops two overlapping calls
 * from both seeing the old versions.
 */
export const runtime = "nodejs";
export const dynamic = "force-dynamic";
export const maxDuration = 60;

export async function GET() {
  const result = await dispatch(true);
  return NextResponse.json({ dryRun: true, configured: alertsConfigured(), ...result, versions: currentVersions() });
}

export async function POST() {
  if (!alertsConfigured()) return NextResponse.json({ error: "VAPID_PRIVATE_KEY is not set" }, { status: 503 });
  const result = await withLock(() => dispatch(false));
  if (!result) return NextResponse.json({ busy: true }, { status: 409 });
  return NextResponse.json(result);
}
