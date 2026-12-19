(() => {
  // Intro runs on the home page on every load.
  const intro = document.querySelector('.product-intro');
  if (intro && typeof intro.showModal === 'function' &&
      !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    intro.showModal();
    const timer = window.setTimeout(() => intro.close(), 5500);
    intro.querySelector('.product-skip').addEventListener('click', () => intro.close());
    intro.addEventListener('close', () => window.clearTimeout(timer), { once: true });
  }

  // 2. Mobile Nav & Active Link
  const btn = document.querySelector('.nav-toggle');
  const nav = document.getElementById('main-nav');
  if (btn && nav) {
    const close = () => {
      nav.classList.remove('open');
      btn.setAttribute('aria-expanded', 'false');
    };
    btn.addEventListener('click', () => {
      const open = nav.classList.toggle('open');
      btn.setAttribute('aria-expanded', String(open));
    });
    nav.querySelectorAll('a').forEach((a) => a.addEventListener('click', close));
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape') close(); });

    const current = (location.pathname.split('/').pop() || 'index.html').toLowerCase();
    nav.querySelectorAll('a[data-page]').forEach((a) => {
      if (a.dataset.page === current) a.classList.add('active');
    });
  }

  // 3. Interactive Browser Mockup Tabs
  const mock = document.getElementById('browser-mock');
  const urlEl = document.getElementById('mock-url');
  const statusEl = document.getElementById('mock-status');
  const titleEl = document.getElementById('mock-title');
  const descEl = document.getElementById('mock-desc');

  if (mock && urlEl && statusEl && titleEl && descEl) {
    const tabData = {
      main: {
        url: 'https://hmzstudios98.github.io/PyVoyager/',
        status: 'WARP DNS Hazır',
        title: 'PyQt6 + Qt WebEngine',
        desc: 'Sabitlenebilir sekmeler, yer imi içe/dışa aktarma ve temiz kapanış.',
      },
      hub: {
        url: 'https://hmzstudios98.github.io/',
        status: 'Bağlı',
        title: 'HMZSTUDIOS98 Ekosistemi',
        desc: 'Ana stüdyo merkezi, sürümler, kanallar ve topluluk bağlantıları.',
      },
      bookmarks: {
        url: 'PyVoyager · Yer imleri',
        status: 'Hazır',
        title: 'Yer imi yönetimi',
        desc: 'Yer imlerini düzenle, içe ve dışa aktar.',
      },
    };

    mock.querySelectorAll('.mock-tab[data-tab]').forEach((tab) => {
      tab.addEventListener('click', () => {
        const d = tabData[tab.dataset.tab];
        if (!d) return;
        mock.querySelectorAll('.mock-tab').forEach((t) => t.classList.remove('is-selected'));
        tab.classList.add('is-selected');
        urlEl.textContent = d.url;
        statusEl.textContent = d.status;
        titleEl.textContent = d.title;
        descEl.textContent = d.desc;
      });
    });
  }

  // 4. Download Toast
  const toast = document.createElement('div');
  toast.className = 'dl-toast';
  toast.setAttribute('role', 'status');
  toast.setAttribute('aria-live', 'polite');
  toast.innerHTML =
    '<div class="dl-toast-top">' +
      '<strong>Anlayışla karşılıyoruz · PyVoyager indiriliyor</strong>' +
      '<button type="button" class="dl-toast-close">Kapat</button>' +
    '</div>' +
    '<p>PyVoyager’ı denediğin için teşekkürler. İster yeni sürüm ister eski bir sürüm olsun, sabrın ve her türlü geri bildirimin bizim için çok değerli.</p>';
  document.body.appendChild(toast);

  let timer;
  const hideToast = () => toast.classList.remove('show');
  toast.querySelector('.dl-toast-close').addEventListener('click', hideToast);

  document.addEventListener('click', (e) => {
    const link = e.target.closest('a[href*="/releases/download/"], a.dl-pill');
    if (!link) return;
    clearTimeout(timer);
    toast.classList.add('show');
    timer = setTimeout(hideToast, 6500);
  });
})();
