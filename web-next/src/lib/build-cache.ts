/**
 * Cache for generated builds.
 *
 * Every generation is a real model call: the better part of a minute of
 * waiting, a few tenths of a cent, and one of the user's ten daily
 * generations. But the inputs
 * are a small, closed set -- champion, role, playstyle, objective, power spike,
 * damage path, and (in counter mode) up to five enemies. Two players asking for
 * "Graves, jungle, standard, balanced" want the same answer, and the model is
 * being paid to produce it twice.
 *
 * So the finished build is stored against a hash of its inputs. A hit returns
 * instantly and, deliberately, does NOT spend a generation from the daily
 * allowance: we did not pay for a model call, so neither should the player.
 *
 * The patch is part of the key. When the item and rune data move to 7.3, every
 * 7.2 build stops being reachable rather than quietly outliving its patch.
 */
import crypto from "node:crypto";
import statRules from "@/data/stat_rules.json";
import { kvGetJson, kvSetJson } from "@/lib/kv";

/** Builds are only valid for the patch whose item and rune data produced them. */
const PATCH = (statRules as { targetPatch?: string }).targetPatch ?? "unknown";

/** Long enough to span a patch cycle; the patch in the key does the real work. */
const TTL_SECONDS = 60 * 60 * 24 * 45;

/**
 * Local development must never read or write the shared production build
 * cache.  This keeps a local experiment from silently reusing (or replacing)
 * a production answer while still allowing an explicit opt-in when a cache
 * integration itself needs to be tested.
 */
export const BUILD_CACHE_ENABLED =
  process.env.NODE_ENV !== "development" ||
  process.env.ENABLE_LOCAL_BUILD_CACHE === "true";

export interface BuildRequestKey {
  /** Language of the explanations; joins the key only when not English, so
   *  every existing English entry keeps its key. */
  language?: string;
  champion: string;
  role: string;
  playstyle: string;
  objective: string;
  gamePhase: string;
  damagePath: string;
  /** auto | crit | onhit | lethality | ability. Optional so older callers
   *  (the v1 API, cached-build) keep their keys. */
  damageStyle?: string;
  championForm: string;
  aheadEnemy: string;
  mode: string;
  riskTolerance?: string;
  buildBias?: string;
  /** The player's own rank bracket; a Master+ build and an Emerald build are
   *  different answers to the same champion. */
  skillLevel?: string;
  enemies: string[];
  allies: string[];
  /** Items and runes the player pinned; part of the key so a locked request
   *  never serves an unlocked cached build. */
  lockedItems?: string[];
  lockedRunes?: string[];
  /** Explicit opt-out from curated champion/archetype/item recommendations. */
  unrestrictedMode?: boolean;
}

/**
 * Stable key for one request. Enemies and allies are sorted, because facing
 * Darius and Garen is the same problem as facing Garen and Darius, but the
 * snowball threat is not sorted away: it names one specific enemy.
 */
