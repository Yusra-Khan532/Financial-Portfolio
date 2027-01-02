// Task #927: an offer document is asked for in parts. The first page's parts at once, the rest only when needed, nothing twice, and a failure is said.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { DocError, Parts, runs } from "./parts";

const P = 10, SIZE = 95, FILE = Uint8Array.from({ length: SIZE }, (_, i) => i);
let asked: string[] = [], answer: (range: string, n: number) => Response | Promise<Response>;
const part = (range: string) => { const [a, b] = range.slice(6).split("-").map(Number); return new Response(FILE.slice(a, b + 1), { status: 206, headers: { "content-length": String(b + 1 - a) } }); };
beforeEach(() => { asked = []; answer = part; vi.useFakeTimers({ shouldAdvanceTime: true, advanceTimeDelta: 200 });
  vi.stubGlobal("fetch", vi.fn(async (_u: string, o: RequestInit) => { const r = (o.headers as Record<string, string>).Range; asked.push(r); return answer(r, asked.length); })); });
afterEach(() => { vi.unstubAllGlobals(); vi.useRealTimers(); });

describe("the parts of a document (task #927)", () => {
  it("joins neighbours into one request", () => { expect(runs([0, 22, 24, 23, 0])).toEqual([[0, 1], [22, 25]]); expect(runs([])).toEqual([]); });
  it("asks for the first page's parts at once, and not again when they are read", async () => {
    const p = new Parts("/f", SIZE, P); p.first([0, 7, 8, 99]);
    expect(asked).toEqual(["bytes=0-9", "bytes=70-89"]);
    expect([...await p.read(70, 90)]).toEqual([...FILE.slice(70, 90)]); expect(asked).toHaveLength(2);
  });
  it("reads on in groups of four parts, up to the file's own end", async () => {
    const p = new Parts("/f", SIZE, P);
    expect([...await p.read(90, 95)]).toEqual([90, 91, 92, 93, 94]); expect(asked).toEqual(["bytes=80-94"]);
    await p.read(80, 90); expect(asked).toHaveLength(1);
  });
  it("tries three times, then says the document is gone; asked again later, it works", async () => {
    const p = new Parts("/f", SIZE, P); answer = () => new Response("{}", { status: 502 });
    await expect(p.read(0, 10)).rejects.toMatchObject({ kind: "gone" }); expect(asked).toHaveLength(3);
    answer = part; expect([...await p.read(0, 10)]).toEqual([...FILE.slice(0, 10)]);
  });
  it("a part that arrives short is asked for again", async () => {
    const p = new Parts("/f", SIZE, P); answer = (r, n) => (n === 1 ? new Response(FILE.slice(0, 3), { status: 206 }) : part(r));
    expect((await p.read(0, 10)).length).toBe(10); expect(asked).toHaveLength(2); expect(p.loaded).toBe(40);
  });
  it("a source that has stopped sending parts is told apart, so the page reads the whole file", async () => {
    answer = () => new Response(FILE, { status: 200 });
    await expect(new Parts("/f", SIZE, P).read(0, 10)).rejects.toMatchObject({ kind: "whole" }); expect(asked).toHaveLength(1);
  });
  it("leaving the page stops it quietly", async () => {
    const p = new Parts("/f", SIZE, P); answer = () => new Response("{}", { status: 502 });
    const r = p.read(0, 10).catch((e: DocError) => e.kind); p.close(); expect(await r).toBe("stopped");
  });
});
