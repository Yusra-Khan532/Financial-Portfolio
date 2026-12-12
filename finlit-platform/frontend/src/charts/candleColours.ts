// Task #659 G (pack PAGE-CHANGES 32): the ONE place the site's candle, OHLC-bar and volume colours are set. Every candlestick and bar chart reads
// them from here: the company page chart (charts/candleDraw, daily and intraday), the screener's List + chart panel (components/screener/ChartPanel),
// the Charts view cards (components/screener/ChartCards), the dashboard market chart, Chart lab, Graph Studio and Order Flow's candles.
// The line chart, the moving-average lines and the grid keep their own colours; gains and losses in text keep var(--gain) / var(--loss).
// The two hex values sit in the design-token file lib/palettes.ts (CANDLE_HEX), where the UI build check (scripts/check-ui.mjs) allows raw colours.
import { CANDLE_HEX } from "../lib/palettes";

export const CANDLE = {
  /** Up candle body and wick (closed at or above its open). */
  up: CANDLE_HEX.up,
  /** Down candle body and wick (closed below its open). */
  down: CANDLE_HEX.down,
  /** Volume bar on an up day: #26a69a at 32%. */
  volUp: "rgba(38,166,154,.32)",
  /** Volume bar on a down day: #ef5350 at 30%. */
  volDown: "rgba(239,83,80,.30)",
  /** The wick: 1 px, in the candle's own colour. */
  wick: 1,
  /** The body: about 62% of the bar slot. */
  body: 0.62,
} as const;

/** The candle (or OHLC bar) colour of a day. */
export const candleColour = (up: boolean): string => (up ? CANDLE.up : CANDLE.down);
/** The volume bar colour of a day. */
export const volumeColour = (up: boolean): string => (up ? CANDLE.volUp : CANDLE.volDown);

/** lightweight-charts CandlestickSeries options: body, border and wick in the candle's colour (the library draws the wick 1 px). */
export const CANDLE_SERIES = { upColor: CANDLE.up, downColor: CANDLE.down, borderUpColor: CANDLE.up, borderDownColor: CANDLE.down, wickUpColor: CANDLE.up, wickDownColor: CANDLE.down } as const;
/** lightweight-charts BarSeries (OHLC bars) options: the same colours as the candles. */
export const BAR_SERIES = { upColor: CANDLE.up, downColor: CANDLE.down } as const;
