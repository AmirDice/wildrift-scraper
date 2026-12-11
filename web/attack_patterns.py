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
