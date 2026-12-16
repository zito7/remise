"""US IEEPA duty refunds: find entries that paid IEEPA duties, pick the refund route and build CAPE files.

Routes (by liquidation status on the analysis date)
---------------------------------------------------
cape      Unliquidated, or liquidated 80 days ago or less: list the entry in a CAPE Declaration.
protest   Liquidated 81 to 180 days ago: file a protest before day 180 to keep the refund right.
cit       Liquidated more than 180 days ago (final): refund needs a Court of International Trade
          action; conservative deadlines are Feb 4, 2027 (fentanyl) and Apr 5, 2027 (reciprocal).
review    IEEPA code found but something blocks a clean answer (duty share unknown, conflicting data).
expired   Past every deadline Remise knows about.
no_ieepa  No dutiable IEEPA Chapter 99 number on the entry.
invalid   Entry number is not 11 letters or digits: CAPE would reject it.
"""
from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from importlib import resources
from pathlib import Path

from .ingest import _norm, _sniff, parse_date, parse_money, safe_cell

ROUTES = ["cape", "protest", "cit", "review", "expired", "no_ieepa", "invalid"]
OPEN_ROUTES = ("cape", "protest", "cit", "review")

US_SYNONYMS: dict[str, list[str]] = {
    "entry": ["entry number", "entry summary number", "entry no", "entry", "entry #", "entry num"],
    "entry_date": ["entry date", "entry summary date", "date of entry", "release date"],
    "liq_date": ["liquidation date", "liq date", "liquidated date"],
    "liq_status": ["liquidation status", "liquidation status code", "liq status", "status"],
    "hts": ["hts number", "hts", "htsus", "hts code", "tariff number", "hts numbers", "classification"],
    "duty": ["duty amount", "line duty amount", "duty", "duty paid", "duties"],
    "ieepa_duty": ["ieepa duty", "ieepa amount", "ieepa duty amount"],
    "importer": ["importer number", "importer of record", "importer of record number", "ior number", "ior", "importer"],
    "origin": ["country of origin", "origin", "coo"],
    "description": ["description", "goods", "product", "merchandise description"],
}
_LOOK = {_norm(v): k for k, vs in US_SYNONYMS.items() for v in vs}


def load_us_rules() -> dict:
    return json.loads(resources.files("remise.rules").joinpath("us_ieepa_rules.json").read_text("utf-8"))


def norm_entry(raw: str) -> str:
    return re.sub(r"[^0-9A-Za-z]", "", raw or "").upper()


def hts_tokens(raw: str) -> list[str]:
    """Split a cell like '8483.10.3010; 9903.01.10' into digit strings."""
    return [re.sub(r"\D", "", t) for t in re.split(r"[;,|/\s]+", raw or "") if re.sub(r"\D", "", t)]


def is_ieepa(code: str, rules: dict) -> bool:
    return any(code.startswith(p) for p in rules["ieepa"]["chapter99_prefixes"])


def is_fentanyl(code: str, rules: dict) -> bool:
    lo, hi = rules["ieepa"]["fentanyl_range"]
    return lo <= code[:8] <= hi


@dataclass
class UsLine:
    row: int
    entry_raw: str
    entry_date: date | None
    liq_date: date | None
    liq_status: str
    hts: list[str]
    duty: float | None
    ieepa_duty: float | None
    importer: str
    origin: str
    description: str


@dataclass
class UsEntry:
    entry: str
    entry_raw: str
    rows: list[int] = field(default_factory=list)
    entry_date: date | None = None
    liq_date: date | None = None
    liq_status: str = ""
    importer: str = ""
    origins: list[str] = field(default_factory=list)
    ieepa_codes: list[str] = field(default_factory=list)
    ieepa_duty: float | None = 0.0
    duty_known: bool = True
    problems: list[str] = field(default_factory=list)
    route: str = ""
    program: str = ""
    deadline: date | None = None
    days_left: int | None = None
    urgent: bool = False
    reason: str = ""

    @property
    def amount(self) -> float:
        return round(self.ieepa_duty or 0.0, 2) if self.route in OPEN_ROUTES else 0.0

    def to_dict(self) -> dict:
        d = {k: getattr(self, k) for k in ("entry", "entry_raw", "rows", "liq_status", "importer", "origins", "ieepa_codes",
                                          "ieepa_duty", "duty_known", "problems", "route", "program", "days_left", "urgent", "reason")}
        for k in ("entry_date", "liq_date", "deadline"):
            v = getattr(self, k)
            d[k] = v.isoformat() if v else None
        d["amount"] = self.amount
        return d


