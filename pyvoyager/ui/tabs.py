import logging
import time

from PyQt6.QtCore import QEasingCurve, QEvent, QRectF, QSize, Qt, QTimer, QUrl, QVariantAnimation, pyqtSignal
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QTabBar,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)
from PyQt6.QtWebEngineCore import (
    QWebEngineContextMenuRequest,
    QWebEngineCertificateError,
    QWebEngineFullScreenRequest,
    QWebEngineNewWindowRequest,
    QWebEnginePage,
    QWebEngineProfile,
)
from PyQt6.QtWebEngineWidgets import QWebEngineView

from ..core import runtime
from ..core.engine import ENGINE_QT, ENGINE_WEBVIEW2
from ..core.privacy import permission_label
from ..core.webview2 import WebView2Host


class TabHeader(QWidget):
    """Themed strip behind the tab controls."""
    def paintEvent(self, event):
        if self.property("themeName") != "forsaken":
            super().paintEvent(event)
            return
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#100E10"))
        painter.setPen(QColor("#372429"))
        # Fine diagonal marks at the right edge suggest worn print.
        for x in range(max(0, self.width() - 180), self.width(), 9):
            painter.drawLine(x, 0, x - 18, self.height())
        painter.setPen(QColor("#8E4146"))
        painter.drawLine(0, self.height() - 1, self.width(), self.height() - 1)
        painter.end()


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
        self._indicator = QRectF()
        self._indicator_color = QColor("#72D8C5")
        # Animate the indicator independently of the tab bar's geometry.
        self._indicator_animation = QVariantAnimation(self)
        self._indicator_animation.setDuration(180)
        self._indicator_animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._indicator_animation.valueChanged.connect(self._move_indicator)
        self.currentChanged.connect(self._animate_indicator)
        self._width_tab = None
        self._width_factor = 1.0
        self._width_animation = QVariantAnimation(self)
        self._width_animation.setDuration(180)
        self._width_animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._width_animation.valueChanged.connect(self._resize_tab)
        self._width_animation.finished.connect(self._finish_width_animation)
        self._after_width_animation = None

    def _resize_tab(self, value):
        self._width_factor = float(value)
        self.updateGeometry()
        self.update()
        # Refresh QTabBar's cached layout when the size hint changes.
        if self._width_tab is not None and self._width_tab < self.count():
            self.setTabText(self._width_tab, self.tabText(self._width_tab))

    def _finish_width_animation(self):
        callback = self._after_width_animation
        index = self._width_tab
        self._after_width_animation = None
        self._width_tab = None
        self._width_factor = 1.0
        if index is not None and index < self.count():
            self.setTabText(index, self.tabText(index))
        self.updateGeometry()
        if callback:
            callback()

    def animate_tab_width(self, index, start, end, callback=None):
        if self._after_width_animation is not None:
            return
        self._width_animation.stop()
        self._width_tab = index
        self._after_width_animation = callback
        self._width_animation.setStartValue(float(start))
        self._width_animation.setEndValue(float(end))
        self._width_animation.start()

    def tabInserted(self, index):
        super().tabInserted(index)
        if hasattr(self, "_width_animation") and self.isVisible():
            self.animate_tab_width(index, 0.25, 1.0)

    def _move_indicator(self, rect):
        self._indicator = QRectF(rect)
        self.update()

    def _animate_indicator(self, index):
        self._indicator_animation.stop()
        if index < 0:
            self._move_indicator(QRectF())
            return
        target = QRectF(self.tabRect(index))
        if self._indicator.isEmpty() or not self.isVisible():
            self._move_indicator(target)
            return
        self._indicator_animation.setStartValue(self._indicator)
        self._indicator_animation.setEndValue(target)
        self._indicator_animation.start()

    def paintEvent(self, event):
        super().paintEvent(event)
        index = self.currentIndex()
        if index < 0:
            return
        rect = self._indicator if not self._indicator.isEmpty() else QRectF(self.tabRect(index))
        if rect.width() < 12:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self._indicator_color)
        painter.drawRoundedRect(QRectF(rect.left() + 8, rect.bottom() - 3,
                                       rect.width() - 16, 2), 1, 1)
        painter.end()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.currentIndex() >= 0:
            self._indicator_animation.stop()
            self._move_indicator(QRectF(self.tabRect(self.currentIndex())))

    def tabSizeHint(self, index):
        size = super().tabSizeHint(index)
        if self.tabData(index) == self.PINNED_TAB_DATA:
            return QSize(42, max(size.height(), 36))
        width = min(max(size.width(), 132), 228)
        if index == getattr(self, "_width_tab", None):
            width = max(24, round(width * self._width_factor))
        return QSize(width, max(size.height(), 36))


