import logging
import os
import re

from PyQt6.QtCore import QEvent, Qt, QUrl, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPixmap
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget
from PyQt6.QtWebEngineCore import (
    QWebEngineCertificateError,
    QWebEngineNewWindowRequest,
    QWebEnginePage,
    QWebEngineProfile,
)
from PyQt6.QtWebEngineWidgets import QWebEngineView

from ..core import runtime

# Chrome Web Store URL pattern → extension ID (32 lowercase letters)
_WS_PATTERN = re.compile(
    r"(?:chromewebstore\.google\.com|chrome\.google\.com/webstore)"
    r"/detail/(?:[^/?#]+/)?([a-z]{32})",
    re.IGNORECASE,
)


class BrowserView(QWebEngineView):
    CONTEXT_MENU_TRANSLATIONS = {
        "Back": "Geri",
        "Forward": "İleri",
        "Reload": "Yeniden Yükle",
        "Reload page": "Sayfayı Yeniden Yükle",
        "Stop": "Durdur",
        "Save page": "Sayfayı Farklı Kaydet...",
        "View page source": "Sayfa Kaynağını Görüntüle",
        "Inspect": "Öğeyi İncele",
        "Inspect element": "Öğeyi İncele",
        "Undo": "Geri Al",
        "Redo": "Yinele",
        "Cut": "Kes",
        "Copy": "Kopyala",
        "Paste": "Yapıştır",
        "Paste and match style": "Yapıştır ve Stili Eşleştir",
        "Select all": "Tümünü Seç",
        "Open link in new tab": "Bağlantıyı Yeni Sekmede Aç",
        "Open link in new window": "Bağlantıyı Yeni Pencerede Aç",
        "Copy link address": "Bağlantı Adresini Kopyala",
        "Save link": "Bağlantıyı Farklı Kaydet...",
        "Save link as...": "Bağlantıyı Farklı Kaydet...",
        "Copy image": "Resmi Kopyala",
        "Copy image address": "Resim Adresini Kopyala",
        "Save image": "Resmi Farklı Kaydet...",
        "Save image as...": "Resmi Farklı Kaydet...",
        "Search with Google": "Google ile Ara",
        "Search with Bing": "Bing ile Ara",
        "Search with DuckDuckGo": "DuckDuckGo ile Ara",
    }

    def contextMenuEvent(self, event):
        menu = self.createStandardContextMenu()
        if not menu:
            return

        for action in menu.actions():
            clean_text = action.text().replace("&", "").strip()
            if clean_text in self.CONTEXT_MENU_TRANSLATIONS:
                action.setText(self.CONTEXT_MENU_TRANSLATIONS[clean_text])
            elif action.text() in self.CONTEXT_MENU_TRANSLATIONS:
                action.setText(self.CONTEXT_MENU_TRANSLATIONS[action.text()])

        main_win = self.window()
        theme = getattr(main_win, "theme", "dark")
        colors = runtime.THEME_COLORS.get(theme, runtime.THEME_COLORS["dark"])

        menu.setStyleSheet(
            "QMenu {"
            "  background-color: %(surface)s;"
            "  color: %(text)s;"
            "  border: 1px solid %(border)s;"
            "  padding: 5px;"
            "  font-size: 13px;"
            "}"
            "QMenu::item {"
            "  background-color: transparent;"
            "  color: %(text)s;"
            "  padding: 6px 28px 6px 24px;"
            "  border-radius: 4px;"
            "}"
            "QMenu::item:selected {"
            "  background-color: %(raised)s;"
            "  color: %(text)s;"
            "}"
            "QMenu::item:disabled {"
            "  color: %(muted)s;"
            "  background-color: transparent;"
            "}"
            "QMenu::separator {"
            "  height: 1px;"
            "  background-color: %(border)s;"
            "  margin: 4px 8px;"
            "}" % colors
        )
        menu.exec(event.globalPos())


