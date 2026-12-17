{
const C = window.REMISE_CONFIG || {};
const $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';');
const T = (en, fr) => RemiseI18n.t(en, fr);
const LBL = { recoverable: ['Recoverable', 'Récupérable'], review: ['Needs evidence', 'Preuve requise'], relieved: ['Already relieved', 'Déjà allégé'],
  not_eligible: ['Not eligible', 'Non admissible'], expired: ['Expired', 'Expiré'], no_surtax: ['No surtax', 'Sans surtaxe'] };
const lbl = s => T(...LBL[s]);
let rules = null, result = null, filter = 'all', lastText = null, cols = {};
const money = n => new Intl.NumberFormat(RemiseI18n.lang === 'fr' ? 'fr-CA' : 'en-CA', { style: 'currency', currency: 'CAD' }).format(n);
const dfmt = d => d ? new Date(d + 'T12:00:00').toLocaleDateString(RemiseI18n.lang === 'fr' ? 'fr-CA' : 'en-CA', { year: 'numeric', month: 'short', day: 'numeric' }) : '—';

function fillProfiles() {
  const cur = $('prof').value || 'manufacturer';
  $('prof').innerHTML = Object.entries(rules.profiles).map(([k, v]) => `<option value="${k}">${esc(RemiseI18n.lang === 'fr' ? v.label_fr : v.label_en)}</option>`).join('');
  $('prof').value = cur;
}

function run() {
  if (!lastText) return;
  $('err').textContent = '';
  try {
    const r = Remise.readText(lastText);
    cols = r.cols;
    result = Remise.analyse(r.lines, $('prof').value, rules);
  } catch (e) { $('err').textContent = T('Could not read this file: ', 'Lecture impossible : ') + e.message; return; }
  render();
}

function render() {
  if (!result) return;
  const s = result.summary, b = s.by_status, fee = s.fee_if_all_recovered;
  $('res').hidden = $('tbl').hidden = false;
  $('pot').textContent = new Intl.NumberFormat(RemiseI18n.lang === 'fr' ? 'fr-CA' : 'en-CA', { style: 'currency', currency: 'CAD', maximumFractionDigits: 0 }).format(s.potential_recovery);
  $('potl').textContent = T('potentially recoverable in this file', 'potentiellement récupérable dans ce fichier');
  const k = [[money(b.recoverable.amount), T('recoverable now', 'récupérable maintenant')], [money(b.review.amount), T('once end use is documented', "une fois l'usage documenté")],
    [money(fee), T('Remise fee, only if refunded', 'frais Remise, seulement si remboursé')], [money(s.potential_recovery - fee), T('you keep', 'vous gardez')],
    [dfmt(s.earliest_conservative_deadline), T('earliest deadline (2-year rule)', 'premier délai (règle de 2 ans)')], [String(s.urgent_lines), T('lines due within 90 days', 'lignes dues dans 90 jours')]];
  $('kpis').innerHTML = k.map(([v, l]) => `<div><b>${esc(v)}</b><span>${esc(l)}</span></div>`).join('');
  const counts = Remise.STATUSES.filter(st => b[st].count);
  $('chips').innerHTML = [['all', T('All', 'Tout') + ' · ' + s.lines]].concat(counts.map(st => [st, lbl(st) + ' · ' + b[st].count]))
    .map(([v, l]) => `<button class="chip" data-f="${v}" aria-pressed="${filter === v}">${esc(l)}</button>`).join('');
  const names = Object.keys(cols);
  $('cols').textContent = T('Columns found: ', 'Colonnes trouvées : ') + names.join(', ') + (names.includes('end_use') ? '' : T('. No end-use column: lines are judged from your business type and marked as needing evidence.', ". Aucune colonne d'usage final : les lignes sont jugées selon votre type d'entreprise et marquées « preuve requise »."));
  const fs = result.findings.filter(f => filter === 'all' || f.status === filter);
  $('rows').innerHTML = fs.map((f, i) => {
    const l = f.line, due = f.conservative_deadline;
    return `<tr class="m" data-i="${i}"><td data-l="${esc(T('Date', 'Date'))}"><button type="button" class="rowbtn" aria-expanded="false">${esc(dfmt(l.date))}</button></td><td data-l="${esc(T('Goods', 'Marchandises'))}">${esc(l.description || l.tariff || '—')}</td>
      <td class="n" data-l="${esc(T('Surtax', 'Surtaxe'))}">${esc(money(l.surtax))}</td><td data-l="${esc(T('Status', 'Statut'))}"><span class="t ${f.status}">${esc(lbl(f.status))}</span></td>
      <td data-l="Code">${esc(f.code)}</td><td data-l="${esc(T('File before', 'Déposer avant'))}" class="${f.urgent ? 'urg' : ''}">${(f.status === 'recoverable' || f.status === 'review') ? esc(dfmt(due)) : ''}</td></tr>
      <tr class="d" hidden><td colspan="6">${esc(f.reason)}${f.documents && f.documents.length ? '<br><strong>' + esc(T('Keep on file: ', 'À conserver : ')) + '</strong>' + esc(f.documents.join(' · ')) : ''}${l.problems.length ? '<br><em>' + esc(l.problems.join(' · ')) + '</em>' : ''}${l.transaction ? '<br>' + esc(T('Transaction ', 'Transaction ')) + esc(l.transaction) + (l.line ? ' / ' + esc(l.line) : '') : ''}</td></tr>`;
  }).join('');
  $('disc').textContent = rules.disclaimer + ' ' + T('Reasons are shown in English.', 'Les motifs sont affichés en anglais.');
  if (C.contactEmail) {
    const m = $('mail'); m.hidden = false;
    const body = T(`Hello, our free scan shows ${money(s.potential_recovery)} potentially recoverable over ${s.lines} lines. We'd like to talk about filing.`, `Bonjour, notre analyse gratuite indique ${money(s.potential_recovery)} potentiellement récupérables sur ${s.lines} lignes. Nous aimerions discuter du dépôt.`);
    m.href = 'mailto:' + C.contactEmail + '?subject=' + encodeURIComponent('Remise — ' + ($('client').value || T('free scan', 'analyse gratuite'))) + '&body=' + encodeURIComponent(body);
  }
}

