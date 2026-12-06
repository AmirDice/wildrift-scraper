"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import {
  ALERT_GROUPS, ALERT_TOPICS, MAX_FOLLOWED_CHAMPIONS, VAPID_PUBLIC_KEY,
} from "@/lib/alert-topics";

type Champ = { slug: string; name: string; icon?: string };
type Status = "loading" | "unsupported" | "ios-install" | "denied" | "off" | "on";

const DEFAULTS = ALERT_TOPICS.filter((t) => t.defaultOn).map((t) => t.id);

function keyBytes(base64: string): Uint8Array<ArrayBuffer> {
  const padded = (base64 + "=".repeat((4 - (base64.length % 4)) % 4)).replace(/-/g, "+").replace(/_/g, "/");
  const raw = atob(padded);
  const out = new Uint8Array(new ArrayBuffer(raw.length));
  for (let i = 0; i < raw.length; i++) out[i] = raw.charCodeAt(i);
  return out;
}

async function registration(): Promise<ServiceWorkerRegistration> {
  const existing = await navigator.serviceWorker.getRegistration("/");
  return existing ?? navigator.serviceWorker.register("/sw.js", { scope: "/" });
}

export function AlertsSettings({ champions }: { champions: Champ[] }) {
  const [status, setStatus] = useState<Status>("loading");
  const [sub, setSub] = useState<PushSubscription | null>(null);
  const [topics, setTopics] = useState<string[]>(DEFAULTS);
  const [followed, setFollowed] = useState<string[]>([]);
  const [query, setQuery] = useState("");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<{ kind: "ok" | "error"; text: string } | null>(null);
  const saveTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Read the browser's real state after mount: none of it exists on the server.
  useEffect(() => {
    (async () => {
      const supported = "serviceWorker" in navigator && "PushManager" in window && "Notification" in window;
      if (!supported) {
        // iPhone and iPad only allow web push from a site added to the Home Screen.
        const ios = /iPad|iPhone|iPod/.test(navigator.userAgent);
        setStatus(ios ? "ios-install" : "unsupported");
        return;
      }
      if (Notification.permission === "denied") { setStatus("denied"); return; }
      const reg = await navigator.serviceWorker.getRegistration("/");
      const existing = reg ? await reg.pushManager.getSubscription() : null;
      if (!existing) { setStatus("off"); return; }
      setSub(existing);
      try {
        const res = await fetch("/api/alerts/subscribe", { method: "PUT", body: JSON.stringify({ endpoint: existing.endpoint }) });
        const data = await res.json();
        if (data.found) { setTopics(data.topics); setFollowed(data.champions); setStatus("on"); }
        else setStatus("off");
      } catch {
        setStatus("off");
      }
    })();
  }, []);

  const save = async (s: PushSubscription, t: string[], c: string[]) => {
    const res = await fetch("/api/alerts/subscribe", {
      method: "POST",
      body: JSON.stringify({ subscription: s.toJSON(), topics: t, champions: c }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.error || "Could not save your alerts.");
  };

  // Changes save on their own, a moment after the last click.
  const queueSave = (t: string[], c: string[]) => {
    if (!sub) return;
    if (saveTimer.current) clearTimeout(saveTimer.current);
    saveTimer.current = setTimeout(() => {
      save(sub, t, c).then(
        () => setNote({ kind: "ok", text: "Saved." }),
        (e: Error) => setNote({ kind: "error", text: e.message }),
      );
    }, 600);
  };

  const turnOn = async () => {
    setBusy(true); setNote(null);
    try {
      const permission = await Notification.requestPermission();
      if (permission !== "granted") {
        setStatus(permission === "denied" ? "denied" : "off");
        // "default" means no answer: the popup was closed, or the browser never
        // showed one (Chrome's quieter prompts put only a small crossed-out bell
        // in the address bar). Without this the button seemed to do nothing.
        if (permission === "default") {
          setNote({ kind: "error", text: "Your browser did not confirm. If no popup appeared, look for a small bell or the lock icon at the left of the address bar, allow notifications for this site, then press Turn on alerts again." });
        }
        return;
      }
      const reg = await registration();
      await navigator.serviceWorker.ready;
      const s = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: keyBytes(VAPID_PUBLIC_KEY) });
      await save(s, topics, followed);
      setSub(s); setStatus("on");
      setNote({ kind: "ok", text: "Alerts are on. Send yourself a test to see one." });
    } catch (e) {
      setNote({ kind: "error", text: e instanceof Error ? e.message : "Could not turn alerts on." });
    } finally {
      setBusy(false);
    }
  };

  const turnOff = async () => {
    if (!sub) return;
    setBusy(true); setNote(null);
    try {
      await fetch("/api/alerts/subscribe", { method: "DELETE", body: JSON.stringify({ endpoint: sub.endpoint }) });
      await sub.unsubscribe();
      setSub(null); setStatus("off");
      setNote({ kind: "ok", text: "Alerts are off. Nothing about this browser is kept." });
    } finally {
      setBusy(false);
    }
  };

  const test = async () => {
    if (!sub) return;
    setBusy(true); setNote(null);
    try {
      const res = await fetch("/api/alerts/test", { method: "POST", body: JSON.stringify({ endpoint: sub.endpoint }) });
      const data = await res.json().catch(() => ({}));
      setNote(res.ok ? { kind: "ok", text: "Test sent. It should appear in a few seconds." } : { kind: "error", text: data.error || "The test did not go through." });
    } finally {
      setBusy(false);
    }
  };

  const toggleTopic = (id: string) => {
    const next = topics.includes(id) ? topics.filter((t) => t !== id) : [...topics, id];
    setTopics(next); queueSave(next, followed);
  };
  const setGroup = (group: string, on: boolean) => {
    const ids = ALERT_TOPICS.filter((t) => t.group === group).map((t) => t.id);
    const next = on ? [...new Set([...topics, ...ids])] : topics.filter((t) => !ids.includes(t));
    setTopics(next); queueSave(next, followed);
  };
  const toggleChampion = (slug: string) => {
    const next = followed.includes(slug) ? followed.filter((c) => c !== slug)
      : followed.length >= MAX_FOLLOWED_CHAMPIONS ? followed : [...followed, slug];
    setFollowed(next);
    // Following a champion is pointless without the topic, so it switches on with the first one.
    const nextTopics = next.length && !topics.includes("my-champions") ? [...topics, "my-champions"] : topics;
    if (nextTopics !== topics) setTopics(nextTopics);
    queueSave(nextTopics, next);
  };

  const bySlug = useMemo(() => new Map(champions.map((c) => [c.slug, c])), [champions]);
  const matches = query
    ? champions.filter((c) => c.name.toLowerCase().includes(query.toLowerCase()) && !followed.includes(c.slug)).slice(0, 8)
    : [];
  const on = status === "on";

  return (
    <div className="space-y-5">
      <section className="glass rounded-[1.5rem] border border-white/[0.1] p-5 sm:p-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <p className="text-[0.62rem] font-bold uppercase tracking-[0.18em] text-accent">This browser</p>
            <p className="mt-1 text-lg font-semibold text-text">
              {status === "loading" ? "Checking..." : on ? "Alerts are on" : "Alerts are off"}
            </p>
            <p className="mt-1 max-w-xl text-sm text-muted">
              {status === "unsupported" && "This browser cannot show web notifications. Chrome, Edge, Firefox and Safari on a computer or Android phone can."}
              {status === "ios-install" && "On iPhone and iPad, web alerts work once the site is on your Home Screen: tap Share, then Add to Home Screen, and open WrTrueMeta from there."}
              {status === "denied" && "Notifications are blocked for this site. Allow them in your browser's site settings (the icon left of the address bar), then reload this page."}
              {(status === "off" || status === "on") && "Notifications arrive even when the site is closed. Pick exactly what you want below; changes save on their own."}
            </p>
          </div>
          <div className="flex shrink-0 flex-wrap gap-2">
            {status === "off" && (
              <button onClick={turnOn} disabled={busy}
                className="rounded-xl bg-accent px-4 py-2.5 text-sm font-semibold text-bg transition hover:brightness-110 disabled:opacity-60">
                Turn on alerts
              </button>
            )}
            {on && (
              <>
                <button onClick={test} disabled={busy}
                  className="rounded-xl border border-white/[0.12] bg-white/[0.05] px-4 py-2.5 text-sm font-semibold text-text transition hover:bg-white/[0.09] disabled:opacity-60">
                  Send a test
                </button>
                <button onClick={turnOff} disabled={busy}
                  className="rounded-xl border border-white/[0.12] px-4 py-2.5 text-sm font-semibold text-muted transition hover:text-text disabled:opacity-60">
                  Turn off
                </button>
              </>
            )}
          </div>
        </div>
        {note && (
          <p role="status" className={`mt-4 text-sm ${note.kind === "ok" ? "text-emerald-300" : "text-red-300"}`}>{note.text}</p>
        )}
      </section>

      {ALERT_GROUPS.map((group) => {
        const list = ALERT_TOPICS.filter((t) => t.group === group);
        const all = list.every((t) => topics.includes(t.id));
        return (
          <section key={group} className="glass rounded-[1.5rem] border border-white/[0.1] p-5 sm:p-6">
            <div className="mb-3 flex items-center justify-between gap-3">
              <h2 className="text-base font-semibold text-text">{group}</h2>
              <button onClick={() => setGroup(group, !all)} className="text-xs font-semibold text-accent hover:text-text">
                {all ? "Clear all" : "Select all"}
              </button>
            </div>
            <ul className="divide-y divide-white/[0.06]">
              {list.map((t) => {
                const checked = topics.includes(t.id);
                return (
                  <li key={t.id}>
                    <label className="flex cursor-pointer items-start gap-3 py-3">
                      <input type="checkbox" checked={checked} onChange={() => toggleTopic(t.id)}
                        className="mt-1 h-4 w-4 shrink-0 accent-[var(--color-accent,#5b8def)]" />
                      <span className="min-w-0">
                        <span className="block text-sm font-semibold text-text">{t.label}</span>
                        <span className="block text-xs leading-relaxed text-muted">{t.description}</span>
                      </span>
                    </label>
                    {t.id === "my-champions" && (
                      <div className="mb-3 ml-7 rounded-xl border border-white/[0.07] bg-black/15 p-3">
                        <div className="flex flex-wrap gap-1.5">
                          {followed.map((slug) => (
                            <button key={slug} onClick={() => toggleChampion(slug)} title="Stop following"
                              className="flex items-center gap-1.5 rounded-full border border-accent/30 bg-accent/10 py-0.5 pl-0.5 pr-2.5 text-xs font-semibold text-text hover:border-red-300/40">
                              {bySlug.get(slug)?.icon && <img src={bySlug.get(slug)!.icon} alt="" className="h-5 w-5 rounded-full" />}
                              {bySlug.get(slug)?.name ?? slug} <span aria-hidden className="text-faint">x</span>
                            </button>
                          ))}
                          {!followed.length && <span className="text-xs text-faint">No champions followed yet.</span>}
                        </div>
                        <div className="relative mt-2.5">
                          <input value={query} onChange={(e) => setQuery(e.target.value)}
                            disabled={followed.length >= MAX_FOLLOWED_CHAMPIONS}
                            placeholder={followed.length >= MAX_FOLLOWED_CHAMPIONS ? `Up to ${MAX_FOLLOWED_CHAMPIONS} champions` : "Add a champion..."}
                            className="w-full rounded-lg border border-white/[0.09] bg-black/20 px-3 py-2 text-sm text-text outline-none focus:border-accent/50" />
                          {matches.length > 0 && (
                            <ul className="absolute z-10 mt-1 w-full overflow-hidden rounded-lg border border-line bg-surface-2 shadow-xl">
                              {matches.map((c) => (
                                <li key={c.slug}>
                                  <button onClick={() => { toggleChampion(c.slug); setQuery(""); }}
                                    className="flex w-full items-center gap-2 px-3 py-2 text-left text-sm text-text hover:bg-white/[0.05]">
                                    {c.icon && <img src={c.icon} alt="" className="h-6 w-6 rounded-full" />}{c.name}
                                  </button>
                                </li>
                              ))}
                            </ul>
                          )}
                        </div>
                      </div>
                    )}
                  </li>
                );
              })}
            </ul>
          </section>
        );
      })}
      {!on && status !== "loading" && (
        <p className="text-xs text-faint">Your choices are kept once you turn alerts on.</p>
      )}
    </div>
  );
}
