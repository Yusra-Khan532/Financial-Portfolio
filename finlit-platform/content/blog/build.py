#!/usr/bin/env python3
"""Builds the FinLit Ventures blog: home page, four articles, sitemap, RSS and social images."""
import html, json, os, re, textwrap
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.abspath(__file__))
SITE = 'https://finlitventures.com'
E = html.escape

# ---------------------------------------------------------------- articles
SRC = {
 'rbi': ('Reserve Bank of India', 'Monetary Policy Statement 2026-27: Resolution of the MPC, 2 to 4 December 2026', 'https://rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx?prid=64116', '4 Dec 2026'),
 'moneylife': ('Moneylife', 'RBI raises repo rate by 50bps to 6%, retains calibrated tightening stance', 'https://www.moneylife.in/article/rbi-raises-repo-rate-by-50bps-to-6-percentage-retains-calibrated-tightening-stance/82355.html', '4 Dec 2026'),
 'swarajya': ('Swarajya', 'RBI hikes key lending rate by 50 basis points to 6 per cent', 'https://swarajyamag.com/economy/rbi-hikes-key-lending-rate-by-50-basis-points-to-6-per-cent-after-inflation-breaches-upper-tolerance-limit', 'Dec 2026'),
 'policyedge': ('The Policy Edge', 'RBI raises repo rate to 6% as inflation broadens despite strong growth', 'https://www.policyedge.in/p/rbi-raises-repo-rate-to-6-as-inflation-broadens-despite-strong-growth', '4 Dec 2026'),
 'goodreturns': ('Goodreturns', 'RBI December policy 2026: rate increased to 6%, GDP growth forecast upgraded to 7.5%', 'https://www.goodreturns.in/news/rbi-december-policy-2026-rate-increased-to-gdp-growth-forecast-upgraded-to-7-5-amid-inflation-concer-1551405.html', '4 Dec 2026'),
 'outlook': ('Outlook Money', 'RBI MPC 2026: repo rate hiked by 50 basis points to 6 per cent', 'https://www.outlookmoney.com/banking/rbi-mpc-2026-repo-rate-hiked-by-50-basis-points-to-6-per-cent', 'Dec 2026'),
 'ventura': ('Ventura Securities', 'SIP inflows hold above ₹32,000 crore despite market jitters (AMFI data of 11 Nov 2026)', 'https://www.venturasecurities.com/?p=68488', '26 Nov 2026'),
 'kotak_eq': ('Kotak Neo', 'Equity mutual fund inflows fall 14% in October 2026; SIP contributions decline: AMFI', 'https://www.kotakneo.com/news/mutual-funds/equity-mutual-fund-inflows-fall-14-percent-october-2026-sip-contributions/', '11 Nov 2026'),
 'kotak_gold': ('Kotak Neo', 'Gold ETF inflows fall 22% in October 2026; silver ETF investments rise 57%: AMFI', 'https://www.kotakneo.com/news/mutual-funds/gold-silver-etf-inflows-october-2026/', '11 Nov 2026'),
 'fivepaisa': ('5paisa', 'Gold ETF inflows cross ₹49,000 crore in first 10 months of 2026 (AMFI data via Morningstar)', 'https://www.5paisa.com/blog/gold-etf-inflows-cross-rs-49000-crore-first-10-months-2026', '12 Nov 2026'),
 'bt_wgc': ('Business Today', 'Gold ETFs attract ₹3,500 crore despite price correction (World Gold Council data)', 'https://www.businesstoday.in/personal-finance/story/gold-etfs-attract-rs3500-crore-despite-price-correction-should-you-increase-your-allocation-568819-2026-11-20', '20 Nov 2026'),
}

GLOSS = {
 'repo': ('Repo rate', 'The rate at which the RBI lends money to banks for short periods. When it rises, borrowing usually gets dearer across the economy.'),
 'mpc': ('Monetary Policy Committee', 'The six-member RBI panel that sets the repo rate: three from the RBI, including the Governor, and three outside members.'),
 'bps': ('Basis points', 'One basis point is 0.01 percentage point. So 50 basis points is half a percentage point, such as 5.50% to 6.00%.'),
 'tight': ('Calibrated tightening', 'The RBI signalling that it may keep raising rates step by step, watching each new set of data before it moves.'),
 'float': ('Floating rate', 'A loan rate that moves with a benchmark such as the repo rate, so your EMI or loan tenure can change.'),
 'dur': ('Duration', 'How sensitive a bond or debt fund is to interest rates. The higher the duration, the more its price moves when rates change.'),
 'cover': ('Interest cover', 'How many times a company’s operating profit covers its interest bill. A low number means interest eats a big share of profit.'),
 'stop': ('Stoppage ratio', 'SIPs stopped or completed in a month, divided by new SIPs started that month. Above 100% means more ended than began.'),
 'sip': ('SIP', 'Systematic investment plan: investing a fixed amount in a mutual fund at regular intervals, usually every month.'),
 'aum': ('AUM', 'Assets under management: the total market value of the money a fund, or the whole industry, manages.'),
 'netflow': ('Net inflows', 'Money put into funds minus money taken out over the same period.'),
 'fii': ('FIIs', 'Foreign institutional investors: overseas funds and institutions that buy and sell Indian shares and bonds.'),
 'smallcap': ('Small-cap fund', 'A fund that mostly holds smaller listed companies. Their prices tend to swing more than those of large companies.'),
 'etf': ('ETF', 'Exchange-traded fund: a fund that tracks something, such as gold or an index, and trades on the stock exchange like a share.'),
 'fof': ('Fund of funds', 'A mutual fund that invests in other funds. A gold fund of funds buys units of gold ETFs, so you do not need a demat account.'),
 'te': ('Tracking error', 'How far a fund’s returns drift from what it tracks, such as the price of gold. Smaller is better.'),
 'ter': ('Expense ratio', 'The yearly fee a fund charges, as a percentage of your investment. It is taken out whether the fund does well or not.'),
 'folio': ('Folio', 'An investor’s account number with a fund house. One person can hold several folios.'),
 'sdf': ('Standing deposit facility', 'Where banks can park spare money with the RBI overnight. Its rate sets the floor for short-term rates.'),
 'ebr': ('External benchmark', 'A rate set outside the bank, such as the repo rate, that a floating-rate loan is linked to.'),
}

def g(key, text=None):
    return f'<button type="button" class="gl" data-term="{key}">{E(text or GLOSS[key][0].lower())}</button>'

ARTICLES = []

