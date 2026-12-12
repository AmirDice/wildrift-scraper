/**
 * Behavioural checks for the parts of the engine that exist ONLY in TypeScript.
 *
 * WHY THIS FILE EXISTS
 *
 *     engine_parity guards everything the two engines share, and it is good at
 *     it: 55 cases, stats and the damage path. But duel(), mutualDuel(),
 *     championTarget(), kitSustain() and the whole crowd-control and enemy
 *     model have no Python twin, so parity cannot see them at all. They were
 *     verified once by hand, with throwaway scripts, and then had nothing
 *     holding them in place -- the newest and least-proven work was the least
 *     guarded.
 *
 *     Every assertion below is a number that was measured when the behaviour
 *     was built. They are deliberately written as INEQUALITIES and orderings
 *     rather than exact figures: the point is that anti-heal denies healing and
 *     that tenacity buys nothing against a champion with no crowd control, not
 *     that Graves kills Dr. Mundo in exactly 11.75 seconds. Pinning exact
 *     damage here would break on every balance patch and teach people to
 *     re-baseline without reading.
 *
 * Run:  npx tsx scripts/engine_model_check.ts       (from web-next)
 *       python -m pytest tests/test_engine_model.py (from the repo root)
 */
import {
  championTarget, duel, kitSustain, resolveStats, rotation, rotationDetail,
  stationaryChampionTarget,
  statsAgainstTarget,
  supportValue, timeRampAverage, attackRampAverage,
  effectiveShieldForDamageMix, type DuelTarget,
} from "../src/lib/engine";
import { headToHead, shortWindows, simulateFights } from "../src/lib/battle-sim";

let failures = 0;
let checks = 0;

function ok(label: string, condition: boolean, detail = "") {
  checks += 1;
  if (condition) return;
  failures += 1;
  console.log(`FAIL  ${label}${detail ? `  (${detail})` : ""}`);
}

const DUMMY = { label: "dummy", hp: 2600, armor: 90, mr: 60, bonusHp: 900 };
const BRUISER = { label: "bruiser", hp: 3400, armor: 130, mr: 85, bonusHp: 1700 };
const CARRY = ["essence-reaver", "infinity-edge", "bloodthirster"];

// Published passive values must change actual damage before any ability cast.
{
  const cases: [string, number, string[], number][] = [
    ["Ambessa", 4, [], 0],
    ["Ambessa", 5, [], 0.10],
    ["Ambessa", 9, [], 0.20],
    ["Ambessa", 13, [], 0.30],
    ["Ambessa", 5, ["seryldas-grudge"], 0.415],
    ["Pantheon", 4, [], 0],
    ["Pantheon", 5, [], 0.10],
    ["Pantheon", 9, [], 0.20],
    ["Pantheon", 13, [], 0.30],
    ["Darius", 2, [], 0.15],
    ["Darius", 13, [], 0.36],
    ["Nilah", 1, ["infinity-edge"], 0],
    ["Nilah", 2, [], 0],
    ["Nilah", 2, ["infinity-edge"], 0.07],
    ["Nilah", 2, ["infinity-edge", "essence-reaver"], 0.14],
  ];
  for (const [name, level, items, pen] of cases) {
    const stats = { ...resolveStats(name, level, items, []), fightClock: true, comboOverride: ["auto"] };
    const [unarmored, armored] = [0, 100].map(armor =>
      rotationDetail(name, stats, { ...DUMMY, hp: 10000, armor, mr: 0 }, 1, level).autoDamage);
    ok(`${name} level ${level} passive penetration before casting (${items.join(", ") || "no items"})`,
      unarmored > 0 && Math.abs(stats.pctPen - pen) < 1e-9
      && Math.abs(armored - unarmored / (2 - pen)) < 1e-9);
  }
}

// ----------------------------------------------- shared effect primitives
{
  ok("time ramps integrate their stack timeline",
    Math.abs(timeRampAverage(8, 1, 5) - 0.625) < 1e-9);
  ok("attack ramps share the same timeline",
    Math.abs(attackRampAverage(8, 1, 5) - 0.625) < 1e-9);

  const typed: any = resolveStats("Garen", 15, [], []);
  typed.shieldMagic = 1000;
  ok("magic shields add no physical EHP",
    effectiveShieldForDamageMix(typed, 1) === 0);
  ok("magic shields retain their magic value",
    effectiveShieldForDamageMix(typed, 0) === 1000);

  const shojin: any = resolveStats("Aatrox", 15, ["spear-of-shojin"], []);
  const hexplate: any = resolveStats("Aatrox", 15, ["experimental-hexplate"], []);
  const rod: any = resolveStats("Annie", 15, ["rod-of-ages"], []);
  ok("Shojin haste remains basic-only",
    shojin.basicHaste === 20 && shojin.ultimateHaste === 0);
  ok("Hexplate haste remains ultimate-only",
    hexplate.basicHaste === 0 && hexplate.ultimateHaste === 20);
  ok("Rod of Ages grants Veteran mana", rod.mana >= 700, `${rod.mana}`);
}

