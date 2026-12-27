"""Each line of the outside writer's answer held until it has passed the writer check, then shown (WRITER PR 2, the coordinator, 27 Dec 2026:
"the text streams first and is replaced afterwards, so a member can read a false line for some seconds. Hold each line until it has passed,
then send it; the status line shows meanwhile").

The gate stands between an engine and the stream: the writer's pieces are gathered into lines; each finished line goes through the same check as
the whole answer (writercheck.Answer, with the evidence read so far: the tool results are added to the messages as they come) and only what
passes is sent. A table row waits for the line after it (its rule row, when it is the header). Once the lead is cut nothing more is shown: FinLit's
own composer answers when the writing ends (api.writer_checked). A whole rewrite (a "replace" from a later check) is checked whole before it is
shown. FinLit's own fixed lines pass as they are. The final check (api.writer_checked) stays the one that decides; when what was shown differs
from it, the member's screen is replaced with it.

The delay it adds: a line is shown when it is finished, not word by word (the time to write one line), plus the check of that line (measured
in tests/test_writer_gate.py: well under 10 ms a line)."""
from __future__ import annotations

import time
from typing import Any, Awaitable, Callable, Dict, List, Optional, Sequence, Tuple

from . import shape, writercheck

STATUS = "Checking each line against what FinLit read"

Emit = Callable[[str, Dict[str, Any]], Awaitable[None]]


class LineGate:
    def __init__(self, emit: Emit, evidence: Callable[[], List[Tuple[str, Dict[str, Any], Any]]], names: Optional[Dict[str, Sequence[str]]] = None,
                 member: str = "", fixed: Sequence[str] = (), general: Optional[Callable[[str], Optional[bool]]] = None):
        """`general(text)`: None when the answer is not on the general path (a company named or FinLit's data read), else whether the text passes
        the general path's check (writercheck.general). A general answer is short and checked whole, so it is held to the end and shown at once."""
        self.emit, self.evidence, self.names, self.member, self.fixed = emit, evidence, names, member, tuple(fixed)
        self.general = general
        self.held_general: List[str] = []
        self.shown = ""                      # what the member has on screen of the answer
        self.holds: List[float] = []         # seconds from a line's first piece to its being shown
        self.checks: List[float] = []        # seconds each line's check took
        self.cut = 0
        self._reset()

    def _reset(self) -> None:
        self.buf = ""
        self.pending: Optional[str] = None
        self.ans: Optional[writercheck.Answer] = None
        self.dead = False
        self.t_line: Optional[float] = None

    async def __call__(self, event: str, data: Dict[str, Any]) -> None:
        if event == "text":
            piece = str(data.get("text") or "")
            if piece and self.t_line is None:
                self.t_line = time.monotonic()
            self.buf += piece
            while "\n" in self.buf:
                line, self.buf = self.buf.split("\n", 1)
                await self._line(line)
            return
        if event == "replace":
            text = str(data.get("text") or "")
            self._reset()
            if text and not self._fixed(text):
                t0 = time.monotonic()
                r = writercheck.check(text, self.evidence(), self.names, self.member, self.fixed)
                self.checks.append(time.monotonic() - t0)
                self.cut += len(r["cut"])
                text = "" if r["leadCut"] else r["text"]
                self.dead = bool(r["leadCut"])
            self.shown = text
            await self.emit("replace", {"text": text})
            return
        await self.emit(event, data)

    def _fixed(self, text: str) -> bool:
        t = " ".join(text.split())
        return any(t == " ".join(f.split()) for f in self.fixed) or t.startswith("FinLit AI ran out of time")

    async def _line(self, line: str) -> None:
        if self.pending is not None:
            row, self.pending = self.pending, None
            await self._feed(row, line)
        if line.strip().startswith("|"):
            self.pending = line
            return
        await self._feed(line, "")

    async def _feed(self, line: str, nxt: str, whole: bool = False) -> None:
        if self.dead:
            return
        if not whole and (self.held_general or self.ans is None and self.general is not None and self.general("") is not None):
            if not self.held_general:
                await self.emit("status", {"text": STATUS})
            self.held_general.append(line)
            return
        if self.ans is None:
            self.ans = writercheck.Answer(self.evidence(), self.names, self.member, self.fixed)
            await self.emit("status", {"text": STATUS})
        t0 = time.monotonic()
        out = self.ans.feed(line, nxt)
        self.checks.append(time.monotonic() - t0)
        if out is None:
            self.cut += 1
        if self.ans.lead_cut:
            self.dead = True
            return
        if out and not out.lstrip().startswith("|"):
            out = shape.tidy(out)                          # the line as shape.tidy leaves it in the whole answer ("• x" -> "- x", "**1. Growth**" -> "1. Growth")
        if out is not None and (out or self.shown):       # the line break goes before a line: the screen ends where the text ends
            piece = ("\n" if self.shown else "") + out
            self.shown += piece
            await self.emit("text", {"text": piece})
            if self.t_line is not None:
                self.holds.append(time.monotonic() - self.t_line)
        self.t_line = None

    async def flush(self) -> None:
        """The last line (no line break after it) and a table row still waiting: checked and shown now the writing has ended."""
        rest, self.buf = self.buf, ""
        if self.pending is not None:
            row, self.pending = self.pending, None
            await self._feed(row, rest)
        if rest.strip():
            await self._feed(rest, "")
        if self.held_general:
            lines, self.held_general = self.held_general, []
            text = "\n".join(lines).strip()
            t0 = time.monotonic()
            ok = self.general(text) if self.general is not None else None
            self.checks.append(time.monotonic() - t0)
            if ok is None:                                  # FinLit's data was read after all: each line checked against it
                for i, line in enumerate(lines):
                    await self._feed(line, lines[i + 1] if i + 1 < len(lines) else "", whole=True)
            elif ok and text:
                self.shown = text
                await self.emit("text", {"text": text})
                if self.t_line is not None:
                    self.holds.append(time.monotonic() - self.t_line)
            else:
                self.dead = True                            # refused: the Glossary entry or the honest line answers (api.writer_checked)

    def summary(self) -> Dict[str, Any]:
        h = sorted(self.holds)
        return {"lines": len(self.checks), "cut": self.cut, "checkMs": round(1000 * sum(self.checks), 1),
                "holdMedianS": round(h[len(h) // 2], 2) if h else 0.0, "holdMaxS": round(h[-1], 2) if h else 0.0}
