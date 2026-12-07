# Game client ability tables vs ours (2026-12-07)

The game is the reference. gameOnly 71, match 1018, mismatch 267, skipped 155, statMismatch 11, textOnly 9, unpaired 100

## statMismatch

| Champion | Ability | Row | Game | Ours | Our field |
|---|---|---|---|---|---|
| Camille | R THEHEXTECHULTIMATUM | HP%Damage (%) (targetMaxHp in game, targetCurrentHp ours) | 15 / 20 / 25 | 15 / 20 / 25 | damage 'Hextech Ultimatum' targetCurrentHp ratio |
| Dr. Mundo | Q INFECTEDBONESAW | HP% Damage (%) (targetMaxHp in game, targetCurrentHp ours) | 20 / 23 / 26 / 29 | 20 / 23 / 26 / 29 | damage 'Infected Bonesaw' targetCurrentHp ratio |
| Graves | Q END OF THELINE | 2nd BonusAD Ratio (%) (bonusAd in game, ad ours) | 110 / 130 / 150 / 170 | 110 / 130 / 150 / 170 | damage 'Detonation' ad ratio by rank |
| Jinx | R SUPERMEGADEATHROCKET! | HP%Damage (%) (targetMaxHp in game, targetMissingHp ours) | 25 / 30 / 35 | 25 / 30 / 35 | damage 'Super Mega Death Rocket!' targetMissingHp ratio |
| Kayn | Q REAPINGSLASH | Bonus AD Ratio (%) (bonusAd in game, ad ours) | 60 / 65 / 70 / 75 | 60 / 65 / 70 / 75 | damage 'Reaping Slash main' ad ratio |
| Rek'Sai | R VOIDRUSH | Percent Health Damage (%) (targetMaxHp in game, targetMissingHp ours) | 15 / 17.5 / 20 | 15 / 17.5 / 20 | damage 'Void Rush' targetMissingHp ratio |
| Rek'Sai | R VOIDRUSH | PercentHealth Damage (%) (targetMaxHp in game, targetMissingHp ours) | 15 / 17.5 / 20 | 15 / 17.5 / 20 | damage 'Void Rush' targetMissingHp ratio |
| Sett | R THESHOWSTOPPER | HP%Damage (%) (targetMaxHp in game, ownBonusHp ours) | 35 / 45 / 55 | 35 / 45 / 55 | damage 'The Show Stopper' ownBonusHp ratio |
| Viego | R HEARTBREAKER | Target's missing Health (%) (targetMaxHp in game, targetMissingHp ours) | 14 / 17 / 20 | 14 / 17 / 20 | damage 'Missing Health' targetMissingHp ratio |
| Wukong | R CYCLONE | Maximum Health (%) (ownMaxHp in game, targetMaxHp ours) | 10 / 14 / 18 | 10 / 14 / 18 | damage 'Cyclone Max HP' targetMaxHp ratio |
| Yone | W SPIRITCLEAVE | Max HP Ratio (%) (ownMaxHp in game, targetMaxHp ours) | 9 / 10 / 11 / 12 | 9 / 10 / 11 / 12 | damage 'Spirit Cleave' targetMaxHp ratio |

## mismatch

