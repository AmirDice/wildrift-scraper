/**
 * The one thing the site is currently telling everybody.
 *
 * Three surfaces say this: the banner across the top of every page, the
 * /updates page it points at, and the notice on the pages that actually show
 * win rates. They were going to drift the moment one of them was edited and
 * the other two were not, which is exactly how a site ends up promising a data
 * refresh it has already decided not to run. So it lives here once.
 *
 * `SKIPPED_PATCH` is deliberately separate from CURRENT_PATCH in lib/patch.ts.
 * CURRENT_PATCH is what the DATA describes and is read from stat_rules.json;
 * this is the patch whose live ladder boards are about to be refreshed.
 */

/**
 * Applied to the item and ability data, deliberately NOT given a ladder
 * collection. Those are two different things and the copy must keep them
 * apart: every number a patch changes directly (ability ratios, cooldowns,
 * item stats) is on this patch, and only the measured win rates are not.
 */
export const SKIPPED_PATCH = "7.3g";

/**
 * The patch the China patch-impact views measure. Separate from SKIPPED_PATCH
 * because they need days of China's games on a patch before they say anything:
 * on 7.3d's first day there are none, so they stay on 7.3b until China's
 * daily data has caught up.
 */
export const IMPACT_PATCH = "7.3f";

/**
 * The patch whose games the win rates were actually collected from.
 *
 * This is PER REGION now, and it has to be: NA was re-collected on 6 October,
 * after 7.3a went live, while EU's board is still the 3 September collection
 * from before it. One shared value would have made the site contradict itself
 * the moment NA was published, which is the drift this module exists to stop.
 *
 * WINRATE_PATCH stays as the EU value because that is what every existing
 * reader of it meant.
 */
export const EU_WINRATE_PATCH = "7.3g";   // re-collected 2026-12-01/02
export const NA_WINRATE_PATCH = "7.3g";   // re-collected 2026-12-03/04
export const SEA_WINRATE_PATCH = "7.3g";  // first collection 2026-11-29 to 12-01
export const WINRATE_PATCH = EU_WINRATE_PATCH;

/** Regions whose boards this run has already published. */
export const COLLECTION_DONE_REGIONS = "EU, NA and SEA";
/** Regions this run has still to collect. Empty: the run is finished.
 *  Live copy must not print a dangling "X is still to come" when this is
 *  blank, so the sentence is gone from the places that used it rather than
 *  being left to interpolate nothing. */
export const COLLECTION_PENDING_REGIONS = "";

/**
 * Champions this collection did not refresh, by region. They keep their
 * earlier board until recaptured (export_captures merges rather than
 * replacing), and /updates names them so a reader can tell which numbers are
 * older. Empty a list once its champions are recaptured.
 */
export const NOT_RECAPTURED: Record<"EU" | "NA", string[]> = {
  // Vel'Koz read no win rates in the first 2026-12-02 EU pass and was
  // recaptured cleanly the same day.
  EU: [],
  // 2026-12-03/04 NA run: the player stats panel never loaded for most of
  // Galio's and Graves's ranks, so they keep their 24 November NA rows.
  NA: ["Galio", "Graves"],
};

/** The patch the next collection and the next round of work is aimed at. */
export const NEXT_PATCH = "7.3g";

/** The announced window for the EU/NA/CN ladder collection. */
export const COLLECTION_START = "Monday, October 5, 2026";
export const COLLECTION_EXPECTED_FINISH = "Wednesday, October 7, 2026";
export const COLLECTION_REGIONS = "EU and NA";   // China stopped 2026-11-24
/**
 * Is the run underway?
 *
 * One flag rather than rewritten copy in two files, because the banner and
 * /updates have to agree: a banner reading "starts Monday" above a page
 * reading "in progress" is the exact drift this module exists to prevent.
 * Flip it back to false once the boards are published.
 *
 * The copy below deliberately says "has started" and "underway" rather than
 * naming the day it began. The announced window and the moment the phone
 * actually began its first region are not the same thing, and the live
 * per-region progress in the navbar bar is a better answer to "how far along
 * is it" than any date in prose.
 */
export const COLLECTION_IN_PROGRESS = false;

