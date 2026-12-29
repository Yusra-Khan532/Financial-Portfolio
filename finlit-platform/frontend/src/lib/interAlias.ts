// Task #631 DS3 (UI/UX audit, 9 Dec 2026): "Two Inter builds: 'Inter Variable' and static 'Inter' both render text, so the same word can have slightly
// different width and weight." The site loads only Inter Variable (@fontsource-variable/inter, main.tsx), but about 130 rules (the header, charts, the
// dashboard, Stress Lab and others) name plain "Inter" first, which on a device with Inter installed picked up that local static build (on live, the same
// text was 409.55px at weight 700 against 409.14px). This gives the name "Inter" the same bundled variable files and ranges, so both names are one build.
// Nothing extra is downloaded: the same files, fetched only when a character in their range is drawn, as with the stylesheet.
import f0 from "@fontsource-variable/inter/files/inter-cyrillic-ext-wght-normal.woff2?url";
import f1 from "@fontsource-variable/inter/files/inter-cyrillic-wght-normal.woff2?url";
import f2 from "@fontsource-variable/inter/files/inter-greek-ext-wght-normal.woff2?url";
import f3 from "@fontsource-variable/inter/files/inter-greek-wght-normal.woff2?url";
import f4 from "@fontsource-variable/inter/files/inter-vietnamese-wght-normal.woff2?url";
import f5 from "@fontsource-variable/inter/files/inter-latin-ext-wght-normal.woff2?url";
import f6 from "@fontsource-variable/inter/files/inter-latin-wght-normal.woff2?url";
import rupee from "../fonts/inter-rupee-wght-normal.woff2?url";

/** [file, unicode-range] per subset, as in @fontsource-variable/inter/wght.css */
export const INTER_FACES: readonly (readonly [string, string])[] = [
  [f0, "U+0460-052F,U+1C80-1C8A,U+20B4,U+2DE0-2DFF,U+A640-A69F,U+FE2E-FE2F"],
  [f1, "U+0301,U+0400-045F,U+0490-0491,U+04B0-04B1,U+2116"],
  [f2, "U+1F00-1FFF"],
  [f3, "U+0370-0377,U+037A-037F,U+0384-038A,U+038C,U+038E-03A1,U+03A3-03FF"],
  [f4, "U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,U+01A0-01A1,U+01AF-01B0,U+0300-0301,U+0303-0304,U+0308-0309,U+0323,U+0329,U+1EA0-1EF9,U+20AB"],
  [f5, "U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF"],
  [f6, "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD"],
];

/** S6 (task #666): the rupee sign from its own 1.4 KB file (styles/rupee.css): added last, so it draws the sign instead of the 85 KB latin-ext file. */
export const RUPEE_FACE = [rupee, "U+20B9"] as const;

export function aliasInter(fonts: FontFaceSet | undefined = typeof document !== "undefined" ? document.fonts : undefined): number {
  if (!fonts || typeof FontFace === "undefined") return 0;
  for (const [url, unicodeRange] of [...INTER_FACES, RUPEE_FACE])
    fonts.add(new FontFace("Inter", `url(${url}) format("woff2-variations")`, { weight: "100 900", style: "normal", display: "swap", unicodeRange }));
  return INTER_FACES.length + 1;
}
