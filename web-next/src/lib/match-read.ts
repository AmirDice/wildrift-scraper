/**
 * Reads YOUR situation off a mirrored match frame: your icon on the minimap
 * and whether your Flash is ready. Nothing about the enemy.
 *
 * The same rules as the phone app's MatchVision.java, so both surfaces agree.
 *
 * Nothing is assumed about where the HUD sits: phones differ in aspect,
 * screen-edge insets and the player's own HUD layout. The first frames of a
 * match CALIBRATE it, and the result is locked:
 *
 *  - the minimap is found by its thin dark frame, top-left or top-right;
 *    its box gives position and size, so a resized minimap works too;
 *  - Flash is found ANYWHERE on screen: round yellow blobs are scored
 *    against a template of the icon at their own size, and the winner must
 *    hold still across two reads; it is located only while it is ready,
 *    since the game greys it on cooldown.
 *
 * Until both are found the reader keeps trying and reports nothing for the
 * missing part rather than guessing.
 *
 * Your icon is the one with the GREEN ring (allies blue, enemies red). Your
 * base is always bottom-left, so progress = u + v is 0 at your base, ~1 on
 * the river diagonal, ~2 at theirs, for every lane alike.
 */

export interface SituationRead {
  meFound: boolean;
  progress: number;
  /** null until Flash has been identified. */
  flashReady: boolean | null;
  /** True once the minimap box has been located on this screen. */
  mapLocked: boolean;
  /** The locked minimap's frame is on screen this read (false after the
   *  match, and while the shop or scoreboard covers it). */
  mapVisible: boolean;
}

interface Rect { x: number; y: number; w: number; h: number }
interface Box { x: number; y: number; w: number; h: number }
interface Button { cx: number; cy: number; rad: number }

/** HSV of one pixel: hue in degrees, saturation and value 0..1. */
function hsv(r: number, g: number, b: number): [number, number, number] {
  r /= 255; g /= 255; b /= 255;
  const mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn;
  let h = 0;
  if (d > 0) {
    if (mx === r) h = 60 * (((g - b) / d) % 6);
    else if (mx === g) h = 60 * ((b - r) / d + 2);
    else h = 60 * ((r - g) / d + 4);
  }
  if (h < 0) h += 360;
  return [h, mx === 0 ? 0 : d / mx, mx];
}

/**
 * The minimap's box, from its black frame. Exported for tests.
 * Scans the top-left area for long straight dark lines: the frame is the
 * leftmost column and topmost row that are dark along most of their length,
 * and the right/bottom edges are the pair that makes the box closest to
 * square (tower icons sit on the frame, so those edges are only mostly dark).
 */
