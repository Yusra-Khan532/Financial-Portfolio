// Console > Monitoring: AI and search crawler visits per bot (task #678; finlit/crawlers.py, GET /api/admin/crawlers, administrators only).
// The server keeps no access log, so these are counted as requests arrive: the bot's name from its User-Agent, the kind of address and the
// class of the answer. No address, path or full User-Agent is kept. Read-only.
import { useQuery } from "@tanstack/react-query";
import { ApiError, apiGet } from "../../lib/api";

export type CrawlerRow = { total: number; kinds: Record<string, number>; status: Record<string, number> };
export type CrawlerReport = { days: { date: string; bots: Record<string, CrawlerRow> }[]; bots: string[]; kinds: string[]; note: string };

const DAYS = 14;
const num = (n: number) => n.toLocaleString("en-IN");
const msg = (e: unknown) => (e instanceof ApiError ? e.message : "The crawler counts could not be loaded.");

type Line = { bot: string; today: number; week: number; all: number; pages: number; files: number; mcp: number; errors: number };

/** One line per bot seen in the period, most visits first. "files" = robots.txt, sitemaps and llms.txt, what a crawler reads to find pages. */
export function crawlerLines(r: CrawlerReport): Line[] {
  const by = new Map<string, Line>();
  r.days.forEach((d, i) => {
    for (const [bot, row] of Object.entries(d.bots)) {
      const l = by.get(bot) || { bot, today: 0, week: 0, all: 0, pages: 0, files: 0, mcp: 0, errors: 0 };
      l.all += row.total;
      if (i === 0) l.today += row.total;
      if (i < 7) l.week += row.total;
      l.pages += row.kinds.page || 0;
      l.files += (row.kinds.robots || 0) + (row.kinds.sitemap || 0) + (row.kinds.llms || 0);
      l.mcp += row.kinds.mcp || 0;
      l.errors += (row.status["4xx"] || 0) + (row.status["5xx"] || 0);
      by.set(bot, l);
    }
  });
  return [...by.values()].sort((a, b) => b.all - a.all || r.bots.indexOf(a.bot) - r.bots.indexOf(b.bot));
}

export function CrawlerVisits() {
  const q = useQuery({ queryKey: ["admin-crawlers", DAYS], queryFn: () => apiGet<CrawlerReport>(`/api/admin/crawlers?days=${DAYS}`), retry: false, refetchInterval: 300_000 });
  return (
    <section className="card acct-c">
      <h2>AI and search crawlers (last {DAYS} days)</h2>
      {q.isError ? <div className="formerr">{msg(q.error)}</div>
        : !q.data ? <div className="skeleton" style={{ height: 120 }} role="status" aria-label="Loading crawler counts" />
        : (() => {
          const lines = crawlerLines(q.data);
          return <>
            <p className="muted">{q.data.note} Counting began with this release, so earlier days show nothing.</p>
            {lines.length ? <div className="tw"><table className="qtt">
              <thead><tr><th>Crawler</th><th className="n">Today</th><th className="n">7 days</th><th className="n">{DAYS} days</th><th className="n">Pages</th>
                <th className="n">robots, sitemap, llms.txt</th><th className="n">AI connector</th><th className="n">Errors (4xx, 5xx)</th></tr></thead>
              <tbody>{lines.map((l) => <tr key={l.bot}><td>{l.bot}</td><td className="n">{num(l.today)}</td><td className="n">{num(l.week)}</td><td className="n">{num(l.all)}</td>
                <td className="n">{num(l.pages)}</td><td className="n">{num(l.files)}</td><td className="n">{num(l.mcp)}</td><td className="n">{num(l.errors)}</td></tr>)}</tbody>
            </table></div> : <p className="muted">No crawler has visited in this period yet.</p>}
          </>;
        })()}
    </section>
  );
}
