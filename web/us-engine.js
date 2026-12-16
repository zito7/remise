/* US IEEPA refund engine for the browser: a port of remise/us.py. Needs engine.js (Remise.parseMoney, Remise.parseDate).
   tests/js/parity.test.mjs checks it matches the Python engine. */
(function (root) {
  'use strict';
  const R = root.Remise || (typeof require !== 'undefined' ? require('./engine.js') : null);
  const norm = s => String(s).normalize('NFKD').replace(/[̀-ͯ]/g, '').replace(/[^\x00-\x7f]/g, '').trim().toLowerCase().replace(/[\s_\-./]+/g, ' ').trim();
  const SYN = {
    entry: ['entry number', 'entry summary number', 'entry no', 'entry', 'entry #', 'entry num'],
    entry_date: ['entry date', 'entry summary date', 'date of entry', 'release date'],
    liq_date: ['liquidation date', 'liq date', 'liquidated date'],
    liq_status: ['liquidation status', 'liquidation status code', 'liq status', 'status'],
    hts: ['hts number', 'hts', 'htsus', 'hts code', 'tariff number', 'hts numbers', 'classification'],
    duty: ['duty amount', 'line duty amount', 'duty', 'duty paid', 'duties'],
    ieepa_duty: ['ieepa duty', 'ieepa amount', 'ieepa duty amount'],
    importer: ['importer number', 'importer of record', 'importer of record number', 'ior number', 'ior', 'importer'],
    origin: ['country of origin', 'origin', 'coo'],
    description: ['description', 'goods', 'product', 'merchandise description']
  };
  const LOOK = {};
  for (const k in SYN) for (const v of SYN[k]) LOOK[norm(v)] = k;
  const ROUTES = ['cape', 'protest', 'cit', 'review', 'expired', 'no_ieepa', 'invalid'];
  const OPEN = ['cape', 'protest', 'cit', 'review'];
  const normEntry = s => String(s || '').replace(/[^0-9A-Za-z]/g, '').toUpperCase();
  const htsTokens = s => String(s || '').split(/[;,|/\s]+/).map(t => t.replace(/\D/g, '')).filter(Boolean);
  const isIeepa = (c, r) => r.ieepa.chapter99_prefixes.some(p => c.startsWith(p));
  const isFent = (c, r) => { const [lo, hi] = r.ieepa.fentanyl_range; const k = c.slice(0, 8); return lo <= k && k <= hi; };
  const r2 = x => Math.round(x * 100) / 100;
  const days = (a, b) => Math.round((Date.parse(b) - Date.parse(a)) / 864e5);
  const addDays = (d, n) => new Date(Date.parse(d) + n * 864e5).toISOString().slice(0, 10);

  function splitCSV(text) { return R._splitCSV(text); }

  function readText(text) {
    const rows = splitCSV(text);
    if (!rows.length) return { lines: [], cols: {} };
    const cols = {};
    rows[0].forEach((h, i) => { const k = LOOK[norm(h)]; if (k && !(k in cols)) cols[k] = i; });
    if (!('entry' in cols)) throw new Error("No entry number column found. Expected a header such as 'Entry Number' or 'Entry Summary Number'.");
    if (!('hts' in cols) && !('ieepa_duty' in cols)) throw new Error("No HTS column found. Expected a header such as 'HTS Number' so IEEPA Chapter 99 numbers can be detected.");
    const lines = rows.slice(1).map((r, i) => {
      const g = k => (k in cols && cols[k] < r.length) ? r[cols[k]].trim() : '';
      return { row: i + 2, entry_raw: g('entry'), entry_date: R.parseDate(g('entry_date')), liq_date: R.parseDate(g('liq_date')), liq_status: g('liq_status'),
        hts: htsTokens(g('hts')), duty: ('duty' in cols && g('duty')) ? R.parseMoney(g('duty')) : null,
        ieepa_duty: ('ieepa_duty' in cols && g('ieepa_duty')) ? R.parseMoney(g('ieepa_duty')) : null,
        importer: g('importer').replace(/\s/g, '').toUpperCase(), origin: g('origin').toUpperCase(), description: g('description') };
    });
    return { lines, cols };
  }

  function unliq(status) {
    const s = norm(status);
    if (!s) return null;
    if (s.includes('unliq') || ['open', 'not liquidated', 'pending', 'u'].includes(s)) return true;
    if (s.includes('liq') || s.includes('final') || ['l', 'f'].includes(s)) return false;
    return null;
  }

  function group(lines, rules, hasDuty, hasIeepaCol) {
    const by = new Map();
    for (const ln of lines) {
      const key = normEntry(ln.entry_raw) || 'ROW' + ln.row;
      let e = by.get(key);
      if (!e) { e = { entry: normEntry(ln.entry_raw), entry_raw: ln.entry_raw, rows: [], entry_date: null, liq_date: null, liq_status: '', importer: '', origins: [],
        ieepa_codes: [], ieepa_duty: 0, duty_known: true, problems: [], route: '', program: '', deadline: null, days_left: null, urgent: false, reason: '' }; by.set(key, e); }
      e.rows.push(ln.row);
      if (ln.entry_date && (!e.entry_date || ln.entry_date < e.entry_date)) e.entry_date = ln.entry_date;
      for (const [attr, val] of [['liq_date', ln.liq_date], ['liq_status', ln.liq_status], ['importer', ln.importer]]) {
        const cur = e[attr];
        if (val && !cur) e[attr] = val;
        else if (val && cur && val !== cur) { const m = `Conflicting ${attr.replace('_', ' ')} on the same entry (${cur} vs ${val})`; if (!e.problems.includes(m)) e.problems.push(m); }
      }
      if (ln.origin && !e.origins.includes(ln.origin)) e.origins.push(ln.origin);
      const codes = ln.hts.filter(c => isIeepa(c, rules));
      for (const c of codes) if (!e.ieepa_codes.includes(c)) e.ieepa_codes.push(c);
      if (hasIeepaCol) { if (ln.ieepa_duty !== null) e.ieepa_duty = r2((e.ieepa_duty || 0) + ln.ieepa_duty); }
      else if (codes.length) {
        if (!hasDuty || ln.duty === null) e.duty_known = false;
        else if (codes.length === ln.hts.length) e.ieepa_duty = r2((e.ieepa_duty || 0) + ln.duty);
        else { e.duty_known = false; const m = "IEEPA number shares a line with other HTS numbers: the IEEPA part of the duty can't be separated"; if (!e.problems.includes(m)) e.problems.push(m); }
      }
    }
    const out = [...by.values()];
    for (const e of out) if (!e.duty_known) e.ieepa_duty = null;
    return out;
  }

  function route(e, rules, today) {
    const r = rules.routes, ie = rules.ieepa;
    if (e.entry.length !== rules.cape_file.entry_length) { e.route = 'invalid'; e.reason = `Entry number '${e.entry_raw}' is not 11 letters or digits; CAPE would reject it. Check it in ACE.`; return e; }
    if (!e.ieepa_codes.length && !((e.ieepa_duty || 0) > 0)) { e.route = 'no_ieepa'; e.reason = 'No IEEPA Chapter 99 number (9903.01.xx or 9903.02.xx) on this entry.'; return e; }
    if (e.duty_known && (e.ieepa_duty || 0) <= 0) { e.route = 'no_ieepa'; e.reason = 'IEEPA number declared but no IEEPA duty paid (exception code, such as USMCA-qualifying goods).'; return e; }
    e.program = e.ieepa_codes.some(c => isFent(c, rules)) ? 'fentanyl' : 'reciprocal';
    if (e.entry_date && !(ie.collection_start <= e.entry_date && e.entry_date <= ie.collection_end))
      e.problems.push(`Entry date ${e.entry_date} is outside the IEEPA collection period (${ie.collection_start} to ${ie.collection_end})`);
    let u = unliq(e.liq_status);
    if (u === true && e.liq_date) { u = null; e.problems.push('Status says unliquidated but a liquidation date is present'); }
    const cit = e.program === 'fentanyl' ? r.cit_deadline_fentanyl : r.cit_deadline_reciprocal;
    if (u === true || (u === null && !e.liq_date && !e.liq_status)) {
      e.route = 'cape'; e.deadline = null;
      e.reason = 'Unliquidated: list this entry in a CAPE Declaration. There is no CAPE filing deadline, but file soon so it is refunded before liquidation.';
      if (!e.liq_status) e.problems.push('No liquidation date or status in the file: confirm the entry is unliquidated in ACE');
    } else if (!e.liq_date) {
      e.route = 'review'; e.reason = 'Marked as liquidated but no liquidation date: get the date from ACE to know the route and deadline.';
    } else {
      const age = days(e.liq_date, today);
      if (age < 0) { e.route = 'review'; e.reason = `Liquidation date ${e.liq_date} is in the future: check the data.`; }
      else if (age <= r.cape_days_after_liquidation) { e.route = 'cape'; e.deadline = addDays(e.liq_date, r.cape_days_after_liquidation); e.reason = `Liquidated ${age} days ago: still inside the CAPE window. File the CAPE Declaration before ${e.deadline}.`; }
      else if (age <= r.protest_days_after_liquidation) { e.route = 'protest'; e.deadline = addDays(e.liq_date, r.protest_days_after_liquidation); e.reason = `Liquidated ${age} days ago: outside the CAPE window. File a protest before ${e.deadline} to keep the refund right.`; }
      else if (today <= cit) { e.route = 'cit'; e.deadline = cit; e.reason = `Final liquidation: refund needs a Court of International Trade action before ${cit} (${e.program} tariff). Refer to a trade lawyer now.`; }
      else { e.route = 'expired'; e.deadline = cit; e.reason = `Final liquidation and the ${e.program} limit (${cit}) has passed. Ask a trade lawyer whether a class action still covers it.`; }
    }
    const blocking = e.problems.filter(p => p.startsWith('Conflicting') || p.startsWith('Status says'));
    if (['cape', 'protest', 'cit'].includes(e.route) && blocking.length) { e.reason = `Fix before filing (${blocking.join('; ')}). Likely route: ${e.route}. ` + e.reason; e.route = 'review'; }
    if (OPEN.includes(e.route) && e.ieepa_duty === null) e.reason += ' The IEEPA duty amount could not be read from the file, so it is not counted in the total.';
    if (e.deadline) { e.days_left = days(today, e.deadline); e.urgent = OPEN.includes(e.route) && e.days_left <= 60; }
    return e;
  }

  function analyse(lines, cols, rules, today) {
    today = today || new Date().toLocaleDateString('en-CA');
    const entries = group(lines, rules, 'duty' in cols, 'ieepa_duty' in cols).map(e => route(e, rules, today));
    for (const e of entries) e.amount = OPEN.includes(e.route) ? r2(e.ieepa_duty || 0) : 0;
    const by = {};
    for (const rt of ROUTES) { const es = entries.filter(e => e.route === rt); by[rt] = { count: es.length, amount: r2(es.reduce((a, e) => a + (e.ieepa_duty || 0), 0)) }; }
    const potential = r2(entries.reduce((a, e) => a + e.amount, 0));
    const fee = potential > 0 ? r2(Math.max(rules.fee.minimum_fee, potential * rules.fee.contingency_rate)) : 0;
    const ds = entries.filter(e => OPEN.includes(e.route) && e.deadline).map(e => e.deadline).sort();
    return { entries, summary: { as_of: today, rules_version: rules.version, entries: entries.length, by_route: by, potential_recovery: potential, fee_if_all_recovered: fee,
      unknown_amount_entries: entries.filter(e => OPEN.includes(e.route) && e.ieepa_duty === null).length, urgent_entries: entries.filter(e => e.urgent).length,
      earliest_deadline: ds[0] || null, importers: [...new Set(entries.map(e => e.importer).filter(Boolean))].sort() } };
  }

  function capeFiles(a, rules, alreadyFiled) {
    const cf = rules.cape_file, done = new Set([...(alreadyFiled || [])].map(normEntry)), by = new Map();
    for (const e of a.entries) if (e.route === 'cape' && !done.has(e.entry)) {
      const k = e.importer || 'UNKNOWN-IOR'; if (!by.has(k)) by.set(k, []);
      const l = by.get(k); if (!l.includes(e.entry)) l.push(e.entry);
    }
    const out = {};
    for (const ior of [...by.keys()].sort()) {
      const ents = by.get(ior), safe = ior.replace(/[^A-Za-z0-9-]/g, '') || 'IOR';
      for (let i = 0; i < ents.length; i += cf.max_entries)
        out[`cape-${safe}-${i / cf.max_entries + 1}.csv`] = cf.header + '\r\n' + ents.slice(i, i + cf.max_entries).join('\r\n') + '\r\n';
    }
    return out;
  }

  const api = { readText, analyse, capeFiles, normEntry, htsTokens, ROUTES };
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.RemiseUS = api;
})(typeof window !== 'undefined' ? window : globalThis);