def read_us_text(text: str) -> tuple[list[UsLine], dict[str, int]]:
    text = text.lstrip("﻿")
    rows = [r for r in csv.reader(io.StringIO(text), _sniff(text)) if any(c.strip() for c in r)]
    if not rows:
        return [], {}
    cols: dict[str, int] = {}
    for i, h in enumerate(rows[0]):
        k = _LOOK.get(_norm(h))
        if k and k not in cols:
            cols[k] = i
    if "entry" not in cols:
        raise ValueError("No entry number column found. Expected a header such as 'Entry Number' or 'Entry Summary Number'.")
    if "hts" not in cols and "ieepa_duty" not in cols:
        raise ValueError("No HTS column found. Expected a header such as 'HTS Number' so IEEPA Chapter 99 numbers can be detected.")
    out = []
    for n, r in enumerate(rows[1:], start=2):
        g = lambda k: r[cols[k]].strip() if k in cols and cols[k] < len(r) else ""  # noqa: E731
        out.append(UsLine(
            row=n, entry_raw=g("entry"), entry_date=parse_date(g("entry_date")), liq_date=parse_date(g("liq_date")),
            liq_status=g("liq_status"), hts=hts_tokens(g("hts")),
            duty=parse_money(g("duty")) if "duty" in cols and g("duty") else None,
            ieepa_duty=parse_money(g("ieepa_duty")) if "ieepa_duty" in cols and g("ieepa_duty") else None,
            importer=re.sub(r"\s", "", g("importer")).upper(), origin=g("origin").upper(), description=g("description"),
        ))
    return out, cols


def read_us_file(path: str | Path) -> tuple[list[UsLine], dict[str, int]]:
    raw = Path(path).read_bytes()
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return read_us_text(raw.decode(enc))
        except UnicodeDecodeError:
            continue
    return read_us_text(raw.decode("latin-1"))


def _unliquidated(status: str) -> bool | None:
    s = _norm(status)
    if not s:
        return None
    if "unliq" in s or s in ("open", "not liquidated", "pending", "u"):
        return True
    if "liq" in s or "final" in s or s in ("l", "f"):
        return False
    return None


def group_entries(lines: list[UsLine], rules: dict, has_duty: bool, has_ieepa_col: bool) -> list[UsEntry]:
    by: dict[str, UsEntry] = {}
    for ln in lines:
        key = norm_entry(ln.entry_raw) or f"ROW{ln.row}"
        e = by.get(key)
        if e is None:
            e = by[key] = UsEntry(entry=norm_entry(ln.entry_raw), entry_raw=ln.entry_raw)
        e.rows.append(ln.row)
        if ln.entry_date and (e.entry_date is None or ln.entry_date < e.entry_date):
            e.entry_date = ln.entry_date
        for attr, val in (("liq_date", ln.liq_date), ("liq_status", ln.liq_status), ("importer", ln.importer)):
            cur = getattr(e, attr)
            if val and not cur:
                setattr(e, attr, val)
            elif val and cur and val != cur:
                msg = f"Conflicting {attr.replace('_', ' ')} on the same entry ({cur} vs {val})"
                if msg not in e.problems:
                    e.problems.append(msg)
        if ln.origin and ln.origin not in e.origins:
            e.origins.append(ln.origin)
        codes = [c for c in ln.hts if is_ieepa(c, rules)]
        for c in codes:
            if c not in e.ieepa_codes:
                e.ieepa_codes.append(c)
        if has_ieepa_col:
            if ln.ieepa_duty is not None:
                e.ieepa_duty = round((e.ieepa_duty or 0) + ln.ieepa_duty, 2)
        elif codes:
            if not has_duty or ln.duty is None:
                e.duty_known = False
            elif len(codes) == len(ln.hts):  # a line that holds only IEEPA Chapter 99 numbers
                e.ieepa_duty = round((e.ieepa_duty or 0) + ln.duty, 2)
            else:
                e.duty_known = False
                msg = "IEEPA number shares a line with other HTS numbers: the IEEPA part of the duty can't be separated"
                if msg not in e.problems:
                    e.problems.append(msg)
    for e in by.values():
        if not e.duty_known:
            e.ieepa_duty = None
    return list(by.values())


