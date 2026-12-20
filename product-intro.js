(() => {
  const name = document.documentElement.dataset.studio;
  if (!['PyVoyager', 'HMZtoHDD'].includes(name)) return;
  if (!window.HTMLDialogElement || !HTMLDialogElement.prototype.showModal ||
      matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const nav = performance.getEntriesByType('navigation')[0];
  const siteRoot = new URL('.', document.currentScript.src).href;
  const internal = document.referrer.startsWith(siteRoot);
  const tabMark = 'hmz-intro:' + name;
  const sameTab = window.name === tabMark;
  if (nav?.type === 'back_forward' || (nav?.type !== 'reload' && internal && sameTab)) return;
  if (!window.name) window.name = tabMark;
  const browser = `<svg class="pi-art" viewBox="0 0 360 220" aria-hidden="true">
    <g class="pi-orbit" fill="none" stroke="currentColor"><ellipse cx="180" cy="110" rx="156" ry="68" stroke-dasharray="2 7"/><ellipse cx="180" cy="110" rx="132" ry="90" opacity=".35"/></g>
    <g class="pi-window" stroke="currentColor" stroke-width="2" fill="#201c38">
      <rect x="83" y="45" width="198" height="126" rx="12"/>
      <path d="M83 77h198" fill="none"/>
      <g fill="currentColor" stroke="none"><circle cx="98" cy="61" r="3"/><circle cx="110" cy="61" r="3"/><circle cx="122" cy="61" r="3"/></g>
      <rect class="pi-tab" x="139" y="53" width="67" height="17" rx="5" fill="#8c79c4" stroke="none"/>
      <path class="pi-route" d="M111 139l36-25 38 12 34-28 35 14" fill="none" stroke-width="3" stroke-linecap="round"/>
    </g>
    <circle class="pi-beacon" cx="254" cy="112" r="5" fill="currentColor"/>
  </svg>`;
  const disk = `<svg class="pi-art" viewBox="0 0 360 220" aria-hidden="true">
    <g fill="none" stroke="currentColor"><circle class="pi-orbit" cx="180" cy="110" r="94" stroke-dasharray="3 8"/><circle cx="180" cy="110" r="79" opacity=".3"/></g>
    <g class="pi-disk" stroke="currentColor" stroke-width="2" fill="#282035">
      <path d="M111 79v66c0 29 138 29 138 0V79Z"/>
      <ellipse cx="180" cy="79" rx="69" ry="24"/>
      <ellipse cx="180" cy="79" rx="13" ry="5" fill="none"/>
      <path d="M111 105c0 29 138 29 138 0M111 125c0 29 138 29 138 0" fill="none"/>
    </g>
    <path class="pi-scan" d="M104 62h152" stroke="currentColor" stroke-width="3" stroke-linecap="round"/>
  </svg>`;
  const base = new URL('.', document.currentScript.src);
  const sound = new Audio(new URL('assets/product-intro.mp3', base).href);
  sound.volume = 0.55;
  sound.preload = 'auto';
  const dialog = document.createElement('dialog');
  dialog.className = 'product-intro ' + (name === 'PyVoyager' ? 'pi-browser' : 'pi-storage');
  dialog.setAttribute('aria-label', name + ' açılışı');
  dialog.innerHTML = `<img class="pi-spawn" src="assets/forsaken-spawn.webp" alt="" aria-hidden="true"><div class="pi-stage">
    <div class="pi-visual">${name === 'PyVoyager' ? browser : disk}</div>
    <div class="pi-kicker">HMZSTUDIOS</div>
    <h2>${name}</h2>
    <div class="pi-progress" aria-hidden="true"><i></i></div>
    <button type="button" class="pi-skip">Açılışı geç →</button>
  </div>`;
  document.body.append(dialog);
  let played = false, pending = false, closed = false;
  const gestures = ['click', 'pointerup', 'touchend', 'keyup'];
  function detachGestures() {
    gestures.forEach(type => document.removeEventListener(type, onGesture, true));
  }
  function playSound() {
    if (closed || !dialog.open || played || pending) return;
    pending = true;
    sound.play().then(() => {
      played = true;
      detachGestures();
    }).catch(() => {}).finally(() => { pending = false; });
  }
  function onGesture(event) {
    if (!event.isTrusted || event.repeat) return;
    playSound();
  }
  dialog.showModal();
  gestures.forEach(type => document.addEventListener(type, onGesture, true));
  playSound();
  const timer = setTimeout(() => dialog.close(), 4000);
  dialog.querySelector('.pi-skip').addEventListener('click', () => dialog.close());
  dialog.addEventListener('close', () => { clearTimeout(timer);
    closed = true;
    detachGestures();
    sound.pause();
    sound.currentTime = 0;
    dialog.remove(); }, { once: true });
  window.addEventListener('pageshow', event => { if (event.persisted && dialog.open) dialog.close(); }, { once: true });
})();
