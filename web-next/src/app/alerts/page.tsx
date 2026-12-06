import type { Metadata } from "next";
import { AlertsSettings } from "@/components/alerts-settings";
import { getChampions } from "@/lib/data";

export const metadata: Metadata = {
  title: "Alerts",
  description: "Choose the WrTrueMeta browser notifications you want: win-rate refreshes, pro loadouts, tier changes, your champions, patch notes, new champions and site updates.",
  alternates: { canonical: "/alerts" },
};

export default function AlertsPage() {
  // Only what the champion picker needs; the full board stays on the server.
  const champions = getChampions()
    .map((c) => ({ slug: c.slug, name: c.name, icon: c.icon }))
    .sort((a, b) => a.name.localeCompare(b.name));
  return (
    <div className="mx-auto max-w-3xl px-4 pb-16 pt-10 sm:px-6">
      <p className="text-[0.62rem] font-bold uppercase tracking-[0.2em] text-accent">Browser notifications</p>
      <h1 className="mt-2 text-4xl font-extrabold tracking-[-0.04em] text-text">Alerts</h1>
      <p className="mt-3 max-w-2xl text-sm leading-relaxed text-muted sm:text-base">
        Get a notification when the numbers you care about change: a fresh win-rate board, new pro loadouts,
        a tier change on a champion you play, new patch notes. No account and no email. Your browser holds the
        subscription, and turning alerts off deletes it here too.
      </p>
      <div className="mt-8">
        <AlertsSettings champions={champions} />
      </div>
    </div>
  );
}
