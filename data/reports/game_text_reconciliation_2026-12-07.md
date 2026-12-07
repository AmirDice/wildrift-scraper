# The 57 tooltip discrepancies, reconciled (2026-12-07)

Each row was checked against our formula components (hits, ticks, the other
ratios on the ability) and against the game's own per-rank table for that
ability. "Text" is the coloured tooltip, which shows rank 1.

Two corrections to the first summary:
- **Smolder W** was not in the list because his 55% was read as cyan ("magic
  damage" colour, filed as mana), and the list kept only AD/AP ratios. It needs
  its own look; it is not cleared.
- **Malphite**: the "ours" column only showed ratios with the same number as
  the game's. We store both 45% armor AND 40% AP on Ground Slam.

## A. Mathematical matches: keep ours (10)

| Champion | Ability | Reconciliation |
|---|---|---|
| Ekko | Q | 30% out + 60% back = 90% AP, ours 90% |
| Morgana | W | 7% per 0.5 s tick x 10 = 70% AP, ours 70% |
| Teemo | P | 9% per second x 4 s = 36% AP DoT, ours 36% |
| Yuumi | R | 15% + 6 waves x 5% = 45% AP, ours 45% |
| Fiddlesticks | R | 10% every 0.25 s over the channel, ours 400% total |
| Mordekaiser | Q | isolated +45%: 70% x 1.45 = 101.5% AP, 120% x 1.45 = 174% bonus AD |
| Master Yi | P | 150% = the normal attack + a 50% extra strike, ours 50% |
| Lee Sin | Q | 90% bonus to 180% bonus by missing health; ours stores the 90% base |
| Akshan | R | 15% minimum to 45% maximum by charge; ours stores the minimum |
| Zed | Q | 77% = 70% of 110% on enemies after the first; ours models the first enemy |

## B. Not outgoing damage: review under buffs, shields, CC, self-damage (6)

| Champion | Ability | What it is |
|---|---|---|
| Hwei | W | shield scaling |
| Janna | E | attack damage granted to the shielded ally |
| Nami | E | slow strength scaling |
| Master Yi | E | passive AD while off cooldown |
| Riven | R | 25% AD buff |
| Olaf | E | self-inflicted true damage |

## C. Missing mechanics: need their own damage event, not a ratio bolted on (12)

| Champion | Ability | Mechanic |
|---|---|---|
| Annie | R | Tibbers' attacks (70 + 20% AP each, for 20 s) |
| Caitlyn | W | bonus damage to trapped targets (40 + 30% AD) |
| Samira | P | conditional magic damage (6 + 5.8% to 12 + 11.6% AD by missing health) |
| Yuumi | Q | on-hit damage granted to the attached ally (18 + 5% AP) |
| Sona | Q | aura-empowered attacks (8 + 20% AP) |
| Swain | R | recast damage (150 + 45% AP) |
| Sylas | P | damage to other nearby enemies (40% AD + 20% AP) |
| Yunara | W | lingering bead damage (8 + 12% bonus AD) |
| Kai'Sa | P | per-stack on-hit growth (+5% AP per Plasma stack) |
| Mel | P / E | Overwhelm stored damage; Solar Snare damage-per-second zone |
| Heimerdinger | R | Apex turret / upgraded rocket variants (45% to first enemy) |
| Kayn | R | Darkin form: 15% of target max health (form-specific) |

## D. Confirmed mismatches: text and table agree against ours (17)

| Champion | Ability | Game (evidence) | Ours |
|---|---|---|---|
| Rek'Sai | E | 80 + 80% bonus AD (text; table base 80/110/140/170) | no ratio |
| Rek'Sai | R | 150 + 100% bonus AD + 15% of target **max** health (text; table 15/17.5/20%) | missing-health, no AD ratio |
| Rek'Sai | Q burrowed | Prey Seeker 55: 25% bonus AD + 70% AP (text) | not modelled |
| Rek'Sai | W burrowed | Un-burrow eruption 35 + 80% AP (text; table 35/65/95/125) | not modelled |
| Kennen | W | passive 70/80/90/100% bonus AD by rank (table row "BonusAD Ratio") | flat 100% |
| Lucian | Q | 75 + 120% bonus AD (text) | 65% total AD |
| Yone | Q | 30 + 100% AD (text) | 175% AD |
| Corki | Q | 110% bonus AD + 100% AP (text) | 125% bonus AD + 100% AP |
| Tristana | E | active 80 + 120% bonus AD + 50% AP (text) | 100% bonus AD + 50% AP |
| Gwen | R | 2nd cast 30% AP, 3rd cast 50% AP, totals (text) | 24% and 40% |
| Varus | R | 150 + 80% AP (text) | 85% AP |
| Jinx | R | 12% bonus AD (minimum) to 120% bonus AD (maximum) (text) | 150% total AD |
| Mel | Q | 7 x (11 + 6%) = 77 + 42% AP total (text; table 7 explosions) | 49% AP |
| Mel | R | Overwhelm base 8% AP + 0.5% per stack (text) | 25% + 2.5% |
| Aurelion Sol | R | The Skies Descend 188 + 82% AP (text; table second base row 188/313/438) | 65% for both variants |
| Volibear | R | landing damage 300 + 100% AP + 210% bonus AD (text; table base 300/500/700) | no ratios |
| Malphite | E | 60 + 45% AP + 40% armor by colour (text) | 45% armor + 40% AP: **swapped, verify in game first** |

## E. Conditional, needs one more look (2)

| Champion | Ability | Note |
|---|---|---|
| Miss Fortune | P | 15 + 50% bonus AD, multiplied by 60% at 3 stacks; ours 40% on the third attack |
| Vladimir | Q | the 85% is Crimson Rush's bonus damage, not an AP ratio; ours 111% empowered may already include it |

Totals: 10 + 6 + 12 + 17 + 2 = 47 distinct rows (several of the 57 were the
same ratio read twice from two lines of one tooltip).
