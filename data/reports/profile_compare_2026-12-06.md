# CN app vs our data (2026-12-06)

138 champions. 1571 ability rank lines checked (MP/resource lines skipped: 549).

- match: 942
- in our tooltip text but not modelled: 207
- mismatch: 351
- nothing comparable in our formula: 71

Mismatches checked against our patch history (the CN app is not always current):
- ours is out of date (the notes replaced our value): 14
- the app is out of date (it shows a value the notes replaced): 104
- rounding only (each rank within 1): 65
- unexplained by the notes: 168
- base stats wrong at level 1: 28
- base stats right at level 1, wrong at level 15: 579
- base stats right at both ends, off in between (curve only): 293

## Cooldown, damage and ratio mismatches

The nearest of our values is a candidate pairing; check it reads as the same thing.

### Likely value changes (same rank count, within 20%): 183

| Champion | Ability | App line | App | Ours (nearest) | Our field | By the notes |
|---|---|---|---|---|---|---|
| Annie | Q Disintegrate | 基础伤害 | 80/125/170/215 | 80/130/180/230 | damage 'Disintegrate' base | **ours is pre-4.3c** |
| Draven | Q Spinning Axe | 额外攻击系数 | 90/100/110/120 | 80/90/100/110 | damage 'Spinning Axe' bonusAd ratio | **ours is pre-7.3a** |
| Irelia | Q Bladesurge | 基础伤害 | 15/45/75/105 | 10/40/70/100 | damage 'Bladesurge' base | **ours is pre-2.3b** |
| Lee Sin | Q Sonic Wave / Resonating Strike | 基础伤害 | 55/90/125/160 | 60/100/140/180 | damage 'Sonic Wave' base | **ours is pre-2.0a** |
| Orianna | W Command: Dissonance | 基础伤害 | 60/110/160/210 | 60/100/140/180 | damage 'Command: Dissonance' base | **ours is pre-5.3c** |
| Yasuo | R Last Breath | 基础伤害 | 250/400/550 | 200/350/500 | damage 'Last Breath' base | **ours is pre-3.4a** |
| Aatrox | Q The Darkin Blade | 基础伤害 | 15/45/75/105 | 10/40/70/100 | damage 'The Darkin Blade (First Cast)' base | not in the notes |
| Aatrox | Q The Darkin Blade | 攻击系数 | 70/75/80/85 | 75/80/85/90 | damage 'The Darkin Blade (First Cast)' ad ratio | not in the notes |
| Akali | E Shuriken Flip | cd | 15/13/11/9 | 15/15/15/15 | cooldowns | not in the notes |
| Akshan | R Comeuppance | 最低伤害 | 20/30/40 | 25/35/45 | damage 'Comeuppance' base | not in the notes |
| Ambessa | E Lacerate | 攻击系数 | 50/55/60/65 | 50/60/70/80 | damage 'Lacerate' bonusAd ratio | not in the notes |
| Amumu | E Tantrum | 基础伤害 | 110/140/170/200 | 90/120/150/180 | damage 'Tantrum' base | not in the notes |
| Amumu | W Despair | 基础伤害 | 20/25/30/35 | 25/30/35/40 | damage 'Despair Flat' base | not in the notes |
| Aurelion Sol | R Falling Star/ The Skies Descend | cd | 85/80/75 | 80/75/70 | cooldowns | not in the notes |
| Aurora | Q Twofold Hex | 基础伤害 | 35/65/95/125 | 40/70/100/130 | damage 'Twofold Hex First' base | not in the notes |
| Blitzcrank | Q Rocket Grab | 基础伤害 | 110/180/250/320 | 110/175/240/305 | damage 'Rocket Grab' base | not in the notes |
| Caitlyn | Q Piltover Peacemaker | 基础伤害 | 60/110/160/210 | 50/100/150/200 | damage 'Piltover Peacemaker' base | not in the notes |
| Caitlyn | Q Piltover Peacemaker | 攻击系数 | 125/140/155/170 | 125/145/165/185 | damage 'Piltover Peacemaker' ad ratio | not in the notes |
| Caitlyn | R Ace in the Hole | 基础伤害 | 200/375/550 | 250/450/650 | damage 'Ace in the Hole' base | not in the notes |
| Corki | E Gatling Gun | 基础伤害 | 80/140/200/260 | 100/160/220/280 | damage 'Gatling Gun' base | not in the notes |
| Corki | Q Phosphorus Bomb | 基础伤害 | 70/115/160/205 | 60/120/185/240 | damage 'Phosphorus Bomb' base | not in the notes |
| Diana | E Lunar Rush | 基础伤害 | 40/75/110/145 | 40/80/120/160 | damage 'Lunar Rush' base | not in the notes |
| Diana | W Pale Cascade | 基础伤害 | 25/40/55/70 | 20/35/50/65 | damage 'Pale Cascade' base | not in the notes |
| Ezreal | R Trueshot Barrage | 基础伤害 | 350/500/650 | 300/500/700 | damage 'Trueshot Barrage' base | not in the notes |
| Fiora | Q Lunge | 基础伤害 | 85/95/105/115 | 75/85/95/105 | damage 'Lunge' base | not in the notes |
| Gnar | Q Boomerang Throw / Boulder Toss | cd | 16/16/16/16 | 16/14/12/10 | cooldowns | not in the notes |
| Graves | Q End of the Line | 二段额外攻击系数 | 80/110/140/170 | 110/130/150/170 | damage 'Detonation' ad ratio by rank | not in the notes |
| Gwen | R Needlework | 基础伤害 | 30/45/60 | 35/50/65 | damage 'Needlework first cast' base | not in the notes |
| Heimerdinger | R UPGRADE!!! | cd | 80/70/60 | 75/66/56 | cooldowns | not in the notes |
| Kalista | E Rend | 攻击系数 | 35/39/43/47 | 36/43/50/57 | damage 'Rend Per Additional Spear' ad ratio | not in the notes |
| Kalista | Q Pierce | 基础伤害 | 60/125/190/255 | 30/110/190/270 | damage 'Pierce' base | not in the notes |
| Kayle | E Starfire Spellblade | 基础伤害 | 9/10/11/12 | 8/11/14/17 | damage 'Starfire Spellblade Passive' base | not in the notes |
| Kayle | Q Radiant Blast | 基础伤害 | 60/110/160/210 | 60/100/140/180 | damage 'Radiant Blast' base | not in the notes |
| Kayle | R Divine Judgment | 基础伤害 | 150/275/400 | 150/225/300 | damage 'Divine Judgment' base | not in the notes |
| Kayn | W Blade's Reach: Shadow Assassin | 基础伤害 | 90/150/210/270 | 105/165/225/285 | damage 'Blade's Reach' base | not in the notes |
| Kindred | E Mounting Dread | 基础伤害 | 80/105/130/155 | 90/115/140/165 | damage 'Mounting Dread (normal pounce)' base | not in the notes |
| Lee Sin | R Dragon's Rage | 基础伤害 | 100/250/400 | 100/300/500 | damage 'Dragon's Rage collision' base | not in the notes |
| Leona | W Eclipse | 基础伤害 | 60/95/130/165 | 80/115/150/185 | damage 'Eclipse' base | not in the notes |
| Lissandra | R Frozen Tomb | cd | 80/70/60 | 75/66/57 | cooldowns | not in the notes |
| Milio | W Cozy Campfire | cd | 24/22/20/18 | 22/20/19/17 | cooldowns | not in the notes |
| Miss Fortune | Q Double Up | 基础伤害 | 60/95/130/165 | 60/90/120/150 | damage 'Double Up - Primary' base | not in the notes |
| Nunu & Willump | Q Consume | cd | 10/10/10/10 | 10/9/8/7 | cooldowns | not in the notes |
| Nunu & Willump | R Absolute Zero | cd | 70/70/70 | 70/65/60 | cooldowns | not in the notes |
| Olaf | E Reckless Swing | 基础伤害 | 55/115/175/235 | 45/95/145/195 | damage 'Reckless Swing' base | not in the notes |
| Renekton | W Ruthless Predator | 基础伤害 | 20/50/80/110 | 20/60/100/140 | damage 'Ruthless Predator' base | not in the notes |
| Renekton | W Ruthless Predator | 强化伤害 | 30/75/120/165 | 30/90/150/210 | damage 'Ruthless Predator (Fury)' base | not in the notes |
| Rumble | R The Equalizer | 基础伤害 | 700/1050/1400 | 800/1200/1600 | damage 'The Equalizer' base | not in the notes |
| Ryze | W Rune Prison | 基础伤害 | 70/110/150/190 | 50/90/130/170 | damage 'Rune Prison' base | not in the notes |
| Senna | R Dawning Shadow | 基础伤害 | 250/375/500 | 250/400/550 | damage 'Dawning Shadow' base | not in the notes |
| Sylas | E Abscond / Abduct | 基础伤害 | 80/140/200/260 | 80/150/220/290 | damage 'Abduct' base | not in the notes |
| Sylas | W Kingslayer | 基础伤害 | 75/120/165/210 | 75/125/175/225 | damage 'Kingslayer' base | not in the notes |
| Taliyah | R Weaver's Wall | cd | 100/90/80 | 94/85/75 | cooldowns | not in the notes |
| Talon | Q Noxian Diplomacy | 基础伤害 | 113/150/188/225 | 98/135/173/210 | damage 'Noxian Diplomacy (close)' base | not in the notes |
| Talon | R Shadow Assault | 基础伤害 | 80/120/160 | 90/130/170 | damage 'Shadow Assault (recast)' base | not in the notes |
| Thresh | E Flay | 攻击系数 | 80/100/120/140 | 80/120/160/200 | damage 'Flay Passive' ad ratio | not in the notes |
| Thresh | E Flay | 基础伤害 | 65/105/145/185 | 75/115/155/195 | damage 'Flay Active' base | not in the notes |
| Thresh | Q Death Sentence | 基础伤害 | 80/130/180/230 | 100/160/220/280 | damage 'Death Sentence' base | not in the notes |
| Thresh | R The Box | 基础伤害 | 250/400/550 | 250/400/500 | damage 'The Box' base | not in the notes |
| Tryndamere | E Spinning Slash | 基础伤害 | 80/120/160/200 | 80/130/180/230 | damage 'Spinning Slash' base | not in the notes |
| Urgot | W Purge | 攻击系数 | 20/25/30/35 | 20/27.5/35/42.5 | damage 'Purge bolt' ad ratio by rank | not in the notes |
| Vayne | Q Tumble | 攻击系数 | 40/50/60/70 | 50/60/70/80 | damage 'Tumble' ad ratio | not in the notes |
| Vel'Koz | Q Plasma Fission | 基础伤害 | 80/130/180/230 | 80/135/190/245 | damage 'Plasma Fission' base | not in the notes |
| Vex | R Shadow Surge | cd | 80/80/80 | 80/70/60 | cooldowns | not in the notes |
| Vi | Q Vault Breaker | 基础伤害 | 55/90/125/160 | 60/95/130/165 | damage 'Vault Breaker' base | not in the notes |
| Viktor | E Death Ray | 首次基础伤害 | 90/130/170/210 | 70/115/160/205 | damage 'Death Ray Beam' base | not in the notes |
| Viktor | E Death Ray | 二段基础伤害 | 30/70/110/150 | 20/60/100/140 | damage 'Death Ray Explosion' base | not in the notes |
| Viktor | Q Siphon Power | 首次基础伤害 | 45/60/75/90 | 50/70/90/110 | damage 'Siphon Power Blast' base | not in the notes |
| Viktor | Q Siphon Power | 二段基础伤害 | 20/50/80/110 | 20/40/60/80 | damage 'Siphon Power Empowered Auto' base | not in the notes |
| Viktor | R Chaos Storm | 每秒伤害 | 50/80/110 | 50/90/130 | damage 'Chaos Storm DoT' base | not in the notes |
| Vladimir | E Tides of Blood | cd | 12/10/7/5 | 13/10/8/7 | cooldowns | not in the notes |
| Vladimir | E Tides of Blood | 基础伤害 | 20/40/60/80 | 30/50/70/90 | damage 'Tides of Blood (no charge)' base | not in the notes |
| Wukong | E Nimbus Strike | 基础伤害 | 80/120/160/200 | 70/110/150/190 | damage 'Nimbus Strike' base | not in the notes |
| Wukong | Q Golden Staff | cd | 8/7/7/6 | 11/9/8/6 | cooldowns | not in the notes |
| Xayah | E Bladecaller | 基础伤害 | 60/70/80/90 | 70/80/90/100 | damage 'Bladecaller' base | not in the notes |
| Xayah | R Featherstorm | 基础伤害 | 125/250/375 | 150/250/350 | damage 'Featherstorm' base | not in the notes |
| Yone | R Fate Sealed | 基础伤害 | 200/350/500 | 200/375/550 | damage 'Fate Sealed' base | not in the notes |
| Zed | E Shadow Slash | 基础伤害 | 70/100/130/160 | 65/95/125/155 | damage 'Shadow Slash' base | not in the notes |
| Zeri | R Lightning Crash | 基础伤害 | 150/200/250 | 150/225/300 | damage 'Lightning Crash Nova' base | not in the notes |
| Zyra | Q Deadly Spines | 基础伤害 | 70/125/180/235 | 60/115/170/225 | damage 'Deadly Spines' base | not in the notes |
| Zyra | R Stranglethorns | 基础伤害 | 170/250/330 | 150/225/300 | damage 'Stranglethorns' base | not in the notes |
| Amumu | Q Bandage Toss | 基础伤害 | 70/105/140/175 | 60/95/130/165 | damage 'Bandage Toss' base | app is pre-6.1b |
| Aurora | E The Weirding | 基础伤害 | 75/125/175/225 | 80/130/180/230 | damage 'The Weirding' base | app is pre-7.2b |
| Evelynn | Q Hate Spike | 基础伤害 | 40/45/50/55 | 40/47.5/55/62.5 | damage 'Hate Spike' base | app is pre-6.3e |
| Evelynn | Q Hate Spike | 小兵伤害 | 35/40/45/50 | 40/47.5/55/62.5 | damage 'Hate Spike' base | app is pre-6.3e |
| Evelynn | R Last Caress | 基础伤害 | 120/240/360 | 150/260/370 | damage 'Last Caress' base | app is pre-6.0b |
| Irelia | R Vanguard's Edge | 后续额外伤害 | 100/175/250 | 100/225/350 | damage 'Vanguard's Edge Wall' base | app is pre-6.1 |
| Jarvan IV | E Demacian Standard | 基础伤害 | 80/135/190/245 | 85/140/195/250 | damage 'Demacian Standard' base | app is pre-6.1b |
| Kennen | E Lightning Rush | 基础伤害 | 60/110/160/210 | 70/120/170/220 | damage 'Lightning Rush' base | app is pre-6.0 |
| Kennen | W Electrical Surge | 基础伤害 | 60/90/120/150 | 70/100/130/160 | damage 'Electrical Surge Active' base | app is pre-6.0 |
| Kha'Zix | Q Taste Their Fear | 基础伤害 | 65/100/135/170 | 75/110/145/180 | damage 'Taste Their Fear' base | app is pre-6.2c |
| Kha'Zix | W Void Spike | 基础伤害 | 80/120/160/200 | 70/110/150/190 | damage 'Void Spike' base | app is pre-6.2k |
| Kog'Maw | R Living Artillery | 基础伤害 | 100/140/180 | 80/120/160 | damage 'Acid Shot' base | app is pre-7.2c |
| Lucian | Q Piercing Light | 基础伤害 | 90/135/180/225 | 75/125/175/225 | damage 'Piercing Light' base | app is pre-6.3d |
| Lux | Q Light Binding | 基础伤害 | 70/130/190/250 | 60/120/180/240 | damage 'Light Binding' base | app is pre-6.0e |
| Malphite | E Ground Slam | 基础伤害 | 50/100/150/200 | 60/110/160/210 | damage 'Ground Slam' base | app is pre-6.3c |
| Master Yi | Q Alpha Strike | 基础伤害 | 30/70/110/150 | 20/60/100/140 | damage 'Alpha Strike' base | app is pre-7.0c |
| Mel | E Solar Snare | 基础伤害 | 60/120/180/240 | 55/110/165/220 | damage 'Solar Snare initial' base | app is pre-7.1 |
| Nasus | E Spirit Fire | 基础伤害 | 55/110/165/220 | 50/90/130/170 | damage 'Spirit Fire Initial' base | app is pre-7.3d |
| Nasus | Q Siphoning Strike | 基础伤害 | 30/55/80/105 | 20/50/80/110 | damage 'Siphoning Strike' base | app is pre-6.0e |
| Nautilus | E Riptide | 基础伤害 | 60/100/140/180 | 70/110/150/190 | damage 'Riptide' base | app is pre-6.1d |
| Nautilus | Q Dredge Line | 基础伤害 | 70/130/190/250 | 90/150/210/270 | damage 'Dredge Line' base | app is pre-6.1d |
| Nocturne | Q Duskbringer | 基础伤害 | 70/125/180/235 | 60/115/170/225 | damage 'Duskbringer' base | app is pre-7.3b |
| Nunu & Willump | E Snowball Barrage | 基础伤害 | 10/14/18/22 | 8/12/16/20 | damage 'Snowball (per hit)' base | app is pre-7.1h |
| Olaf | Q Undertow | 基础伤害 | 50/110/170/230 | 50/115/180/245 | damage 'Undertow' base | app is pre-6.1b |
| Pantheon | Q Comet Spear | 基础伤害 | 70/110/150/190 | 80/120/160/200 | damage 'Comet Spear' base | app is pre-6.1d |
| Pantheon | Q Comet Spear | 强化伤害 | 110/200/290/380 | 120/210/300/390 | damage 'Comet Spear (execute on <25% HP)' base | app is pre-6.1d |
| Rakan | Q Gleaming Quill | 基础伤害 | 80/140/200/260 | 90/150/210/270 | damage 'Gleaming Quill' base | app is pre-6.2 |
| Rammus | W Defensive Ball Curl | 基础伤害 | 10/12/14/16 | 12/14/16/18 | damage 'Spiked Shell (on hit)' base | app is pre-6.2 |
| Riven | Q Broken Wings | 基础伤害 | 20/45/70/95 | 30/55/80/105 | damage 'Broken Wings' base | app is pre-6.0b |
| Shen | R Stand United | cd | 110/100/90 | 120/110/100 | cooldowns | app is pre-7.3f |
| Shyvana | W Burnout | 基础伤害 | 40/55/70/85 | 35/50/65/80 | damage 'Burnout' base | app is pre-6.3d |
| Smolder | E Flap, Flap, Flap | cd | 18/16/14/12 | 22/19/16/13 | cooldowns | app is pre-7.3g |
| Sona | Q Hymn of Valor | 基础伤害 | 50/90/130/170 | 40/80/120/160 | damage 'Hymn of Valor' base | app is pre-6.1b |
| Syndra | Q Dark Sphere | 基础伤害 | 70/115/160/205 | 80/130/180/230 | damage 'Dark Sphere' base | app is pre-7.2d |
| Tristana | E Explosive Charge | 被动伤害 | 55/85/115/145 | 80/100/120/140 | damage 'Explosive Charge (Active)' base | app is pre-7.1d |
| Twitch | E Contaminate | 基础伤害 | 25/35/45/55 | 30/40/50/60 | damage 'Contaminate Base' base | app is pre-7.3 |
| Twitch | E Contaminate | 额外伤害 | 15/20/25/30 | 20/25/30/35 | damage 'Contaminate Per Stack' base | app is pre-6.0e |
| Urgot | Q Corrosive Charge | 基础伤害 | 25/85/145/205 | 40/95/150/205 | damage 'Corrosive Charge' base | app is pre-6.3c |
| Vi | Q Vault Breaker | 最大伤害 | 110/180/250/320 | 120/190/260/330 | damage 'Vault Breaker (charged)' base | app is pre-6.1b |
| Warwick | R Infinite Duress | 基础伤害 | 125/300/475 | 100/275/450 | damage 'Infinite Duress total magic damage' base | app is pre-7.2c |
| Xin Zhao | E Audacious Charge | 基础伤害 | 50/85/120/155 | 55/90/122/160 | damage 'Audacious Charge' base | app is pre-6.1b |
| Yasuo | E Sweeping Blade | 基础伤害 | 70/80/90/100 | 70/90/110/130 | damage 'Sweeping Blade' base | app is pre-7.3f |
| Yuumi | Q Prowling Projectile | 最大基础伤害 | 70/120/170/220/270 | 60/100/140/180/220 | damage 'Prowling Projectile' base | app is pre-6.3d |
| Zilean | Q Time Bomb | 基础伤害 | 70/140/210/280 | 60/125/190/255 | damage 'Time Bomb' base | app is pre-7.2b |
| Alistar | E Trample | cd | 11/11/10/10 | 12/11/11/10 | cooldowns | rounding |
| Alistar | Q Pulverize | cd | 13/12/10/9 | 14/12/10/9 | cooldowns | rounding |
| Alistar | W Headbutt | cd | 13/12/10/9 | 14/12/11/9 | cooldowns | rounding |
| Ambessa | E Lacerate | cd | 12/11/10/9 | 11/10/9/8 | cooldowns | rounding |
| Amumu | W Despair | 百分比伤害 | 1.4/1.6/1.8/2 | 1.2/1.5/1.8/2.1 | damage 'Despair %MaxHP' base | rounding |
| Aurelion Sol | E Singularity | cd | 12/12/12/12 | 11/11/11/11 | cooldowns | rounding |
| Aurelion Sol | W Astral Flight | cd | 18/17/16/15 | 17/16/15/14 | cooldowns | rounding |
| Brand | W Pillar of Flame | cd | 9/9/8/8 | 10/9/9/8 | cooldowns | rounding |
| Diana | W Pale Cascade | cd | 13/11/10/8 | 13/12/10/9 | cooldowns | rounding |
| Ekko | E Phase Dive | cd | 9/8/7/6 | 9/8/8/7 | cooldowns | rounding |
| Ezreal | E Arcane Shift | cd | 24/20/17/13 | 24/21/17/14 | cooldowns | rounding |
| Ezreal | Q Mystic Shot | cd | 5/5/4/4 | 5.5/5/4.5/4 | cooldowns | rounding |
| Hecarim | Q Rampage | cd | 4/4/3/3 | 5/4/4/3 | cooldowns | rounding |
| Heimerdinger | W Hextech Micro-Rockets | cd | 10/9/8/7 | 9/8/7/6 | cooldowns | rounding |
| Hwei | Q Subject: Disaster | cd | 9/8/7/6 | 9.5/8.5/7.5/6.5 | cooldowns | rounding |
| Hwei | W Subject: Serenity | cd | 17/16/16/15 | 17/16.5/16/15.5 | cooldowns | rounding |
| Irelia | Q Bladesurge | cd | 9/8/7/6 | 8/7/6/5 | cooldowns | rounding |
| Jarvan IV | E Demacian Standard | cd | 11/10/10/9 | 11/11/10/9 | cooldowns | rounding |
| Jax | Q Leap Strike | cd | 7/7/6/6 | 8/7/7/6 | cooldowns | rounding |
| Jhin | Q Dancing Grenade | cd | 6/6/5/5 | 7/6/6/5 | cooldowns | rounding |
| Kassadin | R Riftwalk | cd | 5/3/2 | 5/4/2 | cooldowns | rounding |
| Kennen | E Lightning Rush | cd | 7/7/6/6 | 8/7/6/6 | cooldowns | rounding |
| Lillia | Q Blooming Blows | cd | 5/5/4/4 | 6/5/5/4 | cooldowns | rounding |
| Lissandra | E Glacial Path | cd | 20/17/14/11 | 19/16/13/10 | cooldowns | rounding |
| Lissandra | W Ring of Frost | cd | 11/10/9/8 | 10/9/8/7 | cooldowns | rounding |
| Lucian | E Relentless Pursuit | cd | 20/18/15/13 | 21/18/16/13 | cooldowns | rounding |
| Lux | E Lucent Singularity | cd | 9/9/8/8 | 10/9/9/8 | cooldowns | rounding |
| Mel | E Solar Snare | cd | 11/11/10/10 | 12/11/11/10 | cooldowns | rounding |
| Miss Fortune | E Make it Rain | cd | 14/13/11/10 | 15/13/11/10 | cooldowns | rounding |
| Nautilus | E Riptide | cd | 6/6/5/5 | 7/6/6/5 | cooldowns | rounding |
| Ornn | Q Volcanic Rupture | cd | 9/8/8/7 | 9/9/8/8 | cooldowns | rounding |
| Ornn | W Bellows Breath | cd | 11/11/10/10 | 12/11/11/10 | cooldowns | rounding |
| Pantheon | Q Comet Spear | cd | 8/8/7/7 | 9/8/8/7 | cooldowns | rounding |
| Pyke | E Phantom Undertow | cd | 11/10/10/9 | 11/11/10/10 | cooldowns | rounding |
| Pyke | W Ghostwater Dive | cd | 10/10/9/9 | 11/10/10/9 | cooldowns | rounding |
| Rammus | E Frenzying Taunt | cd | 13/13/12/12 | 14/13/13/12 | cooldowns | rounding |
| Rek'Sai | Q Queen's Wrath / Prey Seeker | cd | 4/3/3/2 | 3/3/3/3 | cooldowns | rounding |
| Rengar | Q Savagery | cd | 5/5/4/4 | 6/5/4/4 | cooldowns | rounding |
| Riven | W Ki Burst | cd | 8/8/7/7 | 9/8/8/7 | cooldowns | rounding |
| Ryze | E Spell Flux | cd | 3/3/2/2 | 3/3/3/2 | cooldowns | rounding |
| Samira | Q Flair | cd | 6/5/3/2 | 7/5/4/2 | cooldowns | rounding |
| Sett | E Facebreaker | cd | 13/11/10/8 | 13/12/10/9 | cooldowns | rounding |
| Sett | Q Knuckle Down | cd | 9/8/6/5 | 10/8/7/5 | cooldowns | rounding |
| Sett | W Haymaker | cd | 16/14/13/11 | 16/15/13/12 | cooldowns | rounding |
| Shyvana | Q Twin Bite | cd | 7/6/6/5 | 7/6.5/6/5.5 | cooldowns | rounding |
| Sivir | Q Boomerang Blade | cd | 9/9/8/8 | 10/9/9/8 | cooldowns | rounding |
| Skarner | Q Shattered Earth | cd | 6/5/4/3 | 7/5/4/3 | cooldowns | rounding |
| Smolder | W Achooo! | cd | 12/11/10/9 | 13/12/11/10 | cooldowns | rounding |
| Syndra | Q Dark Sphere | cd | 7/6/6/5 | 7/7/6/5 | cooldowns | rounding |
| Taliyah | E Unraveled Earth | cd | 13/13/13/13 | 12/12/12/12 | cooldowns | rounding |
| Taliyah | W Seismic Shove | cd | 14/12/10/8 | 13/11/9/7 | cooldowns | rounding |
| Twisted Fate | W Pick A Card | cd | 7/6/6/5 | 7/7/6/5 | cooldowns | rounding |
| Urgot | E Disdain | cd | 14/13/12/11 | 15/14/13/12 | cooldowns | rounding |
| Urgot | Q Corrosive Charge | cd | 9/9/8/8 | 10/9/9/8 | cooldowns | rounding |
| Veigar | Q Baleful Strike | cd | 5/5/4/4 | 6/5/5/4 | cooldowns | rounding |
| Viego | Q Blade of the Ruined King | cd | 4/4/3/3 | 5/4/4/3 | cooldowns | rounding |
| Vladimir | Q Transfusion | cd | 9/7/6/4 | 9/8/6/5 | cooldowns | rounding |
| Wukong | Q Golden Staff | 冷却时间 | 12/10/8/6 | 11/9/8/6 | cooldowns | rounding |
| Zilean | W Twisted Timeflow | cd | 14/13/12/11 | 14/12/11/10 | cooldowns | rounding |

