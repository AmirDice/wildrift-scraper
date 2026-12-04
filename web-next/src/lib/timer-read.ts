/**
 * Reads the match clock ("07:11") off a mirrored match frame, so the second
 * screen knows the real game time instead of guessing it from when the draft
 * ended (the guess was 13-30 s off on a real phone).
 *
 * The same rules as the phone app's TimerVision.java:
 *  - the top tenth of the right half is searched for the clock's SHAPE: four
 *    digit-sized blobs of one height, a pair, the colon's gap, a pair. Text is
 *    found by local contrast, since the clock is dim grey over the game world;
 *  - digits are read against templates cut from 400 real clock digits;
 *    measured 88/89 right at full resolution (7/89 at half);
 *  - health bars and gold amounts in the same corner can look like "dd:dd",
 *    so a position is trusted only once two reads there differ by the wall
 *    time between them, then locked (63/63 right replaying two recorded
 *    matches, none wrong).
 */

const DIGITS_B64 = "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";
const TW = 12, TH = 16;
const MIN_DIGIT = 0.5;

let tpl: Float32Array[] | null = null;

function standardise(v: Float32Array): Float32Array {
  let m = 0;
  for (const x of v) m += x;
  m /= v.length;
  let s = 0;
  for (const x of v) s += (x - m) * (x - m);
  s = Math.sqrt(s / v.length) + 1e-6;
  return v.map((x) => (x - m) / s);
}

function templates(): Float32Array[] {
  if (tpl) return tpl;
  const bin = typeof atob === "function" ? atob(DIGITS_B64) : Buffer.from(DIGITS_B64, "base64").toString("binary");
  const out: Float32Array[] = [];
  for (let d = 0; d < 10; d++) {
    const v = new Float32Array(TW * TH);
    for (let i = 0; i < v.length; i++) v[i] = bin.charCodeAt(d * TW * TH + i);
    out.push(standardise(v));
  }
  tpl = out;
  return out;
}

/** Best digit for one blob [x, y, w, h] of a greyscale strip, with its
 *  score (-2 when the blob runs off the strip). Shared with hud-read.ts. */
export function readDigit(g: Float32Array, bw: number, bh: number, rc: number[]): [number, number] {
  const t = templates();
  const px = (c: Float32Array, w: number, h: number, x: number, y: number) => c[Math.max(0, Math.min(h - 1, y)) * w + Math.max(0, Math.min(w - 1, x))];
  const x0 = rc[0] - 1, y0 = rc[1] - 1, w = rc[2] + 2, h = rc[3] + 2;
  if (x0 < 0 || y0 < 0 || x0 + w > bw || y0 + h > bh) return [-1, -2];
  const c = new Float32Array(w * h);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) c[y * w + x] = g[(y0 + y) * bw + x0 + x];
  const border: number[] = [];
  for (let x = 0; x < w; x++) border.push(c[x], c[(h - 1) * w + x]);
  for (let y = 0; y < h; y++) border.push(c[y * w], c[y * w + w - 1]);
  border.sort((a, b) => a - b);
  const bg = border[border.length >> 1];
  let mx = 0;
  for (let i = 0; i < c.length; i++) { c[i] = Math.max(0, c[i] - bg); mx = Math.max(mx, c[i]); }
  if (mx <= 0) return [-1, -2];
  const v = new Float32Array(TW * TH);
  for (let y = 0; y < TH; y++) for (let x = 0; x < TW; x++) {
    const sx = ((x + 0.5) * w) / TW - 0.5, sy = ((y + 0.5) * h) / TH - 0.5;
    const ix = Math.floor(sx), iy = Math.floor(sy), fx = sx - ix, fy = sy - iy;
    const a = px(c, w, h, ix, iy), b = px(c, w, h, ix + 1, iy), cc = px(c, w, h, ix, iy + 1), dd = px(c, w, h, ix + 1, iy + 1);
    v[y * TW + x] = (((a * (1 - fx) + b * fx) * (1 - fy) + (cc * (1 - fx) + dd * fx) * fy) / mx) * 255;
  }
  const sv = standardise(v);
  let best = -1, bestS = -2;
  for (let d = 0; d < 10; d++) {
    let sc = 0;
    for (let i = 0; i < sv.length; i++) sc += sv[i] * t[d][i];
    sc /= sv.length;
    if (sc > bestS) { bestS = sc; best = d; }
  }
  return [best, bestS];
}

export interface ClockCandidate { x: number; y: number; h: number; secs: number }

