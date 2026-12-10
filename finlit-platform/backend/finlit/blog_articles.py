"""The blog's articles (task #594), for the server's page head, JSON-LD and sitemap (finlit/seo.py).

Written by content/blog/port_to_site.py from the handoff's build.py; do not edit by hand. tests/test_blog_articles.py checks it matches
frontend/src/content/blog594/articles.json, the copy the page itself shows."""
from typing import Any, Dict, List

ARTICLES: List[Dict[str, Any]] = [{'slug': 'rbi-repo-rate-hike-december-2026',
  'cat': 'Hot Topics',
  'type': 'article',
  'title': 'The RBI raised the repo rate to 6%. Here is what it means for your money',
  'seoTitle': 'RBI Repo Rate Hike to 6% (Dec 2026): What It Means for You',
  'description': 'The RBI raised the repo rate by 50 bps to 6% on 4 December 2026. What changed, how it affects EMIs, deposits, debt funds and '
                 'shares, in plain words.',
  'keywords': 'repo rate hike December 2026, RBI repo rate 6%, RBI MPC December 2026, home loan EMI repo rate, debt funds rate hike',
  'date': '2026-12-07',
  'dek': 'The second rate rise in two months. What changed on 4 December, who feels it first, and how to test the companies you follow against it.',
  'faq': [{'q': 'What is the repo rate now?', 'a': 'The repo rate is 6%. The RBI raised it by 50 basis points, from 5.5%, on 4 December 2026.'},
          {'q': 'Will my home loan EMI go up after the repo rate hike?',
           'a': 'If your loan has a floating rate linked to the repo rate or another benchmark, your lender may raise your EMI or extend your loan '
                'tenure at the next reset. Your loan agreement says how often the rate resets.'},
          {'q': 'How does a repo rate hike affect debt mutual funds?',
           'a': 'When rates rise, existing bonds lose some value, so debt funds can fall in the short run. Funds with a longer duration usually fall '
                'more than funds holding short-term bonds.'},
          {'q': 'Does a rate hike mean I should stop my SIP?',
           'a': 'This article cannot answer that for you. It depends on your goals, how long you plan to stay invested and your other savings. '
                'FinLit Ventures gives information only; for advice, speak to a SEBI-registered investment adviser.'}],
  'summary': ['On 4 December the RBI raised the repo rate by 0.5 percentage point, to 6%.',
              'It is the second rise in a row, after October’s move to 5.5%.',
              'EMIs on floating-rate loans may go up, and banks may review deposit rates.',
              'Stress Lab on FinLit lets you raise interest rates on a company and watch its earnings react.'],
  'sections': [{'id': 'what',
                'heading': 'What happened on 4 December',
                'paragraphs': ['The Reserve Bank of India’s Monetary Policy Committee met from 2 to 4 December and voted to raise the repo rate by '
                               '50 basis points , to 6%. Five members voted for the 50 bps rise; one preferred 25 bps. [[rbi]]',
                               'It is the second rise in a row. In October the RBI lifted the rate by 25 bps to 5.5%, its first increase since '
                               'February 2023, so the rate is now 75 bps higher in this cycle. [[swarajya]] In October it also moved its stance to '
                               'calibrated tightening , and kept it this time. [[policyedge]]',
                               'The reason the RBI gave was inflation: price rises had become broad-based, even as the growth outlook improved. '
                               '[[moneylife]] At the same meeting it raised its growth forecast for 2026-27 to 7.5%, from 7.1%. [[goodreturns]]']},
               {'id': 'who',
                'heading': 'Who feels it first',
                'paragraphs': ['People with floating-rate home and personal loans may see their EMIs revised, and banks may also review the rates '
                               'they pay on deposits. [[outlook]] Most new floating-rate retail loans in India are linked to an external benchmark , '
                               'often the repo rate itself, so changes reach borrowers at the loan’s next reset.',
                               'Higher policy rates can lead banks to offer more on fixed deposits, but that is each bank’s call, and it is not '
                               'automatic. Check your bank’s current rates before you renew a deposit.',
                               'When rates rise, bonds already issued lose some value, because new bonds pay more. Funds that hold longer bonds, '
                               'with a higher duration , usually move the most. Funds that hold very short bonds move far less.',
                               'Firms that borrow heavily pay more interest, which can eat into profit. A company’s interest cover shows how easily '
                               'its profit pays its interest bill. That is why the same rate rise can matter a lot to one company and hardly at all '
                               'to another.']},
               {'id': 'sip',
                'heading': 'Where SIP investors stood before the hike',
                'paragraphs': ['SIP money kept coming in through October, the last month with full data before the hike. Investors put ₹32,160 crore '
                               'into SIPs, 8.9% more than a year earlier and the third month in a row above ₹32,000 crore. [[ventura]]',
                               'More SIPs ended than began, which puts the stoppage ratio at about 117%. That figure includes SIPs that simply '
                               'reached their end date, so it is not the same as investors pulling money out. [[ventura]] We look at it in detail in '
                               'More SIPs ended than started in October .']},
               {'id': 'test',
                'heading': 'Test it yourself',
                'paragraphs': ['You do not have to guess how a rate rise reaches a company’s profit. On FinLit you can try it.',
                               'Prism’s Quality part also looks at borrowing and interest cover, so it shows at a glance which companies lean most '
                               'on debt.']},
               {'id': 'ask', 'heading': 'Three questions to ask yourself', 'paragraphs': []}],
  'sources': [{'publisher': 'Reserve Bank of India',
               'title': 'Monetary Policy Statement 2026-27: Resolution of the MPC, 2 to 4 December 2026',
               'url': 'https://rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx?prid=64116',
               'date': '4 Dec 2026'},
              {'publisher': 'Swarajya',
               'title': 'RBI hikes key lending rate by 50 basis points to 6 per cent',
               'url': 'https://swarajyamag.com/economy/rbi-hikes-key-lending-rate-by-50-basis-points-to-6-per-cent-after-inflation-breaches-upper-tolerance-limit',
               'date': 'Dec 2026'},
              {'publisher': 'Outlook Money',
               'title': 'RBI MPC 2026: repo rate hiked by 50 basis points to 6 per cent',
               'url': 'https://www.outlookmoney.com/banking/rbi-mpc-2026-repo-rate-hiked-by-50-basis-points-to-6-per-cent',
               'date': 'Dec 2026'},
              {'publisher': 'The Policy Edge',
               'title': 'RBI raises repo rate to 6% as inflation broadens despite strong growth',
               'url': 'https://www.policyedge.in/p/rbi-raises-repo-rate-to-6-as-inflation-broadens-despite-strong-growth',
               'date': '4 Dec 2026'},
              {'publisher': 'Moneylife',
               'title': 'RBI raises repo rate by 50bps to 6%, retains calibrated tightening stance',
               'url': 'https://www.moneylife.in/article/rbi-raises-repo-rate-by-50bps-to-6-percentage-retains-calibrated-tightening-stance/82355.html',
               'date': '4 Dec 2026'},
              {'publisher': 'Goodreturns',
               'title': 'RBI December policy 2026: rate increased to 6%, GDP growth forecast upgraded to 7.5%',
               'url': 'https://www.goodreturns.in/news/rbi-december-policy-2026-rate-increased-to-gdp-growth-forecast-upgraded-to-7-5-amid-inflation-concer-1551405.html',
               'date': '4 Dec 2026'},
              {'publisher': 'Ventura Securities',
               'title': 'SIP inflows hold above ₹32,000 crore despite market jitters (AMFI data of 11 Nov 2026)',
               'url': 'https://www.venturasecurities.com/?p=68488',
               'date': '26 Nov 2026'}]},
 {'slug': 'what-is-repo-rate',
  'cat': 'Explainers',
  'type': 'article',
  'title': 'What is the repo rate? A plain guide for Indian investors',
  'seoTitle': 'What Is the Repo Rate? Meaning and Impact on EMIs, FDs, Funds',
  'description': 'What the RBI repo rate is, who sets it, where it stands today (6%) and how it reaches your home loan EMI, fixed deposits, debt '
                 'funds and shares. A plain-English guide.',
  'keywords': 'what is repo rate, repo rate meaning, repo rate India, repo rate and EMI, repo rate vs reverse repo, current repo rate',
  'date': '2026-12-06',
  'dek': 'One number set by the RBI ends up in your EMI, your fixed deposit and your fund returns. Here is how, from the start.',
  'faq': [{'q': 'What is the current repo rate in India?',
           'a': 'The repo rate is 6%, after the RBI’s Monetary Policy Committee raised it by 50 basis points on 4 December 2026.'},
          {'q': 'Who decides the repo rate?',
           'a': 'The RBI’s six-member Monetary Policy Committee, chaired by the Governor. Three members are from the RBI and three are appointed by '
                'the government.'},
          {'q': 'What is the difference between the repo rate and the reverse repo rate?',
           'a': 'The repo rate is what banks pay to borrow from the RBI. The reverse repo rate is what banks earn by lending spare money to the RBI. '
                'Today the standing deposit facility rate does that job as the floor for short-term rates.'},
          {'q': 'Does a higher repo rate mean higher FD rates?',
           'a': 'Often, but not automatically. Each bank decides its own deposit rates, and changes can take time to show up.'}],
  'summary': ['The repo rate is what the RBI charges banks to borrow money for short periods.',
              'It is set by the six-member Monetary Policy Committee and stands at 6% after a rise on 4 December 2026.',
              'Floating-rate loans, deposit rates, bond prices and company profits all respond to it, at different speeds.',
              'A higher repo rate usually means dearer loans and, over time, better deposit rates.'],
  'sections': [{'id': 'meaning',
                'heading': 'The repo rate in one line',
                'paragraphs': ['The repo rate is the interest rate at which the Reserve Bank of India lends money to banks for short periods, '
                               'usually overnight. Banks borrow when they are short of cash, and they pledge government bonds as security.',
                               'The name comes from “repurchase agreement”: the bank sells bonds to the RBI and agrees to buy them back the next day '
                               'at a slightly higher price. The gap between the two prices is the interest.']},
               {'id': 'who',
                'heading': 'Who sets it, and how often',
                'paragraphs': ['The repo rate is set by the monetary policy committee . It has six members: three from the RBI, including the '
                               'Governor, who chairs it, and three outside members appointed by the government. Each member votes, and the majority '
                               'decides; if the vote is tied, the Governor has a second, deciding vote.',
                               'The law requires the committee to meet at least four times a year; in practice it usually meets every two months. '
                               'After each meeting it publishes its decision and its reasons, and the minutes follow about two weeks later.',
                               'At its December 2026 meeting the committee raised the rate by 50 basis points to 6%, by five votes to one. [[rbi]] '
                               'It had raised it to 5.5% in October. [[swarajya]] Read what that means for you in The RBI raised the repo rate to 6% '
                               '.']},
               {'id': 'reach',
                'heading': 'How the repo rate reaches your money',
                'paragraphs': ['When the repo rate falls, the same arrows point the other way. Lenders may revise EMIs and banks may review deposit '
                               'rates after a change. [[outlook]]',
                               'Most new floating-rate home and personal loans are linked to an external benchmark , often the repo rate itself. So '
                               'a change in the repo rate passes through to your loan at its next reset date, which your loan agreement sets out.',
                               'A fund’s duration tells you how much its price tends to move when rates change. A fund with a duration of five years '
                               'moves far more than one with a duration of six months.']},
               {'id': 'vs',
                'heading': 'Repo rate, reverse repo and the standing deposit facility',
                'paragraphs': ['The repo rate is what banks pay to borrow from the RBI. The opposite flow, banks parking spare money with the RBI, '
                               'earns a lower rate. That job used to be done by the fixed reverse repo rate; since 2022 the standing deposit '
                               'facility sets the floor instead. Together they keep short-term market rates in a narrow band around the repo '
                               'rate.']}],
  'sources': [{'publisher': 'Reserve Bank of India',
               'title': 'Monetary Policy Statement 2026-27: Resolution of the MPC, 2 to 4 December 2026',
               'url': 'https://rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx?prid=64116',
               'date': '4 Dec 2026'},
              {'publisher': 'Swarajya',
               'title': 'RBI hikes key lending rate by 50 basis points to 6 per cent',
               'url': 'https://swarajyamag.com/economy/rbi-hikes-key-lending-rate-by-50-basis-points-to-6-per-cent-after-inflation-breaches-upper-tolerance-limit',
               'date': 'Dec 2026'},
              {'publisher': 'Outlook Money',
               'title': 'RBI MPC 2026: repo rate hiked by 50 basis points to 6 per cent',
               'url': 'https://www.outlookmoney.com/banking/rbi-mpc-2026-repo-rate-hiked-by-50-basis-points-to-6-per-cent',
               'date': 'Dec 2026'}]},
 {'slug': 'sip-stoppage-ratio-october-2026',
  'cat': 'Hot Topics',
  'type': 'report',
  'title': 'More SIPs ended than started in October. What the stoppage ratio really says',
  'seoTitle': 'SIP Stoppage Ratio Hits 117% (Oct 2026): What It Really Means',
  'description': '59.12 lakh SIPs stopped or ended in October 2026 against 50.68 lakh new ones. What the SIP stoppage ratio measures, and why '
                 'inflows still held at ₹32,160 crore.',
  'keywords': 'SIP stoppage ratio October 2026, AMFI SIP data October 2026, SIP inflows 32160 crore, SIP discontinued, mutual fund inflows October '
              '2026',
  'date': '2026-12-05',
  'dek': 'The headline sounds alarming. The full AMFI data tells a calmer, more useful story about how Indians are investing.',
  'faq': [{'q': 'What is the SIP stoppage ratio?',
           'a': 'It is the number of SIPs that stopped or completed in a month, divided by the number of new SIPs registered in the same month. In '
                'October 2026 it was about 117%.'},
          {'q': 'Does a stoppage ratio above 100% mean investors are pulling out?',
           'a': 'Not necessarily. The count includes SIPs that completed their term. In October 2026, SIP contributions were still ₹32,160 crore, up '
                '8.9% on a year earlier.'},
          {'q': 'What happens to my money when a SIP completes?',
           'a': 'The monthly instalments stop. The units you have already bought stay invested in the fund until you sell them.'},
          {'q': 'Should I stop my SIP when markets fall?',
           'a': 'That depends on your goals, time frame and finances, and this article cannot decide it for you. FinLit Ventures gives information '
                'only; a SEBI-registered investment adviser can give personal advice.'}],
  'summary': ['In October, 59.12 lakh SIPs stopped or completed while 50.68 lakh began: a stoppage ratio of about 117%.',
              'SIP money still came to ₹32,160 crore, up 8.9% on a year earlier.',
              'The ratio counts SIPs that simply reached their end date, so it is not a measure of panic selling.',
              'Equity funds took in ₹32,994 crore, about 14% less than in September, but still a 68th month of net inflows.'],
  'sections': [{'id': 'numbers',
                'heading': 'The October numbers',
                'paragraphs': ['The Association of Mutual Funds in India (AMFI) released its October data on 11 November. The SIP figures, side by '
                               'side: [[ventura]]',
                               'October was the third month in a row above ₹32,000 crore. The industry’s total assets under management rose 0.9% on '
                               'the month to ₹83.39 lakh crore. [[ventura]]']},
               {'id': 'ratio',
                'heading': 'What the stoppage ratio measures',
                'paragraphs': ['The stoppage ratio divides the SIPs that ended in a month by the new ones that started. In October that came to '
                               'about 117%: for every 100 new SIPs, roughly 117 ended. [[ventura]]',
                               'The catch is in the word “ended”. AMFI counts both SIPs that investors stopped and SIPs that completed their chosen '
                               'term, for example a three-year plan that started in late 2023. A completed SIP is often a success, not a retreat: '
                               'the investor kept going until the end. That is why the ratio on its own does not tell you that money is leaving '
                               'funds. [[ventura]]',
                               'When a SIP ends, the instalments stop, but the units already bought stay invested until the investor sells them.']},
               {'id': 'flows',
                'heading': 'Money kept coming in',
                'paragraphs': ['Equity mutual funds took net inflows of ₹32,994 crore in October, close to 14% less than September’s ₹38,306.55 '
                               'crore, but the 68th month in a row in which more money came in than went out. [[ventura]] [[kotak_eq]]',
                               'Put together, Indian households kept buying through SIPs while foreign investors sold. [[ventura]]']},
               {'id': 'yours',
                'heading': 'What to look at in your own SIPs',
                'paragraphs': ['Industry numbers describe millions of investors. Your own plan is the one that matters to you. Three things worth '
                               'checking:']}],
  'sources': [{'publisher': 'Ventura Securities',
               'title': 'SIP inflows hold above ₹32,000 crore despite market jitters (AMFI data of 11 Nov 2026)',
               'url': 'https://www.venturasecurities.com/?p=68488',
               'date': '26 Nov 2026'},
              {'publisher': 'Kotak Neo',
               'title': 'Equity mutual fund inflows fall 14% in October 2026; SIP contributions decline: AMFI',
               'url': 'https://www.kotakneo.com/news/mutual-funds/equity-mutual-fund-inflows-fall-14-percent-october-2026-sip-contributions/',
               'date': '11 Nov 2026'}]},
 {'slug': 'gold-silver-etf-inflows-2026',
  'cat': 'Industry Insights',
  'type': 'report',
  'title': 'Gold ETFs took in more in ten months of 2026 than in all of 2025. Then October cooled',
  'seoTitle': 'Gold ETF Inflows 2026: ₹49,399 Crore in 10 Months, Then a Dip',
  'description': 'Gold ETFs drew ₹49,399 crore from January to October 2026, more than all of 2025. Why October slowed, why silver ETFs jumped 57%, '
                 'and what to check first.',
  'keywords': 'gold ETF inflows 2026, gold ETF October 2026, silver ETF inflows, gold fund of funds SEBI restriction, AMFI gold ETF data',
  'date': '2026-12-02',
  'dek': 'Indian investors kept buying gold through funds all year. October brought a slowdown, a pause on some gold funds of funds, and a rush into '
         'silver.',
  'faq': [{'q': 'How much money went into gold ETFs in 2026?',
           'a': 'About ₹49,399 crore from January to October 2026, according to AMFI data compiled by Morningstar. That is more than the ₹42,961 '
                'crore of the whole of 2025.'},
          {'q': 'Why did gold ETF inflows fall in October 2026?',
           'a': 'Inflows fell 22% to ₹3,474.03 crore. Gold prices fell nearly 10% over September and October, and several fund houses paused fresh '
                'money into gold funds of funds after talks with SEBI. AMFI data does not split the effect of each.'},
          {'q': 'What is the difference between a gold ETF and a gold fund of funds?',
           'a': 'A gold ETF trades on the stock exchange and needs a demat account. A gold fund of funds is a mutual fund that buys gold ETF units '
                'for you, so it needs no demat account but adds a second layer of cost.'},
          {'q': 'Can I still sell my gold fund of funds units?',
           'a': 'Yes. The October 2026 pause stopped fresh investments only. Redemptions were not restricted, and gold ETFs kept trading on the '
                'exchange.'}],
  'summary': ['Gold ETFs took in ₹49,399 crore from January to October 2026, more than the ₹42,961 crore of all of 2025.',
              'October inflows fell 22% to ₹3,474 crore, while silver ETFs drew 57% more, at ₹3,092 crore.',
              'Several fund houses paused fresh money into gold funds of funds in mid-October after talks with SEBI.',
              'Before you buy any gold or silver ETF, check its expense ratio, tracking error and trading volume.'],
  'sections': [{'id': 'year',
                'heading': 'A record pace for gold funds',
                'paragraphs': ['Gold ETFs received net inflows of about ₹49,399 crore between January and October 2026, based on AMFI data compiled '
                               'by Morningstar. That is already more than the ₹42,961 crore that came in during the whole of 2025. [[fivepaisa]]',
                               'The World Gold Council counts the same trend in metal: Indian gold ETFs added 2.2 tonnes in October, taking their '
                               'holdings to 126 tonnes, and 64,163 new folios took the total to 1.274 crore. October was the fifth month in a row of '
                               'net buying, by its count. [[bt_wgc]]']},
               {'id': 'october',
                'heading': 'What changed in October',
                'paragraphs': ['September’s gold figure had been a seven-month high. Together, gold and silver ETFs still drew ₹6,566.25 crore in '
                               'October. [[kotak_gold]]',
                               'Around 15 and 16 October, several fund houses, including HDFC, Kotak Mahindra and UTI, stopped taking fresh money '
                               'into their gold funds of funds after discussions with SEBI. Investors could still redeem, and the ETFs themselves '
                               'kept trading on the exchange. Reuters reported that the concern was the effect of gold imports on India’s trade '
                               'deficit and the rupee. [[kotak_gold]]',
                               'Gold prices also fell nearly 10% over the two months to 31 October. AMFI’s data does not show how much of October’s '
                               'slowdown came from the pause and how much from prices. [[kotak_gold]]',
                               'Early November suggested buying had not stopped: the World Gold Council estimated ₹2,450 crore of inflows from 1 to '
                               '11 November. [[bt_wgc]]']},
               {'id': 'compare',
                'heading': 'Gold ETF, gold fund of funds, or the real thing?',
                'paragraphs': ['The three ways most people own gold work differently:',
                               'Silver ETFs work the same way as gold ETFs. Silver prices have tended to swing more than gold’s, which is worth '
                               'knowing before a 57% jump in buying tempts you in.']},
               {'id': 'check', 'heading': 'Four things to check before you buy any gold or silver ETF', 'paragraphs': []}],
  'sources': [{'publisher': '5paisa',
               'title': 'Gold ETF inflows cross ₹49,000 crore in first 10 months of 2026 (AMFI data via Morningstar)',
               'url': 'https://www.5paisa.com/blog/gold-etf-inflows-cross-rs-49000-crore-first-10-months-2026',
               'date': '12 Nov 2026'},
              {'publisher': 'Kotak Neo',
               'title': 'Gold ETF inflows fall 22% in October 2026; silver ETF investments rise 57%: AMFI',
               'url': 'https://www.kotakneo.com/news/mutual-funds/gold-silver-etf-inflows-october-2026/',
               'date': '11 Nov 2026'},
              {'publisher': 'Business Today',
               'title': 'Gold ETFs attract ₹3,500 crore despite price correction (World Gold Council data)',
               'url': 'https://www.businesstoday.in/personal-finance/story/gold-etfs-attract-rs3500-crore-despite-price-correction-should-you-increase-your-allocation-568819-2026-11-20',
               'date': '20 Nov 2026'}]}]
BLOG_UPDATED = "2026-12-07"