export function findMinimap(px: Uint8ClampedArray, aw: number, ah: number, H: number): Box | null {
  // Brightness sum, and "a thin dark line passes through here": darker than
  // the pixels a few px either side. The frame is 1-3 px of
  // dark grey or black depending on the phone and compression; the walls
  // inside the map are thick dark blobs, which this test ignores.
  const lum = (x: number, y: number) => { const i = (y * aw + x) * 4; return px[i] + px[i + 1] + px[i + 2]; };
  const G = Math.max(2, Math.round(H * 0.0037));
  // Darker than both sides, or near black with bright on one side (where a
  // dark HUD tab sits against the frame).
  const isLine = (c: number, a: number, b: number) => {
    const lo = Math.min(a, b), hi = Math.max(a, b);
    return lo - c >= Math.max(30, lo * 0.25) || (c < 60 && hi - c > 120);
  };
  const lineV = (x: number, y: number) => {
    if (x < G || x + 1 + G >= aw) return false;
    const c = Math.min(lum(x, y), lum(x + 1, y)), l = lum(x - G, y), r = lum(x + 1 + G, y);
    return isLine(c, l, r);
  };
  const lineH = (x: number, y: number) => {
    if (y < G || y + 1 + G >= ah) return false;
    const c = Math.min(lum(x, y), lum(x, y + 1)), u = lum(x, y - G), d = lum(x, y + 1 + G);
    return isLine(c, u, d);
  };
  const colFrac = (x: number, y0: number, y1: number) => {
    let n = 0, d = 0;
    for (let y = y0; y < y1; y++) { n++; if (lineV(x, y)) d++; }
    return n ? d / n : 0;
  };
  const rowFrac = (y: number, x0: number, x1: number) => {
    let n = 0, d = 0;
    for (let x = x0; x < x1; x++) { n++; if (lineH(x, y)) d++; }
    return n ? d / n : 0;
  };
  const r = (f: number) => Math.round(H * f);
  // Left edge: leftmost long line. Tower icons sit on the frame, so "most of
  // its length", not all of it.
  let L = -1;
  for (let x = 0; x < Math.min(aw, r(0.3)); x++) if (colFrac(x, r(0.08), r(0.3)) > 0.7) { L = x; break; }
  if (L < 0) return null;
  // Top edge: topmost long line, measured right of the left edge.
  // HUD tabs and tower icons cover much of it, so take the strongest straight
  // row in the band (its first row, the frame is 1-3 px thick).
  const tops: number[] = [];
  for (let y = 0; y < r(0.12); y++) tops.push(rowFrac(y, L + r(0.03), Math.min(aw, L + r(0.3))));
  const topMax = Math.max(...tops);
  if (topMax < 0.3) return null;
  const T = tops.findIndex((f) => f >= topMax * 0.8);
  // Right/bottom candidates; squareness settles any wall that clears the bar.
  const rights: [number, number][] = [], bottoms: [number, number][] = [];
  for (let x = L + r(0.2); x < Math.min(aw, L + r(0.6)); x++) {
    const f = colFrac(x, T + r(0.03), T + r(0.25));
    if (f > 0.5) rights.push([x, f]);
  }
  for (let y = T + r(0.2); y < Math.min(ah, T + r(0.6)); y++) {
    const f = rowFrac(y, L + r(0.02), L + r(0.25));
    if (f > 0.5) bottoms.push([y, f]);
  }
  let best: Box | null = null, bestScore = -1;
  for (const [x, fx] of rights) for (const [y, fy] of bottoms) {
    const w = x - L, h = y - T;
    if (Math.abs(w - h) > r(0.04)) continue;
    // Clean edges first, then square (the map is), then the bigger box.
    const score = fx + fy - (6 * Math.abs(w - h)) / H + (w + h) / H;
    if (score > bestScore) { bestScore = score; best = { x: L, y: T, w, h }; }
  }
  return best;
}

/**
 * The Flash icon, 16x16 RGB, cut from a real match (the yellow button with
 * its dark running figure). Candidates are scored against it at their own
 * size, so the button can be anywhere and any size the player set.
 */
