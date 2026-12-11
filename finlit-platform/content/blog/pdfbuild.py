"""PDF template (A4 pages with header, footer and live links), PDF rendering and the artifact export."""
import os, re, shutil, threading, http.server, functools, socketserver
from build import SITE, SRC, GLOSS, TOOLS, ARTICLES, ROOT, E, hdate


def qr_svg(url, label):
    import qrcode, qrcode.image.svg
    img = qrcode.make(url, image_factory=qrcode.image.svg.SvgPathImage, box_size=10, border=1)
    svg = img.to_string(encoding='unicode')
    svg = re.sub(r'<\?xml[^>]*>', '', svg)
    svg = re.sub(r'\swidth="[^"]*mm"\s+height="[^"]*mm"', '', svg, count=1)
    svg = svg.replace('<svg ', f'<svg role="img" aria-label="{E(label)}" ', 1)
    return svg.replace('fill="#000000"', 'fill="#0e3324"').replace('<path ', '<path fill="#0e3324" ', 1)


def pdf_body(h):
    h = re.sub(r'<button type="button" class="gl" data-term="\w+">(.*?)</button>', r'<span class="g">\1</span>', h)
    h = h.replace('href="/blog/', f'href="{SITE}/blog/')
    h = h.replace('<div class="table-box">', '').replace('</table></div>', '</table>')
    return h


def build_pdf(a):
    p = a['_prep']; url = f"{SITE}/blog/{a['slug']}/"; bare = url.replace('https://', '')
    lbl, frm, to, sub, kpis, hsrc = a['hero']
    order = p['order']
    hero_src = ', '.join(f'{SRC[k][0]} [{order.index(k) + 1}]' for k in hsrc)
    kp = ''.join(f'<div class="kpi"><b>{E(x)}</b><span>{E(y)}</span></div>' for x, y in kpis)
    arrow = '<svg width="28" height="12" viewBox="0 0 48 20" aria-hidden="true"><path d="M2 10h40M34 3l8 7-8 7" fill="none" stroke="#c9a24e" stroke-width="3"/></svg>'
    faq = ''.join(f'<p class="faq-q">{E(q)}</p><p class="faq-a">{E(ans)}</p>' for q, ans in a['faq'])
    words = ''.join(f'<div class="gl-item"><b>{E(GLOSS[k][0])}</b><span>{E(GLOSS[k][1])}</span></div>' for k in a['gloss'])
    srcs = ''.join(f'<li id="src-{i + 1}">{E(SRC[k][0])}, <a href="{SRC[k][2]}">{E(SRC[k][1])}</a>, {E(SRC[k][3])}.</li>' for i, k in enumerate(order))
    feat = TOOLS[a['feature'][0]]
    short = a['title'] if len(a['title']) < 70 else a['title'][:67].rsplit(' ', 1)[0] + '…'
    foot = f'<footer class="pf"><a href="{url}">{bare}</a><span class="mid">Information only, not investment advice</span><span class="num"></span></footer>'
    page = f'''<!doctype html>
<html lang="en-IN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{E(a['title'])} (PDF) | FinLit</title>
<meta name="robots" content="noindex, follow">
<link rel="canonical" href="{url}">
<link rel="icon" type="image/png" sizes="32x32" href="/assets/img/favicon-32.png">
<link rel="stylesheet" href="/assets/fonts.css">
<link rel="stylesheet" href="/assets/pdf.css">
</head>
<body>
<div class="toolbar">
<img src="/assets/img/finlit-logo-dark.png" alt="FinLit Ventures" width="85" height="28">
<a href="/blog/{a['slug']}/">Back to the article</a>
<a class="dl" href="/assets/pdf/{a['slug']}.pdf" download="FinLit-{a['slug']}.pdf" type="application/pdf">Download PDF</a>
<span class="pc-count"></span>
<span class="note">Every link in the PDF works: the header, footer, sources, QR codes and FinLit tool links.</span>
</div>
<main id="pages" aria-label="PDF pages"></main>

<template id="tpl-cover"><section class="page">
<div class="cover">
<div class="row"><a href="{SITE}/"><img class="logo" src="/assets/img/finlit-logo-dark.png" alt="FinLit Ventures" width="126" height="42"></a>
<div class="tags"><span class="tag">{E(a['cat'])}</span><span class="tag gold">{hdate(a['date'])}</span></div></div>
<h1>{E(a['title'])}</h1>
<p class="dek">{E(a['dek'])}</p>
<div class="by">FinLit research team · {a['read']} min read · {len(order)} sources · finlitventures.com</div>
<a class="online" href="{url}">{qr_svg(url, 'QR code: read this article online')}<span><b>Read it online, free</b><span>Listen to it, tap tough words for plain meanings, and open every source.</span><span><u>{bare}</u></span></span><span class="go">Open on FinLit</span></a>
</div>
<div class="pc"></div>
{foot}
</section></template>

<template id="tpl-page"><section class="page">
<header class="ph"><a href="{SITE}/"><img src="/assets/img/finlit-logo-light.png" alt="FinLit Ventures" width="77" height="26"></a><span class="t">{E(short)}</span><a class="open" href="{url}">Read online</a></header>
<div class="pc"></div>
{foot}
</section></template>

<div id="flow" class="flow">
<div class="summary"><h2>In 30 seconds</h2><ul>{p['summary']}</ul></div>
<div class="kfig"><div><div class="lbl">{E(lbl)}</div><div class="big"><span class="a">{E(frm)}</span>{arrow}<span class="b">{E(to)}</span></div><div class="sub">{E(sub)}</div></div></div>
<div class="kpis">{kp}</div>
<p class="src-note">Figures: {E(hero_src)}. Highlighted words are explained in plain language near the end.</p>
{pdf_body(p['body'])}
<a class="end" href="{feat['url']}" style="text-decoration:none">{qr_svg(feat['url'], 'QR code: open ' + feat['name'])}<span><b>Try it on FinLit: {E(feat['name'])}</b><span>{E(feat['desc'])}</span><span style="color:#1f6b49;font-weight:600;text-decoration:underline">{feat['url'].replace('https://', '')}</span></span></a>
<p class="disc">For information and education only. Not investment advice and not a recommendation to buy, sell or hold any security or fund. FinLit Ventures is not registered with SEBI as an investment adviser or research analyst. Figures are from the sources listed, as of their publication dates. Published {hdate(a['date'])}.</p>
<h2>Questions people ask</h2>
{faq}
<h2>Words in this article, in plain language</h2>
<div class="glist split">{words}</div>
<p class="src-note" style="margin-top:2mm">More in the FinLit glossary: <a href="{SITE}/glossary">finlitventures.com/glossary</a></p>
<h2>Sources</h2>
<ol class="sources">{srcs}</ol>


</div>
<script src="/assets/pdf.js"></script>
</body>
</html>
'''
    open(os.path.join(ROOT, 'blog', a['slug'], 'pdf.html'), 'w').write(page)


