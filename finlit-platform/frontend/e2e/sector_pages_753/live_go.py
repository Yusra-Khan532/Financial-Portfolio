# Adapter for the local site build (task #753): the preview's "#page=rot&show=...&sec=..." becomes /sectors/rotation?show=...&sec=... on the site,
# with the member seed (SEED_JS: theme, portfolio, watchlist) added before the first page loads, and the page waited for until its data has arrived.
import os
from urllib.parse import parse_qsl, urlencode
SEED = os.environ.get('SEED_JS')
async def GO(pg, url, TARGET):
    if not TARGET.startswith('http'):
        return await pg.goto(url)
    base = TARGET.split('/sectors')[0]
    kv = dict(parse_qsl(url.split('#', 1)[1])) if '#' in url else {}
    page = kv.pop('page', 'pulse')
    if SEED and not getattr(pg, '_seeded', False):
        await pg.add_init_script(SEED); pg._seeded = True
    r = await pg.goto(base + ('/sectors/rotation' if page == 'rot' else '/sectors') + ('?' + urlencode(kv) if kv else ''), wait_until='networkidle')
    await pg.wait_for_selector('#secs', timeout=15000)
    return r
