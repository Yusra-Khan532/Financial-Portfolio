"""Every MCX commodity the site shows: name, group, MCX symbol, the exchange's quote unit and how it converts for display (task #460).

The list is driven by Dhan's instrument file: a card with an MCX symbol is shown only when the file lists futures for that symbol
(`listed_cards`), and a symbol the file lists that is neither here nor a smaller variant of a card here is reported as unmapped, never shown with a
guessed unit. Contract ids are never written here: they change at every expiry and come from the file (dhan_commodity_contracts).

Units. Dhan's file carries no quote unit (LOT_SIZE is 1.0 on every MCX row; TICK_SIZE is in paise of the quote), so the quote unit of each contract is
the one in MCX's contract specification, named in the comment beside it. Only gold and silver are converted (per 10 g and per kg to per gram, exact
divisions the site has always shown); every other commodity is shown in the exchange's own quote unit, as quoted, with no conversion. `dp` is the
number of decimals of the contract's tick in rupees (TICK_SIZE / 100), so no traded digit is dropped and none is invented.

Smaller contracts on the same commodity (GOLDM, GOLDGUINEA, GOLDPETAL, GOLDTEN, SILVERM, SILVERMIC, SILVER100, CRUDEOILM, NATGASMINI, ALUMINI,
ZINCMINI, LEADMINI) trade the same commodity in a smaller lot and track the main contract: they are VARIANTS, not separate cards.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any, Dict, Iterable, List, Optional

D = Decimal

GROUPS: List[Dict[str, str]] = [
    {"key": "precious", "label": "Precious metals"},
    {"key": "energy", "label": "Energy"},
    {"key": "base", "label": "Base metals"},
    {"key": "agri", "label": "Agri"},
]

# code: name, group, MCX symbol, quote unit ("mcx_unit"), and the displayed unit ("per") = quote / div; intl lines (code, label, unit text, decimals); duty row.
CARDS: List[Dict[str, Any]] = [
    # ---- precious
    {"code": "gold", "name": "Gold", "group": "precious", "mcx": "GOLD", "mcx_unit": "per 10 g", "div": D(10), "per": "gram", "dp": 2,        # MCX: Rs per 10 g (995 fineness)
     "intl": [("gold", "Spot gold", "per troy oz", 2)], "duty": "gold"},
    {"code": "silver", "name": "Silver", "group": "precious", "mcx": "SILVER", "mcx_unit": "per kg", "div": D(1000), "per": "gram", "dp": 2,   # MCX: Rs per kg (999 fineness)
     "intl": [("silver", "Spot silver", "per troy oz", 2)], "duty": "silver"},
    {"code": "platinum", "name": "Platinum", "group": "precious", "mcx": None, "intl": [("platinum", "Spot platinum", "per troy oz", 2)], "duty": "platinum"},
    # ---- energy
    {"code": "crude", "name": "Crude oil", "group": "energy", "mcx": "CRUDEOIL", "mcx_unit": "per barrel", "div": D(1), "per": "barrel", "dp": 0,   # tick Rs 1
     "intl": [("wti", "WTI crude", "per barrel", 2), ("brent", "Brent crude", "per barrel", 2)], "duty": None},
    {"code": "natgas", "name": "Natural gas", "group": "energy", "mcx": "NATURALGAS", "mcx_unit": "per mmBtu", "div": D(1), "per": "mmBtu", "dp": 1,  # tick Rs 0.10
     "intl": [("natgas", "Henry Hub gas", "per mmBtu", 3)], "duty": None},
    # MCX electricity futures (launched 10 Jul 2025): Rs per MWh, tick Rs 1 (file TICK_SIZE 100 paise), contract 50 MWh
    {"code": "electricity", "name": "Electricity (monthly)", "group": "energy", "mcx": "ELECDMBL", "mcx_unit": "per MWh", "div": D(1), "per": "MWh", "dp": 0,
     "intl": [], "duty": None},
    # ---- base metals: MCX quotes copper, aluminium, zinc, lead and nickel in Rs per kg (ticks 5, 5, 5, 5 and 10 paise in the file)
    {"code": "copper", "name": "Copper", "group": "base", "mcx": "COPPER", "mcx_unit": "per kg", "div": D(1), "per": "kg", "dp": 2,
     "intl": [("copper", "Spot copper", "per tonne", 2)], "duty": None},
    {"code": "aluminium", "name": "Aluminium", "group": "base", "mcx": "ALUMINIUM", "mcx_unit": "per kg", "div": D(1), "per": "kg", "dp": 2,
     "intl": [("aluminium", "Spot aluminium", "per tonne", 2)], "duty": None},
    {"code": "zinc", "name": "Zinc", "group": "base", "mcx": "ZINC", "mcx_unit": "per kg", "div": D(1), "per": "kg", "dp": 2, "intl": [], "duty": None},
    {"code": "lead", "name": "Lead", "group": "base", "mcx": "LEAD", "mcx_unit": "per kg", "div": D(1), "per": "kg", "dp": 2, "intl": [], "duty": None},
    {"code": "nickel", "name": "Nickel", "group": "base", "mcx": "NICKEL", "mcx_unit": "per kg", "div": D(1), "per": "kg", "dp": 1, "intl": [], "duty": None},
    # Steel rebar (launched 15 Jan 2024): quoted per tonne, tick Rs 10 (file TICK_SIZE 1000 paise). UNIT NOT FULLY CONFIRMED: no MCX specification sheet was read,
    # only the launch reports (tick Rs 10 per tonne); the figure is shown as quoted, with no conversion
    {"code": "steelrebar", "name": "Steel rebar", "group": "base", "mcx": "STEELREBAR", "mcx_unit": "per tonne", "div": D(1), "per": "tonne", "dp": 0, "intl": [], "duty": None},
    # ---- agri
    # Dhan's symbol COTTON is MCX's cotton candy contract: Rs per candy (356 kg), tick Rs 10 (file TICK_SIZE 1000 paise)
    {"code": "cottoncandy", "name": "Cotton candy", "group": "agri", "mcx": "COTTON", "mcx_unit": "per candy (356 kg)", "div": D(1), "per": "candy (356 kg)", "dp": 0,
     "intl": [], "duty": None},
    {"code": "kapas", "name": "Kapas", "group": "agri", "mcx": "KAPAS", "mcx_unit": "per 20 kg", "div": D(1), "per": "20 kg", "dp": 1, "intl": [], "duty": None},   # tick Rs 0.50
    # Cotton seed wash oil (launched 15 Oct 2024): Rs per 10 kg ex-tank Kadi (MCX's launch statement), tick Rs 0.10
    {"code": "cottonoil", "name": "Cotton seed wash oil", "group": "agri", "mcx": "COTTONOIL", "mcx_unit": "per 10 kg", "div": D(1), "per": "10 kg", "dp": 1,
     "intl": [], "duty": None},
    # Crude sunflower oil (launched Oct 2026): Rs per 10 kg ex-tank JNPT per the launch reports, tick Rs 0.10. UNIT NOT FULLY CONFIRMED against an MCX
    # specification sheet: shown as quoted, with no conversion
    {"code": "sunoil", "name": "Crude sunflower oil", "group": "agri", "mcx": "SUNOIL", "mcx_unit": "per 10 kg", "div": D(1), "per": "10 kg", "dp": 1, "intl": [], "duty": None},
    {"code": "menthaoil", "name": "Mentha oil", "group": "agri", "mcx": "MENTHAOIL", "mcx_unit": "per kg", "div": D(1), "per": "kg", "dp": 1, "intl": [], "duty": None},   # tick Rs 0.10
    {"code": "cardamom", "name": "Cardamom", "group": "agri", "mcx": "CARDAMOM", "mcx_unit": "per kg", "div": D(1), "per": "kg", "dp": 0, "intl": [], "duty": None},     # tick Rs 1 in the file
]

VARIANTS = {"GOLDM": "GOLD", "GOLDGUINEA": "GOLD", "GOLDPETAL": "GOLD", "GOLDTEN": "GOLD", "SILVERM": "SILVER", "SILVERMIC": "SILVER", "SILVER100": "SILVER",
            "CRUDEOILM": "CRUDEOIL", "NATGASMINI": "NATURALGAS", "ALUMINI": "ALUMINIUM", "ZINCMINI": "ZINC", "LEADMINI": "LEAD"}
MCX_SYMBOLS: List[str] = [c["mcx"] for c in CARDS if c["mcx"]]
BY_CODE: Dict[str, Dict[str, Any]] = {c["code"]: c for c in CARDS}
BY_SYMBOL: Dict[str, Dict[str, Any]] = {c["mcx"]: c for c in CARDS if c["mcx"]}
GROUP_ORDER = {g["key"]: i for i, g in enumerate(GROUPS)}


def listed_cards(symbols: Optional[Iterable[str]]) -> List[Dict[str, Any]]:
    """The cards to show, in group order: every international-only card, and every MCX card whose symbol the instrument file lists. With no file
    known (`symbols` None) every card is kept, each then says it is waiting for its first price."""
    have = None if symbols is None else set(symbols)
    out = [c for c in CARDS if c["mcx"] is None or have is None or c["mcx"] in have]
    return sorted(out, key=lambda c: GROUP_ORDER[c["group"]])


def unmapped(symbols: Iterable[str]) -> List[str]:
    """Symbols the instrument file lists that have no card and are not a smaller variant of one: logged and reported, never shown with a guessed unit."""
    return sorted({s for s in symbols if s and s not in BY_SYMBOL and s not in VARIANTS})


def tick_decimals(tick_paise: Any) -> Optional[int]:
    """Decimals of a contract's tick in rupees (TICK_SIZE is in paise: 5 -> 0.05 -> 2, 1000 -> 10 -> 0); None when the file gives none."""
    try:
        t = (D(str(tick_paise)) / 100).normalize()
    except Exception:
        return None
    if t <= 0:
        return None
    return max(0, -t.as_tuple().exponent)


def display(card: Dict[str, Any], quote: Decimal) -> Decimal:
    """A price in the exchange's quote unit, in the displayed unit (exact: a division by 1, 10 or 1000)."""
    return quote / card["div"]
