"""Attack events used by the stationary combat model."""

EPS = 1e-9
# Riot published the curve in 2.3 and added 10 AD at every level in 6.1d.
MIGHT_AD = (32, 40, 48, 56, 68, 80, 92, 104, 122, 140, 158, 176, 196, 216, 236)


def periodic_hits(first, interval, window, channels=()):
    hits = []
    time = first
    while time <= window + EPS:
        channel = next((pair for pair in channels if pair[0] - EPS <= time < pair[1] - EPS), None)
        if channel:
            time = channel[1]
            continue
        hits.append(time)
        time += interval
    return hits


def shunpo_times(first, cooldown, window, daggers, channel=None):
    times = []
    dagger_index = 0
    ready = first
    while ready <= window + EPS or dagger_index < len(daggers):
        if channel and times and channel[0] - 0.35 - EPS <= ready < channel[1] - EPS:
            ready = channel[1]
        dagger = daggers[dagger_index] if dagger_index < len(daggers) else float("inf")
        if dagger <= ready + EPS:
            if times:
                # The rank-four clip shows about a 1.2s effective cooldown.
                ready = max(dagger + 0.15, ready - cooldown * 0.85)
            dagger_index += 1
            continue
        if ready > window + EPS:
            break
        times.append(ready)
        ready += cooldown
    return times


def spellblade_procs_on_hits(casts, hits, cooldown):
    ordered_casts = sorted(casts)
    next_cast = procs = 0
    ready_at, armed_at = 0.0, -float("inf")
    for hit in hits:
        while next_cast < len(ordered_casts) and ordered_casts[next_cast] <= hit + EPS:
            cast = ordered_casts[next_cast]
            next_cast += 1
            if cast + EPS >= ready_at:
                armed_at = cast
        if hit - armed_at > 10:
            continue
        procs += 1
        ready_at = hit + cooldown
        armed_at = -float("inf")
    return procs


def resonance_procs(hits):
    stacks = procs = 0
    ready = 0.0
    for hit in sorted(hits):
        if hit + EPS < ready:
            continue
        stacks += 1
        if stacks < 3:
            continue
        stacks = 0
        procs += 1
        ready = hit + 5
    return procs


def akali_actions(window, attack_speed, q_cooldown=None, w_cooldown=None, e_cooldown=None,
                  has_ultimate=False):
    actions = []
    dash_time = 0.65

    def add_casts(slot, first, interval):
        times = periodic_hits(first, interval, window)
        actions.extend((time, slot, False) for time in times)
        return times

    if q_cooldown is not None:
        add_casts("1", 1.2 if e_cooldown is not None else 0, q_cooldown + 0.4)
    if w_cooldown is not None:
        add_casts("2", 3.1, w_cooldown)
    if e_cooldown is not None:
        for time in add_casts("3", 0, e_cooldown + dash_time):
            if time + dash_time <= window + EPS:
                actions.append((time + dash_time, "3", True))
    if has_ultimate:
        first = 1.45 if e_cooldown is not None else 0.45 if q_cooldown is not None else 0
        if first <= window + EPS:
            actions.append((first, "4", False))
        if first + 2.8 <= window + EPS:
            actions.append((first + 2.8, "4", True))
    dashes = [(time - 0.1, time + 0.25) for time, slot, recast in actions
              if (slot == "3" and recast) or slot == "4"]
    interval = 1 / max(attack_speed, 0.1)
    first_attack = dash_time + 0.4 if e_cooldown is not None else interval
    actions.extend((time, "auto", False)
                   for time in periodic_hits(first_attack, interval, window, dashes))
    return sorted(actions, key=lambda action: action[0])


DIANA_HIT_DELAY = {"1": 0.45, "2": 0.2, "3": 0.2, "4": 1.0}


def diana_actions(window, attack_speed, boosted_attack_speed, cooldowns, combo, scripted):
    opener = iter(slot for slot in combo if slot == "auto" or slot in cooldowns)
    options = (*cooldowns, "auto")
    actions = []
    ready = dict.fromkeys(options, 0.0)
    marks = []
    next_action = attack_buff_until = 0.0
    dash_on_full_cooldown = False

    def available(slot):
        time = max(next_action, ready[slot])
        if slot != "3":
            return time
        # A dash can start before the mark lands, but consumes it on impact.
        delay = DIANA_HIT_DELAY["3"]
        mark = next((landed for landed in marks if landed + 3 > time + delay), None)
        return time if mark is None else max(time, mark - delay)

    while True:
        slot = next(opener, None)
        if slot == "3" and not scripted and dash_on_full_cooldown and ready["3"] > next_action:
            continue
        if slot is None:
            if scripted:
                break
            slot = options[0]
            for option in options[1:]:
                if available(option) < available(slot) - EPS:
                    slot = option
        cast = available(slot)
        if cast > window + EPS:
            break
        hit = cast + DIANA_HIT_DELAY.get(slot, 0.0)
        actions.append((slot, cast, hit))
        if slot == "auto":
            ready["auto"] = cast + 1 / (boosted_attack_speed if cast < attack_buff_until else attack_speed)
            next_action = cast + 0.2
            continue
        attack_buff_until = cast + 4
        ready[slot] = float("inf") if slot == "4" else cast + cooldowns[slot]
        if slot in ("1", "4"):
            marks.append(hit)
            marks.sort()
        if slot == "3":
            dash_on_full_cooldown = not any(landed <= hit + EPS and hit < landed + 3 for landed in marks)
            if not dash_on_full_cooldown:
                ready["3"] = hit + 0.5
            marks = [landed for landed in marks if landed > hit + EPS]
        next_action = cast + (0.25 if slot == "1" else 0.2)
    return actions


