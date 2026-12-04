import { readDigit } from "@/lib/timer-read";

/**
 * Reads the match HUD's numbers: the team kill score ("14 VS 18"), your own
 * K/D/A ("4/4/7") and your gold ("1803"), off the frames the second screen
 * already reads once a second.
 *
 * Nothing is assumed about where the HUD sits; players move and resize it.
 *
 *  - The score and K/D/A are found FROM THE CLOCK. Once the timer reader has
 *    confirmed where the clock is, the score row is the band just above it:
 *    your team's kills in blue, "VS", theirs in red, then your K/D/A in white
 *    further right (its slashes are too faint to register, which conveniently
 *    splits it into three numbers).
 *  - Gold sits under the coin icon. The coin is found anywhere on screen as a
 *    yellow blob that matches a template cut from a real frame (a real coin
 *    scores 0.97-1.00, other yellow things at most 0.71), must hold still for
 *    a second read, and is then locked.
 *
 * Digits are the clock's own templates: the score, K/D/A and gold use the
 * same face, and read at 0.88-0.98 on recorded frames. A number counts only
 * when every digit scores 0.6. Counts are shown once two reads agree, and
 * one that falls or jumps further than a fight could move it needs four.
 * Gold counts when two reads in a row are within 80g of each other.
 *
 * Measured on 120 frames of two recorded custom games (S24, 2026-12-03/04).
 * The same rules as the overlay's HudVision.java.
 */

const COIN_B64 =
  "u6lHtKFIdGIdcGAld18qgGAljmcinHElnnYhspEy2b9V7thu48xo0rpa1b5ixbNemYk0loU0dGEfcmAifWMikWscpncau4giv5gq7NZc+u9t485cuJQ/kGkklG0wkXA0imwkiGwndl8ie2IliGkionokvYYi0ZYn58ZP7uJvzrVRpoIunXgrlXAzhGAyelsoiWkahWsfcWAeeWYmkXEjsoInyowo2qEw7c9axrNOmHMko3oo3b9SzrBZgmIyeFowpnsjnngifGAXfmIelW8VvoQe0pEn2qs55cpcqIgwlGoklGsi17pI0rhNgGAtdlY1w4smw4wkroAhsIAmtIchyo4k0ZIn1Kw72b5VpHwrkGQikGgmzrJDzrZFgGArdFQwpnwlqoAlp4Arq34osIYpv4wuvoomxZ4z1rdRrIQxkmYhk2or0bRJ2MJEm4EqlHgxbFMecFgkb1oodFohgF8dh2QWkm0RsIYh0a1GtpU5mW4imG0nyaxA5M9K4s5S5M9YblcgaFQhZFQfalUXdlkggmYjlHQgqoIgxaE5xaZHroUxnW8kmXAjlHApjWwukHIuiGoqjGwyjGwujGwpimoqiGUkimUckW0epoQuu5Y6xpw8vpE3nHImjWkohmYqiGYsfGMlgGQqgmMug2Ewg2Mmf18ncVMqXkEiXD8Yd1gXooApsJI4qJE/mYQ4lH41kng0QDwmUkkoWU8rVUklST4kLiodICIhGBwfKyghRzwjU0IcalQdg2wqhHM0gnI4dmY0";
const CW = 16, CH = 12;
const COIN_MIN = 0.85;
const DIGIT_MIN = 0.6;

let coinTpl: Float64Array | null = null;
function coin(): Float64Array {
  if (coinTpl) return coinTpl;
  const bin = atob(COIN_B64);
  const t = new Float64Array(bin.length);
  for (let i = 0; i < bin.length; i++) t[i] = bin.charCodeAt(i);
  coinTpl = t;
  return t;
}

export interface HudRead {
  /** Team kills: yours and theirs. -1 until read. */
  ally: number;
  enemy: number;
  kills: number;
  deaths: number;
  assists: number;
  gold: number;
}

type Col = "B" | "R" | "W";
interface Blob { x: number; y: number; w: number; h: number; col: Col }

/** RGBA pixels of a region with helpers for brightness. */
interface Region { d: Uint8ClampedArray; w: number; h: number }