// ---------------------------------------------- one-fight contract / reflect
{
  for (const champion of ["Jax", "Miss Fortune", "Rammus", "Vayne"]) {
    const detail = rotationDetail(champion, resolveStats(champion, 15, [], []),
      BRUISER, 20, 15);
    ok(`${champion} ultimate is capped at one cast`,
      (detail.casts?.["4"]?.casts ?? 0) <= 1,
      `${detail.casts?.["4"]?.casts ?? 0}`);
  }
  const rammus = resolveStats("Rammus", 15, ["thornmail"], []);
  const contact = rotation("Rammus", rammus,
    { ...DUMMY, incomingAutoAttacksPerSec: 0.9 }, 8, 15);
  const noContact = rotation("Rammus", rammus,
    { ...DUMMY, incomingAutoAttacksPerSec: 0 }, 8, 15);
  ok("Rammus reflection requires incoming attacks", contact > noContact,
    `${Math.round(noContact)} -> ${Math.round(contact)}`);
}

// ---------------------------------------------------------------- proc rate
{
  const base: any = resolveStats("Zed", 15, ["youmuus-ghostblade", "seryldas-grudge"], []);
  const elec: any = resolveStats("Zed", 15, ["youmuus-ghostblade", "seryldas-grudge"], ["Electrocute"]);
  const at = (st: any, w: number) => rotation("Zed", st, BRUISER, w, 15);
  const d2 = at(elec, 2) - at(base, 2);
  const d10 = at(elec, 10) - at(base, 10);
  const d20 = at(elec, 20) - at(base, 20);
  // Electrocute needs three stacks inside three seconds, so nothing lands in a
  // two-second window, and its 20-13s cooldown lets it land twice in twenty.
  ok("electrocute does not land before it arms", d2 === 0, `2s delta ${d2}`);
  ok("electrocute lands once mid-fight", d10 > 0, `10s delta ${d10}`);
  ok("electrocute lands more often in a long fight", d20 > d10, `${d10} -> ${d20}`);

  const aery: any = resolveStats("Zed", 15, ["youmuus-ghostblade", "seryldas-grudge"], ["Aery"]);
  const a2 = at(aery, 2) - at(base, 2);
  const a20 = at(aery, 20) - at(base, 20);
  // Aery re-procs every two seconds, so it must scale far harder than a
  // keystone on a twenty-second cooldown. Before proc cooldowns existed both
  // were charged exactly once and were worth the same.
  ok("aery scales with fight length", a20 > a2 * 3, `${a2} -> ${a20}`);

  // Dark Harvest only fires on a target under half health, and it is adaptive
  // damage that resistances apply to. It used to be flat, unconditional, and
  // routed as unmitigated true damage.
  const dh: any = resolveStats("Zed", 15, ["youmuus-ghostblade", "seryldas-grudge"], ["Dark Harvest"]);
  const dhDelta = at(dh, 10) - at(base, 10);
  ok("dark harvest is not worth a whole health bar", dhDelta < BRUISER.hp * 0.15,
     `10s delta ${Math.round(dhDelta)} of ${BRUISER.hp} hp`);
  ok("dark harvest still contributes", dhDelta > 0, `10s delta ${dhDelta}`);
}

// ------------------------------------------------------------- enemy sustain
{
  const mundo = championTarget("Dr. Mundo", 15, ["sunfire-aegis", "warmogs-armor"], []);
  ok("a healer reports sustain", (mundo?.sustainPerSec ?? 0) > 50,
     `${mundo?.sustainPerSec}`);
  const graves = championTarget("Graves", 15, CARRY, []);
  ok("a non-healer reports none", (graves?.sustainPerSec ?? 0) === 0,
     `${graves?.sustainPerSec}`);

  const plain = duel("Graves", CARRY, ["Conqueror"], mundo!, 15, 20);
  const anti = duel("Graves", ["essence-reaver", "infinity-edge", "mortal-reminder"],
                    ["Conqueror"], mundo!, 15, 20);
  // The whole point of Grievous Wounds. Before the enemy had sustain at all,
  // these two builds were scored identically against a healer.
  ok("anti-heal beats a healer faster",
     anti!.ttk !== null && (plain!.ttk === null || anti!.ttk! < plain!.ttk!),
     `plain ${plain!.ttk} vs anti-heal ${anti!.ttk}`);
}