const FLASH_TPL_B64 = "VYBlTXZeT3BWgY1gq5ljiXJFZGA0ZWExZVw1dm5DnplaiY1eTWZSRGdYSG9fR3JhTHRcYHdYmJteWFcwQDgMdFkJrJMOvqUSsJcUinQQSD4TSkIsloZfa3hYQGJURm5eXG1PjYtXKycUNyQLwKIP17QR7dQW69Ql7tU23cVDRj8eERoQFRYPgHpKZHNQQWZYkXxTHxwQZUMPqo0Q5ckR6M4im4shpZI4T0kkRUkpP0ElGSkWIicTJSEOdnVDUmpUQDUjMicMn3kPyawP8OAig3gnQUgfKjcdOkkuJjYjEiEWFSUWQD4dV0kjQDsbe3dRJBgIelUQjWgQ5dAV28o+uadS6N2F0r9pi3NNRk43FygbFycYODog175HhW8WZ1o6ZkEMlWoQyq4T9Oks7ONu7eR4+OZG9udry7yYcHZUIjQjKjEguatn7tlW0rMoTEEirn4R17IU9egh+vZN+vNL+/Rd+OtT/fm4rqRrLDsnGSkccm9N2MZm895Z6s01T0IVybEz9ehI+vRJ8+9G/Ppn+/de+vektK5jMT0gFyYWKC4aJS8aJi0YnYgx68koWUwS6twu7N9O3tBJsJ8quK9B+viYwMBxPE8jKT8dcG8y3tKEtqt6JDMZOj4Z3b8qVkoS1skk6+FVxrg+o5Mh3dV67+2Wh4lRR1clhIQr8eFP+e+Ktqdlc2YdiHwc3r0eRToTr6k0/PqBwbAxq50g4ttyv7VpbWUqsq4w9eRO+OyL+O+tvrRr69ko69Ihx60XQzQeU08W2cs32cxE1sk/u69Hq51XvrVg+fN6+vOD9+xd9OZR791C5s4ZxqERbFIJUkAwNC8ajIIs+vZj9/BY9PKctaxe/Phu+PIr9+0l8+Qa7toW5c0U0KsRflYMMicRTVU8UE82LisZqKc3+fmS4d6B2tVp/ftn+/k79usa5MoTz6kRv5ARiF0NLiILTk4tLmVQOHNbTFA2NDAab28mt7Rn6uVV+/cl5MoS2LYQuZEQi18OUDYJLB8RTUsxOGtTNYFn";
const TPL_N = 16;
let flashTpl: Float32Array | null = null;
function template(): Float32Array {
  if (flashTpl) return flashTpl;
  const bin = typeof atob === "function" ? atob(FLASH_TPL_B64) : Buffer.from(FLASH_TPL_B64, "base64").toString("binary");
  flashTpl = Float32Array.from(bin, (ch) => ch.charCodeAt(0));
  return flashTpl;
}

/** Normalised correlation (-1..1) of a 16x16 RGB sample with the template, inside the circle. */
export function flashScore(sample: Float32Array): number {
  const t = template();
  const idx: number[] = [];
  const h = TPL_N / 2;
  for (let y = 0; y < TPL_N; y++) for (let x = 0; x < TPL_N; x++) {
    const dx = x + 0.5 - h, dy = y + 0.5 - h;
    if (dx * dx + dy * dy <= h * h * 0.85) for (let k = 0; k < 3; k++) idx.push((y * TPL_N + x) * 3 + k);
  }
  let ma = 0, mb = 0;
  for (const i of idx) { ma += sample[i]; mb += t[i]; }
  ma /= idx.length; mb /= idx.length;
  let num = 0, da = 0, db = 0;
  for (const i of idx) { const a = sample[i] - ma, b = t[i] - mb; num += a * b; da += a * a; db += b * b; }
  return da && db ? num / Math.sqrt(da * db) : 0;
}

/** Box-average the square around a candidate down to 16x16 RGB. */
function sampleSquare(ctx: CanvasRenderingContext2D, b: Button): Float32Array {
  const s = Math.max(TPL_N, Math.round(b.rad * 2));
  const x0 = Math.round(b.cx - s / 2), y0 = Math.round(b.cy - s / 2);
  const px = ctx.getImageData(x0, y0, s, s).data;
  const out = new Float32Array(TPL_N * TPL_N * 3), cnt = new Float32Array(TPL_N * TPL_N);
  for (let y = 0; y < s; y++) for (let x = 0; x < s; x++) {
    const c = Math.min(TPL_N - 1, Math.floor((y * TPL_N) / s)) * TPL_N + Math.min(TPL_N - 1, Math.floor((x * TPL_N) / s));
    const i = (y * s + x) * 4;
    out[c * 3] += px[i]; out[c * 3 + 1] += px[i + 1]; out[c * 3 + 2] += px[i + 2]; cnt[c]++;
  }
  for (let c = 0; c < cnt.length; c++) for (let k = 0; k < 3; k++) out[c * 3 + k] /= Math.max(1, cnt[c]);
  return out;
}

