(() => {
  // 1. Intro
  const intro = document.getElementById('spawn-intro');
  const skip = document.getElementById('spawn-skip');
  if (intro) {
    if (document.documentElement.classList.contains('intro-skip')) {
      intro.remove();
    } else {
      const dismiss = () => {
        if (intro.classList.contains('done')) return;
        intro.classList.add('done');
        setTimeout(() => intro.remove(), 500);
      };
      if (skip) skip.addEventListener('click', dismiss);
      setTimeout(dismiss, 2300);
    }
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

  // 3. Interactive Browser Mockup Tabs (incl. Corrupted Pibby Tab)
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
        corrupt: false,
      },
      hub: {
        url: 'https://hmzstudios98.github.io/',
        status: 'SPAWN BAĞLI',
        title: 'HMZSTUDIOS98 Ekosistemi',
        desc: 'Ana stüdyo merkezi, sürümler, kanallar ve topluluk bağlantıları.',
        corrupt: false,
      },
      corrupt: {
        url: 'pibby://forsaken-spawn/breach',
        status: '⚠ %100 CORRUPTED',
        title: 'PİBBY VİRÜSÜ ALGILANDI',
        desc: 'Forsaken Spawn protokolü aktif. Kaos seviyesi maksimuma çıkarıldı!',
        corrupt: true,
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
        mock.classList.toggle('is-corrupted', d.corrupt);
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

  // 5. Live Pibby Static Canvas
  const canvas = document.getElementById('pibby-canvas');
  if (canvas && canvas.getContext) {
    const ctx = canvas.getContext('2d');
    const palette = ['#00e5ff', '#ff1e7a', '#9d4edd', '#0b101b', '#ffffff'];
    let w = 0, h = 0;
    const resize = () => {
      w = canvas.width = window.innerWidth;
      h = canvas.height = window.innerHeight;
    };
    resize();
    window.addEventListener('resize', resize, { passive: true });

    let last = 0;
    const draw = (ts) => {
      requestAnimationFrame(draw);
      if (ts - last < 95) return;
      last = ts;
      ctx.clearRect(0, 0, w, h);
      const blocks = w < 600 ? 22 : 42;
      for (let i = 0; i < blocks; i++) {
        const edge = Math.random() < 0.72;
        const x = edge ? (Math.random() < 0.5 ? Math.random() * w * 0.24 : w - Math.random() * w * 0.24) : Math.random() * w;
        const y = Math.random() * h;
        ctx.fillStyle = palette[(Math.random() * palette.length) | 0];
        ctx.globalAlpha = 0.25 + Math.random() * 0.55;
        ctx.fillRect(x, y, 4 + Math.random() * 26, 2 + Math.random() * 10);
      }
      ctx.globalAlpha = 1;
    };
    requestAnimationFrame(draw);
  }
})();
