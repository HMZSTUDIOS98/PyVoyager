import json
import os

from PyQt6.QtCore import QSize, Qt, QSettings, QTimer, QUrl
from PyQt6.QtGui import QDesktopServices, QIcon, QMovie, QPixmap
from PyQt6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..core.runtime import APP_ASSETS_DIR, APP_VERSION, THEME_COLORS, default_idm_executable
from ..core.updater import DEFAULT_GITHUB_REPOSITORY, is_newer_version


class AnimatedCharacter(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Downloading...")
        self.setWindowFlags(Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.label = QLabel(self)
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        movie_path = os.path.join(APP_ASSETS_DIR, "Leafy.gif")
        movie = QMovie(movie_path)
        movie.setScaledSize(QSize(150, 150))
        self.label.setMovie(movie)
        movie.start()

        layout = QVBoxLayout(self)
        layout.addWidget(self.label)
        self.resize(160, 160)
        QTimer.singleShot(3000, self.close)


class SettingsDialog(QDialog):
    SEARCH_ENGINES = (
        ("Google", "https://www.google.com/search?q={query}"),
        ("Bing", "https://www.bing.com/search?q={query}"),
        ("DuckDuckGo", "https://duckduckgo.com/?q={query}"),
    )

    def __init__(
        self,
        homepage,
        search_engine,
        download_directory,
        ask_download_location,
        theme,
        use_idm=False,
        idm_executable="",
        restore_tabs=True,
        force_dark_pages=False,
        parent=None,
    ):
        super().__init__(parent)
        self.setWindowTitle("Ayarlar")
        self.resize(940, 720)
        self.setMinimumSize(860, 650)
        self._release_url = ""
        self.network_manager = QNetworkAccessManager(self)
        colors = THEME_COLORS.get(theme, THEME_COLORS["dark"])
        self.setStyleSheet(
            "QDialog { background: %(window)s; color: %(text)s; }"
            " QLabel, QCheckBox { color: %(text)s; }"
            " QLineEdit, QComboBox { background: %(surface)s; color: %(text)s;"
            " border: 1px solid %(border)s; padding: 4px;"
            " selection-background-color: %(accent)s; selection-color: %(selected_text)s; }"
            " QComboBox QAbstractItemView { background: %(surface)s; color: %(text)s;"
            " selection-background-color: %(accent)s; selection-color: %(selected_text)s; }"
            " QTabWidget::pane { border: 1px solid %(border)s; }"
            " QTabBar::tab { background: %(surface)s; color: %(text)s; padding: 7px 12px; }"
            " QTabBar::tab:selected { background: %(raised)s; }"
            " QPushButton, QDialogButtonBox QPushButton { background: %(raised)s;"
            " color: %(text)s; border: 1px solid %(border)s; padding: 5px 12px; }"
            " QPushButton:hover { border-color: %(accent)s; }" % colors
        )

        self.homepage_edit = QLineEdit(homepage)
        self.search_engine_combo = QComboBox()
        for name, template in self.SEARCH_ENGINES:
            self.search_engine_combo.addItem(name, template)
        engine_index = self.search_engine_combo.findData(search_engine)
        self.search_engine_combo.setCurrentIndex(max(engine_index, 0))

        self.theme_combo = QComboBox()
        self.theme_combo.addItem("Koyu", "dark")
        self.theme_combo.addItem("Açık", "light")
        theme_index = self.theme_combo.findData(theme)
        self.theme_combo.setCurrentIndex(max(theme_index, 0))
        self.force_dark_pages_check = QCheckBox("Web sayfalarını koyu tema ile zorla göster")
        self.force_dark_pages_check.setChecked(force_dark_pages)
        self.force_dark_pages_check.setToolTip(
            "Qt WebEngine'in koyu tema dönüştürmesini kullanır; bazı sayfaların görünümünü değiştirebilir."
        )
        self.restore_tabs_check = QCheckBox("Son oturumdaki sekmeleri açılışta geri yükle")
        self.restore_tabs_check.setChecked(restore_tabs)

        self.download_directory_edit = QLineEdit(download_directory)
        browse_button = QPushButton("Gözat...")
        browse_button.clicked.connect(self.choose_download_directory)
        directory_layout = QHBoxLayout()
        directory_layout.addWidget(self.download_directory_edit)
        directory_layout.addWidget(browse_button)

        self.ask_download_location_check = QCheckBox("Her indirmede konum sor")
        self.ask_download_location_check.setChecked(ask_download_location)
        self.use_idm_check = QCheckBox(
            "Tüm indirmeleri Internet Download Manager'a devret"
        )
        self.use_idm_check.setChecked(use_idm)
        self.idm_executable_edit = QLineEdit(idm_executable or default_idm_executable())
        idm_browse_button = QPushButton("Gözat...")
        idm_browse_button.clicked.connect(self.choose_idm_executable)
        idm_path_layout = QHBoxLayout()
        idm_path_layout.addWidget(self.idm_executable_edit)
        idm_path_layout.addWidget(idm_browse_button)
        idm_note = QLabel(
            "IDM komut satırı tarayıcı çerezlerini ve blob/data URL'lerini devralamaz. "
            "Oturum isteyen indirmeler başarısız olabilir; blob/data indirmeleri PyVoyager'da kalır."
        )
        idm_note.setWordWrap(True)

        self.github_repository_label = QLabel(DEFAULT_GITHUB_REPOSITORY)
        self.github_repository_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self.update_command_label = QLabel("python -m pyvoyager.core.updater")
        self.update_command_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        version_label = QLabel(APP_VERSION)
        version_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.update_status = QLabel("GitHub Releases sürümünü denetler.")
        self.update_status.setWordWrap(True)
        self.check_update_button = QPushButton("Güncellemeleri denetle")
        self.check_update_button.clicked.connect(self.check_for_updates)
        self.open_release_button = QPushButton("GitHub sürüm sayfasını aç")
        self.open_release_button.setEnabled(False)
        self.open_release_button.clicked.connect(self.open_release_page)
        self.clear_history_button = QPushButton("Gezinme geçmişini temizle")
        self.clear_history_button.clicked.connect(self.clear_browsing_history)
        self.manage_extensions_button = QPushButton("Eklentileri yönet")
        self.manage_extensions_button.clicked.connect(self.open_extensions_manager)

        self.navigation = QListWidget()
        self.navigation.setObjectName("settingsNavigation")
        self.navigation.setFixedWidth(208)
        self.navigation.setSpacing(5)
        self.pages = QStackedWidget()

        page_specs = (
            ("Genel", "icons/settings.svg", "banners/settings_banner.png"),
            ("Görünüm", "icons/appearance.svg", "banners/appearance_banner.png"),
            ("Sekmeler ve gizlilik", None, "banners/offline_banner.png"),
            ("İndirmeler", None, "banners/downloads_banner.png"),
            ("Eklentiler", None, "banners/settings_banner.png"),
            ("Güncellemeler", "icons/updates.svg", "banners/updates_banner.png"),
        )
        for title, icon_name, banner_name in page_specs:
            icon = QIcon(os.path.join(APP_ASSETS_DIR, icon_name)) if icon_name else QIcon()
            item = QListWidgetItem(icon, title)
            item.setSizeHint(QSize(180, 48))
            self.navigation.addItem(item)
            page = QWidget()
            page_layout = QVBoxLayout(page)
            page_layout.setContentsMargins(18, 16, 18, 16)
            page_layout.setSpacing(16)
            art = QLabel()
            art.setObjectName("settingsBanner")
            pixmap = QPixmap(os.path.join(APP_ASSETS_DIR, banner_name))
            if not pixmap.isNull():
                art.setPixmap(pixmap.scaled(680, 148, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation))
            art.setFixedHeight(148)
            art.setAlignment(Qt.AlignmentFlag.AlignCenter)
            page_layout.addWidget(art)

            card = QFrame()
            card.setObjectName("settingsCard")
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(22, 18, 22, 18)
            card_layout.setSpacing(14)
            form = QFormLayout()
            form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            form.setFormAlignment(Qt.AlignmentFlag.AlignTop)
            form.setHorizontalSpacing(22)
            form.setVerticalSpacing(15)

            if title == "Genel":
                card_layout.addWidget(QLabel("Gezinme"))
                form.addRow("Ana sayfa", self.homepage_edit)
                form.addRow("Arama motoru", self.search_engine_combo)
                card_layout.addLayout(form)
            elif title == "Görünüm":
                card_layout.addWidget(QLabel("Uygulama ve web görünümü"))
                form.addRow("Renk teması", self.theme_combo)
                card_layout.addLayout(form)
                card_layout.addWidget(self.force_dark_pages_check)
                note = QLabel(
                    "Tema değişince tüm açık sayfalara açık/koyu renk tercihi iletilir."
                    " Zorla koyu tema, bunu desteklemeyen sayfaları da dönüştürür."
                )
                note.setObjectName("settingsNote")
                note.setWordWrap(True)
                card_layout.addWidget(note)
            elif title == "Sekmeler ve gizlilik":
                card_layout.addWidget(QLabel("Oturum"))
                card_layout.addWidget(self.restore_tabs_check)
                privacy_note = QLabel(
                    "Gizli pencereler geçici bir web profili kullanır; ziyaretler PyVoyager geçmişine ve "
                    "geri yüklenen sekmelere eklenmez."
                )
                privacy_note.setObjectName("settingsNote")
                privacy_note.setWordWrap(True)
                card_layout.addWidget(privacy_note)
                card_layout.addWidget(self.clear_history_button)
            elif title == "İndirmeler":
                card_layout.addWidget(QLabel("İndirme konumu ve yöneticisi"))
                form.addRow("İndirme klasörü", directory_layout)
                form.addRow("Her indirmede konum sor", self.ask_download_location_check)
                form.addRow("IDM'e devret", self.use_idm_check)
                form.addRow("IDM uygulama yolu", idm_path_layout)
                card_layout.addLayout(form)
                idm_note.setObjectName("settingsNote")
                card_layout.addWidget(idm_note)
            elif title == "Eklentiler":
                card_layout.addWidget(QLabel("Chrome Web Mağazası ve yerel eklentiler"))
                extensions_note = QLabel(
                    "Eklentileri kurabilir, etkinleştirip devre dışı bırakabilir veya kaldırabilirsin. "
                    "Qt WebEngine ile uyumluluk eklentiye göre değişebilir; gizli pencerelerde eklentiler kapalıdır."
                )
                extensions_note.setObjectName("settingsNote")
                extensions_note.setWordWrap(True)
                card_layout.addWidget(extensions_note)
                card_layout.addWidget(self.manage_extensions_button)
            else:
                card_layout.addWidget(QLabel("Sürüm ve güncelleme"))
                form.addRow("Kurulu sürüm", version_label)
                form.addRow("Güncelleme kaynağı", self.github_repository_label)
                form.addRow("Komut satırı", self.update_command_label)
                card_layout.addLayout(form)
                automatic_note = QLabel("PyVoyager açılışta ve uygulama açık kaldığı sürece saatte bir yeni sürümü denetler.")
                automatic_note.setObjectName("settingsNote")
                automatic_note.setWordWrap(True)
                card_layout.addWidget(automatic_note)
                card_layout.addWidget(self.update_status)
                update_buttons = QHBoxLayout()
                update_buttons.addWidget(self.check_update_button)
                update_buttons.addWidget(self.open_release_button)
                update_buttons.addStretch(1)
                card_layout.addLayout(update_buttons)

            page_layout.addWidget(card)
            page_layout.addStretch(1)
            self.pages.addWidget(page)

        self.navigation.currentRowChanged.connect(self.pages.setCurrentIndex)
        self.navigation.setCurrentRow(0)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(17)
        heading = QHBoxLayout()
        brand_icon = QLabel()
        brand_pixmap = QPixmap(os.path.join(APP_ASSETS_DIR, "brand", "PyVoyager-Logo.png"))
        if not brand_pixmap.isNull():
            brand_icon.setPixmap(brand_pixmap.scaled(48, 48, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        heading.addWidget(brand_icon)
        title_stack = QVBoxLayout()
        title = QLabel("PyVoyager ayarları")
        title.setObjectName("settingsTitle")
        subtitle = QLabel("Tarayıcı deneyimini kendine göre düzenle")
        subtitle.setObjectName("settingsNote")
        title_stack.addWidget(title)
        title_stack.addWidget(subtitle)
        heading.addLayout(title_stack)
        heading.addStretch(1)
        root.addLayout(heading)
        body = QHBoxLayout()
        body.setSpacing(18)
        body.addWidget(self.navigation)
        body.addWidget(self.pages, 1)
        root.addLayout(body, 1)
        buttons.setObjectName("settingsButtons")
        root.addWidget(buttons)
        self.setStyleSheet(
            "QDialog { background: %(window)s; color: %(text)s; }"
            " QLabel { color: %(text)s; }"
            " QLabel#settingsTitle { font-size: 22px; font-weight: 700; }"
            " QLabel#settingsNote { color: %(muted)s; }"
            " QFrame#settingsCard { background: %(surface)s; border: 1px solid %(border)s; border-radius: 14px; }"
            " QFrame#settingsCard QLabel { font-size: 14px; font-weight: 600; }"
            " QFrame#settingsCard QLabel#settingsNote { font-size: 12px; font-weight: 400; color: %(muted)s; }"
            " QLabel#settingsBanner { border-radius: 12px; }"
            " QListWidget#settingsNavigation { background: %(surface)s; color: %(text)s; border: 1px solid %(border)s; border-radius: 12px; padding: 8px; outline: 0; }"
            " QListWidget#settingsNavigation::item { padding: 10px; border-radius: 8px; }"
            " QListWidget#settingsNavigation::item:selected { background: %(accent)s; color: %(selected_text)s; }"
            " QLineEdit, QComboBox { background: %(window)s; color: %(text)s; border: 1px solid %(border)s; border-radius: 7px; padding: 8px; min-height: 20px; }"
            " QComboBox QAbstractItemView { background: %(surface)s; color: %(text)s; selection-background-color: %(accent)s; }"
            " QCheckBox { color: %(text)s; spacing: 8px; }"
            " QPushButton, QDialogButtonBox QPushButton { background: %(raised)s; color: %(text)s; border: 1px solid %(border)s; border-radius: 7px; padding: 8px 14px; }"
            " QPushButton:hover { border-color: %(accent)s; }"
            " QDialogButtonBox QPushButton[text='Save'] { background: %(accent)s; color: %(selected_text)s; }"
            % colors
        )

    def clear_browsing_history(self):
        answer = QMessageBox.question(
            self,
            "Geçmişi temizle",
            "Kaydedilmiş gezinme geçmişi silinsin mi?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            QSettings("PyVoyager", "PyVoyager").remove("history")
            self.clear_history_button.setText("Gezinme geçmişi temizlendi")

    def open_extensions_manager(self):
        owner = self.parentWidget()
        if owner and hasattr(owner, "open_extensions"):
            owner.open_extensions()

    def choose_download_directory(self):
        directory = QFileDialog.getExistingDirectory(
            self, "İndirme klasörünü seç", self.download_directory_edit.text()
        )
        if directory:
            self.download_directory_edit.setText(directory)

    def choose_idm_executable(self):
        executable, _ = QFileDialog.getOpenFileName(
            self,
            "Internet Download Manager uygulamasını seç",
            self.idm_executable_edit.text(),
            "IDMan.exe (IDMan.exe)",
        )
        if executable:
            self.idm_executable_edit.setText(executable)

    def check_for_updates(self):
        self.check_update_button.setEnabled(False)
        self.open_release_button.setEnabled(False)
        self.update_status.setText("GitHub Releases denetleniyor...")
        request = QNetworkRequest(QUrl(
            f"https://api.github.com/repos/{DEFAULT_GITHUB_REPOSITORY}/releases/latest"
        ))
        request.setRawHeader(b"Accept", b"application/vnd.github+json")
        request.setRawHeader(b"User-Agent", f"PyVoyager/{APP_VERSION}".encode("ascii"))
        reply = self.network_manager.get(request)
        reply.finished.connect(lambda: self.finish_update_check(reply))

    def finish_update_check(self, reply):
        status_code = reply.attribute(
            QNetworkRequest.Attribute.HttpStatusCodeAttribute
        )
        if reply.error() != QNetworkReply.NetworkError.NoError:
            if status_code == 404:
                message = "Bu depoda henüz yayınlanmış bir GitHub Release yok."
            else:
                message = f"Güncelleme denetlenemedi: {reply.errorString()}"
            self.update_status.setText(message)
            self.check_update_button.setEnabled(True)
            reply.deleteLater()
            return

        try:
            release = json.loads(bytes(reply.readAll()))
            latest_version = release["tag_name"].strip()
            self._release_url = release["html_url"].strip()
        except (KeyError, TypeError, ValueError):
            self.update_status.setText("GitHub yanıtında yayın bilgisi eksik veya geçersiz.")
            self.check_update_button.setEnabled(True)
            reply.deleteLater()
            return

        version_check = is_newer_version(latest_version, APP_VERSION)
        if latest_version.removeprefix("v") == APP_VERSION.removeprefix("v"):
            self.update_status.setText(f"Güncelsin. Son sürüm: {latest_version}")
        elif version_check is True:
            self.update_status.setText(
                f"Yeni sürüm bulundu: {latest_version} (kurulu: {APP_VERSION})"
            )
            self.open_release_button.setEnabled(bool(self._release_url))
        elif version_check is False:
            self.update_status.setText(
                f"Son GitHub yayını: {latest_version} | Uygulama sürümü: {APP_VERSION}"
            )
        else:
            self.update_status.setText(
                f"Son GitHub yayını: {latest_version} | Sürüm biçimi karşılaştırılamadı."
            )
            self.open_release_button.setEnabled(bool(self._release_url))
        self.check_update_button.setEnabled(True)
        reply.deleteLater()

    def open_release_page(self):
        if self._release_url:
            QDesktopServices.openUrl(QUrl(self._release_url))
