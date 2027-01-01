// Task #927: the bytes of an offer document, asked from our own endpoint (/api/ipo-docs/<id>/file) a few parts at a time. The parts that hold the first
// page are known beforehand (the job measured them), so they are asked for at once, before PDF.js has even loaded; the rest only when a page needs it.
export const GROUP = 4;              // parts asked for together when the document is being read on: fewer, larger requests
const TRIES = 3;

export class DocError extends Error { constructor(public kind: "gone" | "busy" | "whole" | "stopped") { super(kind); } }
const wait = (ms: number, stop: AbortSignal) => new Promise<void>((ok) => { const t = setTimeout(ok, ms); stop.addEventListener("abort", () => { clearTimeout(t); ok(); }, { once: true }); });

/** One request with two more tries; the answer's body, counted as it arrives. */
export async function ask(url: string, range: [number, number] | null, stop: AbortSignal, arrived: (n: number, total: number | null) => void): Promise<Uint8Array> {
  for (let go = 1; ; go++) {
    let pause = 700 * go, kind: DocError["kind"] = "gone", seen = 0;
    try {
      const r = await fetch(url, { headers: range ? { Range: `bytes=${range[0]}-${range[1] - 1}` } : {}, signal: stop, cache: "no-store" });
      if (range && r.status === 200) { void r.body?.cancel(); throw new DocError("whole"); }          // the source has stopped sending parts
      if (r.status === 429 || r.status === 503) { kind = "busy"; pause = Math.min(60, Number(r.headers.get("retry-after")) || 5) * 1000; }
      if (r.status === 404) throw new DocError("gone");
      if (r.ok && r.body) {
        const total = Number(r.headers.get("content-length")) || null, bits: Uint8Array[] = [], rd = r.body.getReader();
        for (;;) { const { done, value } = await rd.read(); if (done) break; bits.push(value); seen += value.length; arrived(value.length, total); }
        if (range ? seen === range[1] - range[0] : !total || seen === total) { const out = new Uint8Array(seen); let at = 0; for (const b of bits) { out.set(b, at); at += b.length; } return out; }
      }
    } catch (e) {
      if (stop.aborted) throw new DocError("stopped");
      if (e instanceof DocError) throw e;
    }
    if (seen) arrived(-seen, null);
    if (go >= TRIES) throw new DocError(kind);
    await wait(pause, stop);
    if (stop.aborted) throw new DocError("stopped");
  }
}

/** Part numbers as runs: [0, 22, 23, 24] -> [0, 1), [22, 25). Pure: tested. */
export function runs(parts: number[]): [number, number][] {
  const out: [number, number][] = [];
  for (const p of [...new Set(parts)].sort((a, b) => a - b)) { const last = out[out.length - 1]; if (last && last[1] === p) last[1] = p + 1; else out.push([p, p + 1]); }
  return out;
}

export class Parts {
  private held = new Map<number, Promise<Uint8Array>>();
  private given = new Set<number>();          // handed to PDF.js, which keeps them: never asked for again
  private stop = new AbortController();
  loaded = 0;
  constructor(readonly url: string, readonly size: number, readonly part: number, private arrived: () => void = () => {}) {}
  private count = (n: number) => { this.loaded += n; this.arrived(); };

  private fetchRun([a, b]: [number, number]): void {
    const from = a * this.part, to = Math.min(this.size, b * this.part);
    const all = ask(this.url, [from, to], this.stop.signal, this.count);
    for (let i = a; i < b; i++) {
      const p = all.then((d) => d.subarray((i - a) * this.part, Math.min(d.length, (i - a + 1) * this.part)));
      p.catch(() => { if (this.held.get(i) === p) this.held.delete(i); });       // so "Try again" asks again
      this.held.set(i, p);
    }
  }
  /** Asked for at once: the parts of the first page. */
  first(parts: number[]): void {
    const last = Math.ceil(this.size / this.part);
    runs(parts.filter((p) => p >= 0 && p < last && !this.held.has(p) && !this.given.has(p))).forEach((r) => this.fetchRun(r));
  }
  /** The bytes [begin, end), from the parts held or asked for now. */
  async read(begin: number, end: number): Promise<Uint8Array> {
    const a = Math.floor(begin / this.part), b = Math.ceil(end / this.part), last = Math.ceil(this.size / this.part);
    const need: number[] = [];
    for (let i = a; i < b; i++) if (!this.held.has(i)) need.push(i);
    if (need.length) {
      const wide = new Set(need);
      for (const i of need) for (let k = i - (i % GROUP); k < Math.min(last, i - (i % GROUP) + GROUP); k++) if (!this.held.has(k) && !this.given.has(k)) wide.add(k);
      runs([...wide]).forEach((r) => this.fetchRun(r));
    }
    const got = await Promise.all(Array.from({ length: b - a }, (_, k) => this.held.get(a + k)!));
    const out = new Uint8Array(Math.min(end, this.size) - begin);
    got.forEach((d, k) => { const at = (a + k) * this.part, from = Math.max(begin, at), to = Math.min(end, at + d.length); out.set(d.subarray(from - at, to - at), from - begin); });
    for (let i = a; i < b; i++) { this.held.delete(i); this.given.add(i); }
    return out;
  }
  close(): void { this.stop.abort(); this.held.clear(); }
}