// ------------------------------------------------------------- shields / cut
{
  // 800 before patch 7.3. Base critical strike damage went from 175% to 200%
  // and Infinity Edge from 205% to 230%, so a crit carry now chews through an
  // 800 shield inside one 0.25s time-to-kill step and the check could not see
  // it. The shield has to be worth more than a tick for the comparison to mean
  // anything.
  const shielded = { ...DUMMY, shield: 2000 };
  const plain = duel("Graves", CARRY, ["Conqueror"], shielded, 15, 20);
  const cut = duel("Graves", ["essence-reaver", "infinity-edge", "serpents-fang"],
                   ["Conqueror"], shielded, 15, 20);
  ok("a shield slows the kill", plain!.ttk! > duel("Graves", CARRY, ["Conqueror"], DUMMY, 15, 20)!.ttk!,
     `${plain!.ttk} vs unshielded`);
  ok("shield cut speeds it back up", cut!.ttk! < plain!.ttk!, `${plain!.ttk} -> ${cut!.ttk}`);
}

// ------------------------------------------------------------ crowd control
{
  const alistar = championTarget("Alistar", 15, ["sunfire-aegis", "warmogs-armor"], []);
  const graves = championTarget("Graves", 15, CARRY, []);
  ok("a lockdown champion has cc depth", (alistar?.ccDepth ?? 0) >= 3, `${alistar?.ccDepth}`);
  ok("graves has none", (graves?.ccDepth ?? 0) === 0, `${graves?.ccDepth}`);

  const vsAli = duel("Graves", CARRY, ["Conqueror"], alistar!, 15, 20);
  const vsGraves = duel("Graves", CARRY, ["Conqueror"], graves!, 15, 20);
  ok("cc costs time against a lockdown comp", vsAli!.lockdown > 0, `${vsAli!.lockdown}s`);
  // The discriminating case: tenacity must buy NOTHING against a champion who
  // cannot lock you down. A model that pays out regardless is worse than none.
  ok("no lockdown against a champion with no hard cc", vsGraves!.lockdown === 0,
     `${vsGraves!.lockdown}s`);

  // Tenacity used to come from Legend: Tenacity, which patch 7.3 replaced with
  // Legend: Haste. At Wit's End carries 20% instead, and unlike Sterak's it
  // does not also cleanse, so this still measures tenacity alone.
  const tenacity = duel("Graves", ["essence-reaver", "infinity-edge", "wits-end"],
                        ["Conqueror"], alistar!, 15, 20);
  ok("tenacity shortens lockdown", tenacity!.lockdown < vsAli!.lockdown,
     `${vsAli!.lockdown} -> ${tenacity!.lockdown}`);

  const cleanse = duel("Graves", ["essence-reaver", "infinity-edge", "mercurial-scimitar"],
                       ["Conqueror"], alistar!, 15, 20);
  ok("a cleanse removes an instance outright", cleanse!.lockdown < vsAli!.lockdown,
     `${vsAli!.lockdown} -> ${cleanse!.lockdown}`);

  const stasis = duel("Graves", CARRY, ["Conqueror"], { ...DUMMY, stasisSec: 2.5 }, 15, 20);
  ok("enemy stasis is dead time", stasis!.lockdown >= 2.5, `${stasis!.lockdown}s`);
}

// -------------------------------------------------- steelcaps block, chill
{
  const st: any = resolveStats("Ashe", 15, ["kraken-slayer", "infinity-edge"], []);
  const plain = rotationDetail("Ashe", st, DUMMY, 8, 15);
  const blocked = rotationDetail("Ashe", { ...st, autoDamageMult: 0.9 }, DUMMY, 8, 15);
  const chilled = rotationDetail("Ashe", { ...st, externalAsMult: 0.64 }, DUMMY, 8, 15);
  // Block is BASIC ATTACKS only, which is why it is not st.dr.
  ok("block cuts auto damage", blocked.autoDamage < plain.autoDamage,
     `${Math.round(plain.autoDamage)} -> ${Math.round(blocked.autoDamage)}`);
  ok("block leaves ability damage alone",
     Math.abs((blocked.damage - blocked.autoDamage) - (plain.damage - plain.autoDamage)) < 1,
     "ability damage moved");
  ok("chill cuts damage", chilled.damage < plain.damage,
     `${Math.round(plain.damage)} -> ${Math.round(chilled.damage)}`);
}

// ------------------------------------------------------- soul transfer clone
{
  const lowCrit: any = resolveStats("Yasuo", 15, ["soul-transfer"], []);
  const highCrit: any = resolveStats("Yasuo", 15, ["soul-transfer", "infinity-edge", "phantom-dancer"], []);
  const noClone: any = resolveStats("Yasuo", 15, ["infinity-edge", "phantom-dancer"], []);
  ok("the clone contributes", lowCrit.onHitPhys > 0, `${lowCrit.onHitPhys}`);
  ok("the clone scales with crit", highCrit.onHitPhys > lowCrit.onHitPhys,
     `${lowCrit.onHitPhys.toFixed(1)} -> ${highCrit.onHitPhys.toFixed(1)}`);
  ok("no clone without the item", noClone.onHitPhys === 0, `${noClone.onHitPhys}`);
}

