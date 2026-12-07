import type { MutualDuelResult } from "./engine";

/** Use the shared fight clock, including the late engager's delay. The
 * projection on each side still reports that side's own active duration. */
export function duelSummary(fight: MutualDuelResult, headStart: number) {
  const yourClock =
    fight.you.ttk == null ? null : fight.you.ttk + Math.max(0, -headStart);
  const theirClock =
    fight.them.ttk == null ? null : fight.them.ttk + Math.max(0, headStart);
  const duration =
    fight.verdict === "you"
      ? yourClock
      : fight.verdict === "them"
        ? theirClock
        : fight.verdict === "trade"
          ? Math.max(yourClock ?? 0, theirClock ?? 0)
          : null;
  return {
    yourClock,
    theirClock,
    duration: duration == null ? null : Math.round(duration * 100) / 100,
  };
}
