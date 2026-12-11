// Global Desk Part 5 (task #579, docs/WORLD.md): the coverage-and-tone strip, shown on /world/sources under "How widely a story is covered". For one
// driver at a time (crude oil, the rupee, the RBI...): how many news articles GDELT saw on the latest complete day, from how many outlets, their
// average tone and its spread, today so far, the comparison with its 30-day average, and a 30-day bar line (Sparkline.tsx). Data: GET /api/world/tone (backend
// world/coverage.py; lib/world.ts useWorldTone). It describes coverage only. Styles: styles/world.css (wd-cv-*).
import { useState } from "react";
import { compareText, dayText, pickDriver, toneText, useWorldTone } from "../../lib/world";
import { Sparkline } from "./Sparkline";
import { capFirst } from "../../lib/dots";
import { withFixed } from "../../lib/pageDisclaimer";

const nf = (n: number) => n.toLocaleString("en-IN");
const IST = new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", hour12: false, timeZone: "Asia/Kolkata" });

export function CoverageStrip() {
  const q = useWorldTone();
  const [pick, setPick] = useState("");
  if (q.isLoading) return <div className="wd-cv"><div className="skeleton" style={{ height: 120 }} /></div>;
  if (q.isError || !q.data) return <div className="wd-cv"><p className="wd-cv-none">Coverage figures could not be loaded just now. Please try again shortly.</p></div>;
  const d = q.data;
  const ds = d.drivers || [];
  const code = ds.some((x) => x.code === pick) ? pick : pickDriver(ds);
  const s = ds.find((x) => x.code === code);
  const filesLine = `${d.files.en} of ${d.files.expected} English files read today${d.files.tl ? `, ${d.files.tl} translated` : ""}`;
  if (!s) return <div className="wd-cv"><p className="wd-cv-none">No coverage counted yet. The first figures appear within 15 minutes of the job's first run.</p></div>;
  const fig = s.latest || s.today;
  const isToday = !s.latest;
  const pct = s.tonePct;
  return (
    <section className="wd-cv" aria-label="Coverage and tone">
      <div className="wd-cv-head">
        <h5>Coverage and tone</h5>
        <label className="wd-sel wd-cv-pick"><span>Driver</span>
          <select value={code} onChange={(e) => setPick(e.target.value)}>
            {ds.map((x) => <option key={x.code} value={x.code}>{x.name}</option>)}
          </select></label>
      </div>
      <p className="wd-cv-what">{s.what}</p>
      <p className="wd-cv-day">{isToday ? `Today so far (IST, ${dayText(fig.day)})` : `${dayText(fig.day)}, the latest complete day (IST)`}</p>
      <dl className="wd-cv-figs">
        <div><dt>Articles</dt><dd>{nf(fig.articles)}</dd>{fig.otherLanguages > 0 && <span>{nf(fig.otherLanguages)} translated</span>}</div>
        <div><dt>Outlets</dt><dd>{nf(fig.sources)}</dd></div>
        <div><dt>Average tone</dt><dd>{toneText(fig.tone)}</dd></div>
        <div><dt>Tone spread</dt><dd>{fig.spread == null ? "–" : `±${fig.spread.toFixed(1)}`}</dd></div>
      </dl>
      <p className="wd-cv-cmp">{compareText(s)}{pct != null ? ` Its tone is above that of ${pct}% of its earlier complete days.` : ""}</p>
      {!isToday && <p className="wd-cv-today">Today so far: <b>{nf(s.today.articles)}</b> article{s.today.articles === 1 ? "" : "s"} from <b>{nf(s.today.sources)}</b> outlet{s.today.sources === 1 ? "" : "s"}, tone {toneText(s.today.tone)} · {capFirst(filesLine)}.</p>}
      {isToday && <p className="wd-cv-today">{filesLine}.</p>}
      <Sparkline points={s.spark} unit="articles" label={s.basis === "doc" ? "Articles a day (GDELT DOC API)" : "Articles a day"} />
      <details className="wd-cv-about"><summary>What these figures mean</summary><p>{d.about}</p></details>
      <p className="wd-cv-credit">{s.basis === "doc" ? `${d.credit} Comparison: ${d.docCredit}` : d.credit}{d.lastFile ? ` Newest file read: ${IST.format(new Date(d.lastFile))} IST.` : ""}</p>
      <p className="wd-cv-disc">{withFixed(d.disclaimer)}</p>
    </section>
  );
}
