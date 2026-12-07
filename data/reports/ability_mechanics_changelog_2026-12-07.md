# Combat mechanics added from the game's tooltips (2026-12-07)

Applied by scripts/apply_game_mechanics.py, separate from the ratio corrections.
Simulated damage below: level 13, AP build, against a level-13 Garen with Thornmail.

| Champion | Mechanic | Old | New | Evidence | Engine logic | 3 s / 8 s damage |
|---|---|---|---|---|---|---|
| Mordekaiser | Q isolation x1.45/1.5/1.55/1.6 when it hits one enemy | an alt "Single-Target Bonus" component (bonus AD 45-60%) the engine never used | ability-level isolatedMultiplier; misread component dropped | text "increased by 45% if it hits only a single enemy"; the table row read as "Bonus AD Ratio" 45/50/55/60 is this increase | new isolatedMultiplier in both rotation paths, both engines; applies when the fight has no secondary targets | 352 / 933 -> 507 / 1398 |
| Mordekaiser | Q level damage 4-70 | not modelled | baseAdd 4-70 by level | text "80 + (4-70)" | existing baseAdd | (included above) |
| Ryze | Q 2% bonus mana (2.5% vs Flux) | not modelled ("bonus Mana ratio not modeled") | bonusMana ratio | text "70 + 45% AP + 2% bonus Mana" | new bonusMana stat = total mana - base pool, both engines | 784 / 1749 -> 802 / 1766 (Archangel's) |
| Rek'Sai | Burrowed engage: Prey Seeker (Q) and Un-burrow eruption (W) | not modelled (W had no damage; Q only Queen's Wrath) | two damage events, each once per fight (new oncePerFight flag) | table: Prey Seeker 55/90/125/160, Unburrow 35/65/95/125; text: 25% bonus AD + 70% AP, 35 + 80% AP | new oncePerFight component flag in both rotation paths, both engines | 487 / 1724 -> 630 / 1867 (Black Cleaver + Sterak's) |
| Swain | R recast Demonflare 150 + 45% AP | not modelled | own damage event once per R cast | text "Recast: Deals 150 (150 + 45% AP)" | existing per-cast component | 846 / 1386 -> 916 / 1456 |

Flags: Rek'Sai's burrowed hits count once, at the engage; re-burrowing mid-fight to repeat them is a play pattern the game gives no number for. Swain's recast base is 150 at every rank because the game's table has no
recast row (the rule is firm for ratios, less so for base damage).

## Not implemented: numbers the game does not give

| Champion | Mechanic | What is missing |
|---|---|---|
| Annie | Tibbers' attacks (70 + 20% AP, 20 s) | Tibbers' attack rate is not in the tooltip. Measure in practice mode: count Tibbers' attacks over 20 s. |
| Caitlyn | Trapped-target bonus (40 + 30% AD) | how often a trap lands in a fight is a play pattern, not a number |
| Yuumi | Q on-hit for the attached ally | damage dealt by the ally, not Yuumi |
| Sona | Q aura attacks | damage dealt by allies |
| Ryze | passive bonus mana | tooltip garbled ("Gains 0% max Mana (10% AP)") |
| Hwei | Q fissure explosion 20/35/50/65 | Hwei runs on his own timeline model; needs care there |
| Samira, Sylas, Yunara, Kai'Sa, Mel, Heimerdinger, Kayn (Rhaast heal) | conditional / secondary / stack mechanics | listed in game_text_reconciliation_2026-12-07.md |
