# Rules and data format

## Where the rules live

`remise/rules/remission_rules.json` is the single source. `web/rules.json` must be an identical copy; `tests/test_engine.py` fails if they differ. After editing, run:

```
cp remise/rules/remission_rules.json web/rules.json
```

### Fields

| Field | What it holds |
|---|---|
| `claim_window.years` / `conservative_years` | Four-year rule (November 2026 update) and the older two-year rule |
| `adjustment.reason_code_refund` | `R2-74-1-GR-53`, the reason code for refund adjustments (Customs Notice 25-19, paragraph 53) |
| `categories` | End-use based remission: sections 1, 2, 3 and 3.1 of the Order, with their special authority codes `25-0466A`, `B`, `C` and `S01` |
| `profiles` | Business types, and the end use assumed when a line doesn't record one |
| `tariff_schedules.items` | Tariff-item based remission (Schedules 1 to 4.1). Empty by default; load it from the official list with `remise schedules` |

### How a line is judged, in order

1. **No surtax:** skipped.
2. **Authorization code already entered:** already relieved.
3. **Past the four-year window:** expired.
4. **Origin declared as non-US but surtax charged:** needs evidence.
5. **Tariff item on a loaded schedule:** recoverable, with that schedule's code.
6. **End use recorded and it matches a category:** recoverable. Section 3.1 is the exception and needs evidence because of its import windows.
7. **No end use recorded:** the profile's default end use is assumed, and the line needs evidence.
8. **Otherwise:** not eligible.

## Accepted CSV columns

Headers are matched in English or French. Accents, case and punctuation don't matter. Only a surtax column is required.

| Field | Example headers |
|---|---|
| date | Release Date, Date de mainlevée, Accounting Date |
| transaction | Transaction Number, CAD, Numéro de transaction |
| line | Line, Ligne |
| tariff | Tariff Item, HS Code, Numéro tarifaire |
| description | Description, Goods, Marchandises |
| value | Value for Duty, VFD, Valeur en douane |
| surtax | Surtax, Surtaxe, Surtax Amount |
| code | Special Authority, OIC, Autorisation spéciale |
| origin | Country of Origin, Pays d'origine |
| end_use | End Use, Usage, Utilisation finale |

**Formats handled:**
- Commas, semicolons or tabs as separators
- UTF-8 or Windows-1252 text
- Amounts like `$1,234.56`, `1 234,56 $` and `(12.50)`
- Dates like `2026-09-15`, `15/09/2026` and `Sep 15, 2026`

**Accepted end-use values (EN/FR):**
- production / fabrication
- packaging / emballage
- agriculture
- vehicle manufacturing
- aerospace manufacturing
- health care / sold to hospital / santé
- public safety / sécurité publique
- resale / revente
- own use / usage interne

**Adding a new column name:** add it to `COLUMN_SYNONYMS` in `remise/ingest.py` and to `SYN` in `web/engine.js`, then add a test.
