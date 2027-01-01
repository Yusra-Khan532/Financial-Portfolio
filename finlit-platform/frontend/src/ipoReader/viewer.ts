// Task #927: PDF.js on our own page (self-hosted, loaded only by the reader). Its own viewer component draws only the pages near the screen, keeps the
// text selectable and searches it; this file feeds it the document's parts and gives the page a few plain verbs. The PDF is never stored.
import * as pdfjs from "pdfjs-dist/legacy/build/pdf.mjs";          // legacy build: also runs on iPhones and Androids a few years old
import type { PDFDocumentLoadingTask, PDFDocumentProxy } from "pdfjs-dist/legacy/build/pdf.mjs";
import type { PDFViewer as Viewer } from "pdfjs-dist/legacy/web/pdf_viewer.mjs";
import "pdfjs-dist/legacy/web/pdf_viewer.css";
import { ask, DocError, type Parts } from "./parts";

const FILES = `${import.meta.env.BASE_URL}assets/pdfjs-${pdfjs.version}/`;        // its worker, character maps and the standard fonts, served by us (vite.config.ts)
pdfjs.GlobalWorkerOptions.workerSrc = FILES + "pdf.worker.min.mjs";
// a document left while its parts are on their way: PDF.js gives up each open read with its own AbortException, which nobody waits for. Only that one is kept out of the log
addEventListener("unhandledrejection", (e) => { if (e.reason instanceof pdfjs.AbortException) e.preventDefault(); });
const worker = new pdfjs.PDFWorker();     // started at once, so it loads beside the document's first parts
const web = import("pdfjs-dist/legacy/web/pdf_viewer.mjs");                 // reads the library from globalThis.pdfjsLib, which the import above has set

export type Item = { title: string; dest: unknown; items: Item[] };
export type Found = { state: "none" | "found" | "looking"; at: number; of: number };
export type Events = { first: () => void; pages: (n: number) => void; page: (n: number) => void; scale: (pct: number, fit: boolean) => void; found: (f: Found) => void;
  contents: (i: Item[]) => void; trouble: () => void };
export type Opened = { go: (n: number) => void; zoom: (steps: number) => void; fit: () => void; find: (q: string, how: "new" | "next" | "prev") => void; to: (dest: unknown) => void;
  again: () => void; close: () => void };
export type Source = { parts: Parts } | { url: string; bytes: number | null; progress: (got: number, of: number | null) => void };

class Transport extends pdfjs.PDFDataRangeTransport {
  private failed = new Map<number, number>();
  constructor(private parts: Parts, private trouble: () => void) { super(parts.size, null as never); }
  requestDataRange(begin: number, end: number): void {
    this.parts.read(begin, end).then((d) => this.onDataRange(begin, d), (e: unknown) => {
      if (e instanceof DocError && e.kind === "stopped") return;
      this.failed.set(begin, end); this.trouble();
    });
  }
  again(): void { const f = [...this.failed]; this.failed.clear(); f.forEach(([a, b]) => this.requestDataRange(a, b)); }
  get failing(): boolean { return this.failed.size > 0; }
}

