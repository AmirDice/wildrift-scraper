# Game client ability tables vs ours (2026-12-07)

The game is the reference. gameOnly 71, match 1144, mismatch 144, skipped 155, statMismatch 10, textOnly 9, unpaired 98

## statMismatch

| Champion | Ability | Row | Game | Ours | Our field |
|---|---|---|---|---|---|
| Ambessa | E LACERATE | AD (%) (ad in game, bonusAd ours) | 50 / 55 / 60 / 65 | 50 / 55 / 60 / 65 | damage 'Lacerate' bonusAd ratio |
| Camille | R THEHEXTECHULTIMATUM | HP%Damage (%) (targetMaxHp in game, targetCurrentHp ours) | 15 / 20 / 25 | 15 / 20 / 25 | damage 'Hextech Ultimatum' targetCurrentHp ratio |
| Dr. Mundo | Q INFECTEDBONESAW | HP% Damage (%) (targetMaxHp in game, targetCurrentHp ours) | 20 / 23 / 26 / 29 | 20 / 23 / 26 / 29 | damage 'Infected Bonesaw' targetCurrentHp ratio |
| Jinx | R SUPERMEGADEATHROCKET! | HP%Damage (%) (targetMaxHp in game, targetMissingHp ours) | 25 / 30 / 35 | 25 / 30 / 35 | damage 'Super Mega Death Rocket!' targetMissingHp ratio |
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
| Akali | R PERFECTEXECUTION | BaseDamage | 80 / 200 / 320 | 70 / 140 / 210 | damage 'Perfect Execution - Dash' base |
| Akshan | Q AVENGERANG | Minion Damage (%) | 50 / 60 / 70 / 80 | 70 | damage 'Avengerang' bonusAd ratio |
| Amumu | Q BANDAGETOSS | Charge Time | 13 / 12.5 / 12 / 11.5 | 13 / 12 / 12 / 11 | cooldowns |
| Annie | E MOLTENSHIELD | MS (%) | 25 / 30 / 35 / 40 | 25 / 30 / 33 / 40 | steroid moveSpeed.pct |
| Annie | R SUMMON:TIBBERS | Second Damage | 110 / 150 / 190 | 130 / 230 / 330 | damage 'Summon Tibbers' base |
| Ashe | W VOLLEY | Arrows | 5 / 7 / 9 / 11 | 15 / 12 / 9 / 6 | cooldowns |
| Blitzcrank | E POWERFIST | Crit Damage (%) | 180 / 200 / 220 / 240 | 180 | damage 'Power Fist' ad ratio |
| Brand | R PYROCLASM | Slow (%) | 30 / 40 / 50 | 30 | damage 'Pyroclasm' ap ratio |
| Braum | R GLACIALFISSURE | Slow (%) | 40 / 50 / 60 | 60 | damage 'Glacial Fissure' ap ratio |
| Cho'Gath | E VORPALSPIKES | Slow (%) | 30 / 35 / 40 / 45 | 30 | damage 'Vorpal Spikes flat' ap ratio |
| Cho'Gath | R FEAST | Base Damage | 300 / 450 / 600 | 300 | damage 'Feast' base |
| Cho'Gath | R FEAST | AttackRange | 4.7 / 6.2 / 7.7 | 10 | damage 'Feast' ownBonusHp ratio |
| Corki | E GATLINGGUN | Resists Reduction | 12 / 14 / 16 / 18 | 12 / 12 / 12 / 12 | cooldowns |
| Darius | E APPREHEND | ARPen (%) | 15 / 22 / 29 / 36 | 18 / 16 / 14 / 12 | cooldowns |
| Dr. Mundo | W HEART ZAPPER | Heal (%) | 30 / 35 / 40 / 45 | 20 / 40 / 60 / 80 | damage 'Heart Zapper - Detonation' base |
| Dr. Mundo | E BLUNTFORCETRAUMA | Bonus AD | 30 / 40 / 50 / 60 | 5 / 20 / 35 / 50 | damage 'Blunt Force Trauma - Empowered Attack' base |
| Dr. Mundo | R MAXIMUMDOSAGE | HP (%) | 25 / 30 / 35 | 15 / 35 / 55 | defensiv heal ownMaxHp ratio |
| Draven | E STANDASIDE | Slow (%) | 25 / 30 / 35 / 40 | 50 | damage 'Stand Aside' ad ratio |
| Ekko | Q TIMEWINDER | First Damage | 90 / 110 / 130 / 150 | 160 / 215 / 270 / 325 | damage 'Timewinder' base |
| Ekko | Q TIMEWINDER | Slow (%) | 30 / 40 / 50 / 60 | 90 | damage 'Timewinder' ap ratio |
| Evelynn | Q HATESPIKE | Minion Damage (%) | 40 / 50 / 60 / 70 | 40 / 47.5 / 55 / 62.5 | damage 'Hate Spike' base |
| Evelynn | W ALLURE | MR Reduction (%) | 20 / 24 / 28 / 32 | 14 / 13 / 12 / 11 | cooldowns |
| Ezreal | W ESSENCEFLUX | Mana Regen | 60 / 70 / 80 / 90 | 75 / 80 / 85 / 90 | damage 'Essence Flux Detonation' ap ratio |
| Fiddlesticks | W BOUNTIFULHARVEST | Base Damage | 60 / 90 / 120 / 150 | 120 / 180 / 240 / 300 | damage 'Bountiful Harvest channel' base |
| Fiddlesticks | W BOUNTIFULHARVEST | Heal (%) | 40 / 45 / 50 / 55 | 60 | damage 'Bountiful Harvest channel' ap ratio |
| Fiddlesticks | W BOUNTIFULHARVEST | BonusDamage (%) | 10 / 11.5 / 13 / 14.5 | 10 | damage 'Bountiful Harvest missing health' targetMissingHp ratio |
| Fiddlesticks | E REAP | Slow (%) | 35 / 40 / 45 / 50 | 50 | damage 'Reap' ap ratio |
| Fizz | E PLAYFUL/TRICKSTER | Slow (%) | 40 / 45 / 50 / 55 | 80 | damage 'Playful Splash' ap ratio |
| Galio | W SHIELD OFDURAND | MagicDamage Reduction (%) | 25 / 30 / 35 / 40 | 55 | damage 'Shield Release' ap ratio |
| Galio | W SHIELD OFDURAND | Physical Damage Reduction (%) | 12.5 / 15 / 17.5 / 20 | 18 / 17 / 16 / 15 | cooldowns |
| Galio | W SHIELD OFDURAND | Shield (%) | 8 / 12 / 16 / 20 | 18 / 17 / 16 / 15 | cooldowns |
| Gnar | Q BOOMERANGTHROW | Slow (%) | 20 / 25 / 30 / 35 | 16 / 14 / 12 / 10 | cooldowns |
| Gragas | Q BARRELROLL | Slow (%) | 30 / 35 / 40 / 45 | 70 | damage 'Barrel Roll' ap ratio |
| Gwen | R NEEDLEWORK | Slow (%) | 35 / 40 / 45 | 40 | damage 'Needlework third cast' ap ratio |
| Heimerdinger | W HEXTECHMICRO-ROCKETS | BaseDamage | 60 / 85 / 110 / 135 | 108 / 153 / 198 / 243 | damage 'Micro-Rockets' base |
| Hwei | Q SUBJECT:DISASTER | Damage Molten FissurelExplosion | 20 / 35 / 50 / 65 | 20 / 40 / 60 / 80 | damage 'Molten Fissure' base |
| Hwei | W SUBJECT:SERENITY | Movement Speed Fleeting Current/Bonus (%) | 30 / 32 / 35 / 37 | 20 / 30 / 40 / 50 | damage 'Stirring Lights' base |
| Hwei | W SUBJECT:SERENITY | Pool of Reflection/Base Shield | 50 / 70 / 90 / 110 | 98 / 118 / 138 / 158 | defensiv shield.base |
| Hwei | W SUBJECT:SERENITY | Stirring LightslMana Regen | 45 / 50 / 55 / 60 | 60 | defensiv shield ap ratio |
| Hwei | E SUBJECT:TORMENT | CrushingMaw|Slow (%) | 40 / 50 / 60 / 70 | 60 | damage 'Crushing Maw' ap ratio |
| Irelia | Q BLADESURGE | Heal (%) | 11 / 13 / 15 / 17 | 11 | defensiv heal ad ratio |
| Jarvan IV | Q DRAGONSTRIKE | Armor Reduction (%) | 10 / 15 / 20 / 25 | 9 / 8 / 7 / 6 | cooldowns |
| Jarvan IV | E DEMACIANSTANDARD | AS (%) | 25 / 30 / 35 / 40 | 25 / 30 / 33 / 40 | steroid attackSpeed.pct |
| Jarvan IV | E DEMACIANSTANDARD | Active:AS bonus (%) | 30 / 35 / 40 / 45 | 25 / 30 / 33 / 40 | steroid attackSpeed.pct |
| Jax | R GRANDMASTER-AT-ARMS | Armor | 15 / 20 / 25 | 18 / 30 / 42 | steroid mr.flat |
| Jax | R GRANDMASTER-AT-ARMS | MagicResist | 9 / 12 / 15 | 8 | steroid armor.durationS |
| Jinx | Q SWITCHEROO! | Attack Range | 80 / 95 / 110 / 125 | 112 | damage 'Switcheroo! Fishbones' ad ratio |
| Kalista | W SENTINEL | Recharge Time | 45 / 40 / 35 / 30 | 20 / 20 / 20 / 20 | cooldowns |
| Kalista | E REND | Slow (%) | 15 / 25 / 35 / 45 | 12 / 22 / 32 / 42 | damage 'Rend Per Additional Spear' base |
| Kalista | E REND | Mana Regen | 12 / 18 / 24 / 30 | 12 / 22 / 32 / 42 | damage 'Rend Per Additional Spear' base |
| Karma | Q INNERFLAME | Slow (%) | 42.5 / 45 / 47.5 / 50 | 50 | damage 'Mantra Inner Flame Explosion' ap ratio |
| Katarina | W PREPARATION | MS (%) | 50 / 60 / 70 / 80 | 50 | steroid moveSpeed.pct |
| Kayle | Q RADIANTBLAST | Slow (%) | 26 / 34 / 42 / 50 | 50 | damage 'Radiant Blast' ap ratio |
| Kayn | W BLADE'SREACH | Cooldown | 12 / 11 / 10 / 9 | 11 / 10 / 9 / 8 | cooldowns |
| Kayn | E SHADOWSTEP | Duration | 5 / 5.5 / 6 / 6.5 | 7 / 7 / 7 / 7 | cooldowns |
| Kennen | W ELECTRICALSURGE | BonusAD Ratio (%) | 70 / 80 / 90 / 100 | 100 | damage 'Electrical Surge Passive' bonusAd ratio |
| Kog'Maw | E VOIDOOZE | Slow (%) | 45 / 50 / 55 / 60 | 55 | damage 'Void Ooze' ap ratio |
| Lee Sin | E TEMPEST | Slow (%) | 30 / 40 / 50 / 60 | 35 / 70 / 105 / 140 | damage 'Tempest' base |
| Lissandra | R FROZENTOMB | Slow (%) | 30 / 45 / 60 | 40 | defensiv heal ap ratio |
| Lucian | W ARDENTBLAZE | MS | 65 / 70 / 75 / 80 | 90 | damage 'Ardent Blaze' ap ratio |
| Lulu | W WHIMSY | AS Duration | 3.5 / 4 / 4.5 / 5 | 5 | steroid moveSpeed.pct |
| Lux | E LUCENTSINGULARITY | Slow (%) | 30 / 35 / 40 / 45 | 55 | damage 'Lucent Singularity' ap ratio |
| Malphite | Q SEISMICSHARD | Slow (%) | 20 / 25 / 30 / 35 | 45 | damage 'Seismic Shard' ap ratio |
| Malphite | E GROUND SLAM | AS Reduction (%) | 35 / 40 / 45 / 50 | 45 | damage 'Ground Slam' armor ratio |
| Mel | Q RADIANTVOLLEY | Explosion Count | 7 / 8 / 9 / 10 | 9 / 8 / 7 / 6 | cooldowns |
| Mel | W REBUTTAL | Reflected Damage (%) | 40 / 45 / 50 / 55 | 38 / 36 / 34 / 32 | cooldowns |
| Mel | R GOLDENECLIPSE | Overwhelm StackDamage | 3 / 4 / 5 | 4 / 7 / 10 | damage 'Golden Eclipse per stack' base |
| Milio | Q ULTRAMEGAFIREKICK | Slow (%) | 40 / 45 / 50 / 55 | 80 | damage 'Ultra Mega Fire Kick' ap ratio |
| Milio | W COZYCAMPFIRE | Range (%) | 9 / 11 / 13 / 15 | 15 | defensiv heal ap ratio |
| Milio | W COZYCAMPFIRE | Heal | 70 / 95 / 120 / 145 | 80 / 100 / 120 / 140 | defensiv heal.base |
| Milio | E WARMHUGS | Charge Time | 16 / 15 / 14 / 13 | 10 / 13 / 16 / 19 | steroid moveSpeed.pct |
| Miss Fortune | E MAKEITRAIN | AP (%) | 10 / 11 / 12 / 13 | 10 | damage 'Make it Rain' ap ratio |
| Miss Fortune | R BULLETTIME | Waves | 12 / 14 / 16 | 20 | damage 'Bullet Time' ap ratio |
| Mordekaiser | W INDESTRUCTIBLE | Heal (%) | 35 / 38 / 40 / 42 | 35 | defensiv shield damageDealt ratio |
| Nami | E TIDECALLER'SBLESSING | Slow (%) | 15 / 20 / 25 / 30 | 20 | damage 'Tidecaller's Blessing' ap ratio |
| Nami | R TIDALWAVE | Slow (%) | 50 / 60 / 70 | 60 | damage 'Tidal Wave' ap ratio |
| Nasus | E SPIRITFIRE | ArmorReduction (%) | 20 / 25 / 30 / 35 | 11 / 22 / 33 / 44 | damage 'Spirit Fire Burn' base |
| Nautilus | W TITAN'SWRATH | Max HP Ratio (%) | 11 / 12 / 13 / 14 | 11 | defensiv shield ownMaxHp ratio |
| Nautilus | E RIPTIDE | Slow (%) | 35 / 40 / 45 / 50 | 50 | damage 'Riptide' ap ratio |
| Nocturne | W SHROUDOFDARKNESS | Slow (%) | 20 / 25 / 30 / 35 | 35 / 40 / 45 / 50 | steroid attackSpeed.pct |
| Nunu & Willump | R ABSOLUTEZERO | HP (%) | 35 / 45 / 55 | 50 | damage 'Absolute Zero (instant)' ap ratio |
| Nunu & Willump | R ABSOLUTEZERO | Min.Damage | 180 / 240 / 300 | 180 | damage 'Absolute Zero (instant)' base |
| Olaf | R RAGNAROK | MS (%) | 20 / 45 / 70 | 60 / 55 / 50 | cooldowns |
| Ornn | R CALLOFTHEFORGEGOD | Slow | 40 / 50 / 60 | 90 / 80 / 70 | cooldowns |
| Rammus | Q POWERBALL | Slow (%) | 40 / 50 / 60 / 70 | 100 | damage 'Powerball Collision' ap ratio |
| Rammus | R SOARINGSLAM | Slow (%) | 50 / 60 / 70 | 50 | damage 'Soaring Slam (initial)' ap ratio |
| Rek'Sai | E TUNNEL | Tunnel UselCooldown | 6 / 5 / 4 / 3 | 6 / 6 / 6 / 6 | cooldowns |
| Rell | W FERROMANCY:CRASHDOWN | MS | 20 / 25 / 30 / 35 | 35 | damage 'Mount Up Empowered Auto' ap ratio |
| Renekton | Q CULLTHEMEEK | Max Heal Per Cast | 50 / 85 / 120 / 155 | 48 / 72 / 96 / 120 | defensiv heal.base |
| Renekton | R DOMINUS | HP | 300 / 575 / 850 | 300 / 575 / 750 | steroid hp.flat |
| Rengar | E BOLASTRIKE | Slow (%) | 30 / 50 / 70 / 90 | 70 | damage 'Bola Strike Ferocity' bonusAd ratio |
| Riven | Q BROKENWINGS | AD (%) | 55 / 60 / 65 / 70 | 70 | damage 'Broken Wings' ad ratio |
| Rumble | W SCRAPSHIELD | MS | 30 / 37.5 / 45 / 52.5 | 30 / 35 / 40 / 45 | steroid moveSpeed.pct |
| Rumble | E ELECTROHARPOON | Slow (%) | 45 / 52.5 / 60 / 67.5 | 50 | damage 'Electro-Harpoon' ap ratio |
| Ryze | R REALMWARP | FluxDamage (%) | 50 / 75 / 100 | 110 / 95 / 80 | cooldowns |
| Shen | Q TWILIGHTASSAULT | Max HP Ratio (%) | 3 / 3.5 / 4 / 4.5 | 3 | damage 'Twilight Assault (normal)' targetMaxHp ratio |
| Shen | Q TWILIGHTASSAULT | Enhanced HP% (%) | 5.5 / 6 / 6.5 / 7 | 5.5 | damage 'Twilight Assault (empowered)' targetMaxHp ratio |
| Shen | Q TWILIGHTASSAULT | Slow (%) | 15 / 20 / 25 / 30 | 12 / 12 / 12 / 12 | damage 'Twilight Assault (empowered)' base |
| Shyvana | R DRAGON'SDESCENT | Fury Regen | 1 / 1.5 / 2 | 1 / 1 / 1 | cooldowns |
| Singed | W MEGAADHESIVE | Slow (%) | 35 / 40 / 45 / 50 | 25 | damage 'Mega Adhesive' ap ratio |
| Singed | R INSANITYPOTION | Mana Regen | 15 / 20 / 25 | 20 | steroid ap.durationS |
| Sion | Q DECIMATINGSMASH | BaseAD Ratio (%) | 45 / 55 / 65 / 75 | 45 | damage 'Decimating Smash (short charge)' ad ratio |
| Sion | Q DECIMATINGSMASH | 2ndAD Ratio (%) | 135 / 165 / 195 / 225 | 135 | damage 'Decimating Smash (full charge)' ad ratio |
| Sion | W SOULFURNACE | Health (%) | 10 / 12 / 14 / 16 | 14 / 13 / 12 / 11 | cooldowns |
| Sion | W SOULFURNACE | HP% Damage (%) | 10 / 11 / 12 / 13 | 10 | damage 'Soul Furnace detonate' enemyMaxHp ratio |
| Sion | E ROAROF THESLAYER | Slow (%) | 50 / 55 / 60 / 65 | 55 | damage 'Roar of the Slayer' ap ratio |
| Sion | R UNSTOPPABLEONSLAUGHT | Max.Damage | 400 / 800 / 1.2 | 400 / 800 / 1200 | damage 'Unstoppable Onslaught (full charge)' base |
| Sivir | R ON THE HUNT | Duration | 8 / 10 / 12 | 15 / 20 / 25 | steroid moveSpeed.pct |
| Sona | E SONGOFCELERITY | MS (%) | 10 / 11 / 12 / 13 | 14 / 14 / 14 / 14 | cooldowns |
| Sona | R CRESCENDO | Slow (%) | 25 / 30 / 35 | 35 / 60 / 85 | damage 'Crescendo' base |
| Swain | W VISIONOFEMPIRE | Slow (%) | 30 / 40 / 50 / 60 | 55 | damage 'Vision of Empire' ap ratio |
| Sylas | Q CHAIN LASH | Slow (%) | 15 / 20 / 25 / 30 | 40 | damage 'Chain Lash' ap ratio |
| Taliyah | Q THREADEDVOLLEY | Slow (%) | 25 / 30 / 35 / 40 | 50 | damage 'Threaded Volley Normal' ap ratio |
| Talon | W RAKE | Slow (%) | 40 / 45 / 50 / 55 | 50 | damage 'Rake (outgoing)' bonusAd ratio |
| Teemo | R NOXIOUS TRAP | Slow (%) | 30 / 40 / 50 | 50 | damage 'Noxious Trap' ap ratio |
| Teemo | R NOXIOUS TRAP | Recharge CD | 30 / 25 / 20 | 50 | damage 'Noxious Trap' ap ratio |
| Tristana | E EXPLOSIVECHARGE | PassiveDamage | 60 / 90 / 120 / 150 | 80 / 100 / 120 / 140 | damage 'Explosive Charge (Active)' base |
| Tristana | E EXPLOSIVECHARGE | Active Damage | 80 / 110 / 140 / 170 | 80 / 100 / 120 / 140 | damage 'Explosive Charge (Active)' base |
| Tryndamere | R UNDYING RAGE | Fury Regen | 50 / 75 / 100 | 90 / 80 / 70 | cooldowns |
| Twisted Fate | W PICKACARD | Slow (%) | 35 / 40 / 45 / 50 | 50 | damage 'Gold Card' ap ratio |
| Twisted Fate | W PICKACARD | Mana Regen | 60 / 90 / 120 / 150 | 100 | damage 'Blue Card' ad ratio |
| Twitch | Q AMBUSH | Duration | 8 / 9 / 10 / 11 | 10 | steroid moveSpeed.pct |
| Urgot | Q CORROSIVECHARGE | Slow (%) | 45 / 50 / 55 / 60 | 70 | damage 'Corrosive Charge' ad ratio |
| Vayne | R FINAL HOUR | Duration | 8 / 10 / 12 | 8 | steroid ad.durationS |
| Vel'Koz | W VOIDRIFT | Charge Time | 16 / 15 / 14 / 13 | 20 | damage 'Void Rift Initial' ap ratio |
| Vex | E LOOMINGDARKNESS | Slow (%) | 30 / 35 / 40 / 45 | 40 / 45 / 50 / 55 | damage 'Looming Darkness' ap ratio |
| Vex | R SHADOWSURGE | Attack Range | 20 / 25 / 30 | 20 | damage 'Shadow Surge initial' ap ratio |
| Vi | W BLASTSHIELD | Shield | 60 / 85 / 110 / 135 | 110 / 135 / 160 / 185 | defensiv shield.base |
| Vi | E RELENTLESSFORCE | Charge Time | 11 / 10 / 9 / 8 | 15 | damage 'Excessive Force' ad ratio |
| Vladimir | E TIDESOFBLOOD | Slow (%) | 40 / 45 / 50 / 55 | 35 | damage 'Tides of Blood (no charge)' ap ratio |
| Volibear | Q THUNDERINGSMASH | MS | 20 / 30 / 40 / 50 | 15 / 40 / 65 / 90 | damage 'Thundering Smash Proc' base |
| Warwick | Q JAWSOFTHEBEAST | Max Monster Damage | 100 / 125 / 150 / 175 | 70 | damage 'Jaws of the Beast' base |
| Wukong | Q GOLDENSTAFF | AD (%) | 35 / 40 / 45 / 50 | 35 | damage 'Golden Staff' ad ratio |
| Yunara | E KANMEI'SSTEPS | MaxMovement Speed (%) | 45 / 52.5 / 60 / 67.5 | 30 / 35 / 40 / 45 | steroid moveSpeed.flat |
| Yuumi | Q PROWLINGPROJECTILE | Slow (%) | 45 / 50 / 55 / 60 / 65 | 35 | damage 'Prowling Projectile (empowered after 1s flight)' ap ratio |
| Yuumi | W YOUANDME! | Bonus Healing & Shielding (%) | 6 / 7 / 8 / 9 | 8 / 8 / 8 / 8 | cooldowns |
| Zeri | Q ELECTROCUTE! | Slow (%) | 14 / 18 / 22 / 26 | 30 / 35 / 40 / 45 | damage 'Electrocute!' ap ratio |
| Zeri | W ULTRASHOCKLASER | Slow (%) | 30 / 35 / 40 / 45 | 50 | damage 'Ultrashock Laser' ap ratio |
| Ziggs | E HEXPLOSIVEMINEFIELD | Slow (%) | 35 / 40 / 45 / 50 | 35 | damage 'Hexplosive Minefield' ap ratio |
| Zilean | Q TIMEBOMB | Charge Time | 13.5 / 12.5 / 11.5 / 10.5 | 13 / 12 / 11 / 10 | cooldowns |
| Zilean | E TEMPORALMIRAGE | Slow | 20 / 25 / 30 / 35 | 25 / 25 / 25 / 25 | cooldowns |
| Zilean | R CHRONOSHIFT | Heal | 600 / 850 / 1.1 | 600 / 850 / 1000 | defensiv heal.base |
| Zoe | E SLEEPYTROUBLEBUBBLE | Slow (%) | 15 / 20 / 25 / 30 | 15 / 14 / 13 / 12 | cooldowns |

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