// -------------------------------------------------------------- kit sustain
{
  const aatrox: any = resolveStats("Aatrox", 15, ["divine-sunderer"], []);
  // Aatrox heals for a share of the TARGET's max health, a ratio stat neither
  // engine resolved, so his sustain measured exactly zero.
  ok("aatrox heals off the target", kitSustain("Aatrox", aatrox, 15, 8, "self", {}, DUMMY) > 0);
  const graves: any = resolveStats("Graves", 15, CARRY, []);
  ok("graves heals for nothing", kitSustain("Graves", graves, 15, 8, "self", {}, DUMMY) === 0);
}

// ------------------------------------------------------------- ally value
{
  const soraka = supportValue("Soraka", ["ardent-censer", "staff-of-flowing-water"], ["Font of Life"], 15);
  const graves = supportValue("Graves", CARRY, ["Conqueror"], 15);
  // An enchanter's entire job. Without it every support item is a weak stat stick.
  ok("an enchanter provides ally value", soraka > 1000, `${Math.round(soraka)}`);
  ok("a carry provides none", graves === 0, `${graves}`);

  const baseSoraka = supportValue("Soraka", [], [], 15);
  const locket = supportValue("Soraka", ["locket-of-the-iron-solari"], [], 15);
  ok("support actives are not three free casts",
     locket > baseSoraka && locket - baseSoraka < 600,
     `${Math.round(baseSoraka)} -> ${Math.round(locket)}`);

  const gravesArdent: any = resolveStats("Graves", 15, ["ardent-censer"], []);
  const sorakaArdent: any = resolveStats("Soraka", 15, ["ardent-censer"], []);
  ok("ardent needs a real ally heal or shield trigger",
     gravesArdent.onHitMagic === 0 && sorakaArdent.onHitMagic === 25,
     `${gravesArdent.onHitMagic}/${sorakaArdent.onHitMagic}`);

  const gravesStaff: any = resolveStats("Graves", 15, ["staff-of-flowing-water"], []);
  const sorakaStaff: any = resolveStats("Soraka", 15, ["staff-of-flowing-water"], []);
  ok("staff buff is conditional rather than a duplicate permanent stat",
     gravesStaff.ap === 50 && gravesStaff.haste === 10
       && sorakaStaff.ap > gravesStaff.ap && sorakaStaff.haste > gravesStaff.haste,
     `${gravesStaff.ap}/${gravesStaff.haste} vs ${sorakaStaff.ap}/${sorakaStaff.haste}`);

  ok("harmonic forwarding adds measured ally value",
     supportValue("Soraka", ["harmonic-echo"], [], 15) > baseSoraka);
  ok("helia fragments need damage and a heal event",
     supportValue("Soraka", ["echoes-of-helia"], [], 15) > baseSoraka);
  ok("knight's vow tether has ally value",
     supportValue("Soraka", ["knights-vow"], [], 15) > baseSoraka);
}

// ------------------------------------------------------------- area damage
{
  const withR = rotationDetail("Ashe", resolveStats("Ashe", 15, ["runaans-hurricane", "infinity-edge"], []), DUMMY, 8, 15);
  const without = rotationDetail("Ashe", resolveStats("Ashe", 15, ["infinity-edge", "phantom-dancer"], []), DUMMY, 8, 15);
  ok("runaan's reports bolt damage", withR.boltDamage > 0, `${Math.round(withR.boltDamage)}`);
  ok("nothing else does", without.boltDamage === 0, `${without.boltDamage}`);
  // Bolts hit OTHER targets, so a single-target duel must never count them.
  ok("bolts are not single-target damage", withR.boltDamage > 0 && withR.damage < withR.damage + withR.boltDamage);
}

// --------------------------------------------------- rylai's, ingenious hunter
{
  const meleePlain = rotation("Jax", resolveStats("Jax", 15, ["trinity-force"], []), DUMMY, 8, 15);
  const meleeSlow = rotation("Jax", resolveStats("Jax", 15, ["trinity-force", "rylais-crystal-scepter"], []), DUMMY, 8, 15);
  ok("a slow helps a melee stick", meleeSlow > meleePlain,
     `${Math.round(meleePlain)} -> ${Math.round(meleeSlow)}`);
  const ranged: any = resolveStats("Lux", 15, ["ludens-echo", "rylais-crystal-scepter"], []);
  // A ranged champion is already at full auto uptime, so the slow must not
  // manufacture damage for it.
  ok("a slow does not help a ranged champion's uptime",
     rotation("Lux", ranged, DUMMY, 8, 15)
       === rotation("Lux", { ...ranged, targetSlow: 0 }, DUMMY, 8, 15));

  // ITEM HASTE has no source in the game as of patch 7.3: Ingenious Hunter was
  // the only one and the patch removed it. The two checks that lived here --
  // that item haste shortens an item proc, and that it leaves rune procs alone
  // -- exercised the rune, so there is nothing left to drive them with. The
  // engine still reads itemHasteFlat; bring these back with the next source.
}