| Champion | Ability | Row | Game | Ours | Our field |
|---|---|---|---|---|---|
| Aatrox | R WORLD ENDER | Heal (%) | 25 / 35 / 45 | 30 / 40 / 50 | steroid ad.pct |
| Akali | E SHURIKENFLIP | Cooldown | 15 / 13 / 11 / 9 | 15 / 15 / 15 / 15 | cooldowns |
| Akali | E SHURIKENFLIP | Second Damage | 60 / 125 / 190 / 255 | 70 / 120 / 170 / 220 | damage 'Shuriken Flip - Dash' base |
| Akali | R PERFECTEXECUTION | Second Damage | 70 / 140 / 210 | 80 / 200 / 320 | damage 'Perfect Execution - Dash' base |
| Akshan | Q AVENGERANG | Minion Damage (%) | 50 / 60 / 70 / 80 | 70 | damage 'Avengerang' bonusAd ratio |
| Alistar | Q PULVERIZE | Cooldown | 13.5 / 12 / 10.5 / 9 | 14 / 12 / 10 / 9 | cooldowns |
| Alistar | W HEADBUTT | Cooldown | 13.5 / 12 / 10.5 / 9 | 14 / 12 / 11 / 9 | cooldowns |
| Alistar | E TRAMPLE | Cooldown | 11.5 / 11 / 10.5 / 10 | 12 / 11 / 11 / 10 | cooldowns |
| Ambessa | E LACERATE | Cooldown | 12 / 11 / 10 / 9 | 11 / 10 / 9 / 8 | cooldowns |
| Ambessa | E LACERATE | AD (%) | 50 / 55 / 60 / 65 | 50 / 60 / 70 / 80 | damage 'Lacerate' bonusAd ratio |
| Amumu | Q BANDAGETOSS | Charge Time | 13 / 12.5 / 12 / 11.5 | 13 / 12 / 12 / 11 | cooldowns |
| Annie | E MOLTENSHIELD | MS (%) | 25 / 30 / 35 / 40 | 25 / 30 / 33 / 40 | steroid moveSpeed.pct |
| Annie | R SUMMON:TIBBERS | On-hit Damage | 70 / 100 / 130 | 110 / 150 / 190 | damage 'Tibbers Pounce' base |
| Ashe | Q RANGER'SFOCUS | AD (%) | 115 / 120 / 125 / 130 | 125 | damage 'Ranger's Focus Flurry (Rank3)' ad ratio |
| Ashe | W VOLLEY | Base Damage | 70 / 110 / 150 / 190 | 150 | damage 'Volley Arrow (Rank3)' base |
| Ashe | W VOLLEY | Arrows | 5 / 7 / 9 / 11 | 15 / 12 / 9 / 6 | cooldowns |
| Aurelion Sol | W ASTRALFLIGHT | Cooldown | 18 / 17 / 16 / 15 | 17 / 16 / 15 / 14 | cooldowns |
| Aurelion Sol | R FALLINGSTAR/THESKIESDESCEND | Cooldown | 85 / 80 / 75 | 80 / 75 / 70 | cooldowns |
| Aurora | Q TWOFOLDHEX | Cooldown | 8 / 7.5 / 7 / 6.5 | 8 / 7 / 7 / 6 | cooldowns |
| Bard | W CARETAKER'SSHRINE | Cooldown | 15 / 14.5 / 14 / 13.5 | 15 / 15 / 15 / 15 | cooldowns |
| Bard | E MAGICALJOURNEY | Cooldown | 19 / 17.5 / 16 / 14.5 | 19 / 17 / 16 / 14 | cooldowns |
| Blitzcrank | E POWERFIST | Crit Damage (%) | 180 / 200 / 220 / 240 | 180 | damage 'Power Fist' ad ratio |
| Brand | Q SEAR | Cooldown | 7.5 / 7 / 6.5 / 6 | 7 / 7 / 6 / 6 | cooldowns |
| Brand | W PILLAROFFLAME | Cooldown | 9.5 / 9 / 8.5 / 8 | 10 / 9 / 9 / 8 | cooldowns |
| Brand | R PYROCLASM | Slow (%) | 30 / 40 / 50 | 30 | damage 'Pyroclasm' ap ratio |
| Braum | R GLACIALFISSURE | Slow (%) | 40 / 50 / 60 | 60 | damage 'Glacial Fissure' ap ratio |
| Cho'Gath | E VORPALSPIKES | Slow (%) | 30 / 35 / 40 / 45 | 30 | damage 'Vorpal Spikes flat' ap ratio |
| Cho'Gath | R FEAST | Base Damage | 300 / 450 / 600 | 300 | damage 'Feast' base |
| Cho'Gath | R FEAST | AttackRange | 4.7 / 6.2 / 7.7 | 10 | damage 'Feast' ownBonusHp ratio |
| Corki | Q PHOSPHORUSBOMB | Base Damage | 60 / 120 / 180 / 240 | 60 / 120 / 185 / 240 | damage 'Phosphorus Bomb' base |
| Corki | E GATLINGGUN | Base Damage | 80 / 140 / 200 / 260 | 100 / 160 / 220 / 280 | damage 'Gatling Gun' base |
| Corki | E GATLINGGUN | Resists Reduction | 12 / 14 / 16 / 18 | 12 / 12 / 12 / 12 | cooldowns |
| Darius | Q DECIMATE | Cooldown | 9.5 / 8 / 6.5 / 5 | 9 / 8 / 6 / 5 | cooldowns |
| Darius | E APPREHEND | ARPen (%) | 15 / 22 / 29 / 36 | 18 / 16 / 14 / 12 | cooldowns |
| Diana | W PALECASCADE | Cooldown | 13 / 11.5 / 10 / 8.5 | 13 / 12 / 10 / 9 | cooldowns |
| Dr. Mundo | W HEART ZAPPER | Heal (%) | 30 / 35 / 40 / 45 | 20 / 40 / 60 / 80 | damage 'Heart Zapper - Detonation' base |
| Dr. Mundo | E BLUNTFORCETRAUMA | Cooldown | 8 / 7.5 / 7 / 6.5 | 8 / 7 / 7 / 6 | cooldowns |
| Dr. Mundo | E BLUNTFORCETRAUMA | Bonus AD | 30 / 40 / 50 / 60 | 5 / 20 / 35 / 50 | damage 'Blunt Force Trauma - Empowered Attack' base |
| Dr. Mundo | R MAXIMUMDOSAGE | HP (%) | 25 / 30 / 35 | 15 / 35 / 55 | defensiv heal ownMaxHp ratio |
| Draven | Q SPINNING AXE | Bonus ADRatio (%) | 90 / 100 / 110 / 120 | 80 / 90 / 100 / 110 | damage 'Spinning Axe' bonusAd ratio |
| Draven | E STANDASIDE | Slow (%) | 25 / 30 / 35 / 40 | 50 | damage 'Stand Aside' ad ratio |
| Ekko | Q TIMEWINDER | Cooldown | 8 / 7.5 / 7 / 6.5 | 8 / 7 / 7 / 6 | cooldowns |
| Ekko | Q TIMEWINDER | First Damage | 90 / 110 / 130 / 150 | 160 / 215 / 270 / 325 | damage 'Timewinder' base |
| Ekko | Q TIMEWINDER | Slow (%) | 30 / 40 / 50 / 60 | 90 | damage 'Timewinder' ap ratio |
| Ekko | E PHASEDIVE | Cooldown | 9.5 / 8.5 / 7.5 / 6.5 | 9 / 8 / 8 / 7 | cooldowns |
| Evelynn | Q HATESPIKE | Minion Damage (%) | 40 / 50 / 60 / 70 | 40 / 47.5 / 55 / 62.5 | damage 'Hate Spike' base |
| Evelynn | W ALLURE | MR Reduction (%) | 20 / 24 / 28 / 32 | 14 / 13 / 12 / 11 | cooldowns |
| Ezreal | W ESSENCEFLUX | Mana Regen | 60 / 70 / 80 / 90 | 75 / 80 / 85 / 90 | damage 'Essence Flux Detonation' ap ratio |
| Ezreal | E ARCANESHIFT | Cooldown | 24 / 20.5 / 17 / 13.5 | 24 / 21 / 17 / 14 | cooldowns |
| Fiddlesticks | Q TERRIFY | Cooldown | 13.5 / 13 / 12.5 / 12 | 13 / 13 / 12 / 12 | cooldowns |
| Fiddlesticks | W BOUNTIFULHARVEST | Base Damage | 60 / 90 / 120 / 150 | 120 / 180 / 240 / 300 | damage 'Bountiful Harvest channel' base |
| Fiddlesticks | W BOUNTIFULHARVEST | Heal (%) | 40 / 45 / 50 / 55 | 60 | damage 'Bountiful Harvest channel' ap ratio |
| Fiddlesticks | W BOUNTIFULHARVEST | BonusDamage (%) | 10 / 11.5 / 13 / 14.5 | 10 | damage 'Bountiful Harvest missing health' targetMissingHp ratio |
| Fiddlesticks | E REAP | Slow (%) | 35 / 40 / 45 / 50 | 50 | damage 'Reap' ap ratio |
| Fizz | Q URCHINSTRIKE | Cooldown | 8 / 7.5 / 7 / 6.5 | 8 / 7 / 7 / 6 | cooldowns |
| Fizz | W RENDINGWAVE | Cooldown | 10 / 9.5 / 9 / 8.5 | 10 / 9 / 9 / 8 | cooldowns |
| Fizz | E PLAYFUL/TRICKSTER | Slow (%) | 40 / 45 / 50 / 55 | 80 | damage 'Playful Splash' ap ratio |
| Galio | Q WINDS OF WAR | Cooldown | 11.5 / 10 / 8.5 / 7 | 11 / 10 / 8 / 7 | cooldowns |
| Galio | W SHIELD OFDURAND | MagicDamage Reduction (%) | 25 / 30 / 35 / 40 | 55 | damage 'Shield Release' ap ratio |
| Galio | W SHIELD OFDURAND | Physical Damage Reduction (%) | 12.5 / 15 / 17.5 / 20 | 18 / 17 / 16 / 15 | cooldowns |
| Galio | W SHIELD OFDURAND | Shield (%) | 8 / 12 / 16 / 20 | 18 / 17 / 16 / 15 | cooldowns |
| Garen | Q DECISIVESTRIKE | Cooldown | 9 / 8.5 / 8 / 7.5 | 9 / 8 / 8 / 7 | cooldowns |
| Gnar | Q BOOMERANGTHROW | Slow (%) | 20 / 25 / 30 / 35 | 16 / 14 / 12 / 10 | cooldowns |
| Gragas | Q BARRELROLL | Slow (%) | 30 / 35 / 40 / 45 | 70 | damage 'Barrel Roll' ap ratio |
| Gwen | Q SNIP SNIP! | Cooldown | 6.5 / 5.5 / 4.5 / 3.5 | 6 / 5 / 4 / 3 | cooldowns |
| Gwen | E SKIP'NSLASH | Cooldown | 13.5 / 12 / 10.5 / 9 | 13 / 12 / 10 / 9 | cooldowns |
| Gwen | R NEEDLEWORK | Slow (%) | 35 / 40 / 45 | 40 | damage 'Needlework third cast' ap ratio |
| Hecarim | Q RAMPAGE | Cooldown | 4.5 / 4 / 3.5 / 3 | 5 / 4 / 4 / 3 | cooldowns |
| Heimerdinger | W HEXTECHMICRO-ROCKETS | Cooldown | 10 / 9 / 8 / 7 | 9 / 8 / 7 / 6 | cooldowns |
| Heimerdinger | W HEXTECHMICRO-ROCKETS | BaseDamage | 60 / 85 / 110 / 135 | 108 / 153 / 198 / 243 | damage 'Micro-Rockets' base |
| Heimerdinger | R UPGRADE!!! | Cooldown | 80 / 70 / 60 | 75 / 66 / 56 | cooldowns |
| Hwei | Q SUBJECT:DISASTER | Time MoltenFissurelDamage Over | 20 / 40 / 60 / 80 | 20 / 35 / 50 / 65 | damage 'Molten Fissure' base |
| Hwei | W SUBJECT:SERENITY | Movement Speed Fleeting Current/Bonus (%) | 30 / 32 / 35 / 37 | 20 / 30 / 40 / 50 | damage 'Stirring Lights' base |
| Hwei | W SUBJECT:SERENITY | Pool of Reflection/Base Shield | 50 / 70 / 90 / 110 | 98 / 118 / 138 / 158 | defensiv shield.base |
| Hwei | W SUBJECT:SERENITY | Stirring LightslMana Regen | 45 / 50 / 55 / 60 | 60 | defensiv shield ap ratio |
| Hwei | E SUBJECT:TORMENT | CrushingMaw|Slow (%) | 40 / 50 / 60 / 70 | 60 | damage 'Crushing Maw' ap ratio |
| Irelia | Q BLADESURGE | Heal (%) | 11 / 13 / 15 / 17 | 11 | defensiv heal ad ratio |
| Janna | W ZEPHYR | Cooldown | 9 / 8.5 / 8 / 7.5 | 9 / 8 / 8 / 7 | cooldowns |
| Jarvan IV | Q DRAGONSTRIKE | Armor Reduction (%) | 10 / 15 / 20 / 25 | 9 / 8 / 7 / 6 | cooldowns |
| Jarvan IV | E DEMACIANSTANDARD | Cooldown | 11 / 10.5 / 10 / 9.5 | 11 / 11 / 10 / 9 | cooldowns |
| Jarvan IV | E DEMACIANSTANDARD | AS (%) | 25 / 30 / 35 / 40 | 25 / 30 / 33 / 40 | steroid attackSpeed.pct |
| Jarvan IV | E DEMACIANSTANDARD | Active:AS bonus (%) | 30 / 35 / 40 / 45 | 25 / 30 / 33 / 40 | steroid attackSpeed.pct |
| Jax | Q LEAPSTRIKE | Cooldown | 7.5 / 7 / 6.5 / 6 | 8 / 7 / 7 / 6 | cooldowns |
| Jax | E COUNTERSTRIKE | Cooldown | 12.5 / 11 / 9.5 / 8 | 12 / 11 / 9 / 8 | cooldowns |
| Jax | R GRANDMASTER-AT-ARMS | Armor | 15 / 20 / 25 | 18 / 30 / 42 | steroid mr.flat |
| Jhin | Q DANCINGGRENADE | Cooldown | 6.5 / 6 / 5.5 / 5 | 7 / 6 / 6 / 5 | cooldowns |
| Jinx | Q SWITCHEROO! | Attack Range | 80 / 95 / 110 / 125 | 112 | damage 'Switcheroo! Fishbones' ad ratio |
| Kai'Sa | R KILLERINSTINCT | AD (%) | 80 / 120 / 160 | 100 | defensiv shield ap ratio |
| Kalista | Q PIERCE | Cooldown | 8 / 7.5 / 7 / 6.5 | 8 / 7 / 7 / 6 | cooldowns |
| Kalista | W SENTINEL | Recharge Time | 45 / 40 / 35 / 30 | 20 / 20 / 20 / 20 | cooldowns |
| Kalista | E REND | Slow (%) | 15 / 25 / 35 / 45 | 12 / 22 / 32 / 42 | damage 'Rend Per Additional Spear' base |
| Kalista | E REND | Mana Regen | 12 / 18 / 24 / 30 | 12 / 22 / 32 / 42 | damage 'Rend Per Additional Spear' base |
| Karma | Q INNERFLAME | Slow (%) | 42.5 / 45 / 47.5 / 50 | 50 | damage 'Mantra Inner Flame Explosion' ap ratio |
| Kassadin | R RIFTWALK | Cooldown | 5 / 3.5 / 2 | 5 / 4 / 2 | cooldowns |
| Katarina | W PREPARATION | MS (%) | 50 / 60 / 70 / 80 | 50 | steroid moveSpeed.pct |
| Kayle | Q RADIANTBLAST | Slow (%) | 26 / 34 / 42 / 50 | 50 | damage 'Radiant Blast' ap ratio |
| Kayle | E STARFIRESPELLBLADE | Cooldown | 8 / 7.5 / 7 / 6.5 | 8 / 7 / 7 / 6 | cooldowns |
| Kayn | Q REAPINGSLASH | Cooldown | 6.5 / 6 / 5.5 / 5 | 5 / 4 / 4 / 3 | cooldowns |
| Kayn | W BLADE'SREACH | Cooldown | 12 / 11 / 10 / 9 | 9 / 8 / 7 / 6 | cooldowns |
| Kayn | E SHADOWSTEP | Duration | 5 / 5.5 / 6 / 6.5 | 6 / 6 / 6 / 6 | cooldowns |
| Kayn | R UMBRALTRESPASS | Cooldown | 80 / 70 / 60 | 59 / 52 / 44 | cooldowns |
| Kennen | W ELECTRICALSURGE | BonusAD Ratio (%) | 70 / 80 / 90 / 100 | 100 | damage 'Electrical Surge Passive' bonusAd ratio |
| Kennen | E LIGHTNINGRUSH | Cooldown | 7.5 / 7 / 6.5 / 6 | 8 / 7 / 6 / 6 | cooldowns |
| Kha'Zix | Q TASTETHEIRFEAR | Cooldown | 5 / 4.5 / 4 / 3.5 | 5 / 4 / 4 / 3 | cooldowns |
| Kog'Maw | E VOIDOOZE | Slow (%) | 45 / 50 / 55 / 60 | 55 | damage 'Void Ooze' ap ratio |
| Kog'Maw | R LIVINGARTILLERY | Cooldown | 2 / 1.5 / 1 | 2 / 1 / 1 | cooldowns |
| Kog'Maw | R LIVINGARTILLERY | EmpoweredDamage | 160 / 240 / 320 | 200 / 280 / 360 | damage 'Acid Shot (low health)' base |
| Lee Sin | W SAFEGUARD | Cooldown | 15 / 14.5 / 14 / 13.5 | 15 / 14 / 14 / 13 | cooldowns |
| Lee Sin | E TEMPEST | Slow (%) | 30 / 40 / 50 / 60 | 35 / 70 / 105 / 140 | damage 'Tempest' base |
| Lee Sin | R DRAGON'SRAGE | HP%Damage (%) | 12 / 15 / 18 | 10 / 13 / 16 | damage 'Dragon's Rage collision' targetMaxHp ratio |
| Lillia | Q BLOOMINGBLOWS | Cooldown | 5.5 / 5 / 4.5 / 4 | 6 / 5 / 5 / 4 | cooldowns |
| Lissandra | W RINGOFFROST | Cooldown | 11 / 10 / 9 / 8 | 10 / 9 / 8 / 7 | cooldowns |
| Lissandra | E GLACIALPATH | Cooldown | 20 / 17 / 14 / 11 | 19 / 16 / 13 / 10 | cooldowns |
| Lissandra | R FROZENTOMB | Cooldown | 80 / 70 / 60 | 75 / 66 / 57 | cooldowns |
| Lissandra | R FROZENTOMB | Slow (%) | 30 / 45 / 60 | 40 | defensiv heal ap ratio |
| Lucian | Q PIERCINGLIGHT | Cooldown | 9.5 / 8 / 6.5 / 5 | 9 / 8 / 6 / 5 | cooldowns |
| Lucian | W ARDENTBLAZE | Cooldown | 13 / 11.5 / 10 / 8.5 | 13 / 11 / 10 / 8 | cooldowns |
| Lucian | W ARDENTBLAZE | MS | 65 / 70 / 75 / 80 | 90 | damage 'Ardent Blaze' ap ratio |
| Lucian | E RELENTLESSPURSUIT | Cooldown | 20.5 / 18 / 15.5 / 13 | 21 / 18 / 16 / 13 | cooldowns |
| Lulu | W WHIMSY | AS Duration | 3.5 / 4 / 4.5 / 5 | 5 | steroid moveSpeed.pct |
| Lux | E LUCENTSINGULARITY | Cooldown | 9.5 / 9 / 8.5 / 8 | 10 / 9 / 9 / 8 | cooldowns |
| Lux | E LUCENTSINGULARITY | Slow (%) | 30 / 35 / 40 / 45 | 55 | damage 'Lucent Singularity' ap ratio |
| Malphite | Q SEISMICSHARD | Slow (%) | 20 / 25 / 30 / 35 | 45 | damage 'Seismic Shard' ap ratio |
| Malphite | W THUNDERCLAP | Armor (%) | 25 / 30 / 35 / 40 | 20 / 30 / 40 / 50 | damage 'Thunderclap cone attacks' base |
| Malphite | E GROUND SLAM | AS Reduction (%) | 35 / 40 / 45 / 50 | 45 | damage 'Ground Slam' armor ratio |
| Malphite | R UNSTOPPABLEFORCE | Cooldown | 85 / 80 / 75 | 75 / 70 / 65 | cooldowns |
| Mel | Q RADIANTVOLLEY | Explosion Count | 7 / 8 / 9 / 10 | 9 / 8 / 7 / 6 | cooldowns |
| Mel | Q RADIANTVOLLEY | Detonation damage | 77 / 112 / 153 / 200 | 91 / 128 / 171 / 220 | damage 'Radiant Volley total' base |
| Mel | W REBUTTAL | Reflected Damage (%) | 40 / 45 / 50 / 55 | 38 / 36 / 34 / 32 | cooldowns |
| Mel | E SOLARSNARE | Cooldown | 11.5 / 11 / 10.5 / 10 | 12 / 11 / 11 / 10 | cooldowns |
| Mel | R GOLDENECLIPSE | Overwhelm StackDamage | 3 / 4 / 5 | 4 / 7 / 10 | damage 'Golden Eclipse per stack' base |
| Milio | Q ULTRAMEGAFIREKICK | Slow (%) | 40 / 45 / 50 / 55 | 80 | damage 'Ultra Mega Fire Kick' ap ratio |
| Milio | W COZYCAMPFIRE | Cooldown | 24 / 22 / 20 / 18 | 22 / 20 / 19 / 17 | cooldowns |
| Milio | W COZYCAMPFIRE | Range (%) | 9 / 11 / 13 / 15 | 15 | defensiv heal ap ratio |
| Milio | W COZYCAMPFIRE | Heal | 70 / 95 / 120 / 145 | 80 / 100 / 120 / 140 | defensiv heal.base |
| Milio | E WARMHUGS | Charge Time | 16 / 15 / 14 / 13 | 10 / 13 / 16 / 19 | steroid moveSpeed.pct |
| Miss Fortune | E MAKEITRAIN | Cooldown | 14.5 / 13 / 11.5 / 10 | 15 / 13 / 11 / 10 | cooldowns |
| Miss Fortune | E MAKEITRAIN | AP (%) | 10 / 11 / 12 / 13 | 10 | damage 'Make it Rain' ap ratio |
| Miss Fortune | R BULLETTIME | Waves | 12 / 14 / 16 | 20 | damage 'Bullet Time' ap ratio |
| Mordekaiser | W INDESTRUCTIBLE | Heal (%) | 35 / 38 / 40 / 42 | 35 | defensiv shield damageDealt ratio |
| Nami | E TIDECALLER'SBLESSING | Slow (%) | 15 / 20 / 25 / 30 | 20 | damage 'Tidecaller's Blessing' ap ratio |
| Nami | R TIDALWAVE | Slow (%) | 50 / 60 / 70 | 60 | damage 'Tidal Wave' ap ratio |
| Nasus | E SPIRITFIRE | ArmorReduction (%) | 20 / 25 / 30 / 35 | 11 / 22 / 33 / 44 | damage 'Spirit Fire Burn' base |
| Nautilus | W TITAN'SWRATH | Max HP Ratio (%) | 11 / 12 / 13 / 14 | 11 | defensiv shield ownMaxHp ratio |
| Nautilus | E RIPTIDE | Cooldown | 6.5 / 6 / 5.5 / 5 | 7 / 6 / 6 / 5 | cooldowns |
| Nautilus | E RIPTIDE | Slow (%) | 35 / 40 / 45 / 50 | 50 | damage 'Riptide' ap ratio |
| Nocturne | W SHROUDOFDARKNESS | Slow (%) | 20 / 25 / 30 / 35 | 35 / 40 / 45 / 50 | steroid attackSpeed.pct |
| Norra | Q MEMORYSURGE | Cooldown | 7.5 / 6.5 / 5.5 / 4.5 | 7 / 6 / 5 / 4 | cooldowns |
| Norra | E THREADSOFHOMECOMING | Cooldown | 12 / 10.5 / 9 / 7.5 | 12 / 10 / 9 / 7 | cooldowns |
| Norra | R PORTALPALOOZA! | Cooldown | 105 / 95 / 85 | 105 / 95 / 95 | cooldowns |
| Nunu & Willump | R ABSOLUTEZERO | HP (%) | 35 / 45 / 55 | 50 | damage 'Absolute Zero (instant)' ap ratio |
| Nunu & Willump | R ABSOLUTEZERO | Min.Damage | 180 / 240 / 300 | 180 | damage 'Absolute Zero (instant)' base |
| Olaf | R RAGNAROK | MS (%) | 20 / 45 / 70 | 60 / 55 / 50 | cooldowns |
| Orianna | Q COMMAND:ATTACK | Cooldown | 7.5 / 6 / 4.5 / 3 | 7 / 6 / 4 / 3 | cooldowns |
| Orianna | W COMMAND:DISSONANCE | BaseDamage | 60 / 110 / 160 / 210 | 60 / 100 / 140 / 180 | damage 'Command: Dissonance' base |
| Ornn | Q VOLCANICRUPTURE | Cooldown | 9 / 8.5 / 8 / 7.5 | 9 / 9 / 8 / 8 | cooldowns |
| Ornn | W BELLOWSBREATH | Cooldown | 11.5 / 11 / 10.5 / 10 | 12 / 11 / 11 / 10 | cooldowns |
| Ornn | R CALLOFTHEFORGEGOD | Slow | 40 / 50 / 60 | 90 / 80 / 70 | cooldowns |
| Pantheon | Q COMETSPEAR | Cooldown | 8.5 / 8 / 7.5 / 7 | 9 / 8 / 8 / 7 | cooldowns |
| Poppy | W STEADFASTPRESENCE | Cooldown | 19 / 16.5 / 14 / 11.5 | 19 / 16 / 14 / 11 | cooldowns |
| Pyke | W GHOSTWATERDIVE | Cooldown | 10.5 / 10 / 9.5 / 9 | 11 / 10 / 10 / 9 | cooldowns |
| Pyke | E PHANTOMUNDERTOW | Cooldown | 11 / 10.5 / 10 / 9.5 | 11 / 11 / 10 / 10 | cooldowns |
| Rammus | Q POWERBALL | Slow (%) | 40 / 50 / 60 / 70 | 100 | damage 'Powerball Collision' ap ratio |
| Rammus | W DEFENSIVEBALLCURL | Armor (%) | 30 / 40 / 50 / 60 | 30 | steroid armor.flat |
| Rammus | W DEFENSIVEBALLCURL | MagicResist (%) | 35 / 40 / 45 / 50 | 30 | steroid armor.flat |
| Rammus | E FRENZYINGTAUNT | Cooldown | 13.5 / 13 / 12.5 / 12 | 14 / 13 / 13 / 12 | cooldowns |
| Rammus | R SOARINGSLAM | Slow (%) | 50 / 60 / 70 | 50 | damage 'Soaring Slam (initial)' ap ratio |
| Rek'Sai | Q QUEEN'SWRATH | Cooldown | 4 / 3.5 / 3 / 2.5 | 3 / 3 / 3 / 3 | cooldowns |
| Rek'Sai | E TUNNEL | Tunnel UselCooldown | 6 / 5 / 4 / 3 | 6 / 6 / 6 / 6 | cooldowns |
| Rell | W FERROMANCY:CRASHDOWN | MS | 20 / 25 / 30 / 35 | 35 | damage 'Mount Up Empowered Auto' ap ratio |
| Renekton | Q CULLTHEMEEK | Max Heal Per Cast | 50 / 85 / 120 / 155 | 48 / 72 / 96 / 120 | defensiv heal.base |
| Renekton | E SLICEANDDICE | Cooldown | 14.5 / 13 / 11.5 / 10 | 14 / 13 / 11 / 10 | cooldowns |
| Renekton | R DOMINUS | HP | 300 / 575 / 850 | 300 / 575 / 750 | steroid hp.flat |
| Rengar | Q SAVAGERY | Cooldown | 5.5 / 5 / 4.5 / 4 | 6 / 5 / 4 / 4 | cooldowns |
| Rengar | E BOLASTRIKE | Slow (%) | 30 / 50 / 70 / 90 | 70 | damage 'Bola Strike Ferocity' bonusAd ratio |
| Riven | Q BROKENWINGS | AD (%) | 55 / 60 / 65 / 70 | 70 | damage 'Broken Wings' ad ratio |
| Riven | W KIBURST | Cooldown | 8.5 / 8 / 7.5 / 7 | 9 / 8 / 8 / 7 | cooldowns |
| Rumble | W SCRAPSHIELD | MS | 30 / 37.5 / 45 / 52.5 | 30 / 35 / 40 / 45 | steroid moveSpeed.pct |
| Rumble | E ELECTROHARPOON | Slow (%) | 45 / 52.5 / 60 / 67.5 | 50 | damage 'Electro-Harpoon' ap ratio |
| Ryze | E SPELLFLUX | Cooldown | 3.3 / 3 / 2.8 / 2.5 | 3 / 3 / 3 / 2 | cooldowns |
| Ryze | R REALMWARP | FluxDamage (%) | 50 / 75 / 100 | 110 / 95 / 80 | cooldowns |
| Samira | Q FLAIR | Cooldown | 6.5 / 5 / 3.5 / 2 | 7 / 5 / 4 / 2 | cooldowns |
| Sett | Q KNUCKLEDOWN | Cooldown | 9.5 / 8 / 6.5 / 5 | 10 / 8 / 7 / 5 | cooldowns |
| Sett | W HAYMAKER | Cooldown | 16 / 14.5 / 13 / 11.5 | 16 / 15 / 13 / 12 | cooldowns |
| Sett | E FACEBREAKER | Cooldown | 13 / 11.5 / 10 / 8.5 | 13 / 12 / 10 / 9 | cooldowns |
| Shen | Q TWILIGHTASSAULT | Max HP Ratio (%) | 3 / 3.5 / 4 / 4.5 | 3 | damage 'Twilight Assault (normal)' targetMaxHp ratio |
| Shen | Q TWILIGHTASSAULT | Enhanced HP% (%) | 5.5 / 6 / 6.5 / 7 | 5.5 | damage 'Twilight Assault (empowered)' targetMaxHp ratio |
| Shen | Q TWILIGHTASSAULT | Slow (%) | 15 / 20 / 25 / 30 | 12 / 12 / 12 / 12 | damage 'Twilight Assault (empowered)' base |
| Shyvana | R DRAGON'SDESCENT | Fury Regen | 1 / 1.5 / 2 | 1 / 1 / 1 | cooldowns |
| Singed | W MEGAADHESIVE | Slow (%) | 35 / 40 / 45 / 50 | 25 | damage 'Mega Adhesive' ap ratio |
| Singed | W MEGAADHESIVE | BaseDamage | 50 / 70 / 90 / 110 | 50 / 70 / 90 / 100 | damage 'Mega Adhesive' base |
| Sion | Q DECIMATINGSMASH | BaseAD Ratio (%) | 45 / 55 / 65 / 75 | 45 | damage 'Decimating Smash (short charge)' ad ratio |
| Sion | Q DECIMATINGSMASH | 2ndAD Ratio (%) | 135 / 165 / 195 / 225 | 135 | damage 'Decimating Smash (full charge)' ad ratio |
| Sion | W SOULFURNACE | Health (%) | 10 / 12 / 14 / 16 | 14 / 13 / 12 / 11 | cooldowns |
| Sion | W SOULFURNACE | HP% Damage (%) | 10 / 11 / 12 / 13 | 10 | damage 'Soul Furnace detonate' enemyMaxHp ratio |
| Sion | E ROAROF THESLAYER | Slow (%) | 50 / 55 / 60 / 65 | 55 | damage 'Roar of the Slayer' ap ratio |
| Sion | R UNSTOPPABLEONSLAUGHT | Max.Damage | 400 / 800 / 1.2 | 400 / 800 / 1200 | damage 'Unstoppable Onslaught (full charge)' base |
| Sivir | Q BOOMERANGBLADE | Cooldown | 9.5 / 9 / 8.5 / 8 | 10 / 9 / 9 / 8 | cooldowns |
| Sivir | W RICOCHET | AD (%) | 30 / 35 / 40 / 45 | 37.5 / 40 / 42.5 / 45 | damage 'Ricochet Bounce' ad ratio |
| Sivir | R ON THE HUNT | Duration | 8 / 10 / 12 | 15 / 20 / 25 | steroid moveSpeed.pct |
| Skarner | Q SHATTEREDEARTH | Cooldown | 6.8 / 5.5 / 4.3 / 3 | 7 / 5 / 4 / 3 | cooldowns |
| Smolder | Q SUPERSCORCHERBREATH | Cooldown | 5.5 / 5 / 4.5 / 4 | 5 / 5 / 4 / 4 | cooldowns |
| Sona | E SONGOFCELERITY | MS (%) | 10 / 11 / 12 / 13 | 14 / 14 / 14 / 14 | cooldowns |
| Sona | R CRESCENDO | Slow (%) | 25 / 30 / 35 | 35 / 60 / 85 | damage 'Crescendo' base |
| Swain | W VISIONOFEMPIRE | Slow (%) | 30 / 40 / 50 / 60 | 55 | damage 'Vision of Empire' ap ratio |
| Sylas | Q CHAIN LASH | Slow (%) | 15 / 20 / 25 / 30 | 40 | damage 'Chain Lash' ap ratio |
| Syndra | Q DARKSPHERE | Cooldown | 7 / 6.5 / 6 / 5.5 | 7 / 7 / 6 / 5 | cooldowns |
| Syndra | R UNLEASHEDPOWER | BaseDamage | 60 / 110 / 160 | 60 / 110 / 165 | damage 'Unleashed Power' base |
| Taliyah | Q THREADEDVOLLEY | Slow (%) | 25 / 30 / 35 / 40 | 50 | damage 'Threaded Volley Normal' ap ratio |
| Taliyah | W SEISMICSHOVE | Cooldown | 14 / 12 / 10 / 8 | 13 / 11 / 9 / 7 | cooldowns |
| Taliyah | R WEAVER'SWALL | Cooldown | 100 / 90 / 80 | 94 / 85 / 75 | cooldowns |
| Talon | Q NOXIANDIPLOMACY | Cooldown | 7 / 6.5 / 6 / 5.5 | 7 / 6 / 6 / 5 | cooldowns |
| Talon | Q NOXIANDIPLOMACY | BaseDamage | 113 / 150 / 188 / 225 | 98 / 135 / 173 / 210 | damage 'Noxian Diplomacy (close)' base |
| Talon | W RAKE | Cooldown | 8 / 7.5 / 7 / 6.5 | 8 / 7 / 7 / 6 | cooldowns |
| Talon | W RAKE | Slow (%) | 40 / 45 / 50 / 55 | 50 | damage 'Rake (outgoing)' bonusAd ratio |
| Teemo | R NOXIOUS TRAP | Slow (%) | 30 / 40 / 50 | 50 | damage 'Noxious Trap' ap ratio |
| Teemo | R NOXIOUS TRAP | Recharge CD | 30 / 25 / 20 | 50 | damage 'Noxious Trap' ap ratio |
| Thresh | R THE BOX | Base Damage | 250 / 400 / 550 | 250 / 400 / 500 | damage 'The Box' base |
| Tristana | E EXPLOSIVECHARGE | PassiveDamage | 60 / 90 / 120 / 150 | 80 / 100 / 120 / 140 | damage 'Explosive Charge (Active)' base |
| Tristana | E EXPLOSIVECHARGE | Active Damage | 80 / 110 / 140 / 170 | 80 / 100 / 120 / 140 | damage 'Explosive Charge (Active)' base |
| Tryndamere | R UNDYING RAGE | Fury Regen | 50 / 75 / 100 | 90 / 80 / 70 | cooldowns |
| Twisted Fate | W PICKACARD | Cooldown | 7 / 6.5 / 6 / 5.5 | 7 / 7 / 6 / 5 | cooldowns |
| Twisted Fate | W PICKACARD | Slow (%) | 35 / 40 / 45 / 50 | 50 | damage 'Gold Card' ap ratio |
| Twisted Fate | W PICKACARD | Mana Regen | 60 / 90 / 120 / 150 | 100 | damage 'Blue Card' ad ratio |
| Twitch | Q AMBUSH | Duration | 8 / 9 / 10 / 11 | 10 | steroid moveSpeed.pct |
| Urgot | Q CORROSIVECHARGE | Cooldown | 9.5 / 9 / 8.5 / 8 | 10 / 9 / 9 / 8 | cooldowns |
| Urgot | Q CORROSIVECHARGE | Slow (%) | 45 / 50 / 55 / 60 | 70 | damage 'Corrosive Charge' ad ratio |
| Urgot | W PURGE | Cooldown | 12 / 8 / 4 / 0.5 | 12 / 8 / 4 / 1 | cooldowns |
| Urgot | E DISDAIN | Cooldown | 14 / 13 / 12 / 11 | 15 / 14 / 13 / 12 | cooldowns |
| Varus | Q PIERCINGARROW | Max.Damage | 120 / 210 / 300 / 390 | 105 / 195 / 285 / 375 | damage 'Piercing Arrow (max)' base |
| Varus | W BLIGHTEDQUIVER | BaseDamage | 15 / 25 / 35 / 45 | 15 / 35 / 35 / 45 | damage 'Blighted Quiver on-hit' base |
| Vayne | R FINAL HOUR | Duration | 8 / 10 / 12 | 8 | steroid ad.durationS |
| Veigar | Q BALEFULSTRIKE | Cooldown | 5.5 / 5 / 4.5 / 4 | 6 / 5 / 5 / 4 | cooldowns |
| Vel'Koz | W VOIDRIFT | Charge Time | 16 / 15 / 14 / 13 | 20 | damage 'Void Rift Initial' ap ratio |
| Vex | E LOOMINGDARKNESS | Slow (%) | 30 / 35 / 40 / 45 | 40 / 45 / 50 / 55 | damage 'Looming Darkness' ap ratio |
| Vex | R SHADOWSURGE | Attack Range | 20 / 25 / 30 | 20 | damage 'Shadow Surge initial' ap ratio |
| Vi | W BLASTSHIELD | Shield | 60 / 85 / 110 / 135 | 110 / 135 / 160 / 185 | defensiv shield.base |
| Vi | E RELENTLESSFORCE | Charge Time | 11 / 10 / 9 / 8 | 15 | damage 'Excessive Force' ad ratio |
| Viego | Q BLADEOFTHERUINEDKING | Cooldown | 4.5 / 4 / 3.5 / 3 | 5 / 4 / 4 / 3 | cooldowns |
| Viktor | R ARCANESTORM | BaseDamage | 100 / 175 / 250 | 150 / 225 / 330 | damage 'Chaos Storm Initial' base |
| Vladimir | Q TRANSFUSION | Cooldown | 9 / 7.5 / 6 / 4.5 | 9 / 8 / 6 / 5 | cooldowns |
| Vladimir | E TIDESOFBLOOD | Cooldown | 12.5 / 10 / 7.5 / 5 | 13 / 10 / 8 / 7 | cooldowns |
| Vladimir | E TIDESOFBLOOD | Slow (%) | 40 / 45 / 50 / 55 | 35 | damage 'Tides of Blood (no charge)' ap ratio |
| Volibear | Q THUNDERINGSMASH | MS | 20 / 30 / 40 / 50 | 15 / 40 / 65 / 90 | damage 'Thundering Smash Proc' base |
| Warwick | Q JAWSOFTHEBEAST | Max Monster Damage | 100 / 125 / 150 / 175 | 70 | damage 'Jaws of the Beast' base |
| Wukong | Q GOLDENSTAFF | Cooldown | 10.5 / 9 / 7.5 / 6 | 11 / 9 / 8 / 6 | cooldowns |
| Wukong | Q GOLDENSTAFF | AD (%) | 35 / 40 / 45 / 50 | 35 | damage 'Golden Staff' ad ratio |
| Wukong | W WARRIOR TRICKSTER | Cooldown | 14 / 13.5 / 13 / 12.5 | 14 / 13 / 13 / 12 | cooldowns |
| Xin Zhao | W WINDBECOMESLIGHTNING | Cooldown | 11 / 9.5 / 8 / 6.5 | 11 / 9 / 8 / 6 | cooldowns |
| Xin Zhao | E AUDACIOUSCHARGE | BaseDamage | 55 / 90 / 125 / 160 | 55 / 90 / 122 / 160 | damage 'Audacious Charge' base |
| Yunara | E KANMEI'SSTEPS | MaxMovement Speed (%) | 45 / 52.5 / 60 / 67.5 | 30 / 35 / 40 / 45 | steroid moveSpeed.flat |
| Yuumi | Q PROWLINGPROJECTILE | Slow (%) | 45 / 50 / 55 / 60 / 65 | 35 | damage 'Prowling Projectile (empowered after 1s flight)' ap ratio |
| Yuumi | W YOUANDME! | Bonus Healing & Shielding (%) | 6 / 7 / 8 / 9 | 8 / 8 / 8 / 8 | cooldowns |
| Zed | E SHADOWSLASH | Cooldown | 5 / 4.5 / 4 / 3.5 | 5 / 4 / 4 / 3 | cooldowns |
| Zeri | Q ELECTROCUTE! | Cooldown | 7.5 / 6 / 4.5 / 3 | 7 / 6 / 4 / 3 | cooldowns |
| Zeri | Q ELECTROCUTE! | Slow (%) | 14 / 18 / 22 / 26 | 30 / 35 / 40 / 45 | damage 'Electrocute!' ap ratio |
| Zeri | W ULTRASHOCKLASER | Slow (%) | 30 / 35 / 40 / 45 | 50 | damage 'Ultrashock Laser' ap ratio |
| Zeri | E SPARKSURGE | Cooldown | 22 / 19.5 / 17 / 14.5 | 22 / 19 / 17 / 14 | cooldowns |
| Ziggs | Q BOUNCINGBOMB | Cooldown | 5.5 / 5 / 4.5 / 4 | 5 / 5 / 4 / 4 | cooldowns |
| Ziggs | E HEXPLOSIVEMINEFIELD | Slow (%) | 35 / 40 / 45 / 50 | 35 | damage 'Hexplosive Minefield' ap ratio |
| Zilean | Q TIMEBOMB | Charge Time | 13.5 / 12.5 / 11.5 / 10.5 | 13 / 12 / 11 / 10 | cooldowns |
| Zilean | W TWISTEDTIMEFLOW | Cooldown | 14.5 / 13.5 / 12.5 / 11.5 | 14 / 12 / 11 / 10 | cooldowns |
| Zilean | E TEMPORALMIRAGE | Slow | 20 / 25 / 30 / 35 | 25 / 25 / 25 / 25 | cooldowns |
| Zilean | R CHRONOSHIFT | Heal | 600 / 850 / 1.1 | 600 / 850 / 1000 | defensiv heal.base |
| Zoe | Q PADDLESTAR! | Cooldown | 8 / 7.5 / 7 / 6.5 | 8 / 7 / 7 / 6 | cooldowns |
| Zoe | E SLEEPYTROUBLEBUBBLE | Slow (%) | 15 / 20 / 25 / 30 | 15 / 14 / 13 / 12 | cooldowns |
| Zyra | Q DEADLYSPINES | Cooldown | 8 / 7.5 / 7 / 6.5 | 8 / 7 / 7 / 6 | cooldowns |

