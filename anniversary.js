(() => {
  const root = document.documentElement;
  let timer;
  let showcase;

  function eventWindow(now) {
    const year = now.getUTCFullYear();
    for (const y of [year - 1, year]) {
      const start = Date.UTC(y, 11, 25);
      const end = Date.UTC(y + 1, 0, 25);
      if (now.getTime() >= start && now.getTime() < end) {
        return { active: true, next: end };
      }
    }
    return { active: false, next: Date.UTC(year, 11, 25) };
  }

  function mountShowcase() {
    const page = location.pathname.split('/').pop();
    const hero = document.querySelector('main .hero');
    if (!hero || (page && page !== 'index.html') || showcase) return;
    showcase = document.createElement('section');
    showcase.className = 'anniversary-showcase';
    showcase.setAttribute('aria-labelledby', 'anniversary-title');
    showcase.innerHTML = `<div class="anniversary-inner">
      <div class="anniversary-copy">
        <p class="anniversary-date">25 Aralık · 25 Ocak</p>
        <h2 id="anniversary-title">Yıl dönümü etkinliği</h2>
        <p>Bir ay boyunca süren özel görsel tema.</p>
      </div>
      <div class="anniversary-art">
        <img src="assets/intro/two-time-portrait.webp" alt="Two Time">
        <img src="assets/intro/azure-event.webp" alt="Azure">
      </div>
    </div>`;
    hero.insertAdjacentElement('afterend', showcase);
  }

  function update() {
    window.clearTimeout(timer);
    const now = new Date();
    const state = eventWindow(now);
    root.classList.toggle('anniversary-active', state.active);
    if (state.active) {
      mountShowcase();
    } else if (showcase) {
      showcase.remove();
      showcase = null;
    }
    timer = window.setTimeout(update, Math.min(state.next - now.getTime() + 50, 2147483647));
  }

  update();
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) update();
  });
  window.addEventListener('pageshow', update);
})();