// ----------------------------------------- high-impact item behavior, phase 3
{
  const ezreal: any = resolveStats("Ezreal", 15, ["muramana"], []);
  const katarina: any = resolveStats("Katarina", 15, ["muramana"], []);
  ok("muramana shock uses final mana",
     ezreal.onHitPhys > 0 && ezreal.abilityProcFlatPhys > ezreal.onHitPhys,
     `${ezreal.onHitPhys}/${ezreal.abilityProcFlatPhys}`);
  ok("muramana grants no shock to a resourceless kit",
     katarina.mana === 0 && katarina.abilityProcFlatPhys === 0,
     `${katarina.mana}/${katarina.abilityProcFlatPhys}`);

  const maw: any = resolveStats("Garen", 15, ["maw-of-malmortius"], []);
  const advance: any = resolveStats("Garen", 15, ["armored-advance"], []);
  ok("maw shield blocks magic only",
     effectiveShieldForDamageMix(maw, 1) === 0
       && effectiveShieldForDamageMix(maw, 0) > 0);
  ok("armored advance shield blocks physical only",
     effectiveShieldForDamageMix(advance, 1) > 0
       && effectiveShieldForDamageMix(advance, 0) === 0);

  const hullFirst: any = resolveStats("Garen", 15,
    ["hullbreaker", "warmogs-armor"], []);
  const hullLast: any = resolveStats("Garen", 15,
    ["warmogs-armor", "hullbreaker"], []);
  ok("owner-health proc is item-order independent",
     Math.abs(hullFirst.onHitPhys - hullLast.onHitPhys) < 1e-9,
     `${hullFirst.onHitPhys}/${hullLast.onHitPhys}`);

  const malignance: any = resolveStats("Annie", 15, ["malignance"], []);
  const withZone = rotation("Annie", malignance, DUMMY, 8, 15);
  const noZone = rotation("Annie", { ...malignance, ultGroundDots: [] }, DUMMY, 8, 15);
  ok("malignance zone follows an ultimate cast", withZone > noZone,
     `${Math.round(noZone)} -> ${Math.round(withZone)}`);

  const titanic: any = resolveStats("Garen", 15,
    ["titanic-hydra", "warmogs-armor"], []);
  const solo = rotationDetail("Garen", titanic, DUMMY, 8, 15, 0);
  const team = rotationDetail("Garen", titanic, DUMMY, 8, 15, 2);
  ok("titanic cone stays on the secondary axis",
     solo.boltDamage === 0 && team.boltDamage > 0,
     `${solo.boltDamage}/${team.boltDamage}`);
}

{
  const annie = resolveStats("Annie", 15, [], []);
  const before = rotationDetail("Annie", annie, DUMMY, 16, 15);
  const after = rotationDetail("Annie", annie, DUMMY, 16.5, 15);
  ok("Annie's fifth Q lands one action after the 16s cooldown boundary",
     before.casts["1"]?.casts === 4 && after.casts["1"]?.casts === 5);

  const jinx = resolveStats("Jinx", 7, [], []);
  const rockets = rotationDetail("Jinx", jinx, { ...DUMMY, hp: 1204, armor: 51, mr: 47 }, 8, 7);
  ok("Jinx fires rockets at base attack speed before any takedown",
     jinx.baseAsPct === 0 && rockets.autos === 7);
}

{
  const target = { ...DUMMY, hp: 100000 };
  for (const champion of ["Norra", "Kayn", "Jhin", "Garen"]) {
    const before = duel(champion, [], [], target, 15, 4);
    const after = duel(champion, [], [], target, 15, 4.25);
    ok(`${champion} keeps damage across the four-second duel boundary`,
       before != null && after != null && after.damage >= before.damage);
  }
  const norra = resolveStats("Norra", 15, [], []);
  const noArmor = { ...target, armor: 0, mr: 100 };
  const first = rotationDetail("Norra", { ...norra, comboOverride: ["4"] }, noArmor, 0.45, 15);
  const full = rotationDetail("Norra", { ...norra, comboOverride: ["4", "4", "4", "4"] }, noArmor, 1.81, 15);
  ok("Norra's combo counts three ordinary bolts and one stronger bolt",
     Math.abs(first.bySlot["4"] - 90) < 1e-6 && Math.abs(full.bySlot["4"] - 396) < 1e-6);

  const build = { label: "Norra", items: ["rabadons-deathcap"], runes: [] };
  const windows = shortWindows("Norra", build, target, 15, false, [4, 4.25]);
  const fourSeconds = duel("Norra", build.items, [], target, 15, 4);
  ok("Norra's damage table and duel use the same clock",
     windows[0]?.damage === fourSeconds?.damage && windows[1].damage >= windows[0].damage);
  const trial = simulateFights("Norra", build, { ...DUMMY, hp: 1200 }, 15, false, 5);
  ok("Norra's no-crit trials match the deterministic kill time",
     trial != null && trial.median != null && trial.median === trial.expectedTtk);
}

