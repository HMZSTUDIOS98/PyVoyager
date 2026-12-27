"""PyVoyager's own compact toolbar icon set, derived from its blue/gold brand."""

from PyQt6.QtCore import QByteArray, QObject, QSettings, QSize, QTimer, Qt
from PyQt6.QtGui import QColor, QIcon, QMovie, QPainter, QPixmap, QTransform
from PyQt6.QtSvg import QSvgRenderer

from ..core import runtime
import os


def loading_speed_factor(value):
    return {"slow": 0.5, "normal": 1.0, "fast": 1.8}.get(str(value), 1.0)


class SpawnLoadingIcon(QObject):
    """Sekme yüklenirken Spawn simgesini döndürür."""

    def __init__(self, display_icon, parent=None):
        super().__init__(parent)
        self.display_icon = display_icon
        self.source = QPixmap(os.path.join(runtime.APP_ASSETS_DIR, "brand", "SpawnSymbol.webp"))
        self.source = self.source.scaled(32, 32, Qt.AspectRatioMode.KeepAspectRatio,
                                         Qt.TransformationMode.SmoothTransformation)
        self.timer = QTimer(self)
        self.timer.setInterval(32)
        self.timer.timeout.connect(self._tick)
        self.angle = 0
        self.site_icon = QIcon()
        self.movie = QMovie(os.path.join(runtime.APP_ASSETS_DIR, "Leafy.gif"), parent=self)
        self.movie.setScaledSize(QSize(32, 32))
        self.movie.frameChanged.connect(self._leafy_frame)
        self.loading = False
        self.art = str(QSettings("PyVoyager", "PyVoyager").value("appearance/loading_art", "spawn"))
        self.speed = str(QSettings("PyVoyager", "PyVoyager").value("appearance/loading_speed", "normal"))

    def set_speed(self, speed):
        self.speed = speed
        self.movie.setSpeed(round(100 * loading_speed_factor(speed)))

    def set_art(self, art):
        active = self.loading
        self.timer.stop()
        self.movie.stop()
        self.art = art
        if active:
            self._start_art()

    def _start_art(self):
        if self.art == "leafy":
            self.movie.setSpeed(round(100 * loading_speed_factor(self.speed)))
            self.movie.start()
        else:
            self._tick()
            self.timer.start()

    def _leafy_frame(self, _frame):
        if self.loading and self.art == "leafy":
            self.display_icon(QIcon(self.movie.currentPixmap()))

    def start(self):
        self.site_icon = QIcon()
        self.angle = 0
        self.loading = True
        self._start_art()

    def _tick(self):
        frame = self.source.transformed(QTransform().rotate(self.angle),
                                        Qt.TransformationMode.SmoothTransformation)
        self.display_icon(QIcon(frame))
        self.angle = (self.angle + 12 * loading_speed_factor(self.speed)) % 360

    def set_site_icon(self, site_icon):
        self.site_icon = site_icon
        if not self.loading:
            self.display_icon(site_icon)

    def finish(self):
        self.timer.stop()
        self.movie.stop()
        self.loading = False
        self.display_icon(self.site_icon)


