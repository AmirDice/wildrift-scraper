/**
 * The questions the site agent suggests, in one place.
 *
 * They used to live in three copies -- the widget, the champion page chips and
 * agent-context.ts -- and only the last was ever edited, so the chips went on
 * offering "How difficult is X?" and "What is X's skill combo?" after both had
 * been rewritten. This module imports no data, so the client widget can use
 * it without pulling the agent's server-side data into the browser bundle.
 *
 * Every question here is one the fast path in agent-context.ts answers from
 * site data. A suggestion that falls through to the model spends an anonymous
 * visitor's single AI answer for the day on a click they did not think about.
 */

import { tk, type TFunction } from "@/lib/ui-i18n";

/** Champion questions as translation templates; {name} is the champion. */
const CHAMPION_TEMPLATES = [
  tk("What runes do top players use on {name}?"),
  tk("Who counters {name}?"),
  tk("What is {name}'s skill order?"),
  tk("What changed for {name} recently?"),
  tk("What do Chinese players build on {name}?"),
  tk("What boots do players buy on {name}?"),
  tk("What is {name}'s best matchup in China?"),
  tk("How {name}'s matchups go in China"),
];

/** Fixed questions, marked for translation. */
tk("How is the Best Player score calculated?"); tk("Is the player pool 30 per region?");
tk("What does Build Studio optimize?"); tk("What items are good against healing?");
tk("What does Essence Reaver do?"); tk("Who is the best jungler right now?");
tk("What does GOD tier mean?"); tk("Why do regions have different results?");
tk("What changed in the latest patch?"); tk("How often is the tier list updated?");
tk("Who is the strongest ADC right now?"); tk("What champion should I play as a new player?");

/**
 * The label to SHOW for a suggestion, in the page's language. The question
 * SENT stays English: the fast path in agent-context.ts matches English
 * phrasing, and a translated question would fall through to the model and
 * spend the visitor's AI allowance on a click.
 */
export function promptLabel(prompt: string, t: TFunction): string {
  for (const tpl of CHAMPION_TEMPLATES) {
    const [pre, post] = tpl.split("{name}");
    if (prompt.startsWith(pre) && prompt.endsWith(post) && prompt.length > pre.length + post.length) {
      return t(tpl, { name: prompt.slice(pre.length, prompt.length - post.length) });
    }
  }
  return t(prompt);
}

export function championPrompts(name: string): string[] {
  return [
    `What runes do top players use on ${name}?`,
    `Who counters ${name}?`,
    `What is ${name}'s skill order?`,
    `What changed for ${name} recently?`,
  ];
}

export function agentSuggestions(pathname: string, championName?: string): string[] {
  if (championName) return championPrompts(championName);
  if (pathname.startsWith("/leaderboard")) return ["How is the Best Player score calculated?", "Is the player pool 30 per region?"];
  if (pathname.startsWith("/build")) return ["What does Build Studio optimize?", "What items are good against healing?"];
  if (pathname.startsWith("/items")) return ["What items are good against healing?", "What does Essence Reaver do?"];
  if (pathname.startsWith("/tier-list")) return [
    "Who is the best jungler right now?",
    "What does GOD tier mean?",
    "Why do regions have different results?",
    "Is the player pool 30 per region?",
  ];
  if (pathname.startsWith("/changes-report") || pathname.startsWith("/updates") || pathname.startsWith("/movers")) return [
    "What changed in the latest patch?",
    "How often is the tier list updated?",
  ];
  return ["What changed in the latest patch?", "Who is the strongest ADC right now?", "What champion should I play as a new player?"];
}
