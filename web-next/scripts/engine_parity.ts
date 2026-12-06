/** TS half of scripts/engine_parity.py -- resolves the shared battery and
 *  writes the stats for the Python side to diff. Run via the Python script. */
import { resolveStats, rotationDetail, supportValue, championTarget, duel,
         scoreVsComp } from "../src/lib/engine";
import * as fs from "fs";
import * as path from "path";

const ROOT = path.resolve(__dirname, "..", "..");
// PARITY_BATTERY lets the Python half hand over a generated sweep without
// overwriting the committed battery file.
const batteryPath = process.env.PARITY_BATTERY
  || path.join(ROOT, "scripts", "engine_parity_battery.json");
const battery: [string, string[], string[]][] = JSON.parse(
  fs.readFileSync(batteryPath, "utf-8"));
const FIELDS = ["ap", "bonusAd", "hp", "bonusHp", "mana", "haste", "crit", "critMult",
  "onHitPhys", "onHitMagic", "onHitPctMaxHp", "onHitPctCurrentHp",
  "mrShred", "mrShredFlat", "spellbladeApPct", "spellbladeMagic",
  "cleaveFlat", "cleavePctBonusHp", "healShieldAmp", "shieldPctMaxHp", "apAmp",
  "armor", "mr", "dotPctMaxHp", "extraOnHitApplications", "as", "baseAs",
  // See the note on the Python half: these cover penetration, vamp and tenacity,
  // where the two engines silently disagreed on every single item.
  "flatPen", "pctPen", "flatMagicPen", "pctMagicPen",
  "vamp", "lifestealPct", "omnivampPct", "tenacity",
  "dr", "giant", "execute", "armorShred",
  "grievousWounds", "shieldCut", "basicAttackDr", "targetAsSlow",
  "ccRemoval", "stasisSec", "drMagic", "drPhys", "ehp",
  // See the note on the Python half: the damage path itself, not only the
  // stats feeding it.
  "rot8", "rot8Autos",
  "rot8Casts", "rot8UltCasts", "rot8Physical", "rot8Magic", "rot8True",
  "rot8SpellbladeProcs", "rot8FirstHitProcs", "rot8ProcHealing",
  "rot8ProcMaxHealthGain",
  // See the Python half: `bonusAd` was compared and `ad` was not.
  "ad", "baseAd", "baseAs",
  "runeAllyHealPerSec", "allyShield", "shield", "support", "rot8Bolts",
  // See the Python half: champion ability area damage in the 1v3.
  "rot8AbilityAoe",
  // See the Python half: the fight surface, ported to Python on 2026-09-11.
  "tgtHp", "tgtArmor", "tgtMr", "tgtBonusHp", "tgtSustain", "tgtShield",
  "tgtCcDepth", "tgtCcSeconds",
  "duelTtk", "duelDamage", "duelDps", "duelLockdown", "duelOverkill",
  "duelAutos", "duelPhys", "duelMagic",
  "duelTtk4", "duelDamage4", "duelTtk8", "duelDamage8", "duelTtkNoCc",
  "compTtk", "compEhp", "compScore"];

/** Must match PARITY_TARGET in scripts/engine_parity.py. */
const PARITY_TARGET = { label: "parity", hp: 2600, armor: 90, mr: 60, bonusHp: 900 };
/** Must match DUEL_FOE in scripts/engine_parity.py. */
const DUEL_FOE = { label: "foe", hp: 4100, armor: 180, mr: 70, bonusHp: 1400,
  sustainPerSec: 90, shield: 1100, ccDepth: 2, ccSeconds: 1.5, stasisSec: 0,
  tenacity: 0, basicAttackDr: 0.12, asSlow: 0.15 };
/** Must match COMP_CARRY in scripts/engine_parity.py. */
const COMP_CARRY = { name: "carry", hp: 2900, armor: 95, mr: 60, bonusHp: 950,
  sustainPerSec: 40, shield: 300, ccDepth: 1, ccSeconds: 1.5,
  basicAttackDr: 0, asSlow: 0, stasisSec: 0 };
