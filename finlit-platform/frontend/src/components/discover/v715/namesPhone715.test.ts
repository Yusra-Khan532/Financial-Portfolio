import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

// #715 live check: on a phone the signed-out "Your names in Discover" bar stood 368 px tall, because the bar turns into a column there
// and the sign-in line kept its desktop flex-basis (260 px), which a column reads as height. The signed-out bar stays a wrapping row.
describe("#715 phone: the signed-out names bar is one short box", () => {
  const css = readFileSync(resolve(process.cwd(), "src/styles/discover715.css"), "utf8");
  const phone = css.slice(css.lastIndexOf(".d715 .d7-names { padding: 8px 12px; display: flex; flex-direction: column"));
  it("keeps the signed-out bar a wrapping row with the line on its own full row", () => {
    expect(phone).toMatch(/\.d715 \.d7-names\.out \{ flex-direction: row; flex-wrap: wrap;/);
    expect(phone).toMatch(/\.d715 \.d7-names\.out \.d7-nb-s \{ flex: 1 1 100%; \}/);
  });
});
