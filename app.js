(() => {
  const intro = document.getElementById('spawn-intro');
  const skip = document.getElementById('spawn-skip');
  if (intro) {
    if (document.documentElement.classList.contains('intro-skip')) {
      intro.remove();
    } else {
      const dismiss = () => {
        if (intro.classList.contains('done')) return;
        intro.classList.add('done');
        setTimeout(() => intro.remove(), 650);
      };
      if (skip) skip.addEventListener('click', dismiss);
      setTimeout(dismiss, 1850);
    }
  }

  const current = (location.pathname.split('/').pop() || 'index.html').toLowerCase();
  document.querySelectorAll('.nav a[data-page]').forEach((a) => {
    if (a.dataset.page === current) a.classList.add('active');
  });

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
