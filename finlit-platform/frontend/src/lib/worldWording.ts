// Global Desk Part 16 (task #645, docs/WORLD.md D105): the frontend's copy of the desk's wording constants. The rules themselves live in one
// place on the server, backend/finlit/world/wording.py; backend/tests/test_world_wording.py runs them over every string of the world pages,
// components and libraries, and holds the copies below equal to the server's, character for character.

/** The strict bare-word list for a rendered widget line or impact card (Parts 25 and 15's tests held it; wording.py STRICT_SOURCE). */
export const STRICT_SOURCE = String.raw`\b(buy|buying|sell|selling|hold|holding on|reduce|avoid|accumulate|target|best|multibagger|top pick|exit|switch|add more|book profit|recommend\w*|should)\b`;
export const STRICT_ADVICE = new RegExp(STRICT_SOURCE, "i");

/** The fixed labels (D5; wording.py LABELS). */
export const LABEL_AI_NOT_REVIEWED = "AI-assisted · not reviewed";
export const LABEL_AI_REVIEWED = "AI-assisted · reviewed";
export const LABEL_COMPUTED = "Computed by FinLit";
export const LABEL_BRIEF = "Automated brief";
