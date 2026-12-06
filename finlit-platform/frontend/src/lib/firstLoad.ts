// Task #542 (M25): a loading message belongs to the first answer only. "isFetching" is also true while figures already on screen are refreshed in
// the background, so a line keyed on it ("Loading RELIANCE…") stayed under the result on Reverse valuation.
type Q = { data?: unknown; isFetching: boolean };
/** True while any of these queries is waiting for its first answer (fetching with nothing to show yet). */
export const firstLoad = (...qs: Q[]): boolean => qs.some((q) => q.isFetching && q.data === undefined);
