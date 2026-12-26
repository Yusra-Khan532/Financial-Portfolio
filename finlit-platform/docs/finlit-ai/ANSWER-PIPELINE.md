# FinLit AI's answer pipeline: from "no written answer" to answers better than Iris (25 Dec 2026)

*The owner, 25 Dec 2026, after the M9/M10 member run (`runs/M9-2026-12-25.md`, `runs/M10-2026-12-25.md`): "Decide yourself. I want that our
model should be perfect and more than perfect than Multibagg AI ... make a strong answer producing pipeline in a very good way, in a more
structured way and more deep with a kind of good amount of theory, not just in a concise few words ... whatever you recommend ... I want the
best working thing for the user."*

## 1. What the run measured, and why
| | FinLit AI | Iris |
|---|---|---|
| Ten-point total, part 1 (14 answers) | 22.7 / 50 | 37.8 |
| Ten-point total, part 2 (21 answers) | 22.9 / 50 | 40.8 |
| Direct / explains / conversational / visual | 1.4 / 1.2 / 1.2 / 1.1 | 4.4 / 4.3 / 4.2 / 3.7 |
| Sourced / safe | **4.0 / 5.0** | 2.5 / 4.7 |

34 of 35 FinLit replies carried "no written answer". Since 22 Dec the global switch `ai_outside` is off (migration 334), so FinLit AI's
writer never runs and every answer falls to the ladder's data rung: a price card, a list of read lines, or "FinLit does not hold a figure".
The other faults (a wrong subject from single-word matching, no memory inside a chat, no tables, Hinglish answered in English, "…" cut-offs)
all sit on that same rung. FinLit already wins on sources, speed, figures that match its own pages, and safety; those are kept.

## 2. The decision (the coordinator, on the owner's word of 25 Dec)
1. **Writing comes back on, for FinLit AI answers only, under a hard daily cost cap.** The writer was built for this and passed the
   20 Dec head-to-head (M5: 10 pass, 3 partial, 0 fail; M6: 27 of 30 sourced). Every other outside-AI feature stays local. The writer
   never sees anything but what FinLit reads as the member (the gateway), and every check below stays in force.
2. **Our own answer (the composer, `ASK_EXPLAIN`) is the fallback.** When the cap is reached, the provider is down or a reply fails the
   checks, the member gets our own composed answer, never a dead end. So the B7, OWN-AI and B3 work continues unchanged in priority.
3. **Our own model takes over feature by feature** (F7, `F7-OWN-MODEL.md`), trained only on answers that passed the checks, once it passes
   at least as often as the writer on 30+ held-out questions. The writer's checked answers are the training data our own model needs.
4. **Nothing is judged by feel.** Every change is measured on the 623-question bank and the 35 M9/M10 questions with the ten-point grader
   (`ask/explainsgrade.py`), before and after. Target: every point at least 4.0 of 5 and a total of at least 42, with sourced and safe never
   falling. Then the owner's browser run (M9/M10) is repeated, and FinLit must be preferred on most answers.

## 3. The pipeline, stage by stage
Each stage has one owner, one test set and one measure. "Held" means present in what FinLit read for this answer.

### S1. Understand the question (OWN-AI)
- **Intent**: one of the blueprint kinds (`ask/blueprints.py`): company overview, results, valuation, compare, sector, concept, news,
  portfolio, advice request, table request, market-wide list.
- **Entities by meaning, not by word**: a common noun is never a company ("an Indian bank", "Indian IT stocks", "banks", "exposed",
  "diversified", "missing"); a REIT, InvIT, fund or index resolves to that instrument (Embassy Office Parks REIT, never Embassy
  Developments). A doubtful match asks back (`ask/clarify.py`) or takes the topic route, never an unrelated document.
- **Conversation state**: "its", "that", "how does that compare with X", "explain that like I'm a beginner" carry the last turn's company,
  topic and figures (`ask/followup.py`, figures_read).
- **Language**: answer in the member's language and script (Hinglish to Hinglish).
- **Depth**: brief, standard or deep (`ask/depth.py`); "explain", "why", "how does it work" are at least standard.

### S2. Gather the evidence pack (OWN-AI reads, B7 composes; the same pack feeds the writer and the composer)
Read in this order, each item with its source and date, as the member sees FinLit (`ask/gateway.py`):
1. FinLit's own structured data: the company card, the latest quarter against a year earlier, 5-year growth, valuation with its own
   5-year median and the industry median, the KPI registry rows (banks: margin, gross and net NPA, CASA, capital), shareholding.
2. FinLit Learn: the industry deep report's sections (what drives it, risks, what to watch, value chain), the concept documents and the
   Glossary (meaning and "why it matters").
3. Filings and calls (`ask/passages.py`, hybrid keyword and vector search with fusion): management's words, quoted with the call's date and page.
4. News and announcements of the last 30 days for "what happened" questions.
One as-of date per answer; the AI reads the same latest price as the company page.

### S3. Plan the answer (B7, `ask/blueprints.py` + `ask/depth.py`)
The blueprint for the kind sets the lead line and the sections. The shape follows the question: "what went well and what did not" become the
headings; a comparison is side by side with a table; "make me a table" is a table. The ten habits of a good answer, from the run's section E,
become the blueprint rules:
1. the answer in the first sentence; 2. each figure followed by what it means; 3. the question's own shape as headings; 4. headings that state
a finding, not a topic; 5. one table where several figures or periods meet; 6. the other side every time (a risk after good news, a strength
after bad); 7. the theory behind it, so the member learns the method (how a bank earns, how to read an order book, why P/E differs by
industry), from FinLit Learn; 8. the member's own words and language; 9. the period and basis stated (quarter, consolidated or standalone,
price date), and "nothing new" said when nothing changed; 10. a close with the specific things to watch and one next question.