### Needs a look (single values, different rank counts, or far apart: may be a wrong pairing): 92

| Champion | Ability | App line | App | Ours (nearest) | Our field | By the notes |
|---|---|---|---|---|---|---|
| Kai'Sa | R Killer Instinct | 攻击系数 | 100/150/200 | 100 | defensiv shield ap ratio | **ours is pre-4.0** |
| Kayn | E Shadow Step: Shadow Assassin | cd | 0/0/0/0 | 6/6/6/6 | cooldowns | **ours is pre-7.2** |
| Kayn | E Shadow Step: Shadow Assassin | 冷却时间 | 18/16/14/12 | 6/6/6/6 | cooldowns | **ours is pre-7.2** |
| Lucian | R The Culling | 法强系数 | 10/10/10 | 15 | damage 'The Culling' ap ratio | **ours is pre-2.5a** |
| Swain | R Demonic Ascension | 基础伤害 | 15/35/55 | 15/25/35 | damage 'Demonic Ascension' base | **ours is pre-6.0c** |
| Viego | Q Blade of the Ruined King | 额外伤害 | 10/15/20/25 | 25/45/65/85 | damage 'Active' base | **ours is pre-6.3d** |
| Yuumi | W You and Me! | cd | 0 | 10/10/10/10 | cooldowns | **ours is pre-7.2d** |
| Zeri | Q Electrocute! | 攻击系数 | 55/70/85/100 | 80 | damage 'Electrocute!' bonusAd ratio | **ours is pre-7.3** |
| Akali | R Perfect Execution | 二段基础伤害 | 70/140/210 | 80/200/320 | damage 'Perfect Execution - Dash' base | not in the notes |
| Akshan | R Comeuppance | 最大伤害 | 80/120/160 | 25/35/45 | damage 'Comeuppance' base | not in the notes |
| Amumu | Q Bandage Toss | cd | 3/3/3/3 | 13/12/12/11 | cooldowns | not in the notes |
| Ashe | W Volley | 基础伤害 | 20/40/60/80 | 70 | damage 'Volley Arrow (Rank1)' base | not in the notes |
| Cho'Gath | R Feast | 基础伤害 | 300/475/650 | 300 | damage 'Feast' base | not in the notes |
| Darius | W Crippling Strike | cd | 5 | 6/6/6/6 | cooldowns | not in the notes |
| Diana | R Moonfall | 基础伤害 | 300/400/500 | 200/320/440 | damage 'Moonfall Glow (Full Charge)' base | not in the notes |
| Ekko | Q Timewinder | 二段基础伤害 | 70/105/140/175 | 160/215/270/325 | damage 'Timewinder' base | not in the notes |
| Ezreal | Q Mystic Shot | 基础伤害 | 50/85/120/155 | 25/55/85/115 | damage 'Mystic Shot' base | not in the notes |
| Fiddlesticks | R Crowstorm | 基础伤害 | 25/42.5/60 | 600/1000/1400 | damage 'Crowstorm' base | not in the notes |
| Garen | E Judgment | 基础伤害 | 12 | 10/13/16/19 | damage 'Judgment Spin' base | not in the notes |
| Garen | E Judgment | 攻击系数 | 35 | 30/36/42/48 | damage 'Judgment Spin' ad ratio | not in the notes |
| Heimerdinger | E CH-2 Electron Storm Grenade | cd | 11 | 10/10/10/10 | cooldowns | not in the notes |
| Hwei | Q Subject: Disaster | 攒聚雷丨基础额外伤害 | 160/275/420/595 | 80/110/140/170 | damage 'Severing Bolt' base | not in the notes |
| K'Sante | Q Ntofo Strikes | cd | 0/0/0/0 | 3/3/3/3 | cooldowns | not in the notes |
| Kalista | E Rend | 二段基础伤害 | 8/12/16/20 | 12/22/32/42 | damage 'Rend Per Additional Spear' base | not in the notes |
| Kayn | Q Reaping Slash: Shadow Assassin | cd | 6/6/5/5 | 5/4/4/3 | cooldowns | not in the notes |
| Kayn | Q Reaping Slash: Shadow Assassin | 对野怪最大伤害 | 235/310/385/460 | 70/100/130/160 | damage 'Reaping Slash main' base | not in the notes |
| Kayn | R Umbral Trespass: Shadow Assassin | cd | 80/70/60 | 59/52/44 | cooldowns | not in the notes |
| Kayn | W Blade's Reach: Shadow Assassin | cd | 12/11/10/9 | 9/8/7/6 | cooldowns | not in the notes |
| Kindred | Q Dance of Arrows | 冷却时间 | 3.5/3/2.5/2 | 9/9/9/9 | cooldowns | not in the notes |
| Lee Sin | E Tempest / Cripple | 基础伤害 | 90 | 35/70/105/140 | damage 'Tempest' base | not in the notes |
| Lucian | Q Piercing Light | 攻击系数 | 65/85/105/125 | 120 | damage 'Piercing Light' bonusAd ratio | not in the notes |
| Lucian | R The Culling | 基础伤害 | 20/40/60 | 20/25/30 | damage 'The Culling' base | not in the notes |
| Master Yi | E Wuju Style | 真实伤害 | 40/45/50/55 | 30/35/40/45 | damage 'Wuju Style Active' base | not in the notes |
| Mel | Q Radiant Volley | 每次伤害 | 13/16/19/22 | 91/128/171/220 | damage 'Radiant Volley total' base | not in the notes |
| Mel | R Golden Eclipse | 夺命残影固定伤害 | 60/70/80 | 100/150/200 | damage 'Golden Eclipse base' base | not in the notes |
| Mel | R Golden Eclipse | 夺命残影每层伤害 | 3/4/5 | 4/7/10 | damage 'Golden Eclipse per stack' base | not in the notes |
| Miss Fortune | E Make it Rain | 法强系数 | 10/11/12/13 | 10 | damage 'Make it Rain' ap ratio | not in the notes |
| Miss Fortune | Q Double Up | 攻击系数 | 120/125/130/135 | 110 | damage 'Double Up - Primary' bonusAd ratio | not in the notes |
| Morgana | R Soul Shackles | 首次基础伤害 | 14/16/18 | 150/225/300 | damage 'Soul Shackles Initial' base | not in the notes |
| Morgana | R Soul Shackles | 二段基础伤害 | 14/16/18 | 150/225/300 | damage 'Soul Shackles Initial' base | not in the notes |
| Nautilus | W Titan's Wrath | 最大生命值系数 | 13 | 11 | defensiv shield ownMaxHp ratio | not in the notes |
| Nunu & Willump | R Absolute Zero | 最低伤害 | 180/240/300 | 180 | damage 'Absolute Zero (instant)' base | not in the notes |
| Nunu & Willump | R Absolute Zero | 最大基础伤害 | 915/1245/1575 | 915 | damage 'Absolute Zero (full channel)' base | not in the notes |
| Rammus | R Soaring Slam | 每秒伤害 | 30/45/60 | 120 | damage 'Aftershocks (total)' base | not in the notes |
| Rek'Sai | R Void Rush | 百分比生命值伤害 | 15/17.5/20 | 150/250/350 | damage 'Void Rush' base | not in the notes |
| Ryze | Q Overload | 额外伤害 | 25/25/25/25 | 70/95/120/145 | damage 'Overload' base | not in the notes |
| Shen | Q Twilight Assault | 对野怪最大伤害 | 225/225/225/225 | 12/12/12/12 | damage 'Twilight Assault (normal)' base | not in the notes |
| Sivir | Q Boomerang Blade | 基础伤害 | 10/30/50/70 | 70/100/130/160 | damage 'Boomerang Blade' base | not in the notes |
| Sivir | R On The Hunt | cd | 80/70/60 | 20/25/30 | cooldowns | not in the notes |
| Sivir | W Ricochet | 攻击系数 | 17 | 37.5/40/42.5/45 | damage 'Ricochet Bounce' ad ratio | not in the notes |
| Teemo | Q Blinding Dart | 基础伤害 | 70/120/170/220 | 50/95/140/185 | damage 'Blinding Dart' base | not in the notes |
| Tristana | E Explosive Charge | 额外攻击系数 | 65/100/135/170 | 100 | damage 'Explosive Charge (Active)' bonusAd ratio | not in the notes |
| Tristana | R Buster Shot | 基础伤害 | 350/450/550 | 300/350/400 | damage 'Buster Shot' base | not in the notes |
| Tristana | W Rocket Jump | 基础伤害 | 85/155/225/295 | 80/120/160/200 | damage 'Rocket Jump' base | not in the notes |
| Varus | Q Piercing Arrow | 基础伤害 | 20/70/120/170 | 80/140/200/260 | damage 'Piercing Arrow (min)' base | not in the notes |
| Varus | Q Piercing Arrow | 最大基础伤害 | 30/105/180/255 | 80/140/200/260 | damage 'Piercing Arrow (min)' base | not in the notes |
| Varus | W Blighted Quiver | 基础伤害 | 12 | 15/35/35/45 | damage 'Blighted Quiver on-hit' base | not in the notes |
| Varus | W Blighted Quiver | 百分比伤害 | 5 | 15/35/35/45 | damage 'Blighted Quiver on-hit' base | not in the notes |
| Vex | Q Mistral Bolt | 基础伤害 | 50 | 60/120/180/240 | damage 'Mistral Bolt' base | not in the notes |
| Viktor | R Chaos Storm | 基础伤害 | 100/175/250 | 150/225/330 | damage 'Chaos Storm Initial' base | not in the notes |
| Yone | Q Mortal Steel | 暴击伤害率 | 165 | 30/50/70/90 | damage 'Mortal Steel' base | not in the notes |
| Yone | W Spirit Cleave | 基础伤害 | 25 | 20/35/50/65 | damage 'Spirit Cleave' base | not in the notes |
| Yone | W Spirit Cleave | 最大生命值系数 | 12 | 9/10/11/12 | damage 'Spirit Cleave' targetMaxHp ratio | not in the notes |
| Zeri | Q Electrocute! | 基础伤害 | 35/60/85/110 | 70/100/130/160 | damage 'Electrocute!' base | not in the notes |
| Zeri | W Ultrashock Laser | 基础伤害 | 30/70/110/150 | 60/100/140/180 | damage 'Ultrashock Laser' base | not in the notes |
| Zilean | Q Time Bomb | cd | 0/0/0/0 | 13/12/11/10 | cooldowns | not in the notes |
| Akshan | Q Avengerang | 基础伤害 | 5/35/65/95 | 60/110/160/210 | damage 'Avengerang' base | app is pre-2.6a |
| Akshan | Q Avengerang | 小兵伤害 | 55/70/85/100 | 60/110/160/210 | damage 'Avengerang' base | app is pre-7.3 |
| Fiddlesticks | W Bountiful Harvest | 基础伤害 | 50/80/110/140 | 120/180/240/300 | damage 'Bountiful Harvest channel' base | app is pre-6.1d |
| Fiddlesticks | W Bountiful Harvest | 后续额外伤害 | 10/11.5/13/14.5 | 120/180/240/300 | damage 'Bountiful Harvest channel' base | app is pre-7.0d |
| Hecarim | W Spirit of Dread | 基础伤害 | 15/20/25/30 | 96/144/192/240 | damage 'Spirit of Dread aura' base | app is pre-7.0d |
| Jax | R Grandmaster-at-Arms | 基础伤害 | 150 | 75/130/185 | damage 'Grandmaster-at-Arms Passive' base | app is pre-7.1b |
| Jayce | W Lightning Field / Hyper Charge | 基础伤害 | 100 | 160/230/300/370/440 | damage 'Lightning Field' base | app is pre-6.2c |
| Malphite | W Thunderclap | 基础伤害 | 10/20/30/40 | 20/30/40/50 | damage 'Thunderclap cone attacks' base | app is pre-7.2e |
| Malphite | W Thunderclap | 强化伤害 | 40/60/80/100 | 30/45/60/75 | damage 'Thunderclap empowered first attack' base | app is pre-7.3d |
| Maokai | Q Bramble Smash | 额外伤害 | 120/120/120/120 | 60/115/170/225 | damage 'Magic Damage' base | app is pre-6.0 |
| Master Yi | Q Alpha Strike | 额外伤害 | 95/125/155/185 | 20/60/100/140 | damage 'Alpha Strike' base | app is pre-7.0c |
| Miss Fortune | Q Double Up | 暴击伤害率 | 120/120/120/120 | 60/90/120/150 | damage 'Double Up - Primary' base | app is pre-7.3 |
| Samira | R Inferno Trigger | 基础伤害 | 5 | 20/40/60 | damage 'Inferno Trigger' base | app is pre-7.3a |
| Senna | Q Piercing Darkness | 基础伤害 | 50/90/130/170 | 30/60/90/120 | damage 'Piercing Darkness' base | app is pre-7.3 |
| Shen | Q Twilight Assault | 最大生命值系数 | 2.5/3/3.5/4 | 3 | damage 'Twilight Assault (normal)' targetMaxHp ratio | app is pre-7.1f |
| Shen | Q Twilight Assault | 强化生命值系数 | 5/5.5/6/6.5 | 5.5 | damage 'Twilight Assault (empowered)' targetMaxHp ratio | app is pre-7.1f |
| Sivir | Q Boomerang Blade | 攻击系数 | 70/75/80/85 | 70 | damage 'Boomerang Blade' bonusAd ratio | app is pre-7.1d |
| Taliyah | E Unraveled Earth | 爆炸伤害 | 30/45/60/75 | 20/35/50/65 | damage 'Unraveled Earth Detonation' base | app is pre-7.1f |
| Tristana | E Explosive Charge | 主动伤害 | 50/75/100/125 | 80/100/120/140 | damage 'Explosive Charge (Active)' base | app is pre-7.3a |
| Yasuo | Q Steel Tempest | 基础伤害 | 25 | 20/50/80/110 | damage 'Steel Tempest' base | app is pre-7.1 |
| Akali | Q Five Point Strike | cd | 1/1/1/1 | 2/2/2/2 | cooldowns | rounding |
| Caitlyn | W Yordle Snap Trap | cd | 0/0/0/0 | 1/1/1/1 | cooldowns | rounding |
| Milio | E Warm Hugs | cd | 0/0/0/0 | 1/1/1/1 | cooldowns | rounding |
| Rumble | E Electro-Harpoon | cd | 0/0/0/0 | 1/1/1/1 | cooldowns | rounding |
| Urgot | W Purge | cd | 12/8/4/0 | 12/8/4/1 | cooldowns | rounding |
| Yasuo | E Sweeping Blade | cd | 0/0/0/0 | 1/1/1/1 | cooldowns | rounding |

