{
const C = window.REMISE_CONFIG || {};
document.querySelectorAll('.mail').forEach(a => { if (C.contactEmail) { a.href = 'mailto:' + C.contactEmail; a.textContent = C.contactEmail; } });
const clr = document.getElementById('clear');
if (clr) clr.addEventListener('click', () => {
  try { localStorage.clear(); sessionStorage.clear(); } catch (e) { /* storage unavailable */ }
  document.getElementById('cleared').textContent = RemiseI18n.t('Done. Nothing from Remise is stored on this device anymore.', "C'est fait. Plus rien de Remise n'est conservé sur cet appareil.");
});
RemiseI18n.init();
}
