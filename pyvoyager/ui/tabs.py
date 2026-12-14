import logging
import os
import re

from PyQt6.QtCore import QEvent, QSize, Qt, QUrl, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPixmap
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QTabBar,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)
from PyQt6.QtWebEngineCore import (
    QWebEngineCertificateError,
    QWebEngineNewWindowRequest,
    QWebEnginePage,
    QWebEngineProfile,
)
from PyQt6.QtWebEngineWidgets import QWebEngineView

from ..core import runtime


class VoyagerTabBar(QTabBar):
    """Compact pinned tabs with readable, bounded-width regular tabs."""

    PINNED_TAB_DATA = "pyvoyager:pinned"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setExpanding(False)
        self.setUsesScrollButtons(True)
        self.setElideMode(Qt.TextElideMode.ElideRight)
        self.setIconSize(QSize(16, 16))
        self.setMovable(True)
        self.setDrawBase(False)

    def tabSizeHint(self, index):
        size = super().tabSizeHint(index)
        if self.tabData(index) == self.PINNED_TAB_DATA:
            return QSize(42, max(size.height(), 36))
        return QSize(min(max(size.width(), 132), 228), max(size.height(), 36))


class VoyagerTabWidget(QWidget):
    """Tab strip, navigation toolbar, and page stack in browser order."""

    currentChanged = pyqtSignal(int)
    tabCloseRequested = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(0)

        self._header = QWidget(self)
        self._header.setObjectName("tabHeader")
        self._header_layout = QHBoxLayout(self._header)
        self._header_layout.setContentsMargins(8, 2, 8, 0)
        self._header_layout.setSpacing(4)
        self._tab_bar = VoyagerTabBar(self._header)
        self._header_layout.addWidget(self._tab_bar)
        self._corner_widget = None
        self._layout.addWidget(self._header)

        self._toolbar = None
        self._tabs_closable = False
        self._close_buttons = {}
        self._stack = QStackedWidget(self)
        self._stack.setObjectName("browserPageStack")
        self._layout.addWidget(self._stack, 1)

        self._tab_bar.currentChanged.connect(self._on_current_changed)
        self._tab_bar.tabCloseRequested.connect(self.tabCloseRequested)
        self._tab_bar.tabMoved.connect(self._sync_stack_move)

    def _on_current_changed(self, index):
        if 0 <= index < self._stack.count():
            self._stack.setCurrentIndex(index)
        self.currentChanged.emit(index)

    def _sync_stack_move(self, source, target):
        if source == target or not (0 <= source < self._stack.count()):
            return
        current_widget = self._stack.currentWidget()
        moved_widget = self._stack.widget(source)
        self._stack.removeWidget(moved_widget)
        self._stack.insertWidget(target, moved_widget)
        if current_widget is not None:
            self._stack.setCurrentWidget(current_widget)
        self.currentChanged.emit(self._tab_bar.currentIndex())

    def set_toolbar(self, toolbar):
        if self._toolbar is toolbar:
            return
        if self._toolbar is not None:
            self._layout.removeWidget(self._toolbar)
            self._toolbar.setParent(None)
        self._toolbar = toolbar
        if toolbar is not None:
            self._layout.insertWidget(1, toolbar)

    def tabBar(self):
        return self._tab_bar

    def setCornerWidget(self, widget, corner=None):
        del corner  # The browser's sole corner control belongs at the tab row's right edge.
        if self._corner_widget is not None:
            self._header_layout.removeWidget(self._corner_widget)
        self._corner_widget = widget
        if widget is not None:
            widget.setParent(self._header)
            self._header_layout.addWidget(widget, 0, Qt.AlignmentFlag.AlignVCenter)
            self._header_layout.addStretch(1)

    def setTabsClosable(self, closable):
        self._tabs_closable = bool(closable)
        self._refresh_close_buttons()

    def _refresh_close_buttons(self):
        for index in range(self.count()):
            page = self.widget(index)
            pinned = self._tab_bar.tabData(index) == VoyagerTabBar.PINNED_TAB_DATA
            if not self._tabs_closable or pinned:
                self._tab_bar.setTabButton(
                    index, QTabBar.ButtonPosition.RightSide, None
                )
                continue
            button = self._close_buttons.get(page)
            if button is None:
                button = QToolButton(self._tab_bar)
                button.setObjectName("tabCloseButton")
                button.setText("×")
                button.setToolTip("Sekmeyi kapat")
                button.setAccessibleName("Sekmeyi kapat")
                button.setAutoRaise(True)
                button.setFixedSize(18, 18)
                button.clicked.connect(
                    lambda _checked=False, target=page:
                        self.tabCloseRequested.emit(self.indexOf(target))
                )
                self._close_buttons[page] = button
            self._tab_bar.setTabButton(
                index, QTabBar.ButtonPosition.RightSide, button
            )

    def addTab(self, widget, *args):
        index = self._stack.addWidget(widget)
        self._tab_bar.insertTab(index, *args)
        self._refresh_close_buttons()
        return index

    def insertTab(self, index, widget, *args):
        self._stack.insertWidget(index, widget)
        self._tab_bar.insertTab(index, *args)
        self._refresh_close_buttons()
        return index

    def removeTab(self, index):
        previous_index = self._tab_bar.currentIndex()
        previous_widget = self._stack.currentWidget()
        self._tab_bar.blockSignals(True)
        self._tab_bar.removeTab(index)
        widget = self._stack.widget(index)
        if widget is not None:
            self._stack.removeWidget(widget)
            button = self._close_buttons.pop(widget, None)
            if button is not None:
                button.deleteLater()
        self._tab_bar.blockSignals(False)
        current_index = self._tab_bar.currentIndex()
        self._refresh_close_buttons()
        if 0 <= current_index < self._stack.count():
            self._stack.setCurrentIndex(current_index)
        if current_index != previous_index or self._stack.currentWidget() is not previous_widget:
            self.currentChanged.emit(current_index)

    def count(self):
        return self._stack.count()

    def widget(self, index):
        return self._stack.widget(index)

    def currentWidget(self):
        return self._stack.currentWidget()

    def setCurrentWidget(self, widget):
        index = self._stack.indexOf(widget)
        if index >= 0:
            self._tab_bar.setCurrentIndex(index)

    def currentIndex(self):
        return self._tab_bar.currentIndex()

    def setCurrentIndex(self, index):
        self._tab_bar.setCurrentIndex(index)

    def indexOf(self, widget):
        return self._stack.indexOf(widget)

    def setTabText(self, index, text):
        self._tab_bar.setTabText(index, text)

    def tabText(self, index):
        return self._tab_bar.tabText(index)

    def setTabIcon(self, index, icon):
        self._tab_bar.setTabIcon(index, icon)

    def tabIcon(self, index):
        return self._tab_bar.tabIcon(index)

    def setTabToolTip(self, index, text):
        self._tab_bar.setTabToolTip(index, text)

    def tabToolTip(self, index):
        return self._tab_bar.tabToolTip(index)

    def setTabVisible(self, index, visible):
        self._tab_bar.setTabVisible(index, visible)

    def set_pinned(self, index, pinned):
        bar = self.tabBar()
        bar.setTabData(
            index,
            VoyagerTabBar.PINNED_TAB_DATA if pinned else None,
        )

        # Refresh close controls after pin changes; pinned tabs have no close button.
        self.setTabsClosable(False)
        self.setTabsClosable(True)
        for tab_index in range(self.count()):
            if bar.tabData(tab_index) == VoyagerTabBar.PINNED_TAB_DATA:
                bar.setTabButton(
                    tab_index,
                    QTabBar.ButtonPosition.RightSide,
                    None,
                )
        bar.updateGeometry()
        bar.update()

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