/** Text blobs by local contrast on the brightest channel (so blue and red
 *  digits count as bright), coloured by the mean of their own pixels. */
function textBlobs(r: Region, H: number, minH: number, maxH: number): { blobs: Blob[]; v: Float32Array } {
  const { d, w: bw, h: bh } = r;
  const v = new Float32Array(bw * bh);
  for (let i = 0; i < bw * bh; i++) v[i] = Math.max(d[i * 4], d[i * 4 + 1], d[i * 4 + 2]);
  const box = Math.max(5, Math.round(H * 0.03)), rr = Math.floor(box / 2);
  const ii = new Float64Array((bw + 1) * (bh + 1));
  for (let y = 0; y < bh; y++) {
    let row = 0;
    for (let x = 0; x < bw; x++) { row += v[y * bw + x]; ii[(y + 1) * (bw + 1) + x + 1] = ii[y * (bw + 1) + x + 1] + row; }
  }
  const m = new Uint8Array(bw * bh);
  for (let y = 0; y < bh; y++) for (let x = 0; x < bw; x++) {
    const xa = Math.max(0, x - rr), xb = Math.min(bw, x + rr + 1), ya = Math.max(0, y - rr), yb = Math.min(bh, y + rr + 1);
    const s = ii[yb * (bw + 1) + xb] - ii[ya * (bw + 1) + xb] - ii[yb * (bw + 1) + xa] + ii[ya * (bw + 1) + xa];
    m[y * bw + x] = v[y * bw + x] - s / ((xb - xa) * (yb - ya)) > 22 ? 1 : 0;
  }
  const lab = new Int32Array(bw * bh), queue = new Int32Array(bw * bh);
  const blobs: Blob[] = [];
  let next = 0;
  for (let s = 0; s < m.length; s++) {
    if (!m[s] || lab[s]) continue;
    next++;
    let head = 0, tail = 0, count = 0, minX = bw, maxX = 0, minY = bh, maxY = 0, sr = 0, sg = 0, sb = 0;
    queue[tail++] = s; lab[s] = next;
    while (head < tail) {
      const p = queue[head++], x = p % bw, y = (p / bw) | 0;
      count++; sr += d[p * 4]; sg += d[p * 4 + 1]; sb += d[p * 4 + 2];
      if (x < minX) minX = x; if (x > maxX) maxX = x;
      if (y < minY) minY = y; if (y > maxY) maxY = y;
      for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
        const qx = x + dx, qy = y + dy;
        if (qx < 0 || qy < 0 || qx >= bw || qy >= bh) continue;
        const q = qy * bw + qx;
        if (lab[q] || !m[q]) continue;
        lab[q] = next; queue[tail++] = q;
      }
    }
    const w = maxX - minX + 1, h = maxY - minY + 1;
    if (h < minH || h > maxH || w > 1.2 * h || count < 6) continue;
    const R = sr / count, G = sg / count, B = sb / count;
    const col: Col = B > R + 45 ? "B" : R > B + 45 && R > G + 30 ? "R" : "W";
    blobs.push({ x: minX, y: minY, w, h, col });
  }
  blobs.sort((a, b) => a.x - b.x);
  return { blobs, v };
}

/** A run of digits; -1 when any digit is unsure or there are too many. */
function readRun(run: Blob[], v: Float32Array, bw: number, bh: number, maxDigits: number): number {
  if (!run.length || run.length > maxDigits) return -1;
  let n = 0;
  for (const b of run) {
    const [dg, sc] = readDigit(v, bw, bh, [b.x, b.y, b.w, b.h]);
    if (dg < 0 || sc < DIGIT_MIN) return -1;
    n = n * 10 + dg;
  }
  return n;
}

/** Neighbouring blobs of one colour and row, as numbers are written. */
function groups(blobs: Blob[]): Blob[][] {
  const out: Blob[][] = [];
  for (const b of blobs) {
    const g = out[out.length - 1], last = g?.[g.length - 1];
    if (last && b.col === last.col && b.x - (last.x + last.w) <= 0.5 * b.h && Math.abs(b.y - last.y) <= 0.3 * b.h) g.push(b);
    else out.push([b]);
  }
  return out;
}