/** Every clock-shaped reading in a greyscale strip. Exported for tests. */
export function clockCandidates(g: Float32Array, bw: number, bh: number, H: number): ClockCandidate[] {
  // Local contrast: brighter than the mean of the box around it (integral image).
  const box = Math.max(5, Math.round(H * 0.03)), r = Math.floor(box / 2);
  const ii = new Float64Array((bw + 1) * (bh + 1));
  for (let y = 0; y < bh; y++) {
    let row = 0;
    for (let x = 0; x < bw; x++) { row += g[y * bw + x]; ii[(y + 1) * (bw + 1) + x + 1] = ii[y * (bw + 1) + x + 1] + row; }
  }
  const m = new Uint8Array(bw * bh);
  for (let y = 0; y < bh; y++) for (let x = 0; x < bw; x++) {
    const xa = Math.max(0, x - r), xb = Math.min(bw, x + r + 1), ya = Math.max(0, y - r), yb = Math.min(bh, y + r + 1);
    const s = ii[yb * (bw + 1) + xb] - ii[ya * (bw + 1) + xb] - ii[yb * (bw + 1) + xa] + ii[ya * (bw + 1) + xa];
    m[y * bw + x] = g[y * bw + x] - s / ((xb - xa) * (yb - ya)) > 18 ? 1 : 0;
  }
  // Blobs, 8-way.
  const lab = new Int32Array(bw * bh), queue = new Int32Array(bw * bh);
  const blobs: [number, number, number, number][] = [];
  let next = 0;
  for (let s = 0; s < m.length; s++) {
    if (!m[s] || lab[s]) continue;
    next++;
    let head = 0, tail = 0, count = 0, minX = bw, maxX = 0, minY = bh, maxY = 0;
    queue[tail++] = s; lab[s] = next;
    while (head < tail) {
      const p = queue[head++], x = p % bw, y = (p / bw) | 0;
      count++;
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
    if (h >= H * 0.009 && h <= H * 0.03 && w <= h && count >= 5) blobs.push([minX, minY, w, h]);
  }
  blobs.sort((a, b) => a[0] - b[0]);
  const same = (a: number[], b: number[]) => Math.abs(a[3] - b[3]) <= 2 && Math.abs(a[1] - b[1]) <= 2;
  const pairs = (a: number[], b: number[]) => { if (!same(a, b)) return false; const gap = b[0] - (a[0] + a[2]); return gap >= -1 && gap <= 0.45 * a[3]; };
  const digit = (rc: number[]): number => { const [d, sc] = readDigit(g, bw, bh, rc); return sc < MIN_DIGIT ? -1 : d; };
  const out: ClockCandidate[] = [];
  const n = blobs.length;
  for (let a = 0; a < n; a++) for (let b = a + 1; b < n; b++) {
    const A = blobs[a], B = blobs[b];
    if (!pairs(A, B)) continue;
    for (let c = b + 1; c < n; c++) {
      const C = blobs[c];
      if (!same(A, C)) continue;
      const g2 = C[0] - (B[0] + B[2]);
      if (g2 < 0.3 * A[3] || g2 > 1.3 * A[3]) continue;
      for (let d = c + 1; d < n; d++) {
        const D = blobs[d];
        if (!pairs(C, D) || !same(A, D) || D[0] + D[2] - A[0] > 4.5 * A[3]) continue;
        const ds = [A, B, C, D].map(digit);
        if (ds.some((x) => x < 0) || ds[2] > 5 || ds[0] > 5) continue;   // mm:ss, under an hour
        out.push({ x: A[0], y: A[1], h: A[3], secs: (ds[0] * 10 + ds[1]) * 60 + ds[2] * 10 + ds[3] });
      }
    }
  }
  return out;
}

export class TimerReader {
  private lockX = -1; private lockY = -1; private lockH = 0; private lockMisses = 0;
  private lastSecs = -1; private lastWall = 0;
  private prev: ClockCandidate[] = []; private prevWall = 0;

  reset() { this.lockX = this.lockY = -1; this.lockMisses = 0; this.lastSecs = -1; this.prev = []; }

  get locked() { return this.lockX >= 0; }

  /** Where the confirmed clock sits (first digit's left/top, digit height),
   *  in frame pixels. hud-read.ts finds the score and KDA from here. */
  get lock(): { x: number; y: number; h: number } | null {
    return this.lockX >= 0 ? { x: this.lockX, y: this.lockY, h: this.lockH } : null;
  }

  /** Seconds on the match clock, or -1. */
  read(ctx: CanvasRenderingContext2D, rect: { x: number; y: number; w: number; h: number }, wallMs: number): number {
    const H = rect.h, x0 = rect.x + Math.floor(rect.w / 2), bw = rect.x + rect.w - x0, bh = Math.max(10, Math.round(H * 0.1));
    const d = ctx.getImageData(x0, rect.y, bw, bh).data;
    const g = new Float32Array(bw * bh);
    for (let i = 0; i < bw * bh; i++) g[i] = 0.299 * d[i * 4] + 0.587 * d[i * 4 + 1] + 0.114 * d[i * 4 + 2];
    const cs = clockCandidates(g, bw, bh, H).map((c) => ({ ...c, x: c.x + x0 }));
    const tol = Math.max(3, Math.round(H * 0.01));
    if (this.lockX >= 0) {
      for (const c of cs) {
        if (Math.abs(c.x - this.lockX) > tol || Math.abs(c.y - this.lockY) > tol) continue;
        const expect = this.lastSecs + Math.round((wallMs - this.lastWall) / 1000);
        if (this.lastSecs < 0 || Math.abs(c.secs - expect) <= 3) {
          this.lockMisses = 0; this.lastSecs = c.secs; this.lastWall = wallMs; this.lockH = c.h;
          return c.secs;
        }
      }
      if (++this.lockMisses >= 10) this.reset();
      return -1;
    }
    for (const c of cs) for (const p of this.prev) {
      if (Math.abs(c.x - p.x) > tol || Math.abs(c.y - p.y) > tol) continue;
      const dWall = (wallMs - this.prevWall) / 1000;
      if (dWall < 1.5 || dWall > 120) continue;
      if (Math.abs(c.secs - p.secs - dWall) <= 1.5) {
        this.lockX = c.x; this.lockY = c.y; this.lockH = c.h; this.lockMisses = 0; this.lastSecs = c.secs; this.lastWall = wallMs;
        this.prev = [];
        return c.secs;
      }
    }
    this.prev = cs;
    this.prevWall = wallMs;
    return -1;
  }
}
