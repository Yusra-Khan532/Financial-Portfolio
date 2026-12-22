// Task #914 (the owner, 22 Dec 2026, the testing period): administrators stay signed in until they sign out. The account page says so to an
// administrator, under "Where you are signed in", only when the server reports it on (/auth/me user.staySignedIn); members never see the line.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

const page = readFileSync(new URL("./Account.tsx", import.meta.url), "utf8");
const auth = readFileSync(new URL("../lib/auth.tsx", import.meta.url), "utf8");

describe("the account page and an administrator who stays signed in", () => {
  it("shows the line only to an administrator, only when the server says it is on", () => {
    expect(page).toContain('{user?.role === "admin" && user.staySignedIn && <p className="muted"');
    expect(page).toContain("As an administrator you stay signed in on each device until you sign out");
    expect(page).toContain("If a device is lost, use Sign out everywhere else.");
  });
  it("sits in the 'Where you are signed in' card, after the device list", () => {
    const card = page.indexOf("<h2>Where you are signed in</h2>");
    const line = page.indexOf("As an administrator you stay signed in");
    expect(card).toBeGreaterThan(0);
    expect(line).toBeGreaterThan(card);
    expect(page.indexOf("</section>", card)).toBeGreaterThan(line);
  });
  it("the User type carries the server's flag", () => {
    expect(auth).toContain("staySignedIn?: boolean");
  });
});