# 1 ------------------------------------------------------------------------
ARTICLES.append(dict(
 slug='rbi-repo-rate-hike-december-2026', cat='Hot Topics', type='article',
 title='The RBI raised the repo rate to 6%. Here is what it means for your money',
 seo_title='RBI Repo Rate Hike to 6% (Dec 2026): What It Means for You',
 description='The RBI raised the repo rate by 50 bps to 6% on 4 December 2026. What changed, how it affects EMIs, deposits, debt funds and shares, in plain words.',
 keywords='repo rate hike December 2026, RBI repo rate 6%, RBI MPC December 2026, home loan EMI repo rate, debt funds rate hike',
 date='2026-12-07', read=7, card_icon='rupee', card_tone='dark',
 card_desc='The second rise in two months: who feels it first, and how to test companies against it.',
 dek='The second rate rise in two months. What changed on 4 December, who feels it first, and how to test the companies you follow against it.',
 topic='RBI policy, December 2026',
 hero=('Repo rate, decided 4 December 2026', '5.50%', '6.00%', 'Up 50 basis points · MPC vote 5 to 1',
       [('+75 bps', 'rise in this cycle, October and December'), ('7.5%', 'growth forecast for 2026-27, up from 7.1%'), ('2nd', 'hike in a row, after 5.50% in October')],
       ['rbi', 'swarajya', 'goodreturns']),
 summary=['On 4 December the RBI raised the repo rate by 0.5 percentage point, to 6%. [[rbi]]',
          'It is the second rise in a row, after October’s move to 5.5%. [[swarajya]]',
          'EMIs on floating-rate loans may go up, and banks may review deposit rates. [[outlook]]',
          'Stress Lab on FinLit lets you raise interest rates on a company and watch its earnings react.'],
 sections=[
  ('what', 'What happened on 4 December', f'''
<p>The Reserve Bank of India’s {g('mpc','Monetary Policy Committee')} met from 2 to 4 December and voted to raise the {g('repo')} by 50 {g('bps')}, to 6%. Five members voted for the 50 bps rise; one preferred 25 bps. [[rbi]]</p>
<p>It is the second rise in a row. In October the RBI lifted the rate by 25 bps to 5.5%, its first increase since February 2023, so the rate is now 75 bps higher in this cycle. [[swarajya]] In October it also moved its stance to {g('tight')}, and kept it this time. [[policyedge]]</p>
<p>The reason the RBI gave was inflation: price rises had become broad-based, even as the growth outlook improved. [[moneylife]] At the same meeting it raised its growth forecast for 2026-27 to 7.5%, from 7.1%. [[goodreturns]]</p>
<blockquote class="pull">A rate rise does not hit every company the same way. The ones carrying the most debt usually feel it first.</blockquote>'''),
  ('who', 'Who feels it first', f'''
<h3>Borrowers</h3>
<p>People with {g('float','floating-rate')} home and personal loans may see their EMIs revised, and banks may also review the rates they pay on deposits. [[outlook]] Most new floating-rate retail loans in India are linked to an {g('ebr','external benchmark')}, often the repo rate itself, so changes reach borrowers at the loan’s next reset.</p>
<h3>Savers</h3>
<p>Higher policy rates can lead banks to offer more on fixed deposits, but that is each bank’s call, and it is not automatic. Check your bank’s current rates before you renew a deposit.</p>
<h3>Debt fund investors</h3>
<p>When rates rise, bonds already issued lose some value, because new bonds pay more. Funds that hold longer bonds, with a higher {g('dur')}, usually move the most. Funds that hold very short bonds move far less.</p>
<h3>Companies, and so their shares</h3>
<p>Firms that borrow heavily pay more interest, which can eat into profit. A company’s {g('cover')} shows how easily its profit pays its interest bill. That is why the same rate rise can matter a lot to one company and hardly at all to another.</p>'''),
  ('sip', 'Where SIP investors stood before the hike', f'''
<p>{g('sip','SIP')} money kept coming in through October, the last month with full data before the hike. Investors put ₹32,160 crore into SIPs, 8.9% more than a year earlier and the third month in a row above ₹32,000 crore. [[ventura]]</p>
<div class="stats"><div class="stat"><b>₹32,160 cr</b><span>SIP money in October</span></div><div class="stat"><b>50.68 lakh</b><span>new SIPs started</span></div><div class="stat"><b class="down">59.12 lakh</b><span>SIPs stopped or completed</span></div></div>
<p>More SIPs ended than began, which puts the {g('stop')} at about 117%. That figure includes SIPs that simply reached their end date, so it is not the same as investors pulling money out. [[ventura]] We look at it in detail in <a href="/blog/sip-stoppage-ratio-october-2026/">More SIPs ended than started in October</a>.</p>'''),
  ('test', 'Test it yourself', '''
<p>You do not have to guess how a rate rise reaches a company’s profit. On FinLit you can try it.</p>
{{FEATURE}}
<p>Prism’s Quality part also looks at borrowing and interest cover, so it shows at a glance which companies lean most on debt.</p>'''),
  ('ask', 'Three questions to ask yourself', '''
<ol><li>Is my loan on a floating rate, and how much would a higher EMI change my month?</li>
<li>How long are the bonds in my debt funds? The fund’s factsheet shows its duration.</li>
<li>Do the companies I follow carry heavy debt? Check their interest cover.</li></ol>'''),
 ],
 feature=('stresslab',),
 faq=[('What is the repo rate now?', 'The repo rate is 6%. The RBI raised it by 50 basis points, from 5.5%, on 4 December 2026.'),
      ('Will my home loan EMI go up after the repo rate hike?', 'If your loan has a floating rate linked to the repo rate or another benchmark, your lender may raise your EMI or extend your loan tenure at the next reset. Your loan agreement says how often the rate resets.'),
      ('How does a repo rate hike affect debt mutual funds?', 'When rates rise, existing bonds lose some value, so debt funds can fall in the short run. Funds with a longer duration usually fall more than funds holding short-term bonds.'),
      ('Does a rate hike mean I should stop my SIP?', 'This article cannot answer that for you. It depends on your goals, how long you plan to stay invested and your other savings. FinLit Ventures gives information only; for advice, speak to a SEBI-registered investment adviser.')],
 gloss=['repo','mpc','bps','tight','float','ebr','dur','cover','sip','stop'],
 keep=[('rel', ['sip-stoppage-ratio-october-2026', 'what-is-repo-rate', 'gold-silver-etf-inflows-2026']), ('tools', ['stresslab', 'prism', 'compare']), ('start', ['what-is-repo-rate', 'glossary', 'mfscore'])],
))

# 2 ------------------------------------------------------------------------
ARTICLES.append(dict(
 slug='sip-stoppage-ratio-october-2026', cat='Hot Topics', type='report',
 title='More SIPs ended than started in October. What the stoppage ratio really says',
 seo_title='SIP Stoppage Ratio Hits 117% (Oct 2026): What It Really Means',
 description='59.12 lakh SIPs stopped or ended in October 2026 against 50.68 lakh new ones. What the SIP stoppage ratio measures, and why inflows still held at ₹32,160 crore.',
 keywords='SIP stoppage ratio October 2026, AMFI SIP data October 2026, SIP inflows 32160 crore, SIP discontinued, mutual fund inflows October 2026',
 date='2026-12-05', read=6, card_icon='bars', card_tone='mint',
 card_desc='59.12 lakh SIPs ended against 50.68 lakh new ones, per AMFI data. What the ratio does and does not tell you.',
 dek='The headline sounds alarming. The full AMFI data tells a calmer, more useful story about how Indians are investing.',
 topic='AMFI data, October 2026',
 hero=('SIPs in October 2026, AMFI data', '50.68 lakh', '59.12 lakh', 'New SIPs started vs SIPs stopped or completed',
       [('117%', 'stoppage ratio, about'), ('₹32,160 cr', 'still invested through SIPs'), ('+8.9%', 'SIP money, year on year')],
       ['ventura']),
 summary=['In October, 59.12 lakh SIPs stopped or completed while 50.68 lakh began: a stoppage ratio of about 117%. [[ventura]]',
          'SIP money still came to ₹32,160 crore, up 8.9% on a year earlier. [[ventura]]',
          'The ratio counts SIPs that simply reached their end date, so it is not a measure of panic selling. [[ventura]]',
          'Equity funds took in ₹32,994 crore, about 14% less than in September, but still a 68th month of net inflows. [[ventura]]'],
 sections=[
  ('numbers', 'The October numbers', f'''
<p>The Association of Mutual Funds in India (AMFI) released its October data on 11 November. The {g('sip','SIP')} figures, side by side: [[ventura]]</p>
<div class="table-box"><table><caption>SIP money by month, 2026</caption><thead><tr><th>Month</th><th class="n">SIP contributions</th><th>Note</th></tr></thead><tbody>
<tr><td>August</td><td class="n">₹32,297 crore</td><td></td></tr>
<tr><td>September</td><td class="n">₹32,490 crore</td><td>Record</td></tr>
<tr><td>October</td><td class="n">₹32,160 crore</td><td>Down 1% on the month, up 8.9% on the year</td></tr>
</tbody></table></div>
<p class="src-note">Source: Ventura Securities, citing AMFI data. [[ventura]]</p>
<div class="stats"><div class="stat"><b>50.68 lakh</b><span>new SIPs registered</span></div><div class="stat"><b class="down">59.12 lakh</b><span>SIPs stopped or completed</span></div><div class="stat"><b>₹17.68 lakh cr</b><span>SIP assets, roughly</span></div></div>
<p>October was the third month in a row above ₹32,000 crore. The industry’s total {g('aum','assets under management')} rose 0.9% on the month to ₹83.39 lakh crore. [[ventura]]</p>'''),
  ('ratio', 'What the stoppage ratio measures', f'''
<p>The {g('stop')} divides the SIPs that ended in a month by the new ones that started. In October that came to about 117%: for every 100 new SIPs, roughly 117 ended. [[ventura]]</p>
<p>The catch is in the word “ended”. AMFI counts both SIPs that investors stopped and SIPs that completed their chosen term, for example a three-year plan that started in late 2023. A completed SIP is often a success, not a retreat: the investor kept going until the end. That is why the ratio on its own does not tell you that money is leaving funds. [[ventura]]</p>
<blockquote class="pull">A stoppage ratio above 100% means more SIPs ended than began. It does not mean more money left than came in.</blockquote>
<p>When a SIP ends, the instalments stop, but the units already bought stay invested until the investor sells them.</p>'''),
  ('flows', 'Money kept coming in', f'''
<p>Equity mutual funds took {g('netflow','net inflows')} of ₹32,994 crore in October, close to 14% less than September’s ₹38,306.55 crore, but the 68th month in a row in which more money came in than went out. [[ventura]] [[kotak_eq]]</p>
<ul><li>Large- and mid-cap funds took in ₹8,484 crore.</li>
<li>{g('smallcap','Small-cap funds')} took in ₹6,408 crore, 29% less than in September.</li>
<li>{g('fii','Foreign institutional investors')} sold a net ₹34,843 crore of Indian shares, while the Nifty 50 still rose 1.91% over the month.</li></ul>
<p>Put together, Indian households kept buying through SIPs while foreign investors sold. [[ventura]]</p>'''),
  ('yours', 'What to look at in your own SIPs', '''
<p>Industry numbers describe millions of investors. Your own plan is the one that matters to you. Three things worth checking:</p>
<ol><li><strong>Why would you stop?</strong> A goal reached, or a change in your money, is a different reason from a bad month in the market.</li>
<li><strong>Is the fund still doing its job?</strong> Compare it with funds in the same category, not with last year’s top performer.</li>
<li><strong>What does it cost?</strong> The expense ratio comes out every year, good year or bad.</li></ol>
{{FEATURE}}'''),
 ],
 feature=('compare',),
 faq=[('What is the SIP stoppage ratio?', 'It is the number of SIPs that stopped or completed in a month, divided by the number of new SIPs registered in the same month. In October 2026 it was about 117%.'),
      ('Does a stoppage ratio above 100% mean investors are pulling out?', 'Not necessarily. The count includes SIPs that completed their term. In October 2026, SIP contributions were still ₹32,160 crore, up 8.9% on a year earlier.'),
      ('What happens to my money when a SIP completes?', 'The monthly instalments stop. The units you have already bought stay invested in the fund until you sell them.'),
      ('Should I stop my SIP when markets fall?', 'That depends on your goals, time frame and finances, and this article cannot decide it for you. FinLit Ventures gives information only; a SEBI-registered investment adviser can give personal advice.')],
 gloss=['sip','stop','aum','netflow','smallcap','fii','ter'],
 keep=[('rel', ['rbi-repo-rate-hike-december-2026', 'gold-silver-etf-inflows-2026', 'what-is-repo-rate']), ('tools', ['compare', 'mfscore', 'prism']), ('start', ['glossary', 'mfscore', 'what-is-repo-rate'])],
))