def route_entry(e: UsEntry, rules: dict, today: date) -> UsEntry:
    r, ie = rules["routes"], rules["ieepa"]
    if len(e.entry) != rules["cape_file"]["entry_length"]:
        e.route, e.reason = "invalid", f"Entry number '{e.entry_raw}' is not 11 letters or digits; CAPE would reject it. Check it in ACE."
        return e
    if not e.ieepa_codes and not (e.ieepa_duty or 0) > 0:
        e.route, e.reason = "no_ieepa", "No IEEPA Chapter 99 number (9903.01.xx or 9903.02.xx) on this entry."
        return e
    if e.duty_known and (e.ieepa_duty or 0) <= 0:
        e.route, e.reason = "no_ieepa", "IEEPA number declared but no IEEPA duty paid (exception code, such as USMCA-qualifying goods)."
        return e
    e.program = "fentanyl" if any(is_fentanyl(c, rules) for c in e.ieepa_codes) else "reciprocal"
    start, end = date.fromisoformat(ie["collection_start"]), date.fromisoformat(ie["collection_end"])
    if e.entry_date and not (start <= e.entry_date <= end):
        e.problems.append(f"Entry date {e.entry_date.isoformat()} is outside the IEEPA collection period ({start.isoformat()} to {end.isoformat()})")

    unliq = _unliquidated(e.liq_status)
    if unliq is True and e.liq_date:
        unliq = None
        e.problems.append("Status says unliquidated but a liquidation date is present")
    cit = date.fromisoformat(r["cit_deadline_fentanyl" if e.program == "fentanyl" else "cit_deadline_reciprocal"])
    if unliq is True or (unliq is None and not e.liq_date and not e.liq_status):
        e.route, e.deadline = "cape", None
        e.reason = "Unliquidated: list this entry in a CAPE Declaration. There is no CAPE filing deadline, but file soon so it is refunded before liquidation."
        if not e.liq_status:
            e.problems.append("No liquidation date or status in the file: confirm the entry is unliquidated in ACE")
    elif e.liq_date is None:
        e.route, e.reason = "review", "Marked as liquidated but no liquidation date: get the date from ACE to know the route and deadline."
    else:
        age = (today - e.liq_date).days
        if age < 0:
            e.route, e.reason = "review", f"Liquidation date {e.liq_date.isoformat()} is in the future: check the data."
        elif age <= r["cape_days_after_liquidation"]:
            e.route, e.deadline = "cape", e.liq_date + timedelta(days=r["cape_days_after_liquidation"])
            e.reason = f"Liquidated {age} days ago: still inside the CAPE window. File the CAPE Declaration before {e.deadline.isoformat()}."
        elif age <= r["protest_days_after_liquidation"]:
            e.route, e.deadline = "protest", e.liq_date + timedelta(days=r["protest_days_after_liquidation"])
            e.reason = f"Liquidated {age} days ago: outside the CAPE window. File a protest before {e.deadline.isoformat()} to keep the refund right."
        elif today <= cit:
            e.route, e.deadline = "cit", cit
            e.reason = f"Final liquidation: refund needs a Court of International Trade action before {cit.isoformat()} ({e.program} tariff). Refer to a trade lawyer now."
        else:
            e.route, e.deadline = "expired", cit
            e.reason = f"Final liquidation and the {e.program} limit ({cit.isoformat()}) has passed. Ask a trade lawyer whether a class action still covers it."
    blocking = [p for p in e.problems if p.startswith(("Conflicting", "Status says"))]
    if e.route in ("cape", "protest", "cit") and blocking:
        e.reason = f"Fix before filing ({'; '.join(blocking)}). Likely route: {e.route}. " + e.reason
        e.route = "review"
    if e.route in OPEN_ROUTES and e.ieepa_duty is None:
        e.reason += " The IEEPA duty amount could not be read from the file, so it is not counted in the total."
    if e.deadline:
        e.days_left = (e.deadline - today).days
        e.urgent = e.route in OPEN_ROUTES and e.days_left <= 60
    return e


@dataclass
class UsAnalysis:
    entries: list[UsEntry]
    today: date
    rules_version: str
    columns: dict[str, int]

    def total(self, route: str) -> float:
        return round(sum(e.ieepa_duty or 0 for e in self.entries if e.route == route), 2)

    def count(self, route: str) -> int:
        return sum(1 for e in self.entries if e.route == route)

    @property
    def potential(self) -> float:
        return round(sum(e.amount for e in self.entries), 2)

    def fee(self, rules: dict) -> float:
        p = self.potential
        return round(max(rules["fee"]["minimum_fee"], p * rules["fee"]["contingency_rate"]), 2) if p > 0 else 0.0

    def summary(self, rules: dict) -> dict:
        ds = [e.deadline for e in self.entries if e.route in OPEN_ROUTES and e.deadline]
        return {
            "as_of": self.today.isoformat(), "rules_version": self.rules_version, "entries": len(self.entries),
            "by_route": {r: {"count": self.count(r), "amount": self.total(r)} for r in ROUTES},
            "potential_recovery": self.potential, "fee_if_all_recovered": self.fee(rules),
            "unknown_amount_entries": sum(1 for e in self.entries if e.route in OPEN_ROUTES and e.ieepa_duty is None),
            "urgent_entries": sum(1 for e in self.entries if e.urgent),
            "earliest_deadline": min(ds).isoformat() if ds else None,
            "importers": sorted({e.importer for e in self.entries if e.importer}),
        }


