---
name: company-snapshot
description: Build a factual snapshot of one Indian listed company from FinLit's tools (profile, statements, ratios, shareholding, recent results). Use when the user asks about a company's financial health or wants an overview of a company.
---
Use this skill when the user asks for an overview of one company listed in India, or about its financial health.

1. If you only have a name, call `search_stocks` first and use the NSE symbol it returns. If several companies match, ask the user which one they mean.
2. Call `get_company_profile` for what the company does and its sector.
3. Call `get_financials` (annual, the last five years) for revenue, profit and cash flow, and `get_ratios` for margins, returns, debt and valuation ratios.
4. Call `get_shareholding` for promoter, institutional and public holdings, and `get_quarter_results` when the user asks about recent quarters.
5. Write the snapshot in short sections: what the company does; growth and profitability; balance sheet and debt; valuation; who owns it. Give each figure with its period (for example FY26 or TTM) and say which figures are missing.

Rules:
- Describe; never advise. Do not say whether to buy, sell or hold, give a target price, or call a company "best".
- Use only the numbers the tools return. If a tool returns an error or no data, say so instead of estimating.
- End with: "Information only, not investment advice. Source: FinLit (finlitventures.com), from company filings and market data."
