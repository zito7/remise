{
const C = window.REMISE_CONFIG || {};
const $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';');
const T = (en, fr) => RemiseI18n.t(en, fr);
const LBL = { cape: ['File in CAPE', 'Déposer dans CAPE'], protest: ['File a protest', 'Déposer une contestation'], cit: ['Court action (lawyer)', 'Action en cour (avocat)'],
  review: ['Check first', 'À vérifier'], expired: ['Past deadline', 'Délai dépassé'], no_ieepa: ['No IEEPA duty', 'Aucun droit IEEPA'], invalid: ['Invalid entry number', "Numéro d'entrée invalide"] };
const CLS = { cape: 'recoverable', protest: 'review', cit: 'review', review: 'review', expired: 'expired', no_ieepa: 'no_surtax', invalid: 'not_eligible' };
const lbl = r => T(...LBL[r]);
let rules = null, result = null, files = {}, filter = 'all', lastText = null, cols = {};
const loc = () => RemiseI18n.lang === 'fr' ? 'fr-CA' : 'en-CA';
const usd = (n, d = 2) => new Intl.NumberFormat(loc(), { style: 'currency', currency: 'USD', currencyDisplay: 'code', maximumFractionDigits: d, minimumFractionDigits: d }).format(n);
const dfmt = d => d ? new Date(d + 'T12:00:00').toLocaleDateString(loc(), { year: 'numeric', month: 'short', day: 'numeric' }) : '—';

function run() {
  if (!lastText) return;
  $('err').textContent = '';
  try {
    const r = RemiseUS.readText(lastText);
    cols = r.cols;
    result = RemiseUS.analyse(r.lines, r.cols, rules);
    const filed = $('filed').value.split(/[\s,;]+/).filter(Boolean);
    files = RemiseUS.capeFiles(result, rules, filed);
  } catch (e) { $('err').textContent = T('Could not read this file: ', 'Lecture impossible : ') + e.message; return; }
  render();
}

function render() {
  if (!result) return;
  const s = result.summary, b = s.by_route, fee = s.fee_if_all_recovered;
  $('res').hidden = $('tbl').hidden = false;
  $('pot').textContent = usd(s.potential_recovery, 0);
  $('potl').textContent = T('in IEEPA duties potentially refundable', 'en droits IEEPA potentiellement remboursables');
  const k = [[usd(b.cape.amount, 0), T('file in CAPE now', 'à déposer dans CAPE maintenant')], [usd(b.protest.amount, 0), T('needs a protest', 'exige une contestation')],
    [usd(b.cit.amount, 0), T('needs a court action', 'exige une action en cour')], [usd(fee, 0), T('Remise fee, only if refunded', 'frais Remise, seulement si remboursé')],
    [dfmt(s.earliest_deadline), T('earliest deadline', 'premier délai')], [String(s.urgent_entries), T('entries due within 60 days', 'entrées dues dans 60 jours')]];
  if (s.unknown_amount_entries) k.push([String(s.unknown_amount_entries), T('entries with an IEEPA number but no readable amount', 'entrées avec code IEEPA sans montant lisible')]);
  $('kpis').innerHTML = k.map(([v, l]) => `<div><b>${esc(v)}</b><span>${esc(l)}</span></div>`).join('');
  const names = Object.keys(files);
  $('capeBtns').innerHTML = names.length ? names.map((n, i) => `<button class="btn${i ? ' o' : ''}" data-file="${esc(n)}">${esc(T('Download ', 'Télécharger ') + n)}</button>`).join('')
    : `<span style="align-self:center;font-weight:600">${esc(T('No new entries for CAPE.', 'Aucune nouvelle entrée pour CAPE.'))}</span>`;
  const counts = RemiseUS.ROUTES.filter(r => b[r].count);
  $('chips').innerHTML = [['all', T('All', 'Tout') + ' · ' + s.entries]].concat(counts.map(r => [r, lbl(r) + ' · ' + b[r].count]))
    .map(([v, l]) => `<button class="chip" data-f="${v}" aria-pressed="${filter === v}">${esc(l)}</button>`).join('');
  $('cols').textContent = T('Columns found: ', 'Colonnes trouvées : ') + Object.keys(cols).join(', ') + (s.importers.length > 1 ? T(` · ${s.importers.length} importer numbers: one CAPE file per importer.`, ` · ${s.importers.length} numéros d'importateur : un fichier CAPE par importateur.`) : '');
  const es = result.entries.filter(e => filter === 'all' || e.route === filter);
  $('rows').innerHTML = es.map(e => `<tr class="m"><td data-l="${esc(T('Entry', 'Entrée'))}"><button type="button" class="rowbtn" aria-expanded="false">${esc(e.entry || e.entry_raw)}</button></td>
    <td class="n" data-l="${esc(T('IEEPA duty', 'Droits IEEPA'))}">${e.ieepa_duty === null ? '?' : esc(usd(e.ieepa_duty))}</td>
    <td data-l="${esc(T('What to do', 'Quoi faire'))}"><span class="t ${CLS[e.route]}">${esc(lbl(e.route))}</span></td>
    <td data-l="${esc(T('Deadline', 'Date limite'))}" class="${e.urgent ? 'urg' : ''}">${e.deadline ? esc(dfmt(e.deadline)) + (e.days_left !== null ? ' · ' + esc(e.days_left) + T(' d', ' j') : '') : ''}</td>
    <td data-l="${esc(T('Importer', 'Importateur'))}">${esc(e.importer)}</td></tr>
    <tr class="d" hidden><td colspan="5">${esc(e.reason)}${e.ieepa_codes.length ? '<br><strong>IEEPA: </strong>' + esc(e.ieepa_codes.join(' · ')) : ''}${e.problems.length ? '<br><em>' + esc(e.problems.join(' · ')) + '</em>' : ''}<br>${esc(T('Rows ', 'Lignes '))}${esc(e.rows.join(', '))}</td></tr>`).join('');
  $('disc').textContent = rules.disclaimer + ' ' + T('Reasons are shown in English.', 'Les motifs sont affichés en anglais.');
  if (C.contactEmail) {
    const m = $('mail'); m.hidden = false;
    const body = T(`Hello, our scan shows ${usd(s.potential_recovery)} in potentially refundable IEEPA duties over ${s.entries} entries. We'd like to talk.`, `Bonjour, notre analyse indique ${usd(s.potential_recovery)} en droits IEEPA potentiellement remboursables sur ${s.entries} entrées. Nous aimerions en discuter.`);
    m.href = 'mailto:' + C.contactEmail + '?subject=' + encodeURIComponent('Remise US — ' + ($('client').value || T('scan', 'analyse'))) + '&body=' + encodeURIComponent(body);
  }
}

