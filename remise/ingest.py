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
from datetime import date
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
    """Parse '$1,234.56', '1 234,56 $', '1.234,56', '(12.50)' and similar into a float. Never raises.
    The last separator is the decimal mark when one or two digits follow it and it appears only once;
    every other separator is a thousands mark."""
    if raw is None:
        return 0.0
    s = str(raw).strip()
    if not s:
        return 0.0
    neg = (s.startswith("(") and s.endswith(")")) or s.startswith("-")
    s = re.sub(r"[^\d,.]", "", s)
    i = max(s.rfind(","), s.rfind("."))
    if i >= 0 and 1 <= len(s) - i - 1 <= 2 and s.count(s[i]) == 1:
        s = re.sub(r"[,.]", "", s[:i]) + "." + s[i + 1:]
    else:
        s = re.sub(r"[,.]", "", s)
    if not s or s == ".":
        return 0.0
    v = float(s)
    if v >= 1e12:  # no customs line is worth a trillion: this is a misread cell (an HTS number, a date)
        return 0.0
    return -v if neg else v


_MONTHS = {m: i + 1 for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}
_MONTHS.update({"janv": 1, "fevr": 2, "mars": 3, "avr": 4, "mai": 5, "juin": 6, "juil": 7, "aout": 8,
                "sept": 9, "oct": 10, "nov": 11, "dec": 12})


def _ymd(y: int, m: int, d: int) -> date | None:
    if not 1990 <= y <= 2100:
        return None
    try:
        return date(y, m, d)
    except ValueError:
        return None


def parse_date(raw: str | None) -> date | None:
    """Accept ISO dates (with or without time), YYYY/MM/DD, DD/MM/YYYY and 'Sep 15, 2026'.
    Slashed dates with the day first follow Canadian practice; ISO is preferred."""
    if not raw:
        return None
    s = re.sub(r"\s+", " ", _norm(str(raw)).replace(",", " ")).strip()
    m = re.match(r"^(\d{4})[ -](\d{1,2})[ -](\d{1,2})", s)
    if m:
        return _ymd(int(m[1]), int(m[2]), int(m[3]))
    m = re.match(r"^(\d{1,2}) (\d{1,2}) (\d{4})$", s)
    if m:
        a, b, y = int(m[1]), int(m[2]), int(m[3])
        day, month = (a, b) if a > 12 or b <= 12 else (b, a)
        return _ymd(y, month, day)
    m = re.match(r"^([a-z]+)\.? (\d{1,2}) (\d{4})$", s) or re.match(r"^(\d{1,2}) ([a-z]+)\.? (\d{4})$", s)
    if m:
        a, b, y = m[1], m[2], int(m[3])
        mon, day = (a, b) if a.isalpha() else (b, a)
        mon_n = _MONTHS.get(mon[:4]) or _MONTHS.get(mon[:3])
        if mon_n:
            return _ymd(y, mon_n, int(day))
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


def safe_cell(v):
    """Stop spreadsheet formula injection: text that Excel would run as a formula gets a leading apostrophe."""
    if isinstance(v, str) and v and (v[0] in "=+@\t\r" or (v[0] == "-" and not re.match(r"-\d", v))):
        return "'" + v
    return v


def _sniff(text: str) -> type[csv.excel]:
    """Pick the delimiter from the header line only (most frequent of , ; tab; ties go to the comma),
    the same rule the browser engine uses, so both read a file the same way."""
    first = text.split("\n", 1)[0]
    delim = max([",", ";", "\t"], key=lambda d: (first.count(d), d == ","))

    class D(csv.excel):
        delimiter = delim
    return D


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
