import logging
import os
from urllib.parse import quote

from PyQt6.QtCore import QProcess, QSettings, QSize, QStandardPaths, QStringListModel, QTimer, Qt, QUrl
from PyQt6.QtGui import QAction, QColor, QDesktopServices, QIcon, QKeySequence, QPalette, QShortcut
from PyQt6.QtWidgets import (
    QApplication,
    QCompleter,
    QDockWidget,
    QFileDialog,
    QMainWindow,
    QMessageBox,
    QSplitter,
    QStatusBar,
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
from PyQt6.QtWebEngineCore import QWebEngineDownloadRequest, QWebEnginePage, QWebEngineProfile, QWebEngineSettings
from PyQt6.QtWebEngineWidgets import QWebEngineView

from ..core import runtime
from ..core.engine import ENGINE_QT, resolve_engine_status
from ..core.privacy import TrackerBlocker, apply_security_settings
from ..core.updates import UpdateController
from ..core.warp import launch_warp
from .icons import SpawnLoadingIcon, icon as voyager_icon
from ..extensions import ExtensionManager, ExtensionsDialog
from ..login import (
    AvatarFetchWorker,
    GoogleAuthManager,
    GoogleSignInWorker,
    circular_avatar_icon,
    google_logo_icon,
)
from .downloads import DownloadsBar
from .settings_dialog import SettingsDialog
from .tabs import BrowserTab, VoyagerTabWidget
from .features import BrowserFeatures
from .internal_pages import (
    BookmarksPageWidget,
    DownloadsPageWidget,
    HistoryPageWidget,
    InternalPageTab,
    ShortcutsPageWidget,
    clean_tracking_url,
)
from .quick_tools import QrShareDialog, SideNotesDock
from .video_download import MergedVideoWorker, VideoFormatsWorker


class FloatingStatusPill(QLabel):
    """Chrome-style bottom-left floating status/URL preview pill."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("floatingStatusPill")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._current_text = ""
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.clearMessage)
        self.hide()

    def showMessage(self, text: str, timeout: int = 0):
        cleaned = str(text or "").strip()
        if not cleaned:
            self.clearMessage()
            return
        self._current_text = cleaned
        metrics = self.fontMetrics()
        max_w = max(240, int((self.parentWidget().width() if self.parentWidget() else 800) * 0.55))
        elided = metrics.elidedText(cleaned, Qt.TextElideMode.ElideRight, max_w)
        self.setText(elided)
        self.adjustSize()
        self.reposition()
        super().show()
        self.raise_()
        if timeout and timeout > 0:
            self._timer.start(int(timeout))
        else:
            self._timer.stop()

    def clearMessage(self):
        self._timer.stop()
        self._current_text = ""
        self.setText("")
        super().hide()

    def show(self):
        if self._current_text:
            self.reposition()
            super().show()
            self.raise_()

    def reposition(self):
        parent = self.parentWidget()
        if parent is None:
            return
        self.move(10, max(0, parent.height() - self.height() - 10))


class PyVoyager(BrowserFeatures, QMainWindow):
    def __init__(self, incognito=False):
        super().__init__()
        self.incognito = incognito
        self.setWindowTitle("PyVoyager — Gizli" if incognito else "PyVoyager")
        self.setWindowIcon(QIcon(runtime.APP_ICON_PATH))
        self.setGeometry(100, 100, 1200, 800)
        self.setAcceptDrops(True)

        self.settings = QSettings("PyVoyager", "PyVoyager")
        self.profile_dir = QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.AppDataLocation
        )
        if not incognito:
            os.makedirs(self.profile_dir, exist_ok=True)
        self._closed_tabs = []
        self._private_windows = []
        self._child_windows = []
        self._devtools_dock = None
        self._devtools_view = None
        self._notes_dock = None
        self.auth_manager = GoogleAuthManager()
        self._auth_worker = None
        self._avatar_worker = None
        self._auth_tab = None
        self._pre_auth_tab_index = -1
        self.game_mode = self.settings.value("performance/game_mode", False, type=bool)
        self.spectre_effects = self.settings.value("appearance/spectre_effects", True, type=bool)
        self.auto_install_updates = self.settings.value("updates/auto_install", True, type=bool)
        self._verified_installer_path = ""
        self._silent_update_download = False
        self._last_spectre_phase = None
        self._takeover_overlay = None
        self._spectre_audio_player = None
        self._spectre_audio_output = None
        self._sleep_timer = QTimer(self)
        self._sleep_timer.setInterval(60 * 1000)
        self._sleep_timer.timeout.connect(self.check_idle_tabs_for_sleep)
        self._sleep_timer.start()
        default_download_directory = QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.DownloadLocation
        )
        self.homepage = str(self.settings.value("homepage", "https://www.google.com"))
        self.search_engine = "https://www.google.com/search?q={query}"
        self.settings.setValue("search_engine", self.search_engine)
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
        if not runtime.valid_theme(self.theme):
            self.theme = str(self.settings.value("appearance/pre_spectre_theme", "dark"))
            if self.theme == "spectre" or not runtime.valid_theme(self.theme):
                self.theme = "dark"
            self.settings.setValue("theme", self.theme)
        self.restore_tabs = self.settings.value("session/restore_tabs", True, type=bool)
        self.force_dark_pages = self.settings.value("appearance/force_dark_pages", False, type=bool)
        self.block_trackers = self.settings.value("privacy/block_trackers", True, type=bool)
        self.engine_backend = str(self.settings.value("engine/backend", ENGINE_QT))
        self.engine_status = resolve_engine_status(self.engine_backend)
        self._fullscreen_tab = None
        self._pre_fullscreen_maximized = False
        self._color_scheme_worker = None
        self._cdp_connections = {}
        self._pending_color_scheme = None
        self._color_scheme_timer = QTimer(self)
        self._color_scheme_timer.setSingleShot(True)
        self._color_scheme_timer.timeout.connect(self.sync_page_color_scheme)

        # WebEngine profiles must outlive every page that uses them. The profile
        # is created before the tab widgets, so making it a window child can
        # destroy it first during QObject child teardown and emit:
        # "Release of profile requested but WebEnginePage still not deleted".
        # Keep profiles alive for the QApplication lifetime instead; this also
        # safely covers private windows that may be closed independently.
        app = QApplication.instance()
        self.web_profile = (
            QWebEngineProfile(app)
            if incognito
            else QWebEngineProfile("PyVoyager", app)
        )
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
        apply_security_settings(self.web_profile)
        # Keep the interceptor owned by web_profile so it outlives the window.
        allowed_hosts = self.settings.value("privacy/allowed_hosts", [], type=list)
        self._tracker_blocker = TrackerBlocker(
            enabled=self.block_trackers,
            allowed_hosts=allowed_hosts,
            parent=self.web_profile,
        )
        self._tracker_blocker.blocked_count_changed.connect(self._on_tracker_blocked)
        self.web_profile.setUrlRequestInterceptor(self._tracker_blocker)

        # Extension manager — loads and re-enables previously installed extensions
        _ext_storage = os.path.join(
            QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation),
            "extensions",
        )
        self.extension_manager = ExtensionManager(_ext_storage)
        _qem = None if incognito else self.web_profile.extensionManager()
        # Qt identifies extensions independently of our saved metadata.
        _extension_states = {
            os.path.normcase(os.path.realpath(ext["path"])): ext.get("enabled", True)
            for ext in self.extension_manager.extensions.values() if ext.get("path")
        }

        def _on_startup_load(ext_info):
            path = ext_info.path()
            key = os.path.normcase(os.path.realpath(path)) if path else ""
            if ext_info.isLoaded() and key in _extension_states:
                try:
                    _qem.setExtensionEnabled(ext_info, _extension_states[key])
                except Exception as exc:
                    logging.getLogger(__name__).warning("Eklenti durumu uygulanamadı: %s", exc)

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

        self.tabs = VoyagerTabWidget()
        self.tabs.setObjectName("browserTabs")
        self.tabs.setTabsClosable(True)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.tabs.new_tab_requested.connect(lambda: self.add_new_tab())
        self.tabs.currentChanged.connect(self.update_current_tab)
        self.tabs.tabBar().setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tabs.tabBar().customContextMenuRequested.connect(self.show_tab_context_menu)
        self.new_tab_corner_button = QToolButton(self.tabs)
        self.new_tab_corner_button.setObjectName("newTabCornerButton")
        self.new_tab_corner_button.setToolTip("Yeni sekme")
        self.new_tab_corner_button.setAccessibleName("Yeni sekme")
        self.new_tab_corner_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.new_tab_corner_button.setAutoRaise(True)
        self.new_tab_corner_button.clicked.connect(lambda: self.add_new_tab())
        self.tabs.setCornerWidget(self.new_tab_corner_button, Qt.Corner.TopRightCorner)

        self.downloads_panel = DownloadsBar()
        self.content_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.content_splitter.addWidget(self.tabs)
        self._split_panel = None
        self._split_tab = None
        self._split_url_bar = None
        self.splitter = QSplitter(Qt.Orientation.Vertical)
        self.splitter.addWidget(self.content_splitter)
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
        self.url_bar = QLineEdit()
        self.url_bar.returnPressed.connect(self.navigate_to_url)

        self.status = FloatingStatusPill(central_widget)

        self.init_ui()
        self._extension_actions = []
        self._extension_popup = None
        if _qem is not None:
            _qem.loadFinished.connect(lambda *_: QTimer.singleShot(0, self.refresh_extension_actions))
            _qem.unloadFinished.connect(lambda *_: self.refresh_extension_actions())
            self.refresh_extension_actions()
        self.setup_features()
        self.apply_interface_theme()
        self._theme_season_timer = QTimer(self)
        self._theme_season_timer.setInterval(60_000)
        self._theme_season_timer.timeout.connect(self.check_theme_season)
        self._theme_season_timer.start()
        import json
        session = []
        if not incognito and self.restore_tabs:
            try:
                records = json.loads(str(self.settings.value("session/records", "null")))
            except (ValueError, TypeError):
                records = None
            if isinstance(records, list):
                session = records
            else:
                session = [{"url": url} for url in self.settings.value("session/tabs", [], type=list)]
        restored = []
        for record in session:
            if not isinstance(record, dict):
                continue
            url = record.get("url", "")
            if not isinstance(url, str) or (url and not url.startswith(("http://", "https://"))):
                continue
            self.add_new_tab(url or None, background=True)
            tab = self.tabs.widget(self.tabs.count() - 1)
            tab.group_name = str(record.get("group", ""))
            restored.append(self.tabs.count() - 1)
        if restored:
            self.refresh_groups()
            selected = self.settings.value("session/selected", 0, type=int)
            self.tabs.setCurrentIndex(restored[max(0, min(selected, len(restored) - 1))])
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
        self.toolbar.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.toolbar.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.toolbar.customContextMenuRequested.connect(self.show_toolbar_context_menu)
        self.toolbar.setIconSize(QSize(18, 18))
        self.toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        self._icon_actions = {}
        self._toolbar_actions = {}

        def add_toolbar_action(key, label, callback):
            action = QAction(label, self)
            action.setToolTip(label)
            action.triggered.connect(callback)
            self._icon_actions[key] = action
            self._toolbar_actions[key] = action
            action.setVisible(self.settings.value(f"toolbar/{key}", True, type=bool))
            self.toolbar.addAction(action)
            return action

        add_toolbar_action("back", "Geri", self.go_back)
        add_toolbar_action("forward", "İleri", self.go_forward)
        add_toolbar_action("reload", "Yenile", self.refresh_page)
        add_toolbar_action("home", "Ana sayfa", self.navigate_home)
        self.url_bar.setObjectName("addressBar")
        self.url_bar.setPlaceholderText("Ara veya web adresi gir")
        self.url_bar.setMinimumWidth(320)
        self.url_bar.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._url_security_action = self.url_bar.addAction(
            voyager_icon("search", self.theme),
            QLineEdit.ActionPosition.LeadingPosition,
        )
        self._url_security_action.setToolTip("Yeni sekme veya arama")
        self._url_security_action.triggered.connect(self.show_site_info_menu)
        self._omnibox_model = QStringListModel(self)
        self._omnibox_completer = QCompleter(self._omnibox_model, self)
        self._omnibox_completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self._omnibox_completer.setFilterMode(Qt.MatchFlag.MatchContains)
        self._omnibox_completer.setMaxVisibleItems(8)
        self.url_bar.setCompleter(self._omnibox_completer)
        self._url_shield_action = self.url_bar.addAction(
            voyager_icon("shield", self.theme, accent=True),
            QLineEdit.ActionPosition.TrailingPosition,
        )
        self._url_shield_action.setToolTip("Gizlilik kalkanı: etkin")
        self._url_shield_action.triggered.connect(self.show_privacy_shield_menu)
        self._url_bookmark_action = self.url_bar.addAction(
            voyager_icon("bookmark", self.theme, accent=True),
            QLineEdit.ActionPosition.TrailingPosition,
        )
        self._url_bookmark_action.setToolTip("Yer imlerine ekle (Ctrl+D)")
        self._url_bookmark_action.triggered.connect(lambda: self.save_library_entry("bookmarks"))
        self._address_action = self.toolbar.addWidget(self.url_bar)
        self._fullscreen_escape = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)
        self._fullscreen_escape.setContext(Qt.ShortcutContext.WindowShortcut)
        self._fullscreen_escape.activated.connect(self.handle_escape)
        self._shortcuts = []

        add_toolbar_action("downloads", "İndirilenler", self.toggle_downloads_panel)
        add_toolbar_action("extensions", "Eklentiler", self.open_extensions)
        vpn_action = add_toolbar_action("vpn", "Cloudflare WARP'ı aç", self.open_warp)
        vpn_action.setVisible(self.settings.value("toolbar/vpn", False, type=bool))

        self.private_action = QAction("Gizli pencere", self)
        self.private_action.triggered.connect(self.open_private_window)
        self.bookmarks_menu = QMenu("Yer İmleri", self)
        self.history_menu = QMenu("Geçmiş", self)
        self.reading_menu = QMenu("Okuma Listesi", self)
        self.bookmarks_menu.setIcon(voyager_icon("bookmark", self.theme))
        self.history_menu.setIcon(voyager_icon("history", self.theme))
        self.reading_menu.setIcon(voyager_icon("reading", self.theme))
        self.library_menu = QMenu("Kitaplık", self)
        self.library_menu.setIcon(voyager_icon("library", self.theme))
        self.library_menu.addMenu(self.bookmarks_menu)
        self.library_menu.addMenu(self.history_menu)
        self.library_menu.addMenu(self.reading_menu)
        self.refresh_library_menus()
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
        self._icon_actions["screenshot"] = screenshot_action
        settings_action = QAction("Ayarlar", self)
        settings_action.triggered.connect(self.open_settings)
        self._icon_actions["settings"] = settings_action

        self.more_menu = QMenu("PyVoyager menüsü", self)
        new_tab_action = QAction("Yeni sekme", self)
        new_tab_action.setShortcut("Ctrl+T")
        new_tab_action.triggered.connect(self.add_new_tab)
        self._icon_actions["new_tab_menu"] = new_tab_action
        self.more_menu.addAction(new_tab_action)
        self.more_menu.addAction(self.private_action)
        self.more_menu.addSeparator()
        self.more_menu.addAction(self.library_menu.menuAction())
        self.more_menu.addAction(self.reopen_tab_action)
        search_tabs_action = QAction("Sekmelerde ara…", self)
        search_tabs_action.triggered.connect(self.prompt_tab_search)
        self._icon_actions["search"] = search_tabs_action
        self.more_menu.addAction(search_tabs_action)
        self.more_menu.addSeparator()
        downloads_menu_action = self._toolbar_actions["downloads"]
        extensions_menu_action = self._toolbar_actions["extensions"]
        self.more_menu.addAction(downloads_menu_action)
        self.more_menu.addAction(extensions_menu_action)
        self.more_menu.addAction(self._toolbar_actions["vpn"])
        self.more_menu.addSeparator()
        self.split_view_action = add_toolbar_action("split", "Bölünmüş ekran (Ctrl+Shift+S)", self.toggle_split_view)
        self.split_view_action.setVisible(self.settings.value("toolbar/split", False, type=bool))
        self.media_menu = QMenu("Medya kontrolü", self)
        self.media_menu.setIcon(voyager_icon("media", self.theme))
        self.media_menu.addAction("Oynat / Duraklat", self.toggle_media_playback)
        self.media_menu.addAction("Resim İçinde Resim (PiP)", self.toggle_picture_in_picture)
        self.media_menu.addSeparator()
        self.media_menu.addAction("Sekme sesini aç/kapat", self.toggle_current_tab_audio)
        self.media_button = QToolButton(self.toolbar)
        self.media_button.setObjectName("mediaButton")
        self.media_button.setIcon(voyager_icon("media", self.theme))
        self.media_button.setToolTip("Medya kontrolü ve PiP")
        self.media_button.setAccessibleName("Medya kontrolü")
        self.media_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.media_button.setMenu(self.media_menu)
        media_action = self.toolbar.addWidget(self.media_button)
        self._toolbar_actions["media"] = media_action
        media_action.setVisible(self.settings.value("toolbar/media", False, type=bool))

        self.game_mode_button = QToolButton(self.toolbar)
        self.game_mode_button.setObjectName("gameModeButton")
        self.game_mode_button.setCheckable(True)
        self.game_mode_button.setChecked(self.game_mode)
        self.game_mode_button.setIcon(voyager_icon("game", self.theme))
        self.game_mode_button.setToolTip("Oyun Modu (RAM & CPU koruyucu)")
        self.game_mode_button.setAccessibleName("Oyun Modu")
        self.game_mode_button.toggled.connect(self.toggle_game_mode)
        game_action = self.toolbar.addWidget(self.game_mode_button)
        self._toolbar_actions["game_mode"] = game_action
        game_action.setVisible(self.settings.value("toolbar/game_mode", True, type=bool))

        self.more_menu.addAction(self.split_view_action)
        self.more_menu.addMenu(self.media_menu)
        notes_action = self.more_menu.addAction("Hızlı Notlar (Ctrl+Shift+M)", self.toggle_side_notes)
        notes_action.setIcon(voyager_icon("reading", self.theme))
        qr_action = self.more_menu.addAction("QR kod ile paylaş", self.show_qr_share)
        qr_action.setIcon(voyager_icon("share", self.theme))
        clean_copy_action = self.more_menu.addAction("Temiz bağlantıyı kopyala (Ctrl+Shift+C)", self.copy_clean_link)
        clean_copy_action.setIcon(voyager_icon("share", self.theme))
        pdf_action = self.more_menu.addAction("Sayfayı PDF olarak kaydet", self.save_page_as_pdf)
        pdf_action.setIcon(voyager_icon("downloads", self.theme))
        shortcuts_action = self.more_menu.addAction("Klavye kısayolları (F1)", self.show_shortcuts_guide)
        shortcuts_action.setIcon(voyager_icon("settings", self.theme))
        self.more_menu.addAction(screenshot_action)
        self.more_menu.addSeparator()
        self.more_menu.addAction(settings_action)
        self._icon_actions["private"] = self.private_action

        self.profile_menu = QMenu("Hesap", self)
        self.profile_button = QToolButton(self.toolbar)
        self.profile_button.setObjectName("profileButton")
        self.profile_button.setFixedSize(28, 28)
        self.profile_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.profile_button.setMenu(self.profile_menu)
        if not self.incognito:
            profile_action = self.toolbar.addWidget(self.profile_button)
            self._toolbar_actions["profile"] = profile_action
            profile_action.setVisible(self.settings.value("toolbar/profile", True, type=bool))
        self.refresh_profile_menu()

        more_button = QToolButton(self.toolbar)
        more_button.setObjectName("moreButton")
        more_button.setText("")
        more_button.setToolTip("Diğer araçlar")
        more_button.setAccessibleName("Diğer araçlar")
        more_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        more_button.setMenu(self.more_menu)
        more_action = self.toolbar.addWidget(more_button)
        self._toolbar_actions["more"] = more_action
        more_action.setVisible(self.settings.value("toolbar/more", True, type=bool))
        self._more_button = more_button
        self.incognito_badge = None
        if self.incognito:
            badge = QLabel("Gizli", self.toolbar)
            badge.setObjectName("incognitoBadge")
            badge.setToolTip("Gizli pencere: tarama geçmişi ve çerezler kaydedilmez")
            self.toolbar.addWidget(badge)
            self.incognito_badge = badge
        self.restore_toolbar_order()
        self.more_menu.setIcon(voyager_icon("more", self.theme, accent=True))
        self._icon_actions["library"] = self.library_menu.menuAction()
        self._icon_actions["reopen"] = self.reopen_tab_action
        self._icon_actions["pin"] = self.pin_tab_action
        self._icon_actions["audio"] = self.audio_action
        self.bookmarks_bar = QToolBar("Yer İmleri Çubuğu", self)
        self.bookmarks_bar.setObjectName("bookmarksBar")
        self.bookmarks_bar.setMovable(False)
        self.bookmarks_bar.setFloatable(False)
        self.bookmarks_bar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.bookmarks_bar.setIconSize(QSize(14, 14))
        self.bookmarks_bar.setVisible(self.settings.value("toolbar/bookmarks_bar", False, type=bool))
        self.tabs.set_toolbar(self.toolbar)
        self.tabs._layout.insertWidget(2, self.bookmarks_bar)
        self.refresh_bookmarks_bar()
        self.setup_browser_shortcuts()

    def setup_browser_shortcuts(self):
        """Register standard Chrome-style browser keyboard shortcuts."""
        def bind(sequence, callback):
            shortcut = QShortcut(QKeySequence(sequence), self)
            shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
            shortcut.activated.connect(callback)
            self._shortcuts.append(shortcut)
            return shortcut

        # Refresh / Hard refresh
        bind(Qt.Key.Key_F5, self.refresh_page)
        bind("Ctrl+R", self.refresh_page)
        bind("Ctrl+F5", self.hard_refresh_page)
        bind("Ctrl+Shift+R", self.hard_refresh_page)

        # Fullscreen
        bind(Qt.Key.Key_F11, self.toggle_fullscreen)

        # Address bar & navigation
        bind("Ctrl+L", self.focus_address_bar)
        bind("Alt+D", self.focus_address_bar)
        bind(Qt.Key.Key_F6, self.focus_address_bar)
        bind("Alt+Left", self.go_back)
        bind("Alt+Right", self.go_forward)
        bind("Alt+Home", self.navigate_home)

        # Tabs & windows
        bind("Ctrl+W", lambda: self.close_tab(self.tabs.currentIndex()))
        bind("Ctrl+F4", lambda: self.close_tab(self.tabs.currentIndex()))
        bind("Ctrl+Shift+T", self.reopen_last_tab)
        bind("Ctrl+N", self.open_new_window)
        bind("Ctrl+Shift+N", self.open_private_window)
        bind("Ctrl+Tab", lambda: self.switch_tab(1))
        bind("Ctrl+PgDown", lambda: self.switch_tab(1))
        bind("Ctrl+Shift+Tab", lambda: self.switch_tab(-1))
        bind("Ctrl+PgUp", lambda: self.switch_tab(-1))
        for number in range(1, 9):
            bind(f"Ctrl+{number}", lambda n=number: self.select_tab_number(n))
        bind("Ctrl+9", lambda: self.select_tab_number(9))

        # Tools & developer shortcuts
        bind("Ctrl+J", self.toggle_downloads_panel)
        bind("Ctrl+H", self.show_history)
        bind("Ctrl+D", lambda: self.save_library_entry("bookmarks"))
        bind("Ctrl+Shift+B", self.toggle_bookmarks_bar)
        bind("Ctrl+S", self.save_page)
        bind("Ctrl+P", self.print_page)
        bind("Ctrl+U", self.view_page_source)
        bind(Qt.Key.Key_F12, self.toggle_devtools)
        bind("Ctrl+Shift+I", self.toggle_devtools)
        bind("Ctrl+Shift+Delete", self.clear_browsing_data)
        bind("Ctrl+,", self.open_settings)
        bind("Ctrl+Shift+S", self.toggle_split_view)
        bind("Ctrl+Shift+M", self.toggle_side_notes)
        bind("Ctrl+M", self.toggle_current_tab_audio)
        bind("Ctrl+Shift+A", self.open_tab_switcher)
        bind("Ctrl+Shift+C", self.copy_clean_link)
        bind(Qt.Key.Key_F1, self.show_shortcuts_guide)

    def show_toolbar_context_menu(self, position):
        menu = QMenu(self)
        clicked_action = self.toolbar.actionAt(position)
        if clicked_action is not None:
            clicked_key = next((
                key for key, action in self._toolbar_actions.items()
                if action is clicked_action
            ), None)
            hide_action = menu.addAction("Bu düğmeyi araç çubuğundan gizle")
            hide_action.triggered.connect(
                lambda _checked=False, target=clicked_action: self.set_toolbar_action_visible(target, False)
            )
            page_keys = [
                k for k in ("downloads", "extensions", "split", "media", "game_mode", "vpn", "profile", "more")
                if k in self._toolbar_actions
            ]
            if clicked_key in {"back", "forward", "reload", "home"}:
                group = ["back", "forward", "reload", "home"]
            elif clicked_key in set(page_keys):
                group = page_keys
            else:
                group = []
            if group:
                order = self.toolbar_group_order(group)
                index = order.index(clicked_key)
                menu.addSeparator()
                move_left = menu.addAction("Sola taşı")
                move_left.setEnabled(index > 0)
                move_left.triggered.connect(
                    lambda _checked=False, key=clicked_key, keys=group: self.move_toolbar_action(key, keys, -1)
                )
                move_right = menu.addAction("Sağa taşı")
                move_right.setEnabled(index < len(order) - 1)
                move_right.triggered.connect(
                    lambda _checked=False, key=clicked_key, keys=group: self.move_toolbar_action(key, keys, 1)
                )
            menu.addSeparator()

        buttons_menu = menu.addMenu("Düğmeleri göster veya gizle")
        labels = {
            "back": "Geri", "forward": "İleri", "reload": "Yenile",
            "home": "Ana sayfa",
            "downloads": "İndirilenler", "extensions": "Eklentiler",
            "split": "Bölünmüş ekran", "media": "Medya ve PiP",
            "game_mode": "Oyun Modu", "vpn": "Cloudflare WARP",
            "profile": "Google profili", "more": "Diğer araçlar",
        }
        for key, label in labels.items():
            if key not in self._toolbar_actions:
                continue
            action = self._toolbar_actions[key]
            option = buttons_menu.addAction(label)
            option.setCheckable(True)
            option.setChecked(action.isVisible())
            option.toggled.connect(
                lambda visible, target=action: self.set_toolbar_action_visible(target, visible)
            )
        reset_action = menu.addAction("Varsayılan araç çubuğunu geri yükle")
        reset_action.triggered.connect(self.reset_toolbar_actions)
        colors = runtime.THEME_COLORS.get(self.theme, runtime.THEME_COLORS["dark"])
        menu.setStyleSheet(
            "QMenu { background: %(surface)s; color: %(text)s; border: 1px solid %(border)s; }"
            " QMenu::item:selected { background: %(raised)s; }" % colors
        )
        menu.exec(self.toolbar.mapToGlobal(position))

    def toolbar_group_order(self, keys):
        key_by_action = {self._toolbar_actions[key]: key for key in keys}
        return [key_by_action[action] for action in self.toolbar.actions() if action in key_by_action]

    def restore_toolbar_order(self):
        page_defaults = [
            k for k in ("downloads", "extensions", "split", "media", "game_mode", "vpn", "profile", "more")
            if k in self._toolbar_actions
        ]
        groups = (
            ("toolbar/order/navigation", ["back", "forward", "reload", "home"], self._address_action),
            ("toolbar/order/page", page_defaults, None),
        )
        for setting, defaults, anchor in groups:
            stored = self.settings.value(setting, [], type=list)
            order = []
            for key in stored:
                if key in defaults and key not in order:
                    order.append(key)
            order.extend(key for key in defaults if key not in order)
            for key in defaults:
                self.toolbar.removeAction(self._toolbar_actions[key])
            for key in order:
                action = self._toolbar_actions[key]
                if anchor is None:
                    self.toolbar.addAction(action)
                else:
                    self.toolbar.insertAction(anchor, action)

    def move_toolbar_action(self, key, group, direction):
        order = self.toolbar_group_order(group)
        current = order.index(key)
        target = current + direction
        if not 0 <= target < len(order):
            return
        order[current], order[target] = order[target], order[current]
        setting = "toolbar/order/navigation" if group[0] == "back" else "toolbar/order/page"
        self.settings.setValue(setting, order)
        self.restore_toolbar_order()

    def set_toolbar_action_visible(self, action, visible):
        action.setVisible(visible)
        for key, target in self._toolbar_actions.items():
            if target is action:
                self.settings.setValue(f"toolbar/{key}", visible)
                break

    def reset_toolbar_actions(self):
        default_hidden = {"split", "media", "vpn"}
        for key, action in self._toolbar_actions.items():
            action.setVisible(key not in default_hidden)
            self.settings.remove(f"toolbar/{key}")
        self.settings.remove("toolbar/order/navigation")
        self.settings.remove("toolbar/order/page")
        self.settings.remove("toolbar/new_tab")
        self.restore_toolbar_order()

    def refresh_toolbar_icons(self):
        accented = {"bookmark", "downloads", "extensions", "vpn", "private", "settings"}
        for key, action in self._icon_actions.items():
            if key == "new_tab_menu":
                icon_key = "new_tab"
            else:
                icon_key = key
            action.setIcon(voyager_icon(icon_key, self.theme, accent=key in accented))
        self.bookmarks_menu.setIcon(voyager_icon("bookmark", self.theme))
        self.history_menu.setIcon(voyager_icon("history", self.theme))
        self.reading_menu.setIcon(voyager_icon("reading", self.theme))
        self._more_button.setIcon(voyager_icon("more", self.theme, accent=True))
        if hasattr(self, "_url_bookmark_action"):
            self._url_bookmark_action.setIcon(voyager_icon("bookmark", self.theme, accent=True))
        if hasattr(self, "media_button"):
            self.media_button.setIcon(voyager_icon("media", self.theme))
            self.media_menu.setIcon(voyager_icon("media", self.theme))
        if hasattr(self, "game_mode_button"):
            self.game_mode_button.setIcon(voyager_icon("game", self.theme))
        self._update_shield_indicator()
        current_tab = self.tabs.currentWidget()
        if current_tab and hasattr(current_tab, "browser"):
            self._update_url_security_indicator(current_tab.browser.url())
        if hasattr(self, "bookmarks_bar"):
            self.refresh_bookmarks_bar()
        self.refresh_library_menus()

    def open_warp(self):
        if not launch_warp():
            QMessageBox.warning(
                self,
                "Cloudflare WARP bulunamadı",
                "Cloudflare WARP kurulum klasöründe bulunamadı. PyVoyager kurulumunu "
                "yeniden çalıştırarak WARP bileşeninin yüklenmesini sağlayın.",
            )

    def open_extensions(self):
        if self.incognito:
            QMessageBox.information(self, "Gizli pencere", "Qt WebEngine gizli profillerde tarayıcı eklentilerini desteklemiyor.")
            return
        self.open_internal_page("voyager://extensions")

    def refresh_extension_actions(self):
        if self.incognito:
            return
        for action in self._extension_actions:
            self.toolbar.removeAction(action)
            action.deleteLater()
        self._extension_actions.clear()
        manager = self.web_profile.extensionManager()
        for extension in manager.extensions():
            url = extension.actionPopupUrl()
            if not extension.isLoaded() or not extension.isEnabled() or not url.isValid() or url.isEmpty():
                continue
            action = QAction(voyager_icon("extensions", self.theme), extension.name(), self)
            action.setToolTip(extension.name())
            action.triggered.connect(
                lambda _checked=False, target=QUrl(url), button=action: self.show_extension_popup(target, button)
            )
            self.toolbar.insertAction(self._toolbar_actions["extensions"], action)
            self._extension_actions.append(action)

    def show_extension_popup(self, url, action):
        if self._extension_popup is not None:
            self._extension_popup.close()
        popup = QWidget(self, Qt.WindowType.Popup)
        popup.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        popup.setWindowTitle(action.text())
        layout = QVBoxLayout(popup)
        layout.setContentsMargins(0, 0, 0, 0)
        view = QWebEngineView(popup)
        view.setPage(QWebEnginePage(self.web_profile, view))
        layout.addWidget(view)
        popup.resize(380, 480)
        button = self.toolbar.widgetForAction(action)
        if button:
            anchor = button.mapToGlobal(button.rect().bottomRight())
            screen = button.screen().availableGeometry()
            x = max(screen.left(), min(anchor.x() - popup.width(), screen.right() - popup.width() + 1))
            y = max(screen.top(), min(anchor.y(), screen.bottom() - popup.height() + 1))
            popup.move(x, y)
        self._extension_popup = popup
        popup.destroyed.connect(lambda *_: self.clear_extension_popup(popup))
        view.setUrl(url)
        popup.show()

    def clear_extension_popup(self, popup):
        if self._extension_popup is popup:
            self._extension_popup = None

    def open_settings(self):
        self.open_internal_page("voyager://settings")

    def _apply_settings_dialog(self, dialog, tab=None, live: bool = False):
        self.refresh_library_menus()
        homepage = dialog.homepage_edit.text().strip()
        if homepage and not homepage.lower().startswith(("http://", "https://")):
            homepage = "https://" + homepage
        homepage_url = QUrl(homepage)
        download_directory = dialog.download_directory_edit.text().strip()
        if homepage_url.isValid() and homepage_url.host():
            self.homepage = homepage_url.toString()
        elif not live:
            QMessageBox.warning(self, "Geçersiz ana sayfa", "Geçerli bir web adresi girin.")
            return
        if os.path.isdir(download_directory):
            self.download_directory = download_directory
        elif not live:
            QMessageBox.warning(self, "Geçersiz klasör", "Var olan bir indirme klasörü seçin.")
            return
        use_idm = dialog.use_idm_check.isChecked()
        idm_executable = dialog.idm_executable_edit.text().strip()
        if use_idm and not os.path.isfile(idm_executable):
            if not live:
                QMessageBox.warning(
                    self,
                    "IDM bulunamadı",
                    "Internet Download Manager için geçerli IDMan.exe yolunu seç.",
                )
                return
            use_idm = False

        self.search_engine = dialog.search_engine_combo.currentData()
        self.ask_download_location = dialog.ask_download_location_check.isChecked()
        chosen_theme = dialog.theme_combo.currentData()
        if not runtime.valid_theme(chosen_theme):
            chosen_theme = self.theme
        if chosen_theme == "spectre" and self.theme != "spectre":
            self.settings.setValue("appearance/pre_spectre_theme", self.theme)
        self.theme = chosen_theme
        self.restore_tabs = dialog.restore_tabs_check.isChecked()
        self.force_dark_pages = dialog.force_dark_pages_check.isChecked()
        self.block_trackers = dialog.block_trackers_check.isChecked()
        self.engine_backend = dialog.engine_combo.currentData()
        self.engine_status = resolve_engine_status(self.engine_backend)
        self.use_idm = use_idm
        self.idm_executable = idm_executable
        self.settings.setValue("homepage", self.homepage)
        self.settings.setValue("search_engine", self.search_engine)
        self.settings.setValue("download_directory", self.download_directory)
        self.settings.setValue("ask_download_location", self.ask_download_location)
        self.settings.setValue("theme", self.theme)
        loading_art = dialog.loading_art_combo.currentData()
        loading_speed = dialog.loading_speed_combo.currentData()
        self.settings.setValue("appearance/loading_art", loading_art)
        self.settings.setValue("appearance/loading_speed", loading_speed)
        self.settings.setValue("appearance/spectre_phase", dialog.spectre_phase_combo.currentData())
        self.spectre_effects = dialog.spectre_effects_check.isChecked()
        self.settings.setValue("appearance/spectre_effects", self.spectre_effects)
        self.auto_install_updates = dialog.auto_install_updates_check.isChecked()
        self.settings.setValue("updates/auto_install", self.auto_install_updates)
        if chosen_theme == "spectre" and not self.settings.value("appearance/spectre_started", ""):
            from datetime import date as _date
            self.settings.setValue("appearance/spectre_started", _date.today().isoformat())
        for index in range(self.tabs.count()):
            t = self.tabs.widget(index)
            if hasattr(t, "loading_icon"):
                t.loading_icon.set_art(loading_art)
                t.loading_icon.set_speed(loading_speed)
        for item in self.downloads_panel.downloads:
            item.spinner.set_art(loading_art)
            item.spinner.set_speed_mode(loading_speed)
        self.settings.setValue("session/restore_tabs", self.restore_tabs)
        self.settings.setValue("appearance/force_dark_pages", self.force_dark_pages)
        self.settings.setValue("privacy/block_trackers", self.block_trackers)
        self.settings.setValue("engine/backend", self.engine_backend)
        self.settings.setValue("use_idm", self.use_idm)
        self.settings.setValue("idm_executable", self.idm_executable)
        if not self.restore_tabs:
            self.settings.remove("session/tabs")
            self.settings.remove("session/records")
            self.settings.remove("session/selected")
        self.web_profile.settings().setAttribute(
            QWebEngineSettings.WebAttribute.ForceDarkMode,
            self.force_dark_pages,
        )
        self._tracker_blocker.set_enabled(self.block_trackers)
        self.apply_interface_theme()
        for private_window in list(self._private_windows):
            private_window.theme = self.theme
            private_window.force_dark_pages = self.force_dark_pages
            private_window.block_trackers = self.block_trackers
            private_window._tracker_blocker.set_enabled(self.block_trackers)
            private_window.web_profile.settings().setAttribute(
                QWebEngineSettings.WebAttribute.ForceDarkMode,
                self.force_dark_pages,
            )
            private_window.apply_interface_theme()
        if not live:
            self.check_for_updates()
            self.status.showMessage("Ayarlar kaydedildi.", 4000)
            if tab is not None:
                self._close_internal_tab(tab)
        else:
            self.status.showMessage("Ayar uygulandı.", 2000)

    def check_for_updates(self):
        if self.incognito or not self.update_controller:
            return
        self.update_controller.check()

    def handle_update_available(self, release):
        if self.settings.value("updates/notified_version", "") == release["tag"]:
            return
        self._pending_update_release = release
        asset = release.get("asset") or {}
        has_verified_asset = bool(asset.get("digest"))
        self.update_install_button.setText("İndir ve kur")
        self.update_install_button.setVisible(has_verified_asset)
        if self.auto_install_updates and has_verified_asset and self.update_controller:
            self._silent_update_download = True
            self.update_notice_label.setText(f"PyVoyager {release['tag']} arka planda indiriliyor…")
            self.update_install_button.setEnabled(False)
            self.update_notice.show()
            self.update_controller.download_setup(asset)
        else:
            self._silent_update_download = False
            self.update_notice_label.setText(f"PyVoyager {release['tag']} sürümü hazır.")
            self.update_install_button.setEnabled(True)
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
        if self._verified_installer_path and os.path.isfile(self._verified_installer_path):
            self.launch_verified_installer(silent=True, close_after=True)
            return
        release = getattr(self, "_pending_update_release", None)
        asset = release.get("asset") if release else None
        if not asset or not self.update_controller:
            return
        self._silent_update_download = False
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
        if dialog is not None:
            if total > 0:
                dialog.setRange(0, 100)
                dialog.setValue(min(100, int(received * 100 / total)))
                dialog.setLabelText(f"Kurulum dosyası indiriliyor… {received // (1024 * 1024)} / {total // (1024 * 1024)} MB")
            else:
                dialog.setRange(0, 0)
        elif self._silent_update_download:
            release = getattr(self, "_pending_update_release", None) or {}
            tag = release.get("tag", "")
            if total > 0:
                pct = min(100, int(received * 100 / total))
                self.update_notice_label.setText(f"PyVoyager {tag} arka planda indiriliyor… %{pct}")
            else:
                self.update_notice_label.setText(f"PyVoyager {tag} arka planda indiriliyor…")

    def handle_update_download_failed(self, message):
        dialog = getattr(self, "_update_progress", None)
        if dialog is not None:
            dialog.close()
            dialog.deleteLater()
            self._update_progress = None
        if self._silent_update_download:
            self._silent_update_download = False
            self.update_install_button.setEnabled(True)
            self.update_install_button.setText("Tekrar dene")
            self.update_notice_label.setText(f"Otomatik güncelleme indirilemedi: {message}")
            return
        QMessageBox.warning(self, "Güncelleme indirilemedi", message)

    def launch_verified_installer(self, silent: bool = True, close_after: bool = False) -> bool:
        installer_path = self._verified_installer_path
        if not installer_path or not os.path.isfile(installer_path):
            return False
        args = (
            ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS", "/PVUPDATE=1"]
            if silent
            else ["/PVUPDATE=1"]
        )
        started, _ = QProcess.startDetached(installer_path, args)
        if not started:
            if close_after:
                QMessageBox.warning(self, "Kurulum başlatılamadı", "İndirilen setup dosyası çalıştırılamadı.")
            return False
        self._verified_installer_path = ""
        if close_after:
            QTimer.singleShot(250, self.close)
        return True

    def handle_verified_setup(self, installer_path):
        dialog = getattr(self, "_update_progress", None)
        if dialog is not None:
            dialog.close()
            dialog.deleteLater()
            self._update_progress = None
        self._verified_installer_path = installer_path
        release = getattr(self, "_pending_update_release", None) or {}
        tag = release.get("tag", "")
        if self._silent_update_download:
            self._silent_update_download = False
            self.update_notice_label.setText(
                f"PyVoyager {tag} indirildi ve doğrulandı — çıkışta otomatik kurulacak."
            )
            self.update_install_button.setText("Şimdi kur ve yeniden başlat")
            self.update_install_button.setEnabled(True)
            self.update_install_button.setVisible(True)
            self.update_notice.show()
            self.status.showMessage(f"PyVoyager {tag} kuruluma hazır.", 6000)
            return
        answer = QMessageBox.question(
            self,
            "Kurulum dosyası doğrulandı",
            "SHA-256 özeti GitHub Release bilgisiyle eşleşti. Kurulum sessizce uygulanıp PyVoyager yeniden başlatılsın mı?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.launch_verified_installer(silent=True, close_after=True)

    def handle_update_check_failed(self, message):
        self.status.showMessage(f"Güncelleme denetlenemedi: {message}", 8000)

    def check_theme_season(self):
        if self.theme != "spectre" or runtime.spectre_available():
            return
        previous = str(self.settings.value("appearance/pre_spectre_theme", "dark"))
        self.theme = previous if previous != "spectre" and runtime.valid_theme(previous) else "dark"
        self.settings.setValue("theme", self.theme)
        self.apply_interface_theme()

    def apply_interface_theme(self):
        spectre_phase = None
        if self.incognito:
            colors = {
                "window": "#14161F",
                "surface": "#1D202C",
                "raised": "#282C3C",
                "text": "#E7EAF6",
                "muted": "#9CA6C4",
                "border": "#353B52",
                "accent": "#A78BFA",
                "selected_text": "#14161F",
            }
            self.setWindowTitle("PyVoyager — Gizli")
        elif self.theme == "spectre":
            from ..core.spectre import resolve_spectre_phase, spectre_phase_spec, spectre_theme_colors
            spectre_phase = resolve_spectre_phase(
                str(self.settings.value("appearance/spectre_phase", "auto")),
                str(self.settings.value("appearance/spectre_started", "")),
            )
            spec = spectre_phase_spec(spectre_phase)
            colors = spectre_theme_colors(spectre_phase)
            self.setWindowTitle(spec["window_title"])
            self.url_bar.setPlaceholderText(spec["placeholder"])
            if self._last_spectre_phase != spectre_phase:
                self._last_spectre_phase = spectre_phase
                if hasattr(self, "status"):
                    self.status.showMessage(spec["lore_toast"], 5500)
                if self.isVisible():
                    self.play_spectre_takeover(spectre_phase)
        else:
            colors = runtime.THEME_COLORS.get(self.theme, runtime.THEME_COLORS["dark"])
            self.setWindowTitle("PyVoyager")
            self.url_bar.setPlaceholderText("Ara veya web adresi gir")
            self._last_spectre_phase = None
        self.refresh_toolbar_icons()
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
                "}"
                " QDialog, QMessageBox { background: %(window)s; color: %(text)s; }"
                " QDialog QLabel, QDialog QCheckBox, QDialog QRadioButton,"
                " QDialog QGroupBox { color: %(text)s; }"
                " QDialog QPushButton, QDialog QToolButton { background: %(raised)s;"
                " color: %(text)s; border: 1px solid %(border)s; border-radius: 7px;"
                " padding: 7px 12px; }"
                " QDialog QPushButton:hover, QDialog QToolButton:hover { border-color: %(accent)s; }"
                " QDialog QPushButton:pressed { background: %(surface)s; }"
                " QDialog QPushButton:disabled { color: %(muted)s; }"
                " QDialog QLineEdit, QDialog QTextEdit, QDialog QTextBrowser,"
                " QDialog QListWidget, QDialog QComboBox, QDialog QSpinBox {"
                " background: %(surface)s; color: %(text)s; border: 1px solid %(border)s;"
                " selection-background-color: %(accent)s; selection-color: %(selected_text)s;"
                " border-radius: 5px; padding: 5px; }"
                " QDialog QCheckBox::indicator { width: 15px; height: 15px;"
                " border: 1px solid %(border)s; background: %(surface)s; border-radius: 3px; }"
                " QDialog QCheckBox::indicator:checked { background: %(accent)s; }"
                " QDockWidget { background: %(window)s; color: %(text)s; }"
                " QDockWidget::title { background: %(surface)s; color: %(text)s; padding: 9px; }"
                " QDockWidget QWidget { color: %(text)s; }"
                " QDockWidget QTextEdit, QDockWidget QLineEdit { background: %(surface)s;"
                " color: %(text)s; border: 1px solid %(border)s; border-radius: 10px; padding: 8px;"
                " selection-background-color: %(accent)s; selection-color: %(selected_text)s; }"
                " QDockWidget QPushButton { background: %(raised)s; color: %(text)s;"
                " border: 1px solid %(border)s; border-radius: 10px; padding: 8px 12px; }"
                " QDockWidget QPushButton:hover { border-color: %(accent)s; }" % colors
            )

        extra_toolbar_qss = ""
        if spectre_phase is not None:
            from ..core.spectre import spectre_chrome_qss
            extra_toolbar_qss = spectre_chrome_qss(spectre_phase)
        self.toolbar.setStyleSheet(
            ("QToolBar { background: %(surface)s; border: none; spacing: 4px; padding: 6px 10px; }"
            " QToolButton { color: %(text)s; padding: 6px; border: 1px solid transparent; border-radius: 9px; }"
            " QToolButton::menu-indicator { image: none; width: 0px; }"
            " QToolButton:hover { background: %(raised)s; border-color: %(border)s; }"
            " QToolButton:pressed { background: %(window)s; }"
            " QToolButton#profileButton { background: %(raised)s; color: %(accent)s; border: 1px solid %(border)s;"
            " border-radius: 14px; font-weight: 700; font-size: 12px; padding: 0px; margin-left: 2px; }"
            " QToolButton#profileButton:hover { border-color: %(accent)s; }"
            " QToolButton#gameModeButton:checked { background: %(accent)s; color: %(selected_text)s; border-color: %(accent)s; }"
            " QLabel#incognitoBadge { background: %(raised)s; color: %(accent)s; border: 1px solid %(border)s;"
            " border-radius: 10px; padding: 4px 10px; font-weight: 600; font-size: 12px; }" % colors)
            + extra_toolbar_qss
        )
        if hasattr(self, "bookmarks_bar"):
            self.bookmarks_bar.setStyleSheet(
                "QToolBar#bookmarksBar { background: %(surface)s; border-bottom: 1px solid %(border)s; spacing: 4px; padding: 2px 12px; }"
                " QToolButton { color: %(text)s; padding: 3px 8px; border-radius: 6px; font-size: 12px; }"
                " QToolButton:hover { background: %(raised)s; }" % colors
            )
        self.url_bar.setStyleSheet(
            "QLineEdit { background: %(window)s; color: %(text)s; border: 1px solid %(border)s; "
            "padding: 8px 16px; border-radius: 15px; min-height: 20px; }"
            " QLineEdit:focus { border-color: %(accent)s; }" % colors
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
            "QLabel#floatingStatusPill { background: %(surface)s; color: %(text)s; "
            "border: 1px solid %(border)s; border-radius: 8px; padding: 4px 10px; font-size: 12px; }" % colors
        )
        self._apply_split_view_theme(colors)
        self.downloads_panel.set_theme(self.theme)
        self.tabs.setStyleSheet(
            "QWidget#browserTabs { background: %(window)s; }"
            " QWidget#browserTabs QWidget#tabHeader { background: %(window)s; }"
            " QWidget#browserTabs QTabBar::tab {"
            " background: transparent; color: %(muted)s; border: 1px solid transparent;"
            " border-bottom: none; border-top-left-radius: 10px;"
            " border-top-right-radius: 10px; padding: 7px 14px; margin: 5px 2px 0 2px; }"
            " QWidget#browserTabs QTabBar::tab:hover {"
            " background: %(raised)s; color: %(text)s; }"
            " QWidget#browserTabs QTabBar::tab:selected {"
            " background: %(surface)s; color: %(text)s; border-color: %(border)s;"
            " border-bottom: 1px solid %(surface)s; margin-bottom: -1px; }"
            " QWidget#browserTabs QTabBar::tab:!selected { margin-top: 6px; }"
            " QWidget#browserTabs QToolButton#newTabCornerButton {"
            " color: %(text)s; background: transparent; border: 0; border-radius: 7px;"
            " padding: 6px; margin: 4px 6px; }"
            " QWidget#browserTabs QToolButton#newTabCornerButton:hover {"
            " background: %(raised)s; }"
            " QWidget#browserTabs QToolButton#tabCloseButton {"
            " color: %(muted)s; background: transparent; border: 0; border-radius: 6px; }"
            " QWidget#browserTabs QToolButton#tabCloseButton:hover {"
            " color: %(text)s; background: %(raised)s; }" % colors
        )
        header = self.tabs.findChild(QWidget, "tabHeader")
        if header is not None:
            header.setProperty("themeName", self.theme)
            header.update()
        if spectre_phase is not None:
            from ..core.spectre import (
                spectre_address_bar_qss,
                spectre_status_pill_qss,
                spectre_tabs_qss,
            )
            self.url_bar.setStyleSheet(spectre_address_bar_qss(spectre_phase))
            self.status.setStyleSheet(spectre_status_pill_qss(spectre_phase))
            self.tabs.setStyleSheet(spectre_tabs_qss(spectre_phase))
            self._apply_split_view_theme(colors)
        if self.theme == "forsaken":
            self.toolbar.setStyleSheet("""
                QToolBar { background: #211A1C; border: none;
                    border-bottom: 1px solid #61383D; padding: 7px 12px; spacing: 5px; }
                QToolButton { color: #E9D9D5; background: transparent;
                    border: 1px solid transparent; border-radius: 3px; padding: 7px; }
                QToolButton:hover { background: #3C292D; border-color: #754149; }
                QToolButton:pressed { background: #5B3036; }
            """)
            self.url_bar.setStyleSheet("""
                QLineEdit { background: #141113; color: #F8E9E3;
                    border: 1px solid #60373C; border-left: 3px solid #C65C57;
                    border-radius: 3px; padding: 8px 14px; min-height: 20px;
                    selection-background-color: #A34545; selection-color: white; }
                QLineEdit:focus { border-color: #EF8272; }
            """)
            self.tabs.setStyleSheet("""
                QWidget#browserTabs { background: #100E10; }
                QWidget#tabHeader { background: transparent; }
                QTabBar::tab { background: #21191B; color: #B89B99;
                    border: 1px solid #3C292C; border-top: 2px solid #543337;
                    border-radius: 3px; padding: 8px 14px; margin: 5px 3px 0 3px; }
                QTabBar::tab:hover { background: #382528; color: #F4DFD8; }
                QTabBar::tab:selected { background: #302124; color: #FFF0E8;
                    border: 1px solid #704047; border-top: 2px solid #EA796B; }
                QToolButton#newTabCornerButton, QToolButton#tabCloseButton {
                    color: #DEC2BB; background: transparent; border: 0; border-radius: 3px; }
                QToolButton#newTabCornerButton:hover, QToolButton#tabCloseButton:hover {
                    background: #503036; color: #FFFFFF; }
            """)
        self.new_tab_corner_button.setIcon(voyager_icon("new_tab", self.theme))
        self.new_tab_corner_button.setIconSize(QSize(16, 16))
        for index in range(self.tabs.count()):
            tab = self.tabs.widget(index)
            if hasattr(tab, "browser"):
                if hasattr(tab.browser, "settings"):
                    tab.browser.settings().setAttribute(
                        QWebEngineSettings.WebAttribute.ForceDarkMode,
                        self.force_dark_pages,
                    )
                if self.is_dashboard_url(tab.browser.url()):
                    self.load_dashboard(tab.browser)
            if hasattr(tab, "set_theme"):
                tab.set_theme(self.theme)
        self.schedule_page_color_scheme_sync()

    def add_new_tab(self, url=None, background=False):
        if isinstance(url, str) and url.strip().lower().startswith("voyager://"):
            if self.open_internal_page(url.strip().lower()):
                return self.tabs.currentWidget()
        wv2_dir = os.path.join(self.profile_dir, "webview2") if not self.incognito else ""
        browser_tab = BrowserTab(
            profile=self.web_profile,
            homepage=self.homepage,
            engine=self.engine_status.active,
            user_data_dir=wv2_dir,
            incognito=self.incognito,
        )
        if hasattr(browser_tab.browser, "settings"):
            browser_tab.browser.settings().setAttribute(
                QWebEngineSettings.WebAttribute.ForceDarkMode,
                self.force_dark_pages,
            )
        if url:
            browser_tab.browser.setUrl(QUrl(url))
        browser_tab.display_title = "Yeni Sekme"
        def restore_zoom(changed_url):
            host = changed_url.host().lower()
            if host and not self.incognito:
                try:
                    browser_tab.browser.setZoomFactor(float(self.settings.value("zoom/" + host, 1.0)))
                except (TypeError, ValueError):
                    browser_tab.browser.setZoomFactor(1.0)
        browser_tab.browser.urlChanged.connect(restore_zoom)
        if hasattr(browser_tab.browser, "page"):
            browser_tab.browser.page().findTextFinished.connect(
                lambda result, view=browser_tab.browser: self.update_find_result(result, view)
            )
        index = self.tabs.addTab(browser_tab, browser_tab.display_title)
        self.tabs.set_pinned(index, False)
        self.tabs.setTabToolTip(index, browser_tab.display_title)
        if not url:
            self.load_dashboard(browser_tab.browser)
        if not background:
            self.tabs.setCurrentIndex(index)
        browser_tab.browser.urlChanged.connect(
            lambda changed_url, tab=browser_tab: self.update_url_bar(changed_url, tab)
        )
        browser_tab.browser.urlChanged.connect(self.schedule_page_color_scheme_sync)
        browser_tab.browser.titleChanged.connect(
            lambda title, tab=browser_tab: self.update_tab_title(tab, title)
        )
        browser_tab.loading_icon = SpawnLoadingIcon(
            lambda icon, tab=browser_tab: self.update_tab_icon(tab, icon), browser_tab
        )
        browser_tab.browser.loadStarted.connect(browser_tab.loading_icon.start)
        browser_tab.browser.loadStarted.connect(
            lambda tab=browser_tab: self._on_tab_load_started_spectre(tab)
        )
        browser_tab.browser.loadFinished.connect(
            lambda ok, loader=browser_tab.loading_icon, tab=browser_tab: (
                loader.finish(),
                self._on_tab_load_finished_spectre(tab, ok),
            )
        )
        browser_tab.browser.iconChanged.connect(browser_tab.loading_icon.set_site_icon)
        browser_tab.browser.urlChanged.connect(lambda url, tab=browser_tab: self.record_history(tab, url))
        if hasattr(browser_tab.browser, "page"):
            browser_tab.browser.page().audioMutedChanged.connect(lambda muted, tab=browser_tab: self.refresh_tab_audio(tab))
            browser_tab.browser.page().recentlyAudibleChanged.connect(lambda audible, tab=browser_tab: self.refresh_tab_audio(tab))
        browser_tab.fullscreen_requested.connect(
            lambda request, tab=browser_tab: self.handle_fullscreen_request(request, tab)
        )
        if getattr(browser_tab, "is_webview2", False):
            browser_tab.browser.new_window_requested.connect(
                lambda target_url: self.add_new_tab(target_url.toString())
            )
            browser_tab.browser.set_download_resolver(self.resolve_webview2_download)
            browser_tab.browser.download_started.connect(self.handle_webview2_download)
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
        color_scheme = "light" if self.theme == "light" else "dark"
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
            title = current_widget.display_title
            self.tabs.set_pinned(current_index, current_widget.pinned)
            self._set_tab_title(current_widget, title)

            pinned_count = sum(
                1 for index in range(self.tabs.count())
                if getattr(self.tabs.widget(index), "pinned", False)
            )
            target_index = pinned_count - 1 if current_widget.pinned else pinned_count
            if current_index != target_index:
                self.tabs.tabBar().moveTab(current_index, target_index)
            self.tabs.setCurrentWidget(current_widget)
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
                if hasattr(widget, "dispose"):
                    widget.dispose()
                widget.deleteLater()
            self.schedule_page_color_scheme_sync()
        if self.tabs.count() == 0:
            self.add_new_tab()

    def is_dashboard_url(self, url):
        return (url.scheme() == "data" or url.toString() == "about:blank"
                or url == QUrl.fromLocalFile(runtime.APP_ASSETS_DIR + os.sep))

    def _update_url_security_indicator(self, url):
        action = getattr(self, "_url_security_action", None)
        if action is None:
            return
        if self.is_dashboard_url(url) or not url.toString():
            action.setIcon(voyager_icon("search", self.theme))
            action.setToolTip("Yeni sekme veya arama")
            self._update_shield_indicator(url)
            return
        scheme = url.scheme().lower()
        if scheme == "https":
            action.setIcon(voyager_icon("lock", self.theme, accent=True))
            action.setToolTip("Güvenli bağlantı (HTTPS)")
        elif scheme == "http":
            action.setIcon(voyager_icon("unlock", self.theme))
            action.setToolTip("Güvenli olmayan bağlantı (HTTP)")
        else:
            action.setIcon(voyager_icon("shield", self.theme))
            action.setToolTip(f"Yerel veya dahili sayfa ({scheme or 'dosya'})")
        self._update_shield_indicator(url)

    def _update_shield_indicator(self, url=None):
        shield = getattr(self, "_url_shield_action", None)
        blocker = getattr(self, "_tracker_blocker", None)
        if shield is None or blocker is None:
            return
        if url is None:
            tab = self.tabs.currentWidget() if hasattr(self, "tabs") else None
            url = tab.browser.url() if tab and hasattr(tab, "browser") else QUrl()
        host = (url.host() or "").rstrip(".").lower()
        allowed = blocker.is_host_allowed(host) if host else False
        active = blocker.enabled and not allowed
        count = blocker.blocked_count_for_host(host) if host else 0
        shield.setIcon(voyager_icon("shield", self.theme, accent=active))
        if not blocker.enabled:
            shield.setToolTip("Gizlilik kalkanı kapalı")
        elif allowed:
            shield.setToolTip(f"{host}: izleyicilere izin veriliyor")
        elif count:
            shield.setToolTip(f"Gizlilik kalkanı: {host} üzerinde {count} izleyici engellendi")
        else:
            shield.setToolTip(f"Gizlilik kalkanı etkin (toplam {blocker.total_blocked} engellendi)")

    def _on_tracker_blocked(self, host: str, _count: int):
        tab = self.tabs.currentWidget() if hasattr(self, "tabs") else None
        if tab and hasattr(tab, "browser"):
            current_host = (tab.browser.url().host() or "").rstrip(".").lower()
            if current_host == host:
                self._update_shield_indicator(tab.browser.url())

    def show_privacy_shield_menu(self):
        blocker = getattr(self, "_tracker_blocker", None)
        if blocker is None:
            return
        tab = self.tabs.currentWidget()
        url = tab.browser.url() if tab and hasattr(tab, "browser") else QUrl()
        host = (url.host() or "").rstrip(".").lower()
        menu = QMenu(self)
        site_count = blocker.blocked_count_for_host(host) if host else 0
        header = menu.addAction(
            f"{host}: {site_count} izleyici engellendi" if host else "Gizlilik Kalkanı"
        )
        header.setEnabled(False)
        total_act = menu.addAction(f"Toplam engellenen: {blocker.total_blocked}")
        total_act.setEnabled(False)
        menu.addSeparator()

        if host:
            allow_site = menu.addAction(f"Bu sitede ({host}) izleyicilere izin ver")
            allow_site.setCheckable(True)
            allow_site.setChecked(blocker.is_host_allowed(host))
            def toggle_site(checked):
                blocker.set_host_allowed(host, checked)
                self.settings.setValue("privacy/allowed_hosts", blocker.allowed_hosts)
                self._update_shield_indicator(url)
                if tab and hasattr(tab, "browser"):
                    tab.browser.reload()
            allow_site.triggered.connect(toggle_site)

        global_toggle = menu.addAction("İzleyici engelleyiciyi etkinleştir")
        global_toggle.setCheckable(True)
        global_toggle.setChecked(blocker.enabled)
        def toggle_global(checked):
            self.block_trackers = checked
            self.settings.setValue("privacy/block_trackers", checked)
            blocker.set_enabled(checked)
            self._update_shield_indicator(url)
        global_toggle.triggered.connect(toggle_global)

        pos = self.url_bar.mapToGlobal(self.url_bar.rect().bottomRight())
        menu.exec(pos)

    def update_url_bar(self, url, browser_tab=None):
        if browser_tab is not None and browser_tab is not self.tabs.currentWidget():
            return
        self._update_url_security_indicator(url)
        self.url_bar.setText("" if self.is_dashboard_url(url) else url.toString())

    def handle_fullscreen_request(self, request, tab=None):
        request.accept()
        if request.toggleOn():
            self._fullscreen_tab = tab or self.tabs.currentWidget()
            self._pre_fullscreen_maximized = self.isMaximized()
            self.tabs.set_chrome_visible(False)
            self.status.hide()
            self.downloads_panel.hide()
            self.update_notice.hide()
            self.showFullScreen()
        else:
            self.exit_fullscreen()

    def toggle_fullscreen(self):
        if self.isFullScreen():
            self.exit_fullscreen()
        else:
            self._fullscreen_tab = None
            self._pre_fullscreen_maximized = self.isMaximized()
            self.tabs.set_chrome_visible(False)
            self.status.hide()
            self.downloads_panel.hide()
            self.update_notice.hide()
            self.showFullScreen()

    def exit_fullscreen(self):
        if not self.isFullScreen() and self._fullscreen_tab is None:
            return
        tab = self._fullscreen_tab
        self._fullscreen_tab = None
        if tab is not None and hasattr(tab, "browser") and hasattr(tab.browser, "page"):
            tab.browser.page().triggerAction(QWebEnginePage.WebAction.ExitFullScreen)
        self.tabs.set_chrome_visible(True)
        self.status.show()
        if self._pre_fullscreen_maximized:
            self.showMaximized()
        else:
            self.showNormal()

    def focus_address_bar(self):
        if self.isFullScreen():
            self.tabs.set_chrome_visible(True)
        self.url_bar.setFocus()
        self.url_bar.selectAll()

    def switch_tab(self, delta: int):
        count = self.tabs.count()
        if count <= 1:
            return
        target = (self.tabs.currentIndex() + delta) % count
        self.tabs.setCurrentIndex(target)

    def select_tab_number(self, number: int):
        count = self.tabs.count()
        if count <= 0:
            return
        index = count - 1 if number == 9 else min(number - 1, count - 1)
        self.tabs.setCurrentIndex(index)

    def hard_refresh_page(self):
        current_tab = self.tabs.currentWidget()
        if current_tab and hasattr(current_tab, "browser"):
            if hasattr(current_tab.browser, "page"):
                current_tab.browser.page().triggerAction(
                    QWebEnginePage.WebAction.ReloadAndBypassCache
                )
            else:
                current_tab.browser.reload()

    def handle_escape(self):
        if self.isFullScreen() or self._fullscreen_tab is not None:
            self.exit_fullscreen()
        elif hasattr(self, "feature_bar") and self.feature_bar.isVisible():
            self.close_find()
        else:
            current_tab = self.tabs.currentWidget()
            if current_tab and hasattr(current_tab, "browser"):
                current_tab.browser.stop()

    def open_new_window(self):
        new_window = PyVoyager(incognito=False)
        new_window.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self._child_windows.append(new_window)
        new_window.destroyed.connect(
            lambda *_args, target=new_window: self._forget_child_window(target)
        )
        new_window.show()

    def _forget_child_window(self, window):
        if window in self._child_windows:
            self._child_windows.remove(window)

    def show_history(self):
        self.open_internal_page("voyager://history")

    def refresh_bookmarks_bar(self):
        bar = getattr(self, "bookmarks_bar", None)
        if bar is None:
            return
        bar.clear()
        entries = self.settings.value("bookmarks", [], type=list)
        if not entries:
            empty_action = bar.addAction("Yer imi yok (Ctrl+D ile ekle)")
            empty_action.setEnabled(False)
            return
        for entry in entries[:25]:
            title = (entry.get("title") or entry.get("url", "")).strip()
            url = entry.get("url", "")
            action = bar.addAction(title[:28] + ("…" if len(title) > 28 else ""))
            action.setIcon(voyager_icon("bookmark", self.theme))
            action.setToolTip(url)
            action.triggered.connect(lambda _checked=False, target=url: self.add_new_tab(target))

    def toggle_bookmarks_bar(self):
        bar = getattr(self, "bookmarks_bar", None)
        if bar is None:
            return
        visible = not bar.isVisible()
        bar.setVisible(visible)
        self.settings.setValue("toolbar/bookmarks_bar", visible)
        if visible:
            self.refresh_bookmarks_bar()

    def save_page(self):
        current_tab = self.tabs.currentWidget()
        if current_tab and hasattr(current_tab, "browser") and hasattr(current_tab.browser, "page"):
            current_tab.browser.page().triggerAction(QWebEnginePage.WebAction.SavePage)

    def print_page(self):
        current_tab = self.tabs.currentWidget()
        if not current_tab or not hasattr(current_tab, "browser"):
            return
        if hasattr(current_tab.browser, "print_page"):
            current_tab.browser.print_page()
            return
        if not hasattr(current_tab.browser, "print"):
            return
        from PyQt6.QtPrintSupport import QPrintDialog, QPrinter
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        dialog = QPrintDialog(printer, self)
        dialog.setWindowTitle("Sayfayı yazdır")
        if dialog.exec() == QPrintDialog.DialogCode.Accepted:
            current_tab.browser.print(printer)

    def view_page_source(self):
        current_tab = self.tabs.currentWidget()
        if not current_tab or not hasattr(current_tab, "browser"):
            return
        url = current_tab.browser.url()
        if url.scheme() in ("http", "https", "file") and hasattr(current_tab.browser, "page"):
            self.add_new_tab("view-source:" + url.toString())
        elif hasattr(current_tab.browser, "page"):
            current_tab.browser.page().triggerAction(QWebEnginePage.WebAction.ViewSource)

    def toggle_devtools(self):
        current_tab = self.tabs.currentWidget()
        if not current_tab or not hasattr(current_tab, "browser"):
            return
        if hasattr(current_tab.browser, "open_devtools"):
            current_tab.browser.open_devtools()
            return
        if not hasattr(current_tab.browser, "page"):
            return
        if self._devtools_dock is not None and self._devtools_dock.isVisible():
            self._devtools_dock.hide()
            return
        if self._devtools_dock is None:
            dock = QDockWidget("Geliştirici Araçları", self)
            dock.setObjectName("devtoolsDock")
            view = QWebEngineView(dock)
            view.setPage(QWebEnginePage(self.web_profile, view))
            dock.setWidget(view)
            self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, dock)
            self._devtools_dock = dock
            self._devtools_view = view
        current_tab.browser.page().setDevToolsPage(self._devtools_view.page())
        self._devtools_dock.show()
        self._devtools_dock.raise_()

    def wipe_all_browsing_data(self):
        """Erase all browsing history, cookies, site storage, WebView2 data, and signed-in sessions."""
        import shutil

        # 1. Clear Qt WebEngine cookies (logs out of all websites), cache, and visited links
        if hasattr(self, "web_profile") and self.web_profile is not None:
            cookie_store = self.web_profile.cookieStore()
            if cookie_store is not None:
                cookie_store.deleteAllCookies()
                cookie_store.deleteSessionCookies()
            self.web_profile.clearAllVisitedLinks()
            self.web_profile.clearHttpCache()

        # 2. Clear open tabs' DOM storage (localStorage / sessionStorage)
        if hasattr(self, "tabs"):
            clear_js = (
                "(() => { try { localStorage.clear(); } catch(e) {} "
                "try { sessionStorage.clear(); } catch(e) {} })()"
            )
            for idx in range(self.tabs.count()):
                tab = self.tabs.widget(idx)
                self._run_js_on_tab(tab, clear_js)

        # 3. Best-effort cleanup of persistent site storage & WebView2 data on disk
        profile_dir = getattr(self, "profile_dir", "")
        if profile_dir and os.path.isdir(profile_dir):
            for folder in (
                "webview2",
                "Local Storage",
                "Session Storage",
                "IndexedDB",
                "Service Worker",
                "Cache",
                "Code Cache",
                "GPUCache",
            ):
                target = os.path.join(profile_dir, folder)
                if os.path.isdir(target):
                    shutil.rmtree(target, ignore_errors=True)
            for fname in ("Visited Links", "Cookies", "Cookies-journal", "History", "History-journal"):
                fpath = os.path.join(profile_dir, fname)
                if os.path.isfile(fpath):
                    try:
                        os.remove(fpath)
                    except OSError:
                        pass

        # 4. Sign out PyVoyager's Google account session and delete cached avatar/tokens
        if hasattr(self, "auth_manager") and self.auth_manager is not None:
            self.auth_manager.sign_out()
            self.refresh_profile_menu()

        # 5. Clear QSettings history, visits, saved sessions, per-site zoom, and tracker state
        for key in (
            "history",
            "site_visits",
            "session/tabs",
            "session/records",
            "session/selected",
            "zoom",
            "privacy/allowed_hosts",
        ):
            self.settings.remove(key)
        self.settings.sync()

        if hasattr(self, "_closed_tabs"):
            self._closed_tabs.clear()
        if hasattr(self, "reopen_tab_action"):
            self.reopen_tab_action.setEnabled(False)
        blocker = getattr(self, "_tracker_blocker", None)
        if blocker is not None:
            for host in list(blocker.allowed_hosts):
                blocker.set_host_allowed(host, False)
            with blocker._lock:
                blocker._blocked_by_host.clear()
                blocker._total_blocked = 0

        if hasattr(self, "refresh_library_menus"):
            self.refresh_library_menus()
        if hasattr(self, "_update_shield_indicator"):
            self._update_shield_indicator()

    def clear_browsing_data(self) -> bool:
        answer = QMessageBox.question(
            self,
            "Tüm tarama verilerini temizle",
            "Tüm gezinme geçmişi, çerezler, açık site oturumları (Google, YouTube, Roblox vb.), "
            "önbellek, yerel site verileri, kapatılan sekmeler ve PyVoyager Google hesap oturumu "
            "kalıcı olarak silinecek.\n\nDevam edilsin mi?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return False
        self.wipe_all_browsing_data()
        self.status.showMessage("Tüm tarama verileri, çerezler ve oturumlar temizlendi.", 6000)
        return True

    def update_current_tab(self, index):
        browser_tab = self.tabs.widget(index)
        if browser_tab and hasattr(browser_tab, "browser"):
            if getattr(browser_tab, "sleeping", False):
                browser_tab.wake_tab()
                self._refresh_sleep_title(browser_tab)
            if hasattr(browser_tab, "touch_activity"):
                browser_tab.touch_activity()
            self.update_url_bar(browser_tab.browser.url(), browser_tab)
            if (
                self._devtools_dock is not None
                and self._devtools_dock.isVisible()
                and self._devtools_view is not None
                and hasattr(browser_tab.browser, "page")
            ):
                browser_tab.browser.page().setDevToolsPage(self._devtools_view.page())

    def _tab_audio_prefix(self, browser_tab) -> str:
        if not browser_tab or not hasattr(browser_tab, "browser") or not hasattr(browser_tab.browser, "page"):
            return ""
        page = browser_tab.browser.page()
        if page.isAudioMuted():
            return "[Sessiz] "
        if page.recentlyAudible():
            return "[Ses] "
        return ""

    def update_tab_title(self, browser_tab, title):
        index = self.tabs.indexOf(browser_tab)
        if index >= 0:
            prefix = self._tab_audio_prefix(browser_tab)
            self._set_tab_title(
                browser_tab,
                prefix + (title or browser_tab.browser.url().host() or "Yeni Sekme"),
            )
            self.record_history(browser_tab, browser_tab.browser.url())

    def _set_tab_title(self, browser_tab, title):
        index = self.tabs.indexOf(browser_tab)
        if index < 0:
            return
        browser_tab.display_title = title
        self.tabs.setTabText(index, "" if browser_tab.pinned else title)
        self.tabs.setTabToolTip(
            index,
            f"Sabit sekme — {title}" if browser_tab.pinned else title,
        )
        self.tabs.tabBar().updateGeometry()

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
        # Count navigation changes once, even when the page title changes later.
        current = url.toString()
        previous = getattr(tab, "_last_visit_url", None)
        tab._last_visit_url = current
        if not self.incognito and url.scheme() in ("http", "https") and current != previous:
            import time
            host = url.host().lower().removeprefix("www.")
            visits = self.settings.value("site_visits", {}, type=dict)
            entry = visits.get(host, {})
            visits[host] = {"url": url.scheme() + "://" + url.authority() + "/",
                            "count": int(entry.get("count", 0)) + 1, "last": time.time()}
            self.settings.setValue("site_visits", visits)
        if self.incognito or url.scheme() not in ("http", "https"):
            return
        records = self.settings.value("history", [], type=list)
        entry = {"title": tab.browser.title() or url.host(), "url": url.toString()}
        records = [item for item in records if item.get("url") != entry["url"]]
        records.insert(0, entry)
        self.settings.setValue("history", records[:500])
        self.refresh_library_menus()

    def refresh_library_menus(self):
        menu_icons = {"bookmarks": "bookmark", "history": "history", "reading": "reading"}
        for menu, key in ((self.bookmarks_menu, "bookmarks"), (self.history_menu, "history"), (self.reading_menu, "reading")):
            menu.clear()
            entries = [] if self.incognito else self.settings.value(key, [], type=list)
            for entry in entries[:40]:
                action = menu.addAction(entry.get("title") or entry.get("url", ""))
                action.setIcon(voyager_icon(menu_icons[key], self.theme))
                action.setToolTip(entry.get("url", ""))
                action.triggered.connect(lambda checked=False, target=entry.get("url", ""): self.add_new_tab(target))
            menu.addSeparator()
            action = menu.addAction("Geçerli sayfayı ekle…")
            action.setIcon(voyager_icon(menu_icons[key], self.theme, accent=True))
            action.triggered.connect(lambda checked=False, target=key: self.save_library_entry(target))
            if key == "bookmarks":
                menu.addSeparator()
                manage_action = menu.addAction("Yer imleri yöneticisi", lambda: self.open_internal_page("voyager://bookmarks"))
                manage_action.setIcon(voyager_icon("bookmark", self.theme, accent=True))
                export_action = menu.addAction("Yer imlerini dışa aktar…", self.export_bookmarks)
                export_action.setIcon(voyager_icon("downloads", self.theme))
                import_action = menu.addAction("Yer imlerini içe aktar…", self.import_bookmarks)
                import_action.setIcon(voyager_icon("library", self.theme))
        self._refresh_omnibox_completer()

    def save_library_entry(self, key):
        tab = self.tabs.currentWidget()
        if not tab or self.incognito:
            return
        url = tab.browser.url().toString()
        if not url or url == "about:blank" or self.is_dashboard_url(tab.browser.url()):
            self.status.showMessage("Bu sayfa yer imlerine eklenemez.", 3000)
            return
        title, ok = QInputDialog.getText(self, "Kaydet", "Başlık:", text=tab.browser.title() or url)
        if ok and title.strip():
            entries = self.settings.value(key, [], type=list)
            entries.insert(0, {"title": title.strip(), "url": url})
            self.settings.setValue(key, entries[:500])
            self.refresh_library_menus()
            if key == "bookmarks":
                self.refresh_bookmarks_bar()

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
            safe_entries = []
            for entry in loaded:
                parsed = QUrl(entry["url"].strip())
                if parsed.scheme().lower() not in ("http", "https") or not parsed.host():
                    continue
                normalized_url = parsed.toString()
                if normalized_url not in known:
                    known.add(normalized_url)
                    safe_entries.append({
                        "title": str(entry.get("title") or parsed.host()),
                        "url": normalized_url,
                    })
            self.settings.setValue("bookmarks", existing + safe_entries)
            self.refresh_library_menus()
        except (OSError, ValueError, json.JSONDecodeError) as error:
            QMessageBox.warning(self, "İçe aktarılamadı", f"Yer imi dosyası okunamadı:\n{error}")

    def reopen_last_tab(self):
        if self._closed_tabs:
            self.add_new_tab(self._closed_tabs.pop())
        self.reopen_tab_action.setEnabled(bool(self._closed_tabs))

    def toggle_current_tab_audio(self):
        tab = self.tabs.currentWidget()
        if tab and hasattr(tab.browser, "page"):
            tab.browser.page().setAudioMuted(not tab.browser.page().isAudioMuted())

    def show_tab_context_menu(self, position):
        index = self.tabs.tabBar().tabAt(position)
        if index < 0:
            menu = QMenu(self)
            new_tab = menu.addAction("Yeni sekme", self.add_new_tab)
            new_tab.setIcon(voyager_icon("new_tab", self.theme))
            if self._closed_tabs:
                menu.addAction(self.reopen_tab_action)
            menu.exec(self.tabs.tabBar().mapToGlobal(position))
            return
        self.tabs.setCurrentIndex(index)
        menu = QMenu(self)
        tab = self.tabs.widget(index)
        refresh_action = menu.addAction("Sekmeyi yenile", tab.browser.reload)
        refresh_action.setIcon(voyager_icon("reload", self.theme))
        duplicate_action = menu.addAction("Sekmeyi çoğalt", lambda t=tab: self.duplicate_tab(t))
        duplicate_action.setIcon(voyager_icon("new_tab", self.theme))
        qr_tab_action = menu.addAction("Telefonda aç (QR)", lambda t=tab: self.show_qr_share_for_tab(t))
        qr_tab_action.setIcon(voyager_icon("share", self.theme))
        has_page = hasattr(tab.browser, "page")
        is_muted = tab.browser.page().isAudioMuted() if has_page else False
        self.audio_action.setEnabled(has_page)
        self.audio_action.setText("Sekme sesini aç" if is_muted else "Sekme sesini kapat")
        self.audio_action.setIcon(voyager_icon(
            "mute" if is_muted else "sound", self.theme
        ))
        menu.addAction(self.audio_action)
        self.pin_tab_action.setIcon(voyager_icon("pin", self.theme))
        self.pin_tab_action.setText(
            "Sabitlemeyi kaldır" if getattr(tab, "pinned", False) else "Sekmeyi sabitle"
        )
        menu.addAction(self.pin_tab_action)
        sleep_label = "Sekmeyi uyandır" if getattr(tab, "sleeping", False) else "Sekmeyi uyut (RAM tasarrufu)"
        sleep_action = menu.addAction(sleep_label, lambda t=tab: self.toggle_tab_sleep(t))
        sleep_action.setIcon(voyager_icon("sleep", self.theme))
        menu.addAction("Sekme grubunu düzenle", self.group_tab)
        bookmark_action = menu.addAction("Yer imlerine ekle", lambda: self.save_library_entry("bookmarks"))
        bookmark_action.setIcon(voyager_icon("bookmark", self.theme))
        reading_action = menu.addAction("Okuma listesine ekle", lambda: self.save_library_entry("reading"))
        reading_action.setIcon(voyager_icon("reading", self.theme))
        recent_history = menu.addMenu("Son ziyaret edilenler")
        for entry in self.settings.value("history", [], type=list)[:12] if not self.incognito else []:
            action = recent_history.addAction(entry.get("title") or entry.get("url", ""))
            action.triggered.connect(lambda checked=False, target=entry.get("url", ""): self.add_new_tab(target))
        recent_history.setEnabled(recent_history.actions() != [])
        menu.addAction("Sekmelerde ara…", self.prompt_tab_search)
        menu.actions()[-1].setIcon(voyager_icon("search", self.theme))
        menu.addAction(self.reopen_tab_action)
        menu.addSeparator()
        menu.addAction("Sekmeyi kapat", lambda: self.close_tab(index))
        menu.actions()[-1].setIcon(voyager_icon("close", self.theme))
        menu.addAction("Sağdaki sekmeleri kapat", lambda: self.close_tabs_to_right(index))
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
            self._set_tab_title(tab, self._tab_audio_prefix(tab) + title)

    def update_tab_icon(self, browser_tab, icon):
        index = self.tabs.indexOf(browser_tab)
        if index >= 0:
            self.tabs.setTabIcon(index, icon)

    def navigate_to_url(self):
        text = self.url_bar.text().strip()
        if not text:
            return
        if text.lower().startswith("voyager://"):
            if self.open_internal_page(text.lower()):
                return
        if text == "???" or text.lower().startswith("spectre://"):
            current_tab = self.tabs.currentWidget()
            if current_tab and hasattr(current_tab, "browser"):
                from ..core.spectre import build_spectre_status_html, resolve_spectre_phase
                phase = resolve_spectre_phase(
                    str(self.settings.value("appearance/spectre_phase", "auto")),
                    str(self.settings.value("appearance/spectre_started", "")),
                )
                current_tab.browser.setHtml(
                    build_spectre_status_html(phase=phase, reduced_motion=self.game_mode),
                    QUrl("about:blank"),
                )
                self.url_bar.setText("spectre://status")
                self.status.showMessage("Gizli Spectre bozulma günlüğü açıldı.", 4000)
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
                target = current_tab.browser if hasattr(current_tab.browser, "grab") else current_tab
                target.grab().save(file_path, "PNG")

    def start_idm_download(self, url, file_path=None):
        """Send a direct download URL to the installed IDM application."""
        if url.scheme().lower() not in ("http", "https", "ftp") or not url.host():
            return False
        if not os.path.isfile(self.idm_executable):
            return False
        arguments = ["/d", url.toString()]
        if file_path:
            arguments.extend(["/p", os.path.dirname(file_path),
                              "/f", os.path.basename(file_path), "/n"])
        started, _ = QProcess.startDetached(
            self.idm_executable, arguments, os.path.dirname(self.idm_executable)
        )
        return started

    def download_media_with_idm(self, url):
        if not os.path.isfile(self.idm_executable):
            QMessageBox.information(self, "IDM bulunamadı", "Ayarlar bölümünden IDMan.exe yolunu seçin.")
            return
        if not self.start_idm_download(url):
            QMessageBox.warning(self, "IDM başlatılamadı", "Bağlantıyı ve IDMan.exe yolunu kontrol edin.")

    def show_idm_media_info(self):
        QMessageBox.information(
            self,
            "IDM medya aktarımı",
            "Bu oynatıcı doğrudan aktarılabilir bir medya bağlantısı sunmuyor. "
            "IDM komut satırı sayfa adresini video dosyasına dönüştürmez. "
            "Site doğrudan bir dosya bağlantısı sağlıyorsa o bağlantıya sağ tıklayıp "
            "“Bağlantıyı IDM ile indir” seçeneğini kullanabilirsiniz.",
        )

    def choose_video_for_idm(self, url):
        if getattr(self, "_video_worker", None) is not None:
            self.status.showMessage("Video seçenekleri zaten hazırlanıyor.", 4000)
            return
        self.status.showMessage("Video seçenekleri hazırlanıyor…")
        self._video_page_url = url.toString()
        worker = VideoFormatsWorker(url.toString())
        self._video_worker = worker
        worker.ready.connect(self._video_formats_ready)
        worker.failed.connect(self._video_formats_failed)
        worker.finished.connect(self._video_formats_finished)
        worker.start_managed()

    def _video_formats_finished(self):
        self._video_worker = None
        self.status.clearMessage()

    def _video_formats_failed(self, message=""):
        text = message or (
            "Video herkese açık olmayabilir veya yt-dlp bu videoyu şu anda desteklemiyor olabilir. "
            "yt-dlp sürümünü ve bağlantınızı kontrol edin."
        )
        title = "Erişim reddedildi (HTTP 403)" if "HTTP 403" in text else "Video seçenekleri alınamadı"
        QMessageBox.warning(self, title, text)

    def _video_formats_ready(self, choices):
        if not choices:
            QMessageBox.information(
                self, "İndirilebilir biçim bulunamadı",
                "Bu video için indirilebilir video veya ses biçimi bulunamadı.",
            )
            return
        labels = [choice["label"] for choice in choices]
        label, accepted = QInputDialog.getItem(
            self, "Video indir", "Video + ses veya yalnızca ses biçimini seçin", labels, 0, False
        )
        if accepted:
            index = labels.index(label)
            choice = choices[index]
            subtitle = None
            tracks = choice.get("subtitles") or []
            if choice.get("video") and tracks:
                track_labels = ["Altyazı yok"] + [
                    f"{track['name']} ({track['language']})"
                    + (" · otomatik" if track.get("automatic") else "")
                    for track in tracks
                ]
                selected, confirmed = QInputDialog.getItem(
                    self, "Altyazı seçimi",
                    "SRT olarak kaydedilecek ve videoya gömülecek altyazıyı seçin",
                    track_labels, 0, False,
                )
                if not confirmed:
                    return
                track_index = track_labels.index(selected)
                if track_index:
                    subtitle = tracks[track_index - 1]
            if choice.get("merge") or subtitle:
                format_id = choice.get("format_id")
                if not format_id:
                    QMessageBox.warning(
                        self, "Biçim kullanılamıyor",
                        "Seçilen video biçiminin kimliği bulunamadı. Başka bir biçim deneyin.",
                    )
                    return
                self.start_merged_video(
                    self._video_page_url, format_id, subtitle=subtitle,
                    combined=not choice.get("merge"),
                )
                return
            self.download_media_with_idm(QUrl(choice["url"]))

    def start_merged_video(self, page_url, format_id, subtitle=None, combined=False):
        if getattr(self, "_merge_worker", None) is not None:
            QMessageBox.information(self, "İndirme sürüyor", "Önce mevcut birleştirmeyi tamamlayın.")
            return
        directory = QFileDialog.getExistingDirectory(
            self, "Birleşik videonun kaydedileceği klasör", self.download_directory
        )
        if not directory:
            return
        worker = MergedVideoWorker(page_url, format_id, directory, subtitle, combined)
        self._merge_worker = worker
        dialog = QProgressDialog(
            "Video ve ses PyVoyager ile indiriliyor ve birleştiriliyor…", "İptal", 0, 100, self
        )
        dialog.setWindowTitle("Birleşik video")
        dialog.setWindowModality(Qt.WindowModality.WindowModal)
        dialog.setAutoClose(False)
        dialog.setAutoReset(False)
        dialog.setMinimumDuration(0)
        dialog.canceled.connect(worker.cancelled.set)
        self._merge_dialog = dialog
        self._merge_directory = directory
        worker.progress.connect(self._update_merge_progress)
        worker.status_changed.connect(self._update_merge_status)
        worker.completed.connect(self._merged_video_completed)
        worker.failed.connect(self._merged_video_failed)
        worker.finished.connect(self._merged_video_finished)
        dialog.show()
        try:
            worker.start_managed()
        except Exception as exc:
            logging.getLogger(__name__).exception("Video indirme iş parçacığı başlatılamadı: %s", exc)
            self._close_merge_dialog()
            self._merge_worker = None
            QMessageBox.warning(
                self, "İndirme başarısız",
                "Video indirme işlemi başlatılamadı. Lütfen yeniden deneyin.",
            )

    def _close_merge_dialog(self):
        dialog = getattr(self, "_merge_dialog", None)
        self._merge_dialog = None
        if dialog is None:
            return
        try:
            dialog.canceled.disconnect()
        except (TypeError, RuntimeError):
            pass
        dialog.hide()
        dialog.close()
        dialog.deleteLater()

    def _update_merge_progress(self, value):
        dialog = getattr(self, "_merge_dialog", None)
        if dialog is None:
            return
        if value < 0:
            dialog.setRange(0, 0)
        else:
            dialog.setRange(0, 100)
            dialog.setValue(value)

    def _update_merge_status(self, text):
        dialog = getattr(self, "_merge_dialog", None)
        if dialog is None or not text:
            return
        dialog.setLabelText(text)

    def _merged_video_completed(self, output_path=""):
        self._close_merge_dialog()
        saved_location = output_path or getattr(self, "_merge_directory", "")
        QMessageBox.information(
            self, "Video hazır", f"Birleşik dosya kaydedildi.\n{saved_location}"
        )

    def _merged_video_failed(self, message=""):
        self._close_merge_dialog()
        text = message or (
            "Video indirilemedi veya birleştirilemedi. "
            "Bağlantıyı ve yt-dlp sürümünü kontrol edip yeniden deneyin."
        )
        title = "Erişim reddedildi (HTTP 403)" if "HTTP 403" in text else "İndirme başarısız"
        QMessageBox.warning(self, title, text)

    def _merged_video_finished(self):
        self._close_merge_dialog()
        self._merge_worker = None

    @staticmethod
    def sanitize_download_filename(raw_name: str) -> str:
        import re
        name = os.path.basename((raw_name or "").strip())
        name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .")
        stem, ext = os.path.splitext(name)
        reserved = {
            "CON", "PRN", "AUX", "NUL",
            *(f"COM{i}" for i in range(1, 10)),
            *(f"LPT{i}" for i in range(1, 10)),
        }
        if not name or stem.upper() in reserved:
            name = f"download_{stem}{ext}" if stem else "download"
        return name[:180]

    def handle_download(self, download: QWebEngineDownloadRequest):
        suggested_filename = self.sanitize_download_filename(download.suggestedFileName())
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
            if self.start_idm_download(download.url(), file_path):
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

    def resolve_webview2_download(self, url_str: str, suggested_path: str):
        suggested_filename = self.sanitize_download_filename(os.path.basename(suggested_path or ""))
        initial_path = os.path.join(self.download_directory, suggested_filename)
        if self.ask_download_location:
            file_path, _ = QFileDialog.getSaveFileName(
                self, "Dosyayı Kaydet", initial_path, "All Files (*)"
            )
            if not file_path:
                return None, True
        else:
            file_path = initial_path
            if os.path.exists(file_path):
                stem, extension = os.path.splitext(file_path)
                suffix = 1
                while os.path.exists(f"{stem} ({suffix}){extension}"):
                    suffix += 1
                file_path = f"{stem} ({suffix}){extension}"

        url = QUrl(url_str)
        if self.use_idm and url.scheme().lower() in ("http", "https", "ftp"):
            if self.start_idm_download(url, file_path):
                return None, True
        return file_path, False

    def handle_webview2_download(self, adapter):
        self.downloads_panel.add_download(adapter)
        self.downloads_panel.show()

    def closeEvent(self, event):
        if not self.incognito:
            if self.restore_tabs:
                import json
                session = [
                    self.tabs.widget(i).browser.url().toString()
                    for i in range(self.tabs.count())
                    if self.tabs.widget(i)
                ]
                self.settings.setValue("session/tabs", session)
                records = []
                for i in range(self.tabs.count()):
                    tab = self.tabs.widget(i)
                    url = tab.browser.url()
                    if self.is_dashboard_url(url):
                        target = ""
                    elif url.scheme() in ("http", "https"):
                        target = url.toString()
                    else:
                        continue
                    records.append({"url": target, "group": getattr(tab, "group_name", ""), "index": i})
                selected = next((n for n, record in enumerate(records)
                                 if record["index"] == self.tabs.currentIndex()), 0)
                self.settings.setValue("session/records", json.dumps(records, ensure_ascii=False))
                self.settings.setValue("session/selected", selected)
            else:
                self.settings.remove("session/tabs")
                self.settings.remove("session/records")
        else:
            self.web_profile.clearAllVisitedLinks()
            self.web_profile.clearHttpCache()
        merge_worker = getattr(self, "_merge_worker", None)
        if merge_worker is not None:
            merge_worker.cancelled.set()
            self._close_merge_dialog()
        video_worker = getattr(self, "_video_worker", None)
        if video_worker is not None and video_worker.isRunning():
            video_worker.quit()
            video_worker.wait(1500)
        auth_worker = getattr(self, "_auth_worker", None)
        if auth_worker is not None and auth_worker.isRunning():
            auth_worker.cancel()
            auth_worker.wait(1500)
        avatar_worker = getattr(self, "_avatar_worker", None)
        if avatar_worker is not None and avatar_worker.isRunning():
            avatar_worker.wait(1500)
        self._color_scheme_timer.stop()
        if self._color_scheme_worker and self._color_scheme_worker.isRunning():
            self._color_scheme_worker.wait()
            self._cdp_connections.update(self._color_scheme_worker.connections)
        for connection in self._cdp_connections.values():
            connection.close()
        self._cdp_connections.clear()
        for i in range(self.tabs.count()):
            tab = self.tabs.widget(i)
            if tab and hasattr(tab, "dispose"):
                tab.dispose()
        if self._split_tab is not None and hasattr(self._split_tab, "dispose"):
            self._split_tab.dispose()
        if (
            not self.incognito
            and getattr(self, "auto_install_updates", False)
            and getattr(self, "_verified_installer_path", "")
        ):
            self.launch_verified_installer(silent=True, close_after=False)
        super().closeEvent(event)

    def toggle_downloads_panel(self):
        self.open_internal_page("voyager://downloads")

    def show_shortcuts_guide(self):
        self.open_internal_page("voyager://shortcuts")

    def copy_clean_link(self):
        _title, raw_url = self._active_page_summary()
        cleaned = clean_tracking_url(raw_url)
        if not cleaned:
            return
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(cleaned)
        if cleaned != raw_url:
            self.status.showMessage("İzleme parametreleri temizlenerek bağlantı kopyalandı.", 4000)
        else:
            self.status.showMessage("Bağlantı panoya kopyalandı.", 3000)

    def _close_internal_tab(self, tab):
        idx = self.tabs.indexOf(tab)
        if idx >= 0:
            self.close_tab(idx)

    def open_internal_page(self, uri: str) -> bool:
        normalized = (uri or "").strip().lower().rstrip("/")
        for idx in range(self.tabs.count()):
            existing = self.tabs.widget(idx)
            if getattr(existing, "internal_url", "") == normalized:
                self.tabs.setCurrentIndex(idx)
                content = getattr(existing, "content_widget", None)
                if content is not None and hasattr(content, "refresh"):
                    content.refresh()
                self.update_url_bar(QUrl(normalized), existing)
                return True

        if normalized == "voyager://settings":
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
                block_trackers=self.block_trackers,
                engine_backend=self.engine_backend,
                auth_manager=self.auth_manager,
                on_google_sign_in=self.start_google_sign_in,
                on_google_sign_out=self.sign_out_google,
                parent=self,
            )
            dialog.setWindowFlags(Qt.WindowType.Widget)
            dialog.set_embedded_mode(True)
            tab = InternalPageTab(normalized, "Ayarlar", dialog, parent=self)
            dialog.settings_changed.connect(lambda d=dialog: self._apply_settings_dialog(d, tab=None, live=True))
            dialog.accepted.connect(lambda d=dialog, t=tab: self._apply_settings_dialog(d, t, live=False))
            dialog.rejected.connect(lambda t=tab: self._close_internal_tab(t))
            icon_key = "settings"
        elif normalized == "voyager://extensions":
            if self.incognito:
                QMessageBox.information(self, "Gizli pencere", "Qt WebEngine gizli profillerde tarayıcı eklentilerini desteklemiyor.")
                return True
            dialog = ExtensionsDialog(self, self)
            dialog.setWindowFlags(Qt.WindowType.Widget)
            tab = InternalPageTab(normalized, "Eklentiler", dialog, parent=self)
            dialog.finished.connect(lambda _r=0, t=tab: (self.refresh_extension_actions(), self._close_internal_tab(t)))
            icon_key = "extensions"
        elif normalized == "voyager://downloads":
            widget = DownloadsPageWidget(
                self.download_directory,
                get_downloads=lambda: list(self.downloads_panel.downloads),
                parent=self,
            )
            tab = InternalPageTab(normalized, "İndirilenler", widget, parent=self)
            icon_key = "downloads"
        elif normalized == "voyager://history":
            widget = HistoryPageWidget(incognito=self.incognito, parent=self)
            widget.open_url_requested.connect(lambda u: self.add_new_tab(u))
            widget.clear_data_requested.connect(
                lambda w=widget: (self.clear_browsing_data(), w.refresh())
            )
            tab = InternalPageTab(normalized, "Geçmiş", widget, parent=self)
            icon_key = "history"
        elif normalized == "voyager://bookmarks":
            widget = BookmarksPageWidget(parent=self)
            widget.open_url_requested.connect(lambda u: self.add_new_tab(u))
            widget.bookmarks_changed.connect(self.refresh_library_menus)
            tab = InternalPageTab(normalized, "Yer İmleri", widget, parent=self)
            icon_key = "bookmark"
        elif normalized == "voyager://shortcuts":
            widget = ShortcutsPageWidget(parent=self)
            tab = InternalPageTab(normalized, "Kısayollar", widget, parent=self)
            icon_key = "settings"
        else:
            return False

        index = self.tabs.addTab(tab, tab.display_title)
        self.tabs.set_pinned(index, False)
        self.tabs.setTabIcon(index, voyager_icon(icon_key, self.theme, accent=True))
        self.tabs.setTabToolTip(index, normalized)
        self.tabs.setCurrentIndex(index)
        self.update_url_bar(QUrl(normalized), tab)
        return True

    def refresh_profile_menu(self):
        if not hasattr(self, "profile_menu") or not hasattr(self, "profile_button"):
            return
        self.profile_menu.clear()
        account = self.auth_manager.account if hasattr(self, "auth_manager") else None
        signing_in = self._auth_worker is not None and self._auth_worker.isRunning()
        if account is not None:
            avatar_path = self.auth_manager.avatar_cache_path()
            avatar_icon = circular_avatar_icon(avatar_path, 26)
            if avatar_icon is not None:
                self.profile_button.setText("")
                self.profile_button.setIcon(avatar_icon)
                self.profile_button.setIconSize(QSize(26, 26))
            else:
                self.profile_button.setIcon(QIcon())
                self.profile_button.setText(account.initials)
                if account.picture:
                    self._fetch_profile_avatar(account.picture, avatar_path)
            self.profile_button.setToolTip(f"{account.display_name} ({account.email})")
            header = self.profile_menu.addAction(account.display_name)
            header.setEnabled(False)
            sub = self.profile_menu.addAction(account.email)
            sub.setEnabled(False)
            self.profile_menu.addSeparator()
            self.profile_menu.addAction("Google hesabından çıkış yap", self.sign_out_google)
        else:
            self.profile_button.setText("")
            self.profile_button.setIcon(google_logo_icon(18))
            self.profile_button.setIconSize(QSize(18, 18))
            self.profile_button.setToolTip("Google ile giriş yap")
            if signing_in:
                pending = self.profile_menu.addAction("Google girişi bekleniyor…")
                pending.setEnabled(False)
                self.profile_menu.addAction("Girişi iptal et", self.cancel_google_sign_in)
            else:
                sign_in = self.profile_menu.addAction("Google ile giriş yap…", self.start_google_sign_in)
                sign_in.setIcon(google_logo_icon(16))
                if hasattr(self, "auth_manager") and not self.auth_manager.is_configured():
                    sign_in.setToolTip("pyvoyager/login/client_secret_*.json dosyası gerekli")

    def _fetch_profile_avatar(self, url: str, target_path: str):
        if not url or not target_path:
            return
        if self._avatar_worker is not None and self._avatar_worker.isRunning():
            return
        worker = AvatarFetchWorker(url, target_path, parent=self)
        self._avatar_worker = worker
        worker.avatar_ready.connect(lambda _path: self.refresh_profile_menu())
        worker.finished.connect(self._on_avatar_worker_finished)
        worker.start()

    def _on_avatar_worker_finished(self):
        self._avatar_worker = None

    def _open_google_auth_tab(self, auth_url: str):
        self._pre_auth_tab_index = self.tabs.currentIndex()
        self._auth_tab = self.add_new_tab(auth_url)

    def _close_google_auth_tab(self):
        auth_tab = self._auth_tab
        self._auth_tab = None
        if auth_tab is not None:
            idx = self.tabs.indexOf(auth_tab)
            if idx >= 0 and self.tabs.count() > 1:
                self.close_tab(idx)
        if 0 <= self._pre_auth_tab_index < self.tabs.count():
            self.tabs.setCurrentIndex(self._pre_auth_tab_index)
        self._pre_auth_tab_index = -1

    def cancel_google_sign_in(self):
        if self._auth_worker is not None and self._auth_worker.isRunning():
            self._auth_worker.cancel()
        self._close_google_auth_tab()
        self.refresh_profile_menu()
        self.status.showMessage("Google ile giriş iptal edildi.", 4000)

    def start_google_sign_in(self):
        if self._auth_worker is not None and self._auth_worker.isRunning():
            self.status.showMessage("Google girişi zaten sürüyor…", 4000)
            return
        if not self.auth_manager.is_configured():
            QMessageBox.information(
                self,
                "Google OAuth yapılandırılmadı",
                "pyvoyager/login/ klasöründe client_secret_*.json dosyası bulunamadı.",
            )
            return
        worker = GoogleSignInWorker(self.auth_manager, use_internal_tab=True, parent=self)
        self._auth_worker = worker
        worker.open_url_requested.connect(self._open_google_auth_tab)
        worker.signed_in.connect(self._on_google_signed_in)
        worker.failed.connect(self._on_google_sign_in_failed)
        worker.finished.connect(self._on_google_worker_finished)
        self.refresh_profile_menu()
        self.status.showMessage("Google ile giriş başlatıldı…", 5000)
        worker.start()

    def _on_google_signed_in(self, account):
        self._close_google_auth_tab()
        self.refresh_profile_menu()
        self.raise_()
        self.activateWindow()
        self.status.showMessage(f"Hoş geldin, {account.display_name}!", 6000)

    def _on_google_sign_in_failed(self, reason: str):
        self._close_google_auth_tab()
        self.refresh_profile_menu()
        self.status.showMessage(reason, 8000)
        QMessageBox.warning(self, "Google ile giriş başarısız", reason)

    def _on_google_worker_finished(self):
        self._auth_worker = None
        self.refresh_profile_menu()

    def sign_out_google(self):
        self.auth_manager.sign_out()
        self.refresh_profile_menu()
        self.status.showMessage("Google hesabından çıkış yapıldı.", 5000)

    def _refresh_sleep_title(self, tab):
        base = getattr(tab, "display_title", "Sekme").removeprefix("[Uyuyor] ")
        sleeping = getattr(tab, "sleeping", False)
        self._set_tab_title(tab, ("[Uyuyor] " + base) if sleeping else base)
        idx = self.tabs.indexOf(tab)
        if idx >= 0 and sleeping:
            self.tabs.setTabIcon(idx, voyager_icon("sleep", self.theme))

    def toggle_tab_sleep(self, tab):
        if not tab:
            return
        if getattr(tab, "sleeping", False):
            tab.wake_tab()
            self._refresh_sleep_title(tab)
            self.status.showMessage("Sekme uyandırıldı.", 3000)
        else:
            if tab is self.tabs.currentWidget():
                self.status.showMessage("Etkin sekme uyutulamaz; önce başka sekmeye geçin.", 4000)
                return
            if tab.sleep_tab():
                self._refresh_sleep_title(tab)
                self.status.showMessage("Sekme uyutuldu (RAM tasarrufu).", 3500)

    def sleep_background_tabs(self) -> int:
        current = self.tabs.currentWidget()
        slept = 0
        for index in range(self.tabs.count()):
            tab = self.tabs.widget(index)
            if not tab or tab is current or getattr(tab, "pinned", False):
                continue
            if hasattr(tab.browser, "page") and tab.browser.page().recentlyAudible():
                continue
            if tab.sleep_tab():
                self._refresh_sleep_title(tab)
                slept += 1
        return slept

    def check_idle_tabs_for_sleep(self):
        import time as _time
        threshold = 120.0 if self.game_mode else 900.0
        now = _time.monotonic()
        current = self.tabs.currentWidget()
        for index in range(self.tabs.count()):
            tab = self.tabs.widget(index)
            if not tab or tab is current or getattr(tab, "pinned", False) or getattr(tab, "sleeping", False):
                continue
            if hasattr(tab.browser, "page") and tab.browser.page().recentlyAudible():
                continue
            if now - getattr(tab, "last_active_at", now) >= threshold:
                if tab.sleep_tab():
                    self._refresh_sleep_title(tab)

    def toggle_game_mode(self, enabled: bool):
        self.game_mode = bool(enabled)
        self.settings.setValue("performance/game_mode", self.game_mode)
        if hasattr(self, "tabs") and hasattr(self.tabs.tabBar(), "_indicator_animation"):
            self.tabs.tabBar()._indicator_animation.setDuration(0 if self.game_mode else 180)
        if self.game_mode:
            slept = self.sleep_background_tabs()
            self.status.showMessage(
                f"Oyun Modu etkin: {slept} arka plan sekmesi uyutuldu, animasyonlar kısıldı.",
                6000,
            )
        else:
            self.status.showMessage("Oyun Modu kapatıldı.", 4000)

    def toggle_split_view(self, url=None):
        if self._split_panel is not None and self._split_panel.isVisible():
            self.close_split_view()
            return
        if self._split_panel is None:
            panel = QWidget(self.content_splitter)
            panel.setObjectName("splitViewPanel")
            vbox = QVBoxLayout(panel)
            vbox.setContentsMargins(0, 0, 0, 0)
            vbox.setSpacing(0)

            header_bar = QFrame(panel)
            header_bar.setObjectName("splitHeader")
            top = QHBoxLayout(header_bar)
            top.setContentsMargins(10, 6, 10, 6)
            top.setSpacing(6)
            split_url = QLineEdit(header_bar)
            split_url.setObjectName("splitAddressBar")
            split_url.setPlaceholderText("Bölünmüş görünüm adresi…")
            close_btn = QToolButton(header_bar)
            close_btn.setObjectName("splitCloseButton")
            close_btn.setText("×")
            close_btn.setFixedSize(26, 26)
            close_btn.setToolTip("Bölünmüş ekranı kapat")
            close_btn.clicked.connect(self.close_split_view)
            top.addWidget(split_url, 1)
            top.addWidget(close_btn)
            vbox.addWidget(header_bar)

            wv2_dir = os.path.join(self.profile_dir, "webview2") if not self.incognito else ""
            target_url = url if isinstance(url, str) and url else self.homepage
            split_tab = BrowserTab(
                profile=self.web_profile,
                homepage=target_url,
                engine=self.engine_status.active,
                user_data_dir=wv2_dir,
                incognito=self.incognito,
            )
            split_tab.browser.urlChanged.connect(
                lambda changed: split_url.setText(changed.toString())
            )
            def _nav_split():
                raw = split_url.text().strip()
                if not raw:
                    return
                candidate = QUrl(raw)
                if candidate.scheme().lower() not in ("http", "https", "file"):
                    candidate = QUrl("https://" + raw) if "." in raw and " " not in raw else QUrl(
                        self.search_engine.format(query=quote(raw, safe=""))
                    )
                split_tab.browser.setUrl(candidate)
            split_url.returnPressed.connect(_nav_split)
            vbox.addWidget(split_tab, 1)

            self._split_panel = panel
            self._split_tab = split_tab
            self._split_url_bar = split_url
            self.content_splitter.addWidget(panel)
        elif isinstance(url, str) and url and self._split_tab is not None:
            self._split_tab.browser.setUrl(QUrl(url))

        self._split_panel.show()
        self._apply_split_view_theme()
        total_w = max(800, self.content_splitter.width())
        self.content_splitter.setSizes([total_w // 2, total_w // 2])
        self.status.showMessage("Bölünmüş ekran açıldı.", 3500)

    def _apply_split_view_theme(self, colors=None):
        if self._split_panel is None:
            return
        if colors is None:
            colors = runtime.THEME_COLORS.get(self.theme, runtime.THEME_COLORS["dark"])
        self._split_panel.setStyleSheet(
            "QWidget#splitViewPanel { background: %(window)s; border-left: 1px solid %(border)s; }"
            " QFrame#splitHeader { background: %(surface)s; border-bottom: 1px solid %(border)s; }"
            " QLineEdit#splitAddressBar { background: %(window)s; color: %(text)s;"
            " border: 1px solid %(border)s; border-radius: 12px; padding: 5px 12px; font-size: 12px; }"
            " QLineEdit#splitAddressBar:focus { border-color: %(accent)s; }"
            " QToolButton#splitCloseButton { background: transparent; color: %(muted)s;"
            " border: 1px solid transparent; border-radius: 8px; font-size: 15px; font-weight: 600; }"
            " QToolButton#splitCloseButton:hover { background: %(raised)s; color: %(text)s; border-color: %(border)s; }" % colors
        )

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "status") and hasattr(self.status, "reposition"):
            self.status.reposition()
        if self._takeover_overlay is not None and self.centralWidget() is not None:
            self._takeover_overlay.setGeometry(self.centralWidget().rect())

    def _active_spectre_phase(self) -> int | None:
        if self.theme != "spectre" or self.incognito:
            return None
        from ..core.spectre import resolve_spectre_phase
        return resolve_spectre_phase(
            str(self.settings.value("appearance/spectre_phase", "auto")),
            str(self.settings.value("appearance/spectre_started", "")),
        )

    def _on_tab_load_started_spectre(self, tab):
        if self.game_mode or not self.spectre_effects:
            return
        phase = self._active_spectre_phase()
        if phase is None or phase < 3:
            return
        from ..core.spectre import spectre_phase_spec
        glitch = spectre_phase_spec(phase).get("glitch_title", "")
        if glitch:
            self._set_tab_title(tab, glitch)

    def _on_tab_load_finished_spectre(self, tab, ok: bool):
        if ok or self.theme != "spectre" or self.incognito:
            return
        if not tab or not hasattr(tab, "browser") or not hasattr(tab.browser, "setHtml"):
            return
        failed_url = tab.browser.url().toString()
        if not failed_url.startswith(("http://", "https://")):
            return
        phase = self._active_spectre_phase() or 3
        from ..core.spectre import build_spectre_error_html
        tab.browser.setHtml(build_spectre_error_html(failed_url, phase=phase), QUrl("about:blank"))

    def play_spectre_takeover(self, phase: int):
        if self.game_mode or not self.spectre_effects or self.centralWidget() is None:
            return
        from ..core.spectre import spectre_phase_spec
        spec = spectre_phase_spec(phase)
        c = spec["colors"]
        if self._takeover_overlay is not None:
            self._takeover_overlay.deleteLater()
            self._takeover_overlay = None
        overlay = QLabel(f"{spec['badge']}\n{spec['subtitle']}", self.centralWidget())
        overlay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        overlay.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        overlay.setStyleSheet(
            f"background: rgba(8, 2, 10, 210); color: {c['accent']};"
            f" border: 2px {spec['border_style']} {c['accent']};"
            " font-family: 'Segoe UI'; font-size: 16px; font-weight: 700; letter-spacing: 2px;"
        )
        overlay.setGeometry(self.centralWidget().rect())
        overlay.show()
        overlay.raise_()
        self._takeover_overlay = overlay
        QTimer.singleShot(950, self._clear_spectre_takeover)

        sound_path = os.path.join(runtime.APP_ASSETS_DIR, "intro", "two-time-respawn.mp3")
        if os.path.isfile(sound_path):
            try:
                from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer
                if self._spectre_audio_player is None:
                    self._spectre_audio_output = QAudioOutput(self)
                    self._spectre_audio_output.setVolume(0.35)
                    self._spectre_audio_player = QMediaPlayer(self)
                    self._spectre_audio_player.setAudioOutput(self._spectre_audio_output)
                self._spectre_audio_player.setSource(QUrl.fromLocalFile(sound_path))
                self._spectre_audio_player.play()
            except Exception:
                pass

    def _clear_spectre_takeover(self):
        if self._takeover_overlay is not None:
            self._takeover_overlay.hide()
            self._takeover_overlay.deleteLater()
            self._takeover_overlay = None

    def close_split_view(self):
        if self._split_panel is not None:
            self._split_panel.hide()
        if self._split_tab is not None:
            if hasattr(self._split_tab, "dispose"):
                self._split_tab.dispose()
            self._split_tab.deleteLater()
            self._split_tab = None
        if self._split_panel is not None:
            self._split_panel.deleteLater()
            self._split_panel = None
            self._split_url_bar = None
        self.status.showMessage("Bölünmüş ekran kapatıldı.", 3000)

    def _find_media_tab(self):
        for index in range(self.tabs.count()):
            tab = self.tabs.widget(index)
            if tab and hasattr(tab.browser, "page") and tab.browser.page().recentlyAudible():
                return tab
        return self.tabs.currentWidget()

    def _run_js_on_tab(self, tab, script: str):
        if not tab or not hasattr(tab, "browser"):
            return
        if hasattr(tab.browser, "page"):
            tab.browser.page().runJavaScript(script)
        elif hasattr(tab.browser, "execute_script"):
            tab.browser.execute_script(script)

    def toggle_media_playback(self):
        tab = self._find_media_tab()
        if not tab:
            return
        script = (
            "(() => {"
            "const m = Array.from(document.querySelectorAll('video, audio')).find(e => !e.paused) "
            "|| document.querySelector('video, audio');"
            "if (!m) return;"
            "if (m.paused) m.play().catch(()=>{}); else m.pause();"
            "})()"
        )
        self._run_js_on_tab(tab, script)
        self.status.showMessage("Medya oynatma durumu değiştirildi.", 2500)

    def toggle_picture_in_picture(self):
        tab = self._find_media_tab()
        if not tab:
            return
        script = (
            "(() => {"
            "if (document.pictureInPictureElement) { document.exitPictureInPicture().catch(()=>{}); return; }"
            "const v = Array.from(document.querySelectorAll('video')).find(e => !e.paused) "
            "|| document.querySelector('video');"
            "if (v && v.requestPictureInPicture) v.requestPictureInPicture().catch(()=>{});"
            "})()"
        )
        self._run_js_on_tab(tab, script)
        self.status.showMessage("Resim İçinde Resim (PiP) istendi.", 2500)

    def _active_page_summary(self) -> tuple[str, str]:
        tab = self.tabs.currentWidget() if hasattr(self, "tabs") else None
        if not tab or not hasattr(tab, "browser"):
            return "", ""
        return tab.browser.title() or "", tab.browser.url().toString()

    def toggle_side_notes(self):
        if self._notes_dock is None:
            dock = SideNotesDock(
                incognito=self.incognito,
                get_active_page=self._active_page_summary,
                parent=self,
            )
            self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, dock)
            self._notes_dock = dock
            dock.show()
            dock.raise_()
            return
        if self._notes_dock.isVisible():
            self._notes_dock.hide()
        else:
            self._notes_dock.show()
            self._notes_dock.raise_()

    def show_qr_share(self):
        _title, url = self._active_page_summary()
        if not url or not url.lower().startswith(("http://", "https://")):
            self.status.showMessage("QR kod yalnızca http/https web sayfaları için oluşturulabilir.", 4000)
            return
        dialog = QrShareDialog(url, parent=self)
        dialog.exec()

    def show_qr_share_for_tab(self, tab):
        if not tab or not hasattr(tab, "browser"):
            return
        url = tab.browser.url().toString()
        if not url.lower().startswith(("http://", "https://")):
            self.status.showMessage("QR kod yalnızca http/https web sayfaları için oluşturulabilir.", 4000)
            return
        dialog = QrShareDialog(url, parent=self)
        dialog.exec()

    def duplicate_tab(self, tab):
        if not tab or not hasattr(tab, "browser"):
            return
        url = tab.browser.url().toString()
        self.add_new_tab(url if url and url != "about:blank" else None)

    def close_tabs_to_right(self, keep_index: int):
        for idx in range(self.tabs.count() - 1, keep_index, -1):
            if not getattr(self.tabs.widget(idx), "pinned", False):
                self.close_tab(idx)

    def open_tab_switcher(self):
        from .features import CommandPaletteDialog
        entries = []
        for i in range(self.tabs.count()):
            t = self.tabs.widget(i)
            url = t.browser.url().host() if t and hasattr(t, "browser") else ""
            label = f"Sekme {i + 1}: {self.tabs.tabText(i)}"
            if url:
                label += f" ({url})"
            entries.append((label, f"Ctrl+{i + 1}" if i < 9 else "", lambda i=i: self.tabs.setCurrentIndex(i)))
        for closed_url in reversed(self._closed_tabs):
            entries.append((f"Son kapatılan: {closed_url}", "", lambda u=closed_url: self.add_new_tab(u)))
        dialog = CommandPaletteDialog(entries, theme=self.theme, parent=self)
        dialog.search_edit.setPlaceholderText("Açık veya kapatılan sekme ara…")
        if self.geometry().isValid():
            geo = self.frameGeometry()
            dialog.move(geo.center().x() - dialog.width() // 2, geo.top() + 90)
        if dialog.exec() == CommandPaletteDialog.DialogCode.Accepted and callable(dialog.selected_callback):
            dialog.selected_callback()

    def save_page_as_pdf(self):
        tab = self.tabs.currentWidget()
        if not tab or not hasattr(tab, "browser") or not hasattr(tab.browser, "page"):
            self.status.showMessage("PDF olarak kaydetme yalnızca Qt WebEngine sayfalarında kullanılabilir.", 4000)
            return
        default_name = self.sanitize_download_filename((tab.browser.title() or "sayfa") + ".pdf")
        initial = os.path.join(self.download_directory, default_name)
        file_path, _ = QFileDialog.getSaveFileName(self, "PDF olarak kaydet", initial, "PDF (*.pdf)")
        if not file_path:
            return
        tab.browser.page().printToPdf(file_path)
        self.status.showMessage(f"PDF kaydediliyor: {os.path.basename(file_path)}", 4000)

    def _refresh_omnibox_completer(self):
        model = getattr(self, "_omnibox_model", None)
        if model is None:
            return
        seen = set()
        suggestions = []
        for route in (
            "voyager://settings",
            "voyager://bookmarks",
            "voyager://history",
            "voyager://downloads",
            "voyager://extensions",
            "voyager://shortcuts",
            "spectre://status",
        ):
            seen.add(route)
            suggestions.append(route)
        for entry in self.settings.value("bookmarks", [], type=list):
            url = str(entry.get("url", "")).strip() if isinstance(entry, dict) else ""
            if url and url not in seen:
                seen.add(url)
                suggestions.append(url)
        if not self.incognito:
            for entry in self.settings.value("history", [], type=list)[:150]:
                url = str(entry.get("url", "")).strip() if isinstance(entry, dict) else ""
                if url and url not in seen:
                    seen.add(url)
                    suggestions.append(url)
        model.setStringList(suggestions)

    def show_site_info_menu(self):
        tab = self.tabs.currentWidget()
        url = tab.browser.url() if tab and hasattr(tab, "browser") else QUrl()
        host = (url.host() or "").strip()
        scheme = url.scheme().lower()
        menu = QMenu(self)
        if scheme == "https":
            status_text = f"Güvenli bağlantı (HTTPS) — {host}"
        elif scheme == "http":
            status_text = f"Güvenli olmayan bağlantı (HTTP) — {host}"
        elif scheme == "voyager":
            status_text = f"PyVoyager dahili sayfası ({url.toString()})"
        else:
            status_text = "Yeni sekme veya yerel sayfa"
        hdr = menu.addAction(status_text)
        hdr.setEnabled(False)
        menu.addSeparator()

        if tab and hasattr(tab, "browser") and hasattr(tab.browser, "zoomFactor"):
            pct = round(tab.browser.zoomFactor() * 100)
            zoom_act = menu.addAction(f"Yakınlaştırmayı sıfırla (%{pct})", lambda: self.change_zoom(0, reset=True))
            zoom_act.setEnabled(pct != 100)

        if scheme in ("http", "https"):
            menu.addAction("Telefonda aç (QR)", lambda: self.show_qr_share_for_tab(tab))
            menu.addAction("Temiz bağlantıyı kopyala", self.copy_clean_link)
            menu.addSeparator()
            menu.addAction(
                f"Bu sitenin ({host}) yerel verilerini temizle",
                lambda t=tab, h=host: self._clear_current_site_storage(t, h),
            )

        pos = self.url_bar.mapToGlobal(self.url_bar.rect().bottomLeft())
        menu.exec(pos)

    def _clear_current_site_storage(self, tab, host: str):
        if not tab:
            return
        self._run_js_on_tab(
            tab,
            "(() => { try { localStorage.clear(); } catch(e) {} "
            "try { sessionStorage.clear(); } catch(e) {} })()",
        )
        self.status.showMessage(f"{host} yerel depolama verileri temizlendi.", 4000)

    _DROPPABLE_EXTENSIONS = (".html", ".htm", ".pdf", ".png", ".jpg", ".jpeg", ".webp", ".svg", ".mp4")

    def dragEnterEvent(self, event):
        mime = event.mimeData()
        if mime and mime.hasUrls():
            for url in mime.urls():
                if url.isLocalFile() and url.toLocalFile().lower().endswith(self._DROPPABLE_EXTENSIONS):
                    event.acceptProposedAction()
                    return
        super().dragEnterEvent(event)

    def dropEvent(self, event):
        mime = event.mimeData()
        if mime and mime.hasUrls():
            opened = False
            for url in mime.urls():
                if url.isLocalFile():
                    path = url.toLocalFile()
                    if os.path.isfile(path) and path.lower().endswith(self._DROPPABLE_EXTENSIONS):
                        self.add_new_tab(QUrl.fromLocalFile(path).toString())
                        opened = True
            if opened:
                event.acceptProposedAction()
                return
        super().dropEvent(event)