class VoyagerTabWidget(QWidget):
    """Tab strip, navigation toolbar, and page stack in browser order."""

    currentChanged = pyqtSignal(int)
    tabCloseRequested = pyqtSignal(int)
    new_tab_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(0)

        self._header = TabHeader(self)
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
        self._hovered_tab_index = -1
        self._tab_bar.setMouseTracking(True)
        self._tab_bar.installEventFilter(self)
        self._header.installEventFilter(self)
        self._tab_bar.currentChanged.connect(lambda _idx: self._refresh_close_buttons())
        self._closing_page = None
        self._pending_closes = []
        self._stack = QStackedWidget(self)
        self._stack.setObjectName("browserPageStack")
        self._layout.addWidget(self._stack, 1)

        self._tab_bar.currentChanged.connect(self._on_current_changed)
        self._tab_bar.tabCloseRequested.connect(self._request_animated_close)
        self._tab_bar.tabMoved.connect(self._sync_stack_move)

    def _on_current_changed(self, index):
        if 0 <= index < self._stack.count():
            self._stack.setCurrentIndex(index)
        self.currentChanged.emit(index)

    def _request_animated_close(self, index):
        page = self.widget(index)
        if page is None:
            return
        if self._closing_page is not None:
            if page is not self._closing_page and page not in self._pending_closes:
                self._pending_closes.append(page)
            return
        self._closing_page = page

        def finish():
            current_index = self.indexOf(page)
            if current_index >= 0:
                self.tabCloseRequested.emit(current_index)
            self._closing_page = None
            QTimer.singleShot(0, self._close_next_pending)

        self._tab_bar.animate_tab_width(index, 1.0, 0.18, finish)

    def _close_next_pending(self):
        while self._pending_closes and self._closing_page is None:
            page = self._pending_closes.pop(0)
            index = self.indexOf(page)
            if index >= 0:
                self._request_animated_close(index)
                break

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

    def set_chrome_visible(self, visible: bool):
        self._header.setVisible(visible)
        if self._toolbar is not None:
            self._toolbar.setVisible(visible)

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
                        self._request_animated_close(self.indexOf(target))
                )
                self._close_buttons[page] = button
            side = QTabBar.ButtonPosition.RightSide
            if self._tab_bar.tabButton(index, side) is not button:
                self._tab_bar.setTabButton(index, side, button)
            visible = index == self.currentIndex() or index == self._hovered_tab_index
            button.setVisible(visible)
            if visible:
                button.raise_()

    def eventFilter(self, obj, event):
        if obj is self._tab_bar:
            etype = event.type()
            if etype == QEvent.Type.MouseMove:
                hovered = self._tab_bar.tabAt(event.position().toPoint())
                if hovered != self._hovered_tab_index:
                    self._hovered_tab_index = hovered
                    self._refresh_close_buttons()
            elif etype == QEvent.Type.Leave:
                if self._hovered_tab_index != -1:
                    self._hovered_tab_index = -1
                    self._refresh_close_buttons()
            elif etype == QEvent.Type.MouseButtonRelease and event.button() == Qt.MouseButton.MiddleButton:
                idx = self._tab_bar.tabAt(event.position().toPoint())
                if idx >= 0:
                    self._request_animated_close(idx)
                    return True
            elif etype == QEvent.Type.MouseButtonDblClick and event.button() == Qt.MouseButton.LeftButton:
                if self._tab_bar.tabAt(event.position().toPoint()) < 0:
                    self.new_tab_requested.emit()
                    return True
        elif obj is self._header:
            if event.type() == QEvent.Type.MouseButtonDblClick and event.button() == Qt.MouseButton.LeftButton:
                self.new_tab_requested.emit()
                return True
        return super().eventFilter(obj, event)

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

        request = self.lastContextMenuRequest()
        owner = self.window()
        page_url = self.url()
        host = page_url.host().lower()
        is_youtube_video = (
            host == "youtu.be" and bool(page_url.path().strip("/"))
        ) or (
            (host == "youtube.com" or host.endswith(".youtube.com"))
            and (page_url.path() == "/watch" or page_url.path().startswith("/shorts/"))
        )
        if is_youtube_video and hasattr(owner, "choose_video_for_idm"):
            video_action = menu.addAction("Bu videoyu indir…")
            video_action.triggered.connect(
                lambda _checked=False, url=QUrl(page_url): owner.choose_video_for_idm(url)
            )
        if request is not None and hasattr(owner, "download_media_with_idm"):
            link_url = request.linkUrl()
            if link_url.isValid() and link_url.scheme().lower() in ("http", "https", "ftp") and link_url.host():
                link_action = menu.addAction("Bağlantıyı IDM ile indir")
                link_action.triggered.connect(
                    lambda _checked=False, url=QUrl(link_url): owner.download_media_with_idm(url)
                )
        if request is not None and request.mediaType() in (
            QWebEngineContextMenuRequest.MediaType.MediaTypeVideo,
            QWebEngineContextMenuRequest.MediaType.MediaTypeAudio,
        ):
            media_url = request.mediaUrl()
            owner = self.window()
            if hasattr(owner, "download_media_with_idm"):
                action = menu.addAction("Video / sesi IDM ile indir")
                if media_url.isValid() and media_url.scheme().lower() in ("http", "https"):
                    action.triggered.connect(lambda _checked=False, url=QUrl(media_url):
                                             owner.download_media_with_idm(url))
                else:
                    action.setText("IDM · Medya aktarımı hakkında")
                    action.triggered.connect(owner.show_idm_media_info)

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


