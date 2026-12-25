// Task #917: the A to Z leaves out rights entitlements by the server's own rule (backend finlit/screener/trading.py ENTITLEMENT), for people and crawlers alike.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { expect, it } from "vitest";

it("the page and the server use one rule for a rights entitlement", () => {
  const page = readFileSync(join(__dirname, "Companies.tsx"), "utf8"), server = readFileSync(join(__dirname, "../../../backend/finlit/screener/trading.py"), "utf8");
  expect(page).toContain("/-RE\\d*$/i.test(r[0])");
  expect(server).toContain('ENTITLEMENT = re.compile(r"-RE\\d*$", re.I)');
});
