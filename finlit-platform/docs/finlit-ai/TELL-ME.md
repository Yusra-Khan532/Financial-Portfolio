# "Since you last read" and "tell me when" (FinLit AI plan C4, task #845)

PLAN.md C4: "'Since you last read' on every document, and 'tell me when' for a topic, company or document."

## Since you last read

**What is kept:** each time a signed-in member opens a Learn doc (either view), the version of every section they were shown is kept (`doc_read`).

**What the next visit shows:** a line under the title (`learn/TellMe.tsx`, `SinceLine`) that names, each as a link that jumps to the section:
- the sections rewritten since (a higher version);
- the sections added since;
- how many "What changed" lines were published since.

**When it shows nothing:** on a first read, when nothing changed, or for a signed-out visitor.

**Why versions, not dates:** a live section's figures move every night without a new version, so a price move is never called a rewrite. The time of the last visit (`doc_visit`) still marks the "new" lines in What changed, as before.

## Tell me when

**What can be watched:**
- **A document:** the Follow button on a doc (`doc_follow`). Its tooltip now says "Tell me when this doc changes".
- **A company or a topic:** the hub's For you card, "Tell me when" (`TellMeWhen`, `/api/learn/watch`, up to 30 a member).
  - A company is given by its NSE symbol and checked against FinLit's company list. A line matches when it has the company's name without "Limited" or "Ltd" (Tata Motors), or its symbol.
  - A topic is one to four words, and a line matches when it has all of them, singular or plural.

**The nightly job** `learn-tell-me` (after each learn-docs run, `learn/tellme.py`) reads the new published What changed lines and each doc's section versions. Each member then gets one bell item, for example: "Learn: 3 updates on what you follow". Its text says what matched ("Banks: 2 · Tata Motors: 1 · credit growth (topic): 1"), and it links to the first doc.

**Rules:**
- A held line is never told.
- Nothing is told twice: a cursor over `doc_change` and each doc's signature are kept in `learn_tell_state`.
- The first run only takes its bearings, so nothing old is told.
- By code, database only. It describes and never advises.

## Measured

1,000 members, each following 5 docs and watching 3 companies and a topic, against 2,000 new lines: 3.4 s and 113 MB peak on a local copy. Each distinct company or topic is matched against the night's lines once, not once per member.

## Open

- **A4's company documents:** once they are built, a company watch can also follow its own document.
- **D15:** the bell item as a web push.
