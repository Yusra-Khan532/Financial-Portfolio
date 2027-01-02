// Task #660 (27 Dec 2026, C7): how many listed companies FinLit covers, in one place for every page that states it in words (the home page, the plans'
// tool lists, All tools, About, the page pictures). Different pages gave different figures. The figure is the Stock screener's own count, one
// per company and only those that trade: 5,618 on 1 Jan 2027, rounded down. Pages that show the live count read it from the screener's answer instead.
export const COMPANIES_FLOOR = 5600;
export const COMPANIES_TEXT = COMPANIES_FLOOR.toLocaleString("en-IN") + "+";
