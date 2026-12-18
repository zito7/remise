# Remise

**Find the Canadian surtax your business can get back.** · *Récupérez la surtaxe canadienne que votre entreprise peut se faire rembourser.*

Canada charges a surtax of 15% to 50% on many US goods. Relief exists for manufacturers, food packagers, farms, and suppliers to health care and public safety, but only if the right authorization code is on the customs declaration or a refund is claimed afterwards. Remise reads an importer's customs export, flags every line where surtax was paid but relief applied, and builds the claim package.

- **Private:** the web scan runs entirely in the browser. No file is uploaded, and there are no cookies, analytics or third-party scripts or fonts. A strict content security policy is in place, and there are privacy, terms and accessibility pages (Quebec Law 25).
- **Accessible:** every page passes an axe-core WCAG 2.1 AA audit in light and dark mode, on desktop and phone.
- **Bilingual:** French and English.
- **Careful:** lines without a recorded end use are marked "needs evidence", and both the two-year and four-year deadlines are shown.
- **Two refunds, one client:** Canadian surtax on US goods (`app.html`), and US IEEPA tariffs that Canadian importers of record paid (`us.html`).
- **Tested:** 71 Python tests, plus browser parity and fuzz tests. Thousands of random files must give identical results in both engines.

## Try it

- **Website and free scan:** `web/` (published with GitHub Pages)
- **Command line:**

```bash
pip install -e ".[dev]"
remise analyze examples/sample_carm_export.csv --profile manufacturer --out report/
```

This writes `report/remise-report.xlsx` (sheets: Summary, Lines, Adjustments, Documents, Sources), `report/adjustments.csv` and `report/summary.md`.

```
remise us examples/sample_ace_entries.csv --out us-report/   # US IEEPA refunds + CAPE files
remise profiles                              # list business types
remise schedules official_list.csv --out rules.json   # load tariff-item schedules
remise analyze export.csv --profile food --rules rules.json --json
```

## How it decides

1. **Already relieved:** a special authorization code is present.
2. **Expired:** past the four-year claim window.
3. **Needs evidence:** surtax was charged on goods declared as non-US origin.
4. **Recoverable:** the tariff item is on a loaded remission schedule.
5. **Recoverable:** the recorded end use matches a remission category (manufacturing `25-0466C`, health care `25-0466B`, public safety `25-0466A`).
6. **Needs evidence:** no end use was recorded, so the business type's usual end use is assumed and must be proven.
7. **Not eligible:** resale in the same condition, or the business's own use.

Details and accepted column names are in [docs/rules-and-data.md](docs/rules-and-data.md).

## Project layout

```
remise/            Python engine, Excel report and command line
  rules/           remission rules (single source, with official links)
web/               landing page, browser scan, same rules and engine in JavaScript
tests/             pytest suite and tests/js parity tests (node --test)
examples/          sample CARM export
docs/              business plan, revenue model, sales playbook, engagement letter,
                   launch checklist, compliance and risk, roadmap
```

## Run the tests

```bash
pytest
node --test tests/js/parity.test.mjs
```

## Business documents

| Document | What it covers |
|---|---|
| [US IEEPA refunds](docs/us-ieepa-refunds.md) | Routes (CAPE, protest, court), deadlines, CAPE file rules |
| [Business plan](docs/business-plan.md) | Market, pricing, unit economics, competition, 90-day plan |
| [Revenue model](docs/model.py) | Scenario model you can rerun with your own assumptions |
| [Sales playbook](docs/sales-playbook.md) | Target clients, FR/EN emails, call script, objections |
| [Engagement letter](docs/engagement-letter-template.md) | Contingency-fee agreement template |
| [Launch checklist](docs/launch-checklist.md) | Registration, broker partner, lawyer review, first clients |
| [Compliance and risk](docs/compliance-and-risk.md) | What can go wrong and how Remise prevents it |
| [Third-party notices](THIRD_PARTY_NOTICES.md) | Licenses of the fonts and libraries used |

## Important

Remise is not a law firm or a customs broker, and nothing here is legal advice. The rules are a simplified encoding of the United States Surtax Remission Order (2025) and CBSA Customs Notice 25-19. Check the current versions before filing any claim.

© 2026 Joseph Lenz. Tous droits réservés · All rights reserved. Aucune licence n'est accordée : ce code ne peut être copié, modifié ni réutilisé sans autorisation écrite. No license is granted: this code may not be copied, modified or reused without written permission.
