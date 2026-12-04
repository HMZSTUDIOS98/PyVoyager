import os
from urllib.parse import quote

from PyQt6.QtCore import QProcess, QSettings, QSize, QStandardPaths, QTimer, Qt, QUrl
from PyQt6.QtGui import QAction, QColor, QDesktopServices, QIcon, QPalette
from PyQt6.QtWidgets import (
    QApplication,
    QFileDialog,
    QMainWindow,
    QMessageBox,
    QSplitter,
    QStatusBar,
    QStyle,
    QTabWidget,
    QToolBar,
    QLineEdit,
    QMenu,
    QInputDialog,
    QProgressDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)
from PyQt6.QtWebEngineCore import QWebEngineDownloadRequest, QWebEngineProfile, QWebEngineSettings

from ..core import runtime
from ..core.updates import UpdateController
from ..extensions import ExtensionManager, ExtensionsDialog
from .downloads import DownloadsBar
from .settings_dialog import AnimatedCharacter, SettingsDialog
from .tabs import BrowserTab


class PyVoyager(QMainWindow):
    def __init__(self, incognito=False):
        super().__init__()
        self.incognito = incognito
        self.setWindowTitle("PyVoyager — Gizli" if incognito else "PyVoyager")
        self.setWindowIcon(QIcon(runtime.APP_ICON_PATH))
        self.setGeometry(100, 100, 1200, 800)

        self.settings = QSettings("PyVoyager", "PyVoyager")
        self._closed_tabs = []
        self._private_windows = []
        default_download_directory = QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.DownloadLocation
        )
        self.homepage = str(self.settings.value("homepage", "https://www.google.com"))
        self.search_engine = str(self.settings.value(
            "search_engine", "https://www.google.com/search?q={query}"
        ))
        self.download_directory = str(self.settings.value(
            "download_directory", default_download_directory
        ))
        self.ask_download_location = self.settings.value(
            "ask_download_location", True, type=bool
        )
        default_idm_executable = runtime.default_idm_executable()
        self.idm_executable = str(self.settings.value(
            "idm_executable", default_idm_executable
        ))
        self.use_idm = self.settings.value(
            "use_idm", os.path.isfile(default_idm_executable), type=bool
        )
        self.theme = str(self.settings.value("theme", "dark"))
        self.restore_tabs = self.settings.value("session/restore_tabs", True, type=bool)
        self.force_dark_pages = self.settings.value("appearance/force_dark_pages", False, type=bool)
        self._color_scheme_worker = None
        self._cdp_connections = {}
        self._pending_color_scheme = None
        self._color_scheme_timer = QTimer(self)
        self._color_scheme_timer.setSingleShot(True)
        self._color_scheme_timer.timeout.connect(self.sync_page_color_scheme)

        self.web_profile = QWebEngineProfile(self) if incognito else QWebEngineProfile("PyVoyager", self)
        self.web_profile.setHttpCacheType(
            QWebEngineProfile.HttpCacheType.MemoryHttpCache if incognito
            else QWebEngineProfile.HttpCacheType.DiskHttpCache
        )
        self.web_profile.setPersistentCookiesPolicy(
            QWebEngineProfile.PersistentCookiesPolicy.NoPersistentCookies if incognito
            else QWebEngineProfile.PersistentCookiesPolicy.AllowPersistentCookies
        )
        self.web_profile.settings().setAttribute(
            QWebEngineSettings.WebAttribute.ForceDarkMode,
            self.force_dark_pages,
        )

        # Chrome Web Mağazası'nın "Chrome'a geçin" uyarısını engellemek için User-Agent ayarı
        current_ua = self.web_profile.httpUserAgent()
        chrome_ua = current_ua.replace("PyVoyager", "").strip()
        if "Chrome/" not in chrome_ua:
            chrome_ua += " Chrome/120.0.0.0 Safari/537.36"
        self.web_profile.setHttpUserAgent(chrome_ua)

        # Extension manager — loads and re-enables previously installed extensions
        _ext_storage = os.path.join(
            QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation),
            "extensions",
        )
        self.extension_manager = ExtensionManager(_ext_storage)
        _qem = None if incognito else self.web_profile.extensionManager()
        # Build a lookup of which ext_ids should be enabled after load
        _should_enable = {
            ext_id for ext_id, ext in self.extension_manager.extensions.items()
            if ext.get("enabled", True)
        }

        def _on_startup_load(ext_info):
            if ext_info.id() in _should_enable:
                try:
                    _qem.setExtensionEnabled(ext_info, True)
                except Exception:
                    pass

        if _qem is not None:
            _qem.loadFinished.connect(_on_startup_load)

        for ext_id, ext in (() if incognito else self.extension_manager.extensions.items()):
            path = ext.get("path", "")
            if path and os.path.isdir(path):
                try:
                    _qem.loadExtension(path)
                except Exception:
                    pass
        self.web_profile.downloadRequested.connect(self.handle_download)

        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.tabs.currentChanged.connect(self.update_current_tab)
        self.tabs.tabBar().setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tabs.tabBar().customContextMenuRequested.connect(self.show_tab_context_menu)

        self.downloads_panel = DownloadsBar()
        self.splitter = QSplitter(Qt.Orientation.Vertical)
        self.splitter.addWidget(self.tabs)
        self.splitter.addWidget(self.downloads_panel)
        self.update_notice = QFrame()
        self.update_notice.setObjectName("updateNotice")
        notice_layout = QHBoxLayout(self.update_notice)
        notice_layout.setContentsMargins(14, 8, 10, 8)
        notice_layout.setSpacing(8)
        self.update_notice_label = QLabel()
        self.update_notice_label.setObjectName("updateNoticeLabel")
        self.update_notice_label.setWordWrap(True)
        notice_layout.addWidget(self.update_notice_label, 1)
        self.update_release_button = QPushButton("Yenilikler")
        self.update_release_button.clicked.connect(self.open_update_release)
        notice_layout.addWidget(self.update_release_button)
        self.update_install_button = QPushButton("İndir ve kur")
        self.update_install_button.setObjectName("updateInstallButton")
        self.update_install_button.clicked.connect(self.begin_update_download)
        notice_layout.addWidget(self.update_install_button)
        self.update_later_button = QToolButton()
        self.update_later_button.setText("Daha sonra")
        self.update_later_button.clicked.connect(self.dismiss_update_notice)
        notice_layout.addWidget(self.update_later_button)
        self.update_notice.hide()

        central_widget = QWidget()
        central_layout = QVBoxLayout(central_widget)
        central_layout.setContentsMargins(0, 0, 0, 0)
        central_layout.setSpacing(0)
        central_layout.addWidget(self.update_notice)
        central_layout.addWidget(self.splitter, 1)
        self.setCentralWidget(central_widget)

        self.toolbar = QToolBar()
        self.addToolBar(self.toolbar)
        self.url_bar = QLineEdit()
        self.url_bar.returnPressed.connect(self.navigate_to_url)

        self.status = QStatusBar()
        self.setStatusBar(self.status)

        self.init_ui()
        self.apply_interface_theme()
        session = (
            self.settings.value("session/tabs", [], type=list)
            if not incognito and self.restore_tabs else []
        )
        session = [url for url in session if isinstance(url, str) and url.startswith(("http://", "https://"))]
        if session:
            for url in session:
                self.add_new_tab(url, background=True)
            self.tabs.setCurrentIndex(0)
        else:
            self.add_new_tab()

        self.update_controller = None
        self.update_timer = None
        if not self.incognito:
            self.update_controller = UpdateController(self)
            self.update_controller.update_available.connect(self.handle_update_available)
            self.update_controller.check_failed.connect(self.handle_update_check_failed)
            self.update_controller.download_progress.connect(self.update_download_progress)
            self.update_controller.download_verified.connect(self.handle_verified_setup)
            self.update_controller.download_failed.connect(self.handle_update_download_failed)
            self.update_timer = QTimer(self)
            self.update_timer.setInterval(60 * 60 * 1000)
            self.update_timer.timeout.connect(self.check_for_updates)
            self.update_timer.start()
            QTimer.singleShot(4000, self.check_for_updates)

    def init_ui(self):
        self.toolbar.setMovable(False)
        self.toolbar.setFloatable(False)
        self.toolbar.setIconSize(QSize(18, 18))
        self.toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        actions = (
            (QStyle.StandardPixmap.SP_ArrowBack, "Geri", self.go_back),
            (QStyle.StandardPixmap.SP_ArrowForward, "İleri", self.go_forward),
            (QStyle.StandardPixmap.SP_BrowserReload, "Yenile", self.refresh_page),
            (QStyle.StandardPixmap.SP_DirHomeIcon, "Ana sayfa", self.navigate_home),
        )
        for icon, text, callback in actions:
            action = QAction(self.style().standardIcon(icon), text, self)
            action.setToolTip(text)
            action.triggered.connect(callback)
            self.toolbar.addAction(action)

        new_tab_action = QAction(
            self.style().standardIcon(QStyle.StandardPixmap.SP_FileDialogNewFolder),
            "Yeni sekme",
            self,
        )
        new_tab_action.setToolTip("Yeni sekme")
        new_tab_action.triggered.connect(self.add_new_tab)
        self.toolbar.addAction(new_tab_action)

        self.url_bar.setObjectName("addressBar")
        self.url_bar.setPlaceholderText("Ara veya web adresi gir")
        self.url_bar.setMinimumWidth(320)
        self.url_bar.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.toolbar.addWidget(self.url_bar)

        bookmark_action = QAction(
            self.style().standardIcon(QStyle.StandardPixmap.SP_DialogSaveButton),
            "Yer imlerine ekle",
            self,
        )
        bookmark_action.setToolTip("Yer imlerine ekle")
        bookmark_action.triggered.connect(lambda: self.save_library_entry("bookmarks"))
        self.toolbar.addAction(bookmark_action)

        downloads_action = QAction(
            self.style().standardIcon(QStyle.StandardPixmap.SP_DialogOpenButton),
            "İndirilenler",
            self,
        )
        downloads_action.setToolTip("İndirilenler")
        downloads_action.triggered.connect(self.toggle_downloads_panel)
        self.toolbar.addAction(downloads_action)

        self.private_action = QAction("Gizli pencere", self)
        self.private_action.triggered.connect(self.open_private_window)
        self.bookmarks_menu = QMenu("Yer İmleri", self)
        self.history_menu = QMenu("Geçmiş", self)
        self.reading_menu = QMenu("Okuma Listesi", self)
        self.library_menu = QMenu("Kitaplık", self)
        self.library_menu.addMenu(self.bookmarks_menu)
        self.library_menu.addMenu(self.history_menu)
        self.library_menu.addMenu(self.reading_menu)
        self.refresh_library_menus()
        self.bookmarks_menu.addSeparator()
        self.bookmarks_menu.addAction("Yer imlerini dışa aktar…", self.export_bookmarks)
        self.bookmarks_menu.addAction("Yer imlerini içe aktar…", self.import_bookmarks)
        self.reopen_tab_action = QAction("Son kapatılan sekmeyi aç", self)
        self.reopen_tab_action.triggered.connect(self.reopen_last_tab)
        self.reopen_tab_action.setEnabled(False)
        self.tabs_search = QLineEdit()
        self.tabs_search.setPlaceholderText("Sekmelerde ara…")
        self.tabs_search.textChanged.connect(self.filter_tabs)
        self.audio_action = QAction("Sekme sesini aç/kapat", self)
        self.audio_action.triggered.connect(self.toggle_current_tab_audio)

        self.pin_tab_action = QAction("Sekmeyi sabitle", self)
        self.pin_tab_action.triggered.connect(self.toggle_pin_tab)
        screenshot_action = QAction("Ekran görüntüsü", self)
        screenshot_action.triggered.connect(self.capture_screenshot)
        settings_action = QAction("Ayarlar", self)
        settings_action.triggered.connect(self.open_settings)
        extensions_action = QAction("Eklentiler", self)
        extensions_action.triggered.connect(self.open_extensions)

        self.more_menu = QMenu("Diğer araçlar", self)
        self.more_menu.addAction(self.library_menu.menuAction())
        search_tabs_action = QAction("Sekmelerde ara…", self)
        search_tabs_action.triggered.connect(self.prompt_tab_search)
        self.more_menu.addAction(search_tabs_action)
        self.more_menu.addAction(self.reopen_tab_action)
        self.more_menu.addAction(self.private_action)
        self.more_menu.addSeparator()
        self.more_menu.addAction(screenshot_action)
        self.more_menu.addAction(extensions_action)
        self.more_menu.addAction(settings_action)
        more_button = QToolButton(self.toolbar)
        more_button.setText("⋯")
        more_button.setToolTip("Diğer araçlar")
        more_button.setAccessibleName("Diğer araçlar")
        more_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        more_button.setMenu(self.more_menu)
        self.toolbar.addWidget(more_button)

    def open_extensions(self):
        if self.incognito:
            QMessageBox.information(self, "Gizli pencere", "Qt WebEngine gizli profillerde tarayıcı eklentilerini desteklemiyor.")
            return
        dialog = ExtensionsDialog(self, self)
        dialog.exec()

    def _install_webstore_extension(self, ext_id: str):
        """Chrome Web Store sayfasındaki 'PyVoyager'a Ekle' butonuna basılınca çağrılır."""
        if self.incognito:
            QMessageBox.information(self, "Gizli pencere", "Gizli pencerede eklenti kurulumu desteklenmiyor.")
            return
        dialog = ExtensionsDialog(self, self)
        dialog.show()
        try:
            dialog.url_input.setText(ext_id)
            dialog.start_install(ext_id)
        except Exception:
            pass  # diyalog yine de açık kalır, kullanıcı manuel devam edebilir

    def open_settings(self):
        dialog = SettingsDialog(
            self.homepage,
            self.search_engine,
            self.download_directory,
            self.ask_download_location,
            self.theme,
            self.use_idm,
            self.idm_executable,
            restore_tabs=self.restore_tabs,
            force_dark_pages=self.force_dark_pages,
            parent=self,
        )
        result = dialog.exec()
        self.refresh_library_menus()
        if result != SettingsDialog.DialogCode.Accepted:
            return

        homepage = dialog.homepage_edit.text().strip()
        if not homepage.lower().startswith(("http://", "https://")):
            homepage = "https://" + homepage
        homepage_url = QUrl(homepage)
        download_directory = dialog.download_directory_edit.text().strip()
        if not homepage_url.isValid() or not homepage_url.host():
            QMessageBox.warning(self, "Geçersiz ana sayfa", "Geçerli bir web adresi girin.")
            return
        if not os.path.isdir(download_directory):
            QMessageBox.warning(self, "Geçersiz klasör", "Var olan bir indirme klasörü seçin.")
            return
        use_idm = dialog.use_idm_check.isChecked()
        idm_executable = dialog.idm_executable_edit.text().strip()
        if use_idm and not os.path.isfile(idm_executable):
            QMessageBox.warning(
                self,
                "IDM bulunamadı",
                "Internet Download Manager için geçerli IDMan.exe yolunu seç.",
            )
            return

        self.homepage = homepage_url.toString()
        self.search_engine = dialog.search_engine_combo.currentData()
        self.download_directory = download_directory
        self.ask_download_location = dialog.ask_download_location_check.isChecked()
        self.theme = dialog.theme_combo.currentData()
        self.restore_tabs = dialog.restore_tabs_check.isChecked()
        self.force_dark_pages = dialog.force_dark_pages_check.isChecked()
        self.use_idm = use_idm
        self.idm_executable = idm_executable
        self.settings.setValue("homepage", self.homepage)
        self.settings.setValue("search_engine", self.search_engine)
        self.settings.setValue("download_directory", self.download_directory)
        self.settings.setValue("ask_download_location", self.ask_download_location)
        self.settings.setValue("theme", self.theme)
        self.settings.setValue("session/restore_tabs", self.restore_tabs)
        self.settings.setValue("appearance/force_dark_pages", self.force_dark_pages)
        self.settings.setValue("use_idm", self.use_idm)
        self.settings.setValue("idm_executable", self.idm_executable)
        if not self.restore_tabs:
            self.settings.remove("session/tabs")
        self.web_profile.settings().setAttribute(
            QWebEngineSettings.WebAttribute.ForceDarkMode,
            self.force_dark_pages,
        )
        self.apply_interface_theme()
        for private_window in list(self._private_windows):
            private_window.theme = self.theme
            private_window.force_dark_pages = self.force_dark_pages
            private_window.web_profile.settings().setAttribute(
                QWebEngineSettings.WebAttribute.ForceDarkMode,
                self.force_dark_pages,
            )
            private_window.apply_interface_theme()
        self.check_for_updates()

    def check_for_updates(self):
        if self.incognito or not self.update_controller:
            return
        self.update_controller.check()

    def handle_update_available(self, release):
        if self.settings.value("updates/notified_version", "") == release["tag"]:
            return
        self._pending_update_release = release
        self.update_notice_label.setText(f"PyVoyager {release['tag']} sürümü hazır.")
        self.update_install_button.setVisible(bool(release.get("asset", {}).get("digest")))
        self.update_notice.show()

    def open_update_release(self):
        release = getattr(self, "_pending_update_release", None)
        if release and release.get("url"):
            QDesktopServices.openUrl(QUrl(release["url"]))

    def dismiss_update_notice(self):
        release = getattr(self, "_pending_update_release", None)
        if release:
            self.settings.setValue("updates/notified_version", release["tag"])
            self.settings.sync()
        self.update_notice.hide()

    def begin_update_download(self):
        release = getattr(self, "_pending_update_release", None)
        asset = release.get("asset") if release else None
        if not asset or not self.update_controller:
            return
        self._pending_update_asset = asset
        self._update_progress = QProgressDialog("Kurulum dosyası indiriliyor…", "İptal", 0, 100, self)
        self._update_progress.setWindowTitle("PyVoyager güncellemesi")
        self._update_progress.setMinimumDuration(0)
        self._update_progress.setAutoClose(False)
        self._update_progress.setAutoReset(False)
        self._update_progress.canceled.connect(self.update_controller.cancel_download)
        self._update_progress.show()
        self.update_controller.download_setup(asset)

    def update_download_progress(self, received, total):
        dialog = getattr(self, "_update_progress", None)
        if dialog is None:
            return
        if total > 0:
            dialog.setRange(0, 100)
            dialog.setValue(min(100, int(received * 100 / total)))
            dialog.setLabelText(f"Kurulum dosyası indiriliyor… {received // (1024 * 1024)} / {total // (1024 * 1024)} MB")
        else:
            dialog.setRange(0, 0)

    def handle_update_download_failed(self, message):
        dialog = getattr(self, "_update_progress", None)
        if dialog is not None:
            dialog.close()
            dialog.deleteLater()
            self._update_progress = None
        QMessageBox.warning(self, "Güncelleme indirilemedi", message)

    def handle_verified_setup(self, installer_path):
        dialog = getattr(self, "_update_progress", None)
        if dialog is not None:
            dialog.close()
            dialog.deleteLater()
            self._update_progress = None
        answer = QMessageBox.question(
            self,
            "Kurulum dosyası doğrulandı",
            "SHA-256 özeti GitHub Release bilgisiyle eşleşti. Kurulum sihirbazı açılacak; yönetici izni gerekirse Windows soracak. Kurulum sırasında PyVoyager kapatılacak. Devam edilsin mi?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        started, _ = QProcess.startDetached(installer_path, ["/PVUPDATE=1"])
        if not started:
            QMessageBox.warning(self, "Kurulum başlatılamadı", "İndirilen setup dosyası çalıştırılamadı.")
            return
        QTimer.singleShot(250, self.close)

    def handle_update_check_failed(self, message):
        self.status.showMessage(f"Güncelleme denetlenemedi: {message}", 8000)

    def apply_interface_theme(self):
        colors = runtime.THEME_COLORS.get(self.theme, runtime.THEME_COLORS["dark"])
        palette = QPalette()
        palette.setColor(QPalette.ColorRole.Window, QColor(colors["window"]))
        palette.setColor(QPalette.ColorRole.WindowText, QColor(colors["text"]))
        palette.setColor(QPalette.ColorRole.Base, QColor(colors["surface"]))
        palette.setColor(QPalette.ColorRole.AlternateBase, QColor(colors["raised"]))
        palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(colors["surface"]))
        palette.setColor(QPalette.ColorRole.ToolTipText, QColor(colors["text"]))
        palette.setColor(QPalette.ColorRole.Text, QColor(colors["text"]))
        palette.setColor(QPalette.ColorRole.Button, QColor(colors["raised"]))
        palette.setColor(QPalette.ColorRole.ButtonText, QColor(colors["text"]))
        palette.setColor(QPalette.ColorRole.BrightText, QColor("#D93025"))
        palette.setColor(QPalette.ColorRole.Highlight, QColor(colors["accent"]))
        palette.setColor(QPalette.ColorRole.HighlightedText, QColor(colors["selected_text"]))
        QApplication.setPalette(palette)

        app = QApplication.instance()
        if app:
            app.setStyleSheet(
                "QMenu {"
                " background: %(surface)s;"
                " color: %(text)s;"
                " border: 1px solid %(border)s;"
                " padding: 4px;"
                " font-size: 13px;"
                "}"
                " QMenu::item {"
                " background: transparent;"
                " color: %(text)s;"
                " padding: 6px 28px 6px 24px;"
                " border-radius: 4px;"
                "}"
                " QMenu::item:selected {"
                " background: %(raised)s;"
                " color: %(text)s;"
                "}"
                " QMenu::item:disabled {"
                " color: %(muted)s;"
                " background: transparent;"
                "}"
                " QMenu::separator {"
                " height: 1px;"
                " background: %(border)s;"
                " margin: 4px 8px;"
                "}"
                " QToolTip {"
                " background-color: %(surface)s;"
                " color: %(text)s;"
                " border: 1px solid %(border)s;"
                " padding: 4px;"
                "}" % colors
            )

        self.toolbar.setStyleSheet(
            "QToolBar { background: %(window)s; border: none; spacing: 6px; padding: 4px 8px; }"
            " QToolButton { color: %(text)s; padding: 6px; border-radius: 6px; }"
            " QToolButton:hover { background: %(raised)s; }" % colors
        )
        self.url_bar.setStyleSheet(
            "background: %(surface)s; color: %(text)s; border: 1px solid %(border)s; "
            "padding: 7px 12px; border-radius: 9px; min-height: 20px;" % colors
        )
        self.update_notice.setStyleSheet(
            "QFrame#updateNotice { background: %(raised)s; border-bottom: 1px solid %(border)s; }"
            " QLabel#updateNoticeLabel { color: %(text)s; font-size: 13px; }"
            " QPushButton { background: %(surface)s; color: %(text)s; border: 1px solid %(border)s;"
            " border-radius: 6px; padding: 6px 12px; }"
            " QPushButton:hover, QToolButton:hover { border-color: %(accent)s; }"
            " QPushButton#updateInstallButton { background: %(accent)s; color: %(selected_text)s;"
            " border: none; font-weight: 600; }"
            " QToolButton { color: %(muted)s; padding: 6px 9px; border: 1px solid transparent;"
            " border-radius: 6px; }" % colors
        )
        self.status.setStyleSheet(
            "QStatusBar { background: %(window)s; color: %(muted)s; "
            "border-top: 1px solid %(border)s; }" % colors
        )
        self.downloads_panel.set_theme(self.theme)
        self.tabs.setStyleSheet(
            "QTabWidget::pane { border: 0; }"
            " QTabBar::tab { background: %(surface)s; color: %(text)s; padding: 5px; }"
            " QTabBar::tab:selected { background: %(raised)s; }" % colors
        )
        for index in range(self.tabs.count()):
            tab = self.tabs.widget(index)
            if hasattr(tab, "browser"):
                tab.browser.settings().setAttribute(
                    QWebEngineSettings.WebAttribute.ForceDarkMode,
                    self.force_dark_pages,
                )
            if hasattr(tab, "set_theme"):
                tab.set_theme(self.theme)
        self.schedule_page_color_scheme_sync()

    def add_new_tab(self, url=None, background=False):
        browser_tab = BrowserTab(profile=self.web_profile, homepage=self.homepage)
        browser_tab.browser.settings().setAttribute(
            QWebEngineSettings.WebAttribute.ForceDarkMode,
            self.force_dark_pages,
        )
        if url:
            browser_tab.browser.setUrl(QUrl(url))
        index = self.tabs.addTab(browser_tab, "Yeni Sekme")
        if not background:
            self.tabs.setCurrentIndex(index)
        browser_tab.browser.urlChanged.connect(
            lambda changed_url, tab=browser_tab: self.update_url_bar(changed_url, tab)
        )
        browser_tab.browser.urlChanged.connect(self.schedule_page_color_scheme_sync)
        browser_tab.browser.titleChanged.connect(
            lambda title, tab=browser_tab: self.update_tab_title(tab, title)
        )
        browser_tab.browser.iconChanged.connect(
            lambda icon, tab=browser_tab: self.update_tab_icon(tab, icon)
        )
        browser_tab.browser.urlChanged.connect(lambda url, tab=browser_tab: self.record_history(tab, url))
        browser_tab.browser.page().audioMutedChanged.connect(lambda muted, tab=browser_tab: self.refresh_tab_audio(tab))
        # Wire Chrome Web Store install button → PyVoyager extension installer
        if self.incognito:
            browser_tab.ws_banner.hide_banner()
        else:
            browser_tab.webstore_install_requested.connect(self._install_webstore_extension)
        self.schedule_page_color_scheme_sync()
        return browser_tab

    def schedule_page_color_scheme_sync(self, *_):
        self._color_scheme_timer.start(350)

    def sync_page_color_scheme(self):
        if runtime.REMOTE_DEBUGGING_PORT is None:
            return
        self.web_profile.settings().setAttribute(
            QWebEngineSettings.WebAttribute.ForceDarkMode,
            self.force_dark_pages,
        )
        color_scheme = "dark" if self.theme == "dark" else "light"
        if self._color_scheme_worker and self._color_scheme_worker.isRunning():
            self._pending_color_scheme = color_scheme
            return
        worker = runtime.ColorSchemeSyncWorker(
            runtime.REMOTE_DEBUGGING_PORT,
            color_scheme,
            self._cdp_connections,
            self,
        )
        worker.finished.connect(self.color_scheme_sync_finished)
        self._color_scheme_worker = worker
        worker.start()

    def color_scheme_sync_finished(self):
        worker = self.sender()
        if worker is self._color_scheme_worker:
            self._cdp_connections = worker.connections
            self._color_scheme_worker = None
            worker.deleteLater()
        if self._pending_color_scheme is not None:
            self._pending_color_scheme = None
            self.sync_page_color_scheme()

    def toggle_pin_tab(self):
        current_index = self.tabs.currentIndex()
        current_widget = self.tabs.widget(current_index)
        if hasattr(current_widget, "pinned"):
            current_widget.pinned = not current_widget.pinned
            title = current_widget.browser.title() or "Yeni Sekme"
            tab_title = f"{title} (Sabit)" if current_widget.pinned else title
            self.tabs.setTabText(current_index, tab_title)
            self.pin_tab_action.setText(
                "Sabitlemeyi kaldır" if current_widget.pinned else "Sekmeyi sabitle"
            )

    def close_tab(self, index):
        widget = self.tabs.widget(index)
        if getattr(widget, "pinned", False):
            QMessageBox.warning(self, "Uyarı", "Bu sekme sabitlenmiş ve kapatılamaz!")
        else:
            if widget and not self.incognito:
                url = widget.browser.url().toString()
                if url.startswith(("http://", "https://")):
                    self._closed_tabs.append(url)
                    self._closed_tabs = self._closed_tabs[-10:]
                    self.reopen_tab_action.setEnabled(True)
            self.tabs.removeTab(index)
            if widget:
                widget.deleteLater()
            self.schedule_page_color_scheme_sync()
        if self.tabs.count() == 0:
            self.add_new_tab()

    def update_url_bar(self, url, browser_tab=None):
        if browser_tab is not None and browser_tab is not self.tabs.currentWidget():
            return
        self.url_bar.setText(url.toString())

    def update_current_tab(self, index):
        browser_tab = self.tabs.widget(index)
        if browser_tab and hasattr(browser_tab, "browser"):
            self.url_bar.setText(browser_tab.browser.url().toString())

    def update_tab_title(self, browser_tab, title):
        index = self.tabs.indexOf(browser_tab)
        if index >= 0:
            muted = browser_tab.browser.page().isAudioMuted()
            prefix = "Sessiz: " if muted else ""
            self.tabs.setTabText(index, prefix + (title or browser_tab.browser.url().host()))
            self.record_history(browser_tab, browser_tab.browser.url())

    def open_private_window(self):
        private_window = PyVoyager(incognito=True)
        private_window.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self._private_windows.append(private_window)
        private_window.destroyed.connect(
            lambda *_args, target=private_window: self._forget_private_window(target)
        )
        private_window.show()

    def _forget_private_window(self, window):
        if window in self._private_windows:
            self._private_windows.remove(window)

    def record_history(self, tab, url):
        if self.incognito or url.scheme() not in ("http", "https"):
            return
        records = self.settings.value("history", [], type=list)
        entry = {"title": tab.browser.title() or url.host(), "url": url.toString()}
        records = [item for item in records if item.get("url") != entry["url"]]
        records.insert(0, entry)
        self.settings.setValue("history", records[:500])
        self.refresh_library_menus()

    def refresh_library_menus(self):
        for menu, key in ((self.bookmarks_menu, "bookmarks"), (self.history_menu, "history"), (self.reading_menu, "reading")):
            menu.clear()
            entries = [] if self.incognito else self.settings.value(key, [], type=list)
            for entry in entries[:40]:
                action = menu.addAction(entry.get("title") or entry.get("url", ""))
                action.setToolTip(entry.get("url", ""))
                action.triggered.connect(lambda checked=False, target=entry.get("url", ""): self.add_new_tab(target))
            menu.addSeparator()
            action = menu.addAction("Geçerli sayfayı ekle…")
            action.triggered.connect(lambda checked=False, target=key: self.save_library_entry(target))

    def save_library_entry(self, key):
        tab = self.tabs.currentWidget()
        if not tab or self.incognito:
            return
        url = tab.browser.url().toString()
        title, ok = QInputDialog.getText(self, "Kaydet", "Başlık:", text=tab.browser.title() or url)
        if ok and title.strip():
            entries = self.settings.value(key, [], type=list)
            entries.insert(0, {"title": title.strip(), "url": url})
            self.settings.setValue(key, entries[:500])
            self.refresh_library_menus()

    def filter_tabs(self, query):
        query = query.casefold()
        for index in range(self.tabs.count()):
            tab = self.tabs.widget(index)
            haystack = self.tabs.tabText(index) + " " + tab.browser.url().toString()
            self.tabs.setTabVisible(index, not query or query in haystack.casefold())

    def export_bookmarks(self):
        path, _ = QFileDialog.getSaveFileName(self, "Yer imlerini dışa aktar", "PyVoyager-bookmarks.json", "JSON (*.json)")
        if path:
            import json
            with open(path, "w", encoding="utf-8") as output:
                json.dump(self.settings.value("bookmarks", [], type=list), output, ensure_ascii=False, indent=2)

    def import_bookmarks(self):
        path, _ = QFileDialog.getOpenFileName(self, "Yer imlerini içe aktar", "", "JSON (*.json)")
        if not path:
            return
        import json
        try:
            with open(path, encoding="utf-8") as source:
                loaded = json.load(source)
            if not isinstance(loaded, list) or any(not isinstance(x, dict) or not isinstance(x.get("url"), str) for x in loaded):
                raise ValueError("Yer imi listesi bekleniyordu.")
            existing = self.settings.value("bookmarks", [], type=list)
            known = {x.get("url") for x in existing}
            self.settings.setValue("bookmarks", existing + [x for x in loaded if x["url"] not in known])
            self.refresh_library_menus()
        except (OSError, ValueError, json.JSONDecodeError) as error:
            QMessageBox.warning(self, "İçe aktarılamadı", f"Yer imi dosyası okunamadı:\n{error}")

    def reopen_last_tab(self):
        if self._closed_tabs:
            self.add_new_tab(self._closed_tabs.pop())
        self.reopen_tab_action.setEnabled(bool(self._closed_tabs))

    def toggle_current_tab_audio(self):
        tab = self.tabs.currentWidget()
        if tab:
            tab.browser.page().setAudioMuted(not tab.browser.page().isAudioMuted())

    def show_tab_context_menu(self, position):
        index = self.tabs.tabBar().tabAt(position)
        if index < 0:
            menu = QMenu(self)
            menu.addAction("Yeni sekme", self.add_new_tab)
            if self._closed_tabs:
                menu.addAction(self.reopen_tab_action)
            menu.exec(self.tabs.tabBar().mapToGlobal(position))
            return
        self.tabs.setCurrentIndex(index)
        menu = QMenu(self)
        tab = self.tabs.widget(index)
        menu.addAction("Sekmeyi yenile", tab.browser.reload)
        self.audio_action.setText("Sekme sesini aç" if tab.browser.page().isAudioMuted() else "Sekme sesini kapat")
        menu.addAction(self.audio_action)
        menu.addAction(self.pin_tab_action)
        menu.addAction("Yer imlerine ekle", lambda: self.save_library_entry("bookmarks"))
        menu.addAction("Okuma listesine ekle", lambda: self.save_library_entry("reading"))
        recent_history = menu.addMenu("Son ziyaret edilenler")
        for entry in self.settings.value("history", [], type=list)[:12] if not self.incognito else []:
            action = recent_history.addAction(entry.get("title") or entry.get("url", ""))
            action.triggered.connect(lambda checked=False, target=entry.get("url", ""): self.add_new_tab(target))
        recent_history.setEnabled(recent_history.actions() != [])
        menu.addAction("Sekmelerde ara…", self.prompt_tab_search)
        menu.addAction(self.reopen_tab_action)
        menu.addSeparator()
        menu.addAction("Sekmeyi kapat", lambda: self.close_tab(index))
        menu.addAction("Diğer sekmeleri kapat", lambda: self.close_other_tabs(index))
        colors = runtime.THEME_COLORS.get(self.theme, runtime.THEME_COLORS["dark"])
        menu.setStyleSheet("QMenu { background: %(surface)s; color: %(text)s; border: 1px solid %(border)s; } QMenu::item:selected { background: %(raised)s; }" % colors)
        menu.exec(self.tabs.tabBar().mapToGlobal(position))

    def prompt_tab_search(self):
        query, accepted = QInputDialog.getText(self, "Sekmelerde ara", "Başlık veya adres:")
        if accepted:
            self.tabs_search.setText(query)

    def close_other_tabs(self, keep_index):
        for index in range(self.tabs.count() - 1, -1, -1):
            if index != keep_index and not getattr(self.tabs.widget(index), "pinned", False):
                self.close_tab(index)

    def refresh_tab_audio(self, tab):
        index = self.tabs.indexOf(tab)
        if index >= 0:
            title = tab.browser.title() or tab.browser.url().host() or "Sekme"
            self.tabs.setTabText(index, ("Sessiz: " if tab.browser.page().isAudioMuted() else "") + title)

    def update_tab_icon(self, browser_tab, icon):
        index = self.tabs.indexOf(browser_tab)
        if index >= 0:
            self.tabs.setTabIcon(index, icon)

    def navigate_to_url(self):
        text = self.url_bar.text().strip()
        if not text:
            return
        candidate = QUrl(text)
        if candidate.scheme().lower() in ("http", "https", "ftp") and candidate.host():
            url = candidate.toString()
        elif any(character.isspace() for character in text):
            url = self.search_engine.format(query=quote(text, safe=""))
        else:
            candidate = QUrl("https://" + text)
            if not candidate.isValid() or not candidate.host() or " " in candidate.toString():
                self.status.showMessage("Geçerli bir web adresi girin veya arama terimi yazın.", 5000)
                return
            url = candidate.toString()
        current_tab = self.tabs.currentWidget()
        if current_tab and hasattr(current_tab, "browser"):
            current_tab.browser.setUrl(QUrl(url))

    def navigate_home(self):
        current_tab = self.tabs.currentWidget()
        if current_tab and hasattr(current_tab, "browser"):
            current_tab.browser.setUrl(QUrl(self.homepage))

    def go_back(self):
        current_tab = self.tabs.currentWidget()
        if current_tab and hasattr(current_tab, "browser"):
            current_tab.browser.back()

    def go_forward(self):
        current_tab = self.tabs.currentWidget()
        if current_tab and hasattr(current_tab, "browser"):
            current_tab.browser.forward()

    def refresh_page(self):
        current_tab = self.tabs.currentWidget()
        if current_tab and hasattr(current_tab, "browser"):
            current_tab.browser.reload()

    def capture_screenshot(self):
        current_tab = self.tabs.currentWidget()
        if current_tab and hasattr(current_tab, "browser"):
            file_path, _ = QFileDialog.getSaveFileName(
                self, "Ekran Görüntüsünü Kaydet", "", "PNG Files (*.png)"
            )
            if file_path:
                current_tab.browser.grab().save(file_path, "PNG")

    def handle_download(self, download: QWebEngineDownloadRequest):
        suggested_filename = os.path.basename(download.suggestedFileName().strip()) or "download"
        initial_path = os.path.join(self.download_directory, suggested_filename)
        if self.ask_download_location:
            file_path, _ = QFileDialog.getSaveFileName(
                self, "Dosyayı Kaydet", initial_path, "All Files (*)"
            )
        else:
            file_path = initial_path
        if not file_path:
            download.cancel()
            return

        if not self.ask_download_location and os.path.exists(file_path):
            stem, extension = os.path.splitext(file_path)
            suffix = 1
            while os.path.exists(f"{stem} ({suffix}){extension}"):
                suffix += 1
            file_path = f"{stem} ({suffix}){extension}"

        download_scheme = download.url().scheme().lower()
        if self.use_idm and download_scheme not in ("http", "https", "ftp"):
            self.status.showMessage(
                "Bu indirme IDM'e devredilemiyor; PyVoyager indiricisi kullanılacak.",
                6000,
            )

        if self.use_idm and download_scheme in ("http", "https", "ftp"):
            self.status.showMessage(
                "Not: IDM, bu tarayıcıdaki oturum çerezlerini ve yetkilendirme başlıklarını alamaz; giriş isteyen indirme başarısız olabilir.",
                8000,
            )
            arguments = [
                "/n",
                "/d",
                download.url().toString(),
                "/p",
                os.path.dirname(file_path),
                "/f",
                os.path.basename(file_path),
            ]
            started, _ = QProcess.startDetached(
                self.idm_executable, arguments, os.path.dirname(self.idm_executable)
            )
            if started:
                download.cancel()
                return

            answer = QMessageBox.question(
                self,
                "IDM başlatılamadı",
                "İndirme IDM'e devredilemedi. PyVoyager ile devam edilsin mi?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.Yes,
            )
            if answer != QMessageBox.StandardButton.Yes:
                download.cancel()
                return

        download.setDownloadDirectory(os.path.dirname(file_path))
        download.setDownloadFileName(os.path.basename(file_path))
        download.accept()
        self.downloads_panel.add_download(download)
        self.download_animation = AnimatedCharacter(self)
        self.download_animation.show()

    def closeEvent(self, event):
        if not self.incognito:
            if self.restore_tabs:
                session = [
                    self.tabs.widget(i).browser.url().toString()
                    for i in range(self.tabs.count())
                    if self.tabs.widget(i)
                ]
                self.settings.setValue("session/tabs", session)
            else:
                self.settings.remove("session/tabs")
        self._color_scheme_timer.stop()
        if self._color_scheme_worker and self._color_scheme_worker.isRunning():
            self._color_scheme_worker.wait()
            self._cdp_connections.update(self._color_scheme_worker.connections)
        for connection in self._cdp_connections.values():
            connection.close()
        self._cdp_connections.clear()
        super().closeEvent(event)

    def toggle_downloads_panel(self):
        if self.downloads_panel.isVisible():
            self.downloads_panel.hide()
        else:
            self.downloads_panel.show()
