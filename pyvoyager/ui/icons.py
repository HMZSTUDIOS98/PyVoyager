"""PyVoyager's own compact toolbar icon set, derived from its blue/gold brand."""

from PyQt6.QtCore import QByteArray, Qt
from PyQt6.QtGui import QColor, QIcon, QPainter, QPixmap
from PyQt6.QtSvg import QSvgRenderer


_SHAPES = {
    "back": '<path d="M19 12H5m0 0 7-7m-7 7 7 7"/>',
    "forward": '<path d="M5 12h14m0 0-7-7m7 7-7 7"/>',
    "reload": '<path d="M20 7v5h-5M4.6 9a7.5 7.5 0 0 1 12.7-3L20 12M4 17v-5h5m10.4 3a7.5 7.5 0 0 1-12.7 3L4 12"/>',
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
}


def icon(name: str, theme: str = "dark", *, accent: bool = False) -> QIcon:
    """Render a crisp, theme-aware outline icon with a small brand accent."""
    colors = {
        "dark": {"line": "#DCEAF5", "accent": "#F9C34A"},
        "light": {"line": "#31566F", "accent": "#D99000"},
    }.get(theme, {"line": "#DCEAF5", "accent": "#F9C34A"})
    shape = _SHAPES.get(name, _SHAPES["more"])
    if name == "more":
        shape = shape % ((colors["line"],) * 3)
    # A small gold marker carries the brand accent without copying another browser's icon set.
    accent_path = '<circle cx="12" cy="5" r="1.7" fill="%s"/>' % colors["accent"]
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 24 24">'
        '<g fill="none" stroke="%s" stroke-width="1.8" stroke-linecap="round" '
        'stroke-linejoin="round">%s</g>%s</svg>'
        % (colors["line"], shape, accent_path if accent else "")
    )
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    pixmap = QPixmap(48, 48)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    renderer.render(painter)
    painter.end()
    return QIcon(pixmap)


def icon_color(theme: str = "dark") -> QColor:
    return QColor("#DCEAF5" if theme == "dark" else "#31566F")
