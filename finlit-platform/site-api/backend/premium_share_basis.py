"""The share count behind two inputs (task #935). After a bonus or split the share price moves on the record date, while the filed share count and the
earnings per share stay those of the old shares until the next filings. The research API sends the count it settled from the company's own filing; the
inputs are put on that one count here. Only inputs change: no rule, weight or threshold of the model. Without that message nothing changes."""
import math

try:
    from .financial_records import num
except ImportError:
    from financial_records import num


def usable(value):
    """{"sharesCr", "newPerOld", "mark"} or {"checking", "mark"} from the request, or None for anything else (never refuses a request)."""
    if not isinstance(value, dict):
        return None
    mark = str(value.get("mark") or "")[:40]
    reason = value.get("checking")
    if isinstance(reason, str) and reason.strip():
        return {"checking": reason.strip()[:300], "mark": mark}
    shares, new_per_old = num(value.get("sharesCr")), num(value.get("newPerOld"))
    if shares is None or shares <= 0 or new_per_old is None or new_per_old <= 0:
        return None
    return {"sharesCr": shares, "newPerOld": new_per_old, "mark": mark}


def per_new_share(eps, profit, basis):
    """One period's earnings per share on the settled count. A period filed on the new shares stays as it is: profit / EPS says which count it was filed on
    (the nearer of the two); without a profit it is taken as the old one."""
    eps, profit, factor = num(eps), num(profit), basis["newPerOld"]
    if eps is None or eps == 0 or factor == 1:
        return eps
    if profit is not None and profit / eps > 0:
        gap = math.log(profit / eps / basis["sharesCr"])
        if abs(gap) <= abs(gap + math.log(factor)):
            return eps
    return eps / factor


def put_on(d, basis):
    """The per-share inputs of `d` on the settled count, in place. While no count is settled, today's price has no matching share count or EPS."""
    if "checking" in basis:
        d["shares"], d["eps_fy"], d["share_count_unsettled"] = None, None, basis["checking"]
        d["eps_q"] = [None] * len(d.get("eps_q") or [])
        return
    d["shares"] = basis["sharesCr"]
    for eps_key, profit_key in (("eps_q", "net_profit_q"), ("eps_y", "net_profit_y"), ("eps_y_standalone", "net_profit_y_standalone")):
        eps, profit = d.get(eps_key) or [], d.get(profit_key) or []
        d[eps_key] = [per_new_share(v, profit[i] if len(profit) == len(eps) else None, basis) for i, v in enumerate(eps)]
    d["eps_fy"] = per_new_share(d.get("eps_fy"), d.pop("eps_fy_profit", None), basis)
