// Task #660 (row 37-1): on a phone the new-notice card popped up mid-page (mobile-app.css lifts .alx-toasts 84 px above the bottom bar).
// It now sits under the sticky header. jsdom has no layout, so this checks the rule, its weight and that the notices component loads it.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const src = (f: string) => readFileSync(join(__dirname, "..", f), "utf8");
const roots = (sel: string) => (sel.match(/:root/g) || []).length;

describe("37-1: phone notice card under the header", () => {
  it("pins .alx-toasts to the top on a phone, heavier than mobile-app.css's bottom rule", () => {
    const css = src("styles/toast660.css");
    const m = css.match(/@media \(max-width: 860px\) \{\s*([^{]*\.alx-toasts) \{([^}]*)\}/);
    expect(m).not.toBeNull();
    expect(m![2]).toMatch(/top:\s*calc\(57px/);
    expect(m![2]).toMatch(/bottom:\s*auto/);
    const app = src("styles/mobile-app.css").match(/([^\n{]*\.alx-toasts\)?) \{ bottom: calc\(var\(--ui-bar-h\) \+ 84px/);
    expect(app).not.toBeNull();
    expect(roots(m![1])).toBeGreaterThan(roots(app![1]));
  });
  it("the notices component loads the sheet", () => {
    expect(src("components/Notifications.tsx")).toContain('import "../styles/toast660.css"');
  });
});