def render_pdfs():
    from playwright.sync_api import sync_playwright
    H = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
    H.log_message = lambda *x: None
    srv = socketserver.TCPServer(('127.0.0.1', 0), H); port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    os.makedirs(os.path.join(ROOT, 'assets/pdf'), exist_ok=True)
    with sync_playwright() as pw:
        b = pw.chromium.launch(); pg = b.new_page(viewport={'width': 1200, 'height': 1000})
        for a in ARTICLES:
            pg.goto(f'http://127.0.0.1:{port}/blog/{a["slug"]}/pdf.html')
            pg.wait_for_function('document.documentElement.dataset.paged', timeout=20000)
            pg.emulate_media(media='print')
            pg.pdf(path=os.path.join(ROOT, 'assets/pdf', a['slug'] + '.pdf'), prefer_css_page_size=True, print_background=True)
            pg.emulate_media(media='screen')
            print(a['slug'], pg.evaluate('document.documentElement.dataset.paged'), 'pages')
        b.close()
    srv.shutdown()


def export_artifact(dest):
    """Copy the site with relative links so it runs as a stand-alone artifact."""
    if os.path.exists(dest): shutil.rmtree(dest)
    shutil.copytree(os.path.join(ROOT, 'assets'), os.path.join(dest, 'assets'), ignore=shutil.ignore_patterns('pdf', 'og'))
    files = [('blog/index.html', 'index.html', '')]
    for a in ARTICLES:
        for f in ('index.html', 'pdf.html'):
            files.append((f'blog/{a["slug"]}/{f}', f'blog/{a["slug"]}/{f}', '../../'))
    tools = ['/prism', '/research/stress-lab', '/sectors', '/screener', '/funds/compare', '/funds', '/fund-score-screener', '/glossary', '/plans',
             '/portfolio', '/research', '/markets', '/results', '/ai', '/sign-in', '/sign-up']
    for src, out, pre in files:
        h = open(os.path.join(ROOT, src)).read()
        for a in ARTICLES:
            h = h.replace(f'href="/assets/pdf/{a["slug"]}.pdf" download="FinLit-{a["slug"]}.pdf" type="application/pdf"', f'href="{pre}blog/{a["slug"]}/pdf.html"')
            h = h.replace(f'href="/blog/{a["slug"]}/"', f'href="{pre}blog/{a["slug"]}/index.html"')
        h = h.replace('href="/assets/', f'href="{pre}assets/').replace('src="/assets/', f'src="{pre}assets/')
        h = re.sub(r'href="/blog/\?cat=([^"]+)"', lambda m: f'href="{pre}index.html#cat-' + m.group(1).replace('+', '-').lower() + '"', h)
        h = h.replace('href="/blog/"', f'href="{pre}index.html"').replace('href="/blog/rss.xml"', f'href="{SITE}/blog/rss.xml"')
        h = h.replace('href="/"', f'href="{SITE}/"')
        for t in sorted(tools, key=len, reverse=True):
            h = h.replace(f'href="{t}"', f'href="{SITE}{t}"')
        h = re.sub(r'<link rel="preload"[^>]*>\n', '', h)
        if out.endswith('pdf.html'):
            h = re.sub(r'<a class="dl" href="[^"]*"[^>]*>Download PDF</a>', '', h)
            h = h.replace('Every link in the PDF works:', 'On finlitventures.com, Download PDF saves these pages as a PDF file. Every link works:')
        os.makedirs(os.path.dirname(os.path.join(dest, out)) or dest, exist_ok=True)
        open(os.path.join(dest, out), 'w').write(h)


if __name__ == '__main__':
    import sys, build
    for a in ARTICLES:
        build.build_article(a); build_pdf(a)
    build.build_home(); build.build_feeds(); build.build_og()
    render_pdfs()
    if len(sys.argv) > 1: export_artifact(sys.argv[1])