_SHAPES = {
    "section_loading": '<circle cx="12" cy="12" r="8"/><path d="M12 7v5l4 2M18 4l2 3"/>',
    "section_general": '<rect x="3.5" y="4" width="17" height="16" rx="3"/><path d="M7.5 9h9M7.5 13h6M7.5 16h4"/>',
    "section_appearance": '<path d="M12 3a9 9 0 1 0 0 18h1a2.5 2.5 0 0 0 1.5-4.5 1.5 1.5 0 0 1 1-2.7H18a3 3 0 0 0 3-3A9 9 0 0 0 12 3Z"/><path d="M7.5 10h.1M10 6.8h.1M14 6.8h.1M17 9.5h.1"/>',
    "section_tabs": '<rect x="3" y="7" width="15" height="13" rx="2.5"/><path d="M7 7V5.5A2.5 2.5 0 0 1 9.5 3H18a3 3 0 0 1 3 3v8a3 3 0 0 1-3 3"/>',
    "section_downloads": '<path d="M12 3v11m-4-4 4 4 4-4M4 16v4h16v-4"/><path d="M8 17h8"/>',
    "section_extensions": '<rect x="3.5" y="3.5" width="7" height="7" rx="2"/><rect x="13.5" y="3.5" width="7" height="7" rx="2"/><rect x="3.5" y="13.5" width="7" height="7" rx="2"/><path d="M17 13v8m-4-4h8"/>',
    "section_updates": '<path d="M20 5v6h-6M19.4 11a7.5 7.5 0 1 0-2 6.3"/><path d="m9 12 2 2 4-5"/>',
    "back": '<path d="M19 12H5m0 0 6-6m-6 6 6 6"/>',
    "forward": '<path d="M5 12h14m0 0-6-6m6 6-6 6"/>',
    "reload": '<path d="M20 5v6h-6M19.4 11a7.5 7.5 0 1 0-2 6.3"/>',
    "home": '<path d="m3.5 10 8.5-7 8.5 7M5.5 9v11h13V9M9 20v-6h6v6"/>',
    "new_tab": '<rect x="3.5" y="4.5" width="13" height="15" rx="2.5"/><path d="M10 9v6m-3-3h6M19 9h2m-2 4h2"/>',
    "bookmark": '<path d="M6 4.5h12v16l-6-4-6 4z"/>',
    "downloads": '<path d="M12 3v11m0 0 4-4m-4 4-4-4M4 16v4h16v-4"/>',
    "extensions": '<path d="M8 4.5a2.5 2.5 0 1 1 5 0V7h4a1.5 1.5 0 0 1 1.5 1.5v3h-2a2.5 2.5 0 1 0 0 5h2v2A1.5 1.5 0 0 1 17 20h-4v-2a2.5 2.5 0 1 0-5 0v2H7a1.5 1.5 0 0 1-1.5-1.5V15h-1a2.5 2.5 0 1 1 0-5h1V8.5A1.5 1.5 0 0 1 7 7h1z"/>',
    "more": '<circle cx="12" cy="5" r="1.7" fill="%s" stroke="none"/><circle cx="12" cy="12" r="1.7" fill="%s" stroke="none"/><circle cx="12" cy="19" r="1.7" fill="%s" stroke="none"/>',
    "settings": '<path d="M12 8.5a3.5 3.5 0 1 0 0 7 3.5 3.5 0 0 0 0-7Z"/><path d="m19.4 15 .1.1 1.1 1.9-1.8 3.1-2.3-.1a7.8 7.8 0 0 1-1.5.9l-1.1 1.9h-3.6l-1.1-1.9a7.8 7.8 0 0 1-1.5-.9l-2.3.1-1.8-3.1 1.1-1.9a8 8 0 0 1 0-1.8l-1.1-1.9 1.8-3.1 2.3.1a7.8 7.8 0 0 1 1.5-.9l1.1-1.9h3.6l1.1 1.9a7.8 7.8 0 0 1 1.5.9l2.3-.1 1.8 3.1-1.1 1.9a8 8 0 0 1-.1 1.8Z" transform="translate(0 -2) scale(1 .92)"/>',
    "private": '<path d="M3 12s3.2-5.5 9-5.5 9 5.5 9 5.5-3.2 5.5-9 5.5S3 12 3 12Z"/><circle cx="12" cy="12" r="2.5"/><path d="M4 4l16 16"/>',
    "library": '<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v17H6.5A2.5 2.5 0 0 0 4 22zM4 5.5v14A2.5 2.5 0 0 1 6.5 17H20"/><path d="M8 7h8m-8 3h8"/>',
    "history": '<path d="M4 8V4m0 4h4M4.7 8a8 8 0 1 1-.2 7M12 7v5l3 2"/>',
    "reopen": '<path d="M4 8V4m0 4h4M4.7 8a8 8 0 1 1-.2 7M12 7v5l3 2"/>',
    "reading": '<path d="M3.5 5.5c3.3-1.4 5.9-.8 8.5 1v14c-2.6-1.8-5.2-2.4-8.5-1zM20.5 5.5c-3.3-1.4-5.9-.8-8.5 1v14c2.6-1.8 5.2-2.4 8.5-1z"/><path d="M7 9h2m6 0h2"/>',
    "screenshot": '<rect x="3" y="5.5" width="18" height="14" rx="2.5"/><circle cx="12" cy="12.5" r="3.5"/><path d="m7.5 5.5 1-2h7l1 2"/>',
    "search": '<circle cx="10.8" cy="10.8" r="6.3"/><path d="m15.5 15.5 5 5"/>',
    "pin": '<path d="m8 4 8 0-1 5 3 3v2H6v-2l3-3zM12 14v7"/>',
    "sound": '<path d="M4 10v4h4l5 4V6l-5 4z"/><path d="M17 9a5 5 0 0 1 0 6m2.5-9a9 9 0 0 1 0 12"/>',
    "mute": '<path d="M4 10v4h4l5 4V6l-5 4zM17 10l5 5m0-5-5 5"/>',
    "pause": '<path d="M8 5h3v14H8zM15 5h3v14h-3z"/>',
    "play": '<path d="m8 5 11 7-11 7z"/>',
    "close": '<path d="m6 6 12 12M18 6 6 18"/>',
    "shield": '<path d="M12 3 19 6v5c0 5-3 8-7 10-4-2-7-5-7-10V6z"/><path d="m9 12 2 2 4-4"/>',
    "lock": '<rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V7.5a4 4 0 0 1 8 0V11"/>',
    "unlock": '<rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V7.5a4 4 0 0 1 7.6-1.7"/>',
    "dns": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.6 3.8 2.6 14.2 0 18M12 3C9.4 6.8 9.4 17.2 12 21"/>',
    "dns_connected": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.6 3.8 2.6 14.2 0 18M12 3C9.4 6.8 9.4 17.2 12 21"/><path d="m8.2 12.2 2.3 2.3 5.3-5.3"/>',
    "dns_disconnected": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.6 3.8 2.6 14.2 0 18M12 3C9.4 6.8 9.4 17.2 12 21"/><path d="m8.5 8.5 7 7m0-7-7 7"/>',
    "dns_error": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.6 3.8 2.6 14.2 0 18M12 3C9.4 6.8 9.4 17.2 12 21"/><path d="M12 7.5v5.5m0 3h.01"/>',
    "vpn": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.6 3.8 2.6 14.2 0 18M12 3C9.4 6.8 9.4 17.2 12 21"/>',
    "vpn_connected": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.6 3.8 2.6 14.2 0 18M12 3C9.4 6.8 9.4 17.2 12 21"/><path d="m8.2 12.2 2.3 2.3 5.3-5.3"/>',
    "vpn_connecting": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.6 3.8 2.6 14.2 0 18M12 3C9.4 6.8 9.4 17.2 12 21"/><path d="M8 12h8"/>',
    "vpn_disconnected": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.6 3.8 2.6 14.2 0 18M12 3C9.4 6.8 9.4 17.2 12 21"/><path d="m8.5 8.5 7 7m0-7-7 7"/>',
    "vpn_error": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.6 3.8 2.6 14.2 0 18M12 3C9.4 6.8 9.4 17.2 12 21"/><path d="M12 7.5v5.5m0 3h.01"/>',
    "privacy": '<path d="M12 3 19 6v5c0 5-3 8-7 10-4-2-7-5-7-10V6z"/><path d="m9 12 2 2 4-4"/>',
    "appearance": '<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M4.9 4.9l1.4 1.4m11.4 11.4 1.4 1.4M2 12h2m16 0h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
    "updates": '<path d="M20 7v5h-5M4.5 9a8 8 0 0 1 13.6-3L20 8M4 17v-5h5m10.5 3a8 8 0 0 1-13.6 3L4 16"/>',
    "share": '<circle cx="18" cy="5" r="2.5"/><circle cx="6" cy="12" r="2.5"/><circle cx="18" cy="19" r="2.5"/><path d="m8.3 10.8 7.4-4.5m-7.4 7 7.4 4.5"/>',
    "translate": '<path d="M4 5h11M9.5 3v2m3.8 0c-.6 4.5-3.4 7.4-7.8 9m1-6c1.5 3.2 4 5.4 7.5 6.5M14 20l4-9 4 9m-6.5-3h5"/>',
    "split": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M12 4v16"/>',
    "game": '<rect x="3" y="8" width="18" height="9" rx="4"/><path d="M7 12.5h4M9 10.5v4"/><circle cx="15.5" cy="11.5" r="0.8"/><circle cx="17.5" cy="13.5" r="0.8"/>',
    "media": '<circle cx="12" cy="12" r="9"/><path d="m10 8.5 6 3.5-6 3.5z"/>',
    "sleep": '<path d="M19 14.5A7.5 7.5 0 0 1 9.5 5a7.5 7.5 0 1 0 9.5 9.5z"/>',
}


