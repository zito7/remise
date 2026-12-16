"""Read customs transaction exports (CARM CSV or broker reports) into ImportLine records.

Exports differ between brokers and between the English and French portal, so columns
are matched by name against a list of known synonyms. Unknown columns are ignored.
"""
from __future__ import annotations

import csv
import io
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

COLUMN_SYNONYMS: dict[str, list[str]] = {
    "date": ["release date", "date", "release_date", "accounting date", "transaction date", "import date",
             "date de mainlevee", "date mainlevee", "date d'importation", "date de transaction"],
    "transaction": ["transaction number", "transaction no", "transaction", "cad", "cad number", "entry number",
                    "numero de transaction", "no de transaction", "numero cad"],
    "line": ["line", "line number", "line no", "ligne", "no de ligne"],
    "tariff": ["tariff item", "tariff", "hs code", "hs", "classification", "tariff classification",
               "numero tarifaire", "classement tarifaire", "code sh"],
    "description": ["description", "goods", "goods description", "product", "marchandises", "description des marchandises", "produit"],
    "value": ["value for duty", "vfd", "value", "value for duty cad", "valeur en douane", "valeur"],
    "surtax": ["surtax", "surtax amount", "surtax paid", "surtaxe", "montant de surtaxe", "surtaxe payee"],
    "code": ["special authority", "special authority oic", "oic", "auth code", "authorization code",
             "auth_code", "autorisation speciale", "code d'autorisation", "decret"],
    "origin": ["country of origin", "origin", "country", "pays d'origine", "origine"],
    "end_use": ["end use", "end_use", "use", "usage", "utilisation finale"],
}


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[\s_\-./]+", " ", s.strip().lower()).strip()


_LOOKUP = {_norm(v): k for k, vs in COLUMN_SYNONYMS.items() for v in vs}


def map_columns(headers: list[str]) -> dict[str, int]:
    """Return {field: column index} for every header we recognise."""
    out: dict[str, int] = {}
    for i, h in enumerate(headers):
        key = _LOOKUP.get(_norm(h))
        if key and key not in out:
            out[key] = i
    return out


def parse_money(raw: str | None) -> float:
    """Parse '$1,234.56', '1 234,56 $', '1.234,56', '(12.50)' and similar into a float."""
    if raw is None:
        return 0.0
    s = str(raw).strip().replace(" ", " ").replace(" ", " ")
    if not s:
        return 0.0
    neg = s.startswith("(") and s.endswith(")") or s.startswith("-")
    s = re.sub(r"[^\d,.\s]", "", s).strip()
    s = s.replace(" ", "")
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):      # 1.234,56
            s = s.replace(".", "").replace(",", ".")
        else:                                 # 1,234.56
            s = s.replace(",", "")
    elif "," in s:
        head, _, tail = s.rpartition(",")
        s = head.replace(",", "") + "." + tail if len(tail) in (1, 2) else s.replace(",", "")
    if not s:
        return 0.0
    v = float(s)
    return -v if neg else v


_MONTHS = {m: i + 1 for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}
_MONTHS.update({"janv": 1, "fevr": 2, "mars": 3, "avr": 4, "mai": 5, "juin": 6, "juil": 7, "aout": 8,
                "sept": 9, "oct": 10, "nov": 11, "dec": 12})


def parse_date(raw: str | None) -> date | None:
    """Accept ISO dates (with or without time), YYYY/MM/DD, DD/MM/YYYY and 'Sep 15, 2026'.
    Slashed dates with the day first follow Canadian practice; ISO is preferred."""
    if not raw:
        return None
    s = re.sub(r"\s+", " ", _norm(str(raw)).replace(",", " ")).strip()
    m = re.match(r"^(\d{4})[ -](\d{1,2})[ -](\d{1,2})", s)
    if m:
        return date(int(m[1]), int(m[2]), int(m[3]))
    m = re.match(r"^(\d{1,2}) (\d{1,2}) (\d{4})$", s)
    if m:
        a, b, y = int(m[1]), int(m[2]), int(m[3])
        day, month = (a, b) if a > 12 or b <= 12 else (b, a)
        return date(y, month, day)
    m = re.match(r"^([a-z]+)\.? (\d{1,2}) (\d{4})$", s) or re.match(r"^(\d{1,2}) ([a-z]+)\.? (\d{4})$", s)
    if m:
        a, b, y = m[1], m[2], int(m[3])
        mon, day = (a, b) if a.isalpha() else (b, a)
        mon_n = _MONTHS.get(mon[:4]) or _MONTHS.get(mon[:3])
        if mon_n:
            return date(y, mon_n, int(day))
    try:
        return datetime.fromisoformat(str(raw).strip()).date()
    except ValueError:
        return None