/** One unsteadied read of the score row: [ally, enemy, k, d, a]. */
export function scoreRow(r: Region, H: number): number[] {
  const res = [-1, -1, -1, -1, -1];
  const { blobs, v } = textBlobs(r, H, H * 0.010, H * 0.035);
  const gs = groups(blobs);
  const ai = gs.findIndex((g) => g[0].col === "B");
  const ei = gs.findIndex((g, i) => g[0].col === "R" && i > ai);
  if (ai >= 0) res[0] = readRun(gs[ai], v, r.w, r.h, 3);
  if (ei < 0) return res;
  res[1] = readRun(gs[ei], v, r.w, r.h, 3);
  // K/D/A: the first three white numbers after their score that sit like
  // one: same row and height, a slash's width apart. A stray icon glyph
  // between the score and the K/D/A once shifted all three along (deaths
  // read as 16 for a player on 8).
  const ws = gs.slice(ei + 1).filter((g) => g[0].col === "W");
  for (let i = 0; i + 2 < ws.length; i++) {
    const t = ws.slice(i, i + 3), h = t[0][0].h;
    const fits = t.every((g, k) => {
      if (Math.abs(g[0].h - h) > 0.25 * h || Math.abs(g[0].y - t[0][0].y) > 0.3 * h) return false;
      if (k === 0) return true;
      const prev = t[k - 1][t[k - 1].length - 1], gap = g[0].x - (prev.x + prev.w);
      return gap >= 0.3 * h && gap <= 1.6 * h;
    });
    if (!fits) continue;
    const n = t.map((g) => readRun(g, v, r.w, r.h, 2));
    if (n.every((x) => x >= 0)) { res[2] = n[0]; res[3] = n[1]; res[4] = n[2]; }
    break;
  }
  return res;
}

/** Gold under a coin box [x, y, w, h] (frame pixels); -1 when unsure. */
export function goldUnder(r: Region, coinH: number, H: number): number {
  const { blobs, v } = textBlobs(r, H, 0.45 * coinH, 1.0 * coinH);
  let best: Blob[] = [], cur: Blob[] = [];
  for (const b of blobs) {
    const last = cur[cur.length - 1];
    if (last && (b.x - (last.x + last.w) > 0.45 * b.h || Math.abs(b.y - last.y) > 0.2 * b.h)) cur = [];
    cur.push(b);
    if (cur.length > best.length) best = cur.slice();
  }
  return readRun(best, v, r.w, r.h, 5);
}

/** Mean RGB of a box in CW x CH cells, as the coin template was made. */
function cells(r: Region, bx: number, by: number, w: number, h: number): Float64Array {
  const acc = new Float64Array(CW * CH * 3), cnt = new Float64Array(CW * CH);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const sx = bx + x, sy = by + y;
    if (sx < 0 || sy < 0 || sx >= r.w || sy >= r.h) continue;
    const c = Math.min(CH - 1, Math.floor((y * CH) / h)) * CW + Math.min(CW - 1, Math.floor((x * CW) / w));
    const p = (sy * r.w + sx) * 4;
    acc[c * 3] += r.d[p]; acc[c * 3 + 1] += r.d[p + 1]; acc[c * 3 + 2] += r.d[p + 2];
    cnt[c]++;
  }
  for (let c = 0; c < cnt.length; c++) for (let k = 0; k < 3; k++) acc[c * 3 + k] /= Math.max(1, cnt[c]);
  return acc;
}

function ncc(a: Float64Array, b: Float64Array): number {
  let ma = 0, mb = 0;
  for (let i = 0; i < a.length; i++) { ma += a[i]; mb += b[i]; }
  ma /= a.length; mb /= b.length;
  let num = 0, da = 0, db = 0;
  for (let i = 0; i < a.length; i++) { const x = a[i] - ma, y = b[i] - mb; num += x * y; da += x * x; db += y * y; }
  return da > 0 && db > 0 ? num / Math.sqrt(da * db) : 0;
}

