"""Old or new income-tax regime (B3, 23 Dec 2026; h2h run 6, PFT-17: "Old or new tax regime: which is better for my salary and deductions?" needs
the formula and the steps). This card never works out a tax and never names a regime as the better one: it gives the Glossary's formula, the
steps that compare the two regimes for the member's own figures, what the Glossary says the new regime does not allow, and where the 2026-27
slab rates, standard deductions and rebate limits are held (FinLit Learn's old-or-new-regime page, B82). Describes; never advises."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

OLD_NEW = re.compile(r"\b(?:old|new)\b(?: tax| income[- ]tax)? (?:regimes?\b)?.{0,12}\b(?:or|vs\.?|versus|and|against)\b.{0,12}\b(?:old|new)\b"
                     r"(?: tax| income[- ]tax)? regimes?\b|\b(?:old|new) regime (?:or|vs\.?|versus) (?:the )?(?:old|new) regime\b", re.I)
NOT = re.compile(r"\b(?:rbi|slab rates?|fy ?\d{2}|20\d\d)\b", re.I)


def asks_regime(question: str) -> bool:
    """Old against new regime asked (either order, "or", "vs", "and"); not a rate, a year's rules or one regime alone. Pure: tested."""
    q = " ".join((question or "").split())
    return bool(q) and len(q) <= 200 and bool(OLD_NEW.search(q)) and not NOT.search(q)


def regime_card(question: str) -> Optional[Dict[str, Any]]:
    """The card, or None (another ask, or the Glossary entries not found). Pure: tested."""
    if not asks_regime(question):
        return None
    from .cards import term_of
    ded, elss = term_of("Tax deduction"), term_of("ELSS")
    if not ded or not ded.get("formula"):
        return None
    src, steps = f"[FinLit Glossary: {ded['term']}]", "[FinLit calculator steps]"
    lines: List[str] = [
        "Old or new income-tax regime: how to compare the two for your own salary and deductions (FinLit Glossary and calculator steps):",
        f"- Formula: {ded['formula']} {src}",
        "- Step 1, old regime: your gross salary less the old regime's standard deduction and the deductions you claim (investments under section 123 of the Income-tax Act, 2025, earlier Section 80C, "
        f"health insurance, house rent, home-loan interest and the like) gives its taxable income. {steps}",
        "- Step 2, new regime: your gross salary less the new regime's standard deduction; most deductions are not allowed, so its taxable income "
        f"is usually higher, taxed at lower rates. {src}",
        "- Step 3: apply each regime's own slab rates to its taxable income, take off the Section 87A rebate where the income is within its limit, "
        f"and add the health and education cess. {steps}",
        "- Step 4: the regime with the lower tax is the cheaper one for those figures; the more deductions you claim, the more the old regime's "
        f"taxable income falls, and the two cost the same at the level of deductions where their taxes meet. {steps}",
    ]
    if elss:
        lines.append(f"- {elss['term']}: {elss['meaning']} {elss.get('how') or ''}".rstrip() + f" [FinLit Glossary: {elss['term']}]")
    pages = [{"to": f"/glossary#{ded['id']}", "label": f"Glossary: {ded['term']}"}]
    held = learn_page()
    if held:                        # the coordinator (28 Dec 2026, PFT-17): the slabs are held, on Learn B82; the card's last line says so
        lines.append(f"- The {held['year']} income-tax slab rates, standard deductions and rebate limits, with worked break-even figures by salary, "
                     f"are on FinLit Learn's page \"{held['name']}\" (finlitventures.com{held['path']}); this card works out neither regime's tax "
                     f"for your own figures. [FinLit Learn: {held['name']}]")
    else:
        lines.append("- This card works out neither regime's tax for your own figures; the Income Tax Department's tax calculator works them. "
                     "[FinLit]")
    return {"kind": "calc", "text": "\n".join(lines), "pages": pages, "sources": [], "shared": True,
            "subject": {"kind": "concept", "id": "tax-regime"}}


_B82 = None


def learn_page() -> Optional[Dict[str, str]]:
    """FinLit Learn's old-or-new-regime page (B82, in the pack's data): its short name, path and the tax year its slabs are for; None when the
    page is not in the pack. Read once."""
    global _B82
    if _B82 is None:
        import json
        from pathlib import Path
        f = Path(__file__).resolve().parent.parent / "learn" / "data" / "concepts" / "B82.json"
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            year = re.search(r"\b(20\d\d-\d\d)\b", json.dumps(d.get("sections") or [], ensure_ascii=False))
            _B82 = {"name": str(d["title"]).split(":")[0].strip(), "path": str(d["path"]), "year": year.group(1) if year else ""} \
                if d.get("path") and d.get("title") and year else {}
        except (OSError, ValueError, KeyError):
            _B82 = {}
    return _B82 or None
