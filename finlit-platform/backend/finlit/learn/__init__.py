"""FinLit Learn: the knowledge docs and the Learn hub (task #640, Phase 1 of the team's developer pack v1 of 11 Dec 2026).

    tree.py      the doc list: FinLit's own NSE tree (finlit/data/nse_classification.json, 12/22/59/197) plus the pack's 87 other docs
    templates.py the section maps of every template (data/templates.json), rule O
    content.py   one doc's stored sections: the pack's six sample docs as given (sanitised), else the template with "being written" sections
    checks.py    the pre-publish checks (the pack's reference/checks.py)
    access.py    what the server sends to each plan (the pack's reference/access.py) and the leak test
    chunker.py   FinLit AI chunks and question routing (the pack's reference/chunker.py)
    live.py      the live blocks read from FinLit's own data (Sector Pulse, Sector Rotation, the macro page, FII & DII flows, the companies)
    loader.py    keeps the doc tables in step with the files after every migrate, runs the checks, rebuilds the AI chunks
    api.py       /api/learn/* (the hub, a doc, search, follow, a company's doc, the AI's read)
    crawlhtml.py a section's HTML for crawlers: tables, lists, questions and links kept, styling dropped (task #913)
    site.py      the crawler HTML of a doc and the sitemap rows (finlit/seo.py, web.py); the learn_docs switch is p2a_flags' (migration 231)

FinLit describes and never advises. Information only, not investment advice.
"""