# 3 ------------------------------------------------------------------------
ARTICLES.append(dict(
 slug='gold-silver-etf-inflows-2026', cat='Industry Insights', type='report',
 title='Gold ETFs took in more in ten months of 2026 than in all of 2025. Then October cooled',
 seo_title='Gold ETF Inflows 2026: ₹49,399 Crore in 10 Months, Then a Dip',
 description='Gold ETFs drew ₹49,399 crore from January to October 2026, more than all of 2025. Why October slowed, why silver ETFs jumped 57%, and what to check first.',
 keywords='gold ETF inflows 2026, gold ETF October 2026, silver ETF inflows, gold fund of funds SEBI restriction, AMFI gold ETF data',
 date='2026-12-02', read=7, card_icon='coin', card_tone='cream',
 card_desc='₹49,399 crore came in from January to October, more than the ₹42,961 crore of 2025.',
 dek='Indian investors kept buying gold through funds all year. October brought a slowdown, a pause on some gold funds of funds, and a rush into silver.',
 topic='AMFI and WGC data',
 hero=('Gold ETF net inflows, AMFI data', '₹42,961 cr', '₹49,399 cr', 'All of 2025 vs January to October 2026',
       [('−22%', 'gold ETF inflows in October vs September'), ('+57%', 'silver ETF inflows in October'), ('126 t', 'gold held by Indian ETFs, October')],
       ['fivepaisa', 'kotak_gold', 'bt_wgc']),
 summary=['Gold ETFs took in ₹49,399 crore from January to October 2026, more than the ₹42,961 crore of all of 2025. [[fivepaisa]]',
          'October inflows fell 22% to ₹3,474 crore, while silver ETFs drew 57% more, at ₹3,092 crore. [[kotak_gold]]',
          'Several fund houses paused fresh money into gold funds of funds in mid-October after talks with SEBI. [[kotak_gold]]',
          'Gold and silver ETFs that track the same metal still differ in expense ratio, tracking error and trading volume.'],
 sections=[
  ('year', 'A record pace for gold funds', f'''
<p>Gold {g('etf','ETFs')} received net inflows of about ₹49,399 crore between January and October 2026, based on AMFI data compiled by Morningstar. That is already more than the ₹42,961 crore that came in during the whole of 2025. [[fivepaisa]]</p>
<p>The World Gold Council counts the same trend in metal: Indian gold ETFs added 2.2 tonnes in October, taking their holdings to 126 tonnes, and 64,163 new {g('folio','folios')} took the total to 1.274 crore. October was the fifth month in a row of net buying, by its count. [[bt_wgc]]</p>'''),
  ('october', 'What changed in October', f'''
<div class="table-box"><table><caption>ETF net inflows, AMFI data</caption><thead><tr><th>Fund type</th><th class="n">September 2026</th><th class="n">October 2026</th><th class="n">Change</th></tr></thead><tbody>
<tr><td>Gold ETFs</td><td class="n">₹4,450.61 cr</td><td class="n">₹3,474.03 cr</td><td class="n">−22%</td></tr>
<tr><td>Silver ETFs</td><td class="n">₹1,974.32 cr</td><td class="n">₹3,092.22 cr</td><td class="n">+57%</td></tr>
</tbody></table></div>
<p class="src-note">Source: Kotak Neo, citing AMFI data released on 11 November 2026. [[kotak_gold]]</p>
<p>September’s gold figure had been a seven-month high. Together, gold and silver ETFs still drew ₹6,566.25 crore in October. [[kotak_gold]]</p>
<h3>The pause on gold funds of funds</h3>
<p>Around 15 and 16 October, several fund houses, including HDFC, Kotak Mahindra and UTI, stopped taking fresh money into their gold {g('fof','funds of funds')} after discussions with SEBI. Investors could still redeem, and the ETFs themselves kept trading on the exchange. Reuters reported that the concern was the effect of gold imports on India’s trade deficit and the rupee. [[kotak_gold]]</p>
<h3>Falling prices</h3>
<p>Gold prices also fell nearly 10% over the two months to 31 October. AMFI’s data does not show how much of October’s slowdown came from the pause and how much from prices. [[kotak_gold]]</p>
<p>Early November suggested buying had not stopped: the World Gold Council estimated ₹2,450 crore of inflows from 1 to 11 November. [[bt_wgc]]</p>'''),
  ('compare', 'Gold ETF, gold fund of funds, or the real thing?', f'''
<p>The three ways most people own gold work differently:</p>
<div class="table-box"><table><caption>How the common ways to own gold compare</caption><thead><tr><th></th><th>Gold ETF</th><th>Gold fund of funds</th><th>Physical gold</th></tr></thead><tbody>
<tr><td>Needs a demat account</td><td>Yes</td><td>No</td><td>No</td></tr>
<tr><td>How you buy</td><td>On the exchange, like a share</td><td>From the fund house, like any mutual fund</td><td>From a jeweller or bank</td></tr>
<tr><td>Yearly cost</td><td>The ETF’s {g('ter','expense ratio')}</td><td>Its own expense ratio plus that of the ETF it holds</td><td>Making charges and storage</td></tr>
<tr><td>Purity and storage worries</td><td>None</td><td>None</td><td>Yours</td></tr>
</tbody></table></div>
<p>Silver ETFs work the same way as gold ETFs. Silver prices have tended to swing more than gold’s, in both directions.</p>'''),
  ('check', 'Four numbers that matter with any gold or silver ETF', f'''
<ol><li><strong>Expense ratio.</strong> Every ETF tracks the same metal, so a lower yearly fee leaves more of the return with you.</li>
<li><strong>{g('te','Tracking error')}.</strong> How closely the ETF has followed the metal’s price.</li>
<li><strong>Trading volume.</strong> An ETF that trades thinly can be harder to buy or sell near its fair value.</li>
<li><strong>Its share of the portfolio.</strong> The bigger the share of savings held in metals, the more a swing in their price moves the whole portfolio.</li></ol>
{{{{FEATURE}}}}'''),
 ],
 feature=('funds',),
 faq=[('How much money went into gold ETFs in 2026?', 'About ₹49,399 crore from January to October 2026, according to AMFI data compiled by Morningstar. That is more than the ₹42,961 crore of the whole of 2025.'),
      ('Why did gold ETF inflows fall in October 2026?', 'Inflows fell 22% to ₹3,474.03 crore. Gold prices fell nearly 10% over September and October, and several fund houses paused fresh money into gold funds of funds after talks with SEBI. AMFI data does not split the effect of each.'),
      ('What is the difference between a gold ETF and a gold fund of funds?', 'A gold ETF trades on the stock exchange and needs a demat account. A gold fund of funds is a mutual fund that buys gold ETF units for you, so it needs no demat account but adds a second layer of cost.'),
      ('Can I still sell my gold fund of funds units?', 'Yes. The October 2026 pause stopped fresh investments only. Redemptions were not restricted, and gold ETFs kept trading on the exchange.')],
 gloss=['etf','fof','folio','ter','te','aum'],
 keep=[('rel', ['sip-stoppage-ratio-october-2026', 'rbi-repo-rate-hike-december-2026', 'what-is-repo-rate']), ('tools', ['funds', 'compare', 'stresslab']), ('start', ['glossary', 'what-is-repo-rate', 'mfscore'])],
))