/** Every round yellow button-sized blob in the area: Flash candidates. Exported for tests. */
export function yellowButtons(px: Uint8ClampedArray, aw: number, ah: number, H: number, x0: number, y0: number): Button[] {
  // Work on a coarse grid: the icon's dark figure splits the yellow into
  // pieces, and cells of ~0.008H merge them back into one button.
  const c = Math.max(2, Math.round(H * 0.008));
  const gw = Math.floor(aw / c), gh = Math.floor(ah / c), n = gw * gh;
  const cell = new Uint8Array(n);
  for (let gy = 0; gy < gh; gy++) for (let gx = 0; gx < gw; gx++) {
    let yel = 0;
    for (let y = gy * c; y < gy * c + c; y++) for (let x = gx * c; x < gx * c + c; x++) {
      const i = (y * aw + x) * 4;
      const [h, s, v] = hsv(px[i], px[i + 1], px[i + 2]);
      if (h >= 40 && h <= 70 && s > 0.5 && v > 0.6) yel++;
    }
    cell[gy * gw + gx] = yel >= c * c * 0.25 ? 1 : 0;
  }
  const seen = new Uint8Array(n), queue = new Int32Array(n);
  const minD = H * 0.05, maxD = H * 0.12;
  const found: Button[] = [];
  for (let s = 0; s < n; s++) {
    if (!cell[s] || seen[s]) continue;
    let head = 0, tail = 0, count = 0, minX = gw, maxX = 0, minY = gh, maxY = 0;
    queue[tail++] = s; seen[s] = 1;
    while (head < tail) {
      const p = queue[head++], x = p % gw, y = (p / gw) | 0;
      count++;
      if (x < minX) minX = x; if (x > maxX) maxX = x;
      if (y < minY) minY = y; if (y > maxY) maxY = y;
      for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
        const qx = x + dx, qy = y + dy;
        if (qx < 0 || qy < 0 || qx >= gw || qy >= gh) continue;
        const q = qy * gw + qx;
        if (seen[q] || !cell[q]) continue;
        seen[q] = 1; queue[tail++] = q;
      }
    }
    const bw = (maxX - minX + 1) * c, bh = (maxY - minY + 1) * c;
    const sized = bw >= minD && bw <= maxD && bh >= minD && bh <= maxD;
    const round = Math.abs(bw - bh) <= Math.max(2 * c, bw / 3);
    const filled = count >= (maxX - minX + 1) * (maxY - minY + 1) * 0.35;
    if (!sized || !round || !filled) continue;
    found.push({ cx: x0 + ((minX + maxX + 1) / 2) * c, cy: y0 + ((minY + maxY + 1) / 2) * c, rad: Math.max(bw, bh) / 2 });
  }
  return found;
}

/** Template score a Flash must reach (measured: Flash 0.9+, other yellow HUD art well under). */
export const FLASH_MIN_SCORE = 0.6;
/** Mean saturation x value inside the button that counts as ready. */
export const FLASH_READY_COLOUR = 0.2;

/** Is the locked minimap's left frame line still on screen? */
function frameStillThere(ctx: CanvasRenderingContext2D, m: Box, H: number): boolean {
  const G = Math.max(2, Math.round(H * 0.0037));
  if (m.x < G) return true;   // flush with the edge: cannot tell, assume yes
  const y0 = m.y + Math.floor(m.h / 5), y1 = m.y + Math.floor((m.h * 4) / 5);
  const w = G * 2 + 2, px = ctx.getImageData(m.x - G, y0, w, y1 - y0).data;
  const lum = (x: number, y: number) => { const i = (y * w + x) * 4; return px[i] + px[i + 1] + px[i + 2]; };
  let d = 0;
  for (let y = 0; y < y1 - y0; y++) {
    const c = Math.min(lum(G, y), lum(G + 1, y)), l = lum(0, y), r = lum(G * 2 + 1, y);
    const lo = Math.min(l, r), hi = Math.max(l, r);
    if (lo - c >= Math.max(30, lo * 0.25) || (c < 60 && hi - c > 120)) d++;
  }
  return y1 > y0 && d / (y1 - y0) > 0.5;
}

export class MatchReader {
  private map: Box | null = null;
  private flashBtn: Button | null = null;
  /** Best Flash candidate last read: it must hold still for a second read. */
  private flashSeen: Button | null = null;
  private frameKey = "";
  private lastProgress: number | null = null;
  private missed = 0;
  /** Last calibration scores, for logging. */
  lastCandidates: { cx: number; cy: number; rad: number; score: number }[] = [];

