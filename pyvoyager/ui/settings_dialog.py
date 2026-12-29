import json
import os

from PyQt6.QtCore import QRectF, QSize, Qt, QSettings, QUrl, pyqtSignal
from PyQt6.QtGui import QColor, QDesktopServices, QFont, QIcon, QLinearGradient, QPainter, QPen, QPixmap
from PyQt6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PyQt6.QtWidgets import (
    QCheckBox,
    QButtonGroup,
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
    QRadioButton,
    QTabWidget,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..core.default_browser import is_default_browser, open_default_apps_settings
from ..core.engine import ENGINE_QT, ENGINE_WEBVIEW2, resolve_engine_status
from ..core.runtime import APP_ASSETS_DIR, APP_VERSION, THEME_COLORS, default_idm_executable, spectre_available
from ..core.spectre import SPECTRE_PHASES, resolve_spectre_phase, spectre_theme_colors
from ..login import circular_avatar_icon, google_logo_icon
from ..core.updater import DEFAULT_GITHUB_REPOSITORY, is_newer_version
from .icons import icon as voyager_icon, spectre_phase_icon, theme_swatch_icon
from .downloads import DownloadSpinner


class ThemeComboBox(QComboBox):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._accepted_index = 0
        self.activated.connect(self._handle_activation)

    def remember_selection(self):
        self._accepted_index = self.currentIndex()

    def _handle_activation(self, index):
        if self.itemData(index) == "spectre" and not spectre_available():
            self.setCurrentIndex(self._accepted_index)
            QMessageBox.information(
                self, "Spectre Corruption henüz açılamıyor",
                "Bu tema mevsimlik bir koyu temadır. Her yıl 25 Aralık'ta açılır "
                "ve 25 Şubat'ta kapanır. Şu anda seçim dönemi dışında olduğu için "
                "kullanılamıyor. Mevcut teman korunacak."
            )
            return
        self._accepted_index = index


class SettingsBanner(QWidget):
    """Ayar bölümleri için ölçeklenebilir başlık görseli."""

    def __init__(self, title, description, theme, banner_name, parent=None):
        super().__init__(parent)
        self.title = title
        self.description = description
        self.theme = theme
        self.banner_name = banner_name
        self.spectre_phase = None
        self.spectre_svg = None
        if theme == "spectre":
            s = QSettings("PyVoyager", "PyVoyager")
            self.spectre_phase = resolve_spectre_phase(
                str(s.value("appearance/spectre_phase", "auto")),
                str(s.value("appearance/spectre_started", "")),
            )
            svg_path = os.path.join(APP_ASSETS_DIR, "banners", f"spectre_week{self.spectre_phase}_banner.svg")
            if os.path.isfile(svg_path):
                from PyQt6.QtSvg import QSvgRenderer
                self.spectre_svg = QSvgRenderer(svg_path, self)
        self.art = QPixmap(os.path.join(APP_ASSETS_DIR, "banners", banner_name + "_banner.png"))
        self.setFixedHeight(132)
        self.setAccessibleName(title)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        bounds = QRectF(self.rect()).adjusted(0, 0, -1, -1)
        from PyQt6.QtGui import QPainterPath
        path = QPainterPath()
        radius = 4 if self.spectre_phase == 4 else (8 if self.spectre_phase in (2, 3) else 16)
        path.addRoundedRect(bounds, radius, radius)
        painter.setClipPath(path)

        if self.spectre_svg is not None and self.spectre_svg.isValid():
            self.spectre_svg.render(painter, bounds)
            colors = spectre_theme_colors(self.spectre_phase)
            eyebrow = f"PYVOYAGER  /  {SPECTRE_PHASES[self.spectre_phase]['badge']}"
            eyebrow_color = QColor(colors["accent"])
        else:
            gradient = QLinearGradient(bounds.topLeft(), bounds.bottomRight())
            if self.theme == "forsaken":
                colors = THEME_COLORS[self.theme]
                gradient.setColorAt(0, QColor(colors["window"]))
                gradient.setColorAt(1, QColor(colors["raised"]))
            else:
                gradient.setColorAt(0, QColor("#19344A"))
                gradient.setColorAt(1, QColor("#176B66"))
            painter.fillRect(bounds, gradient)
            if self.theme == "forsaken":
                self._paint_forsaken_mark(painter, bounds)
            elif not self.art.isNull():
                source_width = min(190, self.art.width())
                source = QRectF(self.art.width() - source_width, 0, source_width, self.art.height())
                scale = min(bounds.height() / self.art.height(), bounds.width() * 0.32 / source_width)
                target_width = source_width * scale
                target_height = self.art.height() * scale
                target = QRectF(bounds.right() - target_width, bounds.center().y() - target_height / 2,
                                target_width, target_height)
                painter.drawPixmap(target, self.art, source)
            eyebrow = "PYVOYAGER  /  AYARLAR"
            eyebrow_color = QColor("#F09A84" if self.theme == "forsaken" else "#9AE6D2")

        painter.setPen(eyebrow_color)
        painter.setFont(QFont("Segoe UI", 9, QFont.Weight.DemiBold))
        painter.drawText(22, 28, eyebrow)
        painter.setPen(QColor("#FFFFFF"))
        painter.setFont(QFont("Segoe UI", 20, QFont.Weight.Bold))
        painter.drawText(22, 62, self.title)
        painter.setPen(QColor("#D2E9EB"))
        painter.setFont(QFont("Segoe UI", 10))
        painter.drawText(22, 91, self.description)
        painter.end()


    def _paint_forsaken_mark(self, painter, bounds):
        from math import cos, sin, pi
        from random import Random
        from PyQt6.QtCore import QPointF
        from PyQt6.QtGui import QPainterPath, QPolygonF, QRadialGradient

        painter.save()
        painter.translate(bounds.right() - 82, bounds.center().y())
        rng = Random(28)
        glow = QRadialGradient(0, 0, 78)
        glow.setColorAt(0, QColor("#88383B"))
        glow.setColorAt(0.55, QColor("#53262D"))
        glow.setColorAt(1, QColor(38, 24, 28, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(glow)
        painter.drawEllipse(QPointF(0, 0), 78, 60)

        # Broken, uneven strokes around the emblem resemble worn ink.
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for i in range(22):
            angle = rng.uniform(0, 2 * pi)
            radius = rng.uniform(32, 70)
            x, y = cos(angle) * radius, sin(angle) * radius * 0.72
            painter.setPen(QPen(QColor(168, 78, 72, rng.randint(40, 110)), 1))
            painter.drawLine(QPointF(x, y), QPointF(x + rng.uniform(3, 11), y - 4))

        painter.setPen(QPen(QColor("#EF8974"), 1.8))
        painter.setBrush(QColor("#541F28"))
        name = self.banner_name
        if name == "offline":
            outline = QPainterPath()
            outline.moveTo(-54, 2)
            for x, y in [(-36,-10),(-24,-12),(-15,-20),(-3,-17),(8,-21),
                         (21,-15),(33,-12),(53,-2),(37,8),(24,11),(13,19),
                         (0,16),(-12,20),(-26,13),(-39,11)]:
                outline.lineTo(x, y)
            outline.closeSubpath()
            painter.drawPath(outline)
            painter.setBrush(QColor("#D86D59"))
            painter.drawEllipse(QPointF(0, 0), 13, 13)
            painter.setBrush(QColor("#211218"))
            painter.drawPolygon(QPolygonF([QPointF(0,-12), QPointF(5,0),
                                            QPointF(0,12), QPointF(-5,0)]))
        elif name == "downloads":
            painter.drawPolygon(QPolygonF([QPointF(x,y) for x,y in
                [(-9,-26),(9,-26),(6,-2),(20,-2),(0,20),(-20,-2),(-6,-2)]]))
            painter.drawLine(QPointF(-29,25), QPointF(29,25))
        elif name == "extensions":
            painter.drawPolygon(QPolygonF([QPointF(x,y) for x,y in
                [(-26,-20),(-5,-20),(-5,-29),(8,-29),(8,-20),(27,-20),
                 (27,0),(18,0),(18,12),(27,12),(27,25),(-26,25),
                 (-26,7),(-16,7),(-16,-5),(-26,-5)]]))
        elif name in ("updates", "settings"):
            painter.setBrush(Qt.BrushStyle.NoBrush)
            for start in (20, 140, 260):
                painter.drawArc(QRectF(-25,-25,50,50), start * 16, 85 * 16)
            painter.setBrush(QColor("#D86D59"))
            painter.drawEllipse(QPointF(0,0), 6, 6)
        elif name == "appearance":
            painter.drawPolygon(QPolygonF([QPointF(x,y) for x,y in
                [(0,-30),(7,-13),(25,-18),(15,-3),(30,8),(10,11),
                 (0,29),(-8,12),(-28,16),(-15,0),(-25,-17),(-7,-12)]]))
            painter.setBrush(QColor("#E88A76"))
            painter.drawEllipse(QPointF(0,0), 8, 8)
        else:
            painter.drawPolygon(QPolygonF([QPointF(x,y) for x,y in
                [(0,-30),(24,-10),(18,18),(0,30),(-18,18),(-24,-10)]]))
            painter.setPen(QPen(QColor("#F5A28A"), 2))
            painter.drawLine(QPointF(0,-20), QPointF(0,18))
        painter.setPen(QPen(QColor("#9D4748"), 1))
        for x in (-29, -16, 18, 31):
            painter.drawLine(QPointF(x, -15), QPointF(x - 4, -25))
            painter.drawLine(QPointF(x, 14), QPointF(x + 3, 24))
        painter.restore()


class SettingsDialog(QDialog):
    settings_changed = pyqtSignal()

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
        block_trackers=True,
        engine_backend=ENGINE_QT,
        auth_manager=None,
        on_google_sign_in=None,
        on_google_sign_out=None,
        parent=None,
    ):
        super().__init__(parent)
        self._auth_manager = auth_manager
        self._on_google_sign_in = on_google_sign_in
        self._on_google_sign_out = on_google_sign_out
        self.setWindowTitle("Ayarlar")
        self.resize(940, 720)
        self.setMinimumSize(860, 650)
        self._release_url = ""
        self.network_manager = QNetworkAccessManager(self)
        if theme == "spectre":
            _s = QSettings("PyVoyager", "PyVoyager")
            _phase = resolve_spectre_phase(
                str(_s.value("appearance/spectre_phase", "auto")),
                str(_s.value("appearance/spectre_started", "")),
            )
            colors = spectre_theme_colors(_phase)
        else:
            colors = THEME_COLORS.get(theme, THEME_COLORS["dark"])
        self._apply_dialog_stylesheet(colors)

        self.homepage_edit = QLineEdit(homepage)
        self.search_engine_combo = QComboBox()
        for name, template in self.SEARCH_ENGINES:
            self.search_engine_combo.addItem(name, template)
        engine_index = self.search_engine_combo.findData(search_engine)
        self.search_engine_combo.setCurrentIndex(max(engine_index, 0))

        self.engine_combo = QComboBox()
        self.engine_combo.addItem("Qt WebEngine (Varsayılan)", ENGINE_QT)
        self.engine_combo.addItem("Edge WebView2 (Önizleme)", ENGINE_WEBVIEW2)
        backend_index = self.engine_combo.findData(engine_backend)
        self.engine_combo.setCurrentIndex(max(backend_index, 0))
        engine_status = resolve_engine_status(engine_backend)
        wv2_text = (
            f"Edge WebView2 Runtime {engine_status.webview2.version}"
            if engine_status.webview2.installed
            else "Edge WebView2 Runtime bulunamadı"
        )
        loader_text = "hazır" if engine_status.webview2.ready_for_embedding else "WebView2Loader.dll bekleniyor"
        self.engine_status_label = QLabel(
            f"Etkin motor: {engine_status.active} (Chromium {engine_status.qt_chromium_version or '?'}) · "
            f"{wv2_text} ({loader_text})"
        )
        self.engine_status_label.setObjectName("settingsNote")
        self.engine_status_label.setWordWrap(True)

        self.default_browser_label = QLabel()
        self.default_browser_label.setObjectName("settingsNote")
        self.default_browser_label.setWordWrap(True)
        self.make_default_button = QPushButton("Varsayılan tarayıcı yap")
        self.make_default_button.clicked.connect(self.make_default_browser)
        self.refresh_default_browser_status()

        self.theme_combo = ThemeComboBox()
        self.theme_combo.addItem(theme_swatch_icon("dark"), "Koyu", "dark")
        self.theme_combo.addItem(theme_swatch_icon("light"), "Açık", "light")
        self.theme_combo.addItem(theme_swatch_icon("forsaken"), "Forsaken", "forsaken")
        self.theme_combo.addItem(theme_swatch_icon("spectre"), "Spectre Corruption (Forsaken)", "spectre")
        self.theme_combo.setToolTip("Spectre Corruption — Roblox Forsaken teması")
        theme_index = self.theme_combo.findData(theme)
        self.theme_combo.setCurrentIndex(max(theme_index, 0))
        self.theme_combo.remember_selection()

        self.spectre_phase_combo = QComboBox()
        self.spectre_phase_combo.addItem(theme_swatch_icon("spectre"), "Otomatik (Haftalık ilerleme: Week 1 → 4)", "auto")
        for phase_num in (1, 2, 3, 4):
            self.spectre_phase_combo.addItem(
                spectre_phase_icon(phase_num),
                SPECTRE_PHASES[phase_num]["label"],
                str(phase_num),
            )
        saved_phase = str(QSettings("PyVoyager", "PyVoyager").value("appearance/spectre_phase", "auto"))
        phase_idx = self.spectre_phase_combo.findData(saved_phase)
        self.spectre_phase_combo.setCurrentIndex(max(0, phase_idx))
        self.spectre_effects_check = QCheckBox("Spectre ses ve glitch efektlerini etkinleştir")
        self.spectre_effects_check.setChecked(
            QSettings("PyVoyager", "PyVoyager").value("appearance/spectre_effects", True, type=bool)
        )
        self.loading_art_combo = QComboBox()
        self.loading_art_combo.addItem("Spawn", "spawn")
        self.loading_art_combo.addItem("Leafy", "leafy")
        loading_art = QSettings("PyVoyager", "PyVoyager").value("appearance/loading_art", "spawn")
        self.loading_art_combo.setCurrentIndex(max(0, self.loading_art_combo.findData(loading_art)))
        self.loading_speed_combo = QComboBox()
        for label, value in (("Yavaş", "slow"), ("Normal", "normal"), ("Hızlı", "fast")):
            self.loading_speed_combo.addItem(label, value)
        loading_speed = QSettings("PyVoyager", "PyVoyager").value("appearance/loading_speed", "normal")
        self.loading_speed_combo.setCurrentIndex(max(0, self.loading_speed_combo.findData(loading_speed)))
        self.force_dark_pages_check = QCheckBox("Web sayfalarını koyu tema ile zorla göster")
        self.force_dark_pages_check.setChecked(force_dark_pages)
        self.force_dark_pages_check.setToolTip(
            "Qt WebEngine'in koyu tema dönüştürmesini kullanır; bazı sayfaların görünümünü değiştirebilir."
        )
        self.restore_tabs_check = QCheckBox("Son oturumdaki sekmeleri açılışta geri yükle")
        self.restore_tabs_check.setChecked(restore_tabs)
        self.block_trackers_check = QCheckBox("Üçüncü taraf reklam ve izleyicileri engelle")
        self.block_trackers_check.setChecked(block_trackers)
        self.block_trackers_check.setToolTip(
            "Bilinen üçüncü taraf reklam ve takip isteklerini (ör. doubleclick.net) ağa çıkmadan engeller. "
            "CORS güvenliğini gevşetmez."
        )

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
        self.auto_install_updates_check = QCheckBox("Yeni sürümleri arka planda otomatik indir ve kur")
        self.auto_install_updates_check.setChecked(
            QSettings("PyVoyager", "PyVoyager").value("updates/auto_install", True, type=bool)
        )
        self.check_update_button.clicked.connect(self.check_for_updates)
        self.open_release_button = QPushButton("GitHub sürüm sayfasını aç")
        self.open_release_button.setEnabled(False)
        self.open_release_button.clicked.connect(self.open_release_page)
        self.clear_history_button = QPushButton("Tüm tarama verilerini ve oturumları temizle")
        self.clear_history_button.clicked.connect(self.clear_browsing_history)
        self.manage_extensions_button = QPushButton("Eklentileri yönet")
        self.manage_extensions_button.clicked.connect(self.open_extensions_manager)

        self.navigation = QListWidget()
        self.navigation.setObjectName("settingsNavigation")
        self.navigation.setIconSize(QSize(26, 26))
        self.navigation.setFixedWidth(208)
        self.navigation.setSpacing(5)
        self.pages = QStackedWidget()

        page_specs = (
            ("Genel", "section_general", "general"),
            ("Görünüm", "section_appearance", "appearance"),
            ("Sekmeler ve gizlilik", "section_tabs", "offline"),
            ("İndirmeler", "section_downloads", "downloads"),
            ("Eklentiler", "section_extensions", "extensions"),
            ("Güncellemeler", "section_updates", "updates"),
            ("Yükleme önizlemesi", "section_loading", "settings"),
        )
        descriptions = {
            "Genel": "Başlangıç sayfasını ve arama tercihlerini düzenle.",
            "Görünüm": "Renkleri ve sayfa görünümünü kişiselleştir.",
            "Sekmeler ve gizlilik": "Oturum ve gezinme tercihlerini yönet.",
            "İndirmeler": "İndirme konumunu ve uygulama tercihlerini düzenle.",
            "Eklentiler": "Yerel eklentilerini görüntüle ve yönet.",
            "Güncellemeler": "Sürüm bilgilerini ve güncellemeleri görüntüle.",
            "Yükleme önizlemesi": "Leafy ve Spawn animasyonlarını üç hızda karşılaştır.",
        }
        self._banners = []
        for title, icon_name, banner_name in page_specs:
            item = QListWidgetItem(voyager_icon(icon_name, theme, accent=True), title)
            item.setSizeHint(QSize(180, 48))
            self.navigation.addItem(item)
            page = QWidget()
            page_layout = QVBoxLayout(page)
            page_layout.setContentsMargins(18, 16, 18, 16)
            page_layout.setSpacing(16)
            art = SettingsBanner(title, descriptions[title], theme, banner_name)
            self._banners.append(art)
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
                account_row = QHBoxLayout()
                account_row.setSpacing(12)
                self.account_avatar_label = QLabel()
                self.account_avatar_label.setFixedSize(36, 36)
                self.account_avatar_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
                self.account_info_label = QLabel()
                self.account_info_label.setWordWrap(True)
                self.account_action_button = QPushButton()
                self.account_action_button.clicked.connect(self._handle_account_action)
                account_row.addWidget(self.account_avatar_label)
                account_row.addWidget(self.account_info_label, 1)
                account_row.addWidget(self.account_action_button)
                card_layout.addWidget(QLabel("Google Hesabı"))
                card_layout.addLayout(account_row)
                self.refresh_account_card()

                card_layout.addWidget(QLabel("Gezinme"))
                form.addRow("Ana sayfa", self.homepage_edit)
                form.addRow("Arama motoru", self.search_engine_combo)
                form.addRow("Tarayıcı motoru", self.engine_combo)
                card_layout.addLayout(form)
                card_layout.addWidget(self.engine_status_label)
                default_row = QHBoxLayout()
                default_row.addWidget(self.default_browser_label, 1)
                default_row.addWidget(self.make_default_button)
                card_layout.addLayout(default_row)
            elif title == "Görünüm":
                card_layout.addWidget(QLabel("Uygulama ve web görünümü"))
                form.addRow("Renk teması", self.theme_combo)
                form.addRow("Spectre aşaması", self.spectre_phase_combo)
                card_layout.addLayout(form)
                card_layout.addWidget(self.spectre_effects_check)
                loading_area = QFrame()
                loading_area.setObjectName("loadingArtArea")
                loading_layout = QVBoxLayout(loading_area)
                loading_layout.setContentsMargins(14, 12, 14, 12)
                loading_layout.addWidget(QLabel("Yükleme görselleri"))
                loading_form = QFormLayout()
                loading_form.addRow("Animasyon hızı", self.loading_speed_combo)
                loading_layout.addLayout(loading_form)
                card_layout.addWidget(loading_area)
                loading_note = QLabel("Görseli Yükleme önizlemesi bölümünden seçebilirsin. "
                                      "Seçim sekme yüklemelerine ve indirme göstergelerine uygulanır. "
                                      "Animasyon hızı hareketin temposunu belirler. İndirmelerde tempo "
                                      "internet hızına da uyum sağlar, duraklamada ünlem görünür.")
                loading_note.setObjectName("settingsNote")
                loading_note.setWordWrap(True)
                card_layout.addWidget(loading_note)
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
                card_layout.addWidget(self.block_trackers_check)
                privacy_note = QLabel(
                    "Gizli pencereler geçici bir web profili kullanır; ziyaretler PyVoyager geçmişine ve "
                    "geri yüklenen sekmelere eklenmez. İzleyici engelleme açıkken bilinen üçüncü taraf "
                    "reklam/takip istekleri gönderilmeden durdurulur."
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
                card_layout.addWidget(QLabel("Yerel eklentiler"))
                extensions_note = QLabel(
                    "Eklentileri kurabilir, etkinleştirip devre dışı bırakabilir veya kaldırabilirsin. "
                    "Qt WebEngine ile uyumluluk eklentiye göre değişebilir; gizli pencerelerde eklentiler kapalıdır."
                )
                extensions_note.setObjectName("settingsNote")
                extensions_note.setWordWrap(True)
                card_layout.addWidget(extensions_note)
                card_layout.addWidget(self.manage_extensions_button)
            elif title == "Yükleme önizlemesi":
                card_layout.addWidget(QLabel("Hız karşılaştırması"))
                note = QLabel("Hızları karşılaştır ve kullanmak istediğin görseli seç. Seçim sekmelere ve indirmelere uygulanır.")
                note.setWordWrap(True)
                note.setObjectName("settingsNote")
                card_layout.addWidget(note)
                self.preview_spinners = []
                self.preview_choices = QButtonGroup(self)
                self.preview_choices.setExclusive(True)
                for art in ("spawn", "leafy"):
                    choice = QRadioButton(art.title())
                    self.preview_choices.addButton(choice)
                    choice.setChecked(self.loading_art_combo.currentData() == art)
                    choice.toggled.connect(lambda checked, value=art:
                        self.loading_art_combo.setCurrentIndex(self.loading_art_combo.findData(value)) if checked else None)
                    card_layout.addWidget(choice)
                    row = QHBoxLayout()
                    for speed_name, speed in (("Yavaş", 65536), ("Normal", 1048576), ("Hızlı", 16777216)):
                        preview = QFrame()
                        preview.setObjectName("previewTile")
                        stack = QVBoxLayout(preview)
                        spinner = DownloadSpinner(preview)
                        spinner.set_art(art)
                        spinner.set_speed(speed)
                        self.preview_spinners.append(spinner)
                        stack.addWidget(spinner, 0, Qt.AlignmentFlag.AlignHCenter)
                        caption = QLabel(speed_name)
                        caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
                        stack.addWidget(caption)
                        row.addWidget(preview, 1)
                    card_layout.addLayout(row)
            else:
                card_layout.addWidget(QLabel("Sürüm ve güncelleme"))
                form.addRow("Kurulu sürüm", version_label)
                form.addRow("Güncelleme kaynağı", self.github_repository_label)
                form.addRow("Komut satırı", self.update_command_label)
                card_layout.addLayout(form)
                automatic_note = QLabel("PyVoyager açılışta ve uygulama açık kaldığı sürece saatte bir yeni sürümü denetler; SHA-256 doğrulaması geçen kurulumları otomatik indirebilir.")
                automatic_note.setObjectName("settingsNote")
                automatic_note.setWordWrap(True)
                card_layout.addWidget(self.auto_install_updates_check)
                card_layout.addWidget(automatic_note)
                card_layout.addWidget(self.update_status)
                update_buttons = QHBoxLayout()
                update_buttons.addWidget(self.check_update_button)
                update_buttons.addWidget(self.open_release_button)
                self.open_crash_log_button = QPushButton("Hata günlüğünü aç (crash.log)")
                self.open_crash_log_button.clicked.connect(self.open_crash_log)
                update_buttons.addWidget(self.open_crash_log_button)
                update_buttons.addStretch(1)
                card_layout.addLayout(update_buttons)

            page_layout.addWidget(card)
            page_layout.addStretch(1)
            self.pages.addWidget(page)

        self._section_icon_names = [icon_name for _, icon_name, _ in page_specs]
        self.theme_combo.currentIndexChanged.connect(self.preview_navigation_theme)
        self.spectre_phase_combo.currentIndexChanged.connect(
            lambda _idx: self.preview_navigation_theme(self.theme_combo.currentIndex())
        )
        for combo in (
            self.theme_combo,
            self.spectre_phase_combo,
            self.loading_art_combo,
            self.loading_speed_combo,
            self.search_engine_combo,
            self.engine_combo,
        ):
            combo.currentIndexChanged.connect(lambda *_: self.settings_changed.emit())
        for check in (
            self.spectre_effects_check,
            self.force_dark_pages_check,
            self.restore_tabs_check,
            self.block_trackers_check,
            self.ask_download_location_check,
            self.use_idm_check,
            self.auto_install_updates_check,
        ):
            check.toggled.connect(lambda *_: self.settings_changed.emit())
        for edit in (
            self.homepage_edit,
            self.download_directory_edit,
            self.idm_executable_edit,
        ):
            edit.editingFinished.connect(lambda *_: self.settings_changed.emit())

        self.navigation.currentRowChanged.connect(self.pages.setCurrentIndex)
        self.navigation.setCurrentRow(0)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        self.button_box = buttons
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
            " QFrame#previewTile { background: %(raised)s; border: 1px solid %(border)s; border-radius: 10px; }"
            " QFrame#loadingArtArea { background: %(raised)s; border: 1px solid %(border)s; border-radius: 10px; }"
            " QFrame#settingsCard QLabel { font-size: 14px; font-weight: 600; }"
            " QFrame#settingsCard QLabel#settingsNote { font-size: 12px; font-weight: 400; color: %(muted)s; }"
            " QLabel#settingsBanner { border-radius: 12px; }"
            " QListWidget#settingsNavigation { background: %(surface)s; color: %(text)s; border: 1px solid %(border)s; border-radius: 12px; padding: 8px; outline: 0; }"
            " QListWidget#settingsNavigation::item { padding: 8px; border-radius: 8px; }"
            " QListWidget#settingsNavigation::item:selected { background: %(accent)s; color: %(selected_text)s; }"
            " QLineEdit, QComboBox { background: %(window)s; color: %(text)s; border: 1px solid %(border)s; border-radius: 7px; padding: 8px; min-height: 20px; }"
            " QComboBox QAbstractItemView { background: %(surface)s; color: %(text)s; selection-background-color: %(accent)s; }"
            " QCheckBox { color: %(text)s; spacing: 8px; }"
            " QPushButton, QDialogButtonBox QPushButton { background: %(raised)s; color: %(text)s; border: 1px solid %(border)s; border-radius: 7px; padding: 8px 14px; }"
            " QPushButton:hover { border-color: %(accent)s; }"
            " QDialogButtonBox QPushButton[text='Save'] { background: %(accent)s; color: %(selected_text)s; }"
            % colors
        )

    def refresh_account_card(self):
        account = self._auth_manager.account if self._auth_manager is not None else None
        if account is not None:
            avatar = circular_avatar_icon(self._auth_manager.avatar_cache_path(), 34)
            if avatar is not None:
                self.account_avatar_label.setPixmap(avatar.pixmap(34, 34))
            else:
                self.account_avatar_label.setPixmap(google_logo_icon(24).pixmap(24, 24))
            self.account_info_label.setText(f"{account.display_name}\n{account.email}")
            self.account_action_button.setText("Çıkış yap")
            self.account_action_button.setIcon(QIcon())
            self.account_action_button.setEnabled(callable(self._on_google_sign_out))
        else:
            self.account_avatar_label.setPixmap(google_logo_icon(24).pixmap(24, 24))
            self.account_info_label.setText("Google hesabı bağlı değil\nProfilinizi ve avatarınızı göstermek için giriş yapın.")
            self.account_action_button.setText("Google ile giriş yap")
            self.account_action_button.setIcon(google_logo_icon(16))
            self.account_action_button.setEnabled(callable(self._on_google_sign_in))

    def _handle_account_action(self):
        account = self._auth_manager.account if self._auth_manager is not None else None
        if account is not None and callable(self._on_google_sign_out):
            self._on_google_sign_out()
            self.refresh_account_card()
        elif account is None and callable(self._on_google_sign_in):
            self._on_google_sign_in()
            self.accept()

    def refresh_default_browser_status(self):
        if is_default_browser():
            self.default_browser_label.setText("PyVoyager şu anda varsayılan tarayıcınız.")
            self.make_default_button.setEnabled(False)
            self.make_default_button.setText("Varsayılan tarayıcı")
        else:
            self.default_browser_label.setText(
                "PyVoyager varsayılan tarayıcı değil. Windows Ayarları → Varsayılan uygulamalar üzerinden seçebilirsiniz."
            )
            self.make_default_button.setEnabled(True)
            self.make_default_button.setText("Varsayılan tarayıcı yap")

    def make_default_browser(self):
        opened = open_default_apps_settings()
        self.refresh_default_browser_status()
        if not opened:
            QMessageBox.information(
                self,
                "Varsayılan tarayıcı",
                "Windows Varsayılan Uygulamalar penceresi açılamadı. "
                "Ayarlar → Uygulamalar → Varsayılan uygulamalar yolundan PyVoyager'ı seçebilirsiniz.",
            )

    def set_embedded_mode(self, embedded: bool = True):
        """Hide Save/Cancel buttons when embedded in voyager://settings (changes apply live)."""
        if hasattr(self, "button_box"):
            self.button_box.setVisible(not embedded)

    def open_crash_log(self):
        local_app = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        log_path = os.path.join(local_app, "PyVoyager", "crash.log")
        if os.path.isfile(log_path):
            QDesktopServices.openUrl(QUrl.fromLocalFile(log_path))
        else:
            QMessageBox.information(
                self,
                "Hata günlüğü",
                "Henüz kaydedilmiş bir çökme/hata günlüğü bulunmuyor.",
            )

    def clear_browsing_history(self):
        owner = self.parentWidget()
        if owner is not None and hasattr(owner, "clear_browsing_data"):
            if owner.clear_browsing_data():
                self.clear_history_button.setText("Tüm veriler ve oturumlar temizlendi")
                if hasattr(self, "refresh_account_card"):
                    self.refresh_account_card()
            return
        answer = QMessageBox.question(
            self,
            "Tüm tarama verilerini temizle",
            "Tüm gezinme geçmişi, site ziyaretleri, kayıtlı sekmeler ve Google hesap oturumu silinsin mi?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            s = QSettings("PyVoyager", "PyVoyager")
            for key in ("history", "site_visits", "session/tabs", "session/records", "session/selected", "zoom"):
                s.remove(key)
            s.sync()
            if self._auth_manager is not None:
                self._auth_manager.sign_out()
                if hasattr(self, "refresh_account_card"):
                    self.refresh_account_card()
            self.clear_history_button.setText("Tüm veriler ve oturumlar temizlendi")

    def _apply_dialog_stylesheet(self, colors: dict):
        self.setStyleSheet(
            "QDialog { background: %(window)s; color: %(text)s; }"
            " QLabel, QCheckBox { color: %(text)s; }"
            " QFrame#settingsCard { background: %(surface)s; border: 1px solid %(border)s; border-radius: 14px; }"
            " QLineEdit, QComboBox { background: %(surface)s; color: %(text)s;"
            " border: 1px solid %(border)s; padding: 4px;"
            " selection-background-color: %(accent)s; selection-color: %(selected_text)s; }"
            " QComboBox QAbstractItemView { background: %(surface)s; color: %(text)s;"
            " selection-background-color: %(accent)s; selection-color: %(selected_text)s; }"
            " QTabWidget::pane { border: 1px solid %(border)s; }"
            " QTabBar::tab { background: %(surface)s; color: %(text)s; padding: 7px 12px; border-top-left-radius: 10px; border-top-right-radius: 10px; }"
            " QTabBar::tab:selected { background: %(raised)s; }"
            " QPushButton, QDialogButtonBox QPushButton { background: %(raised)s;"
            " color: %(text)s; border: 1px solid %(border)s; padding: 5px 12px; border-radius: 10px; }"
            " QPushButton:hover { border-color: %(accent)s; }" % colors
        )

    def preview_navigation_theme(self, index):
        theme = self.theme_combo.itemData(index)
        if theme not in THEME_COLORS:
            return
        phase = None
        if theme == "spectre":
            s = QSettings("PyVoyager", "PyVoyager")
            phase = resolve_spectre_phase(
                str(self.spectre_phase_combo.currentData() or "auto"),
                str(s.value("appearance/spectre_started", "")),
            )
            colors = spectre_theme_colors(phase)
        else:
            colors = THEME_COLORS[theme]
        self._apply_dialog_stylesheet(colors)
        for row, name in enumerate(self._section_icon_names):
            self.navigation.item(row).setIcon(
                voyager_icon(name, theme, accent=True, spectre_phase=phase)
            )
        for banner in getattr(self, "_banners", ()):
            banner.theme = theme
            banner.spectre_phase = phase
            banner.spectre_svg = None
            if theme == "spectre" and phase is not None:
                svg_path = os.path.join(APP_ASSETS_DIR, "banners", f"spectre_week{phase}_banner.svg")
                if os.path.isfile(svg_path):
                    from PyQt6.QtSvg import QSvgRenderer
                    banner.spectre_svg = QSvgRenderer(svg_path, banner)
            banner.update()
        self.navigation.setStyleSheet(
            "QListWidget#settingsNavigation { background: %(surface)s; color: %(text)s;"
            " border: 1px solid %(border)s; border-radius: 12px; padding: 8px; outline: 0; }"
            " QListWidget#settingsNavigation::item { padding: 8px; border-radius: 8px; }"
            " QListWidget#settingsNavigation::item:selected { background: %(accent)s;"
            " color: %(selected_text)s; }" % colors
        )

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