# Section artwork for the two special themes, drawn on a 24 px grid.
_FORSANKEN_SECTIONS = {
    "section_general": '<path d="M12 2 20 7 18 17 12 22 6 17 4 7Z M12 6v12 M8 10l4 3 4-3"/>',
    "section_appearance": '<path d="m12 2 3 6 6-2-3 6 4 4-7 1-3 5-3-5-7-1 4-4-3-6 6 2Z"/><circle cx="12" cy="12" r="3"/>',
    "section_tabs": '<path d="M2 12 7 7l5-2 5 2 5 5-5 5-5 2-5-2Z"/><path d="m12 8 3 4-3 4-3-4Z"/>',
    "section_downloads": '<path d="M9 3h6l-1 8h5l-7 8-7-8h5Z M3 19v3h18v-3"/>',
    "section_extensions": '<path d="M3 5h7V2h4v3h7v7h-3v4h3v5h-8v-3H9v3H3Z"/>',
    "section_updates": '<path d="M20 9V3l-3 3A8 8 0 0 0 4 11m0 4v6l3-3a8 8 0 0 0 13-5 M9 12l3-4 3 4-3 4Z"/>',
    "section_loading": '<path d="M12 2 15 8 22 12 15 16 12 22 9 16 2 12 9 8Z M12 8l4 4-4 4-4-4Z"/>',
}


