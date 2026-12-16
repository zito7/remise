// Checks the browser engine (web/engine.js) against the Python engine on the sample file.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const R = require('../../web/engine.js');
const rules = JSON.parse(readFileSync(new URL('../../web/rules.json', import.meta.url)));
const sample = new URL('../../examples/sample_carm_export.csv', import.meta.url);

test('same findings as Python on the sample file', () => {
  const py = JSON.parse(execFileSync('python3', ['-m', 'remise', 'analyze', sample.pathname, '--profile', 'manufacturer', '--today', '2026-12-16', '--json'], { encoding: 'utf8' }));
  const { lines } = R.readText(readFileSync(sample, 'utf8'));
  const js = R.analyse(lines, 'manufacturer', rules, '2026-12-16');
  assert.deepEqual(js.summary, py.summary);
  js.findings.forEach((f, i) => {
    const p = py.findings[i];
    for (const k of ['status', 'reason', 'code', 'category', 'end_use', 'end_use_inferred', 'deadline', 'conservative_deadline', 'urgent', 'days_left', 'amount']) assert.deepEqual(f[k], p[k], `row ${i} ${k}`);
  });
});

test('every profile gives the same totals in both engines', () => {
  for (const profile of Object.keys(rules.profiles)) {
    const py = JSON.parse(execFileSync('python3', ['-m', 'remise', 'analyze', sample.pathname, '--profile', profile, '--today', '2026-12-16', '--json'], { encoding: 'utf8' }));
    const js = R.analyse(R.readText(readFileSync(sample, 'utf8')).lines, profile, rules, '2026-12-16');
    assert.deepEqual(js.summary, py.summary, profile);
  }
});

test('money and date parsing match the Python cases', () => {
  const money = [['$1,234.56', 1234.56], ['1 234,56 $', 1234.56], ['1.234,56', 1234.56], ['(12.50)', -12.5], ['1,234', 1234], ['12,5', 12.5], ['', 0]];
  for (const [r, e] of money) assert.equal(R.parseMoney(r), e, r);
  const dates = [['2026-09-15', '2026-09-15'], ['15/09/2026', '2026-09-15'], ['Sep 15, 2026', '2026-09-15'], ['15 sept. 2026', '2026-09-15'], ['garbage', null]];
  for (const [r, e] of dates) assert.equal(R.parseDate(r), e, r);
});

test('quoted CSV fields with commas and semicolon files', () => {
  const a = R.readText('Date,Description,Surtax\n2026-10-01,"Bolts, steel","1,000.00"\n');
  assert.equal(a.lines[0].description, 'Bolts, steel');
  assert.equal(a.lines[0].surtax, 1000);
  const b = R.readText('Date;Surtaxe\n2026-10-01;1 000,00 $\n');
  assert.equal(b.lines[0].surtax, 1000);
});

const U = require('../../web/us-engine.js');
const usRules = JSON.parse(readFileSync(new URL('../../web/us-rules.json', import.meta.url)));
const usSample = new URL('../../examples/sample_ace_entries.csv', import.meta.url);

test('US engine: same entries, routes and CAPE files as Python', () => {
  for (const today of ['2026-12-16', '2027-02-05', '2026-10-01']) {
    const py = JSON.parse(execFileSync('python3', ['-m', 'remise', 'us', usSample.pathname, '--today', today, '--json'], { encoding: 'utf8' }));
    const { lines, cols } = U.readText(readFileSync(usSample, 'utf8'));
    const js = U.analyse(lines, cols, usRules, today);
    assert.deepEqual(js.summary, py.summary, today);
    js.entries.forEach((e, i) => {
      const p = py.entries[i];
      for (const k of ['entry', 'route', 'program', 'reason', 'deadline', 'days_left', 'urgent', 'ieepa_duty', 'amount', 'problems', 'ieepa_codes', 'importer']) assert.deepEqual(e[k], p[k], `${today} entry ${i} ${k}`);
    });
    assert.deepEqual(U.capeFiles(js, usRules), py.cape_files);
  }
});

test('US rules file in web matches the package', () => {
  const pkg = JSON.parse(readFileSync(new URL('../../remise/rules/us_ieepa_rules.json', import.meta.url)));
  assert.deepEqual(usRules, pkg);
});

