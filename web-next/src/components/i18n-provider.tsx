"use client";

import { createContext, useContext, useMemo } from "react";
import { usePathname } from "next/navigation";
import { makeT, type TFunction, type UiTable } from "@/lib/ui-i18n";
import chrome from "@/i18n/chrome.json";

/**
 * Client side of lib/ui-i18n.ts: the [lang] layout passes the current
 * language and its one table; client components call useT() and useLp().
 *
 * Outside the shared tree (no provider): the site-wide parts the root layout
 * draws on every page (footer, assistant box, house promos in the ad slots)
 * take the language from the URL and use src/i18n/chrome.json, a small table
 * of just their strings (scripts/build-chrome-i18n.mjs). usePathname works
 * during server rendering too, so a /zh/ page's HTML is Chinese throughout.
 */
const Ctx = createContext<{ lang: string; table: UiTable; provided: boolean }>({ lang: "en", table: {}, provided: false });
const CHROME = chrome as unknown as Record<string, UiTable>;

/** The language prefix of a site path, or "en". */
export function langOfPath(path: string | null): string {
  const seg = (path ?? "/").split("/")[1] ?? "";
  return seg in CHROME ? seg : "en";
}

export function I18nProvider({ lang, table, children }: { lang: string; table: UiTable; children: React.ReactNode }) {
  const value = useMemo(() => ({ lang, table, provided: true }), [lang, table]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

function useCurrent(): { lang: string; table: UiTable } {
  const ctx = useContext(Ctx);
  const path = usePathname();
  if (ctx.provided) return ctx;
  const lang = langOfPath(path);
  return { lang, table: CHROME[lang] ?? {} };
}

export function useT(): TFunction {
  const { table } = useCurrent();
  return useMemo(() => makeT(table), [table]);
}

export function useLang(): string {
  return useCurrent().lang;
}

/** Site path in the current language (English stays unprefixed). */
export function useLp(): (path: string) => string {
  const { lang } = useCurrent();
  return (path: string) => (lang === "en" ? path : `/${lang}${path === "/" ? "" : path}`);
}
