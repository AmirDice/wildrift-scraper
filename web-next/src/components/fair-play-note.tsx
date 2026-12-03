/**
 * What the overlay and the second screen do and never do to the game. Asked
 * after Riot's ban wave against skin changers and map hacks: those tamper
 * with the game client, ours reads the picture already on the screen.
 * Kept honest: Riot decides what is allowed, so it never promises zero risk.
 */
const POINTS = {
  app: [
    "It reads the picture already on your screen, through the same Android screen capture a screen recorder or a Discord stream uses.",
    "It never opens, changes or reads the game's files, memory or network traffic. Skin changers and map hacks do, and that is what got accounts banned.",
    "Nothing hidden: no fog of war, no enemy timers. During the match it reads your own icon and your own Flash, nothing about the enemy.",
    "It never taps, moves or plays for you.",
  ],
  mirror: [
    "It runs on your PC and reads the mirrored picture of your phone. Nothing is installed on the phone at all.",
    "It never opens, changes or reads the game's files, memory or network traffic. Skin changers and map hacks do, and that is what got accounts banned.",
    "Nothing hidden: no fog of war, no enemy timers. During the match it reads your own icon and your own Flash, nothing about the enemy.",
    "It never taps, moves or plays for you.",
  ],
} as const;

export function FairPlayNote({ variant }: { variant: keyof typeof POINTS }) {
  return (
    <section className="glass rounded-xl border border-emerald-400/25 p-4" aria-labelledby="fair-play-title">
      <h2 id="fair-play-title" className="text-sm font-bold text-text">
        It never touches the game
      </h2>
      <ul className="mt-2 space-y-1.5">
        {POINTS[variant].map((point) => (
          <li key={point} className="flex gap-2 text-xs leading-relaxed text-muted">
            <span aria-hidden className="mt-[0.45rem] h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-400/80" />
            <span>{point}</span>
          </li>
        ))}
      </ul>
      <p className="mt-3 border-t border-white/10 pt-3 text-[0.7rem] leading-relaxed text-faint">
        Riot decides what is allowed in their game, so no outside tool can promise zero risk. We keep
        ours to what you can already see yourself, and leave out anything that would play for you.
      </p>
    </section>
  );
}
