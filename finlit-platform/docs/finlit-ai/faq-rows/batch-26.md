# FAQ rows, batch 26 (30 Dec 2026)

The field's wording pass (the coordinator, 29-30 Dec 2026): every row on the field's pages (B42, B49, B50, B51, B58, B67, B71, B72, B77, B80, B82, B85, B87, B90, B91, B92, B93, B98, B99) takes up to 20 wordings the way a beginner types them; one new row; the coordinator's 40 questions as shapes; bare definitions ("what is cpi") left to the Glossary; the coordinator's five questions and C2's five on these pages, each on the row that answers it. Every wording passed the wording check (scripts/asked_as_check.py) against every row. Bulk wordings added: 2404.

## The questions and what was done

- no row: "is fd safe"; "is my fd safe"; "what happens if my bank fails"; "how much fd is insured" (held on B49's deposit insurance rows, which reject every FD-safety and bank-fails wording by 0.04 to 0.17; a new row in those words took eleven older wordings from the insurance, NBFC, small-bank and corporate FD rows, so it was not kept; the insurance row's own heading needs rewording, in its own change)
- no row: "why do companies give bonus shares" (held on B93's bonus and split row, which says what a bonus issue does; "why give bonus shares" passed and went on; a new row on the reason took that row's wordings, so it was not kept)
- no row: "who can invest in an ipo" (held in part on B93's UPI application row, which takes "who can apply for an ipo" and "ipo eligibility"; a new row on eligibility took the IPO money and allotment rows' wordings, so it was not kept; whether minors or NRIs can apply is held nowhere on FinLit)
- BHC-005: "what happens in a demerger to my shares" (no row (C2's fresh 100 reached the merger row); tax cost is held nowhere, said so)
- no row: "is it safe to keep shares in demat"; "what is the tax on fd interest"; "which is better for tax elss or ppf"; "why do banks trade at price to book"; "what is f&o tax treatment" (held; a wording each in these words or close ones went on the row that answers (B93, B82, B91, B77, B82))
- no row: "are index funds good for beginners" (held on B91's index fund row; nine wordings have now failed the check by 0.00 to 0.09, so the row's heading needs its own change)
- no row: "what is a bonus share and is it free money"; "what happens to share price after a split" (held on B93's bonus and split row; "does a bonus issue add value" and "does a split change my investment value" passed and went on, while these and four close wordings fell nearer the dividend and split-reason rows)
- no row: "what is intraday trading"; "what is pe ratio"; "what is a current account deficit" (Glossary terms: 75 terms take their wordings in asked_as.json's "glossary" key, read by WRITER's #2933; the full drafted set is docs/finlit-ai/faq-rows/glossary-wordings-ai-content.json, and a wording nearer a row than its term is left out)
- no row: "is it better to invest all at once or little by little" (B91 SIP or lump sum: the coordinator's 40; seven wordings tried, each nearer the small-amount or one-fund row: the row's first sentence names neither way of putting money in, and answergeneral.py reads that sentence, so it changes in its own step)
- no row: "is interest from a savings account taxed" (B82 dividends, interest and F&O: the coordinator's 40; four wordings tried, each nearer B92's deposit comparison; the row's first sentence is pinned by batch 9 and does not name a savings account)
- no row: "how do i find out what my portfolio really earned" (B88 XIRR: the coordinator's 40; the row is a formula, and seven everyday wordings fell nearer other rows; two went on B88's XIRR-against-simple-return row)
- no row: "which sector depends most on the monsoon" (B64 monsoon (C2's page): C2's page, left to C2)
- no row: "do i have to pay tax if i just switch from one fund to another"; "what happens to my mutual fund if i die"; "can i sell a share the same day i buy it"; "what is stt and who pays it"; "are gold bonds still being sold by the government"; "how many mutual funds should one person have" (the coordinator's 40, rows or wider rows: each needs a row and, for tax, nominee, settlement and new issues, a held official text; the next batch)
- no row: "why do some banks fail" (B49 SVB row: "Why do banks fail?" taken off the row on Silicon Valley Bank (C2, 30 Dec 2026), for the general row in C2's batch 27)

## Routing cases for WRITER

- BHC-005, other wording, "What is a demerger?": answered from the Glossary's Demerger entry ("Demerger: when a company separates one of its businesses into a new listed company…"), FinLit AI's path for a definition; the row's own question reaches it.

## The rows

### BHC-005: What happens to shareholders in a demerger?
Page: B93, /learn/economy/ipo-open-offer-delisting-qip-bonus

In a demerger, a company moves part of its business into a separate company, and its shareholders receive shares of the new company in a ratio set in the scheme while keeping their shares in the original one. The original share's price falls by about the value moved out, so the demerger itself does not change what a holding is worth; the new shares are credited to the demat account and can be traded once the new company is listed. How the cost is divided between the two for tax is held nowhere on FinLit.

Also asked as: What is a demerger? / What happens in a demerger to my shares? / Do I get new shares in a demerger?
