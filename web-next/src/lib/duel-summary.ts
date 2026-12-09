import type { MutualDuelResult } from "./engine";

const HEAD_START_SECONDS = 0.5;

export const DUEL_OPENINGS = {
  you: {
    label: "You first",
    headStart: HEAD_START_SECONDS,
    description: `You start ${HEAD_START_SECONDS}s before your opponent.`,
  },
  same: {
    label: "Same time",
    headStart: 0,
    description: "Both champions start together.",
  },
  them: {
    label: "They first",
    headStart: -HEAD_START_SECONDS,
    description: `Your opponent starts ${HEAD_START_SECONDS}s before you.`,
  },
} as const;

export type DuelOpening = keyof typeof DUEL_OPENINGS;

/** Present the engine's clocks without reapplying the opening delay. */
export function duelSummary(fight: Pick<MutualDuelResult, "verdict" | "yourClock" | "theirClock">) {
  const { yourClock, theirClock } = fight;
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