function download(name, text, bom) {
  const url = URL.createObjectURL(new Blob([(bom ? '﻿' : '') + text], { type: 'text/csv;charset=utf-8' }));
  const a = Object.assign(document.createElement('a'), { href: url, download: name }); document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
const q = v => { let s = String(v ?? ''); if (/^[=+@\t\r]/.test(s) || /^-(?!\d)/.test(s)) s = "'" + s; return /[",\n;]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s; };
$('capeBtns').addEventListener('click', e => { const b = e.target.closest('[data-file]'); if (b) download(b.dataset.file, files[b.dataset.file], false); });
$('dlAll').addEventListener('click', () => {
  const rows = [['entry_number', 'importer', 'entry_date', 'liquidation_date', 'liquidation_status', 'ieepa_codes', 'ieepa_duty', 'route', 'program', 'deadline', 'days_left', 'urgent', 'problems', 'reason']];
  for (const e of result.entries) rows.push([e.entry || e.entry_raw, e.importer, e.entry_date || '', e.liq_date || '', e.liq_status, e.ieepa_codes.join(' '), e.ieepa_duty === null ? '' : e.ieepa_duty.toFixed(2), e.route, e.program, e.deadline || '', e.days_left ?? '', e.urgent ? 'yes' : '', e.problems.join(' | '), e.reason]);
  download('remise-us-results.csv', rows.map(r => r.map(q).join(',')).join('\r\n'), true);
});
$('print').addEventListener('click', () => { filter = 'all'; render(); window.print(); });
$('chips').addEventListener('click', e => { const b = e.target.closest('.chip'); if (b) { filter = b.dataset.f; render(); } });
function toggle(tr) { const d = tr.nextElementSibling; d.hidden = !d.hidden; tr.querySelector('.rowbtn').setAttribute('aria-expanded', String(!d.hidden)); }
$('rows').addEventListener('click', e => { const tr = e.target.closest('tr.m'); if (tr) toggle(tr); });
$('filed').addEventListener('change', run);
const MAX_BYTES = 50 * 1024 * 1024;
function readFile(file) {
  if (file.size > MAX_BYTES) { $('err').textContent = T('This file is over 50 MB. Export a shorter date range.', 'Ce fichier dépasse 50 Mo. Exportez une période plus courte.'); return; }
  const fr = new FileReader();
  fr.onload = () => { const buf = new Uint8Array(fr.result); let text;
    try { text = new TextDecoder('utf-8', { fatal: true }).decode(buf); } catch (e) { text = new TextDecoder('windows-1252').decode(buf); }
    lastText = text; run(); };
  fr.readAsArrayBuffer(file);
}
$('file').addEventListener('change', e => e.target.files[0] && readFile(e.target.files[0]));
const drop = $('drop');
['dragenter', 'dragover'].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.add('over'); }));
['dragleave', 'drop'].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.remove('over'); }));
drop.addEventListener('drop', e => e.dataTransfer.files[0] && readFile(e.dataTransfer.files[0]));
$('sample').addEventListener('click', async () => {
  try { lastText = await (await fetch('sample-us.csv')).text(); $('client').value ||= 'Atelier Démo inc.'; run(); }
  catch (e) { $('err').textContent = T('Sample file unavailable.', 'Fichier exemple indisponible.'); }
});
fetch('us-rules.json').then(r => r.json()).then(r => { rules = r; RemiseI18n.init(() => render()); })
  .catch(() => { $('err').textContent = T('Rules failed to load. Refresh the page.', 'Les règles ne se sont pas chargées. Actualisez la page.'); });
}
