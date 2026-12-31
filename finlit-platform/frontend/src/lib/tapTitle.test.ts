// @vitest-environment jsdom
// Task #660 (F5): a note that only a mouse could open opens with a tap.
import { afterEach, describe, expect, it } from "vitest";
import { noteFor, place, startTapTitles } from "./tapTitle";

let stop = () => {};
afterEach(() => { stop(); stop = () => {}; document.body.innerHTML = ""; });
const tap = (el: Element, type = "touch") => { el.dispatchEvent(Object.assign(new Event("pointerdown", { bubbles: true }), { pointerType: type })); el.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true })); };
const box = () => document.querySelector(".tap-note")?.textContent ?? null;

describe("F5: notes open with a finger", () => {
  it("a tap opens the note, a second tap closes it, another element's note replaces it", () => {
    document.body.innerHTML = '<p><span id="a" title="Price over earnings">P/E</span> <b id="b" title="Trailing 12 months">TTM</b></p>'; stop = startTapTitles();
    const a = document.getElementById("a")!, b = document.getElementById("b")!;
    tap(a); expect(box()).toBe("Price over earnings"); tap(a); expect(box()).toBeNull();
    tap(a); tap(b); expect(box()).toBe("Trailing 12 months"); expect(document.querySelectorAll(".tap-note")).toHaveLength(1);
    dispatchEvent(new Event("scroll")); expect(box()).toBeNull();
    tap(b); dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" })); expect(box()).toBeNull();
  });
  it("a mouse keeps the browser's own note; a link, a button and a field keep their own tap", () => {
    document.body.innerHTML = '<span id="a" title="x y">x</span><a id="l" title="Opens TCS" href="#x"><i id="i">TCS</i></a><button id="c" title="Close it">X</button>'; stop = startTapTitles();
    tap(document.getElementById("a")!, "mouse"); expect(box()).toBeNull();
    tap(document.getElementById("i")!); tap(document.getElementById("c")!); expect(box()).toBeNull();
  });
  it("a note that repeats the words in view is not opened", () => {
    document.body.innerHTML = '<span id="a" title="Reliance  Industries">Reliance Industries</span><span id="b" title="">y</span>';
    expect(noteFor(document.getElementById("a"))).toBeNull(); expect(noteFor(document.getElementById("b"))).toBeNull(); expect(noteFor(null)).toBeNull();
  });
  it("the box stays on the screen: inside both edges, and above the element near the foot", () => {
    expect(place({ left: 0, top: 100, bottom: 120, width: 20 }, { w: 200, h: 40 }, 390, 844)).toEqual({ left: 8, top: 128 });
    expect(place({ left: 370, top: 760, bottom: 780, width: 20 }, { w: 200, h: 40 }, 390, 844)).toEqual({ left: 182, top: 712 });
  });
});