def analyse_us(lines: list[UsLine], cols: dict[str, int], rules: dict | None = None, today: date | None = None) -> UsAnalysis:
    rules = rules or load_us_rules()
    today = today or date.today()
    entries = group_entries(lines, rules, "duty" in cols, "ieepa_duty" in cols)
    return UsAnalysis([route_entry(e, rules, today) for e in entries], today, rules["version"], cols)


def cape_files(a: UsAnalysis, rules: dict, already_filed: set[str] | None = None) -> dict[str, str]:
    """CAPE Declaration CSVs: one per importer of record, at most 9,999 entries each, no duplicates,
    and no entry already filed in an earlier declaration. Returns {file name: content}."""
    cf = rules["cape_file"]
    done = {norm_entry(x) for x in (already_filed or set())}
    by_ior: dict[str, list[str]] = {}
    for e in a.entries:
        if e.route == "cape" and e.entry not in done:
            lst = by_ior.setdefault(e.importer or "UNKNOWN-IOR", [])
            if e.entry not in lst:
                lst.append(e.entry)
    out = {}
    for ior, ents in sorted(by_ior.items()):
        safe = re.sub(r"[^A-Za-z0-9-]", "", ior) or "IOR"
        for i in range(0, len(ents), cf["max_entries"]):
            part = ents[i:i + cf["max_entries"]]
            name = f"cape-{safe}-{i // cf['max_entries'] + 1}.csv"
            out[name] = cf["header"] + "\r\n" + "\r\n".join(part) + "\r\n"
    return out


ROUTE_LABEL = {"cape": "File in CAPE", "protest": "File a protest", "cit": "Court action (lawyer)", "review": "Check first",
               "expired": "Past deadline", "no_ieepa": "No IEEPA duty", "invalid": "Invalid entry number"}


def us_results_csv(a: UsAnalysis) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    w.writerow(["entry_number", "importer", "entry_date", "liquidation_date", "liquidation_status", "ieepa_codes", "ieepa_duty",
                "route", "program", "deadline", "days_left", "urgent", "problems", "reason"])
    for e in a.entries:
        w.writerow([safe_cell(x) for x in [e.entry or e.entry_raw, e.importer, e.entry_date or "", e.liq_date or "", e.liq_status, " ".join(e.ieepa_codes),
                    "" if e.ieepa_duty is None else f"{e.ieepa_duty:.2f}", e.route, e.program, e.deadline or "",
                    "" if e.days_left is None else e.days_left, "yes" if e.urgent else "", " | ".join(e.problems), e.reason]])
    return buf.getvalue()


def us_summary_markdown(a: UsAnalysis, rules: dict, client: str = "") -> str:
    s = a.summary(rules)
    b = s["by_route"]
    m = lambda x: f"US${x:,.2f}"  # noqa: E731
    n = lambda c: f"{c} entr{'y' if c == 1 else 'ies'}"  # noqa: E731
    out = [f"# US IEEPA refund report{' — ' + client if client else ''}", "",
           f"Analysed {n(s['entries'])} on {s['as_of']} (rules {s['rules_version']}).", "",
           f"**Potential IEEPA refunds: {m(s['potential_recovery'])}**", ""]
    for r in ("cape", "protest", "cit", "review", "expired", "no_ieepa", "invalid"):
        out.append(f"- {ROUTE_LABEL[r]}: {m(b[r]['amount'])} ({n(b[r]['count'])})")
    out += ["", f"Fee if everything is recovered: {m(s['fee_if_all_recovered'])}. No refund, no fee."]
    if s["unknown_amount_entries"]:
        out.append(f"{n(s['unknown_amount_entries'])} with an IEEPA number but no readable IEEPA duty: not counted above.")
    if s["earliest_deadline"]:
        out.append(f"Earliest deadline: {s['earliest_deadline']} ({n(s['urgent_entries'])} due within 60 days).")
    if len(s["importers"]) > 1:
        out.append(f"Several importer numbers found ({', '.join(s['importers'])}): one CAPE file is made per importer.")
    out += ["", "Only the importer of record or its authorized customs broker can file.", "", "_" + rules["disclaimer"] + "_", ""]
    return "\n".join(out)
