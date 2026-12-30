# FAQ rows, batch 26 (30 Dec 2026)

The field's wording pass (the coordinator, 29-30 Dec 2026): every row on the field's pages (B42, B49, B50, B51, B58, B67, B71, B72, B77, B80, B82, B85, B87, B90, B91, B92, B93, B98, B99) takes up to 20 wordings the way a beginner types them; four new rows; the coordinator's five questions and C2's five on these pages, each on the row that answers it. Every wording passed the wording check (scripts/asked_as_check.py) against every row. Bulk wordings added: 2846.

## The questions and what was done

- no row: "is fd safe"; "is my fd safe"; "what happens if my bank fails"; "how much fd is insured" (held on B49's deposit insurance rows, which reject every FD-safety and bank-fails wording by 0.04 to 0.17; a new row in those words took eleven older wordings from the insurance, NBFC, small-bank and corporate FD rows, so it was not kept; the insurance row's own heading needs rewording, in its own change)
- no row: "why do companies give bonus shares" (held on B93's bonus and split row, which says what a bonus issue does; "why give bonus shares" passed and went on; a new row on the reason took that row's wordings, so it was not kept)
- no row: "who can invest in an ipo" (held in part on B93's UPI application row, which takes "who can apply for an ipo" and "ipo eligibility"; a new row on eligibility took the IPO money and allotment rows' wordings, so it was not kept; whether minors or NRIs can apply is held nowhere on FinLit)
- BHC-005: "what happens in a demerger to my shares" (no row (C2's fresh 100 reached the merger row); tax cost is held nowhere, said so)
- no row: "is it safe to keep shares in demat"; "what is the tax on fd interest"; "which is better for tax elss or ppf"; "why do banks trade at price to book"; "what is f&o tax treatment" (held; a wording each in these words or close ones went on the row that answers (B93, B82, B91, B77, B82))
- no row: "are index funds good for beginners" (held on B91's index fund row; nine wordings have now failed the check by 0.00 to 0.09, so the row's heading needs its own change)
- no row: "what is a bonus share and is it free money"; "what happens to share price after a split" (held on B93's bonus and split row; "does a bonus issue add value" and "does a split change my investment value" passed and went on, while these and four close wordings fell nearer the dividend and split-reason rows)
- no row: "what is intraday trading"; "what is pe ratio"; "what is a current account deficit" (Glossary terms; their wordings are in docs/finlit-ai/faq-rows/glossary-wordings-ai-content.json, in WRITER's "glossary" shape, to go in once WRITER's change that reads the key is in)

## Routing cases for WRITER

- BHC-005, other wording, "What is a demerger?": answered from the Glossary's Demerger entry ("Demerger: when a company separates one of its businesses into a new listed company…"), FinLit AI's path for a definition; the row's own question reaches it.

## The rows

### BHC-005: What happens to shareholders in a demerger?
Page: B93, /learn/economy/ipo-open-offer-delisting-qip-bonus

In a demerger, a company moves part of its business into a separate company, and its shareholders receive shares of the new company in a ratio set in the scheme while keeping their shares in the original one. The original share's price falls by about the value moved out, so the demerger itself does not change what a holding is worth; the new shares are credited to the demat account and can be traded once the new company is listed. How the cost is divided between the two for tax is held nowhere on FinLit.

Also asked as: What is a demerger? / What happens in a demerger to my shares? / Do I get new shares in a demerger?
