/* Tiny bilingual switch: elements carry data-en and data-fr; the choice is remembered on this device. */
window.RemiseI18n = {
  lang: 'fr',
  apply(lang) {
    this.lang = lang;
    document.documentElement.lang = lang;
    document.querySelectorAll('[data-en]').forEach(el => { el.textContent = el.dataset[lang]; });
    const b = document.getElementById('lang');
    if (b) {
      b.textContent = lang === 'fr' ? 'EN' : 'FR';
      b.setAttribute('aria-label', lang === 'fr' ? 'EN — English version' : 'FR — version française');
    }
    try { localStorage.setItem('remise-lang', lang); } catch (e) { /* storage unavailable */ }
    (this.onChange || (() => {}))(lang);
  },
  t(en, fr) { return this.lang === 'fr' ? fr : en; },
  init(onChange) {
    this.onChange = onChange;
    let saved = null;
    try { saved = localStorage.getItem('remise-lang'); } catch (e) { /* storage unavailable */ }
    const start = saved || ((navigator.language || 'fr').toLowerCase().startsWith('en') ? 'en' : 'fr');
    const b = document.getElementById('lang');
    if (b) b.addEventListener('click', () => this.apply(this.lang === 'fr' ? 'en' : 'fr'));
    this.apply(start);
  }
};