  reset() {
    this.map = null; this.flashBtn = null; this.flashSeen = null; this.frameKey = "";
    this.lastProgress = null; this.missed = 0;
  }

  /** What calibration found, for logging. */
  get calibration() { return { map: this.map, flash: this.flashBtn }; }

  read(ctx: CanvasRenderingContext2D, rect?: Rect): SituationRead {
    const r = rect ?? { x: 0, y: 0, w: ctx.canvas.width, h: ctx.canvas.height };
    const out: SituationRead = { meFound: false, progress: 0, flashReady: null, mapLocked: false, mapVisible: false };
    if (r.w < 100 || r.h < 100) return out;
    // A different frame size means a different screen: calibrate again.
    const key = `${r.w}x${r.h}`;
    if (key !== this.frameKey) { this.reset(); this.frameKey = key; }
    const H = r.h;
    if (!this.map) this.map = this.locateMap(ctx, r);
    if (this.map) {
      out.mapLocked = true;
      out.mapVisible = frameStillThere(ctx, this.map, H);
      if (out.mapVisible) this.minimap(ctx, this.map, out);
    }
    if (!this.flashBtn) this.locateFlash(ctx, r);
    if (this.flashBtn) this.flash(ctx, this.flashBtn, out);
    return out;
  }

  /** The minimap's frame in the top-left corner, else the top-right (mirrored). */
  private locateMap(ctx: CanvasRenderingContext2D, r: Rect): Box | null {
    const H = r.h, aw = Math.min(r.w, Math.round(H * 0.75)), ah = Math.round(H * 0.6);
    const left = ctx.getImageData(r.x, r.y, aw, ah).data;
    const m = findMinimap(left, aw, ah, H);
    if (m) return { x: r.x + m.x, y: r.y + m.y, w: m.w, h: m.h };
    const right = ctx.getImageData(r.x + r.w - aw, r.y, aw, ah).data;
    const flip = new Uint8ClampedArray(right.length);
    for (let y = 0; y < ah; y++) for (let x = 0; x < aw; x++) {
      const s = (y * aw + x) * 4, d = (y * aw + (aw - 1 - x)) * 4;
      flip[d] = right[s]; flip[d + 1] = right[s + 1]; flip[d + 2] = right[s + 2]; flip[d + 3] = 255;
    }
    const f = findMinimap(flip, aw, ah, H);
    return f ? { x: r.x + r.w - (f.x + f.w), y: r.y + f.y, w: f.w, h: f.h } : null;
  }

  /**
   * Flash, anywhere on screen: every round yellow blob is scored against the
   * icon template, and the best one must reach FLASH_MIN_SCORE and sit in the
   * same place on two reads in a row (HUD buttons hold still; the world does
   * not). Only found while Flash is ready, since cooldown greys it.
   */
  private locateFlash(ctx: CanvasRenderingContext2D, r: Rect) {
    const H = r.h;
    const px = ctx.getImageData(r.x, r.y, r.w, r.h).data;
    const scored = yellowButtons(px, r.w, r.h, H, r.x, r.y)
      .map((b) => ({ ...b, score: flashScore(sampleSquare(ctx, b)) }))
      .sort((a, b) => b.score - a.score);
    this.lastCandidates = scored;
    const best = scored[0];
    if (!best || best.score < FLASH_MIN_SCORE) { this.flashSeen = null; return; }
    const prev = this.flashSeen;
    if (prev && Math.hypot(prev.cx - best.cx, prev.cy - best.cy) <= H * 0.02) this.flashBtn = best;
    else this.flashSeen = best;
  }

