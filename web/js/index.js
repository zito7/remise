{
const C = window.REMISE_CONFIG || {}, rate = C.feeRate || 0.22;
const fmt = n => new Intl.NumberFormat(document.documentElement.lang === 'fr' ? 'fr-CA' : 'en-CA', { style: 'currency', currency: 'CAD', maximumFractionDigits: 0 }).format(n);
function calc() {
  const v = parseFloat(String(document.getElementById('paid').value).replace(/[^\d.]/g, '')) || 0;
  document.getElementById('c-ref').textContent = fmt(v);
  document.getElementById('c-fee').textContent = fmt(v * rate);
  document.getElementById('c-keep').textContent = fmt(v * (1 - rate));
}
document.getElementById('paid').addEventListener('input', calc);
document.getElementById('feeBig').textContent = Math.round(rate * 100) + ' %';
document.getElementById('yr').textContent = new Date().getFullYear();
if (C.contactEmail) { const m = document.getElementById('mail'); m.hidden = false; m.href = 'mailto:' + C.contactEmail; document.getElementById('mailtxt').textContent = C.contactEmail; }
if (C.bookingUrl) { const b = document.getElementById('book'); b.hidden = false; b.href = C.bookingUrl; }
RemiseI18n.init(l => { calc(); document.getElementById('usdl').textContent = new Date('2027-02-04T12:00:00').toLocaleDateString(l === 'fr' ? 'fr-CA' : 'en-CA', { year: 'numeric', month: 'short', day: 'numeric' }); });
}
