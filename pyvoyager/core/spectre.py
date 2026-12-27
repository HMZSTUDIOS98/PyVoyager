"""Spectre Corruption — Roblox Forsaken (Summer Games) 4-phase theme module."""

from __future__ import annotations

from datetime import date
import html

SPECTRE_THEME_COLORS = {
    "window": "#0B0712",
    "surface": "#160E22",
    "raised": "#261838",
    "text": "#F4ECFF",
    "muted": "#B29CC8",
    "border": "#5A2444",
    "accent": "#E6396F",
    "selected_text": "#130714",
}

SPECTRE_PHASES = {
    1: {
        "key": "1",
        "label": "Week 1 — Yaklaşma (Encroachment)",
        "badge": "FORSAKEN // WEEK 1 · ENCROACHMENT",
        "subtitle": "Kulübe her zamankinden daha sessiz…",
        "window_title": "PyVoyager",
        "placeholder": "Sislerin içinde ara…",
        "lore_toast": "Week 1: Uzaktan bir şey kulübeyi izliyor…",
        "glitch_title": "",
        "colors": {
            "window": "#0D0B18",
            "surface": "#171429",
            "raised": "#241F3D",
            "text": "#EDE9FE",
            "muted": "#A69AC9",
            "border": "#483A73",
            "accent": "#A78BFA",
            "selected_text": "#120D24",
        },
        "accent": "#A78BFA",
        "secondary": "#7C3AED",
        "border": "#483A73",
        "radius": "12px",
        "border_style": "solid",
        "aura_opacity": "0.14",
        "scanline_opacity": "0.012",
        "glitch_period": "9s",
        "show_entity": False,
        "fractured": False,
    },
    2: {
        "key": "2",
        "label": "Week 2 — Çatlak (Fracture)",
        "badge": "FORSAKEN // WEEK 2 · FRACTURE",
        "subtitle": "Bozulma adaya yayılıyor. Duvarlar çatlıyor.",
        "window_title": "PyVoyager · Fracture",
        "placeholder": "Çatlakların arasından ara…",
        "lore_toast": "Week 2: Çerçevede çatlaklar belirdi.",
        "glitch_title": "",
        "colors": {
            "window": "#130815",
            "surface": "#210E24",
            "raised": "#331636",
            "text": "#FCE7F3",
            "muted": "#C998B4",
            "border": "#7A2352",
            "accent": "#EC4899",
            "selected_text": "#1C0714",
        },
        "accent": "#EC4899",
        "secondary": "#9D4EDD",
        "border": "#7A2352",
        "radius": "6px",
        "border_style": "solid",
        "aura_opacity": "0.22",
        "scanline_opacity": "0.024",
        "glitch_period": "6s",
        "show_entity": False,
        "fractured": False,
    },
    3: {
        "key": "3",
        "label": "Week 3 — ??? Varlığı (Kırmızı Aura)",
        "badge": "FORSAKEN // WEEK 3 · RED AURA",
        "subtitle": "O her anı izliyor. Bazıları geri dönmedi.",
        "window_title": "PyVoyager — [???]",
        "placeholder": "O her aramayı izliyor…",
        "lore_toast": "Week 3: ??? lobiye girdi.",
        "glitch_title": "???",
        "colors": {
            "window": "#0C0508",
            "surface": "#1A080E",
            "raised": "#2E0D17",
            "text": "#FFE4E8",
            "muted": "#D48E9B",
            "border": "#991B2E",
            "accent": "#FF2E4D",
            "selected_text": "#1A0408",
        },
        "accent": "#FF2E4D",
        "secondary": "#B91C1C",
        "border": "#991B2E",
        "radius": "4px",
        "border_style": "solid",
        "aura_opacity": "0.30",
        "scanline_opacity": "0.032",
        "glitch_period": "4.2s",
        "show_entity": True,
        "fractured": False,
    },
    4: {
        "key": "4",
        "label": "Week 4 — Lobi Çöküşü (Final Collapse)",
        "badge": "FORSAKEN // WEEK 4 · LOBBY COLLAPSE",
        "subtitle": "Güvenli alan kalmadı. Yeni bir başlangıç yaklaşıyor.",
        "window_title": "PyVoyager // COLLAPSE",
        "placeholder": "Çıkış yolu ara…",
        "lore_toast": "Week 4: Lobi çöküyor — tüm çıkışlar mühürlendi.",
        "glitch_title": "░░░",
        "colors": {
            "window": "#050204",
            "surface": "#110408",
            "raised": "#24060E",
            "text": "#FFF1F2",
            "muted": "#E07A86",
            "border": "#DC2626",
            "accent": "#FF1E38",
            "selected_text": "#120104",
        },
        "accent": "#FF1E38",
        "secondary": "#7F1D1D",
        "border": "#DC2626",
        "radius": "2px",
        "border_style": "dashed",
        "aura_opacity": "0.40",
        "scanline_opacity": "0.046",
        "glitch_period": "2.8s",
        "show_entity": True,
        "fractured": True,
    },
}

