# Launch checklist

Work through these items in order. Each one is a small step.

## Legal and business setup

- [ ] **Register the business.** In Quebec, register with the Registraire des entreprises (REQ) to get a Quebec enterprise number (NEQ). A sole proprietorship under your own name is the cheapest start; incorporate once revenue is real.
- [ ] **Register for sales tax.** GST/QST registration is required once taxable revenue passes $30,000 over four quarters. Many firms register from day one so they can claim input tax credits.
- [ ] **Sign a filing partner.** You need a licensed customs broker who files the adjustments; Remise prepares the work. Ask 3 or 4 independent brokers in Montreal. Offer a flat fee per filing or 20% of your fee.
- [ ] **Book an hour with a trade lawyer.** Ask two questions: (1) can Remise be paid a contingency fee for preparing claims that a licensed broker files, and (2) is the engagement letter enforceable as written?
- [ ] **Get errors and omissions insurance** once you sign clients.
- [ ] **Write a privacy policy.** Quebec's Law 25 applies to personal information you hold. Name a person in charge of privacy (you), say what you keep and for how long, and keep client files in Canada.

## Product

- [ ] **Load the official list.** Download the Consolidated list of remission on U.S. surtaxes from Finance Canada, save it as CSV (`tariff,code,schedule,description`), and run `remise schedules list.csv --out rules.json`.
- [ ] **Recheck the rules.** Re-read Customs Notice 25-19 and confirm every code and claim window in `remise/rules/remission_rules.json`. Bump `version` whenever the rules change.
- [ ] **Fill in `web/config.js`:** contact email, booking link and partner broker.
- [ ] **Buy a domain** (for example remise.ca or remise-surtaxe.ca) and point GitHub Pages at it.
- [ ] **Test with 3 real exports** from friendly companies. Fix the column names they use in `remise/ingest.py` and `web/engine.js`, then add a test for each.

## Sales

- [ ] **Build a list of 100 target companies.** See `sales-playbook.md`.
- [ ] **Send 20 emails a day for 5 days.**
- [ ] **Approach two accountant partners.**

## After the first client

- [ ] **Track every claim:** filed date, amount, refunded date, refunded amount and fee invoiced.
- [ ] **Offer monitoring** for future imports.
- [ ] **Ask for a referral.**