# 4 ------------------------------------------------------------------------
ARTICLES.append(dict(
 slug='what-is-repo-rate', cat='Explainers', type='article',
 title='What is the repo rate? A plain guide for Indian investors',
 seo_title='What Is the Repo Rate? Meaning and Impact on EMIs, FDs, Funds',
 description='What the RBI repo rate is, who sets it, where it stands today (6%) and how it reaches your home loan EMI, fixed deposits, debt funds and shares. A plain-English guide.',
 keywords='what is repo rate, repo rate meaning, repo rate India, repo rate and EMI, repo rate vs reverse repo, current repo rate',
 date='2026-12-06', read=6, card_icon='book', card_tone='cream',
 card_desc='What the RBI’s main rate is, and how it reaches your loan, your deposits and your funds.',
 dek='One number set by the RBI ends up in your EMI, your fixed deposit and your fund returns. Here is how, from the start.',
 topic='Explainer',
 hero=('Repo rate today', '5.50%', '6.00%', 'Raised on 4 December 2026',
       [('6', 'members on the Monetary Policy Committee'), ('0.01%', 'is one basis point'), ('4+', 'policy meetings a year, at least')],
       ['rbi']),
 summary=['The repo rate is what the RBI charges banks to borrow money for short periods.',
          'It is set by the six-member Monetary Policy Committee and stands at 6% after a rise on 4 December 2026. [[rbi]]',
          'Floating-rate loans, deposit rates, bond prices and company profits all respond to it, at different speeds.',
          'A higher repo rate usually means dearer loans and, over time, better deposit rates.'],
 sections=[
  ('meaning', 'The repo rate in one line', f'''
<p>The {g('repo')} is the interest rate at which the Reserve Bank of India lends money to banks for short periods, usually overnight. Banks borrow when they are short of cash, and they pledge government bonds as security.</p>
<p>The name comes from “repurchase agreement”: the bank sells bonds to the RBI and agrees to buy them back the next day at a slightly higher price. The gap between the two prices is the interest.</p>'''),
  ('who', 'Who sets it, and how often', f'''
<p>The repo rate is set by the {g('mpc')}. It has six members: three from the RBI, including the Governor, who chairs it, and three outside members appointed by the government. Each member votes, and the majority decides; if the vote is tied, the Governor has a second, deciding vote.</p>
<p>The law requires the committee to meet at least four times a year; in practice it usually meets every two months. After each meeting it publishes its decision and its reasons, and the minutes follow about two weeks later.</p>
<p>At its December 2026 meeting the committee raised the rate by 50 {g('bps')} to 6%, by five votes to one. [[rbi]] It had raised it to 5.5% in October. [[swarajya]] Read what that means for you in <a href="/blog/rbi-repo-rate-hike-december-2026/">The RBI raised the repo rate to 6%</a>.</p>'''),
  ('reach', 'How the repo rate reaches your money', f'''
<div class="table-box"><table><caption>What usually happens when the repo rate rises</caption><thead><tr><th>Where</th><th>What usually happens</th><th>How fast</th></tr></thead><tbody>
<tr><td>Floating-rate loans</td><td>EMIs rise, or loan tenures get longer</td><td>At the loan’s next reset</td></tr>
<tr><td>Fixed deposits</td><td>Banks may offer more on new deposits</td><td>Varies by bank; not automatic</td></tr>
<tr><td>Debt funds</td><td>Prices of existing bonds fall; longer bonds fall more</td><td>Quickly</td></tr>
<tr><td>Shares</td><td>Companies with heavy debt pay more interest</td><td>Over the next few quarters</td></tr>
</tbody></table></div>
<p>When the repo rate falls, the same arrows point the other way. Lenders may revise EMIs and banks may review deposit rates after a change. [[outlook]]</p>
<h3>Loans</h3>
<p>Most new {g('float','floating-rate')} home and personal loans are linked to an {g('ebr','external benchmark')}, often the repo rate itself. So a change in the repo rate passes through to your loan at its next reset date, which your loan agreement sets out.</p>
<h3>Debt funds</h3>
<p>A fund’s {g('dur')} tells you how much its price tends to move when rates change. A fund with a duration of five years moves far more than one with a duration of six months.</p>'''),
  ('vs', 'Repo rate, reverse repo and the standing deposit facility', f'''
<p>The repo rate is what banks pay to borrow from the RBI. The opposite flow, banks parking spare money with the RBI, earns a lower rate. That job used to be done by the fixed reverse repo rate; since 2022 the {g('sdf')} sets the floor instead. Together they keep short-term market rates in a narrow band around the repo rate.</p>
{{{{FEATURE}}}}'''),
 ],
 feature=('stresslab',),
 faq=[('What is the current repo rate in India?', 'The repo rate is 6%, after the RBI’s Monetary Policy Committee raised it by 50 basis points on 4 December 2026.'),
      ('Who decides the repo rate?', 'The RBI’s six-member Monetary Policy Committee, chaired by the Governor. Three members are from the RBI and three are appointed by the government.'),
      ('What is the difference between the repo rate and the reverse repo rate?', 'The repo rate is what banks pay to borrow from the RBI. The reverse repo rate is what banks earn by lending spare money to the RBI. Today the standing deposit facility rate does that job as the floor for short-term rates.'),
      ('Does a higher repo rate mean higher FD rates?', 'Often, but not automatically. Each bank decides its own deposit rates, and changes can take time to show up.')],
 gloss=['repo','mpc','bps','float','ebr','dur','sdf'],
 keep=[('rel', ['rbi-repo-rate-hike-december-2026', 'sip-stoppage-ratio-october-2026', 'gold-silver-etf-inflows-2026']), ('tools', ['stresslab', 'prism', 'funds']), ('start', ['glossary', 'mfscore', 'compare'])],
))

BY = {a['slug']: a for a in ARTICLES}

