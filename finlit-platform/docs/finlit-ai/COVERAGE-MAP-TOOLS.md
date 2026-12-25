# FinLit AI tools: what the no-key path reaches (23 Dec 2026)

The owner's decision of 22 Dec 2026: Gold and Platinum members are answered by FinLit's own AI, with no outside key. This map shows, for each of the 59 FinLit AI tools (`ask/tools.BY_NAME`) plus the Trading Lab's Order Flow, whether a no-key answer reaches it today. The full data is in [COVERAGE-MAP-TOOLS.json](COVERAGE-MAP-TOOLS.json): per tool, the prompts that need it (head-to-head and question bank, 639 prompts), how it is reached (a card, a ladder rung, or not at all), its coverage family and source tables (`ask/coverage.FAMILIES`), and how fresh its data is kept.

## How the no-key path reaches a tool

- **Cards** (`ask/cards.py`, owned by B3): a fixed answer for a question shape, built from one read.
- **Ladder rungs** (`ask/ladder.py`, owned by OWN-AI): reads made for a question that names its measure. Each is read as the member, said with its source and date, and describes without advising.
- **Not reached:** the answer falls back to Learn's pieces, or to the honest "FinLit does not hold this" reply.

## Reached since this map was first measured

- **B8:** the Trading Lab's Order Flow (TRD-10), read as the member. A member with an invitation gets the stocks; everyone else gets the invitation line.
- **B10:** the member's own Equity portfolio and watchlists, read as the member. A plan without the Equity portfolio gets the plan's line, never counted. The answer is never cached.

## Not yet reached, by the prompts that need them

The order of work after B10 is funds (B11), IPOs (B12), ETFs (B13), company-document quotes (B14), world drivers (B15), prices (B16), then the rest.

| Tool | Prompts | Family |
|---|---|---|
| `get_ipo_calendar` | 9 | IPOs |
| `list_etfs` | 9 | ETFs |
| `read_company_document` | 7 | Exchange filings and their documents |
| `get_my_exposure` | 6 | - |
| `get_fund_details` | 5 | Mutual funds |
| `get_company_brief` | 4 | Company briefs (the About section) |
| `get_price_history` | 4 | Prices and candles |
| `get_world_driver` | 4 | World updates (Global Desk) |
| `get_company_section` | 3 | - |
| `get_stock_quote` | 3 | Prices and candles |
| `search_funds` | 3 | Mutual funds |
| `get_government_schemes` | 2 | Government schemes and policy |
| `get_official_monthly_data` | 2 | - |
| `get_shareholding` | 2 | Shareholding and ownership |
| `get_world_analogs` | 2 | - |
| `get_batch_quotes` | 1 | Prices and candles |
| `get_discovery` | 1 | - |
| `get_insider_trades` | 1 | - |
| `get_market_overview` | 1 | Market indices |
| `get_results_calendar` | 1 | Results and IPO calendars |
| `get_world_brief` | 1 | World updates (Global Desk) |

No prompt in the two sets needs these yet: `get_data_freshness`, `get_etf`, `get_finance_framework`, `get_finlit_prism`, `get_finlit_score`, `get_global_links`, `get_insights_and_blogs`, `get_my_funds`, `get_my_past_chats`, `get_sector_heat`, `get_sector_rotation`, `get_superinvestors`, `get_unlisted_company`, `get_world_story`, `read_finlit_page`, `screen_by_finlit_score`, `screen_stocks`, `search_company_filings`, `search_stocks`.
