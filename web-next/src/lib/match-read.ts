/**
 * Reads YOUR situation off a mirrored match frame: your icon on the minimap
 * and whether your Flash is ready. Nothing about the enemy.
 *
 * The same rules as the phone app's MatchVision.java, so both surfaces agree:
 *
 *  - geometry scales with frame HEIGHT (the HUD does); measured on a real
 *    1920x1080 match;
 *  - the minimap is top-left (about x 8-375, y 8-370 at 1080p) and your icon
 *    has the GREEN ring; your base is always bottom-left, so progress = u + v
 *    is 0 at your base, ~1 on the river diagonal, ~2 at theirs;
 *  - the summoner buttons sit at W - 0.781H and W - 0.646H, 0.128H up. Flash
 *    is the yellow one; on cooldown the game greys it, judged against the
 *    button's own colour while ready.
 */

export interface SituationRead {
  meFound: boolean;
  progress: number;
  /** null until Flash has been identified. */
  flashReady: boolean | null;
}

export class MatchReader {
  private flashSlot = -1;
  private flashReadyColour = 0;

  reset() { this.flashSlot = -1; this.flashReadyColour = 0; }

  read(ctx: CanvasRenderingContext2D, rect?: { x: number; y: number; w: number; h: number }): SituationRead {
    const r = rect ?? { x: 0, y: 0, w: ctx.canvas.width, h: ctx.canvas.height };
    const out: SituationRead = { meFound: false, progress: 0, flashReady: null };
    if (r.w < 100 || r.h < 100) return out;
    this.minimap(ctx, r, out);
    this.flash(ctx, r, out);
    return out;
  }

  private minimap(ctx: CanvasRenderingContext2D, r: { x: number; y: number; w: number; h: number }, out: SituationRead) {
    const h = r.h;
    // Scan a little beyond the map: at your base the icon sits ON its edge and
    // a tight crop cuts the ring in half. Position is still measured against
    // the map itself (inner box below).
    const x0 = r.x, y0 = r.y;
    const mw = Math.round(h * 0.37), mh = Math.round(h * 0.37);
    const ix = Math.round(h * 0.0074), iy = Math.round(h * 0.0074), iw = h * 0.34, ih = h * 0.335;
    const px = ctx.getImageData(x0, y0, mw, mh).data;
    const n = mw * mh;
    const green = new Uint8Array(n);
    for (let i = 0; i < n; i++) {
      const rr = px[i * 4], gg = px[i * 4 + 1], bb = px[i * 4 + 2];
      green[i] = gg > 140 && gg - rr > 50 && gg - bb > 40 ? 1 : 0;
    }
    const ringMin = Math.round(h * 0.026), ringMax = Math.round(h * 0.048);
    const seen = new Uint8Array(n);
    const queue = new Int32Array(n);
    let best = 0, bx = 0, by = 0;
    for (let s = 0; s < n; s++) {
      if (!green[s] || seen[s]) continue;
      let head = 0, tail = 0, count = 0, minX = mw, maxX = 0, minY = mh, maxY = 0;
      queue[tail++] = s;
      seen[s] = 1;
      while (head < tail) {
        const p = queue[head++];
        const x = p % mw, y = (p / mw) | 0;
        count++;
        if (x < minX) minX = x; if (x > maxX) maxX = x;
        if (y < minY) minY = y; if (y > maxY) maxY = y;
        const nb = [x > 0 ? p - 1 : -1, x < mw - 1 ? p + 1 : -1, p - mw, p + mw];
        for (const q of nb) {
          if (q < 0 || q >= n || seen[q] || !green[q]) continue;
          seen[q] = 1;
          queue[tail++] = q;
        }
      }
      const bw = maxX - minX + 1, bh = maxY - minY + 1;
      const iconSized = bw >= ringMin && bw <= ringMax && bh >= ringMin && bh <= ringMax;
      const round = Math.abs(bw - bh) <= Math.max(3, bw / 4);
      if (iconSized && round && count > best) { best = count; bx = (minX + maxX) / 2; by = (minY + maxY) / 2; }
    }
    if (!best) return;
    out.meFound = true;
    const u = Math.min(1, Math.max(0, (bx - ix) / iw));
    const v = Math.min(1, Math.max(0, 1 - (by - iy) / ih));
    out.progress = u + v;
  }

  private button(ctx: CanvasRenderingContext2D, cx: number, cy: number, rad: number): [number, number] {
    const s = rad * 2;
    const px = ctx.getImageData(Math.max(0, cx - rad), Math.max(0, cy - rad), s, s).data;
    let colour = 0, hx = 0, hy = 0, n = 0;
    for (let i = 0; i < s * s; i++) {
      const x = (i % s) - s / 2, y = ((i / s) | 0) - s / 2;
      if (x * x + y * y > (s / 2) * (s / 2) * 0.7) continue;
      const r = px[i * 4] / 255, g = px[i * 4 + 1] / 255, b = px[i * 4 + 2] / 255;
      const mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn;
      const sat = mx === 0 ? 0 : d / mx;
      let hue = 0;
      if (d > 0) {
        if (mx === r) hue = 60 * (((g - b) / d) % 6);
        else if (mx === g) hue = 60 * ((b - r) / d + 2);
        else hue = 60 * ((r - g) / d + 4);
      }
      colour += sat * mx;
      const a = (hue * Math.PI) / 180;
      hx += Math.cos(a) * sat;
      hy += Math.sin(a) * sat;
      n++;
    }
    let hue = (Math.atan2(hy, hx) * 180) / Math.PI;
    if (hue < 0) hue += 360;
    return [colour / Math.max(1, n), hue];
  }

  private flash(ctx: CanvasRenderingContext2D, r: { x: number; y: number; w: number; h: number }, out: SituationRead) {
    const h = r.h, right = r.x + r.w;
    const y = r.y + h - Math.round(h * 0.128), rad = Math.round(h * 0.032);
    const xs = [right - Math.round(h * 0.781), right - Math.round(h * 0.646)];
    const b = [this.button(ctx, xs[0], y, rad), this.button(ctx, xs[1], y, rad)];
    if (this.flashSlot < 0) {
      for (let i = 0; i < 2; i++) {
        if (b[i][0] > 0.3 && b[i][1] >= 40 && b[i][1] <= 70) { this.flashSlot = i; break; }
      }
      if (this.flashSlot < 0) return;
    }
    const c = b[this.flashSlot][0];
    if (c > this.flashReadyColour) this.flashReadyColour = c;
    out.flashReady = this.flashReadyColour > 0.2 && c >= this.flashReadyColour * 0.55;
  }
}