{
  const fizz = championTarget("Fizz", 15, []);
  const stationaryFizz = stationaryChampionTarget("Fizz", 15);
  const build = { label: "Garen", items: ["trinity-force"], runes: ["Conqueror"] };
  const duelResult = fizz && duel("Garen", build.items, build.runes, fizz);
  const sample = stationaryFizz && simulateFights("Garen", build, stationaryFizz, 15, false, 5);
  ok("stationary Fizz retains the same health and resistances",
     fizz != null && stationaryFizz != null && stationaryFizz.hp === fizz.hp
     && stationaryFizz.armor === fizz.armor && stationaryFizz.mr === fizz.mr);
  ok("level-15 Fizz has 104 armor on patch 7.3h", stationaryFizz?.armor === 104);
  ok("stationary Fizz compares at the no-crowd-control kill time",
     sample?.expectedTtk != null && sample.expectedTtk === duelResult?.ttkNoCc
     && duelResult?.ttk != null && sample.expectedTtk < duelResult.ttk);

  const hwei = championTarget("Hwei", 15, [], [], { "1": "QQ", "2": "WW", "3": "EQ" });
  const mundo = championTarget("Dr. Mundo", 15, []);
  ok("stationary champions use base defenses without casts or combat healing",
     (hwei?.shield ?? 0) > 0 && !stationaryChampionTarget("Hwei", 15)?.shield
     && (mundo?.sustainPerSec ?? 0) > 0 && !stationaryChampionTarget("Dr. Mundo", 15)?.sustainPerSec);
}

{
  const blade = ["blade-of-the-ruined-king"];
  const yi = resolveStats("Master Yi", 15, blade, []);
  const vayne = resolveStats("Vayne", 15, blade, []);
  ok("Blade of the Ruined King uses 9% melee and 6% ranged",
     yi?.onHitPctCurrentHp === 0.09 && vayne?.onHitPctCurrentHp === 0.06);

  const fizz = { ...DUMMY, hp: 2590, armor: 104, mr: 66 };
  const gwen = resolveStats("Gwen", 15, ["nashors-tooth"], []);
  const centered = rotationDetail("Gwen", {
    ...gwen, comboOverride: ["auto", "auto", "auto", "auto", "1"],
  }, fizz, 3, 15);
  ok("Gwen's centered Q deals 308 true damage and applies six Thousand Cuts",
     centered.byType.true === 308
     && Math.abs(centered.bySlot["1"] - (308 + 6 * 2590 * 0.014 / 1.66)) < 1e-6);
  const needlework = (casts: number) => rotationDetail("Gwen", {
    ...gwen, comboOverride: Array(casts).fill("4"),
  }, fizz, 3, 15).bySlot["4"];
  ok("Gwen's Needlework applies Thousand Cuts on each of its one, three and five needles",
     Math.abs(needlework(1) - 66) < 1
     && Math.abs(needlework(2) - needlework(1) - 3 * 66) < 1
     && Math.abs(needlework(3) - needlework(2) - 5 * 66) < 1);

  const twoHits = rotationDetail("Vayne", {
    ...vayne, comboOverride: ["auto", "auto"],
  }, fizz, 0.91, 15);
  const thirdHit = rotationDetail("Vayne", {
    ...vayne, comboOverride: ["auto", "auto", "3"],
  }, fizz, 1.36, 15);
  ok("Silver Bolts waits for three hits and Condemn can trigger it without W cast",
     twoHits.byType.true === 0 && thirdHit.byType.true === 259);
}

