"""The small answer document a chat answer cites (the coordinator, 27 Dec 2026, #2724 by id): every figure FinLit read before the writer started,
as a cell with its own id, and every sentence a line may rest on, in ANSWER-FORMAT's shape, so answerwords.facts(), evidence() and badges() and
citecheck work on it unchanged.

    build(blocks, private=False)  ->  {subject, private, cells, blocks}

`blocks` are the company blocks (companyblock.build). Ids are lower case and start with a letter: "<symbol>.<measure>.<period>", for example
"reliance.np.q2fy27"; a symbol that starts with a digit gets an "s" before it ("s3mindia"). The measures are the standard keys (rev, op, np) and the
industry KPI's own id. Worked-out cells: each line's growth against the figure beside it (with its size, which a sentence cites with the direction
in words) and the operating margin, a "share".

A read that may hold the member's own data makes the document private: it then holds nothing to cite, and no outside writer is asked.

Pure: tested (tests/test_chat_doc.py)."""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import answerdoc as D

ROW_KEYS = {"revenue": "rev", "operating_profit": "op", "net_profit": "np"}
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
KPI_UNITS = {"pct": "pct", "percent": "pct", "%": "pct", "inr_cr": "inr_cr", "cr": "inr_cr", "crore": "inr_cr", "x": "x", "times": "x",
             "count": "count", "number": "count", "days": "days", "inr": "inr", "rs": "inr"}


def sym_id(sym: str) -> str:
    s = re.sub(r"[^a-z0-9]", "", str(sym or "").lower())
    return s if s[:1].isalpha() else "s" + s


def key_id(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(text or "").lower()) or "x"


def quarter_label(end: str, fallback: str = "") -> str:
    """'Q2 FY27' for a quarter ending 30 Sep 2026; the fallback when the date cannot be read."""
    try:
        d = date.fromisoformat(str(end)[:10])
    except ValueError:
        return fallback
    fy = (d.year + (1 if d.month >= 4 else 0)) % 100
    return f"Q{((d.month - 4) % 12) // 3 + 1} FY{fy:02d}"


def _quarter_back(end: str, months: int) -> str:
    try:
        d = date.fromisoformat(str(end)[:10])
    except ValueError:
        return ""
    m = d.month - months
    y = d.year + (m - 1) // 12
    m = (m - 1) % 12 + 1
    return f"{y:04d}-{m:02d}-28"


def _period_id(label: str) -> str:
    return key_id(label)


def _number(text: str) -> Optional[float]:
    m = re.search(r"-?\d[\d,]*(?:\.\d+)?", str(text or ""))
    if not m:
        return None
    try:
        return float(m.group(0).replace(",", ""))
    except ValueError:
        return None


def _kpi_unit(unit: str, shown: str) -> Optional[str]:
    u = KPI_UNITS.get(str(unit or "").lower().strip())
    if u is None:
        u = "pct" if "%" in shown else "inr_cr" if re.search(r"crore|cr\b", shown, re.I) else "count" if re.fullmatch(r"[\d,.]+", shown.strip()) else None
    if u == "pct" and re.search(r"\.\d\d\b", shown):
        u = "pct2"                                   # the filing prints two decimals: keep them
    return u


