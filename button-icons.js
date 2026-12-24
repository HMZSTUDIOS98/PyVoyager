(() => {
  const paths = {
    download: 'M12 3v12m-5-5 5 5 5-5M4 17v4h16v-4',
    notes: 'M6 3h9l4 4v14H6zM14 3v5h5M9 12h7M9 16h7',
    features: 'M4 5h7v7H4zM14 5h6v7h-6zM4 15h7v6H4zM14 15h6v6h-6z',
    external: 'M13 5h6v6M19 5l-9 9M10 6H5v13h13v-5',
    people: 'M9 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zm-7 8v-2a7 7 0 0 1 14 0v2m1-15a4 4 0 0 1 0 8m2 2a6 6 0 0 1 3 5'
  };
  const selector = '.btn, .dl-pill, .release-quick-download, .release-actions a, .actions a';
  function decorate(node) {
    if (!(node instanceof Element) || !node.matches(selector) || node.querySelector('.button-icon')) return;
    const text = node.textContent.toLocaleLowerCase('tr-TR');
    const href = node.getAttribute('href') || '';
    let type;
    if (/indir|kurulumu/.test(text) || href.includes('/releases/download/')) type = 'download';
    else if (/sürüm|notları|releases/.test(text)) type = 'notes';
    else if (/özellik|projeleri|projeler/.test(text)) type = 'features';
    else if (/kanal|topluluk/.test(text)) type = 'people';
    else if (node.target === '_blank' || text.includes('↗')) type = 'external';
    if (!type) return;
    const ns = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(ns, 'svg');
    svg.setAttribute('class', 'button-icon');
    svg.setAttribute('viewBox', '0 0 24 24');
    svg.setAttribute('aria-hidden', 'true');
    svg.setAttribute('focusable', 'false');
    const path = document.createElementNS(ns, 'path');
    path.setAttribute('d', paths[type]);
    svg.append(path);
    node.prepend(svg);
  }
  function scan(root) {
    if (!(root instanceof Element)) return;
    decorate(root);
    root.querySelectorAll(selector).forEach(decorate);
  }
  scan(document.body);
  new MutationObserver(records => {
    for (const record of records) {
      if (record.target instanceof Element && record.target.matches(selector)) decorate(record.target);
      record.addedNodes.forEach(scan);
    }
  }).observe(document.body, { childList: true, subtree: true });
})();
