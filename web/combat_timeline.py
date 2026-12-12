"""Chronological casts and impacts for stationary champion fights."""

from typing import NamedTuple

EPS = 1e-9
SLOTS = ("1", "2", "3", "4")


def _delay_hits(hits, impact):
    first_impact = min((hit["after"] for hit in hits), default=impact)
    shift = max(0, impact - first_impact)
    return [dict(hit, after=hit["after"] + shift) for hit in hits] if shift else hits


def apply_cast_timing(spell, timing, bonus_attack_speed):
    """Keep authored impact spacing and apply the documented cast and channel phases."""
    reduction = bonus_attack_speed * timing.get("castReductionSPerBonusAs", 0)
    cast = max(timing.get("minCastS", 0), timing["castS"] - reduction)
    offset = timing["castS"] - cast
    lock = max(spell.get("lock", 0), timing["lockS"] - offset)
    result = dict(spell, lock=lock, hits=_delay_hits(spell["hits"], timing["impactS"] - offset))
    if "alternateHits" in spell and "minAlternateCastS" in timing:
        alternate_cast = max(timing["minAlternateCastS"], timing["castS"] - reduction)
        result["alternateLock"] = max(spell.get("lock", 0), alternate_cast)
        result["alternateHits"] = _delay_hits(spell["alternateHits"], alternate_cast)
    return result


class Event(NamedTuple):
    kind: str
    slot: str
    time: float
    parts: list[str] | None = None
    scale: float = 1.0
    empowered: bool = False
    on_hit: bool = False
    indices: list[int] | None = None
    echo: str | None = None
    pct: list[float] | None = None
    replace_attack: bool = False
    convert_attack: bool = False
    rank_from: str | None = None
    missing_hp_scale: float | None = None
    execute: dict | None = None
    force_attack_crit: bool = False
    crit_bonus_scale: float | None = None