## gameOnly

| Champion | Ability | Row | Game | Ours | Our field |
|---|---|---|---|---|---|
| Aatrox | E UMBRALDASH | Damage Ratio (%) | 19 / 21 / 23 / 25 |  |  |
| Aatrox | R WORLD ENDER | BonusAD (%) | 30 / 40 / 50 |  |  |
| Akshan | R COMEUPPANCE | Max.Damage | 75 / 105 / 135 |  |  |
| Ambessa | R PUBLICEXECUTION | Cooldown | 80 / 70 / 60 |  |  |
| Braum | W STANDBEHINDME | ArmorRatio (%) | 10 / 12 / 14 / 16 |  |  |
| Braum | W STANDBEHINDME | MR Ratio (%) | 10 / 12 / 14 / 16 |  |  |
| Caitlyn | W YORDLESNAPTRAP | BaseDamage | 40 / 90 / 140 / 190 |  |  |
| Cho'Gath | R FEAST | Maximum Health | 80 / 120 / 160 |  |  |
| Dr. Mundo | Q INFECTEDBONESAW | MaxMonsterDamage | 250 / 350 / 450 / 550 |  |  |
| Dr. Mundo | R MAXIMUMDOSAGE | Bonus HP Ratio (%) | 4 / 5.5 / 7 |  |  |
| Ekko | Q TIMEWINDER | Second Damage | 70 / 105 / 140 / 175 |  |  |
| Evelynn | W ALLURE | BonusDamage | 300 / 350 / 400 / 450 |  |  |
| Fiddlesticks | Q TERRIFY | Min.Damage | 45 / 70 / 95 / 120 |  |  |
| Fiddlesticks | R CROWSTORM | BaseDamage | 30 / 50 / 70 |  |  |
| Fiora | R BLADEWORK | Cooldown | 11 / 9 / 7 / 5 |  |  |
| Hecarim | W SPIRITOFDREAD | BaseDamage | 12 / 18 / 24 / 30 |  |  |
| Hwei | Q SUBJECT:DISASTER | Damage SeveringBoltIBaseBonus | 160 / 275 / 420 / 595 |  |  |
| Irelia | R VANGUARD'SEDGE | Cooldown | 70 / 65 / 60 |  |  |
| Janna | R MONSOON | Heal | 50 / 75 / 100 |  |  |
| Jarvan IV | W GOLDENAEGIS | Maximum Health (%) | 1.6 / 1.9 / 2.2 / 2.5 |  |  |
| Jayce | Q TOTHESKIES! | Cooldown | 14 / 12 / 10 / 8 / 6 |  |  |
| Jayce | E THUNDERINGBLOW | Cooldown | 18 / 16 / 14 / 12 / 10 |  |  |
| Jayce | E THUNDERINGBLOW | Max Monster Damage | 150 / 275 / 400 / 525 / 650 |  |  |
| Jhin | E CAPTIVEAUDIENCE | Recharge Time | 20 / 18 / 16 / 14 |  |  |
| Jinx | R SUPERMEGADEATHROCKET! | Min.Damage | 25 / 35 / 45 |  |  |
| Kayn | Q REAPINGSLASH | Max Monster Damage | 235 / 310 / 385 / 460 |  |  |
| Kayn | E SHADOWSTEP | Cooldown | 18 / 16 / 14 / 12 |  |  |
| Kindred | Q DANCEOFARROWS | Cooldown | 3.5 / 3 / 2.5 / 2 |  |  |
| Kindred | R LAMB'SRESPITE | Heal | 150 / 200 / 250 |  |  |
| K'Sante | W PATHMAKER | Max Monster Damage | 180 / 280 / 380 / 480 |  |  |
| Master Yi | Q ALPHASTRIKE | Bonus Damage | 105 / 135 / 165 / 195 |  |  |
| Master Yi | W MEDITATE | Heal | 40 / 60 / 80 / 100 |  |  |
| Mel | Q RADIANTVOLLEY | Per Hit | 11 / 14 / 17 / 20 |  |  |
| Mel | E SOLARSNARE | DamagePer Second | 20 / 40 / 60 / 80 |  |  |
| Mel | R GOLDENECLIPSE | OverwhelmFlatDamage | 60 / 70 / 80 |  |  |
| Morgana | W TORMENTEDSHADOW | BaseDamage | 7 / 12 / 17 / 22 |  |  |
| Nunu & Willump | E SNOWBALLBARRAGE | Max Monster Damage | 150 / 200 / 250 / 300 |  |  |
| Nunu & Willump | R ABSOLUTEZERO | Max.Damage | 915 / 1.245 / 1.575 |  |  |
| Ornn | W BELLOWSBREATH | HP% Damage (%) | 10 / 11 / 12 / 13 |  |  |
| Ornn | W BELLOWSBREATH | Minion Damage | 90 / 140 / 190 / 240 |  |  |
| Ornn | W BELLOWSBREATH | MaxMonster Damage | 155 / 190 / 225 / 260 |  |  |
| Pyke | R DEATHFROMBELOW | Health | 250 / 400 / 550 |  |  |
| Rammus | R SOARINGSLAM | Damage | 30 / 45 / 60 |  |  |
| Rek'Sai | Q PREYSEEKER | Prey Seeker|Damage | 55 / 90 / 125 / 160 |  |  |
| Rek'Sai | W UN-BURROW | Unburrow|Damage | 35 / 65 / 95 / 125 |  |  |
| Rek'Sai | E TUNNEL | Cooldown | 16 / 15 / 14 / 13 |  |  |
| Rumble | R THEEQUALIZER | BaseDamage | 800 / 1.2 / 1.6 |  |  |
| Singed | R INSANITYPOTION | Heal | 15 / 20 / 25 |  |  |
| Sivir | R ON THE HUNT | Cooldown | 80 / 70 / 60 |  |  |
| Skarner | Q SHATTEREDEARTH | Max Monster Damage | 200 / 250 / 300 / 350 |  |  |
| Sona | Q HYMN OFVALOR | Bonus Damage | 8 / 13 / 18 / 23 |  |  |
| Talon | E ASSASSIN'SPATH | Cooldown | 135 / 110 / 85 / 60 |  |  |
| Tryndamere | Q BLOODLUST | Heal per Fury | 1.5 / 2.1 / 2.7 / 3.3 |  |  |
| Tryndamere | W MOCKINGSHOUT | Attack Damage Reduction | 20 / 40 / 60 / 80 |  |  |
| Vayne | W SILVERBOLTS | Min.Damage | 50 / 65 / 80 / 95 |  |  |
| Vi | W BLASTSHIELD | Maximum Health (%) | 1.5 / 2 / 2.5 / 3 |  |  |
| Viego | Q BLADEOFTHERUINEDKING | Bonus Damage | 10 / 15 / 20 / 25 |  |  |
| Vladimir | W SANGUINEPOOL | BaseDamage | 20 / 40 / 60 / 80 |  |  |
| Volibear | E SKYSPLITTER | Max Monster Damage | 150 / 250 / 350 / 450 |  |  |
| Volibear | R STORMBRINGER | BaseDamage | 300 / 500 / 700 |  |  |
| Yasuo | E SWEEPINGBLADE | Cooldown | 0.4 / 0.3 / 0.2 / 0.1 |  |  |
| Yone | E SOUL UNBOUND | Damage Ratio (%) | 27.5 / 30 / 32.5 / 35 |  |  |
| Yunara | W ARCOFJUDGMENT | Damage | 8 / 14 / 20 / 26 |  |  |
| Yuumi | Q PROWLINGPROJECTILE | Damage BestFriendBonus|Base | 18 / 19 / 20 / 21 / 22 |  |  |
| Yuumi | R FINALCHAPTER | Base Damage | 80 / 100 / 120 |  |  |
| Yuumi | R FINALCHAPTER | Heal | 20 / 35 / 50 |  |  |
| Yuumi | R FINALCHAPTER | Bonus Heal | 26 / 39 / 52 |  |  |
| Yuumi | R FINALCHAPTER | Damage Subsequent WavesBase | 20 / 30 / 40 |  |  |
| Zeri | E SPARKSURGE | Damage Ratio (%) | 85 / 90 / 95 / 100 |  |  |
| Ziggs | W SATCHELCHARGE | HP%Damage (%) | 20 / 22.5 / 25 / 27.5 |  |  |
| Zyra | W RAMPANTGROWTH | HP (%) | 35 / 40 / 45 / 50 |  |  |