TOOLS = {
 'stresslab': dict(name='Stress Lab', url=SITE + '/research/stress-lab', plan='PLATINUM', cat='FinLit tool', icon='bolt', tone='dark',
     desc='Shock crude, the rupee or interest rates and watch earnings react.',
     tiles=[('Your levers', 'Crude, rupee, inflation'), ('Shocks', 'Interest rates and demand'), ('Earnings react', 'See the change in profit'), ('Compare companies', 'Side by side')],
     go='Open Stress Lab', why='Run the test from this article on a company you follow.'),
 'prism': dict(name='FinLit Prism', url=SITE + '/prism', plan='', cat='FinLit tool', icon='prism', tone='dark',
     desc='One score out of 100 for every company: growth, valuation, quality and risk, plus two technical views.',
     tiles=[], go='Open FinLit Prism', why='Quality looks at borrowing and interest cover.'),
 'compare': dict(name='Compare mutual funds', url=SITE + '/funds/compare', plan='', cat='FinLit tool', icon='pie', tone='mint',
     desc='Put fund plans side by side, part by part: performance, risk, cost and quality.',
     tiles=[('Side by side', 'Plans in one view'), ('Mutual Fund Score', 'Four parts, out of 100'), ('Same category', 'Like against like'), ('Costs', 'Expense ratios together')],
     go='Compare funds', why='Check a SIP fund against others in its category.'),
 'mfscore': dict(name='Mutual Fund Score', url=SITE + '/fund-score-screener', plan='', cat='FinLit tool', icon='pie', tone='cream',
     desc='Every fund plan scored out of 100 and ranked against funds like it.', tiles=[], go='See fund scores', why='A plain starting point for choosing a fund.'),
 'funds': dict(name='Mutual funds and ETFs', url=SITE + '/funds', plan='', cat='FinLit tool', icon='coin', tone='mint',
     desc='Look up 8,300+ fund plans and 350+ ETFs, with prices updated after every close.',
     tiles=[('8,300+', 'mutual fund plans'), ('350+', 'ETFs'), ('Daily prices', 'Updated after the close'), ('Fund reports', 'Score, returns, risk')],
     go='Explore funds and ETFs', why='Look up any gold or silver ETF, with its score, returns and risk.'),
 'glossary': dict(name='The FinLit glossary', url=SITE + '/glossary', plan='', cat='Learn', icon='book', tone='mint',
     desc='1,000+ investing terms explained in plain words, free.', tiles=[], go='Open the glossary', why='Every tough word, in plain language.'),
}

CATS = [('Hot Topics', 'What is moving markets this week, explained.'),
        ('Explainers', 'One idea at a time, from the ground up.'),
        ('Myth Busters', 'Common beliefs about investing, checked against the facts.'),
        ('Investing Basics', 'Start here if you are new to funds or shares.'),
        ('Industry Insights', 'Flows, sectors and how to read them with FinLit tools.')]

# ---------------------------------------------------------------- helpers
ICONS = {
 'prism': '<svg width="96" height="84" viewBox="0 0 96 84" aria-hidden="true"><path d="M48 4 L6 78 L60 58 Z" fill="#8eddb2"/><path d="M48 4 L60 58 L90 78 Z" fill="#2b8a5e"/><path d="M6 78 L60 58 L90 78 Z" fill="#4fae7f"/></svg>',
 'line': '<svg width="130" height="76" viewBox="0 0 120 70" fill="none" stroke="{s}" stroke-width="3" aria-hidden="true"><path d="M4 60 L30 42 L52 50 L80 20 L116 8"/><path d="M100 6 L116 8 L112 24" stroke="#c9a24e"/></svg>',
 'bars': '<svg width="84" height="84" viewBox="0 0 24 24" fill="none" stroke="{s}" stroke-width="1.4" aria-hidden="true"><path d="M4 19V5M4 19h16"/><path d="M8 15v-4M12 15V8M16 15v-6"/></svg>',
 'bolt': '<svg width="84" height="84" viewBox="0 0 24 24" fill="none" stroke="{s}" stroke-width="1.4" aria-hidden="true"><path d="M13 2 L4 14h7l-1 8 9-12h-7z"/></svg>',
 'pie': '<svg width="84" height="84" viewBox="0 0 24 24" fill="none" stroke="{s}" stroke-width="1.4" aria-hidden="true"><path d="M12 3a9 9 0 1 0 9 9h-9z"/><path d="M15 2.5A9 9 0 0 1 21.5 9H15z"/></svg>',
 'rupee': '<svg width="84" height="84" viewBox="0 0 24 24" fill="none" stroke="{s}" stroke-width="1.4" aria-hidden="true"><path d="M7 4h10M7 8.5h10M9 4c4 0 5.5 2 5.5 4.5S13 13 9 13l7 7"/></svg>',
 'book': '<svg width="84" height="84" viewBox="0 0 24 24" fill="none" stroke="{s}" stroke-width="1.4" aria-hidden="true"><path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2z"/><path d="M4 19V5M9 7h6"/></svg>',
 'coin': '<svg width="84" height="84" viewBox="0 0 24 24" fill="none" stroke="{s}" stroke-width="1.4" aria-hidden="true"><ellipse cx="12" cy="6" rx="7" ry="3"/><path d="M5 6v6c0 1.7 3.1 3 7 3s7-1.3 7-3V6"/><path d="M5 12v6c0 1.7 3.1 3 7 3s7-1.3 7-3v-6"/></svg>',
}
def icon(name, tone):
    return ICONS[name].replace('{s}', '#d4b26a' if tone == 'dark' else '#1f6b49')

def hdate(iso):
    y, m, d = iso.split('-')
    return f"{int(d)} {['January','February','March','April','May','June','July','August','September','October','November','December'][int(m)-1]} {y}"

def sdate(iso):
    y, m, d = iso.split('-')
    return f"{int(d)} {['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][int(m)-1]} {y}"

def card(title, url, cat, desc, meta, ic, tone, typ='article', why=None, external=False):
    tag = '<span class="tag">Report &amp; data</span>' if typ == 'report' else ''
    w = f'<p class="why">{E(why)}</p>' if why else ''
    return (f'<a class="card" href="{url}" data-type="{typ}"><div class="cover {tone}">{icon(ic, tone)}{tag}</div>'
            f'<div class="body"><span class="cat">{E(cat)}</span><h3>{E(title)}</h3><p>{E(desc)}</p>{w}<span class="meta">{E(meta)}</span></div></a>')

def article_card(a, why=None):
    return card(a['title'], f"/blog/{a['slug']}/", a['cat'], a['card_desc'], f"{sdate(a['date'])} · {a['read']} min read", a['card_icon'], a['card_tone'], a['type'], why)

def tool_card(k, why=None):
    t = TOOLS[k]
    return card(t['name'], t['url'], t['cat'], t['desc'], 'On finlitventures.com', t['icon'], t['tone'], 'article', why or t['why'])

def header(kind='home'):
    return f'''<a class="skip" href="#main">Skip to content</a>
<header class="site-header">
<div class="wrap bar">
<a class="logo" href="/"><img src="/assets/img/finlit-logo-dark.png" alt="FinLit Ventures home" width="130" height="38"></a>
<button type="button" class="menu-btn" aria-expanded="false" aria-controls="site-menu"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg><span>Menu</span></button>
<div class="menu" id="site-menu">
<nav class="site-nav" aria-label="Main">
<a href="/portfolio">My portfolio</a><a href="/research">Research</a><a href="/markets">Markets</a><a href="/results">Results &amp; news</a><a href="/funds">MF &amp; ETF</a><a href="/plans">Plans</a><a href="/blog/" aria-current="page">Blog</a>
</nav>
<div class="head-actions">
<a class="btn btn-ai" href="/ai"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#d4b26a" stroke-width="2" aria-hidden="true"><path d="M12 3l1.8 4.7L18.5 9l-4.7 1.8L12 15.5l-1.8-4.7L5.5 9l4.7-1.3z"/></svg>Ask FinLit AI</a>
<a class="btn btn-ghost" href="/sign-in">Sign in</a>
<a class="btn btn-mint" href="/sign-up">Start free</a>
</div>
</div>
</div>
{'<div class="progress" aria-hidden="true"><span></span></div>' if kind == 'article' else ''}
</header>'''

FOOTER = '''<footer class="site-footer">
<div class="wrap cols">
<div class="foot-brand"><img src="/assets/img/finlit-logo-dark.png" alt="FinLit Ventures" width="164" height="48" loading="lazy"><p>Research deeper. Invest with clarity.</p></div>
<nav aria-label="Footer">
<div><h2>Research</h2><a href="/prism">FinLit Prism</a><a href="/research/stress-lab">Stress Lab</a><a href="/sectors">Sector Pulse</a><a href="/screener">Stock screener</a></div>
<div><h2>Funds</h2><a href="/funds">Mutual funds and ETFs</a><a href="/funds/compare">Compare mutual funds</a><a href="/fund-score-screener">Mutual Fund Score</a></div>
<div><h2>Learn</h2><a href="/blog/">Blog</a><a href="/glossary">Glossary</a><a href="/blog/rss.xml">RSS feed</a></div>
<div><h2>Company</h2><a href="/plans">Plans</a><a href="mailto:contact@finlitventures.com">contact@finlitventures.com</a></div>
</nav>
</div>
<div class="wrap"><p class="legal">© 2026 FinLit Ventures. Information and education only, not investment advice. FinLit Ventures is not registered with SEBI as an investment adviser or research analyst.</p></div>
</footer>'''

