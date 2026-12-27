// @vitest-environment jsdom
// Task #849: the replaced clips, preview pictures and tour are asked for at one fresh address everywhere. If the page's first draw and golive.js named two
// addresses for the tour, the browser would load it twice; without the mark, caches would keep the old logo for hours.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { cleanup, render } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import { LandingMarkup } from "./r926/Landing926";
import { MEDIA_V } from "./mediaVersion";
import { TOURS } from "../pages/Home";

const read = (f: string) => readFileSync(resolve(process.cwd(), "src", f), "utf8");

afterEach(cleanup);

describe("task #849: the landing page's media addresses", () => {
  it("the tour has the same address in the first draw and in the theme switch", () => {
    const { container } = render(<MemoryRouter><LandingMarkup tour={TOURS.light} /></MemoryRouter>);
    const v = container.querySelector<HTMLVideoElement>("video.lp-tour")!;
    expect(v.getAttribute("src")).toBe(TOURS.light.src);
    expect(v.dataset.dark).toBe(TOURS.light.src);   // the dark recording plays on the light page
    expect(v.dataset.light).toBe(TOURS.dark.src);
    for (const t of Object.values(TOURS)) expect(t.src.endsWith(".mp4" + MEDIA_V)).toBe(true);
  });
  it("no source names a tour file, a clip or a preview picture without the mark", () => {
    for (const f of ["landing/golive.js", "landing/r926/page.html", "pages/Home.tsx"])
      for (const m of read(f).matchAll(/720p\.mp4(.{0,12})/g)) expect(m[1], f).toMatch(/MEDIA_V|^\{\{V\}\}/);   // {{V}} is MEDIA_V (r926/Landing926.tsx)
    expect(read("landing/golive.js")).toMatch(/'posters\/'\+recSlug\(n\)\+'\.jpg'\+MEDIA_V/);
    expect(read("landing/golive.js")).toMatch(/src:CLIP\[n\]\+MEDIA_V/);
  });
});
