# US IEEPA refunds

## Why it matters

The US Supreme Court ruled in February 2026 that the IEEPA does not allow tariffs. Importers of record who paid IEEPA duties between February 4, 2025 and February 24, 2026 can get them back. Canadian companies that were the importer of record on their US shipments are included. CFIB estimates that about a third of small Canadian exporters paid these tariffs, and that about 26% of those were the importer of record.

**Who can file:** only the importer of record (IOR) on the entries, or the customs broker that filed those entries for it. If a US customer was the importer of record, that customer has to file, not the Canadian exporter.

## The three refund routes

| Entry status on the day of analysis | Route | Deadline used by Remise |
|---|---|---|
| Unliquidated | CAPE declaration (ACE Portal) | None for CAPE, but file before the entry liquidates |
| Liquidated 0 to 80 days ago | CAPE declaration | Liquidation date + 80 days |
| Liquidated 81 to 180 days ago | Protest | Liquidation date + 180 days |
| Liquidated more than 180 days ago (final) | Court of International Trade action, with a trade lawyer | Feb 4, 2027 (fentanyl tariffs on Canada, Mexico and China) or Apr 5, 2027 (reciprocal tariffs) |

The court dates are conservative two-year limits, counted from the start of each tariff program. A class certification is pending, so a trade lawyer must confirm whether an individual case is needed.

**Later CAPE phases:** entries flagged for reconciliation, entries with antidumping or countervailing duties, active drawback claims or open protests may wait for later CAPE phases or need extra review. Remise lists them but doesn't decide for them.

## How Remise reads the data

**Input:** a CSV export of entry summary lines from the ACE Portal (report ES-003) or from the broker. Headers are matched by name:

| Field | Example headers |
|---|---|
| entry | Entry Number, Entry Summary Number |
| hts | HTS Number (one or several numbers per cell) |
| duty | Line Duty Amount |
| ieepa_duty | IEEPA Duty (used instead of duty when present) |
| liq_date | Liquidation Date |
| liq_status | Liquidation Status |
| importer | Importer Number |
| entry_date | Entry Date |

**Rules:**
- **IEEPA duty** is any duty on HTS Chapter 99 numbers starting with 9903.01 or 9903.02. Section 232 numbers (steel, aluminum, autos, lumber) don't count.
- **Shared lines:** if a line holds an IEEPA number and another HTS number, its duty can't be split. The entry is kept and routed, but its amount isn't counted.
- **Zero duty:** an IEEPA number with zero duty (exception codes such as USMCA-qualifying goods) is not refundable.
- **Fentanyl vs reciprocal:** numbers 9903.01.01 to 9903.01.24 are treated as "fentanyl" tariffs. Everything else is "reciprocal". An entry with both gets the earlier deadline.
- **Checks before filing:**
  - Entry numbers must have 11 letters or digits.
  - The same entry with different importers or liquidation data goes to "check first".
  - So does a status that says unliquidated but has a liquidation date.
  - A liquidation date in the future also goes to "check first".

## CAPE files

Remise writes the files exactly as the CBP Quick Reference Guide describes:

- One column titled `Entry Number`.
- 11-character entry numbers, without dashes.
- No duplicates.
- At most 9,999 entries per file.
- One file per importer number.

Entries already sent in an earlier declaration can be listed so they are left out. CAPE rejects duplicates across declarations.

**Command line:**

```
remise us ace_export.csv --out us-report/ --already-filed filed.csv
```

**Web:** `us.html`.

## Pricing

15% of IEEPA refunds actually received, minimum $500. Court cases are referred to a trade lawyer, who bills separately.

## Sources

- CBP CSMS 68340863, CAPE for IEEPA refunds: https://content.govdelivery.com/accounts/USDHSCBP/bulletins/412cc7f
- CBP CAPE Declarations Quick Reference Guide: https://omb.report/downloads/ace-portal-cape-declarations-u-s-customs-and-border-protection
- BDO, IEEPA tariff refunds FAQ: https://www.bdo.com/insights/tax/ieepa-tariff-refunds-frequently-asked-questions
- CFIB, Canadian refunds for US IEEPA tariffs: https://www.cfib-fcei.ca/en/tools-resources/canadian-refunds-us-ieepa-tariffs
- Wealth Professional, CFIB figures on Canadian exporters: https://www.wealthprofessional.ca/news/industry-news/canadian-exporters-chase-found-money-in-struck-down-us-tariffs/392236
