/* Remise engine for the browser. A line-for-line port of remise/ingest.py and remise/engine.py.
   tests/js/engine.test.mjs checks it gives the same result as the Python engine on the sample file. */
(function (root) {
  'use strict';
  const SYN = {
    date: ['release date', 'date', 'release_date', 'accounting date', 'transaction date', 'import date', 'date de mainlevee', 'date mainlevee', "date d'importation", 'date de transaction'],
    transaction: ['transaction number', 'transaction no', 'transaction', 'cad', 'cad number', 'entry number', 'numero de transaction', 'no de transaction', 'numero cad'],
    line: ['line', 'line number', 'line no', 'ligne', 'no de ligne'],
    tariff: ['tariff item', 'tariff', 'hs code', 'hs', 'classification', 'tariff classification', 'numero tarifaire', 'classement tarifaire', 'code sh'],
    description: ['description', 'goods', 'goods description', 'product', 'marchandises', 'description des marchandises', 'produit'],
    value: ['value for duty', 'vfd', 'value', 'value for duty cad', 'valeur en douane', 'valeur'],
    surtax: ['surtax', 'surtax amount', 'surtax paid', 'surtaxe', 'montant de surtaxe', 'surtaxe payee'],
    code: ['special authority', 'special authority oic', 'oic', 'auth code', 'authorization code', 'auth_code', 'autorisation speciale', "code d'autorisation", 'decret'],
    origin: ['country of origin', 'origin', 'country', "pays d'origine", 'origine'],
    end_use: ['end use', 'end_use', 'use', 'usage', 'utilisation finale']
  };
  const norm = s => String(s).normalize('NFKD').replace(/[̀-ͯ]/g, '').replace(/[^\x00-\x7f]/g, '').trim().toLowerCase().replace(/[\s_\-./]+/g, ' ').trim();
  const LOOK = {};
  for (const k in SYN) for (const v of SYN[k]) LOOK[norm(v)] = k;

  function mapColumns(headers) {
    const out = {};
    headers.forEach((h, i) => { const k = LOOK[norm(h)]; if (k && !(k in out)) out[k] = i; });
    return out;
  }

  function parseMoney(raw) {
    if (raw == null) return 0;
    let s = String(raw).trim();
    if (!s) return 0;
    const neg = (s.startsWith('(') && s.endsWith(')')) || s.startsWith('-');
    s = s.replace(/[^\d,.]/g, '');
    const i = Math.max(s.lastIndexOf(','), s.lastIndexOf('.'));
    const tail = i >= 0 ? s.length - i - 1 : 0;
    if (i >= 0 && tail >= 1 && tail <= 2 && s.split(s[i]).length === 2) s = s.slice(0, i).replace(/[,.]/g, '') + '.' + s.slice(i + 1);
    else s = s.replace(/[,.]/g, '');
    if (!s || s === '.') return 0;
    const v = parseFloat(s);
    if (v >= 1e12) return 0; // a misread cell (an HTS number, a date), not an amount
    return neg ? -v : v;
  }

  const MONTHS = { jan: 1, feb: 2, mar: 3, apr: 4, may: 5, jun: 6, jul: 7, aug: 8, sep: 9, oct: 10, nov: 11, dec: 12,
    janv: 1, fevr: 2, mars: 3, avr: 4, mai: 5, juin: 6, juil: 7, aout: 8, sept: 9 };
  const ymd = (y, m, d) => { if (y < 1990 || y > 2100 || m < 1 || m > 12 || d < 1) return null; const t = new Date(Date.UTC(y, m - 1, d)); return t.getUTCMonth() === m - 1 ? iso(t) : null; };
  const iso = t => t.toISOString().slice(0, 10);

  function parseDate(raw) {
    if (!raw) return null;
    const s = norm(raw).replace(/,/g, ' ').replace(/\s+/g, ' ').trim();
    let m = s.match(/^(\d{4})[ -](\d{1,2})[ -](\d{1,2})/);
    if (m) return ymd(+m[1], +m[2], +m[3]);
    m = s.match(/^(\d{1,2}) (\d{1,2}) (\d{4})$/);
    if (m) { const a = +m[1], b = +m[2]; const [d, mo] = (a > 12 || b <= 12) ? [a, b] : [b, a]; return ymd(+m[3], mo, d); }
    m = s.match(/^([a-z]+)\.? (\d{1,2}) (\d{4})$/) || s.match(/^(\d{1,2}) ([a-z]+)\.? (\d{4})$/);
    if (m) {
      const [mon, day] = /^[a-z]+$/.test(m[1]) ? [m[1], m[2]] : [m[2], m[1]];
      const n = MONTHS[mon.slice(0, 4)] || MONTHS[mon.slice(0, 3)];
      if (n) return ymd(+m[3], n, +day);
    }
    return null;
  }

  const EU = { production: 'production', manufacturing: 'production', fabrication: 'production', processing: 'production', transformation: 'production',
    input: 'production', intrant: 'production', packaging: 'packaging', emballage: 'packaging', agriculture: 'agriculture', farm: 'agriculture', agricole: 'agriculture',
    'vehicle manufacturing': 'vehicle_manufacturing', auto: 'vehicle_manufacturing', 'aerospace manufacturing': 'aerospace_manufacturing', aerospace: 'aerospace_manufacturing',
    'health care': 'health_care', 'sold to hospital': 'health_care', hospital: 'health_care', sante: 'health_care', 'soins de sante': 'health_care',
    'public safety': 'public_safety', 'securite publique': 'public_safety', resale: 'resale', revente: 'resale', 'own use': 'own_use', 'usage interne': 'own_use' };
  const normEndUse = raw => raw ? (EU[norm(raw)] || 'unknown') : '';

  function splitCSV(text) {
    text = text.replace(/^﻿/, '');
    const first = text.split(/\r?\n/)[0] || '';
    const delim = [',', ';', '\t'].reduce((best, d) => (first.split(d).length > first.split(best).length ? d : best), ',');
    const rows = []; let row = [], cell = '', q = false;
    for (let i = 0; i < text.length; i++) {
      const c = text[i];
      if (q) { if (c === '"') { if (text[i + 1] === '"') { cell += '"'; i++; } else q = false; } else cell += c; }
      else if (c === '"') q = true;
      else if (c === delim) { row.push(cell); cell = ''; }
      else if (c === '\n' || c === '\r') { if (c === '\r' && text[i + 1] === '\n') i++; row.push(cell); rows.push(row); row = []; cell = ''; }
      else cell += c;
    }
    if (cell || row.length) { row.push(cell); rows.push(row); }
    return rows.filter(r => r.some(c => c.trim()));
  }

  function readText(text) {
    const rows = splitCSV(text);
    if (!rows.length) return { lines: [], cols: {} };
    const cols = mapColumns(rows[0]);
    if (!('surtax' in cols)) throw new Error("No surtax column found. Expected a header such as 'Surtax' or 'Surtaxe'.");
    const lines = rows.slice(1).map((r, i) => {
      const g = k => (k in cols && cols[k] < r.length) ? r[cols[k]].trim() : '';
      const l = { row: i + 2, date: parseDate(g('date')), surtax: parseMoney(g('surtax')), transaction: g('transaction'), line: g('line'),
        tariff: g('tariff').replace(/\D/g, ''), description: g('description'), value: parseMoney(g('value')), code: g('code').toUpperCase(),
        origin: g('origin').toUpperCase(), end_use: normEndUse(g('end_use')), problems: [] };
      if (g('date') && !l.date) l.problems.push(`Unreadable date '${g('date')}'`);
      if (!('date' in cols)) l.problems.push('No date column: deadline cannot be checked');
      return l;
    });
    return { lines, cols };
  }

  const addYears = (d, y) => { const [a, b, c] = d.split('-').map(Number); return ymd(a + y, b, c) || ymd(a + y, b, 28); };
  const days = (a, b) => Math.round((Date.parse(b) - Date.parse(a)) / 864e5);
  const US = ['US', 'USA', 'UNITED STATES', 'ETATS-UNIS', 'E-U'];

  function classify(line, profile, rules, today) {
    if (line.surtax <= 0) return { line, status: 'no_surtax', reason: 'No surtax paid on this line.', category: '', code: '', end_use: '', end_use_inferred: false, documents: [], deadline: null, conservative_deadline: null, days_left: null, urgent: false };
    const w = rules.claim_window;
    const deadline = line.date ? addYears(line.date, w.years) : null;
    const cons = line.date ? addYears(line.date, w.conservative_years) : null;
    const daysLeft = deadline ? days(today, deadline) : null;
    const urg = !!(cons && days(today, cons) < 90);
    const done = (status, reason, kw = {}) => Object.assign({ line, status, reason, category: '', code: '', end_use: '', end_use_inferred: false, documents: [],
      deadline, conservative_deadline: cons, days_left: daysLeft, urgent: urg && (status === 'recoverable' || status === 'review') }, kw);
    if (line.code) return done('relieved', `Authorization code ${line.code} already entered.`);
    if (deadline && today > deadline) return done('expired', `Claim window closed on ${deadline}.`);
    if (line.origin && !US.includes(line.origin)) return done('review', `Surtax charged but origin declared as ${line.origin}. The surtax applies to US-origin goods: check the origin and request an adjustment if it is right.`,
      { category: 'origin', documents: ['Certificate or statement of origin', 'Commercial invoice'] });
    const items = (rules.tariff_schedules || {}).items || [];
    let best = null;
    if (line.tariff) for (const it of items) { const p = String(it.tariff || '').replace(/\D/g, ''); if (p && line.tariff.startsWith(p) && (!best || p.length > best._p.length)) best = Object.assign({}, it, { _p: p }); }
    if (best) return done('recoverable', `Tariff item ${line.tariff} is listed in ${best.schedule || 'a remission schedule'}.`, { category: 'schedule', code: best.code || '', documents: ['CAD', 'Commercial invoice'] });
    const prof = rules.profiles[profile] || {};
    let eu = line.end_use, inferred = false;
    if (!eu || eu === 'unknown') { eu = prof.default_end_use || 'unknown'; inferred = true; }
    for (const cat of rules.categories) {
      if (!cat.end_uses.includes(eu)) continue;
      const label = rules.end_uses[eu] || eu, kw = { category: cat.id, code: cat.code, end_use: eu, documents: cat.documents };
      if (inferred) return done('review', `No end use recorded. Your business type suggests: ${label.toLowerCase()}. Confirm with production or sales records.`, Object.assign(kw, { end_use_inferred: true }));
      if (cat.date_window_note) return done('review', `End use qualifies under ${cat.section}, but this category only covers set import windows. ${cat.date_window_note}`, kw);
      return done('recoverable', `End use qualifies under ${cat.section} (${cat.title.toLowerCase()}), but code ${cat.code} was not entered.`, kw);
    }
    const why = { resale: 'Goods resold in the same condition do not qualify.', own_use: "Goods for the business's own use do not qualify unless they are machinery used in production." };
    return done('not_eligible', why[eu] || 'No remission category matches this end use.', { end_use: eu, end_use_inferred: inferred });
  }

  const STATUSES = ['recoverable', 'review', 'relieved', 'not_eligible', 'expired', 'no_surtax'];
  const r2 = x => Math.round(x * 100) / 100;

  function analyse(lines, profile, rules, today) {
    if (!rules.profiles[profile]) throw new Error(`Unknown profile '${profile}'`);
    today = today || new Date().toLocaleDateString('en-CA');
    const findings = lines.map(l => classify(l, profile, rules, today));
    for (const f of findings) f.amount = (f.status === 'recoverable' || f.status === 'review') ? f.line.surtax : 0;
    const by = {};
    for (const s of STATUSES) { const fs = findings.filter(f => f.status === s); by[s] = { count: fs.length, amount: r2(fs.reduce((a, f) => a + f.line.surtax, 0)) }; }
    const potential = r2(by.recoverable.amount + by.review.amount);
    const fee = potential > 0 ? r2(Math.max(rules.fee.minimum_fee, potential * rules.fee.contingency_rate)) : 0;
    const ds = findings.filter(f => (f.status === 'recoverable' || f.status === 'review') && f.conservative_deadline).map(f => f.conservative_deadline).sort();
    return { findings, summary: { profile, as_of: today, rules_version: rules.version, lines: findings.length,
      surtax_paid: r2(findings.reduce((a, f) => a + f.line.surtax, 0)), by_status: by, potential_recovery: potential, fee_if_all_recovered: fee,
      urgent_lines: findings.filter(f => f.urgent).length, earliest_conservative_deadline: ds[0] || null } };
  }

  const api = { mapColumns, parseMoney, parseDate, readText, classify, analyse, addYears, STATUSES, _splitCSV: splitCSV };
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.Remise = api;
})(typeof window !== 'undefined' ? window : globalThis);
