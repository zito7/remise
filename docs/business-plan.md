# Remise — business plan

## In one paragraph

Canada charges a surtax of 15%, 25% or 50% on many goods imported from the United States. The government also offers relief (remission) for manufacturers, food packagers, farms, and suppliers to health care and public safety. That relief only applies if the right authorization code goes on the customs declaration, or if the importer files a refund claim later. Many small and mid-sized importers never do either. Remise reads an importer's customs export, finds the surtax they could have avoided, and recovers it for a contingency fee of 22% of what comes back.

## The problem, with evidence

- The countertariffs that took effect on September 8, 2026 cover 629 tariff lines and about $27.6B of annual US imports, at rates of 15, 25 or 50 percent (The Hub, Oct 3, 2026).
- Relief exists for set end uses, through the United States Surtax Remission Order (2025) and CBSA Customs Notice 25-19. If the special authorization code is left off, surtax is charged (CBSA Customs Notice 26-26).
- In November 2026, the claim window was extended from two to four years after importation, and some relief was extended to July 1, 2028 (C.H. Robinson advisory, Nov 12, 2026). Even if the tariffs end, there is a four-year back-book of claims.
- Importers can export their transactions from the CARM Client Portal as CSV. Third parties with delegated access can file adjustments.

## Customer

**Who we sell to first:** Quebec and Ontario manufacturers with 10 to 500 employees that import US steel, aluminum, components or packaging. They have no in-house trade compliance team.

**Who buys:** the owner, the CFO or the controller. Their pain is margin lost to tariffs. "Money you already paid, back" is the easiest pitch in B2B.

**Second wave:**
- Distributors that sell to hospitals and public-safety agencies
- Food and beverage packagers
- Farms

## Offer and pricing

| Item | Price |
|---|---|
| Scan (runs in the browser) | Free |
| Recovery of past surtax | 22% of the refund received, minimum $500 |
| Monitoring (monthly check of new imports so the code is used at the border) | $149 to $499 a month, after the first recovery |
| Referral to an accountant or broker partner | 10% of our fee |

A contingency fee removes the main objection, which is cost. The minimum fee keeps very small files worth the time.

## Unit economics (one typical client)

| Assumption | Value |
|---|---|
| Surtax paid per year | $400,000 |
| Share that was eligible but not relieved | 15% |
| Back-claim | $60,000 |
| Our fee at 22% | $13,200 |
| Hours of work (scan, evidence, filing with the broker) | 6 to 10 |
| Broker filing cost passed through or shared | about $1,000 |
| Contribution per client | about $12,000 |

## Market model (yearly, September 2026 surtaxes only)

The model is in `docs/model.py`. Run it with `python docs/model.py`.

| Scenario | Share of surtax actually paid | Share eligible but unclaimed | Market share | Revenue |
|---|---|---|---|---|
| Low | 40% | 10% | 1% | $0.55M |
| Base | 50% | 15% | 3% | $3.4M |
| High | 60% | 20% | 6% | $12.4M |

All three are illustrative and not forecasts. They exclude the earlier steel, aluminum and auto surtaxes, the 2025 back-book and monitoring revenue. Each of those is upside.

## Second product: US IEEPA refunds

The same clients often export to the US. If they were the importer of record, the IEEPA duties they paid between February 2025 and February 2026 are refundable (see `us-ieepa-refunds.md`). Remise sorts every entry into a CAPE declaration, a protest or a court action, and writes the CAPE files. The fee is 15% of refunds received.

The pitch has a real deadline: **February 4, 2027** is the conservative last day to go to court for finally liquidated entries under the Canada fentanyl tariffs. One meeting, two refunds.

## Competition

- **Customs brokers** (GHY, Livingston, Cole, PCB, C.H. Robinson) offer surtax recovery to their own clients. They are busy, they rarely know how goods are used inside the plant, and they don't audit their own work.
- **Big 4 trade practices** serve large companies, at hourly rates.
- **US duty drawback startups** focus on US refunds, not the Canadian surtax.

**Our position:** independent of any broker, small and mid-sized companies first, French and English, a private browser scan, and paid only on results.

## Moat over time

1. Classification data: which tariff items, in which industries, actually get refunded.
2. Accountant and broker referral network.
3. Monitoring contracts that keep clients after the back-book is done.
4. The same engine extends to US duty drawback and to future trade-remedy refunds.

## 90-day plan

| Weeks | Goal |
|---|---|
| 1-2 | Register the business, sign a filing partner (licensed customs broker), get a trade lawyer to review the claim workflow and engagement letter |
| 3-4 | Ten free scans with real CARM exports (friends of friends, Polytechnique alumni, MEQ members) |
| 5-8 | First five signed engagements, first refunds filed |
| 9-12 | First refunds received, two accountant referral partners, monitoring offer live |

## Main risks

See `compliance-and-risk.md`. The three that matter most:

1. **Claims without proper evidence get reassessed.** Answer: lines are marked "needs evidence" until documents are in hand, and a licensed broker files.
2. **Policy changes.** Answer: the four-year back-book survives a tariff truce, and the engine is rule-driven.
3. **Brokers fight back.** Answer: offer brokers a white-label version and a revenue share.

## Sources

- The Hub, "Remission orders blunt Ottawa's new countertariffs on 629 U.S. goods", Oct 3, 2026: https://thehub.ca/2026/10/03/remission-orders-blunt-ottawas-new-countertariffs-on-629-u-s-goods-trade-analysts-say/
- CBSA Customs Notice 25-19: https://www.cbsa-asfc.gc.ca/publications/cn-ad/cn25-19-eng.html
- CBSA Customs Notice 26-26: https://www.cbsa-asfc.gc.ca/publications/cn-ad/cn26-26-eng.html
- C.H. Robinson, Updated Customs Notice 25-19, Nov 12, 2026: https://www.chrobinson.com/en-au/resources/insights-and-advisories/client-advisories/2026q4/11-12-2026-client-advisory-canada-updated-customs-notice-29-19-us-surtax-remission-order-2025/
- CARM transaction export to CSV (Farrow): https://farrow.com/?p=9811
- Delegated adjustments by third parties (GHY): https://www.ghy.com/carm/commercial-accounting-declaration-cad/
