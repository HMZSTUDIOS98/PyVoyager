(() => {
  const name = document.documentElement.dataset.studio || 'HMZSTUDIOS';
  const emblem = '<img class="veil-emblem" src="assets/forsaken-spawn.webp" alt="">';
  const wing = `<svg viewBox="0 0 230 210" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
    <path class="wing-fill" d="M225 160C161 151 92 112 8 17c19 66 50 117 105 143 35 17 71 18 112 0Z"/>
    <g fill="none" stroke="currentColor" stroke-width="1.2">
      <path d="M222 158C143 133 80 85 8 17M205 158C134 147 75 111 27 53M186 164C125 160 75 131 43 85M161 169C116 168 84 150 63 116M134 169C103 166 84 151 74 137"/>
      <path d="M210 150Q137 98 96 30Q118 97 158 126M181 136Q133 100 119 58"/>
    </g>
  </svg>`;
  const petals = Array.from({ length: 6 }, (_, i) =>
    `<path d="M60 60Q39 41 60 12Q81 41 60 60Z" transform="rotate(${i * 60} 60 60)"/>`
  ).join('');
  const flower = `<svg viewBox="0 0 120 120" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
    <g fill="currentColor" fill-opacity=".18" stroke="currentColor" stroke-width="1">
      ${petals}<circle cx="60" cy="60" r="6"/>
    </g></svg>`;
  const glyphs = {
    PyVoyager: '<g fill="none" stroke="currentColor" stroke-width="1.5"><rect x="22" y="32" width="76" height="56" rx="6"/><path d="M22 46h76M32 39h3m5 0h3m5 0h3M49 70l11-13 11 13-11 10Z"/></g>',
    HMZtoHDD: '<g fill="none" stroke="currentColor" stroke-width="1.5"><ellipse cx="60" cy="36" rx="34" ry="12"/><path d="M26 36v43c0 16 68 16 68 0V36M26 57c0 16 68 16 68 0M26 69c0 16 68 16 68 0"/></g>',
    HMZSTUDIOS: flower
  };
  document.querySelectorAll('.brand').forEach(brand => {
    if (!brand.querySelector('.brand-spawn')) {
      const mark = document.createElement('img');
      mark.className = 'brand-spawn';
      mark.src = 'assets/forsaken-spawn.webp';
      mark.alt = '';
      mark.width = 30;
      mark.height = 30;
      brand.prepend(mark);
    }
  });
  if (document.documentElement.hasAttribute('data-product-intro')) return;
  if (typeof HTMLDialogElement === 'undefined' ||
      typeof HTMLDialogElement.prototype.showModal !== 'function' ||
      window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const navigation = performance.getEntriesByType('navigation')[0];
  const storageKey = 'hmz-intro-seen:' + name;
  let seen = false;
  try { seen = sessionStorage.getItem(storageKey) === '1'; } catch {
    const siteRoot = new URL('.', document.currentScript.src).href;
    seen = document.referrer.startsWith(siteRoot);
  }
  const reloading = navigation ? navigation.type === 'reload' : performance.navigation?.type === 1;
  const returning = navigation?.type === 'back_forward';
  if (returning || (seen && !reloading)) return;
  try { sessionStorage.setItem(storageKey, '1'); } catch {}
  const dialog = document.createElement('dialog');
  dialog.className = 'veil-intro';
  dialog.setAttribute('aria-label', name + ' açılışı');
  dialog.innerHTML = `<div class="veil-landscape" aria-hidden="true">
    <div class="veil-horizon"></div><div class="veil-frame"></div>
    <div class="veil-wing left">${wing}</div><div class="veil-wing right">${wing}</div>
    <div class="veil-flower one">${flower}</div><div class="veil-flower two">${flower}</div>
    <div class="veil-portrait left"><img src="assets/intro/two-time.webp" alt=""></div>
    <div class="veil-portrait right"><img src="assets/intro/azure.webp" alt=""></div>
    <div class="veil-dust"></div>
  </div>
  <div class="veil-stage">
    <div class="veil-seal" aria-hidden="true">
      <svg class="veil-orbits" viewBox="0 0 200 200">
        <g class="veil-ring" fill="none" stroke="currentColor">
          <circle cx="100" cy="100" r="96" stroke-dasharray="1 5"/>
          <circle cx="100" cy="100" r="87" stroke-width=".7"/>
          <path d="M100 2v16M100 182v16M2 100h16M182 100h16" stroke-width="1.8"/>
        </g>
        <g class="veil-ring reverse" fill="none" stroke="currentColor" opacity=".55">
          <circle cx="100" cy="100" r="75" stroke-dasharray="12 5 1 5"/>
        </g>
      </svg>
      ${emblem}
    </div>
    <div class="veil-product" aria-hidden="true"><svg viewBox="0 0 120 120">${glyphs[name] || ''}</svg></div>
    <div class="veil-kicker">HMZSTUDIOS</div>
    <h2></h2>
    <div class="veil-progress" aria-hidden="true"><i></i></div>
    <button class="veil-skip" type="button">Açılışı geç →</button>
  </div>`;
  dialog.querySelector('h2').textContent = name;
  document.body.appendChild(dialog);
  dialog.showModal();
  const timer = window.setTimeout(() => dialog.close(), 4000);
  dialog.querySelector('button').addEventListener('click', () => dialog.close());
  const onPageShow = event => {
    if (event.persisted && dialog.open) dialog.close();
  };
  window.addEventListener('pageshow', onPageShow);
  dialog.addEventListener('close', () => {
    window.clearTimeout(timer);
    window.removeEventListener('pageshow', onPageShow);
    dialog.remove();
  }, { once: true });
})();