  private minimap(ctx: CanvasRenderingContext2D, m: Box, out: SituationRead) {
    // Scan a margin beyond the frame: at your base the icon sits ON the edge
    // and a tight crop cuts its ring in half. Position is measured on the box.
    const pad = Math.round(m.h * 0.08);
    const x0 = Math.max(0, m.x - pad), y0 = Math.max(0, m.y - pad);
    const mw = m.w + pad * 2, mh = m.h + pad * 2;
    const px = ctx.getImageData(x0, y0, mw, mh).data;
    const n = mw * mh;
    const green = new Uint8Array(n);
    for (let i = 0; i < n; i++) {
      const rr = px[i * 4], gg = px[i * 4 + 1], bb = px[i * 4 + 2];
      green[i] = gg > 120 && gg - rr > 40 && gg - bb > 30 ? 1 : 0;
    }
    // Ring size relative to the map, so a resized minimap still matches.
    // The direction arrow on the ring and other icons overlapping it stretch
    // or clip the blob, so the size and roundness bounds are generous.
    const ringMin = Math.round(m.h * 0.06), ringMax = Math.round(m.h * 0.19);
    const seen = new Uint8Array(n), queue = new Int32Array(n);
    let best = 0, bx = 0, by = 0;
    for (let s = 0; s < n; s++) {
      if (!green[s] || seen[s]) continue;
      let head = 0, tail = 0, count = 0, minX = mw, maxX = 0, minY = mh, maxY = 0;
      queue[tail++] = s; seen[s] = 1;
      while (head < tail) {
        const p = queue[head++], x = p % mw, y = (p / mw) | 0;
        count++;
        if (x < minX) minX = x; if (x > maxX) maxX = x;
        if (y < minY) minY = y; if (y > maxY) maxY = y;
        // 8-way: at half resolution the thin ring only joins up diagonally.
        for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
          const qx = x + dx, qy = y + dy;
          if (qx < 0 || qy < 0 || qx >= mw || qy >= mh) continue;
          const q = qy * mw + qx;
          if (seen[q] || !green[q]) continue;
          seen[q] = 1; queue[tail++] = q;
        }
      }
      const bw = maxX - minX + 1, bh = maxY - minY + 1;
      const iconSized = bw >= ringMin && bw <= ringMax && bh >= ringMin && bh <= ringMax;
      const round = Math.abs(bw - bh) <= Math.max(3, Math.min(bw, bh) * 0.35);
      // The ring's centre must be on the map itself: the scan margin reaches
      // the item slots below it, and a green item icon there is not you.
      const cx = x0 + (minX + maxX) / 2, cy = y0 + (minY + maxY) / 2, mg = m.h * 0.04;
      const onMap = cx >= m.x - mg && cx <= m.x + m.w + mg && cy >= m.y - mg && cy <= m.y + m.h + mg;
      if (iconSized && round && onMap && count > best) { best = count; bx = cx; by = cy; }
    }
    if (!best) {
      // Another icon passing over yours hides the ring for a read or two:
      // hold the last position briefly rather than report "unknown".
      if (this.lastProgress != null && this.missed < 3) { this.missed++; out.meFound = true; out.progress = this.lastProgress; }
      return;
    }
    out.meFound = true;
    const u = Math.min(1, Math.max(0, (bx - m.x) / m.w));
    const v = Math.min(1, Math.max(0, 1 - (by - m.y) / m.h));
    out.progress = u + v;
    this.lastProgress = out.progress;
    this.missed = 0;
  }

  private flash(ctx: CanvasRenderingContext2D, b: Button, out: SituationRead) {
    const rad = Math.round(b.rad), s = rad * 2;
    const px = ctx.getImageData(Math.max(0, Math.round(b.cx) - rad), Math.max(0, Math.round(b.cy) - rad), s, s).data;
    let colour = 0, n = 0;
    for (let i = 0; i < s * s; i++) {
      const x = (i % s) - s / 2, y = ((i / s) | 0) - s / 2;
      if (x * x + y * y > (s / 2) * (s / 2) * 0.7) continue;
      const [, sat, val] = hsv(px[i * 4], px[i * 4 + 1], px[i * 4 + 2]);
      colour += sat * val;
      n++;
    }
    // Measured on three phones and two layouts: ready reads 0.45-0.47, the
    // greyed cooldown button 0.02-0.05. A fixed cut sits far from both; the
    // old "under 55% of the brightest seen" rule could be thrown by one glow.
    out.flashReady = colour / Math.max(1, n) >= FLASH_READY_COLOUR;
  }
}
