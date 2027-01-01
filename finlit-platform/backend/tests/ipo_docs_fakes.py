"""Made-up sites for the offer-document tests (task #927): small real PDFs and the answers a source gives, parts (Range) included. No network."""
import re

import httpx


def pdf(*pages, pad=0) -> bytes:
    """A real PDF: each page a list of lines of text. `pad`: bytes of filler, for a large file."""
    objs, kids = ["<< /Type /Catalog /Pages 2 0 R >>", None, "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"], []
    for lines in pages:
        body = "BT /F1 12 Tf 14 TL 40 780 Td " + " ".join("(" + x.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)") + ") Tj T*" for x in lines) + " ET"
        objs.append(f"<< /Length {len(body)} >>\nstream\n{body}\nendstream")
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R >> >> /Contents {len(objs)} 0 R >>")
        kids.append(f"{len(objs)} 0 R")
    objs[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>"
    if pad:
        objs.append(f"<< /Length {pad} >>\nstream\n" + "x" * pad + "\nendstream")
    out, at = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        at.append(len(out))
        out += f"{i} 0 obj\n{o}\nendobj\n".encode("latin-1")
    start = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode() + b"".join(f"{a:010d} 00000 n \n".encode() for a in at)
    return out + f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n".encode()


def cover(name="Example Cables Limited", title="DRAFT RED HERRING PROSPECTUS", dated="Dated: June 27, 2026", **kw) -> bytes:
    return pdf([title, dated, "(Please read section 32 of the Companies Act, 2013)", "100% Book Built Offer", name, "Corporate Identity Number: U31300MH2005PLC154679"],
               ["SECTION I: GENERAL", "DEFINITIONS AND ABBREVIATIONS"], **kw)


class Body(httpx.AsyncByteStream):
    """An answer that arrives in pieces, as from a socket."""

    def __init__(self, data: bytes):
        self.data = data

    async def __aiter__(self):
        for i in range(0, len(self.data), 50_000):
            yield self.data[i:i + 50_000]


def answer(status, body=b"", headers=None) -> httpx.Response:
    return httpx.Response(status, stream=Body(body), headers={"Content-Length": str(len(body)), **(headers or {})})


class Sites:
    """routes: address -> bytes (a PDF that can be sent in parts), or (status, body, headers), or an exception to raise. Counts what was asked."""

    def __init__(self, routes=None, ranges=True):
        self.routes, self.ranges, self.asked = dict(routes or {}), ranges, []

    def __call__(self, req: httpx.Request) -> httpx.Response:
        u = str(req.url)
        self.asked.append((u, req.headers.get("range")))
        x = self.routes.get(u)
        if x is None:
            return answer(404, b"not here")
        if isinstance(x, Exception):
            raise x
        if isinstance(x, tuple):
            return answer(*x)
        m = re.match(r"bytes=(\d+)-(\d*)$", req.headers.get("range") or "")
        if self.ranges and m:
            a, b = int(m.group(1)), min(int(m.group(2) or len(x)), len(x) - 1)
            return answer(206, x[a:b + 1], {"Content-Type": "application/pdf", "Content-Range": f"bytes {a}-{b}/{len(x)}"})
        return answer(200, x, {"Content-Type": "application/pdf"})

    def client(self) -> httpx.AsyncClient:
        from finlit.ipodocs import remote
        return remote.client(httpx.MockTransport(self))
