"""Classify each import line: was surtax paid that a remission order would have relieved?

Statuses
--------
recoverable  End use recorded and matches a remission category; no authorization code entered.
review       Probably recoverable but needs evidence (end use inferred from the business profile,
             or surtax charged on goods declared as non-US origin).
relieved     A special authorization code was already entered: nothing to recover.
not_eligible End use does not qualify (resale in same condition, own use) and no schedule matches.
expired      Past the claim window.
no_surtax    No surtax on the line.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import date
from importlib import resources

from .ingest import ImportLine

STATUSES = ["recoverable", "review", "relieved", "not_eligible", "expired", "no_surtax"]


def load_rules() -> dict:
    return json.loads(resources.files("remise.rules").joinpath("remission_rules.json").read_text("utf-8"))


def add_years(d: date, years: int) -> date:
    try:
        return d.replace(year=d.year + years)
    except ValueError:  # 29 February
        return d.replace(year=d.year + years, day=28)


@dataclass
class Finding:
    line: ImportLine
    status: str
    reason: str
    category: str = ""
    code: str = ""
    end_use: str = ""
    end_use_inferred: bool = False
    deadline: date | None = None
    conservative_deadline: date | None = None
    days_left: int | None = None
    urgent: bool = False
    documents: list[str] = field(default_factory=list)

    @property
    def amount(self) -> float:
        return self.line.surtax if self.status in ("recoverable", "review") else 0.0

    def to_dict(self) -> dict:
        d = asdict(self)
        d["line"]["date"] = self.line.date.isoformat() if self.line.date else None
        for k in ("deadline", "conservative_deadline"):
            d[k] = d[k].isoformat() if d[k] else None
        d["amount"] = self.amount
        return d


def _schedule_match(tariff: str, items: list[dict]) -> dict | None:
    best = None
    for it in items:
        p = "".join(ch for ch in str(it.get("tariff", "")) if ch.isdigit())
        if p and tariff.startswith(p) and (best is None or len(p) > len(best["_p"])):
            best = {**it, "_p": p}
    return best


def classify(line: ImportLine, profile: str, rules: dict, today: date | None = None) -> Finding:
    today = today or date.today()
    if line.surtax <= 0:
        return Finding(line, "no_surtax", "No surtax paid on this line.")

    win = rules["claim_window"]
    deadline = add_years(line.date, win["years"]) if line.date else None
    cons = add_years(line.date, win["conservative_years"]) if line.date else None
    days_left = (deadline - today).days if deadline else None
    urgent = bool(cons and (cons - today).days < 90)

    def done(status, reason, **kw):
        return Finding(line, status, reason, deadline=deadline, conservative_deadline=cons,
                       days_left=days_left, urgent=urgent and status in ("recoverable", "review"), **kw)

    if line.code:
        return done("relieved", f"Authorization code {line.code} already entered.")
    if deadline and today > deadline:
        return done("expired", f"Claim window closed on {deadline.isoformat()}.")

    if line.origin and line.origin not in ("US", "USA", "UNITED STATES", "ETATS-UNIS", "E-U"):
        return done("review", f"Surtax charged but origin declared as {line.origin}. The surtax applies to US-origin goods: check the origin and request an adjustment if it is right.",
                    category="origin", documents=["Certificate or statement of origin", "Commercial invoice"])

    sched = _schedule_match(line.tariff, rules.get("tariff_schedules", {}).get("items", [])) if line.tariff else None
    if sched:
        return done("recoverable", f"Tariff item {line.tariff} is listed in {sched.get('schedule', 'a remission schedule')}.",
                    category="schedule", code=sched.get("code", ""), documents=["CAD", "Commercial invoice"])

    prof = rules["profiles"].get(profile, {})
    end_use, inferred = line.end_use, False
    if not end_use or end_use == "unknown":
        end_use, inferred = prof.get("default_end_use", "unknown"), True

    for cat in rules["categories"]:
        if end_use in cat["end_uses"]:
            label = rules["end_uses"].get(end_use, end_use)
            if inferred:
                return done("review", f"No end use recorded. Your business type suggests: {label.lower()}. Confirm with production or sales records.",
                            category=cat["id"], code=cat["code"], end_use=end_use, end_use_inferred=True, documents=cat["documents"])
            if cat.get("date_window_note"):
                return done("review", f"End use qualifies under {cat['section']}, but this category only covers set import windows. {cat['date_window_note']}",
                            category=cat["id"], code=cat["code"], end_use=end_use, documents=cat["documents"])
            return done("recoverable", f"End use qualifies under {cat['section']} ({cat['title'].lower()}), but code {cat['code']} was not entered.",
                        category=cat["id"], code=cat["code"], end_use=end_use, documents=cat["documents"])

    why = {"resale": "Goods resold in the same condition do not qualify.",
           "own_use": "Goods for the business's own use do not qualify unless they are machinery used in production."}
    return done("not_eligible", why.get(end_use, "No remission category matches this end use."), end_use=end_use, end_use_inferred=inferred)


@dataclass
class Analysis:
    findings: list[Finding]
    profile: str
    today: date
    rules_version: str

    def total(self, status: str) -> float:
        return round(sum(f.line.surtax for f in self.findings if f.status == status), 2)

    def count(self, status: str) -> int:
        return sum(1 for f in self.findings if f.status == status)

    @property
    def surtax_paid(self) -> float:
        return round(sum(f.line.surtax for f in self.findings), 2)

    @property
    def potential(self) -> float:
        return round(self.total("recoverable") + self.total("review"), 2)

    def fee(self, rules: dict, amount: float | None = None) -> float:
        amt = self.potential if amount is None else amount
        if amt <= 0:
            return 0.0
        return round(max(rules["fee"]["minimum_fee"], amt * rules["fee"]["contingency_rate"]), 2)

    @property
    def earliest_deadline(self) -> date | None:
        ds = [f.conservative_deadline for f in self.findings if f.status in ("recoverable", "review") and f.conservative_deadline]
        return min(ds) if ds else None

    def summary(self, rules: dict) -> dict:
        return {
            "profile": self.profile,
            "as_of": self.today.isoformat(),
            "rules_version": self.rules_version,
            "lines": len(self.findings),
            "surtax_paid": self.surtax_paid,
            "by_status": {s: {"count": self.count(s), "amount": self.total(s)} for s in STATUSES},
            "potential_recovery": self.potential,
            "fee_if_all_recovered": self.fee(rules),
            "urgent_lines": sum(1 for f in self.findings if f.urgent),
            "earliest_conservative_deadline": self.earliest_deadline.isoformat() if self.earliest_deadline else None,
        }


def analyse(lines: list[ImportLine], profile: str, rules: dict | None = None, today: date | None = None) -> Analysis:
    rules = rules or load_rules()
    if profile not in rules["profiles"]:
        raise ValueError(f"Unknown profile '{profile}'. Choose one of: {', '.join(rules['profiles'])}")
    today = today or date.today()
    return Analysis([classify(l, profile, rules, today) for l in lines], profile, today, rules["version"])
