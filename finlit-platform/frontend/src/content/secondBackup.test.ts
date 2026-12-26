// Task #667: the privacy notice names the place of the second backup copy only once there is one.
import { expect, it } from "vitest";
import { secondCopyText } from "./secondBackup";

it("says nothing while there is no second copy", () => expect(secondCopyText(null)).toEqual({ who: "", where: "" }));
it("names who keeps it, where, and for how long, in both sections", () => {
  const t = secondCopyText({ by: "Provider Ltd", where: "City, Country", days: 35 });
  expect(t.who).toBe(" A copy of our database backups is also kept by Provider Ltd.");
  expect(t.where).toBe(" Once a day, one backup copy is also sent, over an encrypted connection, to storage run by Provider Ltd in City, Country, and deleted there after 35 days.");
});