NEWS = '''<section class="news" aria-labelledby="news-h"><div class="wrap"><div class="box">
<div class="news-copy"><h2 id="news-h">One clear read on the market, every week</h2><p>Plain words, no tips, no spam. Unsubscribe in one click.</p></div>
<form action="#" method="post" novalidate>
<label class="sr-only" for="{id}">Email address</label>
<input id="{id}" name="email" type="email" autocomplete="email" placeholder="you@example.com" required>
<button class="btn btn-{btn}" type="submit">Subscribe</button>
<p class="msg" role="status" hidden></p>
</form>
</div></div></section>'''

def head(title, desc, canon, og_img, extra_meta='', ld=None, keywords=None):
    lds = ''.join(f'\n<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>' for x in (ld or []))
    kw = f'\n<meta name="keywords" content="{E(keywords)}">' if keywords else ''
    return f'''<!doctype html>
<html lang="en-IN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{E(title)}</title>
<meta name="description" content="{E(desc)}">{kw}
<meta name="robots" content="index, follow, max-image-preview:large">
<link rel="canonical" href="{canon}">
<meta property="og:site_name" content="FinLit Ventures">
<meta property="og:locale" content="en_IN">
<meta property="og:title" content="{E(title)}">
<meta property="og:description" content="{E(desc)}">
<meta property="og:url" content="{canon}">
<meta property="og:image" content="{og_img}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{E(title)}">
<meta name="twitter:description" content="{E(desc)}">
<meta name="twitter:image" content="{og_img}">{extra_meta}
<link rel="icon" type="image/png" sizes="32x32" href="/assets/img/favicon-32.png">
<link rel="apple-touch-icon" href="/assets/img/finlit-mark-180.png">
<link rel="alternate" type="application/rss+xml" title="FinLit blog" href="{SITE}/blog/rss.xml">
<link rel="preload" href="/assets/fonts/inter-latin-400-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/assets/fonts.css">
<link rel="stylesheet" href="/assets/blog.css">{lds}
</head>'''

PUBLISHER = {'@type': 'Organization', 'name': 'FinLit Ventures', 'url': SITE, 'logo': {'@type': 'ImageObject', 'url': SITE + '/assets/img/finlit-logo-light.png'}}