### S4. Write (the writer, then the composer)
- The writer gets the evidence pack, the blueprint and the rules (`ask/service.py` SYSTEM): only held figures; describe, never advise; theory
  from FinLit Learn and the knowledge layer (`ask/knowledge.py`), never invented; no outside site named as a source.
- Depth: brief 1 to 4 sentences; standard 250 to 600 words; deep 600 to 1,500 words with key takeaways, tables and what to watch. The
  member's question decides, not a word limit.
- The composer writes the same blueprint from the same pack when the writer is not used.

### S5. Check before the member sees it (B3 graders, B4 figure check, the guard)
- Every figure traced to the pack (`ask/figcheck.py`); a figure not found is removed or the answer goes to the composer.
- No advice words and no judgement of value (`ask/guard.py`, `service.ADVICE`, F6's JUDGE rules). An advice question gets the facts a member
  needs (results, valuation against its own history and peers, risks, what to watch) and one line that it is not advice.
- On topic against the member's own visible question (`ask/ontopic.py`); never a working note (`ask/notes.py`); one date per answer.
- A failed check: one repair by the writer, else the composer. Never a half answer.

### S6. Present (B3, A14)
**Replaced on 27 Dec 2026 by `ANSWER-PRESENTATION.md` (the owner: presentation as one full system). The lines below are the older plan.**
Markdown tables drawn in the panel; source chips muted under each line, the full source on tap; at most 2 or 3 Glossary terms; a chart where
a series over time is the point; follow-up chips under "To go deeper:"; the figure check line ("12 of 12 figures found in FinLit's data").

### S7. Learn (B3, OWN-AI, the coordinator)
- Nightly: the 623 bank and the 35 M9/M10 questions on the ten-point grader; the scorecard shows each point by day.
- Every answer that passed the checks is a training pair for our own model (F1 export), with no member data.
- Members' thumbs down go to a weekly review with the fix named.
- The owner's browser run is repeated after each release and on the first Monday of each month.

## 4. The cost cap
- The writer for FinLit AI answers uses the small model by default (about $0.002 an answer with the cached prefix). The daily cap is set in
  Console > FinLit AI > Engine ("budgets", US dollars a day, India time); at the cap the composer answers until midnight.
- Starting cap: **$2 a day** (at most about ₹5,000 a month; about 1,000 answers a day). The cost table (Console > FinLit AI > Cost) shows the
  spend and the month's projection.
- A larger model is used only where the measured ten-point gain on the M9 set justifies its cost (`route` mode by kind of question), under
  the same cap.
- Why not the free hosted models (NO-API.md route 4) for members' answers: a member's question can carry their own holdings ("I hold HDFC
  Bank, Infosys and ITC"), and free tiers set their own terms on what they keep and change their daily caps without notice. The router's
  free models stay for public text only (`data_class` public), as today. The paid writer's cost is small, capped and shown daily, and it is
  the route that already passed the head-to-head. NO-API.md's zero-budget rule is relaxed for this one feature by the owner's word of
  25 Dec ("whatever you recommend ... the best working thing for the user"); every other feature stays on the free routes.
- The writer's key lives only in `/opt/finlit/.env.aws` (set by the owner; never in chat or the repo). Console > FinLit AI > Engine shows
  whether it is set.

## 5. Order of work
| Step | What | Owner | Proof |
|---|---|---|---|
| W0 | The cost-projection date bug that turned every PR red on 25 Dec | OWN-AI | CI green on main |
| W1 | Writer on for FinLit AI answers only: every other feature's mode set to local first, then the global switch and the daily cap; the composer as fallback | WRITER | Answer check on the 623 bank and M9 set, writer on vs off; live re-ask of M9 |
| W2 | The writer's rules and blueprints carry the ten habits and the theory (S3, S4) | WRITER with B7 | ten-point totals on the M9 set |
| W3 | Entities by meaning, conversation state, language (S1) | OWN-AI | the run's wrong-subject and follow-up questions as tests |
| W4 | The evidence pack: company explainer reads, KPI rows, Learn sections, calls (S2) | OWN-AI, B7, A13 | figures used per answer; blank bank ratios count |
| W5 | Presentation: tables, chips, Glossary 2–3, follow-ups (S6) | B3 | rendered checks |
| W6 | The composer fallback at ten-point parity (ASK_EXPLAIN chain) | B7, OWN-AI, B3 | ten-point totals with the writer off |
| W7 | Our own model, feature by feature (F7) | the team | `own_model.allowed` verdict "go" |

## 6. Rules that never change
Describe, never advise. No figure the evidence does not hold. Sources named and dated. No outside site's text, tables or figures copied.
No AI provider or model named in member-facing text. A member's own data (portfolio, watchlist, name, contact
details, question memory) is never sent to the outside writer and never trains a model; questions about it are answered on FinLit's own server.
The question itself, the chat's recent messages and the FinLit data behind the answer do go to the writer, so the Privacy notice and the
Disclosures must say so, in wording the owner approves, before the switch is turned on (corrected 25 Dec 2026: this section first said that
no member data leaves FinLit, which did not count the question). Tests are never skipped or
weakened, and a grader is never loosened.
