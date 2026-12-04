// The site-wide parts the root layout draws on every page (footer, assistant
// box, house promos, banners) sit outside the [lang] provider, so they read a
// small table of just their own strings: src/i18n/chrome.json, built here from
// the full tables in src/i18n/ui/<lang>.json. Run after translate_ui_strings.py.
//   node scripts/build-chrome-i18n.mjs
import fs from "node:fs";

const FILES = [
  "src/components/site-footer.tsx", "src/components/site-agent.tsx", "src/components/ad-slot.tsx",
  "src/components/feature-banner.tsx", "src/components/flagship-nudge.tsx", "src/components/social-dock.tsx",
  "src/components/analytics-consent.tsx", "src/lib/agent-suggestions.ts",
];
const T_RE = /<T(?:\s+vars=\{\{[^}]*\}\})?>\{"((?:[^"\\]|\\.)*)"\}<\/T>/g;
const CALL_RE = /\b(?:t|tk)\("((?:[^"\\]|\\.)*)"/g;
const keys = new Set();
for (const f of FILES) {
  if (!fs.existsSync(f)) continue;
  const s = fs.readFileSync(f, "utf8");
  for (const m of s.matchAll(T_RE)) keys.add(JSON.parse(`"${m[1]}"`));
  for (const m of s.matchAll(CALL_RE)) keys.add(JSON.parse(`"${m[1]}"`));
}
const out = {};
for (const lang of ["zh", "vi", "tr", "fr", "pl", "ko", "es"]) {
  const table = JSON.parse(fs.readFileSync(`src/i18n/ui/${lang}.json`, "utf8"));
  out[lang] = Object.fromEntries([...keys].filter((k) => table[k]).sort().map((k) => [k, table[k]]));
}
fs.writeFileSync("src/i18n/chrome.json", JSON.stringify(out, null, 1) + "\n");
console.log(`chrome.json: ${keys.size} keys; zh has ${Object.keys(out.zh).length}`);