# ---------------------------------------------------------------- article page
def build_article(a):
    url = f"{SITE}/blog/{a['slug']}/"
    og = f"{SITE}/assets/og/{a['slug']}.png"
    order = []
    def cite(m):
        k = m.group(1)
        if k not in order: order.append(k)
        n = order.index(k) + 1
        return f'<sup><a href="#src-{n}" aria-label="Source {n}">[{n}]</a></sup>'
    def fill(s):
        s = s.replace('{{FEATURE}}', feature_html(a['feature'][0], url)).replace('{FEATURE}', feature_html(a['feature'][0], url))
        return re.sub(r'\s?\[\[(\w+)\]\]', cite, s)
    summary = ''.join(f'<li>{fill(x)}</li>' for x in a['summary'])
    body = ''.join(f'\n<h2 id="{sid}">{E(h)}</h2>{fill(s)}' for sid, h, s in a['sections'])
    lbl, frm, to, sub, kpis, hsrc = a['hero']
    for k in hsrc:
        if k not in order: order.append(k)
    hero_src = ', '.join(f'{SRC[k][0]} [{order.index(k)+1}]' for k in hsrc)
    kp = ''.join(f'<div class="kpi"><b>{E(x)}</b><span>{E(y)}</span></div>' for x, y in kpis)
    sources = ''.join(f'<li id="src-{i+1}">{E(SRC[k][0])}, <a href="{SRC[k][2]}" rel="noopener" target="_blank">{E(SRC[k][1])}</a>, {E(SRC[k][3])}.</li>' for i, k in enumerate(order))
    a['_prep'] = dict(order=list(order), summary=summary, body=body)
    faq = ''.join(f'<details><summary>{E(q)}</summary><p>{E(ans)}</p></details>' for q, ans in a['faq'])
    gl_used = a['gloss']
    gl_json = json.dumps({k: GLOSS[k] for k in GLOSS}, ensure_ascii=False)
    words = ''.join(f'<button type="button" data-jump="{k}">{E(GLOSS[k][0])}</button>' for k in gl_used if f'data-term="{k}"' in body)
    dl = ''.join(f'<div><dt>{E(GLOSS[k][0])}</dt><dd>{E(GLOSS[k][1])}</dd></div>' for k in gl_used)
    toc = ''.join(f'<li><a href="#{sid}">{E(h)}</a></li>' for sid, h, _ in a['sections'])
    toc += '<li><a href="#faq">Questions people ask</a></li><li><a href="#words">Words in this article</a></li><li><a href="#sources">Sources</a></li>'
    # keep reading
    tabs_def = {'rel': 'Because you read this', 'tools': 'Try it on FinLit', 'start': 'New to investing'}
    tabbtn, panels = '', ''
    for i, (tid, items) in enumerate(a['keep']):
        cards = []
        for it in items:
            if it in BY:
                o = BY[it]
                why = {'rel': f"Related: {o['cat'].lower()} from this week.", 'start': 'Start here: the idea from the ground up.'}.get(tid, None)
                if it == 'what-is-repo-rate': why = 'The idea behind the news, from the start.'
                if it == 'rbi-repo-rate-hike-december-2026': why = 'This week’s biggest rate decision, explained.'
                if it == 'sip-stoppage-ratio-october-2026': why = 'What SIP investors actually did, in AMFI data.'
                if it == 'gold-silver-etf-inflows-2026': why = 'Where else Indian savers are putting money.'
                cards.append(article_card(o, why))
            else:
                cards.append(tool_card(it))
        sel = i == 0
        tabbtn += f'<button type="button" role="tab" id="tab-{tid}" aria-controls="panel-{tid}" aria-selected="{str(sel).lower()}" tabindex="{0 if sel else -1}">{tabs_def[tid]}</button>'
        panels += f'<div role="tabpanel" id="panel-{tid}" aria-labelledby="tab-{tid}" class="grid"{"" if sel else " hidden"}>{"".join(cards)}</div>'

    ld = [
     {'@context': 'https://schema.org', '@type': 'Article' if a['type'] == 'article' else 'Report', 'headline': a['title'], 'description': a['description'],
      'image': [og], 'datePublished': a['date'] + 'T09:00:00+05:30', 'dateModified': a['date'] + 'T09:00:00+05:30',
      'author': {'@type': 'Organization', 'name': 'FinLit research team', 'url': SITE + '/blog/'}, 'publisher': PUBLISHER,
      'mainEntityOfPage': url, 'articleSection': a['cat'], 'keywords': a['keywords'], 'inLanguage': 'en-IN', 'isAccessibleForFree': True,
      'citation': [SRC[k][2] for k in order],
      'speakable': {'@type': 'SpeakableSpecification', 'cssSelector': ['.a-head h1', '.summary']}},
     {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
      {'@type': 'ListItem', 'position': 1, 'name': 'Home', 'item': SITE + '/'},
      {'@type': 'ListItem', 'position': 2, 'name': 'Blog', 'item': SITE + '/blog/'},
      {'@type': 'ListItem', 'position': 3, 'name': a['cat'], 'item': SITE + '/blog/?cat=' + a['cat'].replace(' ', '+')},
      {'@type': 'ListItem', 'position': 4, 'name': a['title'], 'item': url}]},
     {'@context': 'https://schema.org', '@type': 'FAQPage', 'mainEntity': [{'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': ans}} for q, ans in a['faq']]},
    ]
    meta = (f'\n<meta property="og:type" content="article">\n<meta property="article:published_time" content="{a["date"]}T09:00:00+05:30">'
            f'\n<meta property="article:section" content="{E(a["cat"])}">')
    page = head(a['seo_title'] + ' | FinLit', a['description'], url, og, meta, ld, a['keywords']) + f'''
<body>
{header('article')}
<main id="main">
<div class="print-only print-head"><img src="/assets/img/finlit-logo-light.png" alt="FinLit Ventures" width="102" height="30"><span>{E(a['cat'])} · {hdate(a['date'])}</span></div>
<div class="wrap a-top">
<nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a><span aria-hidden="true">/</span><a href="/blog/">Blog</a><span aria-hidden="true">/</span><a href="/blog/?cat={a['cat'].replace(' ', '+')}">{E(a['cat'])}</a></nav>
<div class="a-head">
<div class="pills"><a class="pill" href="/blog/?cat={a['cat'].replace(' ', '+')}">{E(a['cat'])}</a><span class="pill gold">{E(a['topic'])}</span></div>
<h1>{E(a['title'])}</h1>
<p class="dek">{E(a['dek'])}</p>
<div class="byline"><span class="avatar" aria-hidden="true">FL</span><span class="who"><strong>FinLit research team</strong><span class="meta"><time datetime="{a['date']}">{hdate(a['date'])}</time> · {a['read']} min read · <a href="#sources">{len(order)} sources</a></span></span></div>
<a class="print-only print-link" href="{url}"><b>Read it online</b> with free audio, live links and word meanings: {url}</a>
</div>
<div class="actions" role="group" aria-label="Article tools">
<div class="act-group">
<button type="button" class="act primary" id="listen" aria-pressed="false"><span class="dot"><svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true"><path d="M3 1.5v9l7.5-4.5z" fill="#1f6b49"/></svg></span><span class="label">Listen free · {a['read']} min</span></button>
<button type="button" class="act" id="rate" aria-label="Reading speed">1×</button>
<span class="free">Free · Reads aloud with your device's voice</span>
</div>
<div class="act-group">
<a class="act outline" id="pdf" href="/assets/pdf/{a['slug']}.pdf" download="FinLit-{a['slug']}.pdf" type="application/pdf"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M12 3v12M7 10l5 5 5-5M5 21h14"/></svg>Download PDF</a>
<button type="button" class="act" id="copy"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/></svg><span class="label">Copy link</span></button>
<div class="sizer" role="group" aria-label="Text size"><button type="button" data-size="down" aria-label="Smaller text">A−</button><button type="button" data-size="up" aria-label="Larger text">A+</button></div>
</div>
<div class="player" aria-live="polite"><span class="status"></span><span class="track"><span></span></span><span class="pct">0%</span><button type="button" id="stop">Stop</button></div>
<p class="tts-err" role="alert">Your browser can't read aloud. Try Chrome, Edge or Safari.</p>
</div>
<figure class="hero-fig">
<div class="inner">
<div><div class="lbl">{E(lbl)}</div>
<div class="big"><span class="from">{E(frm)}</span><svg width="48" height="20" viewBox="0 0 48 20" aria-hidden="true"><path d="M2 10h40M34 3l8 7-8 7" fill="none" stroke="#d4b26a" stroke-width="3"/></svg><span class="to">{E(to)}</span></div>
<div class="fig-sub">{E(sub)}</div></div>
<div class="kpis">{kp}</div>
</div>
<figcaption>Sources: {E(hero_src)}.</figcaption>
</figure>
<div class="layout">
<aside class="side">
<nav class="panel" aria-label="On this page"><h2>On this page</h2><ol class="toc">{toc}</ol></nav>
<div class="panel"><h2>Tough words in this article</h2><p class="panel-note">Tap a word for a plain meaning.</p><div class="words">{words}</div></div>
</aside>
<article class="prose">
<details class="m-toc"><summary>On this page</summary><ol>{toc}</ol></details>
<section class="summary" aria-label="Summary"><h2>In 30 seconds</h2><ul>{summary}</ul></section>
{body}
<div class="disclaimer">For information and education only. Not investment advice and not a recommendation to buy, sell or hold any security or fund. FinLit Ventures is not registered with SEBI as an investment adviser or research analyst. Figures are from the sources listed below, as of their publication dates.</div>
<h2 id="faq">Questions people ask</h2>
<div class="faq">{faq}</div>
<h2 id="words">Words in this article, in plain language</h2>
<dl class="glossary-list">{dl}</dl>
<p class="note">More in the <a href="{SITE}/glossary">FinLit glossary</a>.</p>
<h2 id="sources">Sources</h2>
<ol class="sources">{sources}</ol>
<p class="updated">Published <time datetime="{a['date']}">{hdate(a['date'])}</time>. We update articles when the figures change.</p>
<div class="helpful"><span class="q"><strong>Was this helpful?</strong> <button type="button" data-vote="yes">Yes</button> <button type="button" data-vote="no">Not really</button></span><span class="thanks" role="status" hidden></span></div>
<div class="author"><span class="avatar" aria-hidden="true">FL</span><div><strong>FinLit research team</strong><p>We explain markets, funds and company numbers in plain words. We never tell you what to buy or sell.</p></div></div>
<p class="print-only print-foot">Read online with audio: {url} · FinLit Ventures · finlitventures.com</p>
</article>
</div>
</div>
<section class="keep" aria-labelledby="keep-h"><div class="wrap">
<div class="sec-head"><div><h2 id="keep-h">Keep reading</h2><p class="sub">Picked by our team for readers of this article.</p></div>
<div class="tabs" role="tablist" aria-label="Reading lists" data-tabs>{tabbtn}</div></div>
{panels}
</div></section>
{NEWS.format(id='nl-a', btn='green')}
</main>
{FOOTER}
<div class="popover" id="popover" role="dialog" aria-label="Word meaning" hidden><div class="pt"><strong></strong><button type="button" aria-label="Close">×</button></div><p></p><a href="{SITE}/glossary">More words in the FinLit glossary</a></div>
<script type="application/json" id="glossary">{gl_json}</script>
<script src="/assets/blog.js" defer></script>
</body>
</html>
'''
    d = os.path.join(ROOT, 'blog', a['slug']); os.makedirs(d, exist_ok=True)
    open(os.path.join(d, 'index.html'), 'w').write(page)

def feature_html(k, page_url):
    t = TOOLS[k]
    plan = f'<span class="plan">{t["plan"]}</span>' if t['plan'] else ''
    tiles = ''.join(f'<span class="tile"><b>{E(x)}</b>{E(y)}</span>' for x, y in t['tiles'])
    tiles = f'<span class="tiles">{tiles}</span>' if tiles else ''
    return (f'<a class="feature" href="{t["url"]}"><span class="top"><span class="name">{E(t["name"])}</span>{plan}</span>'
            f'<span class="desc">{E(t["desc"])}</span>{tiles}<span class="go">{E(t["go"])}</span>'
            f'<span class="url">Open it on FinLit: {t["url"]}</span></a>')