## Base stats that are wrong at level 1 or 15

Our model is base + perLevel x (level - 1). Rows where the curve alone differs (right at both ends) are counted, not listed: 293.

| Champion | Stat | Wrong at | Ours (base + per level) | App L1 / L15 | Ours L1 / L15 |
|---|---|---|---|---|---|
| Aatrox | ad | level 15 | 62 + 5 | 62 / 139 | 62 / 132 |
| Ahri | ad | level 15 | 52 + 3 | 52 / 102 | 52 / 94 |
| Ahri | mana | level 15 | 435 + 37 | 435 / 1121 | 435 / 953 |
| Ahri | armor | level 15 | 34 + 4 | 34 / 97 | 34 / 90 |
| Ahri | mr | level 15 | 36 + 1 | 36 / 52 | 36 / 50 |
| Ahri | hpRegen | level 15 | 8 + 1 | 7 / 16 | 8 / 22 |
| Akali | ad | level 15 | 64 + 4 | 64 / 127 | 64 / 120 |
| Akali | mana | level 1 | 200 + 0 | 0 / 0 | 200 / 200 |
| Akali | armor | level 15 | 37 + 6 | 37 / 114 | 37 / 121 |
| Akali | hpRegen | level 15 | 10 + 1 | 10 / 21 | 10 / 24 |
| Akali | manaRegen | level 1 | 50 + 0 | 0 / 0 | 50 / 50 |
| Akshan | mana | level 15 | 390 + 37 | 390 / 1076 | 390 / 908 |
| Akshan | moveSpeed | level 1 | 340 + 0 | 350 / 350 | 340 / 340 |
| Akshan | mr | level 15 | 34 + 1 | 34 / 53 | 34 / 48 |
| Akshan | hpRegen | level 15 | 9 + 1 | 9 / 18 | 9 / 23 |
| Akshan | manaRegen | level 15 | 15 + 1 | 15 / 27 | 15 / 29 |
| Alistar | ad | level 15 | 58 + 3 | 58 / 108 | 58 / 100 |
| Alistar | mana | level 15 | 345 + 31 | 345 / 919 | 345 / 779 |
| Alistar | armor | level 15 | 52 + 4 | 52 / 117 | 52 / 108 |
| Alistar | hpRegen | level 15 | 9 + 1 | 9 / 20 | 9 / 23 |
| Alistar | manaRegen | level 15 | 12 + 1 | 12 / 21 | 12 / 26 |
| Ambessa | ad | level 15 | 58 + 4 | 58 / 121 | 58 / 114 |
| Ambessa | mana | level 1 | 200 + 0 | 0 / 0 | 200 / 200 |
| Ambessa | armor | level 15 | 43 + 4 | 43 / 106 | 43 / 99 |
| Ambessa | hpRegen | level 15 | 8 + 1 | 8 / 19 | 8 / 22 |
| Ambessa | manaRegen | level 1 | 50 + 0 | 0 / 0 | 50 / 50 |
| Amumu | ad | level 15 | 52 + 3 | 52 / 102 | 52 / 94 |
| Amumu | mana | level 15 | 390 + 49 | 390 / 1300 | 390 / 1076 |
| Amumu | armor | level 15 | 40 + 4 | 40 / 105 | 40 / 96 |
| Amumu | hpRegen | level 1 | 99 + 1 | 9 / 20 | 99 / 113 |
| Amumu | manaRegen | level 15 | 15 + 1 | 15 / 24 | 15 / 29 |
| Annie | ad | level 15 | 52 + 2 | 52 / 89 | 52 / 80 |
| Annie | mana | level 15 | 435 + 43 | 435 / 1233 | 435 / 1037 |
| Annie | armor | level 15 | 34 + 4 | 34 / 97 | 34 / 90 |
| Annie | mr | level 15 | 36 + 1 | 36 / 52 | 36 / 50 |
| Annie | hpRegen | level 15 | 8 + 0 | 7 / 14 | 8 / 8 |
| Ashe | mana | level 15 | 345 + 30 | 345 / 807 | 345 / 765 |
| Ashe | armor | level 15 | 35 + 4 | 35 / 98 | 35 / 91 |
| Ashe | mr | level 15 | 30 + 1 | 30 / 49 | 30 / 44 |
| Ashe | hpRegen | level 15 | 6 + 1 | 6 / 13 | 6 / 20 |
| Ashe | manaRegen | level 15 | 9 + 1 | 9 / 18 | 9 / 23 |
| Aurelion Sol | ad | level 15 | 52 + 2 | 52 / 89 | 52 / 80 |
| Aurelion Sol | mana | level 15 | 435 + 43 | 435 / 1233 | 435 / 1037 |
| Aurelion Sol | armor | level 15 | 34 + 4 | 34 / 97 | 34 / 90 |
| Aurelion Sol | mr | level 15 | 36 + 1 | 36 / 52 | 36 / 50 |
| Aurelion Sol | hpRegen | level 15 | 8 + 1 | 7 / 16 | 8 / 22 |
| Aurora | ad | level 15 | 54 + 3 | 54 / 103 | 54 / 96 |
| Aurora | mana | level 15 | 420 + 37 | 420 / 1120 | 420 / 938 |
| Aurora | armor | level 15 | 34 + 4 | 34 / 97 | 34 / 90 |
| Aurora | hpRegen | level 15 | 8 + 1 | 8 / 19 | 8 / 22 |
| Aurora | manaRegen | level 15 | 14 + 1 | 14 / 25 | 14 / 28 |
| Blitzcrank | mana | level 15 | 300 + 31 | 300 / 874 | 300 / 734 |
| Blitzcrank | armor | level 15 | 45 + 4 | 45 / 116 | 45 / 101 |
| Blitzcrank | hpRegen | level 15 | 9 + 1 | 9 / 20 | 9 / 23 |
| Brand | ad | level 15 | 58 + 3 | 58 / 108 | 58 / 100 |
| Brand | mana | level 15 | 435 + 37 | 435 / 1121 | 435 / 953 |
| Brand | armor | level 15 | 34 + 4 | 34 / 97 | 34 / 90 |
| Brand | mr | level 15 | 36 + 1 | 36 / 52 | 36 / 50 |
| Brand | hpRegen | level 15 | 8 + 0 | 7 / 14 | 8 / 8 |
| Brand | manaRegen | level 15 | 12 + 1 | 12 / 24 | 12 / 26 |
| Braum | ad | level 15 | 58 + 3 | 58 / 108 | 58 / 100 |
| Braum | mana | level 15 | 380 + 37 | 380 / 1066 | 380 / 898 |
| Braum | armor | level 15 | 46 + 4 | 46 / 117 | 46 / 102 |
| Caitlyn | ad | level 15 | 60 + 4.2 | 60 / 118 | 60 / 118.8 |
| Caitlyn | mana | level 15 | 345 + 31 | 345 / 919 | 345 / 779 |
| Caitlyn | armor | level 15 | 35 + 4 | 35 / 98 | 35 / 91 |
| Caitlyn | mr | level 15 | 30 + 1 | 30 / 49 | 30 / 44 |
| Caitlyn | hpRegen | level 15 | 6 + 1 | 6 / 13 | 6 / 20 |
| Caitlyn | manaRegen | level 15 | 12 + 1 | 12 / 21 | 12 / 26 |
| Camille | ad | level 15 | 62 + 4 | 62 / 125 | 62 / 118 |
| Camille | mana | level 15 | 390 + 25 | 390 / 852 | 390 / 740 |
| Camille | armor | level 15 | 46 + 4 | 46 / 111 | 46 / 102 |
| Camille | hpRegen | level 15 | 11 + 1 | 10 / 19 | 11 / 25 |
| Camille | manaRegen | level 15 | 15 + 1 | 15 / 27 | 15 / 29 |
| Corki | mr | level 15 | 30 + 1 | 30 / 49 | 30 / 44 |
| Corki | hpRegen | level 15 | 6 + 1 | 6 / 13 | 6 / 20 |
| Corki | manaRegen | level 15 | 9 + 1 | 9 / 18 | 9 / 23 |
| Darius | ad | level 15 | 70 + 5 | 70 / 147 | 70 / 140 |
| Darius | mana | level 15 | 345 + 31 | 345 / 919 | 345 / 779 |
| Darius | armor | level 15 | 45 + 4 | 45 / 116 | 45 / 101 |
| Darius | hpRegen | level 15 | 8 + 1 | 7 / 18 | 8 / 22 |
| Darius | manaRegen | level 15 | 9 + 1 | 9 / 16 | 9 / 23 |
| Diana | ad | level 15 | 52 + 3 | 52 / 102 | 52 / 94 |
| Diana | mana | level 15 | 435 + 31 | 435 / 1009 | 435 / 869 |
| Diana | hpRegen | level 15 | 9 + 1 | 9 / 20 | 9 / 23 |
| Draven | mana | level 15 | 480 + 49 | 480 / 1390 | 480 / 1166 |
| Draven | mr | level 15 | 30 + 1 | 30 / 49 | 30 / 44 |
| Draven | hpRegen | level 15 | 8 + 9 | 7 / 16 | 8 / 134 |
| Dr. Mundo | ad | level 15 | 58 + 4 | 58 / 121 | 58 / 114 |
| Dr. Mundo | armor | level 15 | 40 + 3 | 40 / 94 | 40 / 82 |
| Dr. Mundo | hpRegen | level 15 | 9 + 1 | 9 / 18 | 9 / 23 |
| Ekko | ad | level 15 | 58 + 3 | 58 / 108 | 58 / 100 |
| Ekko | mana | level 15 | 390 + 43 | 390 / 1188 | 390 / 992 |
| Ekko | hpRegen | level 15 | 9 + 1 | 9 / 20 | 9 / 23 |
| Evelynn | ad | level 15 | 64 + 3 | 64 / 114 | 64 / 106 |
| Evelynn | mana | level 15 | 345 + 37 | 345 / 1031 | 345 / 863 |
| Evelynn | hpRegen | level 15 | 11 + 1 | 10 / 19 | 11 / 25 |
| Evelynn | manaRegen | level 15 | 15 + 1 | 15 / 24 | 15 / 29 |
| Ezreal | ad | level 15 | 60 + 4 | 60 / 123 | 60 / 116 |
| Ezreal | mana | level 15 | 390 + 37 | 390 / 1076 | 390 / 908 |
| Ezreal | mr | level 15 | 30 + 1 | 30 / 49 | 30 / 44 |
| Ezreal | hpRegen | level 15 | 6 + 1 | 6 / 15 | 6 / 20 |
| Ezreal | manaRegen | level 15 | 9 + 1 | 9 / 21 | 9 / 23 |
| Fiddlesticks | ad | level 15 | 58 + 2 | 58 / 93 | 58 / 86 |
| Fiddlesticks | mana | level 15 | 420 + 37 | 420 / 1120 | 420 / 938 |
| Fiddlesticks | armor | level 15 | 34 + 4 | 34 / 97 | 34 / 90 |
| Fiddlesticks | mr | level 15 | 36 + 1 | 36 / 52 | 36 / 50 |
| Fiddlesticks | hpRegen | level 15 | 8 + 1 | 8 / 16 | 8 / 22 |
| Fiora | ad | level 15 | 70 + 4 | 70 / 133 | 70 / 126 |
| Fiora | mana | level 15 | 300 + 37 | 300 / 986 | 300 / 818 |
| Fiora | hpRegen | level 15 | 9 + 1 | 9 / 18 | 9 / 23 |
| Fiora | manaRegen | level 15 | 9 + 1 | 9 / 21 | 9 / 23 |
| Fizz | ad | level 15 | 58 + 3 | 58 / 108 | 58 / 100 |
| Fizz | mana | level 15 | 345 + 37 | 345 / 1031 | 345 / 863 |
| Fizz | hpRegen | level 15 | 8 + 1 | 7 / 16 | 8 / 22 |
| Fizz | manaRegen | level 15 | 18 + 1 | 18 / 30 | 18 / 32 |
| Galio | ad | level 15 | 58 + 3 | 58 / 108 | 58 / 100 |
| Galio | mana | level 15 | 435 + 25 | 435 / 897 | 435 / 785 |
| Galio | armor | level 15 | 40 + 4 | 40 / 103 | 40 / 96 |
| Galio | hpRegen | level 15 | 8 + 1 | 7 / 18 | 8 / 22 |
| Galio | manaRegen | level 15 | 12 + 1 | 12 / 21 | 12 / 26 |
| Garen | ad | level 15 | 64 + 5 | 64 / 141 | 64 / 134 |
| Garen | mr | level 15 | 38 + 2 | 38 / 74 | 38 / 66 |
| Garen | hpRegen | level 15 | 8 + 0 | 7 / 14 | 8 / 8 |
| Gnar | ad | level 15 | 62 + 3 | 62 / 111 | 62 / 104 |
| Gnar | hp | level 15 | 600 + 66 | 600 / 1832 | 600 / 1524 |
| Gnar | armor | level 15 | 43 + 3 | 43 / 92 | 43 / 85 |
| Gnar | mr | level 15 | 32 + 3 | 32 / 60 | 32 / 74 |
| Gnar | hpRegen | level 15 | 6 + 7 | 6 / 20 | 6 / 104 |
| Graves | ad | level 15 | 66 + 3 | 66 / 116 | 66 / 108 |
| Graves | mana | level 15 | 390 + 37 | 390 / 1076 | 390 / 908 |
| Graves | hpRegen | level 15 | 11 + 1 | 10 / 23 | 11 / 25 |
| Graves | manaRegen | level 15 | 12 + 1 | 12 / 24 | 12 / 26 |
| Gwen | ad | level 15 | 58 + 3 | 58 / 108 | 58 / 100 |
| Gwen | mana | level 15 | 345 + 31 | 345 / 919 | 345 / 779 |
| Gwen | moveSpeed | level 1 | 340 + 0 | 350 / 350 | 340 / 340 |
| Gwen | armor | level 15 | 48 + 4 | 48 / 113 | 48 / 104 |
| Gwen | hpRegen | level 15 | 11 + 1 | 10 / 19 | 11 / 25 |
| Gwen | manaRegen | level 15 | 12 + 1 | 12 / 24 | 12 / 26 |
| Hecarim | mana | level 15 | 380 + 43 | 380 / 1178 | 380 / 982 |
| Hecarim | armor | level 15 | 42 + 5.4 | 42 / 117 | 42 / 117.6 |
| Hecarim | hpRegen | level 15 | 8 + 1 | 8 / 19 | 8 / 22 |
| Heimerdinger | ad | level 15 | 54 + 3 | 54 / 103 | 54 / 96 |
| Heimerdinger | mana | level 15 | 420 + 45 | 420 / 1260 | 420 / 1050 |
| Heimerdinger | mr | level 15 | 40 + 1 | 40 / 56 | 40 / 54 |
| Heimerdinger | hpRegen | level 15 | 8 + 1 | 8 / 16 | 8 / 22 |
| Heimerdinger | manaRegen | level 15 | 12 + 1 | 12 / 28 | 12 / 26 |
| Hwei | mr | level 15 | 36 + 1.2 | 36 / 52 | 36 / 52.8 |
| Hwei | hpRegen | level 15 | 8 + 0.65 | 8 / 16 | 8 / 17.1 |
| Irelia | ad | level 1 | 62 + 4 | 58 / 121 | 62 / 118 |
| Irelia | mana | level 15 | 345 + 25 | 345 / 807 | 345 / 695 |
| Irelia | manaRegen | level 15 | 15 + 1 | 15 / 24 | 15 / 29 |
| Janna | ad | level 15 | 52 + 2 | 52 / 89 | 52 / 80 |
| Janna | mana | level 15 | 435 + 43 | 435 / 1233 | 435 / 1037 |
| Janna | armor | level 15 | 45 + 4 | 45 / 105 | 45 / 101 |
| Janna | mr | level 15 | 30 + 1 | 30 / 46 | 30 / 44 |
| Janna | hpRegen | level 15 | 6 + 1 | 6 / 13 | 6 / 20 |
| Janna | manaRegen | level 15 | 21 + 1 | 21 / 30 | 21 / 35 |
| Jarvan IV | mana | level 15 | 390 + 31 | 390 / 964 | 390 / 824 |
| Jarvan IV | armor | level 15 | 46 + 4 | 46 / 106 | 46 / 102 |
| Jarvan IV | hpRegen | level 15 | 12 + 1 | 12 / 21 | 12 / 26 |
| Jarvan IV | manaRegen | level 15 | 12 + 1 | 12 / 21 | 12 / 26 |
| Jax | ad | level 15 | 58 + 4 | 58 / 121 | 58 / 114 |
| Jax | mana | level 15 | 390 + 43 | 390 / 1188 | 390 / 992 |
| Jax | armor | level 15 | 44 + 4 | 44 / 107 | 44 / 100 |
| Jax | hpRegen | level 15 | 12 + 1 | 12 / 21 | 12 / 26 |
| Jax | manaRegen | level 15 | 12 + 1 | 12 / 24 | 12 / 26 |
| Jayce | ad | level 15 | 62 + 4 | 62 / 125 | 62 / 118 |
| Jayce | mana | level 15 | 420 + 43 | 420 / 1218 | 420 / 1022 |
| Jayce | mr | level 15 | 30 + 1 | 30 / 49 | 30 / 44 |
| Jayce | manaRegen | level 15 | 12 + 1 | 12 / 21 | 12 / 26 |
| Jhin | ad | level 15 | 60 + 4 | 60 / 130 | 60 / 116 |
| Jhin | mana | level 15 | 390 + 43 | 390 / 1188 | 390 / 992 |
| Jhin | armor | level 15 | 35 + 4 | 35 / 98 | 35 / 91 |
| Jhin | mr | level 15 | 30 + 1 | 30 / 49 | 30 / 44 |
| Jhin | hpRegen | level 15 | 6 + 1 | 6 / 13 | 6 / 20 |
| Jinx | mana | level 15 | 345 + 37 | 345 / 1031 | 345 / 863 |
| Jinx | mr | level 15 | 30 + 1 | 30 / 49 | 30 / 44 |
| Jinx | hpRegen | level 15 | 8 + 0 | 7 / 14 | 8 / 8 |
| Jinx | manaRegen | level 15 | 12 + 1 | 12 / 30 | 12 / 26 |
| Kai'Sa | ad | level 15 | 59 + 3 | 59 / 108 | 59 / 101 |
| Kai'Sa | mana | level 15 | 435 + 31 | 435 / 1009 | 435 / 869 |
| Kai'Sa | mr | level 15 | 30 + 1 | 30 / 49 | 30 / 44 |
| Kai'Sa | hpRegen | level 15 | 6 + 1 | 6 / 13 | 6 / 20 |
| Kai'Sa | manaRegen | level 15 | 15 + 1 | 15 / 24 | 15 / 29 |
| Kalista | ad | level 15 | 57 + 5.2 | 57 / 129 | 57 / 129.8 |
| Kalista | mana | level 15 | 340 + 37 | 340 / 1040 | 340 / 858 |
| Kalista | armor | level 15 | 34 + 4 | 34 / 97 | 34 / 90 |
| Kalista | mr | level 15 | 32 + 1 | 32 / 51 | 32 / 46 |
| Kalista | hpRegen | level 15 | 6 + 1 | 6 / 14 | 6 / 20 |
| Kalista | manaRegen | level 15 | 10 + 1 | 10 / 21 | 10 / 24 |
| Karma | ad | level 15 | 58 + 3 | 58 / 108 | 58 / 100 |
| Karma | mana | level 15 | 390 + 43 | 390 / 1188 | 390 / 992 |
| Karma | mr | level 15 | 36 + 1 | 36 / 52 | 36 / 50 |
| Karma | hpRegen | level 15 | 9 + 1 | 9 / 18 | 9 / 23 |
| Kassadin | ad | level 15 | 58 + 4 | 58 / 121 | 58 / 114 |
| Kassadin | mana | level 15 | 480 + 49 | 480 / 1390 | 480 / 1166 |
| Kassadin | armor | level 15 | 30 + 4 | 30 / 93 | 30 / 86 |
| Kassadin | hpRegen | level 15 | 9 + 1 | 9 / 20 | 9 / 23 |
| Kassadin | manaRegen | level 15 | 15 + 1 | 15 / 33 | 15 / 29 |
| Katarina | ad | level 15 | 58 + 3 | 58 / 108 | 58 / 100 |
| Katarina | hpRegen | level 15 | 8 + 1 | 7 / 18 | 8 / 22 |
| Kayle | mana | level 15 | 345 + 31 | 345 / 919 | 345 / 779 |
| Kayle | armor | level 15 | 37 + 4 | 37 / 100 | 37 / 93 |
| Kayle | mr | level 15 | 36 + 1 | 36 / 52 | 36 / 50 |
| Kayle | hpRegen | level 15 | 6 + 1 | 6 / 15 | 6 / 20 |
| Kayle | manaRegen | level 15 | 16 + 1 | 16 / 25 | 16 / 30 |
| Kennen | ad | level 15 | 62 + 3 | 62 / 112 | 62 / 104 |
| Kennen | mana | level 1 | 200 + 0 | 0 / 0 | 200 / 200 |
| Kennen | mr | level 15 | 36 + 1 | 36 / 52 | 36 / 50 |
| Kennen | hpRegen | level 15 | 8 + 1 | 7 / 16 | 8 / 22 |
| Kennen | manaRegen | level 1 | 50 + 0 | 0 / 0 | 50 / 50 |
| Kha'Zix | ad | level 15 | 58 + 4 | 58 / 121 | 58 / 114 |
| Kha'Zix | mana | level 15 | 390 + 37 | 390 / 1076 | 390 / 908 |
| Kha'Zix | armor | level 15 | 40 + 4 | 40 / 103 | 40 / 96 |
| Kha'Zix | hpRegen | level 15 | 8 + 1 | 7 / 16 | 8 / 22 |
| Kha'Zix | manaRegen | level 15 | 12 + 1 | 12 / 24 | 12 / 26 |
| Kindred | mana | level 15 | 340 + 30 | 340 / 900 | 340 / 760 |
| Kindred | mr | level 15 | 32 + 1 | 32 / 51 | 32 / 46 |
| Kindred | hpRegen | level 15 | 14 + 1 | 14 / 22 | 14 / 28 |
| Kindred | manaRegen | level 15 | 12 + 1 | 12 / 17 | 12 / 26 |
| Kog'Maw | ad | level 15 | 58 + 3 | 58 / 107 | 58 / 100 |
| Kog'Maw | hp | level 15 | 630 + 89 | 630 / 2310 | 630 / 1876 |
| Kog'Maw | mana | level 15 | 380 + 37 | 380 / 1080 | 380 / 898 |
| Kog'Maw | armor | level 15 | 34 + 4 | 34 / 97 | 34 / 90 |
| Kog'Maw | mr | level 15 | 32 + 2 | 32 / 53 | 32 / 60 |
| Kog'Maw | hpRegen | level 15 | 8 + 1 | 8 / 15 | 8 / 22 |
| K'Sante | ad | level 15 | 62 + 3 | 62 / 118 | 62 / 104 |
| K'Sante | hp | level 1 | 690 + 95 | 660 / 2704 | 690 / 2020 |
| K'Sante | mana | level 15 | 380 + 37 | 380 / 1080 | 380 / 898 |
| K'Sante | armor | level 15 | 46 + 4 | 46 / 109 | 46 / 102 |
| K'Sante | hpRegen | level 15 | 8 + 1 | 8 / 19 | 8 / 22 |
| K'Sante | manaRegen | level 15 | 12 + 1 | 12 / 23 | 12 / 26 |
| Lee Sin | ad | level 15 | 66 + 4 | 66 / 129 | 66 / 122 |
| Lee Sin | mana | level 1 | 200 + 0 | 0 / 0 | 200 / 200 |
| Lee Sin | armor | level 15 | 46 + 4 | 46 / 111 | 46 / 102 |
| Lee Sin | hpRegen | level 15 | 11 + 1 | 10 / 19 | 11 / 25 |
| Lee Sin | manaRegen | level 1 | 50 + 0 | 0 / 0 | 50 / 50 |
| Leona | hp | level 15 | 690 + 120 | 690 / 2482 | 690 / 2370 |
| Leona | mana | level 15 | 390 + 31 | 390 / 964 | 390 / 824 |
| Leona | armor | level 15 | 50 + 4 | 50 / 115 | 50 / 106 |
| Lillia | ad | level 15 | 62 + 2 | 62 / 97 | 62 / 90 |
| Lillia | mana | level 15 | 420 + 37 | 420 / 1120 | 420 / 938 |
| Lillia | armor | level 15 | 40 + 3 | 40 / 96 | 40 / 82 |
| Lillia | mr | level 15 | 32 + 1 | 32 / 51 | 32 / 46 |
| Lillia | hpRegen | level 15 | 8 + 1 | 8 / 16 | 8 / 22 |
| Lissandra | mana | level 15 | 460 + 37 | 460 / 1160 | 460 / 978 |
| Lissandra | armor | level 15 | 34 + 4 | 34 / 97 | 34 / 90 |
| Lissandra | mr | level 15 | 36 + 1 | 36 / 52 | 36 / 50 |
| Lissandra | hpRegen | level 15 | 8 + 1 | 8 / 19 | 8 / 22 |
| Lucian | manaRegen | level 1 | 12 + 1.14286 | 15 / 27 | 12 / 28 |
| Lulu | ad | level 15 | 46 + 2 | 46 / 83 | 46 / 74 |
| Lulu | mana | level 15 | 480 + 43 | 480 / 1278 | 480 / 1082 |
| Lulu | armor | level 15 | 40 + 4 | 40 / 100 | 40 / 96 |
| Lulu | mr | level 15 | 30 + 1 | 30 / 46 | 30 / 44 |
| Lulu | hpRegen | level 15 | 8 + 1 | 7 / 16 | 8 / 22 |
| Lulu | manaRegen | level 15 | 21 + 1 | 21 / 33 | 21 / 35 |
| Lux | ad | level 15 | 52 + 3 | 52 / 102 | 52 / 94 |
| Lux | mana | level 15 | 480 + 37 | 480 / 1166 | 480 / 998 |
| Lux | mr | level 15 | 36 + 1 | 36 / 52 | 36 / 50 |
| Lux | hpRegen | level 15 | 8 + 0 | 7 / 14 | 8 / 8 |
| Malphite | ad | level 15 | 58 + 3 | 58 / 108 | 58 / 100 |
| Malphite | mana | level 15 | 345 + 31 | 345 / 919 | 345 / 779 |
| Malphite | moveSpeed | level 1 | 350 + 0 | 340 / 340 | 350 / 350 |
| Malphite | hpRegen | level 15 | 9 + 1 | 9 / 20 | 9 / 23 |
| Malphite | manaRegen | level 15 | 15 + 1 | 15 / 24 | 15 / 29 |
| Maokai | ad | level 15 | 66 + 5 | 66 / 115 | 66 / 136 |
| Maokai | mana | level 15 | 380 + 45 | 380 / 1220 | 380 / 1010 |
| Maokai | armor | level 15 | 49 + 3 | 49 / 105 | 49 / 91 |
| Maokai | hpRegen | level 15 | 10 + 1 | 10 / 18 | 10 / 24 |
| Maokai | manaRegen | level 15 | 12 + 1 | 12 / 23 | 12 / 26 |
| Master Yi | ad | level 15 | 54 + 3 | 54 / 104 | 54 / 96 |
| Master Yi | mana | level 15 | 345 + 37 | 345 / 1031 | 345 / 863 |
| Master Yi | armor | level 15 | 40 + 4 | 40 / 103 | 40 / 96 |
| Master Yi | hpRegen | level 15 | 9 + 1 | 9 / 18 | 9 / 23 |
| Master Yi | manaRegen | level 15 | 12 + 1 | 12 / 21 | 12 / 26 |
| Mel | ad | level 15 | 52 + 3 | 52 / 102 | 52 / 94 |
| Mel | hp | level 15 | 600 + 89 | 600 / 2280 | 600 / 1846 |
| Mel | mana | level 15 | 480 + 37 | 480 / 1166 | 480 / 998 |
| Mel | armor | level 15 | 30 + 4 | 30 / 100 | 30 / 86 |
| Mel | mr | level 15 | 36 + 1 | 36 / 52 | 36 / 50 |
| Mel | hpRegen | level 15 | 8 + 0 | 7 / 14 | 8 / 8 |
| Milio | ad | level 15 | 50 + 2 | 50 / 85 | 50 / 78 |
| Milio | mana | level 15 | 420 + 45 | 420 / 1260 | 420 / 1050 |
| Milio | armor | level 15 | 34 + 3 | 34 / 90 | 34 / 76 |
| Milio | mr | level 15 | 28 + 1 | 28 / 44 | 28 / 42 |
| Milio | hpRegen | level 15 | 6 + 1 | 6 / 14 | 6 / 20 |
| Milio | manaRegen | level 15 | 20 + 1 | 20 / 31 | 20 / 34 |
| Miss Fortune | ad | level 15 | 58 + 3 | 58 / 114 | 58 / 100 |
| Miss Fortune | armor | level 15 | 34 + 4 | 34 / 97 | 34 / 90 |
| Miss Fortune | mr | level 15 | 30 + 1 | 30 / 49 | 30 / 44 |
| Miss Fortune | hpRegen | level 15 | 6 + 1 | 6 / 13 | 6 / 20 |
| Miss Fortune | manaRegen | level 15 | 12 + 1 | 12 / 24 | 12 / 26 |
| Mordekaiser | ad | level 15 | 54 + 3 | 54 / 103 | 54 / 96 |
| Mordekaiser | armor | level 15 | 46 + 3 | 46 / 102 | 46 / 88 |
| Morgana | ad | level 15 | 58 + 2 | 58 / 95 | 58 / 86 |
| Morgana | mana | level 15 | 435 + 37 | 435 / 1121 | 435 / 953 |
| Morgana | armor | level 15 | 37 + 4 | 37 / 100 | 37 / 93 |
| Morgana | mr | level 15 | 36 + 1 | 36 / 52 | 36 / 50 |
| Morgana | hpRegen | level 15 | 6 + 1 | 6 / 15 | 6 / 20 |
| Morgana | manaRegen | level 15 | 15 + 1 | 15 / 27 | 15 / 29 |
| Nami | ad | level 15 | 52 + 3 | 52 / 102 | 52 / 94 |
| Nami | mana | level 15 | 390 + 37 | 390 / 1076 | 390 / 908 |
| Nami | armor | level 15 | 40 + 4 | 40 / 105 | 40 / 96 |
| Nami | mr | level 15 | 30 + 1 | 30 / 46 | 30 / 44 |
| Nami | hpRegen | level 15 | 6 + 1 | 6 / 15 | 6 / 20 |
| Nami | manaRegen | level 15 | 18 + 1 | 18 / 25 | 18 / 32 |
| Nasus | mana | level 15 | 390 + 37 | 390 / 1076 | 390 / 908 |
| Nasus | armor | level 15 | 40 + 4 | 40 / 100 | 40 / 96 |
| Nasus | hpRegen | level 15 | 9 + 1 | 9 / 20 | 9 / 23 |
| Nasus | manaRegen | level 15 | 14 + 1 | 14 / 23 | 14 / 28 |
| Nautilus | ad | level 15 | 62 + 4 | 62 / 125 | 62 / 118 |
| Nautilus | mana | level 15 | 390 + 43 | 390 / 1188 | 390 / 992 |
| Nautilus | hpRegen | level 15 | 9 + 1 | 9 / 18 | 9 / 23 |
| Nautilus | manaRegen | level 15 | 12 + 1 | 12 / 24 | 12 / 26 |
| Nidalee | hp | level 15 | 660 + 95 | 660 / 2452 | 660 / 1990 |
| Nidalee | mana | level 15 | 420 + 37 | 420 / 1120 | 420 / 938 |
| Nidalee | armor | level 1 | 37 + 5 | 46 / 123 | 37 / 107 |
| Nidalee | mr | level 1 | 36 + 2 | 40 / 68 | 36 / 64 |
| Nidalee | hpRegen | level 15 | 8 + 1 | 8 / 16 | 8 / 22 |
| Nocturne | ad | level 15 | 54 + 4 | 54 / 124 | 54 / 110 |
| Nocturne | mana | level 15 | 380 + 37 | 380 / 1080 | 380 / 898 |
| Nocturne | armor | level 15 | 43 + 4 | 43 / 106 | 43 / 99 |
| Nocturne | hpRegen | level 15 | 10 + 1 | 10 / 21 | 10 / 24 |
| Nunu & Willump | ad | level 15 | 64 + 3 | 64 / 114 | 64 / 106 |
| Nunu & Willump | mana | level 15 | 345 + 31 | 345 / 919 | 345 / 779 |
| Nunu & Willump | armor | level 15 | 40 + 3 | 40 / 94 | 40 / 82 |
| Nunu & Willump | hpRegen | level 15 | 8 + 1 | 7 / 16 | 8 / 22 |
| Nunu & Willump | manaRegen | level 15 | 15 + 1 | 15 / 27 | 15 / 29 |
| Olaf | ad | level 15 | 64 + 4 | 64 / 127 | 64 / 120 |
| Olaf | mana | level 15 | 340 + 25 | 340 / 802 | 340 / 690 |
| Olaf | armor | level 15 | 40 + 3 | 40 / 94 | 40 / 82 |
| Olaf | hpRegen | level 15 | 12 + 10 | 12 / 25 | 12 / 152 |
| Olaf | manaRegen | level 15 | 15 + 1 | 15 / 24 | 15 / 29 |
| Orianna | ad | level 15 | 46 + 2 | 46 / 83 | 46 / 74 |
| Orianna | mana | level 15 | 435 + 43 | 435 / 1233 | 435 / 1037 |
| Orianna | mr | level 15 | 36 + 1 | 36 / 52 | 36 / 50 |
| Orianna | hpRegen | level 15 | 8 + 0 | 7 / 14 | 8 / 8 |
| Ornn | ad | level 15 | 62 + 3 | 62 / 118 | 62 / 104 |
| Ornn | mana | level 15 | 380 + 45 | 380 / 1220 | 380 / 1010 |
| Ornn | armor | level 15 | 46 + 4 | 46 / 116 | 46 / 102 |
| Ornn | hpRegen | level 15 | 12 + 1 | 12 / 28 | 12 / 26 |
| Ornn | manaRegen | level 15 | 12 + 1 | 12 / 23 | 12 / 26 |
| Pantheon | armor | level 15 | 48 + 4.7 | 48 / 113 | 48 / 113.8 |
| Pantheon | hpRegen | level 15 | 9 + 0.714286 | 9 / 18 | 9 / 19 |
| Pantheon | manaRegen | level 15 | 12 + 0.714286 | 12 / 21 | 12 / 22 |
| Poppy | ad | level 15 | 62 + 3 | 62 / 118 | 62 / 104 |
| Poppy | mana | level 15 | 380 + 30 | 380 / 940 | 380 / 800 |
| Poppy | armor | level 15 | 46 + 4 | 46 / 109 | 46 / 102 |
| Poppy | hpRegen | level 15 | 8 + 1 | 8 / 19 | 8 / 22 |
| Poppy | manaRegen | level 15 | 15 + 1 | 15 / 26 | 15 / 29 |
| Pyke | ad | level 15 | 64 + 3 | 64 / 113 | 64 / 106 |
| Pyke | mana | level 15 | 435 + 43 | 435 / 1233 | 435 / 1037 |
| Pyke | armor | level 15 | 50 + 5 | 50 / 127 | 50 / 120 |
| Pyke | hpRegen | level 15 | 11 + 0 | 10 / 17 | 11 / 11 |
| Pyke | manaRegen | level 15 | 12 + 1 | 12 / 30 | 12 / 26 |
| Rakan | ad | level 15 | 58 + 3 | 58 / 108 | 58 / 100 |
| Rakan | mana | level 15 | 435 + 43 | 435 / 1233 | 435 / 1037 |
| Rakan | armor | level 15 | 42 + 4 | 42 / 102 | 42 / 98 |
| Rakan | mr | level 15 | 34 + 2 | 34 / 56 | 34 / 62 |
| Rakan | hpRegen | level 15 | 6 + 1 | 6 / 13 | 6 / 20 |
| Rakan | manaRegen | level 15 | 15 + 1 | 15 / 24 | 15 / 29 |
| Rammus | ad | level 15 | 54 + 3 | 54 / 104 | 54 / 96 |
| Rammus | mana | level 15 | 345 + 31 | 345 / 919 | 345 / 779 |
| Rammus | armor | level 15 | 40 + 4 | 40 / 105 | 40 / 96 |
| Rammus | mr | level 15 | 38 + 1 | 38 / 54 | 38 / 52 |
| Rammus | hpRegen | level 15 | 9 + 1 | 9 / 20 | 9 / 23 |
| Rammus | manaRegen | level 15 | 12 + 1 | 12 / 24 | 12 / 26 |
| Rell | hp | level 15 | 660 + 89 | 660 / 2340 | 660 / 1906 |
| Rell | mana | level 15 | 380 + 30 | 380 / 940 | 380 / 800 |
| Rell | armor | level 15 | 46 + 4 | 46 / 109 | 46 / 102 |
| Rell | hpRegen | level 15 | 8 + 1 | 8 / 19 | 8 / 22 |
| Rell | manaRegen | level 15 | 10 + 1 | 10 / 18 | 10 / 24 |
| Renekton | ad | level 15 | 66 + 4 | 66 / 129 | 66 / 122 |
| Renekton | armor | level 15 | 46 + 4 | 46 / 111 | 46 / 102 |
| Renekton | hpRegen | level 15 | 9 + 1 | 9 / 20 | 9 / 23 |
| Rengar | ad | level 15 | 62 + 4 | 62 / 111 | 62 / 118 |
| Rengar | armor | level 15 | 40 + 4 | 40 / 103 | 40 / 96 |
| Rengar | hpRegen | level 15 | 9 + 1 | 9 / 18 | 9 / 23 |
| Riven | ad | level 15 | 64 + 3 | 64 / 114 | 64 / 106 |
| Riven | armor | level 15 | 43 + 4 | 43 / 106 | 43 / 99 |
| Riven | hpRegen | level 15 | 12 + 1 | 12 / 21 | 12 / 26 |
| Rumble | ad | level 15 | 62 + 3 | 62 / 111 | 62 / 104 |
| Rumble | hp | level 15 | 660 + 97 | 660 / 2452 | 660 / 2018 |
| Rumble | armor | level 15 | 46 + 4 | 46 / 109 | 46 / 102 |
| Rumble | hpRegen | level 15 | 8 + 1 | 8 / 19 | 8 / 22 |
| Ryze | ad | level 15 | 54 + 3 | 54 / 103 | 54 / 96 |
| Ryze | hp | level 15 | 630 + 101 | 630 / 2534 | 630 / 2044 |
| Ryze | mana | level 15 | 340 + 45 | 340 / 1180 | 340 / 970 |
| Ryze | armor | level 1 | 37 + 5 | 36 / 106 | 37 / 107 |
| Ryze | hpRegen | level 15 | 12 + 1 | 12 / 23 | 12 / 26 |
| Samira | mana | level 15 | 345 + 37 | 345 / 1031 | 345 / 863 |
| Samira | moveSpeed | level 1 | 330 + 0 | 340 / 340 | 330 / 330 |
| Samira | hpRegen | level 15 | 8 + 1 | 7 / 16 | 8 / 22 |
| Samira | manaRegen | level 15 | 15 + 1 | 15 / 22 | 15 / 29 |
| Senna | mana | level 15 | 345 + 49 | 345 / 1255 | 345 / 1031 |
| Senna | armor | level 15 | 35 + 4 | 35 / 98 | 35 / 91 |
| Senna | mr | level 15 | 30 + 1 | 30 / 49 | 30 / 44 |
| Senna | hpRegen | level 15 | 6 + 1 | 6 / 13 | 6 / 20 |
| Senna | manaRegen | level 15 | 21 + 1 | 21 / 28 | 21 / 35 |
| Seraphine | ad | level 15 | 52 + 3 | 52 / 102 | 52 / 94 |
| Seraphine | mana | level 15 | 435 + 37 | 435 / 1121 | 435 / 953 |
| Seraphine | armor | level 15 | 34 + 4 | 34 / 99 | 34 / 90 |
| Seraphine | mr | level 15 | 36 + 1 | 36 / 52 | 36 / 50 |
| Seraphine | hpRegen | level 15 | 8 + 0 | 7 / 14 | 8 / 8 |
| Sett | ad | level 15 | 62 + 3 | 62 / 112 | 62 / 104 |
| Sett | armor | level 15 | 46 + 4 | 46 / 111 | 46 / 102 |
| Sett | hpRegen | level 15 | 10 + 1 | 10 / 21 | 10 / 24 |
| Shen | ad | level 15 | 58 + 4 | 58 / 121 | 58 / 114 |
| Shen | mana | level 1 | 200 + 0 | 0 / 0 | 200 / 200 |
| Shen | armor | level 15 | 46 + 3 | 46 / 100 | 46 / 88 |
| Shen | hpRegen | level 15 | 9 + 1 | 9 / 20 | 9 / 23 |
| Shen | manaRegen | level 1 | 50 + 0 | 0 / 0 | 50 / 50 |
| Shyvana | ad | level 15 | 62 + 4 | 62 / 125 | 62 / 118 |
| Shyvana | hpRegen | level 15 | 12 + 1 | 12 / 23 | 12 / 26 |
| Sion | ad | level 15 | 64 + 4 | 64 / 127 | 64 / 120 |
| Sion | mana | level 15 | 345 + 37 | 345 / 1031 | 345 / 863 |
| Sion | armor | level 15 | 46 + 3 | 46 / 95 | 46 / 88 |
| Sion | hpRegen | level 15 | 8 + 1 | 7 / 20 | 8 / 22 |
| Sion | manaRegen | level 15 | 9 + 1 | 9 / 18 | 9 / 23 |
| Sivir | mana | level 15 | 340 + 45 | 340 / 1180 | 340 / 970 |
| Sivir | armor | level 15 | 34 + 4 | 34 / 97 | 34 / 90 |
| Sivir | mr | level 15 | 28 + 1 | 28 / 47 | 28 / 42 |
| Sivir | hpRegen | level 15 | 6 + 1 | 6 / 17 | 6 / 20 |
| Sivir | manaRegen | level 15 | 10 + 1 | 10 / 26 | 10 / 24 |
| Skarner | mana | level 15 | 380 + 37 | 380 / 1080 | 380 / 898 |
| Skarner | armor | level 15 | 46 + 4 | 46 / 109 | 46 / 102 |
| Skarner | hpRegen | level 15 | 9 + 1 | 9 / 20 | 9 / 23 |
| Skarner | manaRegen | level 15 | 12 + 1 | 12 / 23 | 12 / 26 |
| Smolder | ad | level 15 | 54 + 4 | 54 / 103 | 54 / 110 |
| Smolder | hp | level 15 | 600 + 89 | 600 / 2280 | 600 / 1846 |
| Smolder | mana | level 15 | 390 + 37 | 390 / 1090 | 390 / 908 |
| Smolder | armor | level 15 | 34 + 4 | 34 / 97 | 34 / 90 |
| Smolder | mr | level 15 | 30 + 2 | 30 / 49 | 30 / 58 |
| Smolder | hpRegen | level 15 | 8 + 1 | 8 / 16 | 8 / 22 |
| Smolder | manaRegen | level 15 | 14 + 1 | 14 / 26 | 14 / 28 |
| Sona | ad | level 15 | 46 + 2 | 46 / 83 | 46 / 74 |
| Sona | mana | level 15 | 345 + 37 | 345 / 1031 | 345 / 863 |
| Sona | armor | level 15 | 40 + 3 | 40 / 94 | 40 / 82 |
| Sona | mr | level 15 | 30 + 1 | 30 / 46 | 30 / 44 |
| Sona | hpRegen | level 15 | 6 + 1 | 6 / 13 | 6 / 20 |
| Sona | manaRegen | level 15 | 15 + 1 | 15 / 27 | 15 / 29 |
| Soraka | ad | level 15 | 52 + 2 | 52 / 75 | 52 / 80 |
| Soraka | mana | level 15 | 345 + 49 | 345 / 1255 | 345 / 1031 |
| Soraka | mr | level 15 | 30 + 1 | 30 / 46 | 30 / 44 |
| Soraka | hpRegen | level 15 | 6 + 1 | 6 / 13 | 6 / 20 |
| Soraka | manaRegen | level 15 | 18 + 1 | 18 / 25 | 18 / 32 |
| Swain | mana | level 15 | 460 + 30 | 460 / 1020 | 460 / 880 |
| Swain | hpRegen | level 15 | 8 + 1 | 8 / 19 | 8 / 22 |
| Swain | manaRegen | level 15 | 12 + 1 | 12 / 23 | 12 / 26 |
| Sylas | ad | level 15 | 62 + 3 | 62 / 111 | 62 / 104 |
| Sylas | hp | level 15 | 630 + 106 | 630 / 2618 | 630 / 2114 |
| Sylas | mana | level 15 | 480 + 37 | 480 / 1166 | 480 / 998 |
| Sylas | armor | level 15 | 40 + 5 | 40 / 117 | 40 / 110 |
| Sylas | hpRegen | level 15 | 9 + 1 | 9 / 20 | 9 / 23 |
| Sylas | manaRegen | level 15 | 15 + 1 | 15 / 33 | 15 / 29 |
| Syndra | mana | level 15 | 380 + 37 | 380 / 1080 | 380 / 898 |
| Syndra | armor | level 15 | 34 + 4 | 34 / 97 | 34 / 90 |
| Syndra | mr | level 15 | 36 + 1 | 36 / 52 | 36 / 50 |
| Syndra | hpRegen | level 15 | 6 + 1 | 6 / 14 | 6 / 20 |
| Taliyah | ad | level 15 | 54 + 3 | 54 / 103 | 54 / 96 |
| Taliyah | hp | level 15 | 630 + 89 | 630 / 2310 | 630 / 1876 |
| Taliyah | mana | level 15 | 460 + 37 | 460 / 1160 | 460 / 978 |
| Taliyah | armor | level 15 | 34 + 4 | 34 / 97 | 34 / 90 |
| Taliyah | mr | level 15 | 36 + 1 | 36 / 52 | 36 / 50 |
| Taliyah | hpRegen | level 15 | 8 + 0 | 7 / 15 | 8 / 8 |
| Talon | ad | level 15 | 66 + 4 | 66 / 129 | 66 / 122 |
| Talon | mana | level 15 | 460 + 31 | 460 / 1034 | 460 / 894 |
| Talon | armor | level 15 | 40 + 4 | 40 / 103 | 40 / 96 |
| Talon | hpRegen | level 15 | 9 + 1 | 9 / 18 | 9 / 23 |
| Talon | manaRegen | level 15 | 12 + 1 | 12 / 21 | 12 / 26 |
| Teemo | ad | level 15 | 52 + 3 | 52 / 102 | 52 / 94 |
| Teemo | mana | level 15 | 345 + 31 | 345 / 919 | 345 / 779 |
| Teemo | armor | level 15 | 34 + 4 | 34 / 97 | 34 / 90 |
| Teemo | mr | level 15 | 36 + 1 | 36 / 52 | 36 / 50 |
| Teemo | hpRegen | level 15 | 6 + 1 | 6 / 15 | 6 / 20 |
| Teemo | manaRegen | level 15 | 18 + 1 | 18 / 27 | 18 / 32 |
| Thresh | ad | level 15 | 58 + 2 | 58 / 95 | 58 / 86 |
| Thresh | mana | level 15 | 435 + 31 | 435 / 1009 | 435 / 869 |
| Thresh | mr | level 15 | 30 + 1 | 30 / 46 | 30 / 44 |
| Thresh | hpRegen | level 15 | 11 + 1 | 10 / 21 | 11 / 25 |
| Thresh | manaRegen | level 15 | 12 + 1 | 12 / 30 | 12 / 26 |
| Tristana | mana | level 15 | 300 + 31 | 300 / 874 | 300 / 734 |
| Tristana | mr | level 15 | 30 + 1 | 30 / 49 | 30 / 44 |
| Tristana | hpRegen | level 15 | 8 + 1 | 7 / 16 | 8 / 22 |
| Tristana | manaRegen | level 15 | 12 + 1 | 12 / 21 | 12 / 26 |
| Tryndamere | hpRegen | level 15 | 8 + 1 | 7 / 18 | 8 / 22 |
| Twisted Fate | ad | level 15 | 52 + 2 | 52 / 89 | 52 / 80 |
| Twisted Fate | mana | level 15 | 345 + 31 | 345 / 919 | 345 / 779 |
| Twisted Fate | mr | level 15 | 36 + 1 | 36 / 52 | 36 / 50 |
| Twisted Fate | hpRegen | level 15 | 6 + 1 | 6 / 15 | 6 / 20 |
| Twitch | mana | level 15 | 340 + 37 | 340 / 1040 | 340 / 858 |
| Twitch | hpRegen | level 15 | 8 + 1 | 8 / 16 | 8 / 22 |
| Urgot | ad | level 15 | 62 + 3 | 62 / 111 | 62 / 104 |
| Urgot | mana | level 15 | 380 + 37 | 380 / 1080 | 380 / 898 |
| Urgot | moveSpeed | level 1 | 350 + 0 | 340 / 340 | 350 / 350 |
| Urgot | armor | level 15 | 46 + 4 | 46 / 116 | 46 / 102 |
| Urgot | hpRegen | level 15 | 10 + 1 | 10 / 21 | 10 / 24 |
| Urgot | manaRegen | level 15 | 12 + 1 | 12 / 23 | 12 / 26 |
| Varus | mana | level 15 | 390 + 25 | 390 / 852 | 390 / 740 |
| Varus | armor | level 15 | 35 + 4 | 35 / 98 | 35 / 91 |
| Varus | mr | level 15 | 30 + 1 | 30 / 49 | 30 / 44 |
| Varus | hpRegen | level 15 | 6 + 1 | 6 / 13 | 6 / 20 |
| Varus | manaRegen | level 15 | 12 + 1 | 12 / 19 | 12 / 26 |
| Vayne | mana | level 15 | 300 + 31 | 300 / 874 | 300 / 734 |
| Vayne | armor | level 15 | 31 + 4 | 31 / 94 | 31 / 87 |
| Vayne | mr | level 15 | 30 + 1 | 30 / 49 | 30 / 44 |
| Vayne | hpRegen | level 15 | 8 + 0 | 7 / 14 | 8 / 8 |
| Vayne | manaRegen | level 15 | 9 + 1 | 9 / 16 | 9 / 23 |
| Veigar | ad | level 15 | 58 + 3 | 58 / 108 | 58 / 100 |
| Veigar | mana | level 15 | 480 + 37 | 480 / 1166 | 480 / 998 |
| Veigar | mr | level 15 | 36 + 1 | 36 / 52 | 36 / 50 |
| Veigar | hpRegen | level 15 | 9 + 1 | 9 / 16 | 9 / 23 |
| Vel'Koz | ad | level 15 | 54 + 3 | 54 / 103 | 54 / 96 |
| Vel'Koz | hp | level 15 | 630 + 89 | 630 / 2310 | 630 / 1876 |
| Vel'Koz | mana | level 15 | 480 + 30 | 480 / 1040 | 480 / 900 |
| Vel'Koz | armor | level 15 | 37 + 4 | 37 / 100 | 37 / 93 |
| Vel'Koz | mr | level 15 | 36 + 1 | 36 / 52 | 36 / 50 |
| Vel'Koz | hpRegen | level 15 | 8 + 1 | 8 / 16 | 8 / 22 |
| Vex | ad | level 15 | 58 + 3 | 58 / 108 | 58 / 100 |
| Vex | mana | level 15 | 480 + 37 | 480 / 1166 | 480 / 998 |
| Vex | armor | level 15 | 34 + 4 | 34 / 97 | 34 / 90 |
| Vex | mr | level 15 | 36 + 1 | 36 / 52 | 36 / 50 |
| Vex | hpRegen | level 15 | 8 + 1 | 7 / 18 | 8 / 22 |
| Vex | manaRegen | level 15 | 12 + 1 | 12 / 24 | 12 / 26 |
| Vi | ad | level 15 | 64 + 3 | 64 / 114 | 64 / 106 |
| Vi | mana | level 15 | 390 + 37 | 390 / 1076 | 390 / 908 |
| Vi | armor | level 15 | 42 + 4 | 42 / 113 | 42 / 98 |
| Vi | hpRegen | level 15 | 11 + 1 | 10 / 23 | 11 / 25 |
| Vi | manaRegen | level 15 | 15 + 1 | 15 / 27 | 15 / 29 |
| Viego | ad | level 15 | 60 + 4 | 60 / 118 | 60 / 116 |
| Viego | hpRegen | level 15 | 8 + 1 | 8 / 19 | 8 / 22 |
| Viktor | ad | level 15 | 54 + 3 | 54 / 103 | 54 / 96 |
| Viktor | mana | level 15 | 460 + 37 | 460 / 1160 | 460 / 978 |
| Viktor | armor | level 15 | 34 + 4 | 34 / 97 | 34 / 90 |
| Viktor | mr | level 15 | 36 + 1 | 36 / 52 | 36 / 50 |
| Viktor | hpRegen | level 15 | 8 + 1 | 8 / 19 | 8 / 22 |
| Vladimir | ad | level 15 | 52 + 3 | 52 / 102 | 52 / 94 |
| Vladimir | mr | level 15 | 36 + 1 | 36 / 52 | 36 / 50 |
| Vladimir | hpRegen | level 15 | 8 + 1 | 7 / 16 | 8 / 22 |
| Volibear | ad | level 15 | 62 + 3 | 62 / 118 | 62 / 104 |
| Volibear | mana | level 15 | 390 + 49 | 390 / 1300 | 390 / 1076 |
| Volibear | armor | level 15 | 46 + 4 | 46 / 111 | 46 / 102 |
| Volibear | hpRegen | level 15 | 9 + 1 | 9 / 20 | 9 / 23 |
| Volibear | manaRegen | level 15 | 12 + 1 | 12 / 21 | 12 / 26 |
| Warwick | ad | level 15 | 58 + 4 | 58 / 121 | 58 / 114 |
| Warwick | mana | level 15 | 340 + 37 | 340 / 1026 | 340 / 858 |
| Warwick | armor | level 15 | 46 + 4 | 46 / 106 | 46 / 102 |
| Warwick | hpRegen | level 15 | 6 + 1 | 6 / 15 | 6 / 20 |
| Warwick | manaRegen | level 15 | 16 + 1 | 16 / 25 | 16 / 30 |
| Wukong | ad | level 15 | 64 + 4 | 64 / 127 | 64 / 120 |
| Wukong | mana | level 15 | 345 + 31 | 345 / 919 | 345 / 779 |
| Wukong | armor | level 15 | 40 + 4 | 40 / 100 | 40 / 96 |
| Wukong | hpRegen | level 15 | 12 + 1 | 12 / 21 | 12 / 26 |
| Wukong | manaRegen | level 15 | 15 + 1 | 15 / 27 | 15 / 29 |
| Xayah | ad | level 15 | 60 + 4.2 | 60 / 118 | 60 / 118.8 |
| Xayah | mana | level 15 | 435 + 31 | 435 / 1009 | 435 / 869 |
| Xayah | mr | level 15 | 30 + 1 | 30 / 49 | 30 / 44 |
| Xayah | hpRegen | level 15 | 8 + 1 | 7 / 18 | 8 / 22 |
| Xayah | manaRegen | level 15 | 15 + 1 | 15 / 27 | 15 / 29 |
| Xin Zhao | ad | level 15 | 62 + 4 | 62 / 125 | 62 / 118 |
| Xin Zhao | mana | level 15 | 345 + 31 | 345 / 919 | 345 / 779 |
| Xin Zhao | armor | level 15 | 46 + 4.7 | 46 / 111 | 46 / 111.8 |
| Xin Zhao | hpRegen | level 15 | 9 + 1 | 9 / 20 | 9 / 23 |
| Xin Zhao | manaRegen | level 15 | 12 + 1 | 12 / 21 | 12 / 26 |
| Yasuo | ad | level 15 | 58 + 4 | 58 / 121 | 58 / 114 |
| Yasuo | mana | level 1 | 100 + 0 | 0 / 0 | 100 / 100 |
| Yasuo | armor | level 15 | 40 + 5.2 | 40 / 112 | 40 / 112.8 |
| Yone | moveSpeed | level 1 | 345 + 0 | 355 / 355 | 345 / 345 |
| Yone | armor | level 15 | 37 + 4 | 37 / 97 | 37 / 93 |
| Yunara | hp | level 1 | 600 + 95 | 630 / 2422 | 600 / 1930 |
| Yunara | mana | level 15 | 345 + 25 | 345 / 807 | 345 / 695 |
| Yunara | armor | level 15 | 35 + 4 | 35 / 98 | 35 / 91 |
| Yunara | mr | level 15 | 30 + 2 | 30 / 49 | 30 / 58 |
| Yunara | hpRegen | level 15 | 6 + 1 | 6 / 13 | 6 / 20 |
| Yunara | manaRegen | level 15 | 9 + 1 | 9 / 18 | 9 / 23 |
| Yuumi | ad | level 15 | 50 + 3 | 50 / 100 | 50 / 92 |
| Yuumi | mana | level 15 | 435 + 37 | 435 / 1121 | 435 / 953 |
| Yuumi | armor | level 15 | 40 + 3 | 40 / 94 | 40 / 82 |
| Yuumi | mr | level 15 | 30 + 1 | 30 / 46 | 30 / 44 |
| Yuumi | hpRegen | level 15 | 11 + 1 | 10 / 19 | 11 / 25 |
| Yuumi | manaRegen | level 15 | 15 + 1 | 15 / 33 | 15 / 29 |
| Zed | ad | level 15 | 64 + 4 | 64 / 127 | 64 / 120 |
| Zed | mana | level 1 | 200 + 0 | 0 / 0 | 200 / 200 |
| Zed | hpRegen | level 15 | 9 + 1 | 9 / 18 | 9 / 23 |
| Zed | manaRegen | level 1 | 50 + 0 | 0 / 0 | 50 / 50 |
| Zeri | mana | level 15 | 380 + 37 | 380 / 1080 | 380 / 898 |
| Zeri | moveSpeed | level 1 | 325 + 0 | 335 / 335 | 325 / 325 |
| Zeri | hpRegen | level 15 | 8 + 1 | 8 / 16 | 8 / 22 |
| Zeri | manaRegen | level 15 | 10 + 1 | 10 / 21 | 10 / 24 |
| Ziggs | ad | level 15 | 52 + 3 | 52 / 102 | 52 / 94 |
| Ziggs | mana | level 15 | 460 + 31 | 460 / 1034 | 460 / 894 |
| Ziggs | mr | level 15 | 36 + 1 | 36 / 52 | 36 / 50 |
| Ziggs | hpRegen | level 15 | 8 + 1 | 7 / 16 | 8 / 22 |
| Ziggs | manaRegen | level 15 | 16 + 1 | 16 / 28 | 16 / 30 |
| Zilean | hp | level 15 | 630 + 89 | 630 / 2310 | 630 / 1876 |
| Zilean | mana | level 15 | 460 + 37 | 460 / 1160 | 460 / 978 |
| Zilean | armor | level 15 | 45 + 4 | 45 / 105 | 45 / 101 |
| Zilean | mr | level 15 | 28 + 1 | 28 / 44 | 28 / 42 |
| Zilean | hpRegen | level 15 | 6 + 1 | 6 / 14 | 6 / 20 |
| Zilean | manaRegen | level 15 | 12 + 1 | 12 / 23 | 12 / 26 |
| Zyra | ad | level 15 | 54 + 3 | 54 / 103 | 54 / 96 |
| Zyra | mana | level 15 | 420 + 37 | 420 / 1120 | 420 / 938 |
| Zyra | armor | level 15 | 37 + 4 | 37 / 100 | 37 / 93 |
| Zyra | mr | level 15 | 36 + 2 | 36 / 57 | 36 / 64 |
| Zyra | hpRegen | level 15 | 6 + 1 | 6 / 14 | 6 / 20 |
| Zyra | manaRegen | level 15 | 14 + 1 | 14 / 25 | 14 / 28 |

## The game's stat growth curve

Share of the level-15 growth reached at each level, the same for every champion (measured on health; our model assumes a straight line).

| Level | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Game | 0.000 | 0.052 | 0.108 | 0.167 | 0.229 | 0.293 | 0.360 | 0.430 | 0.503 | 0.578 | 0.657 | 0.738 | 0.823 | 0.910 | 1.000 |
| Linear | 0.000 | 0.071 | 0.143 | 0.214 | 0.286 | 0.357 | 0.429 | 0.500 | 0.571 | 0.643 | 0.714 | 0.786 | 0.857 | 0.929 | 1.000 |