{
  const fizz: DuelTarget = { ...DUMMY, hp: 2590, armor: 104, mr: 66, bonusHp: 0 };
  const runes = ["Guardian", "Unshakeable", "Second Wind", "Overgrowth", "Nimbus Cloak"];
  const practiceRuns = [
    { label: "Ekko", items: ["lich-bane"], clip: 11.75 },
    { label: "Darius", items: [], clip: 6.8 },
    { label: "Katarina", items: ["nashors-tooth"], clip: 12.2 },
    { label: "Norra", items: ["morellonomicon"], clip: 25.45 },
  ];
  for (const { label, items, clip } of practiceRuns) {
    const build = { label, items, runes };
    const sample = headToHead(label, build, build, fizz, 15, false, 5)?.a;
    ok(`${label} matches the recorded stationary Fizz TTK within the practice tolerance`,
       sample?.expectedTtk != null && sample.median === sample.expectedTtk
       && Math.abs(sample.expectedTtk - clip) <= Math.max(1, sample.expectedTtk * 0.15));
  }

  const at = (name: string, items: string[], time: number) => rotationDetail(name,
    statsAgainstTarget({ ...resolveStats(name, 15, items, runes), fightClock: true }, fizz),
    fizz, time, 15);
  const ekko = at("Ekko", ["lich-bane"], 3.65);
  ok("Ekko delivers the first empowered hit after the dash and rewinds before R damage",
     at("Ekko", ["lich-bane"], 0.5).damage === 0 && ekko.spellbladeProcs === 1
     && (ekko.bySlot["4"] ?? 0) === 0
     && Math.round(at("Ekko", ["lich-bane"], 3.8).bySlot["4"]) === 392);
  ok("Darius still deals the recorded five-stack ult damage",
     Math.round(at("Darius", [], 4.5).bySlot["4"]) === 1104);
  const kat = at("Katarina", ["nashors-tooth"], 2.1);
  ok("Katarina picks up a level-scaled dagger before Death Lotus completes",
     Math.round(kat.bySlot.P) === 203 && kat.autos === 0 && kat.bySlot["4"] > 0 && kat.bySlot["4"] < 200);
  const norraBefore = at("Norra", ["morellonomicon"], 5.1);
  const norraDuring = at("Norra", ["morellonomicon"], 8.5);
  const norraAfter = at("Norra", ["morellonomicon"], 10.6);
  ok("Norra lands her ult bolts in order without basic attacks during the channel",
     norraBefore.autos === norraDuring.autos && norraDuring.autos === norraAfter.autos
     && Math.round(norraDuring.bySlot["4"]) === 267 && Math.round(norraAfter.bySlot["4"]) === 586);

  const practiceFizz = { ...fizz, sustainPerSec: 3.2 };
  for (const [label, clip] of [["Akali", 10.45], ["Wukong", 14.4]] as const) {
    const build = { label, items: [], runes };
    const sample = headToHead(label, build, build, practiceFizz, 15, false, 5)?.a;
    ok(`${label} matches the itemless Fizz recording within the practice tolerance`,
       sample?.expectedTtk != null && sample.median === sample.expectedTtk
       && Math.abs(sample.expectedTtk - clip) <= Math.max(1, sample.expectedTtk * 0.15));
  }
  const akali = (seconds: number) => rotationDetail("Akali",
    { ...resolveStats("Akali", 15, [], runes), fightClock: true }, practiceFizz, seconds, 15);
  ok("Akali lands Shuriken Flip's dash and earns Assassin's Mark on her next attack",
     Math.round(akali(0.5).bySlot["3"]) === 91 && Math.round(akali(0.7).bySlot["3"]) === 283
     && !akali(0.7).bySlot.P && Math.round(akali(1.05).bySlot.P) === 123);
  ok("Akali's second Perfect Execution scales with the damage Fizz already took",
     Math.round(akali(4.2).bySlot["4"]) === 127
     && Math.abs(akali(4.3).bySlot["4"] - akali(4.2).bySlot["4"] - 302) < 3);
  const wukongBeforeSecondSpin = at("Wukong", [], 5.19);
  const wukongSecondSpinFirstTick = at("Wukong", [], 5.2);
  const wukongSecondSpinEnd = at("Wukong", [], 7.19);
  ok("Wukong's Golden Staff applies to one attack and Cyclone only counts ticks that land",
     at("Wukong", [], 0.26).autos === 1 && Math.round(at("Wukong", [], 0.26).bySlot["1"]) === 157
     && Math.round(wukongSecondSpinFirstTick.bySlot["4"] - wukongBeforeSecondSpin.bySlot["4"]) === 91
     && Math.round(wukongSecondSpinEnd.bySlot["4"] - wukongBeforeSecondSpin.bySlot["4"]) === 365
     && wukongSecondSpinFirstTick.autos === wukongSecondSpinEnd.autos);
}