DEFAULT_SPECTRE_SHORTCUTS = [
    {"title": "Roblox", "url": "https://www.roblox.com"},
    {"title": "YouTube", "url": "https://www.youtube.com"},
    {"title": "GitHub", "url": "https://github.com"},
    {"title": "Google", "url": "https://www.google.com"},
]


def is_spectre_theme(theme: str) -> bool:
    return str(theme or "").strip().lower() == "spectre"


def resolve_spectre_phase(
    setting_value: str | int = "auto",
    start_date_str: str = "",
    today: date | None = None,
) -> int:
    """Resolve active Spectre phase (1..4) from manual selection or weekly auto progression."""
    raw = str(setting_value or "auto").strip().lower()
    if raw in ("1", "2", "3", "4"):
        return int(raw)
    current = today or date.today()
    if start_date_str:
        try:
            started = date.fromisoformat(start_date_str.strip())
            elapsed_days = max(0, (current - started).days)
            return min(4, 1 + elapsed_days // 7)
        except ValueError:
            pass
    return 1


def spectre_phase_spec(phase: int) -> dict:
    return SPECTRE_PHASES.get(int(phase), SPECTRE_PHASES[3])


def spectre_theme_colors(phase: int = 3) -> dict:
    """Return the full color palette for the requested Spectre phase (1..4)."""
    return dict(spectre_phase_spec(phase)["colors"])


def spectre_chrome_qss(phase: int = 3) -> str:
    """Extra QSS accents for the Spectre Corruption (Forsaken) toolbar."""
    spec = spectre_phase_spec(phase)
    c = spec["colors"]
    bstyle = spec["border_style"]
    rad = spec["radius"]
    extra_left = f" border-left: 3px solid {c['accent']};" if int(phase) >= 2 else ""
    return (
        f" QToolBar {{ background: {c['surface']}; border-bottom: 1px {bstyle} {c['border']}; }}"
        f" QToolButton {{ border-radius: {rad}; }}"
        f" QToolButton:hover {{ border: 1px {bstyle} {c['accent']}; background: {c['raised']}; }}"
        f" QToolButton#profileButton {{ background: {c['raised']}; border: 1px {bstyle} {c['accent']}; "
        f" color: {c['text']}; border-radius: 14px; font-weight: bold; padding: 0px; }}"
        f" QLineEdit#addressBar {{ background: {c['window']}; border: 1px {bstyle} {c['border']};{extra_left} border-radius: {rad}; }}"
        f" QLineEdit#addressBar:focus {{ border: 1px solid {c['accent']};{extra_left} }}"
    )


def spectre_address_bar_qss(phase: int = 3) -> str:
    spec = spectre_phase_spec(phase)
    c = spec["colors"]
    bstyle = spec["border_style"]
    rad = spec["radius"]
    left_accent = f" border-left: 3px solid {c['accent']};" if int(phase) >= 2 else ""
    return (
        f"QLineEdit {{ background: {c['window']}; color: {c['text']};"
        f" border: 1px {bstyle} {c['border']};{left_accent}"
        f" padding: 8px 16px; border-radius: {rad}; min-height: 20px;"
        f" selection-background-color: {c['accent']}; selection-color: {c['selected_text']}; }}"
        f" QLineEdit:focus {{ border: 1px solid {c['accent']};{left_accent} }}"
    )


def spectre_tabs_qss(phase: int = 3) -> str:
    spec = spectre_phase_spec(phase)
    c = spec["colors"]
    bstyle = spec["border_style"]
    rad = spec["radius"]
    top_bar = f" border-top: 2px solid {c['accent']};" if int(phase) >= 3 else ""
    return (
        f"QWidget#browserTabs {{ background: {c['window']}; }}"
        f" QWidget#browserTabs QWidget#tabHeader {{ background: {c['window']}; border-bottom: 1px {bstyle} {c['border']}; }}"
        f" QWidget#browserTabs QTabBar::tab {{"
        f" background: transparent; color: {c['muted']}; border: 1px solid transparent;"
        f" border-bottom: none; border-top-left-radius: {rad}; border-top-right-radius: {rad};"
        f" padding: 7px 14px; margin: 5px 2px 0 2px; }}"
        f" QWidget#browserTabs QTabBar::tab:hover {{"
        f" background: {c['raised']}; color: {c['text']}; border-color: {c['border']}; }}"
        f" QWidget#browserTabs QTabBar::tab:selected {{"
        f" background: {c['surface']}; color: {c['text']}; border: 1px {bstyle} {c['border']};{top_bar}"
        f" border-bottom: 1px solid {c['surface']}; margin-bottom: -1px; }}"
        f" QWidget#browserTabs QToolButton#newTabCornerButton {{"
        f" color: {c['accent']}; background: transparent; border: 0; border-radius: {rad}; padding: 6px; margin: 4px 6px; }}"
        f" QWidget#browserTabs QToolButton#newTabCornerButton:hover {{ background: {c['raised']}; }}"
        f" QWidget#browserTabs QToolButton#tabCloseButton {{"
        f" color: {c['muted']}; background: transparent; border: 0; border-radius: {rad}; }}"
        f" QWidget#browserTabs QToolButton#tabCloseButton:hover {{ color: {c['accent']}; background: {c['raised']}; }}"
    )


def spectre_status_pill_qss(phase: int = 3) -> str:
    spec = spectre_phase_spec(phase)
    c = spec["colors"]
    bstyle = spec["border_style"]
    rad = spec["radius"]
    left_accent = f" border-left: 3px solid {c['accent']};" if int(phase) >= 2 else ""
    return (
        f"QLabel#floatingStatusPill {{ background: {c['surface']}; color: {c['text']};"
        f" border: 1px {bstyle} {c['border']};{left_accent} border-radius: {rad}; padding: 4px 10px; font-size: 12px; }}"
    )


def build_spectre_dashboard_html(
    shortcuts: list[dict] | None = None,
    reduced_motion: bool = False,
    phase: int = 3,
) -> str:
    """Render the custom Roblox Forsaken Spectre Corruption new-tab dashboard."""
    spec = spectre_phase_spec(phase)
    items = shortcuts if shortcuts else DEFAULT_SPECTRE_SHORTCUTS
    cards_html = []
    for item in items[:8]:
        raw_url = str(item.get("url", "")).strip()
        if not raw_url.lower().startswith(("http://", "https://")):
            continue
        title = html.escape(str(item.get("title") or raw_url))
        href = html.escape(raw_url, quote=True)
        initial = html.escape((str(item.get("title") or raw_url).strip()[:1] or "•").upper())
        cards_html.append(
            f"<a class='tile' href='{href}'>"
            f"<span class='sigil'>{initial}</span>"
            f"<span class='label'>{title}</span>"
            f"</a>"
        )
    tiles_markup = "".join(cards_html)

    accent = spec["accent"]
    secondary = spec["secondary"]
    border = spec["border"]
    aura_op = spec["aura_opacity"]
    scan_op = spec["scanline_opacity"]
    glitch_period = spec["glitch_period"]
    badge_text = html.escape(spec["badge"])
    subtitle_text = html.escape(spec["subtitle"])

    fracture_css = (
        ".clock { transform: skewX(-4deg); letter-spacing: 0.08em; }"
        "main { border-style: dashed; box-shadow: 0 24px 70px rgba(0,0,0,.78), inset 0 0 42px rgba(255,36,66,.16); }"
        if spec["fractured"]
        else ""
    )

    anim_css = (
        ""
        if reduced_motion
        else (
            "@keyframes fogDrift{0%{transform:translate3d(-2%,0,0) scale(1);opacity:.55;}"
            "50%{transform:translate3d(2%,-1%,0) scale(1.04);opacity:.82;}"
            "100%{transform:translate3d(-2%,0,0) scale(1);opacity:.55;}}"
            f"@keyframes glitchPulse{{0%,92%,100%{{text-shadow:0 0 18px {accent}77,0 0 36px {secondary}44;}}"
            f"94%{{text-shadow:-3px 0 {accent},3px 0 {secondary};}}"
            f"96%{{text-shadow:3px 0 {accent},-3px 0 #7C3AED;}}}}"
            ".fog{animation:fogDrift 16s ease-in-out infinite;}"
            f".clock{{animation:glitchPulse {glitch_period} infinite;}}"
        )
    )

    entity_markup = ""
    entity_script = ""
    if spec["show_entity"]:
        entity_markup = (
            "<div class='entity-wrap'>"
            "<button type='button' id='entityBtn' class='entity-btn' title='???'>???</button>"
            "<span id='entityLine' class='entity-line'>Kırmızı auranın içinde sessizce bekliyor…</span>"
            "</div>"
            "<div id='heatFlash' class='heat-flash'></div>"
        )
        flash_js = (
            "line.textContent = '…bağlantı kesildi.';"
            if reduced_motion
            else (
                "flash.classList.add('active');"
                "setTimeout(() => { flash.classList.remove('active'); step = 0; "
                "line.textContent = 'Kırmızı auranın içinde sessizce bekliyor…'; }, 1100);"
            )
        )
        entity_script = f"""
    (() => {{
      const btn = document.getElementById('entityBtn');
      const line = document.getElementById('entityLine');
      const flash = document.getElementById('heatFlash');
      if (!btn || !line) return;
      const lines = [
        '??? : "O her anı izliyor. Hiçbir köşe güvenli değil."',
        '??? : "Artık yuvaya dönemeyen bir kod yavrusundan fazlası… istila ediyor ve tüketiyor."',
        '??? : "Çok fazla konuşuyorsun. O bunu istemiyor."'
      ];
      let step = 0;
      btn.addEventListener('click', () => {{
        if (step < lines.length) {{
          line.textContent = lines[step];
          step += 1;
        }} else {{
          line.textContent = '??? : [HEAT VISION]';
          {flash_js}
        }}
      }});
    }})();
"""

    return f"""<!doctype html>
<html lang="tr">
<head>
<meta charset="utf-8">
<title>Yeni Sekme — Spectre Corruption</title>
<style>
  :root {{
    --void: #0B0712;
    --surface: #160E22;
    --raised: #241636;
    --border: {border};
    --accent: {accent};
    --secondary: {secondary};
    --text: #F4ECFF;
    --muted: #B29CC8;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    min-height: 100vh;
    background: radial-gradient(circle at 20% 20%, rgba(176,102,255,.16), transparent 45%),
                radial-gradient(circle at 80% 75%, rgba(230,57,111,{aura_op}), transparent 48%),
                var(--void);
    color: var(--text);
    font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
    display: flex;
    align-items: center;
    justify-content: center;
    overflow: hidden;
  }}
  .fog {{
    position: fixed;
    inset: -8%;
    pointer-events: none;
    background:
      radial-gradient(ellipse at 30% 40%, rgba(230,57,111,{aura_op}), transparent 55%),
      radial-gradient(ellipse at 70% 60%, rgba(124,58,237,.16), transparent 55%);
  }}
  .scanlines {{
    position: fixed;
    inset: 0;
    pointer-events: none;
    background: repeating-linear-gradient(
      to bottom,
      rgba(255,255,255,{scan_op}) 0px,
      rgba(255,255,255,{scan_op}) 1px,
      transparent 2px,
      transparent 4px
    );
  }}
  main {{
    position: relative;
    z-index: 2;
    width: min(760px, 92vw);
    padding: 36px 32px;
    border-radius: 20px;
    background: rgba(22, 14, 34, 0.86);
    border: 1px solid var(--border);
    box-shadow: 0 24px 64px rgba(0,0,0,.64), inset 0 0 28px rgba(230,57,111,.10);
    text-align: center;
  }}
  .badge {{
    display: inline-block;
    font-size: 11px;
    letter-spacing: 0.22em;
    text-transform: uppercase;
    color: var(--accent);
    border: 1px solid var(--border);
    background: rgba(230,57,111,.12);
    padding: 5px 12px;
    border-radius: 999px;
    margin-bottom: 14px;
  }}
  .clock {{
    font-size: clamp(46px, 8vw, 72px);
    font-weight: 700;
    letter-spacing: 0.04em;
    margin: 0;
    color: var(--text);
  }}
  .subtitle {{
    margin: 6px 0 24px;
    color: var(--muted);
    font-size: 13px;
    letter-spacing: 0.06em;
  }}
  form {{
    display: flex;
    gap: 10px;
    margin: 0 auto 26px;
    max-width: 540px;
  }}
  input[type="text"] {{
    flex: 1;
    padding: 13px 16px;
    border-radius: 12px;
    border: 1px solid var(--border);
    background: rgba(11, 7, 18, 0.85);
    color: var(--text);
    font-size: 14px;
    outline: none;
  }}
  input[type="text"]:focus {{
    border-color: var(--accent);
    box-shadow: 0 0 0 3px rgba(230,57,111,.22);
  }}
  button[type="submit"] {{
    padding: 0 20px;
    border-radius: 12px;
    border: 1px solid var(--accent);
    background: linear-gradient(135deg, var(--accent), var(--secondary));
    color: #fff;
    font-weight: 600;
    cursor: pointer;
  }}
  .grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(128px, 1fr));
    gap: 12px;
  }}
  .tile {{
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 8px;
    padding: 14px 10px;
    border-radius: 14px;
    text-decoration: none;
    color: var(--text);
    background: rgba(36, 22, 54, 0.72);
    border: 1px solid rgba(90, 36, 68, 0.7);
    transition: transform .15s ease, border-color .15s ease, background .15s ease;
  }}
  .tile:hover {{
    transform: translateY(-2px);
    border-color: var(--accent);
    background: rgba(48, 25, 68, 0.92);
  }}
  .sigil {{
    width: 34px;
    height: 34px;
    border-radius: 10px;
    display: grid;
    place-items: center;
    font-weight: 700;
    background: linear-gradient(135deg, rgba(230,57,111,.28), rgba(176,102,255,.28));
    border: 1px solid var(--border);
    color: #FFD6E5;
  }}
  .label {{
    font-size: 12px;
    color: var(--muted);
    max-width: 100%;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }}
  .entity-wrap {{
    margin-top: 22px;
    padding-top: 14px;
    border-top: 1px solid rgba(127, 29, 58, 0.45);
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 10px;
    flex-wrap: wrap;
  }}
  .entity-btn {{
    padding: 4px 12px;
    border-radius: 999px;
    background: #09040A;
    color: #FF4D6D;
    border: 1px solid #FF2442;
    box-shadow: 0 0 14px rgba(255, 36, 66, 0.55);
    font-weight: 700;
    letter-spacing: 0.14em;
    cursor: pointer;
  }}
  .entity-line {{
    font-size: 12px;
    color: #E2B8C9;
  }}
  .heat-flash {{
    position: fixed;
    inset: 0;
    pointer-events: none;
    background: radial-gradient(circle, rgba(255, 36, 66, 0.72), rgba(120, 0, 20, 0.92));
    opacity: 0;
    transition: opacity .22s ease;
    z-index: 99;
  }}
  .heat-flash.active {{
    opacity: 1;
  }}
  {fracture_css}
  {anim_css}
</style>
</head>
<body>
  <div class="fog"></div>
  <div class="scanlines"></div>
  <main>
    <div class="badge">{badge_text}</div>
    <h1 class="clock" id="clock">--:--</h1>
    <p class="subtitle" id="dateLine">{subtitle_text}</p>
    <form action="https://www.google.com/search" method="GET">
      <input type="text" name="q" placeholder="Spectre ağında ara veya adres çubuğunu kullan…" autocomplete="off">
      <button type="submit">Ara</button>
    </form>
    <div class="grid">{tiles_markup}</div>
    {entity_markup}
  </main>
  <script>
    function tick() {{
      const now = new Date();
      const hh = String(now.getHours()).padStart(2, '0');
      const mm = String(now.getMinutes()).padStart(2, '0');
      document.getElementById('clock').textContent = hh + ':' + mm;
    }}
    tick();
    setInterval(tick, 15000);
    {entity_script}
  </script>
</body>
</html>"""


def build_spectre_status_html(phase: int = 3, reduced_motion: bool = False) -> str:
    """Render the secret '???' / 'spectre://status' corruption dossier page."""
    spec = spectre_phase_spec(phase)
    c = spec["colors"]
    entries = [
        (1, "Week 1 — Yaklaşma", "The Spectre adaya yaklaştı. Kulübe etrafında mor sis ve ilk atmosfer bozulmaları kaydedildi."),
        (2, "Week 2 — Çatlak", "Bozulma duvarlara sıçradı. Güvenli lobi çerçevesinde ilk kırılmalar ve çatlaklar oluştu."),
        (3, "Week 3 — ??? Varlığı", "Yapılar çökerken NPC'ler kayboldu. Kırmızı aura içindeki kolsuz '???' lobide belirdi."),
        (4, "Week 4 — Lobi Çöküşü", "Lobi tamamen harabeye döndü. Eski güvenli alan kapandı, yeni bir başlangıcın zemini atıldı."),
    ]
    rows = []
    for num, title, desc in entries:
        active_cls = "active" if num == int(phase) else ("past" if num < int(phase) else "locked")
        state = "ETKİN" if num == int(phase) else ("GEÇİLDİ" if num < int(phase) else "BEKLİYOR")
        rows.append(
            f"<div class='log {active_cls}'>"
            f"<div class='log-head'><strong>{html.escape(title)}</strong><span>{state}</span></div>"
            f"<p>{html.escape(desc)}</p></div>"
        )
    logs_html = "".join(rows)
    return f"""<!doctype html>
<html lang="tr"><head><meta charset="utf-8"><title>spectre://status</title>
<style>
  body{{margin:0;min-height:100vh;background:{c['window']};color:{c['text']};
  font-family:'Segoe UI',system-ui,sans-serif;display:flex;align-items:center;justify-content:center;padding:24px;}}
  .wrap{{width:min(680px,94vw);background:{c['surface']};border:1px {spec['border_style']} {c['border']};
  border-radius:{spec['radius']};padding:28px 30px;box-shadow:0 20px 56px rgba(0,0,0,.6);}}
  .tag{{font-size:11px;letter-spacing:.22em;color:{c['accent']};text-transform:uppercase;}}
  h1{{margin:8px 0 6px;font-size:24px;}}
  .sub{{margin:0 0 20px;color:{c['muted']};font-size:13px;}}
  .log{{padding:12px 14px;border-radius:8px;margin-bottom:10px;background:{c['window']};border:1px solid {c['border']};}}
  .log.active{{border-left:4px solid {c['accent']};background:{c['raised']};}}
  .log.locked{{opacity:.55;}}
  .log-head{{display:flex;justify-content:space-between;font-size:13px;margin-bottom:4px;}}
  .log-head span{{color:{c['accent']};font-size:11px;font-weight:700;letter-spacing:.1em;}}
  .log p{{margin:0;color:{c['muted']};font-size:12.5px;line-height:1.5;}}
</style></head><body>
<div class="wrap">
  <div class="tag">{html.escape(spec['badge'])}</div>
  <h1>Spectre Bozulma Günlüğü</h1>
  <p class="sub">{html.escape(spec['subtitle'])}</p>
  {logs_html}
</div></body></html>"""


def build_spectre_error_html(url_str: str, phase: int = 3) -> str:
    """Render a Forsaken-themed offline / connection-failed page."""
    spec = spectre_phase_spec(phase)
    c = spec["colors"]
    safe_url = html.escape(url_str or "", quote=True)
    safe_text = html.escape(url_str or "Bilinmeyen adres")
    return f"""<!doctype html>
<html lang="tr"><head><meta charset="utf-8"><title>Bağlantı kesildi</title>
<style>
  body{{margin:0;min-height:100vh;background:{c['window']};color:{c['text']};
  font-family:'Segoe UI',system-ui,sans-serif;display:flex;align-items:center;justify-content:center;padding:24px;}}
  .card{{max-width:520px;background:{c['surface']};border:1px {spec['border_style']} {c['border']};
  border-left:4px solid {c['accent']};border-radius:{spec['radius']};padding:28px 30px;}}
  .tag{{font-size:11px;letter-spacing:.2em;color:{c['accent']};text-transform:uppercase;}}
  h1{{margin:8px 0 10px;font-size:22px;}}
  p{{margin:0 0 16px;color:{c['muted']};font-size:13px;line-height:1.55;word-break:break-all;}}
  a.btn{{display:inline-block;padding:9px 18px;border-radius:8px;background:{c['accent']};
  color:{c['selected_text']};text-decoration:none;font-weight:700;font-size:13px;}}
</style></head><body>
<div class="card">
  <div class="tag">{html.escape(spec['badge'])}</div>
  <h1>Bağlantı Spectre Tarafından Kesildi</h1>
  <p>Bu adrese ulaşılamadı: <strong>{safe_text}</strong><br>İnternet bağlantını kontrol edip tekrar deneyebilirsin.</p>
  <a class="btn" href="{safe_url}">Yeniden dene</a>
</div></body></html>"""