def wukong_actions(window, attack_speed, nimbus_attack_speed, staff_cooldown, staff_passive_cooldown,
                   clone_cooldown, clone_duration, clone_damage, nimbus_cooldown, has_ultimate):
    actions = []
    spins = (1.2, 5.2) if has_ultimate else ()
    channels = [(start, start + 2) for start in spins]

    def after_spin(time):
        return next((end for start, end in channels if start - EPS <= time < end - EPS), time)

    clones = [] if clone_cooldown is None else periodic_hits(0, clone_cooldown, window, channels)
    strikes = [] if nimbus_cooldown is None else periodic_hits(0, nimbus_cooldown, window, channels)

    def clone_present(time):
        return any(start <= time < start + clone_duration for start in clones)

    def attack_interval(time):
        boosted = any(start <= time < start + 4 for start in strikes)
        return 1 / (nimbus_attack_speed if boosted else attack_speed)

    actions.extend((time, "2", 0, True, False) for time in clones)
    for time in strikes:
        actions.append((time, "3", 1, True, False))
        if clone_present(time + 0.18):
            actions.append((time + 0.18, "3", clone_damage, False, True))
    for start in spins:
        for tick in range(4):
            time = start + tick / 2
            actions.append((time, "4", 0.25, tick == 0, False))
            if clone_present(start) and clone_present(time):
                actions.append((time, "4", clone_damage / 4, False, True))
    clone_attacks = []
    for start in clones:
        time = after_spin(start + 1.1)
        while time < start + clone_duration and time <= window + EPS:
            clone_attacks.append(time)
            actions.append((time, "auto", clone_damage, False, True))
            time = after_spin(time + attack_interval(time))
    attack_ready = 0.3
    staff_ready = float("inf") if staff_cooldown is None else 0.25
    passive_ready, last_attack, clone_index = 0, -float("inf"), 0
    while True:
        staff_hit = after_spin(max(staff_ready, last_attack + 0.4))
        normal_hit = after_spin(attack_ready)
        clone_hit = clone_attacks[clone_index] if clone_index < len(clone_attacks) else float("inf")
        time = min(staff_hit, normal_hit, clone_hit)
        if time > window + EPS:
            break
        if time == clone_hit:
            staff_ready = max(time, staff_ready - 0.5)
            clone_index += 1
            continue
        if time == staff_hit:
            empowered = time >= passive_ready - EPS
            actions.append((time, "1", 1.5 if empowered else 1, True, False))
            staff_ready = time + staff_cooldown
            if empowered:
                passive_ready = time + staff_passive_cooldown
            if clone_present(time + 0.1):
                actions.append((time + 0.1, "1", clone_damage, False, True))
        else:
            actions.append((time, "auto", 1, False, False))
            staff_ready = max(time, staff_ready - 0.5)
        last_attack = time
        attack_ready = time + attack_interval(time)
    return sorted((action for action in actions if action[0] <= window + EPS),
                  key=lambda action: action[0])


def yi_strikes(window, stats, highlander_pct, first, use_highlander):
    strikes = []
    tempo = stats.get("lethalTempo")
    base_pct = stats["baseAsPct"] - highlander_pct
    time = first
    attacks = 1
    while time <= window + EPS:
        strikes.append((time, 1.0))
        if attacks % 4 == 0 and time + 0.2 <= window + EPS:
            strikes.append((time + 0.2, 0.5))
        rage = highlander_pct if use_highlander and time < first + 7 else 0
        ramp = min(attacks, tempo["fullStacks"]) * tempo["asPctPerStack"] if tempo else 0
        speed = stats["baseAs"] * (1 + stats["innateAsBonus"] + (base_pct + rage + ramp) / 100)
        time += 1 / max(0.1, min(3, speed) * stats.get("externalAsMult", 1))
        attacks += 1
    return strikes


def darius_hemorrhage(hits, window, level, conqueror_ad, ultimate_time):
    applications = [(time, False) for time in hits]
    if ultimate_time is not None:
        applications.append((ultimate_time, True))
    applications.sort()
    stacks = conqueror = index = 0
    expires = might_until = -float("inf")
    ticks = []
    might_windows = []
    ultimate = None
    next_tick = applications[0][0] + 1 if applications else float("inf")
    might_ad = MIGHT_AD[max(0, min(len(MIGHT_AD) - 1, level - 1))]

    def bonus_ad(time):
        return conqueror * conqueror_ad + (might_ad if time < might_until else 0)

    while True:
        next_hit, is_ultimate = applications[index] if index < len(applications) else (float("inf"), False)
        if min(next_hit, next_tick) > window + EPS:
            break
        if next_hit <= next_tick + EPS:
            if next_hit >= expires:
                stacks = 0
                next_tick = next_hit + 1
            if is_ultimate:
                ultimate = (stacks, bonus_ad(next_hit))
            stacks = 5 if next_hit < might_until else min(5, stacks + 1)
            if stacks == 5 and next_hit >= might_until:
                might_until = next_hit + 5
                might_windows.append((next_hit, might_until))
            conqueror = min(6, conqueror + 1)
            expires = next_hit + 5
            index += 1
        elif next_tick <= expires + EPS:
            ticks.append((stacks, bonus_ad(next_tick)))
            next_tick += 1
        else:
            next_tick = float("inf")
    return ticks, ultimate, might_windows, might_ad