def combat_timeline(model, cooldowns, window, attack_speed, attack_speed_per_pct, script=None, crit=0.0):
    spells = model["spells"]
    slots = [slot for slot in SLOTS if slot in spells and slot in cooldowns]
    choices = [*slots, "auto"]
    opener = [slot for slot in (model.get("opener", []) if script is None else script) if slot in choices]
    ready = dict.fromkeys(choices, 0.0)
    recasts = {}
    stored = {}
    marks = {}
    spheres = []
    spent = {slot: [] for slot in slots}
    cast_counts = dict.fromkeys(slots, 0)
    other_ready = dict.fromkeys((slot for slot in slots if slot != "4"), 0.0)
    magazine = model.get("magazine")
    empowered_attack = model.get("empoweredAttack")
    attack_speed_per_hit = model.get("attackSpeedOnAbilityHit")
    queue = []
    events = []
    action_ready = reload_ends = 0.0
    ammo = magazine["size"] if magazine else 0
    empowered = (empowered_attack or {}).get("initial", 0)
    empowered_until = float("inf") if empowered else 0.0
    attack_stacks = attack_stacks_until = 0
    alternate_form = False
    rapid_charges = 0
    rapid_until = 0.0
    rapid_pct = None
    ferocity_max = model.get("ferocity", 0)
    ferocity = 0
    camouflage = False
    cooldown_caps = {}
    channel = None

    def current_spell(slot):
        return (model.get("alternateSpells", {}).get(slot) if alternate_form else None) or spells[slot]

    def available(slot):
        reload = reload_ends if slot == "auto" and magazine and not ammo else 0.0
        earliest = max(action_ready, channel[0] if channel and slot not in channel[1] else 0.0)
        time = max(earliest, ready[slot], reload)
        if slot != "auto":
            spell = current_spell(slot)
            if ferocity_max and ferocity >= ferocity_max and spell.get("ferocityHits"):
                return earliest
            if spell.get("charges") == len(spent[slot]):
                time = max(time, spent[slot][0])
            need = spell.get("requiresMark")
            if need and marks.get(need, -float("inf")) < time - EPS:
                return float("inf")
        recast = recasts.get(slot)
        if recast and earliest <= recast[1] + EPS:
            return max(earliest, recast[0])
        return time

    def deal(slot, time, hit):
        nonlocal attack_stacks, attack_stacks_until
        parts = hit.get("parts")
        consume = hit.get("consume")
        condition = consume or hit.get("testMark")
        marked = condition and marks.get(condition, -float("inf")) >= time - EPS
        if marked:
            if consume:
                del marks[consume]
            if "refreshOnConsume" in hit:
                ready[hit["refreshOnConsume"]] = time
            parts = hit.get("markedParts", parts)
        if "mark" in hit:
            marks[hit["mark"]] = time + hit.get("markDuration", 4)
        if "refresh" in hit:
            ready[hit["refresh"]] = time
        scale = hit.get("scale", 1.0) * (hit.get("markedScale", 1.0) if marked else 1.0)
        events.append(Event("hit", slot, time, parts, scale, on_hit=hit.get("onHit", False),
                            indices=hit.get("indices"), replace_attack=hit.get("replaceAttack", False),
                            convert_attack=hit.get("convertAttack", False), rank_from=hit.get("rankFrom"),
                            missing_hp_scale=hit.get("missingHpScale"), execute=hit.get("execute"),
                            force_attack_crit=hit.get("forceAttackCrit", False), crit_bonus_scale=hit.get("critBonusScale")))
        if "sphereLife" in hit:
            spheres.append(time + hit["sphereLife"])
        if attack_speed_per_hit:
            attack_stacks = min(attack_speed_per_hit["stacks"],
                                1 + (attack_stacks if time < attack_stacks_until else 0))
            attack_stacks_until = time + attack_speed_per_hit["duration"]
        if hit.get("reduceCooldowns"):
            for ability in hit.get("cooldownSlots", slots):
                if ability in ready:
                    ready[ability] = max(time, ready[ability] - hit["reduceCooldowns"])

    def detonate(slot, time, mark, full=False):
        _, hit, stacks = mark
        del stored[slot]
        deal(slot, time, dict(hit, scale=1 + stacks * hit.get("perStack", 0)))
        if full and "refreshOnFull" in hit:
            ready[hit["refreshOnFull"]] = time
        if "followup" in hit:
            followup = hit["followup"]
            queue.append((time + followup["after"], slot, followup, False, False, None, None))

    while True:
        preferred = opener[0] if opener else None
        slot = preferred
        if slot is None and script is None:
            slot = choices[0]
            for option in choices[1:]:
                if available(option) < available(slot) - EPS:
                    slot = option
        action = available(slot) if slot is not None else float("inf")
        queue.sort(key=lambda event: event[0])
        if queue and queue[0][0] <= min(action, window) + EPS:
            time, source, hit, charged, expire, recast_end, attack_pct = queue.pop(0)
            if source != "auto" and recast_end is not None:
                if recasts.get(source, (0, None))[1] != recast_end:
                    continue
                del recasts[source]
            if source != "auto" and "echo" in hit:
                events.append(Event("echo", source, time, echo=hit["echo"], pct=hit.get("echoPct")))
                continue
            if source != "auto" and hit.get("store"):
                if expire:
                    mark = stored.get(source)
                    if mark and abs(mark[0] - time) <= EPS:
                        detonate(source, time, mark)
                    continue
                stored[source] = (time + hit["store"], hit, 0)
                if hit.get("stacks"):
                    queue.append((time + hit["store"], source, hit, False, True, None, None))
                continue
            if source == "auto":
                events.append(Event("attack", source, time, empowered=charged, pct=attack_pct))
                refund = model.get("attackRefund")
                if refund and refund["slot"] in spent and (not refund.get("empoweredOnly") or charged):
                    key = refund["slot"]
                    reduction = refund["seconds"] + refund.get("critSeconds", 0) * crit
                    ready[key] = max(time, ready[key] - reduction)
                    spent[key] = [max(time, charge - reduction) for charge in spent[key]]
            else:
                deal(source, time, hit)
            for ability in slots:
                mark = stored.get(ability)
                if not mark:
                    continue
                expires, original_hit, stacks = mark
                if time > expires + EPS:
                    del stored[ability]
                    continue
                if original_hit.get("onlyAttacks") and source != "auto":
                    continue
                updated = (expires, original_hit, stacks + 1)
                if stacks + 1 >= original_hit.get("stacks", 1):
                    detonate(ability, time, updated, full=True)
                else:
                    stored[ability] = updated
            continue
        if preferred and action == float("inf") and preferred != "auto" and current_spell(preferred).get("requiresMark"):
            opener.pop(0)
            continue
        if slot is None or action > window + EPS:
            break
        if preferred:
            opener.pop(0)
        if magazine and not ammo and action + EPS >= reload_ends:
            ammo = magazine["size"]
        if slot == "auto":
            if camouflage and ferocity_max:
                ferocity = min(ferocity_max, ferocity + 1)
                camouflage = False
            charged = bool(empowered_attack and empowered and action < empowered_until)
            if charged:
                empowered -= 1
            stacks = attack_stacks if action < attack_stacks_until else 0
            rapid = rapid_charges > 0 and action < rapid_until
            if rapid:
                rapid_charges -= 1
            speed = (3.0 if rapid else min(3.0, attack_speed
                     + stacks * (attack_speed_per_hit or {}).get("pct", 0) * attack_speed_per_pct))
            interval = 1 / max(0.1, speed * (1 + (empowered_attack["speed"] if charged else 0)))
            ready["auto"] = action + interval
            if magazine:
                ammo -= 1
                if not ammo:
                    reload_ends = action + magazine["reload"]
            queue.append((action + 0.12, slot, {}, charged, False, None, rapid_pct if rapid else None))
            action_ready = action + 0.16
            continue
        spell = current_spell(slot)
        recast = recasts.pop(slot, None)
        followup = recast and action <= recast[1] + EPS
        cast_counts[slot] += 1
        enhanced = bool(ferocity_max and ferocity >= ferocity_max and spell.get("ferocityHits"))
        alternate = bool(spell.get("alternateEvery") and cast_counts[slot] % spell["alternateEvery"] == 0)
        if enhanced:
            hits = spell["ferocityHits"]
        elif followup:
            hits = spell["recast"]["third" if recast[2] else "hits"]
        elif alternate:
            hits = spell["alternateHits"]
        else:
            hits = spell["hits"]
        if ferocity_max and slot != "4":
            ferocity = 0 if enhanced else min(ferocity_max, ferocity + 1)
        if spell.get("camouflage"):
            camouflage = True
        if not followup and not enhanced:
            if spell.get("charges"):
                timers = [time for time in spent[slot] if time > action + EPS]
                timers.append(max(action, timers[-1] if timers else action) + spell.get("recharge", cooldowns[slot]))
                spent[slot] = timers
                ready[slot] = action + spell.get("spacing", spell.get("lock", 0.25))
            else:
                duration = spell.get("cooldown", cooldowns[slot])
                cap = cooldown_caps.get(slot)
                if cap and action < cap[0]:
                    duration = min(duration, cap[1])
                ready[slot] = (float("inf") if slot == "4" and not spell.get("transform")
                               else action + duration)
            if "recast" in spell:
                recast = spell["recast"]
                start = action + (hits[0]["after"] if hits else 0) + recast["after"]
                end = start + recast["window"]
                recasts[slot] = (start, end, False)
                if recast.get("autoFinish"):
                    queue.extend((end + hit["after"], slot, hit, False, False, end, None) for hit in recast["hits"])
        elif followup and spell["recast"].get("third") and not recast[2]:
            third_after = spell["recast"].get("thirdAfter", (hits[0]["after"] if hits else 0) + spell["recast"]["after"])
            start = action + third_after
            recasts[slot] = (start, start + spell["recast"]["window"], True)
        if spell.get("reloadShell") and magazine:
            ammo = min(magazine["size"], ammo + 1)
            ready["auto"] = min(ready["auto"], action + spell.get("lock", 0.2))
        if empowered_attack and ("triggers" not in empowered_attack or slot in empowered_attack["triggers"]):
            empowered = min(empowered_attack["stacks"], 1 + (empowered if action < empowered_until else 0))
            empowered_until = action + empowered_attack["duration"]
        if "rapidAttacks" in spell:
            rapid_buff = spell["rapidAttacks"]
            rapid_charges = rapid_buff["count"]
            rapid_until = action + rapid_buff["duration"]
            rapid_pct = rapid_buff["pct"]
        if "cooldownWindow" in spell:
            buff = spell["cooldownWindow"]
            ability = buff["slot"]
            cooldown_caps[ability] = (action + buff["duration"], buff["max"])
            if ability in ready:
                ready[ability] = min(ready[ability], action + buff["max"])
        if "channel" in spell:
            channel = (action + spell["channel"]["duration"], spell["channel"]["allows"])
        events.append(Event("cast", slot, action))
        for hit in hits:
            sphere_cast = hit.get("usesSpheres")
            if sphere_cast:
                spheres = [end for end in spheres if end > action + EPS]
                count = min(sphere_cast["cap"], sphere_cast["initial"] + len(spheres))
                del spheres[:count - sphere_cast["initial"]]
                hit = dict(hit, ticks=count, scale=hit.get("scale", 1) / sphere_cast["cap"])
            queue.extend((action + hit["after"] + tick * hit.get("every", 0), slot, hit, False, False, None, None)
                         for tick in range(hit.get("ticks", 1)))
        if spell.get("transform"):
            alternate_form = not alternate_form
            for ability in other_ready:
                ready[ability], other_ready[ability] = other_ready[ability], ready[ability]
        lock = spell.get("alternateLock") if alternate and not followup and not enhanced else None
        action_ready = action + (lock if lock is not None else spell.get("lock", 0.25))
    return events