export async function open(box: HTMLDivElement, from: Source, on: Events, phone: boolean): Promise<Opened> {
  const stop = new AbortController();
  const settings = { worker, disableAutoFetch: true, disableStream: true, useWasm: false, cMapUrl: FILES + "cmaps/", cMapPacked: true, standardFontDataUrl: FILES + "standard_fonts/",
    wasmUrl: FILES + "wasm/", enableXfa: false, verbosity: 0 };
  let task: PDFDocumentLoadingTask, transport: Transport | null = null, ready = false, fail: (e: Error) => void = () => {};
  const broken = new Promise<never>((_, no) => { fail = no; });
  broken.catch(() => {});
  if ("parts" in from) {
    transport = new Transport(from.parts, () => (ready ? on.trouble() : fail(new DocError("gone"))));
    task = pdfjs.getDocument({ ...settings, range: transport, rangeChunkSize: from.parts.part });
  } else {
    let got = 0;
    const data = await ask(from.url, null, stop.signal, (n, total) => { got += n; from.progress(got, total ?? from.bytes); });
    task = pdfjs.getDocument({ ...settings, data });
  }
  task.promise.catch(() => {});       // also rejected when the page is left: nobody is waiting then
  let doc: PDFDocumentProxy, v: typeof import("pdfjs-dist/legacy/web/pdf_viewer.mjs");
  try { [doc, v] = await Promise.race([Promise.all([task.promise, web]), broken]); } catch (e) { void task.destroy(); throw e; }

  const bus = new v.EventBus(), links = new v.PDFLinkService({ eventBus: bus, externalLinkTarget: 2, externalLinkRel: "noopener noreferrer nofollow" });
  const finder = new v.PDFFindController({ eventBus: bus, linkService: links });
  const viewer: Viewer = new v.PDFViewer({ container: box, eventBus: bus, linkService: links, findController: finder, annotationMode: pdfjs.AnnotationMode.ENABLE,
    enableAutoLinking: false, removePageBorders: phone, maxCanvasPixels: phone ? 5_242_880 : 16_777_216 } as ConstructorParameters<typeof v.PDFViewer>[0]);
  links.setViewer(viewer);
  const wide = () => (phone ? "page-width" : "auto");           // "auto": the page's width, never larger than a comfortable reading size on a wide screen
  const fits = () => ["page-width", "auto"].includes(viewer.currentScaleValue ?? "");
  bus.on("pagesinit", () => { viewer.currentScaleValue = wide(); });
  bus.on("pagechanging", (e: { pageNumber: number }) => on.page(e.pageNumber));
  bus.on("scalechanging", () => on.scale(Math.round(viewer.currentScale * 100), fits()));
  let first = false;
  const drawn = new Promise<void>((ok) => bus.on("pagerendered", () => { if (!first) { first = true; on.first(); ok(); } }));
  const counts = { current: 0, total: 0 };
  const tell = (state: Found["state"]) => on.found({ state, at: counts.current, of: counts.total });
  let state: Found["state"] = "none";
  bus.on("updatefindmatchescount", (e: { matchesCount: typeof counts }) => { Object.assign(counts, e.matchesCount); tell(counts.total ? "found" : state); });
  bus.on("updatefindcontrolstate", (e: { state: number; matchesCount: typeof counts }) => {
    Object.assign(counts, e.matchesCount); state = e.state === v.FindState.PENDING ? "looking" : e.state === v.FindState.NOT_FOUND ? "none" : "found"; tell(state); });
  viewer.setDocument(doc); links.setDocument(doc, null);
  on.pages(doc.numPages);

  // the window or the phone turned: a fitted page is fitted again
  const ro = new ResizeObserver(() => { const s = viewer.currentScaleValue; if (viewer.pagesCount && s && fits()) viewer.currentScaleValue = s; viewer.update(); });
  ro.observe(box);
  const at = (x: number, y: number) => [x, y];
  // two fingers zoom the document, not the page around it; Ctrl and the wheel do the same
  let span = 0;
  const gap = (t: TouchList) => Math.hypot(t[0].clientX - t[1].clientX, t[0].clientY - t[1].clientY);
  const touchStart = (e: TouchEvent) => { span = e.touches.length === 2 ? gap(e.touches) : 0; };
  const touchMove = (e: TouchEvent) => {
    if (e.touches.length !== 2 || !span) return;
    e.preventDefault();
    const g = gap(e.touches), f = g / span;
    if (Math.abs(f - 1) < 0.01) return;
    span = g;
    viewer.updateScale({ drawingDelay: 400, scaleFactor: f, origin: at((e.touches[0].clientX + e.touches[1].clientX) / 2, (e.touches[0].clientY + e.touches[1].clientY) / 2) });
  };
  const wheel = (e: WheelEvent) => { if (!e.ctrlKey && !e.metaKey) return; e.preventDefault(); viewer.updateScale({ drawingDelay: 400, scaleFactor: Math.exp(-e.deltaY / 200), origin: at(e.clientX, e.clientY) }); };
  const still = (e: Event) => e.preventDefault();         // Safari's own pinch event
  const o = { signal: stop.signal, passive: false };
  box.addEventListener("touchstart", touchStart, { signal: stop.signal, passive: true }); box.addEventListener("touchmove", touchMove, o);
  box.addEventListener("wheel", wheel, o); box.addEventListener("gesturestart", still, o);

  try { await Promise.race([drawn, broken]); } catch (e) { ro.disconnect(); stop.abort(); void task.destroy(); throw e; }
  ready = true;
  if (transport?.failing) on.trouble();
  void doc.getOutline().then((x) => on.contents((x ?? []) as unknown as Item[]), () => {});
  const find = (q: string, how: "new" | "next" | "prev") => bus.dispatch("find", { source: box, type: how === "new" ? "" : "again", query: q, caseSensitive: false, entireWord: false, highlightAll: true,
    findPrevious: how === "prev", matchDiacritics: false });
  return {
    go: (n) => { viewer.currentPageNumber = Math.min(Math.max(1, n), doc.numPages); },
    zoom: (steps) => viewer.updateScale({ steps, drawingDelay: 0 }),
    fit: () => { viewer.currentScaleValue = "page-width"; },
    find, to: (d) => void links.goToDestination(d as string), again: () => transport?.again(),
    close: () => { stop.abort(); ro.disconnect(); viewer.setDocument(null as never); links.setDocument(null, null); void task.destroy(); },
  };
}
