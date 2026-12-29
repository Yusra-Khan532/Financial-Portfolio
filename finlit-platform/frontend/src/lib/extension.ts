import { useEffect, useState } from "react";

/** The FinLit browser extension (folder `extension/` of the repository). Published on the Chrome Web Store (first on 22 Nov 2026; version 1.6.0 served since Dec 2026): every button across the
 *  site says "Add to Chrome" and opens the store listing, where one click installs it. Edge, Brave and Opera install it from the same listing. */
export const EXTENSION = {
  chromeStoreUrl: "https://chromewebstore.google.com/detail/kbhfebaigibcikomgkommpgfhgkmbkbo",   // the Chrome Web Store listing (item kbhfebaigibcikomgkommpgfhgkmbkbo)
  edgeStoreUrl: "",                    // e.g. https://microsoftedge.microsoft.com/addons/detail/<id>
  zipUrl: "/extension/finlit-extension.zip",
  version: "1.6.0",                    // the version inside the zip (a test keeps it equal to extension/manifest.json)
  storeVersion: "1.6.0",               // the version the Chrome Web Store serves (read from the store on 27 Dec 2026). Raise it only once a new version is PUBLISHED: it decides who is told to update
  page: "/browser-extension",
} as const;

/** True when the installed version is older than the one the store serves. Compared number by number (1.10.0 is newer than 1.9.0); a version it cannot read is never called old. */
export function extensionOutdated(installed: string | null, latest: string = EXTENSION.storeVersion): boolean {
  if (!installed || !/^\d+(\.\d+)*$/.test(installed)) return false;
  const a = installed.split(".").map(Number), b = latest.split(".").map(Number);
  for (let i = 0; i < Math.max(a.length, b.length); i++) {
    const d = (a[i] ?? 0) - (b[i] ?? 0);
    if (d !== 0) return d < 0;
  }
  return false;
}

/** True in a desktop Chromium browser (Chrome, Edge, Brave, Opera...): the only browsers the extension runs in. Phones cannot install extensions. */
export function canInstallExtension(ua: string = typeof navigator === "undefined" ? "" : navigator.userAgent): boolean {
  return /\b(Chrome|Chromium|Edg|OPR)\//.test(ua) && !/\b(Mobile|Android|iPhone|iPad)\b/.test(ua);
}

/** The installed version, read from the attribute the extension puts on this page (only on the FinLit website), or null. Checked again a moment after the page loads
 *  because the extension adds it at document start but a browser can take a while to wake it. */
export function installedVersion(): string | null {
  return typeof document === "undefined" ? null : document.documentElement.getAttribute("data-finlit-extension");
}

export function useExtensionInstalled(): string | null {
  const [v, setV] = useState<string | null>(installedVersion);
  useEffect(() => {
    const check = () => setV(installedVersion());
    check();
    const ts = [setTimeout(check, 400), setTimeout(check, 1500)];
    document.addEventListener("visibilitychange", check);
    return () => { ts.forEach(clearTimeout); document.removeEventListener("visibilitychange", check); };
  }, []);
  return v;
}

/** Where the main "get it" button goes: the store listing when there is one, else the page that explains the install. */
export function installTarget(ua?: string): { href: string; external: boolean; label: string } {
  const edge = /\bEdg\//.test(ua ?? (typeof navigator === "undefined" ? "" : navigator.userAgent));
  const store = edge && EXTENSION.edgeStoreUrl ? EXTENSION.edgeStoreUrl : EXTENSION.chromeStoreUrl;
  if (store) return { href: store, external: true, label: edge && EXTENSION.edgeStoreUrl ? "Add to Edge" : "Add to Chrome" };
  return { href: EXTENSION.page, external: false, label: "Get the extension" };
}
