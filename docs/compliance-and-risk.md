# Compliance and risk

| Risk | What could happen | How Remise handles it |
|---|---|---|
| Wrong or unsupported claim | CBSA reassesses the claim and adds interest and penalties | Lines without a recorded end use are marked "needs evidence" and are never counted as sure. Every line lists the documents to keep. Filing goes through a licensed broker. |
| Acting as an unlicensed customs broker | Regulatory problem | Remise prepares and coordinates; a licensed broker files. Confirm the setup with a trade lawyer before the first client. |
| Rules change | Wrong code or deadline | Rules live in one JSON file with sources and a version number, and tests fail if the web and Python copies differ. Re-read Customs Notice 25-19 at every amendment in the Canada Gazette. |
| Two-year vs four-year window | Missing a deadline | The report shows both dates and treats the two-year date as urgent until the four-year rule is confirmed for that category. |
| Tariffs end (trade truce) | New business slows | Up to four years of past imports remain claimable. The engine extends to US duty drawback and future trade remedies. |
| Client data leak | Privacy breach, loss of trust | The scan runs in the browser. Store client files encrypted, in Canada, and delete them on schedule (Quebec Law 25). |
| Client doesn't pay the fee | Lost revenue | The engagement letter makes the fee due within 30 days of the refund. Ask for a CARM delegated view so you can see refunds land. |
| Broker pushback | Lost referrals | Offer brokers a white-label scan and a revenue share. |

| US filing by the wrong party | Rejected claim | Only the importer of record or its broker files; the scan says so, and the sales script asks who the importer was |
| US court deadline missed | Refund lost on finally liquidated entries | Remise flags the conservative Feb 4 and Apr 5, 2027 dates as urgent and refers those entries to a trade lawyer |
| Malicious spreadsheet cells | A formula runs when a report is opened | Every exported cell that starts with =, +, @ or - (other than a number) gets a leading apostrophe |

## What the tool must never do

- Count a line as recoverable without a recorded end use.
- Hide the two-year date.
- Promise an amount. Every page says "potentially" and "estimate".

## Security checklist (what an attacker tries)

`tests/security/test_attacks.py` checks these in headless Chrome on every push.

| Attack | Status |
|---|---|
| Typing /admin, or guessing hidden pages | No admin area. /admin, /.env, /.git, /api all return 404. |
| Changing an ID in the URL | No accounts and no IDs, so there is nothing to change. |
| Finding an API key in the browser | No keys. A test scans every published file, and the git history was checked. |
| Editing a price, ordering -1 items, faking a payment, reusing a coupon | No checkout. The fee calculator only displays numbers, and it ignores negative, huge or invalid ones. |
| Making yourself admin at signup, guessing a login code | No signup, no login. |
| A script in a field (XSS) | Every value is escaped, and the tests try five payloads in every CSV field. The content security policy allows scripts from the site's own files only, so injected scripts can't run. |
| Prompt injection | No AI in the product. |
| Uploading a fake photo such as selfie.jpg.php | Files are only read as text in the browser and never uploaded. Files over 50 MB are refused. |
| A .env file in Git | None in the history. `.gitignore` blocks .env, keys and secrets. |
| Querying the database | No database. |

**One limit:** GitHub Pages can't send a header that stops other sites from framing the pages (clickjacking). The pages have no actions worth hijacking. Moving to Netlify or Cloudflare would allow that header.
