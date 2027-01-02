"""Task #922 (27 Dec 2026): what a fund page is called. AMFI lists each plan and option of a fund as a scheme of its own under one name, so 5,659 of the 8,024 open
fund pages shared their title, and 8,002 their heading, with another plan of the same fund. The plan and the option are now said in the title, the heading and
the description, after the fund's name. What AMFI does not state is left out, never guessed; schemes the words do not tell apart carry their scheme code.

Pure functions, read by the server's page (seo.render_fund) and by the page's data (mf.detail_payload), so the app shows the same heading and tab title."""
from __future__ import annotations

import re
from typing import Any, Dict, Iterable

from .display_name import display_name

BRAND = "FinLit"
OTHERS = "Funds without a Direct Growth plan"      # their group on a fund house's page (fundhouses.py)
GOOD, MOST = 60, 70          # characters of a title: aimed at, and allowed before words are given up

# What AMFI's scheme names carry in brackets that is not the fund's name: a former name, or a note on segregated portfolios
_ASIDE = re.compile(r"erstwhile|former|known? as|earlier|previous|segregated portfolio", re.I)
# The words of an option label that tell two payout options apart, as AMFI writes them (its typing slips too) and as FinLit does
_KIND = ((r"super\s+institutional", "Super Institutional"), (r"institutional", "Institutional"), (r"retail", "Retail"), (r"discontinued", "Discontinued"))
_WHEN = ((r"bi[ -]?monthly", "Bi-Monthly"), (r"half[ -]?yearly|semi[ -]?annual(?:ly)?", "Half-Yearly"), (r"fortnightly", "Fortnightly"), (r"daily", "Daily"), (r"weekly", "Weekly"),
         (r"monthly", "Monthly"), (r"quar?terly", "Quarterly"), (r"annual(?:ly)?|yearly", "Annual"), (r"flexi", "Flexi"), (r"periodic", "Periodic"),
         (r"discretionary", "Discretionary"), (r"normal", "Normal"), (r"standard", "Standard"), (r"ad[ -]?hoc", "Adhoc"))


def _first(table: Any, label: str) -> str:
    return next((word for rx, word in table if re.search(rf"\b(?:{rx})\b", label, re.I)), "")


def option_words(option_class: Any, label: Any) -> str:
    """ "Growth", "Monthly IDCW", "IDCW Reinvestment", "Bonus"; "" when AMFI states no option. Both payout and reinvestment under one code: "IDCW" alone."""
    label = str(label or "")
    if option_class == "Growth":
        return " ".join(x for x in (_first(_KIND, label), "Growth") if x)
    if option_class == "IDCW":
        out, again = re.search(r"pay\s?out", label, re.I), re.search(r"re[ -]?invest", label, re.I)
        form = "Payout" if out and not again else "Reinvestment" if again and not out else ""
        return " ".join(x for x in (_first(_KIND, label), _first(_WHEN, label), "IDCW", form) if x)
    return "Unclaimed Amounts" if re.search("unclaimed", label, re.I) else "Bonus" if re.search(r"\bbonus\b", label, re.I) else ""


def plan_words(row: Dict[str, Any]) -> str:
    """The plan and the option of a scheme, "Regular Growth"; only what AMFI states, and not what the scheme's own name already says at its end."""
    name, plan = str(row.get("name") or ""), str(row.get("plan") or "")
    plan = "" if plan not in ("Direct", "Regular") or re.search(rf"\b{plan}\s+plan\b|[-–]\s*{plan}\b", name, re.I) else plan
    option = option_words(row.get("option_class"), row.get("option_label"))
    if option and re.search(rf"\b{re.escape(option)}(?:\s+(?:option|plan))?\s*$", name, re.I):
        option = ""
    return " ".join(x for x in (plan, option) if x)


def short_name(name: str) -> str:
    """The scheme's name for a search title: without "(erstwhile ...)", "(formerly ...)" and the notes on segregated portfolios. The page itself says the
    whole name. A bracket AMFI never closes ("(Formerly Union Tax Saver (ELSS) Fund") runs to the end; every other bracket is part of the name."""
    out, i = "", 0
    while i < len(name):
        if name[i] == "(":
            depth, j = 0, i
            while j < len(name):
                depth += (name[j] == "(") - (name[j] == ")")
                j += 1
                if depth == 0:
                    break
            if _ASIDE.search(name[i:j]):
                i = j
                continue
        out += name[i]
        i += 1
    return " ".join(out.split()).rstrip(" -,&") or name


def twins(row: Dict[str, Any], others: Iterable[Dict[str, Any]]) -> int:
    """How many of the fund's other live schemes have the very same name and plan words: then only the scheme code tells them apart."""
    mine = (short_name(str(row.get("name") or "")).lower(), plan_words(row))
    return sum(1 for o in others if (short_name(str(o.get("name") or "")).lower(), plan_words(o)) == mine)


def _coded(code: int, row: Dict[str, Any]) -> str:
    return " ".join(x for x in (plan_words(row), f"({code})" if row.get("twins") else "") if x)


def heading(code: int, row: Dict[str, Any]) -> str:
    """The page's heading: the fund's name, then its plan and option, before a former name in brackets ("X Fund Direct Growth (erstwhile Y Fund)")."""
    name, words = display_name(row["name"]), _coded(code, row)
    short = short_name(name)
    if not words:
        return name
    return f"{short} {words} {name[len(short):].strip(' -,&')}".strip() if name.startswith(short) else f"{name} {words}"


def title(code: int, row: Dict[str, Any]) -> str:
    """A fund's search title: always the whole name first, then the plan and option, so no two funds share one. Where the name is long, the words after
    them give way first, then "Fund of Fund" becomes "FoF", then "Growth" (the option of a plan named alone); the fund's name is never cut."""
    name, words = short_name(display_name(row["name"])), _coded(code, row)
    fof = re.sub(r"\bFund of Funds?\b", "FoF", name, flags=re.I)

    def said(n: str, w: str, tail: str) -> str:
        return " ".join(f"{n} {w} {tail} | {BRAND}".split())
    full = [said(name, words, "NAV and Returns"), said(name, words, "NAV"), said(fof, words, "NAV")]
    bare = said(fof, words, "")
    for most, options in ((GOOD, full), (MOST, full[1:]), (MOST, [bare])):
        for t in options:
            if len(t) <= most:
                return t
    words = re.sub(r"^(Direct|Regular) Growth\b", r"\1", words)
    short = said(fof, words, "NAV")
    return short if len(short) <= MOST else said(fof, words, "")


def described(code: int, row: Dict[str, Any], nav: str, most: int = 160) -> str:
    """The page's description: the fund, its plan and option, its NAV with the date, then its category once and its fund house, as far as they fit whole."""
    name = heading(code, row)
    if len(name) + len(nav) + 2 > most:
        name = " ".join(f"{short_name(display_name(row['name']))} {_coded(code, row)}".split())
    out = f"{name}: {nav}"
    kind = str(row["category"]).split(" - ")[-1].strip()
    for more in (f"{kind} from {row['amc']}.", "Returns, risk and costs from public data.", "Information only."):
        if len(out) + 1 + len(more) <= most:
            out += " " + more
    return out
