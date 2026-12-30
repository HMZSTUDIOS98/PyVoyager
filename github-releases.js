(() => {
  'use strict';
  const owner = 'HMZSTUDIOS98';
  const projects = ['PyVoyager', 'HMZtoHDD'];
  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text) node.textContent = text;
    return node;
  };
  const link = (text, url, cls = 'btn') => {
    const a = el('a', cls, text);
    a.href = url;
    a.target = '_blank';
    a.rel = 'noopener noreferrer';
    return a;
  };
  const date = value => value ? new Intl.DateTimeFormat('tr-TR', {
    day: 'numeric', month: 'long', year: 'numeric'
  }).format(new Date(value)) : '';
  const releasesUrl = project => `https://github.com/${owner}/${project}/releases`;
  const installer = release => (release.assets || []).find(a => /\.exe$/i.test(a.name) && /setup|install/i.test(a.name))
    || (release.assets || []).find(a => /\.exe$/i.test(a.name));
  const apkAsset = release => (release.assets || []).find(a => /\.apk$/i.test(a.name));
  async function load(project) {
    const key = 'hmz-releases-v2:' + project;
    let cached;
    try { cached = JSON.parse(sessionStorage.getItem(key)); } catch {}
    if (cached && Date.now() - cached.time < 300000) return cached.data;
    try {
      const response = await fetch(`https://api.github.com/repos/${owner}/${project}/releases?per_page=30`, {
        headers: { Accept: 'application/vnd.github+json' }
      });
      if (!response.ok) throw new Error('GitHub ' + response.status);
      const data = (await response.json()).filter(r => !r.draft);
      try { sessionStorage.setItem(key, JSON.stringify({ time: Date.now(), data })); } catch {}
      return data;
    } catch (error) {
      if (cached?.data) return cached.data;
      throw error;
    }
  }
  function actions(release) {
    const box = el('div', 'release-actions actions');
    const exe = installer(release);
    const apk = apkAsset(release);
    if (exe) box.append(link(apk ? 'Windows (.exe) indir ↗' : 'Kurulumu indir ↗', exe.browser_download_url, 'btn primary'));
    if (apk) box.append(link('Android (.apk) indir ↗', apk.browser_download_url, 'btn release-btn-apk'));
    box.append(link('GitHub sürüm notları ↗', release.html_url));
    return box;
  }
  function renderFeed(target, project, data) {
    target.replaceChildren();
    if (!data.length) {
      target.append(el('p', '', 'Henüz yayımlanmış sürüm yok.'), link('GitHub Releases ↗', releasesUrl(project)));
      return;
    }
    const limit = Number(target.dataset.limit || 30);
    data.slice(0, limit).forEach((release, i) => {
      const card = el('article', target.dataset.compact ? 'strip-card' : 'release-box');
      card.dataset.project = project;
      const details = el('details', 'release-details');
      const row = el('div', 'release-row');
      const summary = el('summary', 'release-summary-toggle');
      const logo = el('img', 'release-project-logo');
      logo.src = '/PyVoyager/assets/' + (project === 'PyVoyager' ? 'pyvoyager-logo.webp' : 'hmztohdd-logo.webp');
      logo.alt = '';
      logo.width = 48;
      logo.height = 48;
      const heading = el('span', 'release-heading');
      heading.append(el('span', 'release-name', release.name || release.tag_name));
      heading.append(el('span', 'release-meta', [project, date(release.published_at),
        release.prerelease ? 'Ön sürüm' : '', i === 0 ? 'Son sürüm' : ''].filter(Boolean).join(' · ')));
      summary.append(logo, heading, el('span', 'release-chevron', '⌄'));
      const content = el('div', 'release-content');
      if (release.body) {
        content.append(window.HMZMarkdown
          ? window.HMZMarkdown.render(release.body)
          : el('div', 'github-release-notes', release.body));
      } else {
        content.append(el('p', '', 'Bu sürüm için açıklama bulunmuyor.'));
      }
      content.append(actions(release));
      details.append(summary, content);
      row.append(details);

      const quickBox = el('div', 'release-quick-actions');
      const exe = installer(release);
      const apk = apkAsset(release);
      if (exe && apk) {
        const dlExe = link('Windows ↓', exe.browser_download_url, 'release-quick-download');
        dlExe.setAttribute('aria-label', (release.name || release.tag_name) + ' Windows kurulumunu indir');
        const dlApk = link('Android APK ↓', apk.browser_download_url, 'release-quick-download release-quick-download-apk');
        dlApk.setAttribute('aria-label', (release.name || release.tag_name) + ' Android APK indir');
        quickBox.append(dlExe, dlApk);
      } else if (exe) {
        const dlExe = link('İndir ↓', exe.browser_download_url, 'release-quick-download');
        dlExe.setAttribute('aria-label', (release.name || release.tag_name) + ' indir');
        quickBox.append(dlExe);
      } else if (apk) {
        const dlApk = link('Android APK ↓', apk.browser_download_url, 'release-quick-download release-quick-download-apk');
        dlApk.setAttribute('aria-label', (release.name || release.tag_name) + ' Android APK indir');
        quickBox.append(dlApk);
      } else {
        const view = link('Sürümü gör ↗', release.html_url, 'release-quick-download');
        view.setAttribute('aria-label', (release.name || release.tag_name) + ' sürümünü gör');
        quickBox.append(view);
      }
      row.append(quickBox);
      card.append(row);
      target.append(card);
    });
  }
  function failure(target, project) {
    target.replaceChildren(el('p', '', 'Sürüm bilgileri şu anda alınamadı.'), link('GitHub Releases ↗', releasesUrl(project)));
  }
  function updateDownloads(project, release) {
    const exe = release && installer(release);
    const apk = release && apkAsset(release);
    document.querySelectorAll('a[data-release-download]').forEach(a => {
      if (a.dataset.releaseDownload !== project) return;
      a.href = exe?.browser_download_url || apk?.browser_download_url || release?.html_url || releasesUrl(project);
      if (a.dataset.releaseLabel !== undefined && release) a.textContent = release.tag_name + ' indir ↗';
    });
    document.querySelectorAll('a[data-release-download-apk]').forEach(a => {
      if (a.dataset.releaseDownloadApk !== project) return;
      if (apk) {
        a.href = apk.browser_download_url;
        a.hidden = false;
      } else {
        a.href = release?.html_url || releasesUrl(project);
      }
    });
    document.querySelectorAll('[data-release-version]').forEach(node => {
      if (node.dataset.releaseVersion === project && release) node.textContent = release.tag_name;
    });
  }
  projects.forEach(async project => {
    const targets = [...document.querySelectorAll('[data-release-feed]')].filter(n => n.dataset.releaseFeed === project);
    const relevant = targets.length || [...document.querySelectorAll('[data-release-download], [data-release-download-apk], [data-release-version]')]
      .some(n => n.dataset.releaseDownload === project || n.dataset.releaseDownloadApk === project || n.dataset.releaseVersion === project);
    if (!relevant) return;
    try {
      const data = await load(project);
      updateDownloads(project, data[0]);
      targets.forEach(target => renderFeed(target, project, data));
    } catch {
      targets.forEach(target => failure(target, project));
    }
  });
})();
