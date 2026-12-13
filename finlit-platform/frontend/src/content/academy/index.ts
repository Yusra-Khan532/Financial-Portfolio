// F&O Academy (Learn, /learn/fno-academy): the curriculum in order. Public inside Learn (education, describe-only); only module 5's
// "see it on live data" links are limited to Trading Lab members. Content test: academy.test.ts.
import { M1 } from "./m01";
import { M2 } from "./m02";
import { M3 } from "./m03";
import { M4 } from "./m04";
import { M5 } from "./m05";
import { M6 } from "./m06";
import { M7 } from "./m07";
import { M8 } from "./m08";
import { M9 } from "./m09";
import { M10 } from "./m10";
import type { Lesson, Module } from "./types";

export const MODULES: Module[] = [M1, M2, M3, M4, M5, M6, M7, M8, M9, M10];

/** Every lesson in reading order, with its module. */
export const LESSONS: { lesson: Lesson; module: Module; index: number }[] = MODULES.flatMap((module) => module.lessons.map((lesson) => ({ lesson, module }))).map((x, index) => ({ ...x, index }));
const BY_ID = new Map(LESSONS.map((x) => [x.lesson.id, x]));
export const findLesson = (id: string) => BY_ID.get(id) ?? null;

/** The practice tools, each also inside the lessons that use it. */
export const TOOLS = [
  { id: "payoff-diagram", title: "Payoff diagram", line: "Every structure of module 7 at expiry: strikes, premiums and lot size in; breakevens, largest profit and loss out.", lesson: "reading-payoff-diagrams",
    about: ["Pick one of the nine structures of module 7: a call or a put on the buyer's side, a covered call, a protective put, a call or put debit spread, a straddle, a strangle or an iron condor.",
      "Set the side, strike and premium of each leg, the lots and the lot size, and a marker for the price now. The chart draws the profit or loss at expiry across prices; beside it are the net premium, the breakevens and the largest profit and loss, before brokerage, taxes and charges."] },
  { id: "greeks-explorer", title: "Greeks explorer", line: "Delta, gamma, theta and vega across prices and days to expiry, from the Black-Scholes model.", lesson: "black-scholes-explorer",
    about: ["Enter a call or a put, the underlying price, the strike, the days to expiry, the implied volatility, the interest rate and the dividend yield.",
      "Pick delta, gamma, theta, vega or the premium and see it across underlying prices, for three times to expiry, or across the days left, for the price now and 3% either side. A second part works out the implied volatility from a premium you enter. Both use the Black-Scholes model, whose assumptions are listed under the chart."] },
  { id: "costs-calculator", title: "F&O costs calculator", line: "STT, exchange charges, SEBI fee, stamp duty and GST on one round trip, with the rates as announced.", lesson: "round-trip-costs",
    about: ["Choose options or futures and whether the opening trade is long (the buyer opens) or short (the seller or writer opens), then enter the price or premium at the opening and the closing trade, the lot size, the lots and your broker's charge per order.",
      "It lists each charge of the round trip with its basis and amount, then the total charges, the gross result, the net after charges, the charges as a share of the gross and the points the price must move to cover the charges. The rates are listed with the date each applies from."] },
] as const;
export type ToolId = (typeof TOOLS)[number]["id"];
export const findTool = (id: string) => TOOLS.find((t) => t.id === id) ?? null;