export function coinScore(r: Region, box: number[]): number {
  return ncc(cells(r, box[0], box[1], box[2], box[3]), coin());
}

/** Every coin-shaped yellow blob in a frame, best template match first. */
export function findCoins(r: Region, H: number): { box: number[]; score: number }[] {
  const c = Math.max(2, Math.round(H * 0.006));
  const gw = Math.floor(r.w / c), gh = Math.floor(r.h / c);
  const cell = new Uint8Array(gw * gh);
  for (let gy = 0; gy < gh; gy++) for (let gx = 0; gx < gw; gx++) {
    let yel = 0;
    for (let y = gy * c; y < gy * c + c; y++) for (let x = gx * c; x < gx * c + c; x++) {
      const p = (y * r.w + x) * 4, R = r.d[p], G = r.d[p + 1], B = r.d[p + 2];
      if (R > 150 && G > 110 && R - B > 80 && G - B > 50 && R >= G - 10) yel++;
    }
    cell[gy * gw + gx] = yel >= 0.3 * c * c ? 1 : 0;
  }
  const lab = new Int32Array(gw * gh), queue = new Int32Array(gw * gh);
  const out: { box: number[]; score: number }[] = [];
  let next = 0;
  for (let s = 0; s < cell.length; s++) {
    if (!cell[s] || lab[s]) continue;
    next++;
    let head = 0, tail = 0, minX = gw, maxX = 0, minY = gh, maxY = 0;
    queue[tail++] = s; lab[s] = next;
    while (head < tail) {
      const p = queue[head++], x = p % gw, y = (p / gw) | 0;
      if (x < minX) minX = x; if (x > maxX) maxX = x;
      if (y < minY) minY = y; if (y > maxY) maxY = y;
      for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
        const qx = x + dx, qy = y + dy;
        if (qx < 0 || qy < 0 || qx >= gw || qy >= gh) continue;
        const q = qy * gw + qx;
        if (lab[q] || !cell[q]) continue;
        lab[q] = next; queue[tail++] = q;
      }
    }
    const box = [minX * c, minY * c, (maxX - minX + 1) * c, (maxY - minY + 1) * c];
    if (box[3] < H * 0.025 || box[3] > H * 0.08 || box[2] / box[3] < 0.9 || box[2] / box[3] > 2.0) continue;
    out.push({ box, score: coinScore(r, box) });
  }
  return out.sort((a, b) => b.score - a.score);
}

/** A count shown only once two reads agree. Counts never fall, and rise by
 *  at most `step` at a time, so a value that does either needs four. */
class Steady {
  value = -1;
  private last = -1;
  private count = 0;
  constructor(private readonly step: number) {}
  feed(v: number) {
    if (v < 0) return;
    if (v === this.last) this.count++; else { this.last = v; this.count = 1; }
    const odd = this.value >= 0 && (v < this.value || v > this.value + this.step);
    if (this.count >= (odd ? 4 : 2)) this.value = v;
  }
}

/** Gold moves every second, so two reads in a row never match exactly: a
 *  read counts when the one before it was within 80g. A lone misread is
 *  never near its neighbours. */
class SteadyGold {
  value = -1;
  private last = -1;
  feed(v: number) {
    if (v < 0) return;
    if (this.last >= 0 && Math.abs(v - this.last) <= 80) this.value = v;
    this.last = v;
  }
}

const counters = () => [new Steady(5), new Steady(5), new Steady(3), new Steady(2), new Steady(4)];

export class HudReader {
  private steady = counters();
  private gold = new SteadyGold();
  private coinBox: number[] | null = null;
  private coinMisses = 0;
  private pending: number[] | null = null;
  private reads = 0;

  reset() {
    this.steady = counters();
    this.gold = new SteadyGold();
    this.coinBox = null; this.coinMisses = 0; this.pending = null; this.reads = 0;
  }

  get state(): HudRead {
    const v = this.steady.map((s) => s.value);
    return { ally: v[0], enemy: v[1], kills: v[2], deaths: v[3], assists: v[4], gold: this.gold.value };
  }