class WebStoreBanner(QWidget):
    """Floating banner shown when user visits Chrome Web Store extension detail pages."""

    install_requested = pyqtSignal(str)  # emits extension ID

    def __init__(self, parent=None):
        super().__init__(parent)
        self._ext_id = ""
        self.setVisible(False)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(10)

        self.icon_label = QLabel()
        self.icon_label.setFixedSize(160, 56)
        art_path = os.path.join(runtime.APP_ASSETS_DIR, "banners", "extension_banner.png")
        pixmap = QPixmap(art_path)
        if not pixmap.isNull():
            self.icon_label.setPixmap(pixmap.scaled(
                self.icon_label.size(), Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            ))

        self.text_label = QLabel("Bu eklentiyi <b>PyVoyager</b>'a ekle")
        self.text_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        self.install_btn = QPushButton("PyVoyager'a Ekle")
        self.install_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.install_btn.setFixedHeight(32)
        self.install_btn.clicked.connect(self._on_install_clicked)

        layout.addWidget(self.icon_label)
        layout.addWidget(self.text_label, 1)
        layout.addWidget(self.install_btn)
        self.setLayout(layout)
        self._apply_style()

    def _apply_style(self, theme="dark"):
        colors = runtime.THEME_COLORS.get(theme, runtime.THEME_COLORS["dark"])
        self.setStyleSheet(
            "WebStoreBanner {"
            "  background: %(surface)s;"
            "  border-bottom: 2px solid %(accent)s;"
            "}"
            "QLabel { color: %(text)s; font-size: 13px; }"
            "QPushButton {"
            "  background: %(accent)s;"
            "  color: %(selected_text)s;"
            "  border: none;"
            "  border-radius: 6px;"
            "  padding: 0 16px;"
            "  font-size: 13px;"
            "  font-weight: bold;"
            "}"
            "QPushButton:hover { background: %(raised)s; }"
            "QPushButton:pressed { background: %(border)s; }" % colors
        )

    def set_theme(self, theme):
        self._apply_style(theme)

    def show_for(self, ext_id: str, name_hint: str = ""):
        self._ext_id = ext_id
        display = f"<b>{name_hint}</b>" if name_hint else "Bu eklenti"
        self.text_label.setText(f"{display} — PyVoyager'a eklemek ister misin?")
        self.setVisible(True)

    def hide_banner(self):
        self._ext_id = ""
        self.setVisible(False)

    def _on_install_clicked(self):
        if self._ext_id:
            self.install_requested.emit(self._ext_id)


# ---------------------------------------------------------------------------
# JavaScript injected into Chrome Web Store pages to suppress Google's
# "Switch to Chrome" dialog and patch the install button's data-item-id so
# we can read the extension ID easily from Python.
# ---------------------------------------------------------------------------
_WEBSTORE_JS = r"""
(function() {
    // Suppress "use Chrome" banner / redirect overlays
    var style = document.createElement('style');
    style.textContent = '[data-view="download-manager"], .EGBwpe, .VfPpkd-dgl2Hf-ppHlrf-sM5MNb { display:none!important; }';
    document.head.appendChild(style);

    // Extract extension ID from URL and store on window for Python to read
    var m = location.pathname.match(/\/detail\/(?:[^\/]+\/)?([a-z]{32})/i);
    window.__pyvoyager_ext_id = m ? m[1].toLowerCase() : '';

    // Intercept all clicks on the install / Add to Chrome button
    document.addEventListener('click', function(e) {
        var btn = e.target && e.target.closest(
            'button[jsaction*="InstallExtension"], '
            + '[data-action="install"], '
            + '.nVHTwe, .EEDJRb'
        );
        if (btn && window.__pyvoyager_ext_id) {
            e.preventDefault();
            e.stopImmediatePropagation();
            // Signal Python handler via title trick (QWebEnginePage.titleChanged)
            document.title = '__PYVOYAGER_INSTALL__:' + window.__pyvoyager_ext_id;
        }
    }, true);
})();
"""


