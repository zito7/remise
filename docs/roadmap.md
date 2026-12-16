# Roadmap

## Now (v0.1)

- Rules engine in Python and in the browser, kept identical by tests
- Private browser scan, with adjustment list and full results as CSV, and a printable report
- Command line that writes an Excel claim package
- Bilingual landing page

## Done in v0.2

- US IEEPA refund module: route per entry (CAPE, protest, court), deadlines, CAPE files per importer, a list of entries already filed, and a web page
- Spreadsheet formula injection blocked in every export
- Money, date and delimiter parsing hardened, and checked by fuzz tests across both engines

## Next (first clients)

- [ ] Reasons and document lists in French
- [ ] Load the official tariff-item schedules automatically from Finance Canada's consolidated list
- [ ] Excel (.xlsx) upload in the browser
- [ ] Column-mapping screen for unusual exports
- [ ] Claim tracker: filed, accepted, refunded, fee invoiced

## Later (v0.3+)

- [ ] Monthly monitoring: a client drops each new export and gets the codes to give their broker
- [ ] White-label scan for customs brokers and accounting firms
- [ ] Steel derivative goods surtax and the China surtax remission frameworks
- [ ] US duty drawback for Canadian companies with US entities
- [ ] Direct CARM API connection under delegated access
