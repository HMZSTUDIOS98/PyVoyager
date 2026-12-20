(() => {
  const mock = document.getElementById('browser-mock');
  if (!mock) return;
  const tabs = Array.from(mock.querySelectorAll('.mock-tab'));
  const url = mock.querySelector('#mock-url');
  const toggle = mock.querySelector('.tour-toggle');
  const cursor = mock.querySelector('.tour-cursor');
  if (!tabs.length || !url || !toggle || !cursor) return;

  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  let playing = !reduced.matches;
  let generation = 0;
  let current = 0;

  function updateSelection() {
    tabs.forEach((tab, i) => {
      const selected = tab.classList.contains('is-selected');
      tab.setAttribute('aria-pressed', String(selected));
      if (selected) current = i;
    });
  }

  function pointAt(element) {
    const box = mock.getBoundingClientRect();
    const target = element.getBoundingClientRect();
    cursor.style.transform = 'translate(' +
      (target.left - box.left + target.width * .7) + 'px,' +
      (target.top - box.top + target.height * .7) + 'px)';
    cursor.classList.add('visible');
  }

  const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
  function active(id) { return playing && !document.hidden && id === generation; }

  async function run(id) {
    while (active(id)) {
      const next = (current + 1) % tabs.length;
      pointAt(tabs[next]);
      await delay(650);
      if (!active(id)) return;
      tabs[next].click();
      updateSelection();
      const full = url.textContent;
      if (next !== 2) {
        url.textContent = '';
        for (let i = 1; i <= full.length; i++) {
          if (!active(id)) return;
          url.textContent = full.slice(0, i);
          await delay(24);
        }
      }
      await delay(2600);
    }
  }

  function stop() {
    generation++;
    cursor.classList.remove('visible');
    // Restore the selected tab's complete address if typing was interrupted.
    tabs[current].click();
    updateSelection();
  }

  function sync() {
    stop();
    toggle.textContent = playing ? 'Demoyu durdur' : 'Demoyu oynat';
    toggle.setAttribute('aria-pressed', String(!playing));
    if (playing && !document.hidden && !reduced.matches) run(generation);
  }

  tabs.forEach(tab => tab.addEventListener('click', event => {
    updateSelection();
    if (event.isTrusted) {
      playing = false;
      sync();
    }
  }));
  toggle.addEventListener('click', () => {
    playing = !playing;
    sync();
  });
  document.addEventListener('visibilitychange', sync);
  reduced.addEventListener('change', () => {
    playing = !reduced.matches;
    sync();
  });
  updateSelection();
  toggle.hidden = false;
  sync();
})();

