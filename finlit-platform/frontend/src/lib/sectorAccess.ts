// 5 Dec 2026 (owner: "the sector feature should only be accessed through Gold and Platinum users"): whether this reader may see Sector Pulse and Sector
// Rotation, set once by UIProvider from its plan check (the Gold tier: the Gold and Platinum plans, and administrators). Its own small context, so the
// sector data hooks do not import lib/ui. Without a provider (a part a test renders on its own) it reads as open, as before.
import { createContext, useContext } from "react";

export const SectorAccess = createContext<boolean | null>(null);
export const useSectorsOpen = () => useContext(SectorAccess) ?? true;
