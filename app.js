(() => {
  'use strict';

  // 1. Navigation Drawer & Active Page State
  const navToggle = document.querySelector('.nav-toggle');
  const nav = document.getElementById('main-nav');
  const drawerQuery = window.matchMedia('(max-width: 960px)');

  if (navToggle && nav) {
    const closeNav = ({ restoreFocus = false } = {}) => {
      if (!nav.classList.contains('open')) return;
      nav.classList.remove('open');
      navToggle.setAttribute('aria-expanded', 'false');
      navToggle.setAttribute('aria-label', 'Menüyü aç');
      if (restoreFocus) navToggle.focus();
    };

    const openNav = () => {
      nav.classList.add('open');
      navToggle.setAttribute('aria-expanded', 'true');
      navToggle.setAttribute('aria-label', 'Menüyü kapat');
    };

    navToggle.addEventListener('click', () => {
      if (nav.classList.contains('open')) {
        closeNav();
      } else {
        openNav();
      }
    });

    nav.querySelectorAll('a').forEach((link) => {
      link.addEventListener('click', () => closeNav());
    });

    document.addEventListener('keydown', (event) => {
      if (event.key === 'Escape' && nav.classList.contains('open')) {
        closeNav({ restoreFocus: true });
      }
    });

    document.addEventListener('pointerdown', (event) => {
      if (!nav.classList.contains('open')) return;
      if (nav.contains(event.target) || navToggle.contains(event.target)) return;
      closeNav();
    });

    const handleBreakpoint = (mq) => {
      if (!mq.matches) closeNav();
    };
    if (typeof drawerQuery.addEventListener === 'function') {
      drawerQuery.addEventListener('change', handleBreakpoint);
    }

    const normalizePath = (p) => {
      let path = (p || '/').toLowerCase().replace(/index\.html$/, '');
      if (!path.startsWith('/')) path = '/' + path;
      if (!path.endsWith('/')) path += '/';
      return path;
    };
    const currentPage = normalizePath(location.pathname);
    nav.querySelectorAll('a[data-page]').forEach((link) => {
      const isCurrent = normalizePath(link.dataset.page) === currentPage;
      link.classList.toggle('active', isCurrent);
      if (isCurrent) link.setAttribute('aria-current', 'page');
      else link.removeAttribute('aria-current');
    });
  }

  // 2. Interactive Browser Mockup Showcase
  const mock = document.getElementById('browser-mock');
  const urlEl = document.getElementById('mock-url');
  const statusEl = document.getElementById('mock-status');
  const titleEl = document.getElementById('mock-title');
  const descEl = document.getElementById('mock-desc');
  const noteEl = document.getElementById('mock-note');

  if (mock && urlEl && statusEl && titleEl && descEl) {
    const tabData = {
      main: {
        url: 'https://hmzstudios98.github.io/PyVoyager/',
        status: 'WARP DNS Hazır',
        title: 'PyQt6 + Qt WebEngine',
        desc: 'Sabitlenebilir sekmeler, yer imi içe/dışa aktarma ve arka planda hayalet süreç bırakmayan temiz kapanış.',
        note: 'RAM tüketimi için kahve molası gerektirmez.'
      },
      hub: {
        url: 'https://hmzstudios98.github.io/',
        status: 'Stüdyo Bağlı',
        title: 'HMZSTUDIOS98 Ekosistemi',
        desc: 'Ana stüdyo merkezi, açık kaynaklı araçlar, güncel sürümler ve topluluk bağlantıları tek çatı altında.',
        note: 'Tüm kardeş projeler aynı açık kaynak disiplinini paylaşır.'
      },
      bookmarks: {
        url: 'pyvoyager://bookmarks',
        status: 'JSON / HTML',
        title: 'Taşınabilir Yer İmi Yönetimi',
        desc: 'Yer imlerini sürükleyip düzenle; tek tıkla içe aktar veya yedek olarak dışa aktar.',
        note: '“Daha sonra okurum” klasörünü yargılamaz.'
      }
    };

    const tabs = Array.from(mock.querySelectorAll('.mock-tab[data-tab]'));

    const activateTab = (tab, moveFocus = false) => {
      const data = tabData[tab.dataset.tab];
      if (!data) return;

      tabs.forEach((btn) => {
        const selected = btn === tab;
        btn.classList.toggle('is-selected', selected);
        btn.setAttribute('aria-selected', String(selected));
        btn.setAttribute('tabindex', selected ? '0' : '-1');
      });

      urlEl.textContent = data.url;
      statusEl.textContent = data.status;
      titleEl.textContent = data.title;
      descEl.textContent = data.desc;
      if (noteEl) noteEl.textContent = data.note;
      if (moveFocus) tab.focus();
    };

    tabs.forEach((tab, index) => {
      tab.addEventListener('click', () => activateTab(tab, false));

      tab.addEventListener('keydown', (event) => {
        let nextIndex = null;
        if (event.key === 'ArrowRight') nextIndex = (index + 1) % tabs.length;
        else if (event.key === 'ArrowLeft') nextIndex = (index - 1 + tabs.length) % tabs.length;
        else if (event.key === 'Home') nextIndex = 0;
        else if (event.key === 'End') nextIndex = tabs.length - 1;

        if (nextIndex !== null) {
          event.preventDefault();
          activateTab(tabs[nextIndex], true);
        }
      });
    });
  }

  // 3. Back-to-top Visibility
  const toTop = document.querySelector('.to-top');
  if (toTop) {
    const syncToTop = () => {
      toTop.classList.toggle('visible', window.scrollY > 280);
    };
    window.addEventListener('scroll', syncToTop, { passive: true });
    syncToTop();
  }

  // 4. Download Feedback Toast
  const toast = document.createElement('div');
  toast.className = 'dl-toast';
  toast.setAttribute('role', 'status');
  toast.setAttribute('aria-live', 'polite');

  const topRow = document.createElement('div');
  topRow.className = 'dl-toast-top';

  const toastTitle = document.createElement('strong');
  toastTitle.textContent = 'PyVoyager · İndirme başlatılıyor';

  const closeBtn = document.createElement('button');
  closeBtn.type = 'button';
  closeBtn.className = 'dl-toast-close';
  closeBtn.textContent = 'Kapat';

  const toastBody = document.createElement('p');
  toastBody.textContent = '47 sekme açmadan önce bile hızlı. Kurulum ve geri bildirimlerin GitHub’da her zaman başımızın üstünde.';

  topRow.append(toastTitle, closeBtn);
  toast.append(topRow, toastBody);
  document.body.appendChild(toast);

  let toastTimer = null;
  const hideToast = () => {
    toast.classList.remove('show');
    if (toastTimer) {
      clearTimeout(toastTimer);
      toastTimer = null;
    }
  };

  closeBtn.addEventListener('click', hideToast);

  document.addEventListener('click', (event) => {
    const link = event.target.closest('a[href*="/releases/download/"], a[data-release-download], a[data-release-download-apk], a.dl-pill');
    if (!link) return;

    const isApk = link.hasAttribute('data-release-download-apk') || link.classList.contains('release-quick-download-apk') || link.classList.contains('release-btn-apk');
    if (isApk) {
      toastTitle.textContent = 'PyVoyager Android · APK hazırlanıyor';
      toastBody.textContent = 'Cebinde gereksiz telemetri değil, sade web deneyimi taşı. GitHub sürüm paketi açılıyor.';
    } else {
      toastTitle.textContent = 'PyVoyager · İndirme başlatılıyor';
      toastBody.textContent = 'Sekmeleri suçlamadan önce hafif bir tarayıcı dene. Deneyimin ve her geri bildirimin bizim için çok değerli.';
    }

    toast.classList.add('show');
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(hideToast, 6500);
  });
})();