@dataclass
class ImportLine:
    row: int
    date: date | None
    surtax: float
    transaction: str = ""
    line: str = ""
    tariff: str = ""
    description: str = ""
    value: float = 0.0
    code: str = ""
    origin: str = ""
    end_use: str = ""
    problems: list[str] = field(default_factory=list)


END_USE_ALIASES = {
    "production": "production", "manufacturing": "production", "fabrication": "production", "processing": "production",
    "transformation": "production", "input": "production", "intrant": "production",
    "packaging": "packaging", "emballage": "packaging",
    "agriculture": "agriculture", "farm": "agriculture", "agricole": "agriculture",
    "vehicle manufacturing": "vehicle_manufacturing", "vehicle_manufacturing": "vehicle_manufacturing", "auto": "vehicle_manufacturing",
    "aerospace manufacturing": "aerospace_manufacturing", "aerospace_manufacturing": "aerospace_manufacturing", "aerospace": "aerospace_manufacturing",
    "health care": "health_care", "health_care": "health_care", "sold to hospital": "health_care", "sold_to_hospital": "health_care",
    "hospital": "health_care", "sante": "health_care", "soins de sante": "health_care",
    "public safety": "public_safety", "public_safety": "public_safety", "securite publique": "public_safety",
    "resale": "resale", "revente": "resale", "own use": "own_use", "own_use": "own_use", "usage interne": "own_use",
}


def normalise_end_use(raw: str) -> str:
    if not raw:
        return ""
    return END_USE_ALIASES.get(_norm(raw), END_USE_ALIASES.get(raw.strip().lower(), "unknown"))


def _sniff(text: str) -> csv.Dialect | type[csv.excel]:
    try:
        return csv.Sniffer().sniff(text[:4096], delimiters=",;\t")
    except csv.Error:
        return csv.excel


def read_text(text: str) -> tuple[list[ImportLine], dict[str, int]]:
    """Parse CSV text. Returns the lines and the detected column mapping."""
    text = text.lstrip("﻿")
    rows = list(csv.reader(io.StringIO(text), _sniff(text)))
    rows = [r for r in rows if any(c.strip() for c in r)]
    if not rows:
        return [], {}
    cols = map_columns(rows[0])
    if "surtax" not in cols:
        raise ValueError("No surtax column found. Expected a header such as 'Surtax' or 'Surtaxe'.")
    lines: list[ImportLine] = []
    for n, r in enumerate(rows[1:], start=2):
        get = lambda k: r[cols[k]].strip() if k in cols and cols[k] < len(r) else ""  # noqa: E731
        ln = ImportLine(
            row=n, date=parse_date(get("date")), surtax=parse_money(get("surtax")),
            transaction=get("transaction"), line=get("line"), tariff=re.sub(r"\D", "", get("tariff")),
            description=get("description"), value=parse_money(get("value")), code=get("code").upper(),
            origin=get("origin").upper(), end_use=normalise_end_use(get("end_use")),
        )
        if get("date") and ln.date is None:
            ln.problems.append(f"Unreadable date '{get('date')}'")
        if "date" not in cols:
            ln.problems.append("No date column: deadline cannot be checked")
        lines.append(ln)
    return lines, cols


def read_file(path: str | Path) -> tuple[list[ImportLine], dict[str, int]]:
    raw = Path(path).read_bytes()
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return read_text(raw.decode(enc))
        except UnicodeDecodeError:
            continue
    raise ValueError("Could not decode file")
