"""Command line: `remise analyze export.csv --profile manufacturer --out report/`."""
from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import date
from importlib import resources
from pathlib import Path

from . import __version__
from .engine import analyse, load_rules
from .ingest import read_file
from .report import summary_markdown, write_adjustments_csv, write_xlsx


def _rules(path: str | None) -> dict:
    return json.loads(Path(path).read_text("utf-8")) if path else load_rules()


def cmd_analyze(ns) -> int:
    rules = _rules(ns.rules)
    lines, cols = read_file(ns.file)
    today = date.fromisoformat(ns.today) if ns.today else None
    a = analyse(lines, ns.profile, rules, today)
    if ns.json:
        print(json.dumps({"summary": a.summary(rules), "columns": cols,
                          "findings": [f.to_dict() for f in a.findings]}, indent=2, ensure_ascii=False))
    else:
        print(summary_markdown(a, rules, ns.client))
    if ns.out:
        out = Path(ns.out)
        out.mkdir(parents=True, exist_ok=True)
        write_xlsx(a, rules, out / "remise-report.xlsx", ns.client)
        write_adjustments_csv(a, rules, out / "adjustments.csv")
        (out / "summary.md").write_text(summary_markdown(a, rules, ns.client), "utf-8")
        print(f"Claim package written to {out}/", file=sys.stderr)
    return 0


def cmd_us(ns) -> int:
    from .us import analyse_us, cape_files, load_us_rules, read_us_file, us_results_csv, us_summary_markdown
    rules = load_us_rules()
    lines, cols = read_us_file(ns.file)
    today = date.fromisoformat(ns.today) if ns.today else None
    a = analyse_us(lines, cols, rules, today)
    done = set()
    if ns.already_filed:
        done = {l.strip() for l in Path(ns.already_filed).read_text("utf-8-sig").splitlines()[1:] if l.strip()}
    files = cape_files(a, rules, done)
    if ns.json:
        print(json.dumps({"summary": a.summary(rules), "columns": cols, "entries": [e.to_dict() for e in a.entries],
                          "cape_files": files}, indent=2, ensure_ascii=False))
    else:
        print(us_summary_markdown(a, rules, ns.client))
    if ns.out:
        out = Path(ns.out)
        out.mkdir(parents=True, exist_ok=True)
        for name, content in files.items():
            (out / name).write_text(content, "utf-8", newline="")
        (out / "us-results.csv").write_text(us_results_csv(a), "utf-8", newline="")
        (out / "us-summary.md").write_text(us_summary_markdown(a, rules, ns.client), "utf-8")
        print(f"{len(files)} CAPE file(s) and the results written to {out}/", file=sys.stderr)
    return 0


def cmd_profiles(ns) -> int:
    for k, v in load_rules()["profiles"].items():
        print(f"{k:24} {v['label_en']}")
    return 0


def cmd_schedules(ns) -> int:
    """Merge an official tariff list (CSV: tariff,code,schedule,description) into a copy of the rules."""
    rules = load_rules()
    with open(ns.csv, newline="", encoding="utf-8-sig") as fh:
        items = [{k: (v or "").strip() for k, v in r.items()} for r in csv.DictReader(fh)]
    bad = [i for i in items if not i.get("tariff") or not i.get("code")]
    if bad:
        print(f"{len(bad)} rows lack a tariff or code; they were skipped.", file=sys.stderr)
    rules["tariff_schedules"]["items"] = [i for i in items if i.get("tariff") and i.get("code")]
    Path(ns.out).write_text(json.dumps(rules, indent=2, ensure_ascii=False), "utf-8")
    print(f"Wrote {len(rules['tariff_schedules']['items'])} tariff items to {ns.out}. Use it with --rules {ns.out}.")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="remise", description="Find Canadian surtax you can get back.")
    p.add_argument("--version", action="version", version=f"remise {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("analyze", help="Analyse a customs transaction export")
    a.add_argument("file")
    a.add_argument("--profile", required=True, help="Business type (see `remise profiles`)")
    a.add_argument("--out", help="Folder for the claim package")
    a.add_argument("--client", default="", help="Client name for the report")
    a.add_argument("--rules", help="Rules file (default: bundled)")
    a.add_argument("--today", help="Analysis date YYYY-MM-DD (default: today)")
    a.add_argument("--json", action="store_true", help="Print JSON instead of the summary")
    a.set_defaults(fn=cmd_analyze)
    u = sub.add_parser("us", help="Find US IEEPA duty refunds in an ACE entry export and build CAPE files")
    u.add_argument("file")
    u.add_argument("--out", help="Folder for CAPE files and results")
    u.add_argument("--client", default="")
    u.add_argument("--already-filed", help="CSV of entry numbers already sent in earlier CAPE declarations (header row first)")
    u.add_argument("--today", help="Analysis date YYYY-MM-DD (default: today)")
    u.add_argument("--json", action="store_true")
    u.set_defaults(fn=cmd_us)
    sub.add_parser("profiles", help="List business profiles").set_defaults(fn=cmd_profiles)
    s = sub.add_parser("schedules", help="Load an official tariff-item list into a rules file")
    s.add_argument("csv")
    s.add_argument("--out", default="rules.json")
    s.set_defaults(fn=cmd_schedules)
    ns = p.parse_args(argv)
    try:
        return ns.fn(ns)
    except (ValueError, FileNotFoundError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
