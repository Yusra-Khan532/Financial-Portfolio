// A UPI payment link drawn as a code. Made in the browser; the link is sent nowhere. Always dark on white: a phone's camera needs that in both themes.
import { useMemo } from "react";
import qrcode from "qrcode-generator";

export function UpiCode({ link }: { link: string }) {
  const path = useMemo(() => {
    if (!/^upi:/i.test(link)) return null;
    const q = qrcode(0, "M"); q.addData(link); q.make();
    const n = q.getModuleCount(); let d = "";
    for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) if (q.isDark(y, x)) d += `M${x + 4} ${y + 4}h1v1h-1z`;
    return { d, size: n + 8 };
  }, [link]);
  if (path) return <svg className="pay-code" viewBox={`0 0 ${path.size} ${path.size}`} role="img" aria-label="UPI code to scan with your phone" shapeRendering="crispEdges"><path d={path.d} /></svg>;
  return <img className="pay-code" src={link} alt="UPI code to scan with your phone" />;
}
