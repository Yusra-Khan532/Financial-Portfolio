import { Suspense, useEffect, useState } from "react";
import { Outlet } from "react-router";
import { arrivalsSoFar, whileWaiting } from "../lib/firstPage";
import { PageLoading } from "./LogoLoader";

/** The loading screen of the page's place, which asks for a redraw when the first page's file arrives. */
function Waiting({ redraw }: { redraw: () => void }) {
  const [since] = useState(arrivalsSoFar);
  useEffect(() => whileWaiting(redraw, since), [redraw, since]);
  return <PageLoading label="Loading the page" route />;
}

/** Where the site draws the page being opened (task #666, lib/firstPage.ts). */
export function PageSlot() {
  const [, setDraws] = useState(0), [redraw] = useState(() => () => setDraws((n) => n + 1));
  return <Suspense fallback={<Waiting redraw={redraw} />}><Outlet /></Suspense>;
}