  /** One read. `clock` is where the timer reader has locked the clock. */
  read(ctx: CanvasRenderingContext2D, rect: { x: number; y: number; w: number; h: number },
    clock: { x: number; y: number; h: number } | null): HudRead {
    const H = rect.h;
    const grab = (x: number, y: number, w: number, h: number): Region => ({ d: ctx.getImageData(x, y, w, h).data, w, h });
    this.reads++;
    if (clock) {
      const th = clock.h;
      const x0 = Math.max(rect.x, clock.x - 4 * th), x1 = Math.min(rect.x + rect.w, clock.x + 20 * th);
      const y0 = Math.max(rect.y, clock.y - Math.round(2.6 * th)), y1 = clock.y - Math.round(0.1 * th);
      if (y1 - y0 >= 4 && x1 > x0) {
        const row = scoreRow(grab(x0, y0, x1 - x0, y1 - y0), H);
        for (let i = 0; i < 5; i++) this.steady[i].feed(row[i]);
      }
    }
    if (!this.coinBox) {
      // The whole-frame coin search is the expensive part: every third read.
      if (this.reads % 3 === 1) {
        const all = grab(rect.x, rect.y, rect.w, rect.h);
        const best = findCoins(all, H)[0];
        if (best && best.score >= COIN_MIN) {
          const b = best.box, p = this.pending, tol = Math.max(3, H * 0.01);
          if (p && Math.abs(p[0] - b[0]) <= tol && Math.abs(p[1] - b[1]) <= tol) {
            this.coinBox = [b[0] + rect.x, b[1] + rect.y, b[2], b[3]];
            this.pending = null;
          } else this.pending = b;
        } else this.pending = null;
      }
    }
    if (this.coinBox) {
      const [bx, by, bw, bh] = this.coinBox;
      const x0 = Math.max(rect.x, Math.round(bx - 0.9 * bw)), x1 = Math.min(rect.x + rect.w, Math.round(bx + 1.9 * bw));
      const y0 = Math.max(rect.y, by), y1 = Math.min(rect.y + rect.h, Math.round(by + 2.0 * bh));
      const r = grab(x0, y0, x1 - x0, y1 - y0);
      if (coinScore(r, [bx - x0, by - y0, bw, bh]) >= COIN_MIN) {
        this.coinMisses = 0;
        const dy = Math.round(0.6 * bh);
        const sub: Region = { d: r.d.subarray(dy * r.w * 4), w: r.w, h: r.h - dy };
        this.gold.feed(goldUnder(sub, bh, H));
      } else if (++this.coinMisses >= 30) {
        this.coinBox = null;
        this.coinMisses = 0;
      }
    }
    return this.state;
  }
}

export type Standing = "ahead" | "even" | "behind";

/** Ahead, even or behind on team kills, with what to do about it. The
 *  margin grows with the game: 3 kills early, a fifth of all kills later. */
export function standing(ally: number, enemy: number, secs: number): { state: Standing; line: string } | null {
  if (ally < 0 || enemy < 0) return null;
  const diff = ally - enemy, margin = Math.max(3, Math.round(0.2 * (ally + enemy)));
  const score = `${ally} v ${enemy}`;
  const stage = secs < 300 ? 0 : secs < 600 ? 1 : 2;
  if (diff >= margin) {
    return { state: "ahead", line: [
      `Ahead ${score}: press it. Invade, or take the next Dragon.`,
      `Ahead ${score}: group and take towers and Herald before they recover.`,
      `Ahead ${score}: force Baron or Elder while they are down.`,
    ][stage] };
  }
  if (diff <= -margin) {
    return { state: "behind", line: [
      `Behind ${score}: farm safely, ward your jungle, and wait for them to overextend.`,
      `Behind ${score}: stay together, give up far objectives, catch whoever splits.`,
      `Behind ${score}: defend at your towers. One good fight can turn it.`,
    ][stage] };
  }
  return { state: "even", line: `Even ${score}` };
}

/** Too many deaths of your own to keep fighting the same way. */
export function deathWarning(kills: number, deaths: number): string | null {
  if (deaths < 3 || deaths < kills + 3) return null;
  return `You have died ${deaths} times: play safer until your next item.`;
}