class Builder:
    def __init__(self) -> None:
        self.cells: Dict[str, Dict[str, Any]] = {}
        self.sources: List[Dict[str, Any]] = []
        self.quotes: List[Dict[str, Any]] = []
        self.timeline: List[Dict[str, Any]] = []
        self.meanings: List[Dict[str, Any]] = []

    def source(self, sid: str, name: str, link: str, when: str = "") -> str:
        if not any(s["id"] == sid for s in self.sources):
            self.sources.append({"id": sid, "name": name, "link": link, **({"date": when} if when else {})})
        return sid

    def results(self, sym: str, s: str, r: Dict[str, Any]) -> None:
        end = str(r.get("latestEnd") or "")
        now = quarter_label(end, str(r.get("latest") or ""))
        back = {"year": 12, "quarter": 3}.get(str(r.get("priorKind") or ""), 0)
        then = quarter_label(_quarter_back(end, back), "") if back else ""
        basis = str(r.get("basis") or "consolidated")
        src = self.source(f"{s}_results", f"FinLit company report, quarterly results ({basis})", f"/stocks/{sym}", end)
        for row in r.get("rows") or []:
            k = ROW_KEYS.get(str(row.get("key") or ""))
            a, b = row.get("latest"), row.get("prior")
            if not k or not isinstance(a, (int, float)):
                continue
            cid = f"{s}.{k}.{_period_id(now)}"
            self.cells[cid] = D.cell(float(a), "inr_cr", now, src, basis, loss=k == "np" and a < 0)
            if isinstance(b, (int, float)) and then:
                pid = f"{s}.{k}.{_period_id(then)}"
                self.cells[pid] = D.cell(float(b), "inr_cr", then, src, basis, loss=k == "np" and b < 0)
                if a > 0 and b > 0:
                    g = f"{s}.{k}.growth"
                    self.cells[g] = D.derive("growth", f"{now} against {then}", [cid, pid], self.cells, "pct", now, signed=True)
                    self.cells[g + ".size"] = D.derive("size", "the size of that change", [g], self.cells, "pct", now)
                else:
                    d = f"{s}.{k}.difference"
                    self.cells[d] = D.derive("difference", f"{now} less {then}", [cid, pid], self.cells, "inr_cr", now, signed=True)
                    self.cells[d + ".size"] = D.derive("size", "the size of that change", [d], self.cells, "inr_cr", now)
        rev, op = f"{s}.rev.{_period_id(now)}", f"{s}.op.{_period_id(now)}"
        if rev in self.cells and op in self.cells and self.cells[rev]["value"] > 0:
            self.cells[f"{s}.opm.{_period_id(now)}"] = D.derive("share", "operating profit as a share of revenue", [op, rev], self.cells, "pct", now)

    def measures(self, sym: str, s: str, ms: Sequence[Dict[str, Any]]) -> None:
        for m in ms:
            k = key_id(m.get("id"))
            if k in ROW_KEYS.values():
                k = "kpi" + k
            for side in (m.get("latest"), m.get("prior")):
                if not isinstance(side, dict):
                    continue
                shown = str(side.get("valueText") or "")
                v, unit = _number(shown), _kpi_unit(str(m.get("unit") or ""), shown)
                label = quarter_label(str(side.get("periodEnd") or ""), str(side.get("quarter") or ""))
                if v is None or unit is None or not label:
                    continue
                src = self.source(f"{s}_kpi_{k}", f"{side.get('source') or 'FinLit KPI registry'}", f"/stocks/{sym}")
                self.cells[f"{s}.{k}.{_period_id(label)}"] = D.cell(v, unit, label, src)
            if m.get("definition"):
                gid = self.source(f"g_{k}", f"FinLit Glossary: {m.get('name') or m.get('id')}", f"/glossary#{key_id(m.get('name') or m.get('id'))}")
                self.meanings.append({"kind": "definition", "term": str(m.get("name") or m.get("id")), "text": str(m["definition"]), "source": gid})

    def sentences(self, sym: str, s: str, block: Dict[str, Any]) -> None:
        about = block.get("about")
        if isinstance(about, dict) and about.get("text"):
            src = self.source(f"{s}_brief", str(about.get("source") or "FinLit company brief"), f"/stocks/{sym}")
            self.quotes.append({"text": str(about["text"]), "source": src})
        div = block.get("dividend")
        if isinstance(div, dict) and (div.get("text") or div.get("next")):
            src = self.source(f"{s}_events", str(div.get("source") or "FinLit company page, corporate actions"), f"/stocks/{sym}")
            for d in (div, div.get("next")):
                if isinstance(d, dict) and d.get("text"):
                    self.timeline.append({"date": D.day(d.get("date")) or str(d.get("date") or "")[:10], "what": str(d["text"]), "source": src})
        for t in block.get("terms") or []:
            if isinstance(t, dict) and t.get("text") or isinstance(t, dict) and t.get("meaning"):
                name = str(t.get("term") or t.get("name") or "")
                gid = self.source(f"g_{key_id(name)}", f"FinLit Glossary: {name}", f"/glossary#{key_id(name)}")
                self.meanings.append({"kind": "definition", "term": name, "text": str(t.get("text") or t.get("meaning")), "source": gid})

    def doc(self, subject: Dict[str, Any], private: bool) -> Dict[str, Any]:
        blocks: List[Dict[str, Any]] = []
        if self.quotes:
            blocks.append({"kind": "quote", "items": self.quotes})
        if self.timeline:
            blocks.append({"kind": "timeline", "items": self.timeline})
        blocks += self.meanings
        blocks.append({"kind": "sources", "items": self.sources})
        return {"subject": subject, "private": private, "cells": self.cells, "blocks": blocks}


def build(company_blocks: Sequence[Dict[str, Any]], private: bool = False) -> Dict[str, Any]:
    """The document a chat answer cites, from the company blocks read before the writer started. Private (and empty) when any read may hold the
    member's own data."""
    if private:
        return {"subject": {"kind": "question"}, "private": True, "cells": {}, "blocks": []}
    b = Builder()
    syms: List[str] = []
    for block in company_blocks or []:
        if not isinstance(block, dict) or not block.get("symbol"):
            continue
        sym = str(block["symbol"]).upper()
        s = sym_id(sym)
        syms.append(sym)
        if isinstance(block.get("results"), dict):
            b.results(sym, s, block["results"])
        b.measures(sym, s, block.get("measures") or [])
        b.sentences(sym, s, block)
    subject = {"kind": "company", "id": syms[0]} if len(syms) == 1 else {"kind": "question"}
    return b.doc(subject, False)


def listing(doc: Dict[str, Any]) -> Tuple[List[str], List[str]]:
    """(one line per figure: "{id}  display, period, basis", one line per sentence: "[eN] text"), for the writer's prompt. Nothing for a private
    document."""
    from . import answerwords as W
    facts = W.facts(doc)
    figs = [f"{{{cid}}}  {f['display']}, {f['period']}" + (f", {f['basis']}" if f.get("basis") else "")
            + (f"; {f['derived']['formula']}" if f.get("derived") else "") for cid, f in facts.items()]
    sents = [f"[{e['id']}] {e['text']}" for e in W.evidence(doc)]
    return figs, sents
