/**
 * Browser alerts: what a visitor can choose to be told about.
 *
 * Shared by the settings page (client) and the dispatcher (server), so a topic
 * cannot be offered without something that sends it, or sent without being
 * offered. Every topic here has a data source in lib/alerts-server.ts that
 * says when it fired.
 *
 * The daily China win-rate refresh is deliberately NOT a topic (owner,
 * 2026-12-06): it runs every morning, and a notification that arrives every
 * day is one people switch off along with everything else. "Win rates" means
 * the EU, NA and SEA ranked boards, which are re-collected a few times a month.
 */

/** The public half of the VAPID key pair. Public by design: the browser needs
 *  it to subscribe. The private half is VAPID_PRIVATE_KEY, server only. */
export const VAPID_PUBLIC_KEY =
  "BPc_lW1jrh4JymQHVZSU9QPV3nkg6pjrL5ksQh3h7B9qy3qDf_Z_eP4DDzHUkzdDavFWYITg2j8ZiJ1jum83Crk";

export type AlertGroup = "Win rates and builds" | "The site" | "The game";

export interface AlertTopic {
  id: string;
  group: AlertGroup;
  label: string;
  description: string;
  /** Ticked for someone who just turns alerts on. Kept to the rare, high-value
   *  ones; the rest are a click away. */
  defaultOn: boolean;
}

export const ALERT_TOPICS: AlertTopic[] = [
  { id: "board-eu", group: "Win rates and builds", label: "EU win rates refreshed", defaultOn: true,
    description: "The EU ranked board has been re-collected: new win rates and tiers for every champion." },
  { id: "board-na", group: "Win rates and builds", label: "NA win rates refreshed", defaultOn: false,
    description: "The NA ranked board has been re-collected." },
  { id: "board-sea", group: "Win rates and builds", label: "SEA win rates refreshed", defaultOn: false,
    description: "The SEA ranked board has been re-collected." },
  { id: "tier-changes", group: "Win rates and builds", label: "Tier changes", defaultOn: false,
    description: "Which champions moved up or down a tier when a board was refreshed." },
  { id: "my-champions", group: "Win rates and builds", label: "My champions", defaultOn: false,
    description: "The new tier and win rate of the champions you follow, each time a board is refreshed." },
  { id: "loadouts", group: "Win rates and builds", label: "Pro loadouts refreshed", defaultOn: true,
    description: "China's Legendary-queue builds, runes and spells have been re-read." },
  { id: "top-builds", group: "Win rates and builds", label: "Top-player builds refreshed", defaultOn: false,
    description: "The most-built items and runes of each server's top players have been updated." },
  { id: "patch-movers", group: "Win rates and builds", label: "Patch movers", defaultOn: false,
    description: "The biggest winners and losers of a new patch, once there is enough data to say." },
  { id: "patch-impact", group: "Win rates and builds", label: "Patch impact report", defaultOn: false,
    description: "How a patch's buffs and nerfs actually moved win rates." },

  { id: "site-updates", group: "The site", label: "Website updates", defaultOn: true,
    description: "New features and fixes on WrTrueMeta, as listed on the updates page." },
  { id: "build-studio", group: "The site", label: "Build Studio versions", defaultOn: false,
    description: "A new Build Studio version is out." },
  { id: "overlay", group: "The site", label: "Overlay app versions", defaultOn: false,
    description: "A new version of the in-game overlay app is available." },
  { id: "blog", group: "The site", label: "New articles", defaultOn: false,
    description: "A new patch analysis or guide on the blog." },

  { id: "patch-notes", group: "The game", label: "Patch notes", defaultOn: true,
    description: "Riot has published new Wild Rift patch notes." },
  { id: "riot-news", group: "The game", label: "Other Wild Rift news", defaultOn: false,
    description: "Anything else on Riot's Wild Rift news page: events, dev updates, announcements." },
  { id: "new-champion", group: "The game", label: "New champions", defaultOn: true,
    description: "A champion has arrived in Wild Rift." },
  { id: "new-skins", group: "The game", label: "New skins", defaultOn: false,
    description: "New skins have been added to the game's catalogue." },
];

export const ALERT_TOPIC_IDS = new Set(ALERT_TOPICS.map((t) => t.id));
export const ALERT_GROUPS: AlertGroup[] = ["Win rates and builds", "The site", "The game"];
/** Followed champions are capped so one subscriber cannot turn every board
 *  refresh into a hundred and forty notifications. */
export const MAX_FOLLOWED_CHAMPIONS = 10;