const NO_KILL = -1;
const out: Record<string, Record<string, number>> = {};
for (const [champ, items, runes] of battery) {
  const st: any = resolveStats(champ, 15, items, runes);
  if (st) {
    const rot = rotationDetail(champ, st, PARITY_TARGET, 8, 15);
    st.rot8 = Math.round(rot.damage * 100) / 100;
    st.rot8Casts = Object.values(rot.casts).reduce(
      (sum: number, row: any) => sum + (Number(row.casts) || 0), 0);
    st.rot8UltCasts = Number(rot.casts?.["4"]?.casts) || 0;
    st.rot8Physical = Number(rot.byType.physical) || 0;
    st.rot8Magic = Number(rot.byType.magic) || 0;
    st.rot8True = Number(rot.byType.true) || 0;
    st.rot8SpellbladeProcs = Number(rot.spellbladeProcs) || 0;
    st.rot8FirstHitProcs = Number(rot.firstHitProcs) || 0;
    st.rot8ProcHealing = Number(rot.procHealing) || 0;
    st.rot8ProcMaxHealthGain = Number(rot.procMaxHealthGain) || 0;
    st.rot8Autos = Math.round(rot.autoDamage * 100) / 100;
    st.support = Math.round(supportValue(champ, items, runes, 15) * 100) / 100;
    const sh = (st.shield + st.shieldPctBonusHp * st.bonusHp
      + st.shieldPctMaxHp * st.hp) * (1 + st.healShieldAmp);
    const phys = 100 / (100 + st.armor) * (1 - (st.drPhys ?? 0));
    const magic = 100 / (100 + st.mr) * (1 - (st.drMagic ?? 0));
    const dr = st.dr < 1 ? st.dr : 0.99;
    st.ehp = Math.round((st.hp + sh) / (0.5 * phys + 0.5 * magic) / (1 - dr) * 100) / 100;
    st.rot8Bolts = Math.round(rot.boltDamage * 100) / 100;
    // See the Python half: the multi-target axis needed something comparing it.
    const rot3 = rotationDetail(champ, st, PARITY_TARGET, 8, 15, 2);
    st.rot8AbilityAoe = Math.round(rot3.abilityAoeDamage * 100) / 100;
    // ---- the fight surface ----------------------------------------------
    const tgt: any = championTarget(champ, 15, items, runes) ?? {};
    const d: any = duel(champ, items, runes, { ...DUEL_FOE }, 15) ?? {};
    const comp: any = scoreVsComp(champ, items, runes,
      { carry: { ...COMP_CARRY }, adShare: 0.6, apShare: 0.4, level: 15 });
    st.tgtHp = tgt.hp ?? 0; st.tgtArmor = tgt.armor ?? 0; st.tgtMr = tgt.mr ?? 0;
    st.tgtBonusHp = tgt.bonusHp ?? 0;
    st.tgtSustain = Math.round((tgt.sustainPerSec ?? 0) * 100) / 100;
    st.tgtShield = Math.round((tgt.shield ?? 0) * 100) / 100;
    st.tgtCcDepth = tgt.ccDepth ?? 0; st.tgtCcSeconds = tgt.ccSeconds ?? 0;
    st.duelTtk = d.ttk == null ? NO_KILL : d.ttk;
    st.duelTtkNoCc = d.ttkNoCc == null ? NO_KILL : d.ttkNoCc;
    st.duelDamage = d.damage ?? 0; st.duelDps = d.dps ?? 0;
    st.duelLockdown = d.lockdown ?? 0; st.duelOverkill = d.overkill ?? 0;
    st.duelAutos = d.autos ?? 0;
    st.duelPhys = d.byType?.physical ?? 0; st.duelMagic = d.byType?.magic ?? 0;
    const d4: any = duel(champ, items, runes, { ...DUEL_FOE }, 4) ?? {};
    const d8: any = duel(champ, items, runes, { ...DUEL_FOE }, 8) ?? {};
    st.duelTtk4 = d4.ttk == null ? NO_KILL : d4.ttk; st.duelDamage4 = d4.damage ?? 0;
    st.duelTtk8 = d8.ttk == null ? NO_KILL : d8.ttk; st.duelDamage8 = d8.damage ?? 0;
    st.compTtk = comp.ttkCarry == null ? NO_KILL : comp.ttkCarry;
    st.compEhp = comp.ehpVsComp ?? 0; st.compScore = comp.score ?? 0;
  }
  out[`${champ}|${items.join("+")}|${runes.join("+")}`] = Object.fromEntries(
    FIELDS.map((f) => [f, Math.round((Number(st?.[f]) || 0) * 10000) / 10000]));
}
fs.writeFileSync(path.join(ROOT, "scratch_ts_stats.json"), JSON.stringify(out, null, 1));
console.log("ts side:", Object.keys(out).length, "cases");
