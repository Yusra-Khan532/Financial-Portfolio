// Task #736 (Chinmay Jain, 14 Dec 2026): "give reason of not scored something rational and logical that user understands that it is not because of us".
// The real reason an exchange filing has no tone score, in ONE place, read from the feed's `notScored` (backend finlit/sentiment.py not_scored): a
// routine kind of filing, no words of its own (a subject line only, a scanned PDF, a one-line text), a PDF the exchange's archive did not give, or a
// filing that arrived after the last reading. Each sentence says what the filing is or what it waits for; none blames or promises more than the data.
// Used by News sentiments (feed row, tooltip, reader, tone card help) and the dashboard's filings card.

export type NotScoredWhy = "routine" | "pending" | "no_text" | "pdf_unavailable" | "too_large" | "long_report" | "awaiting_pdf" | "no_document"
  | "subject_only" | "too_short" | "too_old";
export type NotScored = { why: NotScoredWhy | string; routine?: string | null; retry?: string | null; chars?: number | null; lastRun?: string | null };

/** The routine kinds (the backend's sentiment_routine names): a short name for the row, and what such a filing is. */
export const ROUTINE_KINDS: Record<string, { short: string; what: string }> = {
  esop: { short: "ESOP allotment", what: "an allotment or grant of shares under an employee stock plan (ESOP), filed each time employees take up their options" },
  "trading window": { short: "trading-window notice", what: "a trading-window notice: insiders may not deal in the shares for a set period, usually before results, as SEBI's insider-trading rules require" },
  "meet schedule": { short: "meeting schedule", what: "a schedule of meetings with analysts or investors: dates and names, filed in advance as the listing rules require" },
  "reg 74(5) certificate": { short: "Reg 74(5) certificate", what: "the quarterly certificate under Regulation 74(5) of SEBI's depositories rules, confirming that shares sent for dematerialisation were processed" },
  "loss of share certificate": { short: "lost share certificate", what: "a notice that a shareholder's share certificate was lost and a duplicate is to be issued" },
  "newspaper copy": { short: "newspaper copy", what: "a copy of a notice the company placed in newspapers, as the listing rules require; what it announces is filed on its own" },
  "compliance certificate": { short: "compliance certificate", what: "a compliance certificate the company files at set intervals under SEBI's listing rules" },
};

const DAY = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", timeZone: "Asia/Kolkata" });
const TIME = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", hour12: false, timeZone: "Asia/Kolkata" });
/** "02:37 IST on 15 Dec" for an ISO time, or "" when it is missing or unreadable. */
export function runTime(iso: string | null | undefined): string {
  const d = iso ? new Date(iso) : null;
  return d && !Number.isNaN(d.getTime()) ? `${TIME.format(d)} IST on ${DAY.format(d)}` : "";
}
/** "18 Dec" for a YYYY-MM-DD day. */
const dayOf = (iso: string) => DAY.format(new Date(iso + "T12:00:00+05:30"));

/** The short reason under "Not scored" in a feed row. With no reason from the server (an older answer), the old two words. */
export function notScoredShort(n: NotScored | null | undefined, routine = false): string {
  switch (n?.why) {
    case "routine": return n.routine && ROUTINE_KINDS[n.routine] ? `Routine: ${ROUTINE_KINDS[n.routine].short}` : "Routine filing";
    case "pending": return "New filing";
    case "no_text": return "Scanned PDF, no text";
    case "pdf_unavailable": return "PDF not given by exchange";
    case "too_large": return "Very large PDF";
    case "long_report": return "Long report";
    case "awaiting_pdf": return "Subject line only so far";
    case "no_document": return "Subject line only";
    case "subject_only": return "Subject line only";
    case "too_short": return "One short line of text";
    case "too_old": return "Over two years old";
    default: return routine ? "Routine" : "Not read";
  }
}

/** The full reason, in plain words: what the filing is or what it waits for, and why that leaves nothing to score. */
export function notScoredWhy(n: NotScored | null | undefined, routine = false): string {
  switch (n?.why) {
    case "routine": {
      const k = n.routine ? ROUTINE_KINDS[n.routine] : undefined;
      return k ? `Routine filing: this is ${k.what}. Such a filing carries no news by nature, so its wording is not scored and it is left out of any average.`
        : "Routine filing: by nature it carries no news (like a meeting schedule, an ESOP allotment or a certificate), so its wording is not scored.";
    }
    case "pending": {
      const at = runTime(n.lastRun);
      return `New filing: it reached FinLit after the last reading of filings${at ? ` (finished ${at})` : ""}. Filings are read again about every 3 hours when the server's queue of heavy jobs is free, and every night at the latest, so its tone appears after the next reading.`;
    }
    case "no_text": return "The exchange's PDF for this filing is a scanned image or a cover page with no text in it, so there are no words to read a tone from. The PDF itself can still be opened and read.";
    case "pdf_unavailable": return `The exchange published only a subject line, and its archive did not give FinLit the PDF when asked${n.retry ? `; it is asked again on ${dayOf(n.retry)}` : ", after several tries"}. A subject line alone carries no tone.`;
    case "too_large": return "The exchange published only a subject line, and the PDF is over 20 MB (usually scanned pages), larger than FinLit reads. A subject line alone carries no tone.";
    case "long_report": return "This is a long report (an annual report, a prospectus or similar). Its first pages are a cover and contents, not an announcement, so there is no announcement wording to score.";
    case "awaiting_pdf": return "The exchange published only a subject line here; the words are in the attached PDF, which FinLit reads in turn, newest first, several times a day. A subject line alone carries no tone, so the score comes once the PDF's text is read.";
    case "no_document": return "The exchange published only a subject line, with no document attached, so there are no words of its own to read. A subject line alone carries no tone.";
    case "subject_only": return "The exchange published only a subject line, with no text of its own, so there is no wording to score. A subject line alone carries no tone.";
    case "too_short": return `The filing's own text is one short line${typeof n.chars === "number" && n.chars > 0 ? ` (${n.chars} characters)` : ""}, too little to read a tone from: at least about one full sentence (80 characters) is needed.`;
    case "too_old": return "This filing is more than two years old; filings are scored for the last two years only.";
    default: return routine ? "Routine filing: by nature it carries no news, so its wording is not scored." : "Not scored yet: its wording has not been read.";
  }
}

/** The kinds of reason, grouped for a count ("12 routine · 30 no words of their own · 8 new"). */
export function reasonGroup(n: NotScored | null | undefined, routine = false): "routine" | "new" | "nowords" {
  if (n?.why === "routine" || (!n && routine)) return "routine";
  if (!n || n.why === "pending") return "new";
  return "nowords";
}
