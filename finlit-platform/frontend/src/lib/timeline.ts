/** The company's filings on News & filings (task #470's Company timeline; task #752: /news, the last 90 days of the company's filings). */
export const timelineHref = (symbol: string) => `/news?co=${encodeURIComponent(symbol.toUpperCase())}&range=90`;
