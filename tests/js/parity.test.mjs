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