class BrowserTab(QWidget):
    # Emitted when the Web Store "Add to Chrome" button is clicked via JS injection
    webstore_install_requested = pyqtSignal(str)  # extension ID

    def __init__(self, parent=None, profile=None, homepage="https://www.google.com"):
        super().__init__(parent)
        self._outer_layout = QVBoxLayout(self)
        self._outer_layout.setContentsMargins(0, 0, 0, 0)
        self._outer_layout.setSpacing(0)

        # Web Store install banner (hidden by default)
        self.ws_banner = WebStoreBanner(self)
        self.ws_banner.install_requested.connect(self.webstore_install_requested)
        self._outer_layout.addWidget(self.ws_banner)

        self.browser = BrowserView()

        if profile:
            self.browser.setPage(QWebEnginePage(profile, self.browser))

        self.browser.setUrl(QUrl(homepage))
        self._outer_layout.addWidget(self.browser, 1)
        self.setLayout(self._outer_layout)

        self.pinned = False
        self.browser.page().linkHovered.connect(self.link_hovered)
        self.browser.page().newWindowRequested.connect(self.new_window_requested)
        self.browser.page().certificateError.connect(self.certificate_error)
        self.browser.installEventFilter(self)

        # Web Store integration: show banner on detail pages, inject JS
        self.browser.urlChanged.connect(self._on_url_changed)
        self.browser.loadFinished.connect(self._on_load_finished)
        # Also listen for title changes so JS can signal "install" via title trick
        self.browser.page().titleChanged.connect(self._on_title_changed)

    def set_theme(self, theme):
        self.ws_banner.set_theme(theme)

    # ------------------------------------------------------------------
    # Web Store integration helpers
    # ------------------------------------------------------------------

    def _on_url_changed(self, url: QUrl):
        url_str = url.toString()
        m = _WS_PATTERN.search(url_str)
        if m:
            self.ws_banner.show_for(m.group(1).lower())
        else:
            self.ws_banner.hide_banner()

    def _on_load_finished(self, ok: bool):
        url_str = self.browser.url().toString()
        if _WS_PATTERN.search(url_str):
            self.browser.page().runJavaScript(_WEBSTORE_JS)

    def _on_title_changed(self, title: str):
        """JS signals install intent by setting document.title to __PYVOYAGER_INSTALL__:<id>."""
        PREFIX = "__PYVOYAGER_INSTALL__:"
        if title.startswith(PREFIX):
            ext_id = title[len(PREFIX):].strip().lower()
            if re.fullmatch(r"[a-z]{32}", ext_id):
                self.webstore_install_requested.emit(ext_id)
                # Restore the real title asynchronously
                self.browser.page().runJavaScript(
                    "document.title = document.querySelector('title') "
                    "? document.querySelector('h1') && document.querySelector('h1').textContent "
                    "  || document.title.replace(/^__PYVOYAGER_INSTALL__:[a-z]{32}/, '').trim() "
                    ": '';"
                )

    def eventFilter(self, obj, event):
        if (
            event.type() == QEvent.Type.MouseButtonRelease
            and event.button() == Qt.MouseButton.MiddleButton
        ):
            position = event.position().toPoint()
            script = (
                "(() => { const element = document.elementFromPoint(%d, %d); "
                "const link = element && element.closest('a[href]'); "
                "return link ? link.href : ''; })()"
                % (position.x(), position.y())
            )
            self.browser.page().runJavaScript(
                script,
                lambda href: self.window().add_new_tab(url=href) if href else None,
            )
            return True
        return super().eventFilter(obj, event)

    def new_window_requested(self, request: QWebEngineNewWindowRequest):
        main_window = self.window()
        if not request.isUserInitiated() or not hasattr(main_window, "add_new_tab"):
            return

        background = (
            request.destination()
            == QWebEngineNewWindowRequest.DestinationType.InNewBackgroundTab
        )
        new_tab = main_window.add_new_tab(url="about:blank", background=background)
        request.openIn(new_tab.browser.page())

    def link_hovered(self, link):
        main_window = self.window()
        status_bar = getattr(main_window, "status", None)
        if status_bar is None:
            return
        if link:
            status_bar.showMessage(link)
        else:
            status_bar.clearMessage()

    def certificate_error(self, error: QWebEngineCertificateError):
        url = error.url()
        logging.getLogger(__name__).warning(
            "TLS certificate rejected: host=%s error=%s main_frame=%s description=%s",
            url.host(),
            error.type(),
            error.isMainFrame(),
            error.description(),
        )
        if error.isMainFrame():
            main_window = self.window()
            status_bar = getattr(main_window, "status", None)
            if status_bar is not None:
                status_bar.showMessage(f"Güvenli bağlantı kurulamadı: {url.host()}", 12000)
            from PyQt6.QtWidgets import QMessageBox
            QMessageBox.warning(
                main_window,
                "Güvenli bağlantı engellendi",
                f"{url.host()} sitesinin sertifikası doğrulanamadı. Güvenliğiniz için sayfa açılmadı.\n\n{error.description()}",
            )
