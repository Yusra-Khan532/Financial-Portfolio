// Task #631 D3/M3: the dashboard said "Market open" while the strip said "CLOSE · 8 DEC", and the strip read "CLOSE" on one page and "LIVE" on another
// in the same session. During the session the strip shows Dhan's live levels only while its reading is at most 3 minutes old; without one it showed the
// last close as "Close · <day>", which reads as "the market is closed". It now says "Open · <day> close": the market is open, the levels are that close.
import { describe, expect, it } from "vitest";
import { tapeLabel } from "./Tape";

describe("the market strip's status word (task #631 D3/M3)", () => {
  it("market open but no live level: says open, and whose close the levels are", () => {
    const l = tapeLabel(false, true, "2026-12-08", null);
    expect(l.text).toBe("Open · 8 Dec close");
    expect(l.text).not.toMatch(/^Close/);
    expect(l.title).toBe("The market is open. Live levels have not come in yet, so these are the closing levels of 8 Dec.");
    expect(tapeLabel(false, true, null, null).text).toBe("Open · last close");
  });
  it("keeps LIVE with its time, and Close with its day when the market is shut", () => {
    expect(tapeLabel(true, true, "2026-12-09", "10:10 am IST").text).toBe("LIVE · 10:10 am IST");
    expect(tapeLabel(false, false, "2026-12-08", null).text).toBe("Close · 8 Dec");
    expect(tapeLabel(false, false, "2026-12-08", "3:59 pm IST").text).toBe("Close · 8 Dec, 3:59 pm IST");
    expect(tapeLabel(false, false, null, null).text).toBe("Last close");
  });
});
