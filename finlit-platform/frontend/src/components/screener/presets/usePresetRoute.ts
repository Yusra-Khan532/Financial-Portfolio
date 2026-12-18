// The prebuilt screen in the address: which screen is open and which of its options are on. Choosing, toggling and clearing push history entries, so back and forward work.
import { useEffect, useMemo } from "react";
import { useSearchParams } from "react-router";
import { orderGroups, presetParams, readPresetUrl, resolveChips, usePresetList, type Preset, type PresetGroup, type PresetTab } from "../../../lib/presets";
import { mergedAddress } from "../../../lib/mergedScreens";

export function usePresetRoute(tab: PresetTab = "advanced") {
  const [params, setParams] = useSearchParams();
  const url = useMemo(() => readPresetUrl(params), [params.toString()]);   // eslint-disable-line react-hooks/exhaustive-deps
  // task #659: an old address of a screen that was merged into another opens that screen (replacing the address, so Back does not loop)
  useEffect(() => { const n = mergedAddress(params); if (n) setParams(n, { replace: true }); }, [params, setParams]);
  const list = usePresetList(true, tab);
  const groups: PresetGroup[] = useMemo(() => orderGroups(list.data?.groups ?? []), [list.data]);
  const preset: Preset | null = useMemo(() => groups.flatMap((g) => g.presets).find((p) => p.id === url.preset) ?? null, [groups, url.preset]);
  const chips = useMemo(() => resolveChips(url, preset), [url, preset]);
  const choose = (id: string) => setParams((prev) => presetParams(prev, id, null, null));
  const setChips = (next: string[]) => setParams((prev) => presetParams(prev, url.preset, next, preset));
  const toggleChip = (id: string) => setChips(chips.includes(id) ? chips.filter((c) => c !== id) : [...chips, id]);
  // task #659 (A1): the bare address opens Top rated's first list, so "Clear screen" (and "Back to all filters") say ?all=1 to show every company
  const clear = () => setParams((prev) => { const n = presetParams(prev, null, null, null); n.set("all", "1"); return n; });
  return { tab, id: url.preset, preset, chips, groups, list, choose, toggleChip, clear };
}
export type PresetRoute = ReturnType<typeof usePresetRoute>;

/** Task #659 (A1): the page opens on Top rated with its first list open. Only the bare address does this: ?all=1 (Back to all filters, Clear screen)
 *  and any other address keep the page they name. The first list is the first group's first card that can be opened. */
/** Task #659 (fault 15): the bare address does not wait for the menu of screens. It opens the first list the menu named last time (kept in this
 *  browser), else Top rated's first list, and asks for it together with the menu; once the menu is in, a guess it does not list gives way to its first. */
export const FIRST_LIST_DEFAULT = "highest-rated-large";
const FIRST_KEY = "finlit-first-list";
const readFirst = (): string => { try { return localStorage.getItem(FIRST_KEY) || FIRST_LIST_DEFAULT; } catch { return FIRST_LIST_DEFAULT; } };
let guessed: string | null = null;
export function useOpenFirstList(route: PresetRoute, on = true) {
  const [params, setParams] = useSearchParams();
  const bare = [...params.keys()].length === 0, first = route.groups[0]?.presets.find((p) => p.status !== "blocked" && !p.locked && p.count !== 0) ?? null;   // ScreensStrip's firstList
  const menuIn = route.list.isSuccess;
  useEffect(() => {
    if (first) { try { localStorage.setItem(FIRST_KEY, first.id); } catch { /* private window */ } }
    if (!route.id && bare && on) {
      const id = first?.id ?? (route.list.isError || menuIn ? null : readFirst());
      if (id) { if (!first) guessed = id; setParams((prev) => presetParams(prev, id, null, null), { replace: true }); }
      return;
    }
    // the guess was not a list the member can open tonight: the menu's first list takes its place
    if (menuIn && route.id && route.id === guessed) {
      guessed = null;
      const ok = route.groups.some((g) => g.presets.some((p) => p.id === route.id && p.status !== "blocked" && !p.locked));
      if (!ok && first) setParams((prev) => presetParams(prev, first.id, null, null), { replace: true });
    }
  }, [route.id, bare, on, first, menuIn, route.list.isError, route.groups, setParams]);
}