# ---------------------------------------------------------------- home
def build_home():
    url = SITE + '/blog/'
    arts = sorted(ARTICLES, key=lambda x: x['date'], reverse=True)
    lead = BY['rbi-repo-rate-hike-december-2026']
    chips = '<button type="button" class="chip" role="tab" data-cat="all" aria-selected="true">All Articles</button>' + ''.join(
        f'<button type="button" class="chip" role="tab" data-cat="{c}" aria-selected="false">{c}</button>' for c, _ in CATS)
    secs = ''
    for c, blurb in CATS:
        items = [x for x in arts if x['cat'] == c]
        if not items: continue
        secs += (f'<section data-section="{c}" aria-labelledby="h-{c.replace(" ", "-")}"><div class="wrap"><div class="sec-head"><div><h2 id="h-{c.replace(" ", "-")}">{c}</h2><p>{blurb}</p></div>'
                 f'<button type="button" class="see-all" data-cat="{c}">See all {c}</button></div><div class="grid">{"".join(article_card(x) for x in items)}</div></div></section>')
    ld = [{'@context': 'https://schema.org', '@type': 'Blog', 'name': 'FinLit blog', 'url': url, 'description': 'Explainers, myth-busters and thought pieces on investing, in plain language.', 'publisher': PUBLISHER, 'inLanguage': 'en-IN',
           'blogPost': [{'@type': 'BlogPosting', 'headline': x['title'], 'url': f"{SITE}/blog/{x['slug']}/", 'datePublished': x['date'], 'image': f"{SITE}/assets/og/{x['slug']}.png"} for x in arts]},
          {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [{'@type': 'ListItem', 'position': 1, 'name': 'Home', 'item': SITE + '/'}, {'@type': 'ListItem', 'position': 2, 'name': 'Blog', 'item': url}]}]
    page = head('FinLit Blog: Investing Explained in Plain Language', 'Long-form articles on investing, finance and Indian markets: explainers, myth-busters and data reports in plain language. Never a recommendation.', url, SITE + '/assets/og/blog.png', '\n<meta property="og:type" content="website">', ld) + f'''
<body class="home">
{header('home')}
<main id="main">
<section class="hero"><div class="wrap">
<div class="hero-copy"><span class="eyebrow">FINLIT BLOG</span><h1>Long-form articles on investing, finance and markets</h1><p>Explainers, myth-busters and thought pieces on investing, in plain language; never a recommendation.</p></div>
<div class="hero-art" aria-hidden="true">
<svg width="120" height="120" viewBox="0 0 120 120" fill="none"><path d="M4 30 L30 52 L58 36 L84 52" stroke="#7fd8a6" stroke-width="2.5"/><rect x="10" y="88" width="16" height="30" rx="2" fill="#4fae7f" opacity=".6"/><rect x="38" y="70" width="16" height="48" rx="2" fill="#4fae7f" opacity=".75"/><rect x="66" y="52" width="16" height="66" rx="2" fill="#7fd8a6" opacity=".8"/><rect x="94" y="30" width="16" height="88" rx="2" fill="#8eddb2"/></svg>
<div class="stack"><svg width="90" height="90" viewBox="0 0 90 90" fill="none" stroke="#7fd8a6" stroke-width="2.5"><path d="M45 4v10M18 14l7 9M72 14l-7 9M84 40H74"/><path d="M45 26a18 18 0 0 0-10 33v8h20v-8a18 18 0 0 0-10-33z"/><path d="M38 76h14"/></svg>
<div class="tier t1"><span>MYTHS</span></div><div class="tier t2"><span>EXPLAINERS</span></div><div class="tier t3"><span>HOT TOPICS</span></div><div class="shelf"></div></div>
</div>
</div></section>
<section class="filters" aria-label="Filter articles"><div class="wrap">
<div class="chips" role="tablist" aria-label="Categories">{chips}</div>
<div class="filter-row">
<div class="seg" role="group" aria-label="Type"><button type="button" data-type="all" aria-pressed="true">Everything</button><button type="button" data-type="article" aria-pressed="false">Articles</button><button type="button" data-type="report" aria-pressed="false">Reports &amp; data</button></div>
<label class="sr-only" for="post-search">Search posts</label><input class="search" id="post-search" type="search" placeholder="Search posts" autocomplete="off">
<span class="count" role="status"></span>
</div>
</div></section>
<div class="listing" id="listing">
<section id="latest" aria-labelledby="latest-h"><div class="wrap">
<div class="sec-head"><div><h2 id="latest-h">Latest</h2><p>Updated {hdate(arts[0]['date'])}</p></div></div>
<a class="featured" href="/blog/{lead['slug']}/">
<div class="art"><span class="lbl">Repo rate</span><span class="big"><span class="from">5.50%</span><svg width="40" height="18" viewBox="0 0 48 20" aria-hidden="true"><path d="M2 10h40M34 3l8 7-8 7" fill="none" stroke="#d4b26a" stroke-width="3"/></svg><span class="to">6.00%</span></span><span class="fig-sub">4 December 2026</span></div>
<div class="txt"><span class="cat">{lead['cat']} · New</span><span class="t">{E(lead['title'])}</span><span class="d">{E(lead['dek'])}</span><span class="meta">{lead['read']} min read · Listen free · PDF</span></div>
</a>
</div></section>
{secs}
<section id="empty" class="empty" hidden><h2>Nothing matches that yet</h2><p>Try another word, or look across every category.</p><button type="button" class="btn btn-mint" id="reset">Show all articles</button></section>
{NEWS.format(id='nl-h', btn='mint')}
</div>
</main>
{FOOTER}
<script src="/assets/blog.js" defer></script>
</body>
</html>
'''
    open(os.path.join(ROOT, 'blog', 'index.html'), 'w').write(page)

# ---------------------------------------------------------------- sitemap, rss, og
def build_feeds():
    arts = sorted(ARTICLES, key=lambda x: x['date'], reverse=True)
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">',
          f'  <url><loc>{SITE}/blog/</loc><lastmod>{arts[0]["date"]}</lastmod><changefreq>daily</changefreq></url>']
    for a in arts:
        sm.append(f'  <url><loc>{SITE}/blog/{a["slug"]}/</loc><lastmod>{a["date"]}</lastmod><image:image><image:loc>{SITE}/assets/og/{a["slug"]}.png</image:loc></image:image></url>')
    sm.append('</urlset>')
    open(os.path.join(ROOT, 'blog', 'sitemap.xml'), 'w').write('\n'.join(sm) + '\n')
    from email.utils import format_datetime
    from datetime import datetime, timezone, timedelta
    items = ''.join(f'''
  <item><title>{E(a['title'])}</title><link>{SITE}/blog/{a['slug']}/</link><guid isPermaLink="true">{SITE}/blog/{a['slug']}/</guid><category>{E(a['cat'])}</category><pubDate>{format_datetime(datetime.fromisoformat(a['date'] + 'T09:00:00').replace(tzinfo=timezone(timedelta(hours=5, minutes=30))))}</pubDate><description>{E(a['description'])}</description></item>''' for a in arts)
    open(os.path.join(ROOT, 'blog', 'rss.xml'), 'w').write(f'''<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>FinLit blog</title><link>{SITE}/blog/</link><description>Investing explained in plain language. Never a recommendation.</description><language>en-in</language>{items}
</channel></rss>
''')

def og_image(path, kicker, title):
    W, H = 1200, 630
    im = Image.new('RGB', (W, H), '#0e3324'); d = ImageDraw.Draw(im)
    for y in range(H):
        t = y / H; c = tuple(int(a + (b - a) * t) for a, b in zip((14, 51, 36), (7, 26, 18))); d.line([(0, y), (W, y)], fill=c)
    logo = Image.open(os.path.join(ROOT, 'assets/img/finlit-logo-dark.png')).convert('RGBA'); lh = 64
    logo = logo.resize((round(logo.width * lh / logo.height), lh)); im.paste(logo, (72, 64), logo)
    fk = ImageFont.truetype('/usr/share/fonts/opentype/inter/Inter-SemiBold.otf', 26)
    ft = ImageFont.truetype('/usr/share/fonts/opentype/inter/InterDisplay-SemiBold.otf', 58)
    fu = ImageFont.truetype('/usr/share/fonts/opentype/inter/Inter-Medium.otf', 24)
    kw = d.textlength(kicker, font=fk)
    d.rounded_rectangle([72, 178, 72 + kw + 36, 178 + 46], radius=23, outline='#3a6b52', width=2)
    d.text((90, 186), kicker, font=fk, fill='#7fd8a6')
    words, lines, cur = title.split(), [], ''
    for w in words:
        t = (cur + ' ' + w).strip()
        if d.textlength(t, font=ft) > W - 160: lines.append(cur); cur = w
        else: cur = t
    lines.append(cur)
    y = 258
    for ln in lines[:4]:
        d.text((72, y), ln, font=ft, fill='#fbfaf6'); y += 72
    d.line([(72, H - 84), (W - 72, H - 84)], fill='#1f4a37', width=2)
    d.text((72, H - 66), 'finlitventures.com/blog', font=fu, fill='#b9d9c6')
    d.text((W - 72 - d.textlength('Information only, not advice', font=fu), H - 66), 'Information only, not advice', font=fu, fill='#d4b26a')
    im.save(path, optimize=True)

def build_og():
    d = os.path.join(ROOT, 'assets/og'); os.makedirs(d, exist_ok=True)
    for a in ARTICLES:
        og_image(os.path.join(d, a['slug'] + '.png'), a['cat'], a['title'])
    og_image(os.path.join(d, 'blog.png'), 'FinLit blog', 'Long-form articles on investing, finance and markets')

if __name__ == '__main__':
    for a in ARTICLES: build_article(a)
    build_home(); build_feeds(); build_og()
    print('built', len(ARTICLES), 'articles')
