"""Builds the founder's browser-prompt page (one card per prompt, copy buttons) from BROWSER-PROMPTS-2026-12.md.

    python3 finlit-platform/docs/search-growth/prompt-page/build.py finlit-platform/docs/search-growth/BROWSER-PROMPTS-2026-12.md /tmp/prompts.html

Then publish the HTML as a private page (a claude.ai artifact) and give the founder the link. The page holds no data beyond the prompts file.
"""
import os
import re, json, sys, html
src = open(sys.argv[1]).read()
# order table
rows = re.findall(r"^\| (P\d+(?: part \d+)?) \| (.+?) \| (.+?) \| (.+?) \|$", src, re.M)
plain = lambda t: re.sub(r"\*\*(.+?)\*\*", r"\1", t).replace("`", "")
order = [dict(id=a, what=plain(b), when=plain(c), time=d) for a, b, c, d in rows]
# sections
secs = re.split(r"^## (P\d+(?: part \d+)?)\. (.+)$", src, flags=re.M)
prompts = {}
for i in range(1, len(secs), 3):
    pid, title, body = secs[i], secs[i+1].strip(), secs[i+2]
    blocks = re.findall(r"```\n(.*?)\n```", body, re.S)
    m = re.search(r"```\n(.*?)\n```", body, re.S)
    intro = re.sub(r"```\n.*?\n```", " ", body, flags=re.S).strip() if m else ""   # every line of prose, around the blocks too
    intro = re.sub(r"^\s*---\s*$", "", intro, flags=re.M).strip()   # the section rule, wherever it sits
    intro = re.sub(r"\*\*(.+?)\*\*", r"\1", intro).replace("`", "")
    intro = re.sub(r"(?<!\*)\*(?!\*)", "", intro)          # italics markers
    intro = re.sub(r"\n- ", " ", intro)                      # a bullet list reads as one sentence
    # a resume line comes first: the founder pastes it, then the whole prompt, so the page gives them as one block
    prompts[pid] = dict(id=pid, title=title, intro=" ".join(intro.split()), text="\n\n".join(blocks))
items = []
for o in order:
    p = prompts[o["id"]]
    items.append(dict(o, title=p["title"], intro=p["intro"], text=p["text"]))
assert len(items) == len(set(prompts)) and len(items) >= 12 and all(i["text"] for i in items), [i["id"] for i in items if not i["text"]]
data = json.dumps(items, ensure_ascii=False).replace("</", "<\\/")
tpl = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "template.html")).read()
open(sys.argv[2], "w").write(tpl.replace("__DATA__", data))
print(len(items), "prompts;", sum(len(i["text"]) for i in items), "chars")
