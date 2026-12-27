# #2778 pictures (made-up report in the frontend's demo mode, VITE_DEMO=1; not for merging)

Reliance's demo report with a made-up one-off P/E ("most": the gain and line of Vodafone Idea's shape) and ROCE ("some", a charge).
- `<device>-<theme>-head.png`: the key figures at the head of the page: "Mostly one-off items ↓" on the P/E tile only (a "some" ROCE gets no mark there).
- `<device>-<theme>-ratios.png`: the ratio meters: the mark under each figure that has a line, leading to it.
- `<device>-<theme>-lines.png`: the lines under the meters (on a phone, after the meter grid's three rows).
- `bank/`: a lender's shape: no ROCE shown, a "some" P/E (a gain of ₹3,803 crore, Kotak's FY25 size): the meter mark and the line, no mark at the head.
Phone: iPhone 13 emulation; laptop: 1366 × 900. Light and dark (bank: light).

## v2 (head 591af0e7)
`v2/`: the same made-up report ("most" P/E, "some" ROCE) after the coordinator's second round: "Not rated" meter, the new sentence, scales level in a row, `-peers.png` (the P/E marked, "Not ranked"; the demo has no peers' figures, so they read "Loading the figures"), `-valuation.png` ("Versus its history: Not compared").