export const ANNOUNCEMENT = {
  // Bumped from -v4: that banner said EU and NA were live and CN was still
  // to come. China is collected now, so the run is finished and the key
  // changes to show the banner again to people who dismissed the last one.
  // -v7: patch 7.3b. A new key so the banner shows again to everyone who
  // dismissed the China-board one.
  // -v8: the EU and NA boards were re-collected on 7.3b. A new key so the
  // banner shows again to everyone who dismissed the patch one.
  // -v9: all 142 recaptured, plus the win-rate history chart and region switch.
  // -v10: the meta page spotlight (China this week, patch impact, builds
  // across patches). Points at /meta rather than /updates.
  // -v11: the Build Studio is back to normal speed. Points at /build.
  // -v12: patch 7.3f and Sylas. Points at his champion page.
  // -v13: patch 7.3g. Points at the champion changes page.
  // -v14: Build Studio v5 (new model, official high-elo builds, boots fix).
  // Points at /build.
  // -v15: SEA's first board is live. Points at the tier list's SEA tab.
  // -v16: EU re-collected on 7.3g. Points at the tier list's EU tab.
  // -v17: Rek'Sai released (4 December), with three launch builds from our
  // build generator. Points at her champion page.
  // -v18: Build Studio v6 (numbers checked in the game, linkable tabs) and
  // browser alerts. Points at /build.
  key: "wtm-announce-studio-v6-2026-12-v18",
  href: "/build",
  lead: "Build Studio v6",
  short: "The numbers behind every build are now checked in the game: base stats, items and runes match what Wild Rift shows. Every tab has its own link, and you can turn on alerts for the updates you care about.",
  cta: "Open Build Studio",
  badges: ["New"],
  /** Pages the banner points at, so it does not appear on top of itself. */
  hideOn: ["/build"],
} as const;

/**
 * Dated record of changes worth telling a reader about.
 *
 * Newest first. This exists so a correction to the numbers is visible rather
 * than silent: someone who screenshotted a damage figure last week and sees a
 * different one today deserves to find out why in one click. Keep entries
 * short, specific and honest about direction -- "was over-counting" reads as
 * trustworthy, "improvements to our algorithm" does not.
 */
