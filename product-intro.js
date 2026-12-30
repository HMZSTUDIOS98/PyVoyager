(() => {
  'use strict';

  const root = document.documentElement;
  const name = root.dataset.studio;
  if (name !== 'PyVoyager') {
    root.classList.remove('intro-pending');
    return;
  }

  const reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const nav = performance.getEntriesByType && performance.getEntriesByType('navigation')[0];
  const tabMark = 'hmz-intro:' + name;

  if (!window.HTMLDialogElement || !HTMLDialogElement.prototype.showModal || reduced) {
    root.classList.remove('intro-pending');
    return;
  }

  if (nav && nav.type === 'back_forward') {
    root.classList.remove('intro-pending');
    return;
  }

  // window.name belongs to the tab and survives same-site navigation.
  if ((!nav || nav.type !== 'reload') && window.name === tabMark) {
    root.classList.remove('intro-pending');
    return;
  }

  window.name = tabMark;

  const browserSvg = `<svg class="pi-art" viewBox="0 0 360 220" aria-hidden="true">
    <g class="pi-orbit" fill="none" stroke="currentColor">
      <ellipse cx="180" cy="110" rx="154" ry="66" stroke-dasharray="2 7"/>
      <ellipse cx="180" cy="110" rx="126" ry="88" stroke="#38bdf8" opacity="0.35"/>
    </g>
    <g class="pi-window" stroke="currentColor" stroke-width="2" fill="#0c1324">
      <rect x="78" y="42" width="204" height="132" rx="14"/>
      <path d="M78 76h204" fill="none"/>
      <g stroke="none">
        <circle cx="95" cy="59" r="3.5" fill="#fb7185"/>
        <circle cx="108" cy="59" r="3.5" fill="#fbbf24"/>
        <circle cx="121" cy="59" r="3.5" fill="#34d399"/>
      </g>
      <rect class="pi-tab" x="138" y="50" width="76" height="18" rx="6" fill="#00e5ff" fill-opacity="0.28" stroke="#00e5ff" stroke-width="1"/>
      <path class="pi-route" d="M104 142l38-28 36 14 38-30 40 16" fill="none" stroke="#38bdf8" stroke-width="3" stroke-linecap="round"/>
    </g>
    <circle class="pi-beacon" cx="256" cy="114" r="5" fill="#00e5ff"/>
  </svg>`;

  const scriptSrc = document.currentScript ? document.currentScript.src : window.location.href;
  const base = new URL('.', scriptSrc);
  const sound = new Audio(new URL('assets/product-intro.mp3', base).href);
  sound.volume = 0.55;
  sound.preload = 'auto';

  const dialog = document.createElement('dialog');
  dialog.className = 'product-intro pi-browser';
  dialog.setAttribute('aria-label', 'PyVoyager açılış animasyonu');
  dialog.innerHTML = `<img class="pi-spawn" src="/PyVoyager/assets/forsaken-spawn.webp?v=hd" alt="" aria-hidden="true">
  <div class="pi-stage">
    <div class="pi-visual">
      ${browserSvg}
      <div class="pi-logo-badge" aria-hidden="true">
        <img src="/PyVoyager/assets/pyvoyager-logo.webp" alt="" width="46" height="46">
      </div>
    </div>
    <div class="pi-kicker">HMZSTUDIOS · TARAYICI</div>
    <h2>PyVoyager</h2>
    <p class="pi-subtitle">PyQt6 + Qt WebEngine · Hızlı &amp; Özgür Tarayıcı</p>
    <div class="pi-progress" aria-hidden="true"><i></i></div>
    <div class="pi-actions">
      <button type="button" class="pi-skip">Açılışı geç →</button>
    </div>
  </div>`;

  const attachPoint = document.body || root;
  attachPoint.appendChild(dialog);

  let played = false;
  let pending = false;
  let closed = false;
  const gestures = ['click', 'pointerup', 'touchend', 'keyup'];

  function detachGestures() {
    gestures.forEach((type) => document.removeEventListener(type, onGesture, true));
  }

  function playSound() {
    if (closed || !dialog.open || played || pending) return;
    pending = true;
    sound.play().then(() => {
      if (closed) {
        sound.pause();
        return;
      }
      played = true;
      detachGestures();
    }).catch(() => {}).finally(() => {
      pending = false;
    });
  }

  function onGesture(event) {
    if (!event.isTrusted || event.repeat) return;
    playSound();
  }

  function finishIntro() {
    if (closed) return;
    closed = true;
    window.clearTimeout(timer);
    detachGestures();
    sound.pause();
    sound.currentTime = 0;
    root.classList.remove('intro-pending');
    root.classList.add('intro-revealed');
    if (dialog.isConnected) dialog.remove();
  }

  try {
    dialog.showModal();
  } catch {
    finishIntro();
    return;
  }

  gestures.forEach((type) => document.addEventListener(type, onGesture, true));
  playSound();

  const timer = window.setTimeout(() => {
    if (dialog.open) dialog.close();
  }, 4200);

  const skipBtn = dialog.querySelector('.pi-skip');
  if (skipBtn) {
    skipBtn.addEventListener('click', () => {
      if (dialog.open) dialog.close();
    });
  }

  dialog.addEventListener('close', finishIntro, { once: true });

  window.addEventListener('pageshow', (event) => {
    if (event.persisted && dialog.open) dialog.close();
  }, { once: true });
})();