function toCSV(rows) { return rows.map(r => r.map(c => { let s = String(c ?? ''); if (/^[=+@\t\r]/.test(s) || /^-(?!\d)/.test(s)) s = "'" + s; return /[",\n;]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s; }).join(',')).join('\r\n'); }
function download(name, text) {
  const url = URL.createObjectURL(new Blob(['﻿' + text], { type: 'text/csv;charset=utf-8' }));
  const a = Object.assign(document.createElement('a'), { href: url, download: name }); document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
const slug = () => ($('client').value || 'remise').toLowerCase().normalize('NFKD').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'remise';

$('dlAdj').addEventListener('click', () => {
  const rows = [['transaction', 'line', 'tariff_item', 'surtax_refund', 'special_authority_code', 'reason_code', 'file_before', 'status']];
  for (const f of result.findings) if ((f.status === 'recoverable' || f.status === 'review') && f.category !== 'origin')
    rows.push([f.line.transaction, f.line.line, f.line.tariff, f.line.surtax.toFixed(2), f.code, rules.adjustment.reason_code_refund, f.conservative_deadline || '', f.status]);
  download(slug() + '-adjustments.csv', toCSV(rows));
});
$('dlAll').addEventListener('click', () => {
  const rows = [['row', 'date', 'transaction', 'line', 'tariff_item', 'description', 'origin', 'surtax', 'status', 'category', 'code', 'end_use', 'end_use_inferred', 'deadline_4y', 'deadline_2y', 'urgent', 'reason']];
  for (const f of result.findings) { const l = f.line; rows.push([l.row, l.date, l.transaction, l.line, l.tariff, l.description, l.origin, l.surtax.toFixed(2), f.status, f.category, f.code, f.end_use, f.end_use_inferred ? 'yes' : '', f.deadline || '', f.conservative_deadline || '', f.urgent ? 'yes' : '', f.reason]); }
  download(slug() + '-remise-results.csv', toCSV(rows));
});
$('print').addEventListener('click', () => { filter = 'all'; render(); window.print(); });
$('chips').addEventListener('click', e => { const b = e.target.closest('.chip'); if (b) { filter = b.dataset.f; render(); } });
function toggle(tr) { const d = tr.nextElementSibling; d.hidden = !d.hidden; tr.querySelector('.rowbtn').setAttribute('aria-expanded', String(!d.hidden)); }
$('rows').addEventListener('click', e => { const tr = e.target.closest('tr.m'); if (tr) toggle(tr); });
$('prof').addEventListener('change', run);

const MAX_BYTES = 50 * 1024 * 1024;
function readFile(file) {
  if (file.size > MAX_BYTES) { $('err').textContent = T('This file is over 50 MB. Export a shorter date range.', 'Ce fichier dépasse 50 Mo. Exportez une période plus courte.'); return; }
  const fr = new FileReader();
  fr.onload = () => {
    const buf = new Uint8Array(fr.result);
    let text;
    try { text = new TextDecoder('utf-8', { fatal: true }).decode(buf); } catch (e) { text = new TextDecoder('windows-1252').decode(buf); }
    lastText = text; run();
  };
  fr.readAsArrayBuffer(file);
}
$('file').addEventListener('change', e => e.target.files[0] && readFile(e.target.files[0]));
const drop = $('drop');
['dragenter', 'dragover'].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.add('over'); }));
['dragleave', 'drop'].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.remove('over'); }));
drop.addEventListener('drop', e => e.dataTransfer.files[0] && readFile(e.dataTransfer.files[0]));
$('sample').addEventListener('click', async () => {
  try { lastText = await (await fetch('sample.csv')).text(); $('client').value ||= 'Atelier Démo inc.'; run(); }
  catch (e) { $('err').textContent = T('Sample file unavailable.', 'Fichier exemple indisponible.'); }
});

fetch('rules.json').then(r => r.json()).then(r => {
  rules = r;
  RemiseI18n.init(() => { fillProfiles(); render(); });
}).catch(() => { $('err').textContent = T('Rules failed to load. Refresh the page.', 'Les règles ne se sont pas chargées. Actualisez la page.'); });
}