export function buildCacheKey(request: BuildRequestKey): string {
  const shape = JSON.stringify({
    patch: PATCH,
    champion: request.champion.toLowerCase(),
    role: request.role.toLowerCase(),
    playstyle: request.playstyle,
    objective: request.objective,
    gamePhase: request.gamePhase,
    damagePath: request.damagePath,
    // Only a chosen damage type joins the key, so an Auto request hashes
    // exactly as it did before the selector existed.
    ...(request.damageStyle && request.damageStyle !== "auto"
      ? { damageStyle: request.damageStyle }
      : {}),
    championForm: request.championForm,
    aheadEnemy: request.aheadEnemy,
    mode: request.mode,
    riskTolerance: request.riskTolerance ?? "medium",
    // Only present when the slider moved. A balanced request must serialise to
    // the exact shape it had before the slider existed: the balanced prompt is
    // byte-identical to the pre-slider prompt, so every v24 entry stays valid,
    // and adding the field unconditionally would have silently flushed the
    // whole namespace for no behavioural difference.
    ...(request.buildBias && request.buildBias !== "balanced"
      ? { buildBias: request.buildBias }
      : {}),
    skillLevel: request.skillLevel ?? "average",
    enemies: [...request.enemies].map((e) => e.toLowerCase()).sort(),
    allies: [...request.allies].map((a) => a.toLowerCase()).sort(),
    ...(request.language && request.language !== "en" ? { language: request.language } : {}),
    lockedItems: [...(request.lockedItems ?? [])].map((s) => s.toLowerCase()).sort(),
    lockedRunes: [...(request.lockedRunes ?? [])].map((s) => s.toLowerCase()).sort(),
    unrestrictedMode: request.unrestrictedMode === true,
  });
  // Bump the version whenever the advisor's OUTPUT shape or logic changes, so
  // builds cached under the old behaviour are never served. v3: builds gained
  // summoner spells and item/rune locks. v4: the advisor was reworked around
  // derived champion combat profiles -- item scores split into competitive
  // candidates and a mandatory audit, situational swaps became reorderings
  // carrying a full resulting build, and rune swaps that free an item slot now
  // name its replacement. A v3 entry would render with pieces missing.
  // v5: requests carry risk tolerance, structured counter threats, per-mode
  // metadata (requestMeta) and, in counter mode, a counterSummary; a v4 entry
  // predates those, so it must not be served for a v5-shaped request.
  // v6: rune reasons were being stored against the wrong runes. They are zipped
  // with the runes by index, so one reason written for a rune that did not make
  // the final page shifted every reason after it, and a v5 entry has that
  // baked in -- a live Pantheon build explained Hubris as "Eyeball Collector:
  // scales AD from takedowns". Reasons are now re-keyed to the rune they name,
  // and every build cached before that fix is unreachable.
  // v7: the advisor changed MODEL. Every v6 entry was authored by DeepSeek,
  // and the switch to Gemini was made on build quality -- it won a blind
  // five-champion comparison judged on the builds themselves. Serving the
  // DeepSeek answer for the next 45 days would mean the change reaches nobody
  // who asks for a champion someone has already asked for. The prompt and the
  // validator moved underneath it too: kits now state energy costs, illegal
  // rune pages and mistimed swaps are rejected up front, and a build that
  // fails validation is no longer served at all.
  // v8: counter builds cached under v7 were generated while enemy shielding
  // was measured but not itemizable, so none of them answer it. The cache is
  // only hours old, so retiring it costs little against serving a build that
  // ignores four shielders for the next 45 days.
  // v9: summoner spells moved from a static lookup to the model, which can see
  // the enemy comp the lookup never could. A v8 entry carries the lookup's
  // answer -- correct, but blind to the matchup it was generated against.
  // v10: four changes to what the advisor produces, each of which makes a v9
  // entry wrong rather than merely older.
  //   - Support builds open with the free support item. Every cached support
  //     build skips it, which is the role's entire gold income.
  //   - Mana-bound kits are told mana is a limiting stat. Cached Sona and Ryze
  //     builds carry no mana item at all.
  //   - The damage path now reaches the boots, so cached AP builds can be
  //     holding attack-speed boots.
  //   - Active items are audited rather than passed over, so cached builds
  //     under-represent them.
  // Serving any of those for the next 45 days would hide all four fixes from
  // exactly the champions someone has already asked about.
  // v11: v10 was bumped too early. Five changes to what the advisor produces
  // landed AFTER it -- playstyles rewritten from mechanism to outcome, Max
  // stats no longer discounting actives, the summoner pool rules, and the
  // request reaching the rune page and the summoner slots instead of stopping
  // at the items. v10 went live before the last of those deployed, so entries
  // written in that window carry builds from the older prompt and would be
  // served for the full 45 days.
  //
  // The lesson, for whoever bumps this next: the version has to move with the
  // LAST advisor change that ships, not the first one noticed.
  // v12: builds now carry a playGuide. A v11 entry has no guide at all, so
  // serving one would render the panel empty for every champion someone has
  // already asked about -- which is most of the popular ones.
  // v13: seven champions had a multi-hit empowered attack counted as ONE on-hit
  // application, so Pantheon, Renekton, Shyvana, Viego, Fiora, Graves and Lee
  // Sin all read as low on-hit reliance and never saw on-hit items considered.
  // Sundered Sky's truncated passive text was repaired in the same batch. A v12
  // entry for any of them was built from the wrong profile.
  // v18, and v17 is deliberately SKIPPED: v17 keys exist in KV from the
  // 2026-07-29 window that was rolled back the same day, so reusing the number
  // would serve those entries again. v18: Kayn form text no longer fights an
  // explicit playstyle, and explicit-playstyle builds are authored by the
  // escalation model -- cached preference builds (including a live tanky
  // 'burst' Rhaast) predate both.
  // v19: complex champions (forms, curated identities, derived tanks -- 30 of
  // 141) escalate to the premium model even on standard requests. v18 entries
  // for those champions are minutes old and lite-authored, and Malphite's
  // measured failure was exactly a lite-authored standard build.
  // v20: the prompt was reworked in the 2026-08-05/06 batch and none of it
  // bumped the cache: ladder-core required candidates with scoring teeth, the
  // item-to-item synergyWith field, Burst and Glass cannon merged into
  // One-shot, the typical-comp unknown-enemy block, redundancy and
  // reactive-item withholding removed, and best-of-N machinery. A v19 counter
  // build predates all of it -- the reported symptom was a Graves counter
  // versus a triple-shield comp (Lee Sin, Riven, Karma) that carried no
  // Serpent's Fang, while a fresh generation of the identical request picks it
  // second with shields as its top stated priority. The stale entry was the
  // whole difference.
  // v21: everything that landed AFTER the v20 bump, in the same day -- threat
  // priority is now driven by measured enemy win rates, counter builds must
  // answer with at least one rune, the studio summoner pool reads the typical
  // ranked comp (Barrier joined it), skill level exists, and Skarner moved to
  // Baron. v20 was bumped mid-batch, so an entry written in the gap carries a
  // prompt none of those saw. The v20 namespace is hours old and likely near
  // empty; retiring it costs nothing and removes the doubt.
  // v22: the champion and rune source data turned out to predate patch 7.2 --
  // the Jul 6 scrape missed the 7.2 rune nerfs (~30 runes) and 14 champions'
  // ability changes (Lee Sin's whole kit among them), and ability formulas
  // were never re-extracted after the 7.2a / 7.2b text edits either. A v21
  // entry for any affected champion was reasoned from pre-7.2 numbers.
  // v23: patch 7.2c (2026-08-12) changed nine champions -- Cho'Gath, Jinx,
  // Nilah, Leona, Rumble, Nasus, Ryze, Warwick, Kog'Maw -- and ability
  // formulas were re-extracted for all nine, so a v22 entry for any of them
  // was reasoned from 7.2b damage, cooldowns and base stats. Warwick's ult
  // alone moved from 125/300/475 on 80/70/60 to 100/275/450 on 100/90/80.
  //
  // The whole namespace goes, not just those nine, because the key is a hash
  // of the request shape and the stored value records no champion: there is
  // nothing to match on, so a targeted purge is not possible. Counter builds
  // would need it anyway, since one names enemies rather than the champion
  // being built. 270 entries retired.
  // v24: 7.2c turned out to carry ITEM changes as well, and v23 was cut before
  // they were applied. The whole boots tier moved (Berserker's 30 to 35% attack
  // speed, Mercury's tenacity 15 to 30%, Armored Advance 35 to 30 armor,
  // Spellslinger's 40 to 35 AP) and five legendaries with it, including
  // Sunfire Aegis going 20 to 40 armor for 425 to 350 health. A v23 entry
  // priced items that no longer exist at those numbers, which is exactly what
  // a build recommendation is built out of. Three entries retired.
  // v25: the model now times the tier-3 boot upgrade itself (bootsUpgradeAfter:
  // after how many completed items the ~1000g enchant is worth buying, 0 =
  // never this game). A v24 entry has no timing and would render the old fixed
  // "after 2 items" forever, and the evaluation section it was scored under
  // has left the page.
  // v26: counter builds gained the LANE OPPONENT block -- the enemy in your
  // role is named, its lane profile (ranged-into-melee, sustained harass,
  // burst, CC) is stated, and the rune page must answer that lane first. A
  // v25 counter entry was reasoned against the team aggregate only (the
  // reported Riven-vs-Teemo standard-runes case).
  // v27: the magic-penetration hard-exclusive group exists (Void Staff /
  // Cryptbloom / Bloodletter's Curse -- no shared passive NAME, so the
  // passive-text extraction never formed it). A v26 entry could legally
  // carry Cryptbloom + Bloodletter's, a pair the game refuses.
  // v28: 7.2c fully landed on the DERIVED surfaces -- ability formulas
  // re-extracted for the nine changed champions, stale item effects fixed
  // (Kaenic's shield, Gunmetal's on-hit MS), and the Lucidity boots'
  // summoner-spell haste no longer counts as ability CDR. A v27 entry was
  // reasoned from pre-7.2c fight numbers.
  // v29: patch 7.2d (2026-08-26). Thirteen champions and two items moved, and
  // the derived surfaces moved with them -- ability formulas re-extracted for
  // the eleven whose text changed, Yone's base armor cut 43 -> 37, Edge of
  // Night's flat armor penetration 8 -> 12 and Stormsurge 2900 -> 2800 gold.
  // A v28 entry was reasoned from 7.2c numbers: it would still rate Twisted
  // Fate's Stacked Deck at 45% AP and price Stormsurge out of builds it now
  // fits.
  // v30: the enemy threat profile the counter prompt argues from changed
  // underneath it. Healing and shielding are now derived from the extracted
  // formulas rather than a scrape tag that sat on 109 of 141 champions, and
  // hard crowd control from the ability tooltips rather than one on 134 of
  // 141. A v29 counter build was reasoned against a picture where every comp
  // sustained and every comp had maximum crowd control; the namespace is a
  // few hours old, so retiring it costs almost nothing.
  // v31: counter prompts now carry the items that answer each threat category
  // this comp actually raised, drawn from the champion's own legal pool. A v30
  // build was chosen while the categories were prose -- "apply grievous
  // wounds" with no statement of which items do -- so it could answer a
  // sustain comp with nothing that cuts healing and still read as complete.
  // v32: the comp's own damage split now decides the resistance. A resistance
  // was previously requested only from an enemy who carries with basic
  // attacks, so a team of ability mages asked for none: the model was shown no
  // magic resist item at all and reached for the one it could name unprompted,
  // Mercury's Treads. Every v31 counter build against a magic comp is boots
  // and nothing else. Tenacity also stopped being bought against a single
  // stun, and hard crowd control stopped counting effects an enemy applies to
  // their own allies.
  // v33: the counter prompt can finally say how to KILL what they built. Every
  // response category was defensive or anti-sustain, so a comp of four tanks
  // was handed the assassin comp's menu minus one entry and returned the same
  // five items: durableTargetCount went 1 -> 4 across ten test comps and
  // changed nothing. Percentage penetration, flat penetration and magic
  // penetration are now separate categories raised from that count. Measured:
  // between-comp item overlap fell from 60.6% to 45.5% against a 55.7%
  // same-comp noise floor, so a v32 counter build was chosen by a generator
  // that could not express the answer to a frontline.
  // v34: the ladder block stopped deciding builds. It printed only the single
  // most common keystone and cut every item under a 30% pick rate, so Graves
  // was handed Fleet Footwork and nothing else, and took it into four tanks
  // four times out of four; removing the block entirely flipped that to
  // Conqueror 4/4. Every variation the top fifty actually ran is now offered,
  // still with no counts and no provenance. Mercurial Scimitar (5/50) came
  // back with it, which is the only anti-crowd-control item those players buy.
  // Also new: percentage/flat penetration split, a cc_immunity category, and
  // fight-length guidance on the rune page. Every v33 counter build was
  // chosen from a menu that could not express most of this.
  // v35: patch 7.3, which is the largest data change this cache has ever seen.
  // Base critical strike damage went from 175% to 200% and the attack speed
  // cap from 2.5 to 3; ten items arrived and three left; forty-two items moved;
  // Legend: Tenacity became Legend: Haste and Ingenious Hunter is gone; every
  // champion's attack speed was restated and 141 of them have new base stats.
  // A v34 entry was reasoned from a shop and a stat table that no longer
  // exist, item for item.
  // v36: production moved from Gemini 3.6 Flash to Gemini 3.8 Flash, and the
  // advisor's item catalog was rebuilt to include the complete patch 7.3 shop.
  // A v35 hit would bypass both changes and could keep returning an older
  // model's build -- including builds that never considered the new items --
  // for the remainder of the 45-day TTL.
  // v37: reconcile patch 7.3 champion tooltips and combat formulas with the
  // final Riot notes, including removed mechanics that previously survived
  // in generated data. Cached builds must be reasoned from the corrected kit.
  // v39: maximum-damage builds are no longer one unmeasured model draw. One
  // response proposes three legal cores, the fight engine measures all three,
  // recombines their nominated items and runes into an optional stronger fourth
  // candidate, and a second model pass selects a tested whole build from the
  // disclosed DPS, TTK, AoE and durability dimensions. Old max-damage cache
  // entries never went through that tournament and must not mask it.
  // v40: the maximum-damage tournament now ranks its finalists across ADC,
  // mage, fighter, bruiser and tank profiles plus a capped two-secondary-target
  // 1v3 item-AoE scenario. A v39 result was optimized mainly against one
  // target profile and can hide the multi-profile winner.
  // v41: item and rune procs now share an explicitly tested cooldown scheduler,
  // and Blade of the Ruined King's Drain uses its real three-hit arm, 1.5s
  // duration and 30s cooldown instead of a static uptime value.
  // v42: max-damage tournaments now count structured champion ability AoE in
  // the capped 1v3 panel. Old winners were judged on item AoE alone.
  // v43: execution-dependent effects now carry floor/expected/ceiling bands,
  // and tournament scoring weights them by the player's skill profile.
  // v44: Sudden Impact now requires an intrinsic kit trigger, First Strike is
  // capped to its three-second window, and Coup de Grace starts below 40% HP.
  // v45: maximum-damage tournaments cover distinct AD/AP/crit/on-hit
  // archetypes and search the full legal item pool inside each path.
  // v46: the tournament is no longer maximum-damage only. Every bias on the
  // damage/durability axis runs it, scored on a blend of damage delivered and
  // surviving to deliver it, so balanced, damage-leaning, durability-leaning
  // and maximum-durability answers are measured rather than written in one
  // unranked draw. Champion ability AoE is also derived across the roster
  // instead of Graves alone, which moves the 1v3 number on most kits, and
  // Goredrinker's active now lands in the browser engine as well as the
  // advisor's. Two engine corrections go with it: a placeholder 1.0 cooldown on
  // an attack rider no longer saturates Spellblade (Jinx's weapon swap was
  // charging it 10 times in 8 seconds), and the archetype gate no longer lets
  // attack speed alone qualify a pure AP item for an AD path, which is what put
  // Dusk and Dawn in a maximum-damage Jinx build. A third recalibrates
  // %current-health on-hit: Blade of the Ruined King is charged against the
  // target's starting health, and the decay factor was 0.7 where a target that
  // dies inside the window averages 0.5. Nothing cached before this saw any
  // of it.
  // v47: the simulator stopped flattering multi-target on-hit and started
  // paying crit what 7.3 owes it, which moves most marksman builds. Secondary
  // targets are now reachable 65% and 40% of a fight rather than 100%, so
  // Runaan's bolts no longer triple the on-hit bundle for free. Caitlyn's
  // Headshot, Miss Fortune's Q and R and Jhin's ultimate carry the crit
  // scaling 7.3 gave them instead of their printed ratios. Goredrinker's
  // point-blank active pays a ranged champion a quarter of the melee number.
  // Statikk's chain lightning now exists in the browser engine too. Every
  // cached build predates all of it.
  // v48: patch 7.3a balance follow-up. Hwei, Samira, Rammus, Malphite,
  // Tristana, Draven, Caitlyn, Senna, Syndra, Swain, Yuumi and Viego formulas,
  // plus Yun Tal, support-item Harmony and Death's Dance, all changed.
  // v49: purchase order became stage-aware for early armour penetration, and
  // tier-2 boots now have their own completion timing alongside the tier-3
  // upgrade. Older evidence can show Lord Dominik's too early and omit boots.
  // v53: shortlist validation accepts the alternate items/shortlist response
  // keys Gemini sometimes uses while retaining the legal-pool fill.
  // v52: shortlist validation now canonicalizes aliases and fills a short
  // Gemini response from the supplied legal pool instead of silently falling
  // back to the entire catalog.
  // v54: salvage valid tournament candidates instead of degrading to model-only
  // when Gemini returns one malformed or missing archetype candidate.
  // v55: expose full local tournament diagnostics, broaden AP/frontline paths,
  // and make early boot timing cost-aware instead of forcing boots second/last.
  // v56: never serve a model-only fallback cached while the tournament was
  // failing; the local debug panel now surfaces the exact failure reason.
  // v57: invalidate the fallback generated before fixing the frontline
  // archetype filter's undefined `stats` reference.
  // v58: repair max-damage candidate rune pages before measurement so a
  // post-judge rune fix cannot erase a valid tournament winner.
  // v59: expose whether the judge chose the model or engine and why.
  // v60: include the judge rationale bullets in local debug output.
  // v61: repair stale preset handling and allow crit plus penetration paths.
  // v62: let the engine tournament proceed with one legal model seed.
  // v69: deterministic engine-win gate (5% lead + coverage safety),
  // competitive re-simulation for Gemini item replacements, and request-local
  // engine memoization. Older tournament decisions must not bypass the gate.
  // v70: the mechanic-coverage sweep expanded champion formula corrections,
  // item/rune overrides, recipe-aware purchase ordering, and the AP/frontline
  // identity validation path. Retire builds generated before those corrections
  // so local and production tests exercise the current engine and advisor.
  // v71: identity hard limits now apply to completed item combinations. A
  // forbidden crit/on-hit/lethality path can no longer pass as a bruiser build
  // merely because each item is individually legal.
  // v72: apply those identity limits before beam pruning so a valid bruiser
  // path cannot disappear behind high-scoring forbidden partials; also repair
  // the bruiser purchase-order survival calculation so evidence and recipes
  // are emitted instead of failing on an undefined effective-health value.
  // v73: enforce explicit AD-avoidance on tank identities, add Rammus Ball
  // Curl's ranked defensive/empowerment mechanics, and apply frontline
  // survival floors consistently across generation, engine and judge.
  // v74: experimental unrestricted mode is an explicit request dimension. A
  // curated build must never be served for the same champion/settings after
  // the player opts into the zero-curation exploration mode (or vice versa).
  // v75: frontline objective calibration, reactive Rammus/Thornmail contact
  // damage, late percentage-penetration ordering, defensive-boot tie breaks,
  // and stricter attack-speed/on-hit identity filtering.
  // v76: reviewed crit-affinity policy keeps crit items/paths out of
  // unreviewed tanks and bruisers while preserving strong and situational
  // melee crit identities.
  // v77: situational frontline crit is now explicitly off-meta. Only the
  // strong reviewed roster can enter a standard curated crit path; Vi,
  // Jarvan IV and Wukong (among others) must be crit-free unless the player
  // enables unrestricted mode. Retire v76 entries so an old crit result cannot
  // survive the stricter identity policy.
  // v78: Eclipse and Sundered Sky mechanics were corrected in the engine;
  // retire cached builds scored before their proc, shield, and sustain fixes.
  // v79: rune choice is model/ladder-led. The engine measures complete pages
  // instead of synthesizing and ranking thousands of context-blind pages.
  // v80: maximum-damage frontliners no longer inherit a mandatory two-item
  // defensive shell, and the final judge may tailor one complete rune page to
  // the engine's finished item core before it is legality-checked and measured.
  // v81: the engine-judged tournament is off, so every build is one model
  // draw again. This is the reverse of the v39-v46 bumps and retires the
  // cache for the same reason they did: a v80 hit on any damage or
  // durability lean was produced by a different process -- three legal cores
  // proposed, measured by the fight engine, then chosen from disclosed DPS,
  // TTK, AoE and durability numbers -- and serving it would mask the change
  // for the rest of the 45-day TTL. Put the tournament back and this bumps
  // again, in the other direction.
  // v83: patch 7.3b. Volibear, Jhin, Tryndamere, Hwei, Nocturne, Yunara,
  // Senna and Yasuo formulas changed; Youmuu's, Locket, Thornmail, Statikk
  // and Yun Tal prices moved, Locket gained Health; Electrocute, Cheap Shot,
  // Grasp and Aery changed. Tryndamere's Spinning Slash also scales off bonus
  // AD now rather than total, and Rammus and Samira finally carry their 7.3a
  // base stats on the page. Every cached build predates all of it.
  // v84: the ladder consensus behind the advisor prompt was rebuilt after the
  // Lethal Tempo repair. Lethal Tempo had been invisible to it, so 14 to 15
  // champions per region -- the marksmen, Master Yi, Tryndamere, Yone -- were
  // described to the model with their runner-up keystone as the main one.
  // v85: Gemini owns the purchase order. The engine used to re-sort the
  // model's items by its own staged score before the UI saw them, so "Optimal
  // build order" showed the engine's order while the reasoning described the
  // model's. The default power curve is now an early-game spike, and
  // unrestricted mode must depart from the ladder's build instead of handing
  // it back under an experimental banner. Every cached build has the old order.
  // v86: the crit policy reads the ladder. Items a tenth of a champion's top
  // players build are no longer "never-build" (Mortal Reminder on Vi, 67% of
  // EU games, was rejected), Riven may build a crit path, and every champion
  // can choose an AD/AP/hybrid path and a damage type.
  // v87: patch 7.3d. Shyvana, Camille, Malphite, Ekko, Lee Sin, Akali, Nasus,
  // Samira, Ashe, Miss Fortune and Singed changed; Fiendhunter Bolts, Divine
  // Sunderer, Essence Reaver, Whispering Circlet, Diadem of Songs and
  // Stormrazor moved. Every cached build predates all of it.
  // v88: patch 7.3f. Kalista, Viktor, Shen, Irelia, Graves, Akshan, Lucian,
  // Rumble, Kassadin and Yasuo changed; Luden's Echo, Rod of Ages, Lich Bane,
  // Morellonomicon, Hextech Rocketbelt, Liandry's Torment, Eclipse and
  // Goredrinker moved, and Sylas joined the roster.
  // v89: patch 7.3g. Vayne, Irelia, Garen, Smolder and Sylas changed;
  // Immortal Shieldbow, Berserker's and Gunmetal Greaves, Ardent Censer,
  // Harmonic Echo, Guinsoo's Rageblade and Absolute Focus moved.
  // v90: Build Studio v5. Gemini 4 Hydrogen at low thinking, official
  // high-elo builds as evidence, and the tank/bruiser boots fix (cached Ornn
  // builds still carried Ionian Boots of Lucidity).
  // v91: the official evidence went unranked (no rates, no complete pages)
  // and default-requests-only; v90 max-damage builds could copy the #1 core.
  // v92: base stats grow on the game's curve (perLevel x (0.7 + 0.04 x l)),
  // not a straight line, so every mid-level stat the engine computes moved;
  // plus Draven Q's 7.3a ratio and Kai'Sa R's shield AD ratio.
  // v93: base stats for 138 champions from the CN app's level 1-15 tables
  // (owner-checked in game); AD, mana and armor at 15 mostly went up.
  // v94: items and runes as the game shows them (owner tooltip checks):
  // Lethal Tempo 6%/4.8%, Lord Dominik's 12% at 1200, BotRK 8%/6%, Eclipse
  // 7.2e shield, Muramana 1200 mana, Statikk/Luden's target counts.
  // v95: ability cooldowns, damage bases and ratios from the game client's
  // own ability tables (100 cooldowns, 18 bases, 4 ratios, 2 bonus-AD fixes).
  // v96: 22 ability ratio/base fixes from the game's tooltips (Volibear R
  // landing damage, Akshan R bullets, Rek'Sai, Lucian, Yone, Lee Sin, Kayn...).
  // v97: mechanics from the game's tooltips: Mordekaiser Q isolation and level
  // damage, Ryze Q bonus mana, Swain R recast, Rek'Sai's burrowed engage.
  // v98: generate builds exclusively with Flash Lite and the free Gemini key.
  return `build:v98:${crypto.createHash("sha256").update(shape).digest("hex").slice(0, 32)}`;
}

export async function readCachedBuild(key: string): Promise<Record<string, unknown> | null> {
  if (!BUILD_CACHE_ENABLED) return null;
  return kvGetJson<Record<string, unknown> | null>(key, null);
}

export async function writeCachedBuild(key: string, build: unknown): Promise<void> {
  if (!BUILD_CACHE_ENABLED) return;
  try {
    await kvSetJson(key, build, TTL_SECONDS);
  } catch {
    /* a cache miss next time is not worth failing a successful generation over */
  }
}
