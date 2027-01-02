// Task #961, fix 4: what a visitor may open without an account. One list on the server (finlit/open_access.py) that the founders change without a release:
// the companies whose full FinLit Prism report is open, and whether Sector Pulse's all-sectors table is. Names and symbols only, never a score.
import { useQuery } from "@tanstack/react-query";
import { useContext } from "react";
import { OpenAccess } from "../components/Gate";
import { apiGet } from "./api";

export type OpenCompany = { symbol: string; name: string };
export type OpenList = { prism: OpenCompany[]; sectorTable: boolean };
export type OpenSector = { name: string; stateCode: string; stocks: number | null; rising: number | null; belowHigh: number | null };

const clean = (d: Partial<OpenList> | undefined): OpenList => ({ prism: Array.isArray(d?.prism) ? d.prism.filter((c) => c?.symbol && c?.name) : [], sectorTable: d?.sectorTable === true });
export const useOpenList = () => useQuery<OpenList>({ queryKey: ["open-access"], queryFn: async () => clean(await apiGet<OpenList>("/api/open-access")), staleTime: 5 * 60_000, retry: 1 });
export const useOpenSectors = (enabled: boolean) =>
  useQuery<{ date: string; rows: OpenSector[] }>({ queryKey: ["open-sectors"], queryFn: () => apiGet("/api/sectors/open"), enabled, staleTime: 5 * 60_000, retry: 1 });

/** Whether this company's Prism report is open to everyone: the free example company, or one on the open list. */
export function usePrismOpen(symbol: string): boolean {
  const example = useContext(OpenAccess), list = useOpenList().data;
  return example || !!list?.prism.some((c) => c.symbol === symbol);
}