test('fuzz: money and date parsing identical to Python on 400 random inputs', () => {
  let seed = 42; const rnd = () => (seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648;
  const parts = ['1', '12', '234', '2026', '09', '15', ',', '.', ' ', '$', '(', ')', '-', '/', 'sep', 'sept.', 'janv', 'Oct', '\u00a0', 'abc', '00'];
  const cases = Array.from({ length: 400 }, () => Array.from({ length: 1 + Math.floor(rnd() * 6) }, () => parts[Math.floor(rnd() * parts.length)]).join(''));
  const code = 'import json,sys\nfrom remise.ingest import parse_money,parse_date\nc=json.load(sys.stdin)\nout=[]\nfor s in c:\n  try: m=parse_money(s)\n  except Exception as e: m="ERR"\n  try:\n    d=parse_date(s); d=d.isoformat() if d else None\n  except Exception as e: d="ERR"\n  out.append([m,d])\nprint(json.dumps(out))';
  const py = JSON.parse(execFileSync('python3', ['-c', code], { input: JSON.stringify(cases), encoding: 'utf8' }));
  cases.forEach((c, i) => {
    let jm, jd;
    try { jm = R.parseMoney(c); if (Number.isNaN(jm)) jm = 'ERR'; } catch (e) { jm = 'ERR'; }
    try { jd = R.parseDate(c); } catch (e) { jd = 'ERR'; }
    assert.deepEqual([jm, jd], py[i], JSON.stringify(c));
  });
});

test('fuzz: whole random files give the same results in both engines (Canada and US)', () => {
  let seed = 7; const rnd = () => (seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648;
  const pick = a => a[Math.floor(rnd() * a.length)];
  const cells = ['', '2025-03-10', '2026-10-01', '15/09/2026', '"1,234.50"', '18400', '(12)', 'production', 'resale', 'Revente', 'health care', '25-0466C', 'US', 'MX',
    'ABC-0100001-2', 'ABC01000020', 'ABC-01000', '9903.01.10', '9903.02.69', '9903.01.14', '"8481.80.1040; 9903.01.10"', 'Unliquidated', 'Liquidated', 'Final', '2026-07-15', 'IOR1', 'IOR2', '"a ""q"" b"', 'x;y'];
  const caHdr = 'Release Date,Description,Surtax,Special Authority,Country of Origin,End Use,Tariff Item';
  const usHdr = 'Entry Number,Entry Date,Liquidation Status,Liquidation Date,Importer Number,HTS Number,Line Duty Amount';
  const files = Array.from({ length: 120 }, (_, k) => {
    const n = 7; const rows = Array.from({ length: 1 + Math.floor(rnd() * 8) }, () => Array.from({ length: n }, () => pick(cells)).join(','));
    return { kind: k % 2 ? 'us' : 'ca', text: (k % 2 ? usHdr : caHdr) + '\n' + rows.join(pick(['\n', '\r\n'])) + '\n' };
  });
  const code = `import json,sys
from datetime import date
from remise.ingest import read_text
from remise.engine import analyse, load_rules
from remise.us import read_us_text, analyse_us, load_us_rules, cape_files
fs=json.load(sys.stdin); out=[]
for f in fs:
    try:
        if f["kind"]=="ca":
            l,_=read_text(f["text"]); a=analyse(l,"manufacturer",load_rules(),date(2026,12,16)); out.append({"s":a.summary(load_rules()),"st":[x.status for x in a.findings]})
        else:
            r=load_us_rules(); l,c=read_us_text(f["text"]); a=analyse_us(l,c,r,date(2026,12,16)); out.append({"s":a.summary(r),"rt":[e.route for e in a.entries],"cf":cape_files(a,r)})
    except ValueError as e: out.append({"err":str(e)})
print(json.dumps(out))`;
  const py = JSON.parse(execFileSync('python3', ['-c', code], { input: JSON.stringify(files), encoding: 'utf8' }));
  files.forEach((f, i) => {
    let js;
    try {
      if (f.kind === 'ca') { const { lines } = R.readText(f.text); const a = R.analyse(lines, 'manufacturer', rules, '2026-12-16'); js = { s: a.summary, st: a.findings.map(x => x.status) }; }
      else { const { lines, cols } = U.readText(f.text); const a = U.analyse(lines, cols, usRules, '2026-12-16'); js = { s: a.summary, rt: a.entries.map(e => e.route), cf: U.capeFiles(a, usRules) }; }
    } catch (e) { js = { err: e.message }; }
    assert.deepEqual(js, py[i], `file ${i}:\n${f.text}`);
  });
});