export const CHANGELOG: { date: string; title: string; body: string }[] = [
  {
    date: "6 December 2026",
    title: "Alerts: browser notifications for what you choose",
    body:
      "You can now get a notification when something you care about changes, "
      + "even with the site closed: a fresh EU, NA or SEA win-rate board, tier "
      + "changes, new pro loadouts, the champions you follow, new patch notes, "
      + "new champions and skins, and site updates. Seventeen topics, each one "
      + "optional, on the new Alerts page (the bell in the menu links to it). "
      + "No account or email: your browser holds the subscription, and turning "
      + "alerts off deletes it. The daily China refresh is not an alert, so "
      + "nothing arrives every morning.",
  },
  {
    date: "6 December 2026",
    title: "Build Studio v6: numbers checked in the game",
    body:
      "Every number the Build Studio's damage estimates use has been compared "
      + "with the game. Base stats now come from the level 1 to 15 tables in "
      + "Tencent's official app and grow on the 7.3 curve. Items and runes were "
      + "checked against the in-game tooltips and hit tests, and several "
      + "differed from the published patch notes: Blade of the Ruined King is 8% "
      + "(6% ranged) of current health, Lethal Tempo gives 6% attack speed per "
      + "stack (4.8% ranged), Lord Dominik's peaks at 12% against 1200 bonus "
      + "health, and Eclipse, Zhonya's, Sterak's, Muramana and others are "
      + "corrected. Abilities are no longer cast at ranks the champion's level "
      + "does not allow yet, the duel also shows the kill time if the enemy's "
      + "crowd control never lands, and each tab has its own link to share.",
  },
  {
    date: "4 December 2026",
    title: "NA win rates are on patch 7.3g",
    body:
      "The NA ladder was re-collected on 3 and 4 December, the top 30 players on "
      + "every champion with their win rates, ranks and the builds they had "
      + "equipped, so every server's win rates are now on 7.3g. Kassadin leads "
      + "NA, ahead of Kindred. Xin Zhao and Kog'Maw rose the most since the 24 "
      + "November board, and Talon and Volibear fell the furthest. Galio and "
      + "Graves keep their 24 November NA rows: their player stats did not load "
      + "during this capture, and they are recaptured next. Global, which "
      + "averages EU, NA and SEA, moves with it.",
  },
  {
    date: "4 December 2026",
    title: "Rek'Sai added, with launch builds",
    body:
      "Rek'Sai is on the site on her release day, with her abilities and base "
      + "stats from wildriftfire. She has no ladder data yet, so instead of a "
      + "copied guide build her page shows three launch builds from our build "
      + "generator: max damage, balanced and defensive. Her ability numbers were "
      + "not published yet, so damage estimates count items and basic attacks "
      + "only, and the builds are replaced by ladder data once ranked games are "
      + "collected.",
  },
  {
    date: "2 December 2026",
    title: "EU win rates are on patch 7.3g",
    body:
      "The EU ladder was re-collected on 1 and 2 December, the first EU board "
      + "played on 7.3g: the top 30 players on every champion, their win rates, "
      + "ranks and the builds they had equipped. Nidalee leads EU, ahead of "
      + "Rammus and Nilah. Sylas fell furthest after 7.3g's changes to him, and "
      + "Orianna, Tryndamere and Lux rose. Global, which now averages EU, NA and "
      + "SEA, moves with it. NA is still from 7.3f until its next collection.",
  },
  {
    date: "1 December 2026",
    title: "SEA win rates, leaderboard and builds are live",
    body:
      "Southeast Asia is the fourth server on the site. All 143 champions were "
      + "collected from the live SEA leaderboard between 29 November and 1 "
      + "December, the top 30 players of each: 4,251 players with their win "
      + "rates, ranks and the builds they had equipped. The tier list has an SEA "
      + "tab and champion pages can switch to SEA. Global still averages EU and "
      + "NA only.",
  },
  {
    date: "28 November 2026",
    title: "Build Studio v5",
    body:
      "Builds are generated by a newer model and take about half a minute "
      + "instead of up to two. The model now sees the official high-elo item "
      + "cores, rune pages and summoner spells from the Chinese server, with "
      + "their win and pick rates, as evidence to weigh rather than a build to "
      + "copy: your playstyle, power curve and matchup still decide the build, "
      + "and any popular core it leaves out comes with a reason. Where a "
      + "champion has no reliable official data, EU and NA top-player builds "
      + "play that role instead. Tanks and "
      + "bruisers were being given haste or mana boots when no enemy team was "
      + "chosen, even where nearly every top player buys Plated Steelcaps or "
      + "Mercury's Treads (Ornn 28 of 30, Leona 29 of 30); they now get the "
      + "boots the top players buy. Explanations are shorter. Builds cached "
      + "before today were retired, so every build you open is a v5 build.",
  },
  {
    date: "26 November 2026",
    title: "Patch 7.3g applied",
    body:
      "Vayne's ultimate gives more Attack Damage and Silver Bolts now scales "
      + "harder by rank. Irelia gains base Attack Damage, a shorter Bladesurge "
      + "cooldown and more healing. Garen's Judgment scales better with Attack "
      + "Damage and shreds more Armor. Smolder's Achooo! and Flap, Flap, Flap "
      + "cooldowns went up, and Sylas heals more from bonus Health. Berserker's "
      + "and Gunmetal Greaves, Guinsoo's Rageblade and Ardent Censer lost "
      + "attack speed, Harmonic Echo lost Ability Power, Immortal Shieldbow's "
      + "shield grew, and Absolute Focus gives less and needs 70% Health. Our "
      + "Absolute Focus Ability Power had been 2 to 30 where Riot's pre-patch "
      + "value was 4 to 40; it now carries Riot's 3.3 to 30. The win rates are "
      + "still from the 7.3f collection.",
  },
  {
    date: "17 November 2026",
    title: "Patch 7.3f applied, and Sylas added",
    body:
      "Sylas is on the site with his abilities, a starter build from the "
      + "wildriftfire guide and China's numbers since his release. His ultimate "
      + "casts the enemy's ultimate, which the damage estimates cannot "
      + "simulate, so his figures cover his own kit only. For 7.3f, Kalista's "
      + "Pierce, Shen's Stand United, Kassadin, and Viktor's area damage were "
      + "cut, while Viktor's single-target spells, Lucian, Rumble, Yasuo, "
      + "Graves and Akshan went up. Irelia trades base damage for Attack "
      + "Damage scaling. Luden's Echo, Rod of Ages, Lich Bane, Morellonomicon, "
      + "Hextech Rocketbelt and Goredrinker are stronger or cheaper, and "
      + "Liandry's Torment and Eclipse lost damage. Several of our numbers did "
      + "not match Riot's pre-patch values (Viktor's Siphon Power, Graves' and "
      + "Yasuo's armor, Lucian's ratios); all of them now carry the 7.3f values. "
      + "Overlay versions older than 3.2-alpha no longer get builds: update from "
      + "the Discord.",
  },
  {
    date: "1 November 2026",
    title: "The Build Studio is back to normal speed",
    body:
      "Some generations were taking over a minute. When a build came back "
      + "with a problem, the full retry skipped the fast model the rest of the "
      + "generation used and ran on a slower one, so a single retry could "
      + "double the wait. Retries now stay on the same model, and builds and "
      + "counter builds come back in seconds again. China's builds, duo "
      + "partners and item shifts were refreshed from the 1 November captures "
      + "at the same time.",
  },
  {
    date: "28 October 2026",
    title: "Patch 7.3d applied",
    body:
      "Shyvana's human form hits harder: more Health and attack speed growth, "
      + "shorter cooldowns and much higher Flame Breath ratios, with less "
      + "omnivamp and haste from her late upgrades. Camille, Lee Sin and Akali "
      + "gain attack speed growth, Lee Sin's ultimate hits harder and Akali has "
      + "more armor. Nasus has more Attack Damage and resists on his ultimate but "
      + "less Spirit Fire damage. Malphite's shield and Thunderclap, Ekko's "
      + "damage to monsters, Samira's ratios, Ashe's crit bonus and Singed's "
      + "Health, speed and cooldowns were cut, and Miss Fortune's Love Tap and "
      + "Bullet Time went up. Divine Sunderer is 100 gold cheaper, Essence Reaver "
      + "has 5 more Attack Damage, Fiendhunter Bolts' Opening Barrage hits "
      + "harder, Stormrazor's Bolt is weaker, and Whispering Circlet and Diadem "
      + "of Songs lost Heal and Shield Power. Three of our numbers did not match "
      + "what Riot says they were before the patch (Shyvana's Twin Bite "
      + "cooldowns, Malphite's Thunderclap armor ratio and Samira's melee Flair "
      + "ratio); all three now carry the 7.3d values. Win rates are still the "
      + "7.3b boards in EU and NA until the next collection.",
  },
  {
    date: "24 October 2026",
    title: "China this week, patch impact, and builds across patches",
    body:
      "The meta page is now five tabs instead of one long scroll. Its Builds tab "
      + "adds China this week: the cores and rune pages rising fastest in China's "
      + "Legendary queue, the items and keystones built most by role, and summoner "
      + "spells by lane. A new patch impact page breaks down what 7.3b did to every "
      + "item and rune it changed: Warmog's fell from a core item in 11 lanes to 7, "
      + "while Thornmail's price rise barely moved it. On champion pages, loadouts "
      + "now default to a 7-day view, mark builds emerging in China, and can be "
      + "compared across patches, where each build is scored against its own patch "
      + "so an older one that still wins is flagged rather than buried.",
  },
  {
    date: "23 October 2026",
    title: "Full EU and NA boards, and win rate over time",
    body:
      "The eight champions the first pass missed are recaptured, so all 142 "
      + "are on 7.3b in both EU and NA. Every champion page now has a chart of "
      + "its win rate across each collection since June, with balance patches "
      + "marked, and a Global, EU, NA and China switch that changes every chart "
      + "and stat on the page to that server's board. In China the chart adds "
      + "Tencent's daily rate over every ranked game, drawn dashed because it "
      + "measures all players rather than the top of the ladder.",
  },
  {
    date: "22 October 2026",
    title: "EU and NA boards collected on 7.3b",
    body:
      "Both western ladders were scraped again from 19 to 22 October, the first "
      + "boards played on 7.3b: 136 champions in EU and 140 in NA, the top 30 "
      + "players of each. Janna, Lucian, Norra, Swain, Vel'Koz and Warwick in EU, "
      + "and Ambessa and Vel'Koz in NA, were not captured cleanly and keep their "
      + "7.3a numbers until they are. Player rank badges are missing from this "
      + "collection: the profile screenshots were taken before the badge had "
      + "finished drawing, so they could not be read reliably and were left "
      + "blank rather than guessed. China's board is unchanged.",
  },
  {
    date: "15 October 2026",
    title: "Patch 7.3b applied",
    body:
      "Volibear's Frenzied Maul hits harder and heals more, Jhin reaches his "
      + "missing-Health cap at level 10, Tryndamere gets a flat 0.5% crit per "
      + "Fury and a stronger Spinning Slash, and Yasuo's shield and crit damage "
      + "went up. Hwei's passive, shield, Stirring Lights and Crushing Maw were "
      + "cut, Nocturne lost early damage, Health growth and ultimate uptime, "
      + "Yunara's on-hit damage and ultimate cooldown were nerfed, and Senna "
      + "lost crit damage, Attack Damage per Mist and Piercing Darkness damage. "
      + "Youmuu's, Statikk Shiv and Yun Tal are 100 gold cheaper, Locket is 100 "
      + "cheaper with 100 more Health, Thornmail is 150 dearer, and Warmog's "
      + "needs 1250 bonus Health. Electrocute hits harder early, Cheap Shot "
      + "recovers in 5 seconds, and Grasp and Aery were trimmed. Win rates are "
      + "still the 7.3a boards until the next collection.",
  },
  {
    date: "15 October 2026",
    title: "Five numbers that were wrong before 7.3b",
    body:
      "Applying the patch meant checking every number it touched against what "
      + "Riot said it had been, and five did not match. Grasp of the Undying "
      + "was listed and simulated at 2% of max Health when the game had it at "
      + "3.3%, so tanks running it were undersold. Tryndamere's Spinning Slash "
      + "scaled off total Attack Damage in the fight engine when it scales off "
      + "bonus, which overrated it. Yasuo's shield, Tryndamere's crit per Fury "
      + "and Hwei's passive text were also out of date. Separately, Rammus and "
      + "Samira's champion pages were still showing their base stats from "
      + "before 7.3a, and the patch history had credited Vi, Sion, Mel and six "
      + "others with 79 bug fixes they never had, because a name was matched "
      + "inside other words: Sion in 'occasionally', Mel in 'melee'. All of "
      + "these are corrected.",
  },
  {
    date: "11 October 2026",
    title: "The Build Studio is live again",
    body:
      "Generations are running normally and the maintenance notice is gone. "
      + "Builds are authored by the model alone for now: the engine-judged "
      + "tournament, which measured several candidate builds and fed the "
      + "numbers back before the final pick, is switched off. It cost 25 to "
      + "30 seconds on every biased generation, and turning it off is a "
      + "latency decision rather than a verdict on the measurements, which "
      + "are unchanged and still tested.",
  },
  {
    date: "11 October 2026",
    title: "China win rates, leaderboard and builds are live",
    body:
      "All 142 champions were captured from the live China leaderboard, the "
      + "top 30 players on each. This is a different kind of China data than "
      + "the site has carried before: the existing figures are Tencent's "
      + "published win, pick and ban rates across a whole bracket, which are "
      + "still here and still the right answer to how a champion does in "
      + "China generally. These are the best players on each champion, "
      + "measured the same way EU and NA are, which makes a three-server "
      + "comparison like for like for the first time. The Global ranking "
      + "averages all three boards again, the leaderboard has 3,713 Chinese "
      + "players with the builds they had equipped, and player search covers "
      + "them. Hwei comes out strongest on the board by a wide margin.",
  },
  {
    date: "7 October 2026",
    title: "EU win rates are on patch 7.3a",
    body:
      "EU has been re-collected, all 142 champions, the first EU board played "
      + "entirely on 7.3a. With NA re-collected the day before, both western "
      + "servers are now measured on the same patch and the same 30-deep "
      + "boards, so an EU-versus-NA gap is a difference between the servers "
      + "rather than between two collection dates. Senna comes out strongest "
      + "on both (61.6 EU, 62.0 NA), which is the marksman overhaul landing "
      + "the same way twice. China is unchanged; those figures come from "
      + "Tencent and follow their own cycle.",
  },
  {
    date: "6 October 2026",
    title: "NA win rates, leaderboard and builds are live",
    body:
      "All 142 champions were re-collected from the live NA leaderboard, the "
      + `first NA board played entirely on patch ${NA_WINRATE_PATCH}. That covers `
      + "champion win rates and tiers, the full top-30 player board for every "
      + "champion with ranks and per-player records, and the builds those "
      + "players actually had equipped. Senna comes out the strongest champion "
      + "on the server by a clear margin, which is the marksman overhaul "
      + "landing. CN has not been re-collected yet, so EU still shows its "
      + "older board and anything that averages the two servers mixes the "
      + "old EU numbers with the new NA ones.",
  },
  {
    date: "4 October 2026",
    title: "Regional data collection has started",
    body:
      `The ${COLLECTION_REGIONS} collection run is underway and is expected to `
      + `finish ${COLLECTION_EXPECTED_FINISH}. Each region's win rates, tiers and `
      + "builds are published as soon as its pass completes, so the boards change "
      + "region by region rather than all at once. The bar under the menu shows "
      + "how far each region has got, and the current boards stay visible until "
      + "their region is replaced.",
  },
  {
    date: "1 October 2026",
    title: "Regional data collection scheduled",
    body:
      `${COLLECTION_REGIONS} collection begins ${COLLECTION_START} and is expected `
      + `to finish ${COLLECTION_EXPECTED_FINISH}. The ladder boards will update as `
      + "each region is completed; until then, the current boards remain visible.",
  },
  {
    date: "29 September 2026",
    title: "Patch 7.3a applied: balance follow-up",
    body:
      "Hwei's damage was reduced, Samira, Tristana, Draven and Viego were "
      + "buffed, and Rammus, Malphite, Caitlyn, Senna, Syndra, Swain and Yuumi "
      + "were adjusted. Yun Tal Wildarrows now has 35% Attack Speed and a 25s "
      + "Flurry cooldown, Whispering Circlet and Diadem of Songs use 0.25% "
      + "Harmony, Death's Dance costs 3300 gold, Smite burns for less early, and "
      + "the post-plating turret resistance window and main crystal health were reduced."
      + " Win rates stayed on the previous boards until the next collection.",
  },
  {
    date: "21 September 2026",
    title: "Patch 7.3 applied: the marksman overhaul",
    body:
      "Ten items joined the shop (Yun Tal Wildarrows, Stormrazor, Rapid Firecannon, "
      + "Fiendhunter Bolts, Hexoptics C44, Immortal Shieldbow, Statikk Shiv, Echoes of "
      + "Helia, Whispering Circlet, Diadem of Songs) and three left it: Magnetic "
      + "Blaster, Soul Transfer and Searing Crown. Base critical strike damage is 200% "
      + "instead of 175%, the attack speed cap is 3, and Lifesteal is a new stat that "
      + "heals from attacks only. Legend: Tenacity became Legend: Haste and Ingenious "
      + "Hunter is gone. Thirty-two champions changed abilities, and every champion in "
      + "the game has new attack speed numbers, so the damage and build figures across "
      + "the site have all moved. Win rates stayed on the previous boards "
      + "until the next collection.",
  },
  {
    date: "18 September 2026",
    title: "The Draft Assistant is live",
    body:
      "Track champion select as it happens: tap a slot to fill it, tap again to "
      + "clear it, for all ten bans and both teams. It suggests what to pick from "
      + "the champions you actually play, reads what their comp is built to do, "
      + "and turns their five into a counter build with one tap. On a PC it can "
      + "also read a mirrored phone screen, so nothing has to be tapped at all.",
  },
  {
    date: "11 September 2026",
    title: "Basic attack damage corrected for nine champions",
    body:
      "The fight engine was charging a normal basic attack on top of kits whose "
      + "passive IS the attack, so Graves' shotgun, Ashe's Frost Shot, Renekton's "
      + "empowered strike and six others were counted roughly twice. Graves read "
      + "2.44 times his attack damage per auto where the game says 1.44. Crit was "
      + "affected in both directions: it never reached Graves' actual shotgun, and "
      + "Ashe was being given critical strike damage she does not have. Build "
      + "recommendations are unchanged, because those come from the model rather "
      + "than the engine. The damage figures shown beside them are now accurate.",
  },
  {
    date: "11 September 2026",
    title: "Patch 7.2e applied to items and abilities",
    body:
      `Vi, Janna, Swain, Nautilus and Malphite, plus Eclipse, Unending Despair `
      + "and Seeker's Armguard. Win rates stayed on the previous boards until "
      + "the next collection.",
  },
];