def theme_swatch_icon(theme):
    """A small preview of PyVoyager's window, tab and accent colors."""
    from PyQt6.QtCore import QRectF
    colors = runtime.THEME_COLORS.get(theme, runtime.THEME_COLORS["dark"])
    pixmap = QPixmap(48, 48)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QColor(colors["border"]))
    painter.setBrush(QColor(colors["window"]))
    painter.drawRoundedRect(QRectF(3, 5, 42, 38), 7, 7)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(colors["surface"]))
    painter.drawRoundedRect(QRectF(7, 16, 34, 23), 4, 4)
    painter.setBrush(QColor(colors["accent"]))
    painter.drawRoundedRect(QRectF(9, 9, 16, 5), 2, 2)
    painter.drawRoundedRect(QRectF(12, 23, 24, 3), 1, 1)
    painter.end()
    return QIcon(pixmap)


def spectre_phase_icon(phase: int) -> QIcon:
    """Return the dedicated SVG badge icon for Spectre phase 1..4."""
    phase_num = max(1, min(4, int(phase)))
    asset = os.path.join(runtime.APP_ASSETS_DIR, "icons", "spectre", f"week{phase_num}.svg")
    if os.path.isfile(asset):
        with open(asset, encoding="utf-8") as source:
            svg = source.read()
        renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
        pixmap = QPixmap(48, 48)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        renderer.render(painter)
        painter.end()
        return QIcon(pixmap)
    return theme_swatch_icon("spectre")