class BrowserTab(QWidget):
    fullscreen_requested = pyqtSignal(QWebEngineFullScreenRequest)
    backend_unavailable = pyqtSignal(str)

    def __init__(
        self,
        parent=None,
        profile=None,
        homepage="https://www.google.com",
        engine=ENGINE_QT,
        user_data_dir="",
        incognito=False,
    ):
        super().__init__(parent)
        self._outer_layout = QVBoxLayout(self)
        self._outer_layout.setContentsMargins(0, 0, 0, 0)
        self._outer_layout.setSpacing(0)

        self.pinned = False
        self.is_webview2 = False
        self.sleeping = False
        self._sleep_url = ""
        self.last_active_at = time.monotonic()

        if engine == ENGINE_WEBVIEW2:
            host = WebView2Host(
                homepage=homepage,
                user_data_dir=user_data_dir,
                incognito=incognito,
                parent=self,
            )
            if host.is_available():
                self.browser = host
                self.is_webview2 = True
                host.backend_unavailable.connect(self.backend_unavailable.emit)
                self._outer_layout.addWidget(self.browser, 1)
                self.setLayout(self._outer_layout)
                return
            host.dispose()

        self.browser = BrowserView()

        if profile:
            self.browser.setPage(QWebEnginePage(profile, self.browser))

        self.browser.setUrl(QUrl(homepage))
        self._outer_layout.addWidget(self.browser, 1)
        self.setLayout(self._outer_layout)

        self.browser.page().linkHovered.connect(self.link_hovered)
        self.browser.page().newWindowRequested.connect(self.new_window_requested)
        self.browser.page().certificateError.connect(self.certificate_error)
        self.browser.page().featurePermissionRequested.connect(self.feature_permission_requested)
        self.browser.page().fullScreenRequested.connect(self.fullscreen_requested)
        self.browser.installEventFilter(self)

    def dispose(self):
        if hasattr(self.browser, "dispose"):
            self.browser.dispose()

    def touch_activity(self):
        self.last_active_at = time.monotonic()

    def sleep_tab(self) -> bool:
        if self.sleeping:
            return False
        current = self.browser.url().toString()
        if not current.startswith(("http://", "https://")):
            return False
        self._sleep_url = current
        self.sleeping = True
        self.browser.setUrl(QUrl("about:blank"))
        return True

    def wake_tab(self) -> bool:
        if not self.sleeping:
            return False
        target = self._sleep_url
        self.sleeping = False
        self._sleep_url = ""
        self.touch_activity()
        if target:
            self.browser.setUrl(QUrl(target))
        return True

    def navigate(self, url):
        self.browser.setUrl(QUrl(url))

    def current_url(self) -> QUrl:
        return self.browser.url()

    def current_title(self) -> str:
        return self.browser.title()

    def go_back(self):
        self.browser.back()

    def go_forward(self):
        self.browser.forward()

    def refresh_page(self):
        self.browser.reload()

    def set_theme(self, theme):
        pass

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
        error.rejectCertificate()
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

    def feature_permission_requested(self, security_origin: QUrl, feature):
        import html

        page = self.browser.page()
        origin_text = html.escape(security_origin.host() or security_origin.toString() or "Bu sayfa")
        label = permission_label(feature)
        from PyQt6.QtWidgets import QMessageBox
        answer = QMessageBox.question(
            self.window(),
            "Site izni isteği",
            f"<b>{origin_text}</b> sitesi şu izni istiyor:<br><br>• {label}<br><br>İzin verilsin mi?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        policy = (
            QWebEnginePage.PermissionPolicy.PermissionGrantedByUser
            if answer == QMessageBox.StandardButton.Yes
            else QWebEnginePage.PermissionPolicy.PermissionDeniedByUser
        )
        page.setFeaturePermission(security_origin, feature, policy)