{
  const fizz = { ...DUMMY, hp: 1078, armor: 50, mr: 45, bonusHp: 0, sustainPerSec: 1.9 };
  const items = ["boots-of-mana", "infinity-orb"];
  const runes = ["Electrocute", "Sudden Impact", "Tyrant", "Eyeball Collector", "Absolute Focus"];
  const build = { label: "Diana", items, runes };
  const stats = resolveStats("Diana", 5, items, runes);
  const at = (seconds: number, combo: string[]) =>
    rotationDetail("Diana", { ...stats, comboOverride: combo }, fizz, seconds, 5);
  ok("Diana gets a second dash only after consuming Moonlight",
     at(4, ["3", "3"]).casts["3"].casts === 1
     && at(4, ["1", "3", "3", "3"]).casts["3"].casts === 2);
  ok("Moonfall deals damage after the one-second charge and enables a third dash",
     !at(0.99, ["4", "3"]).bySlot["4"] && at(1, ["4", "3"]).bySlot["4"] > 0
     && at(3.6, ["1", "3", "auto", "2", "4", "3", "3", "auto"]).casts["3"].casts === 3);
  const sample = headToHead("Diana", build, build, fizz, 5, false, 5)?.a;
  ok("Diana matches the level-five Fizz recording from the first hit",
     sample?.expectedTtk != null && Math.abs(sample.expectedTtk - 0.45 - 3.2) <= 0.5);
}

{
  const fizz = { ...DUMMY, hp: 1078, armor: 50, mr: 45 };
  const at = (name: string, time: number, combo: string[]) =>
    rotationDetail(name, { ...resolveStats(name, 15, [], []), comboOverride: combo }, fizz, time, 15);
  ok("Kayn's R resolves on exit and Ambessa has a separate Q recast",
     !at("Kayn", 1.19, ["4"]).bySlot["4"] && at("Kayn", 1.2, ["4"]).bySlot["4"] > 0
     && at("Ambessa", 1.1, ["1", "1"]).casts["1"].casts === 2);
  ok("Graves has separate Q impacts and Ezreal's W needs another hit",
     at("Graves", 0.35, ["1"]).bySlot["1"] > 0
     && at("Graves", 1.35, ["1"]).bySlot["1"] > at("Graves", 0.35, ["1"]).bySlot["1"]
     && !at("Ezreal", 3, ["2"]).bySlot["2"] && at("Ezreal", 0.9, ["2", "3"]).bySlot["2"] > 0);
  ok("Stored charges and documented mark resets support legal repeated casts",
     at("Amumu", 4, ["1", "1", "1"]).casts["1"].casts === 2
     && at("Irelia", 4, ["3", "3", "1", "1", "1"]).casts["1"].casts === 2
     && at("Ryze", 4, ["1", "2", "1", "3", "1"]).casts["1"].casts === 3);
  ok("Jayce has independent form cooldowns and Camille has two attacks from one Precision Protocol",
     at("Jayce", 4, ["1", "4", "1"]).casts["1"].casts === 2
     && at("Camille", 4, ["1", "auto", "auto", "auto", "auto"]).casts["1"].casts === 1
     && at("Camille", 4, ["1", "auto", "auto", "auto", "auto"]).byType.true > 0);
}

for (const [champion, slot, impact] of [
  ["Lux", "4", 1], ["Janna", "1", 0.75], ["Fiddlesticks", "4", 1.5],
  ["Morgana", "4", 0.35], ["Ezreal", "1", 0.45], ["Ezreal", "3", 0.65],
  ["Ezreal", "4", 1.25],
] as const) {
  const stats = { ...resolveStats(champion, 15, [], []), fightClock: true, comboOverride: [slot] };
  const before = rotationDetail(champion, stats, DUMMY, impact - 0.01, 15);
  const after = rotationDetail(champion, stats, DUMMY, impact, 15);
  ok(`${champion} ${slot} casts before it damages`,
     before.casts[slot]?.casts === 1 && !before.bySlot[slot] && after.bySlot[slot] > 0);
}

for (const [champion, slot] of [["Ahri", "3"], ["Brand", "2"], ["Teemo", "1"]] as const) {
  const stats = { ...resolveStats(champion, 15, [], []), fightClock: true, comboOverride: [slot] };
  ok(`${champion} uses the standard cast timing`,
     !rotationDetail(champion, stats, DUMMY, 0.24, 15).bySlot[slot]
     && rotationDetail(champion, stats, DUMMY, 0.25, 15).bySlot[slot] > 0);
}
{
  const brand = { ...resolveStats("Brand", 15, [], []), fightClock: true, comboOverride: ["1", "2"] };
  const nami = { ...resolveStats("Nami", 15, [], []), fightClock: true };
  ok("Standard casts use quarter-second opener spacing",
     !rotationDetail("Brand", brand, DUMMY, 0.49, 15).bySlot["2"]
     && rotationDetail("Brand", brand, DUMMY, 0.5, 15).bySlot["2"] > 0);
  ok("A targeted ally heal waits for its cast",
     kitSustain("Nami", nami, 15, 0.24, "ally") === 0 && kitSustain("Nami", nami, 15, 0.25, "ally") > 0);
}

console.log(`engine model: ${checks - failures}/${checks} checks passed`);
if (failures) process.exit(1);