def icon(name: str, theme: str = "dark", *, accent: bool = False, spectre_phase: int | None = None) -> QIcon:
    """Render a crisp, theme-aware outline icon with a small brand accent."""
    active_phase = None
    if theme == "spectre":
        from ..core.spectre import resolve_spectre_phase, spectre_theme_colors
        if spectre_phase is None:
            s = QSettings("PyVoyager", "PyVoyager")
            active_phase = resolve_spectre_phase(
                str(s.value("appearance/spectre_phase", "auto")),
                str(s.value("appearance/spectre_started", "")),
            )
        else:
            active_phase = max(1, min(4, int(spectre_phase)))
        sc = spectre_theme_colors(active_phase)
        colors = {"line": sc["text"], "accent": sc["accent"]}
    else:
        colors = {
            "dark": {"line": "#DCEAFB", "accent": "#72D8C5"},
            "light": {"line": "#28465D", "accent": "#16786B"},
            "forsaken": {"line": "#F8E9E8", "accent": "#E66B70"},
        }.get(theme, {"line": "#DCEAFB", "accent": "#72D8C5"})

    section_names = {"general", "appearance", "tabs", "downloads", "extensions", "updates", "loading"}
    section = name.removeprefix("section_") if name.startswith("section_") else ""
    asset = os.path.join(runtime.APP_ASSETS_DIR, "icons", "sections", section + ".svg")
    if section in section_names and os.path.isfile(asset) and theme != "spectre":
        with open(asset, encoding="utf-8") as source:
            svg = source.read().replace("#DCEAFB", colors["line"]).replace("#72D8C5", colors["accent"])
    else:
        if theme in ("forsaken", "spectre") and name in _FORSANKEN_SECTIONS:
            shape = _FORSANKEN_SECTIONS[name]
        else:
            shape = _SHAPES.get(name, _SHAPES["more"])
        if name == "more":
            shape = shape % ((colors["line"],) * 3)
        accent_path = '<circle cx="12" cy="5" r="1.7" fill="%s"/>' % colors["accent"]
        corruption_layer = ""
        if active_phase == 2:
            corruption_layer = (
                f'<path d="M4 19 20 5" fill="none" stroke="{colors["accent"]}" '
                'stroke-width="1.1" stroke-dasharray="3 2" opacity="0.65"/>'
            )
        elif active_phase == 3:
            corruption_layer = (
                f'<circle cx="12" cy="12" r="10.4" fill="none" stroke="{colors["accent"]}" '
                'stroke-width="1.1" stroke-dasharray="4 3" opacity="0.72"/>'
            )
        elif active_phase == 4:
            corruption_layer = (
                f'<g transform="translate(1.2,-0.8)" fill="none" stroke="{colors["accent"]}" '
                f'stroke-width="1.4" opacity="0.62">{shape}</g>'
            )
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 24 24">'
            '%s<g fill="none" stroke="%s" stroke-width="1.8" stroke-linecap="round" '
            'stroke-linejoin="round">%s</g>%s</svg>'
            % (corruption_layer, colors["line"], shape, accent_path if accent else "")
        )
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    pixmap = QPixmap(48, 48)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    renderer.render(painter)
    painter.end()
    result = QIcon(pixmap)
    if name.startswith("section_"):
        selected_color = runtime.THEME_COLORS.get(theme, runtime.THEME_COLORS["dark"])["selected_text"]
        selected_svg = svg.replace(colors["line"], selected_color).replace(colors["accent"], selected_color)
        selected_renderer = QSvgRenderer(QByteArray(selected_svg.encode("utf-8")))
        selected_pixmap = QPixmap(48, 48)
        selected_pixmap.fill(Qt.GlobalColor.transparent)
        selected_painter = QPainter(selected_pixmap)
        selected_renderer.render(selected_painter)
        selected_painter.end()
        result.addPixmap(selected_pixmap, QIcon.Mode.Selected)
    return result


def icon_color(theme: str = "dark") -> QColor:
    return QColor("#DCEAFB" if theme != "light" else "#28465D")
