(() => {
  'use strict';

  const root = document.documentElement;
  let timer;
  let showcase;

  const memes = [
    '"GLORY TO THE SPAWN" — Family Home For the Reborn felsefesiyle format atmadan önce yedek alırsan disk de ikinci hayatına temiz başlar.',
    'Two Time\'ın Oblation çubuğu gibi: HMZtoHDD\'de DISM ve SFC adımları dolmadan gerçek sistem restorasyonu tamamlanmaz.',
    'Ghostfire Dagger sırt darbesi kadar keskin bir hamle: USB bellek aramayı bırakıp Windows imajını doğrudan hedef bölüme uygulamak.',
    'Aspen, Spawn tarikatının sırrını çözdüğünde çok geçti; sen hedef disk harfini seçmeden önce iki kez kontrol et ki sırrı yedeklerin ödemesin.',
    'The Spectre\'nin Followers of the Morning Star diyarından sağ çıkıp HMZtoHDD\'ye dönenlerin ortak duası: "Umarım OEM sürücü paketini seçmişimdir."',
    'Two Time ve Nightshade çiçeğinin gölgesinde bile tek gerçek değişmez: Çalışan sistemde hata çıkarsa çevrimdışı DISM onarımı her zaman hazırdır.',
    'Azurewrath (Sinbearer of Wrath) kadar öfkeli bir mavi ekranla karşılaşırsan panik yok — ISO temizleme profilleri ve onarım akışı seninle.',
    'Spawn kültünün en eski yasası: "Birinci kurulum başarısızsa Oblation\'ı doldur." PyVoyager yasası: "Sekmeleri sabitle, WARP DNS\'i açık tut, temiz kapat."',
    'Yıl dönümü yaması: Spawn amblemi GPU üzerinde kesintisiz dönüyor; 60fps canvas tuzağından sağ çıktık, disk sektörleri sapasağlam.'
  ];

  const characterLore = {
    twotime: [
      'Two Time (Family Home For the Reborn): Ghostfire Dagger ile Oblation çubuğunu doldurup ikinci hayata geçer — HMZtoHDD\'de ise DISM + SFC ikinci şansı verir.',
      'Two Time (Nightshade): Aspen\'i Nightshade çayırına götürdüğü günden kalan pişmanlığı taşır; sen bari yanlış disk bölümünü biçimlendirme.'
    ],
    azure: [
      'Azure / Aspen: Spawn tarikatının aslında sahte olduğunu keşfedince Two Time tarafından Nightshade çayırında kurban edildi ve The Spectre tarafından Azurewrath olarak diriltildi.',
      'Azurewrath (Sinbearer of Wrath): Followers of the Morning Star arasında dolaşırken bile bozuk Windows dosyalarını tek bakışta yakalar.'
    ]
  };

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
    const normPath = (location.pathname || '/').toLowerCase().replace(/index\.html$/, '');
    const isHome = normPath === '/pyvoyager/' || normPath === '/pyvoyager' || normPath === '/' || normPath === '';
    const hero = document.querySelector('main .hero');
    if (!hero || !isHome || showcase) return;

    const studioName = root.dataset.studio || 'PyVoyager';
    showcase = document.createElement('section');
    showcase.className = 'anniversary-showcase';
    showcase.setAttribute('aria-labelledby', 'anniversary-title');
    showcase.innerHTML = `<span class="anniv-spark" aria-hidden="true"></span>
      <span class="anniv-spark" aria-hidden="true"></span>
      <span class="anniv-spark" aria-hidden="true"></span>
      <span class="anniv-spark" aria-hidden="true"></span>
      <span class="anniv-spark" aria-hidden="true"></span>
      <div class="anniversary-inner">
        <div class="anniversary-copy">
          <div class="anniversary-header">
            <img class="anniversary-spawn-emblem" src="/PyVoyager/assets/forsaken-spawn.webp?v=hd" alt="" width="26" height="26" aria-hidden="true">
            <p class="anniversary-date">25 Aralık · 25 Ocak · Forsaken Yıl Dönümü</p>
          </div>
          <h2 id="anniversary-title">Yıl dönümü etkinliği</h2>
          <p class="anniversary-subtitle">GLORY TO THE SPAWN — Family Home For the Reborn özel görsel teması, portre lore kayıtları ve geliştirici mizahı.</p>
          <div class="anniversary-badges" aria-label="Etkinlik durum etiketleri">
            <span class="anniv-badge">Spawn Aktif</span>
            <span class="anniv-badge">Two Time · Oblation Hazır</span>
            <span class="anniv-badge">Azurewrath · Nightshade İzi</span>
            <span class="anniv-badge">${studioName} · Disk Korumalı</span>
          </div>
          <div class="anniversary-meme-box">
            <p class="anniversary-meme-text" id="anniversary-meme-text" aria-live="polite"></p>
            <button type="button" class="anniversary-meme-btn" id="anniversary-meme-btn">Yeni Forsaken Lore / Meme →</button>
          </div>
        </div>
        <div class="anniversary-art">
          <button type="button" class="anniv-portrait-card" data-character="twotime" aria-label="Two Time lore mesajını göster">
            <img src="/PyVoyager/assets/intro/two-time-portrait.webp" alt="Two Time" width="152" height="190">
            <span class="anniv-portrait-label">Two Time</span>
          </button>
          <button type="button" class="anniv-portrait-card" data-character="azure" aria-label="Azure lore mesajını göster">
            <img src="/PyVoyager/assets/intro/azure-event.webp" alt="Azure" width="152" height="190">
            <span class="anniv-portrait-label">Azure</span>
          </button>
        </div>
      </div>`;

    hero.insertAdjacentElement('afterend', showcase);

    const memeText = showcase.querySelector('#anniversary-meme-text');
    const memeBtn = showcase.querySelector('#anniversary-meme-btn');
    const portraitBtns = Array.from(showcase.querySelectorAll('.anniv-portrait-card[data-character]'));

    const storageKey = 'hmz_anniv_meme_idx:PyVoyager';
    let lastIdx = -1;
    try { lastIdx = Number(sessionStorage.getItem(storageKey)); } catch (e) {}
    let memeIdx = Math.floor(Math.random() * memes.length);
    if (memes.length > 1 && memeIdx === lastIdx) {
      memeIdx = (memeIdx + 1 + Math.floor(Math.random() * (memes.length - 1))) % memes.length;
    }
    try { sessionStorage.setItem(storageKey, String(memeIdx)); } catch (e) {}
    const charClicks = { twotime: 0, azure: 0 };
    memeText.textContent = memes[memeIdx];

    memeBtn.addEventListener('click', () => {
      memeIdx = (memeIdx + 1) % memes.length;
      memeText.textContent = memes[memeIdx];
      portraitBtns.forEach((btn) => btn.classList.remove('is-selected'));
    });

    portraitBtns.forEach((btn) => {
      btn.addEventListener('click', () => {
        const key = btn.dataset.character;
        const lines = characterLore[key];
        if (!lines) return;
        const count = charClicks[key] || 0;
        memeText.textContent = lines[count % lines.length];
        charClicks[key] = count + 1;
        portraitBtns.forEach((other) => other.classList.toggle('is-selected', other === btn));
      });
    });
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
