import io
import json
import logging
import os
import re
import struct
import urllib.request
import zipfile

from PyQt6.QtCore import QPoint, QSize, Qt, QThread, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QIcon, QPixmap
from PyQt6.QtWidgets import (
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..core import runtime
from ..ui.icons import icon as voyager_icon

logger = logging.getLogger(__name__)

WEBSTORE_URL_PATTERN = re.compile(
    r"(?:chromewebstore\.google\.com|chrome\.google\.com/webstore)/detail/(?:[^/]+/)?([a-z]{32})",
    re.IGNORECASE,
)


def extract_webstore_id(url_or_id: str) -> str:
    url_or_id = url_or_id.strip()
    match = WEBSTORE_URL_PATTERN.search(url_or_id)
    if match:
        return match.group(1).lower()
    if re.fullmatch(r"[a-z]{32}", url_or_id, re.IGNORECASE):
        return url_or_id.lower()
    return ""


def resolve_manifest_string(text: str, extension_dir: str) -> str:
    if not text or not text.startswith("__MSG_") or not text.endswith("__"):
        return text
    msg_key = text[6:-2]
    locales_dir = os.path.join(extension_dir, "_locales")
    if not os.path.isdir(locales_dir):
        return text
    for lang in ("tr", "en", "en_US", "en_GB"):
        msg_file = os.path.join(locales_dir, lang, "messages.json")
        if os.path.isfile(msg_file):
            try:
                with open(msg_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if msg_key in data and "message" in data[msg_key]:
                        return data[msg_key]["message"]
            except Exception:
                pass
    return text


def download_and_extract_crx(ext_id: str, dest_dir: str) -> dict:
    url = (
        "https://clients2.google.com/service/update2/crx"
        "?response=redirect&os=win&arch=x86-64&os_arch=x86-64&nacl_arch=x86-64"
        "&prod=chromecrx&prodchannel=&prodversion=130.0.0.0&lang=tr&acceptformat=crx3"
        f"&x=id%3D{ext_id}%26installsource%3Dondemand%26uc"
    )
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
        )
    }
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = resp.read()

    if len(data) < 16:
        raise ValueError("Google sunucularından geçersiz veya boş veri alındı.")

    magic, version, header_len = struct.unpack("<4sII", data[:12])
    if magic != b"Cr24":
        raise ValueError("İndirilen dosya geçerli bir Chrome CRX paketi değil.")

    zip_bytes = data[12 + header_len :]
    os.makedirs(dest_dir, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        root = os.path.realpath(dest_dir)
        for member in z.infolist():
            target = os.path.realpath(os.path.join(root, member.filename))
            if os.path.commonpath((root, target)) != root:
                raise ValueError("Eklenti paketi geçersiz dosya yolu içeriyor.")
        z.extractall(dest_dir)

    manifest_path = os.path.join(dest_dir, "manifest.json")
    if not os.path.exists(manifest_path):
        raise FileNotFoundError("Eklenti içinde manifest.json bulunamadı.")

    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    name = resolve_manifest_string(manifest.get("name", ext_id), dest_dir)
    description = resolve_manifest_string(manifest.get("description", ""), dest_dir)
    version_str = manifest.get("version", "1.0")

    icons = manifest.get("icons", {})
    icon_path = ""
    if icons:
        # Prefer highest resolution icon
        best_size = max(int(s) for s in icons.keys() if s.isdigit())
        best_icon_file = icons[str(best_size)]
        potential_icon = os.path.join(dest_dir, best_icon_file)
        if os.path.isfile(potential_icon):
            icon_path = potential_icon

    return {
        "id": ext_id,
        "name": name,
        "version": version_str,
        "description": description,
        "path": dest_dir,
        "icon_path": icon_path,
        "permissions": manifest.get("permissions", []),
        "host_permissions": manifest.get("host_permissions", []),
        "enabled": True,
    }


class ExtensionInstallWorker(QThread):
    finished = pyqtSignal(dict, str)  # (extension_info, error_message)

    def __init__(self, ext_id: str, dest_dir: str, parent=None):
        super().__init__(parent)
        self.ext_id = ext_id
        self.dest_dir = dest_dir

    def run(self):
        try:
            info = download_and_extract_crx(self.ext_id, self.dest_dir)
            self.finished.emit(info, "")
        except Exception as e:
            logger.exception("Eklenti indirme hatası: %s", e)
            self.finished.emit({}, str(e))


class ExtensionManager:
    def __init__(self, storage_dir: str):
        self.storage_dir = storage_dir
        os.makedirs(self.storage_dir, exist_ok=True)
        self.meta_file = os.path.join(self.storage_dir, "installed_extensions.json")
        self.extensions = self.load_metadata()

    def load_metadata(self) -> dict:
        if os.path.isfile(self.meta_file):
            try:
                with open(self.meta_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {}

    def save_metadata(self):
        try:
            with open(self.meta_file, "w", encoding="utf-8") as f:
                json.dump(self.extensions, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.warning("Eklenti meta verileri kaydedilemedi: %s", e)

    def register_extension(self, info: dict):
        ext_id = info["id"]
        self.extensions[ext_id] = info
        self.save_metadata()

    def remove_extension(self, ext_id: str):
        if ext_id in self.extensions:
            path = self.extensions[ext_id].get("path", "")
            del self.extensions[ext_id]
            self.save_metadata()
            if path and os.path.isdir(path):
                try:
                    import shutil
                    shutil.rmtree(path, ignore_errors=True)
                except Exception as e:
                    logger.warning("Eklenti dizini silinemedi: %s", e)

    def set_enabled(self, ext_id: str, enabled: bool):
        if ext_id in self.extensions:
            self.extensions[ext_id]["enabled"] = enabled
            self.save_metadata()

    def get_extension_dir(self, ext_id: str) -> str:
        return os.path.join(self.storage_dir, ext_id)


class ExtensionsDialog(QDialog):
    def __init__(self, main_window, parent=None):
        super().__init__(parent or main_window)
        self.main_window = main_window
        self.ext_manager = main_window.extension_manager
        self.qweb_ext_manager = main_window.web_profile.extensionManager()

        self.setWindowTitle("PyVoyager Eklentiler (Extensions)")
        self.resize(680, 560)
        self.apply_theme()
        self.init_ui()

    def apply_theme(self):
        theme = getattr(self.main_window, "theme", "dark")
        colors = runtime.THEME_COLORS.get(theme, runtime.THEME_COLORS["dark"])
        self.setStyleSheet(
            "QDialog { background: %(window)s; color: %(text)s; }"
            " QLabel { color: %(text)s; }"
            " QLineEdit { background: %(surface)s; color: %(text)s; border: 1px solid %(border)s; "
            " padding: 6px; border-radius: 4px; font-size: 13px; }"
            " QPushButton { background: %(raised)s; color: %(text)s; border: 1px solid %(border)s; "
            " padding: 6px 14px; border-radius: 4px; font-weight: bold; font-size: 12px; }"
            " QPushButton:hover { border-color: %(accent)s; }"
            " QPushButton#primary { background: %(accent)s; color: %(selected_text)s; }"
            " QScrollArea { border: 1px solid %(border)s; background: transparent; }"
            " QFrame.extCard { background: %(surface)s; border: 1px solid %(border)s; border-radius: 6px; padding: 10px; }"
            " QFrame.extCard:hover { border-color: %(accent)s; }" % colors
        )

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(12)
        main_layout.setContentsMargins(16, 16, 16, 16)

        # Header bar
        header_layout = QHBoxLayout()
        title_label = QLabel("Yüklü Eklentiler")
        font = QFont("Segoe UI", 14, QFont.Weight.Bold)
        title_label.setFont(font)
        header_layout.addWidget(title_label)

        header_layout.addStretch()

        store_btn = QPushButton("Chrome Web Mağazası'nı Aç")
        store_btn.setIcon(voyager_icon("extensions", getattr(self.main_window, "theme", "dark"), accent=True))
        store_btn.clicked.connect(self.open_chrome_webstore)
        header_layout.addWidget(store_btn)

        unpacked_btn = QPushButton("Paketlenmemiş Eklenti Yükle")
        unpacked_btn.setIcon(voyager_icon("new_tab", getattr(self.main_window, "theme", "dark")))
        unpacked_btn.clicked.connect(self.load_unpacked_extension)
        header_layout.addWidget(unpacked_btn)

        main_layout.addLayout(header_layout)

        # Quick install bar (URL or ID)
        install_box = QHBoxLayout()
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText(
            "Chrome Web Mağazası eklenti bağlantısını veya 32 haneli eklenti ID'sini yapıştırın..."
        )
        self.url_input.returnPressed.connect(self.install_from_input)
        install_box.addWidget(self.url_input)

        install_btn = QPushButton("Kur")
        install_btn.setIcon(voyager_icon("new_tab", getattr(self.main_window, "theme", "dark"), accent=True))
        install_btn.setObjectName("primary")
        install_btn.clicked.connect(self.install_from_input)
        install_box.addWidget(install_btn)
        main_layout.addLayout(install_box)

        # Scroll area for installed extensions
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll_content = QWidget()
        self.cards_layout = QVBoxLayout(self.scroll_content)
        self.cards_layout.setSpacing(10)
        self.cards_layout.setContentsMargins(8, 8, 8, 8)
        self.cards_layout.addStretch()
        self.scroll.setWidget(self.scroll_content)
        main_layout.addWidget(self.scroll)

        self.refresh_list()

    def refresh_list(self):
        # Clear existing cards except stretch
        while self.cards_layout.count() > 1:
            item = self.cards_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()

        extensions = self.ext_manager.extensions
        if not extensions:
            empty_label = QLabel(
                "Henüz hiçbir eklenti yüklenmedi.\n"
                "Yukarıdaki arama çubuğundan veya Chrome Web Mağazası'ndan dilediğiniz eklentiyi yükleyebilirsiniz."
            )
            empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty_label.setStyleSheet("color: #888; font-size: 13px; padding: 40px;")
            self.cards_layout.insertWidget(0, empty_label)
            return

        for ext_id, ext in extensions.items():
            card = self.create_extension_card(ext_id, ext)
            self.cards_layout.insertWidget(self.cards_layout.count() - 1, card)

    def create_extension_card(self, ext_id: str, ext: dict) -> QWidget:
        colors = runtime.THEME_COLORS.get(getattr(self.main_window, "theme", "dark"), runtime.THEME_COLORS["dark"])
        card = QFrame()
        card.setProperty("class", "extCard")
        layout = QHBoxLayout(card)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(14)

        # Icon
        icon_label = QLabel()
        icon_label.setFixedSize(48, 48)
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_path = ext.get("icon_path", "")
        if icon_path and os.path.isfile(icon_path):
            pix = QPixmap(icon_path).scaled(
                44, 44, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
            )
            icon_label.setPixmap(pix)
        else:
            icon_label.setText("E")
            icon_label.setStyleSheet("font-size: 22px; font-weight: bold;")
        layout.addWidget(icon_label)

        # Details
        details_layout = QVBoxLayout()
        name_version = QLabel(f"<b>{ext.get('name', ext_id)}</b>  <span style='color: {colors['muted']};'>v{ext.get('version', '1.0')}</span>")
        name_version.setTextFormat(Qt.TextFormat.RichText)
        name_version.setStyleSheet("font-size: 14px;")
        details_layout.addWidget(name_version)

        desc = QLabel(ext.get("description", "Açıklama bulunmuyor."))
        desc.setWordWrap(True)
        desc.setStyleSheet(f"color: {colors['muted']}; font-size: 11px;")
        details_layout.addWidget(desc)

        requested = ext.get("permissions", []) + ext.get("host_permissions", [])
        permissions_label = QLabel("İzinler: " + (", ".join(map(str, requested)) if requested else "özel izin belirtilmemiş"))
        permissions_label.setWordWrap(True)
        permissions_label.setToolTip("Eklenti manifestindeki izin istekleri")
        permissions_label.setStyleSheet(f"color: {colors['accent']}; font-size: 10px;")
        details_layout.addWidget(permissions_label)

        id_lbl = QLabel(f"<span style='color: {colors['muted']}; font-size: 10px;'>ID: {ext_id}</span>")
        id_lbl.setTextFormat(Qt.TextFormat.RichText)
        details_layout.addWidget(id_lbl)

        layout.addLayout(details_layout, stretch=1)

        # Toggle Enabled button
        is_enabled = ext.get("enabled", True)
        toggle_btn = QPushButton("Etkin" if is_enabled else "Devre Dışı")
        toggle_btn.setIcon(voyager_icon("shield", getattr(self.main_window, "theme", "dark")))
        if is_enabled:
            toggle_btn.setStyleSheet("background: #1B5E20; color: white;")
        else:
            toggle_btn.setStyleSheet("background: #424242; color: #888;")
        toggle_btn.clicked.connect(lambda _, eid=ext_id: self.toggle_extension(eid))
        layout.addWidget(toggle_btn)

        # Remove button
        remove_btn = QPushButton("Kaldır")
        remove_btn.setIcon(voyager_icon("close", getattr(self.main_window, "theme", "dark")))
        remove_btn.setStyleSheet("background: #B71C1C; color: white;")
        remove_btn.clicked.connect(lambda _, eid=ext_id: self.remove_extension(eid))
        layout.addWidget(remove_btn)

        return card

    def open_chrome_webstore(self):
        self.main_window.add_new_tab("https://chromewebstore.google.com")
        self.close()

    def install_from_input(self):
        raw = self.url_input.text()
        ext_id = extract_webstore_id(raw)
        if not ext_id:
            QMessageBox.warning(
                self,
                "Geçersiz Bağlantı veya ID",
                "Lütfen geçerli bir Chrome Web Mağazası URL'si veya 32 karakterlik eklenti kimliği girin.",
            )
            return

        self.start_install(ext_id)

    def start_install(self, ext_id: str):
        dest_dir = self.ext_manager.get_extension_dir(ext_id)
        self.url_input.setEnabled(False)

        worker = ExtensionInstallWorker(ext_id, dest_dir, self)
        worker.finished.connect(lambda info, err: self.on_install_finished(info, err, worker))
        worker.start()

    def on_install_finished(self, info: dict, error_msg: str, worker: QThread):
        self.url_input.setEnabled(True)
        self.url_input.clear()
        if error_msg:
            QMessageBox.critical(
                self,
                "Eklenti Kurulamadı",
                f"Eklenti indirilirken hata oluştu:\n{error_msg}",
            )
            return

        ext_id = info["id"]
        dest_dir = info["path"]
        permissions = info.get("permissions", [])
        hosts = info.get("host_permissions", [])
        requested = [str(item) for item in permissions + hosts]
        if requested:
            summary = "\n".join(f"• {item}" for item in requested[:20])
            if len(requested) > 20:
                summary += f"\n… ve {len(requested) - 20} izin daha"
        else:
            summary = "Manifest dosyasında özel izin belirtilmemiş."
        answer = QMessageBox.warning(
            self,
            "Eklenti izinlerini incele",
            f"{info['name']} eklentisi bu izinleri istiyor:\n\n{summary}\n\nYüklemeye devam edilsin mi? Eklentiler ziyaret ettiğiniz sayfalara erişebilir.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            import shutil
            shutil.rmtree(dest_dir, ignore_errors=True)
            return
        self.ext_manager.register_extension(info)

        # loadExtension is async — listen to loadFinished to get the ExtensionInfo object
        # and call setExtensionEnabled with it (string ID not accepted)
        def _on_load_finished(ext_info):
            if ext_info.id() == ext_id:
                try:
                    self.qweb_ext_manager.setExtensionEnabled(ext_info, True)
                    logger.info("Eklenti etkinleştirildi: %s", ext_info.name())
                except Exception as e:
                    logger.warning("setExtensionEnabled hatası: %s", e)
                # Disconnect one-shot
                try:
                    self.qweb_ext_manager.loadFinished.disconnect(_on_load_finished)
                except Exception:
                    pass

        self.qweb_ext_manager.loadFinished.connect(_on_load_finished)

        try:
            self.qweb_ext_manager.loadExtension(dest_dir)
        except Exception as e:
            logger.warning("loadExtension hatası: %s", e)
            try:
                self.qweb_ext_manager.loadFinished.disconnect(_on_load_finished)
            except Exception:
                pass

        QMessageBox.information(
            self,
            "Kurulum Başarılı",
            f"<b>{info['name']}</b> eklentisi kuruldu!\n"
            "Eklentinin tam olarak aktif olması için tarayıcıyı yeniden başlatmanız gerekebilir.",
        )
        self.refresh_list()

    def _find_ext_info(self, ext_id: str):
        """Return the QWebEngineExtensionInfo object for a given ext_id, or None."""
        for ext in self.qweb_ext_manager.extensions():
            if ext.id() == ext_id:
                return ext
        return None

    def toggle_extension(self, ext_id: str):
        current = self.ext_manager.extensions.get(ext_id, {}).get("enabled", True)
        new_state = not current
        self.ext_manager.set_enabled(ext_id, new_state)
        ext_info = self._find_ext_info(ext_id)
        if ext_info:
            try:
                self.qweb_ext_manager.setExtensionEnabled(ext_info, new_state)
            except Exception as e:
                logger.warning("setExtensionEnabled hatası: %s", e)
        self.refresh_list()

    def remove_extension(self, ext_id: str):
        name = self.ext_manager.extensions.get(ext_id, {}).get("name", ext_id)
        reply = QMessageBox.question(
            self,
            "Eklentiyi Kaldır",
            f"<b>{name}</b> eklentisini kaldırmak istediğinizden emin misiniz?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            ext_info = self._find_ext_info(ext_id)
            if ext_info:
                try:
                    self.qweb_ext_manager.unloadExtension(ext_info)
                except Exception:
                    pass
            self.ext_manager.remove_extension(ext_id)
            self.refresh_list()

    def load_unpacked_extension(self):
        folder = QFileDialog.getExistingDirectory(
            self,
            "Paketlenmemiş Eklenti Klasörünü Seçin (manifest.json içeren)",
        )
        if not folder:
            return

        manifest_path = os.path.join(folder, "manifest.json")
        if not os.path.isfile(manifest_path):
            QMessageBox.warning(
                self,
                "Geçersiz Klasör",
                "Seçilen klasör içinde 'manifest.json' bulunamadı.",
            )
            return

        try:
            with open(manifest_path, "r", encoding="utf-8") as f:
                manifest = json.load(f)
            name = resolve_manifest_string(manifest.get("name", os.path.basename(folder)), folder)
            version_str = manifest.get("version", "1.0")
            desc = resolve_manifest_string(manifest.get("description", ""), folder)
            ext_id = "local_" + re.sub(r"[^a-zA-Z0-9_]", "_", os.path.basename(folder))[:26]

            info = {
                "id": ext_id,
                "name": name,
                "version": version_str,
                "description": desc,
                "path": folder,
                "icon_path": "",
                "permissions": manifest.get("permissions", []),
                "host_permissions": manifest.get("host_permissions", []),
                "enabled": True,
            }
            permissions = info["permissions"] + info["host_permissions"]
            permission_text = "\n".join(f"• {item}" for item in permissions[:20]) or "Özel izin belirtilmemiş."
            answer = QMessageBox.warning(
                self, "Yerel eklenti izinleri",
                f"{name} eklentisi şu izinleri istiyor:\n\n{permission_text}\n\nYalnızca güvendiğiniz eklentileri yükleyin. Devam edilsin mi?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
            self.ext_manager.register_extension(info)

            def _on_unpacked_load(ext_info, _folder=folder):
                try:
                    self.qweb_ext_manager.loadFinished.disconnect(_on_unpacked_load)
                except Exception:
                    pass
                try:
                    self.qweb_ext_manager.setExtensionEnabled(ext_info, True)
                except Exception as e:
                    logger.warning("Paketlenmemiş eklenti enable hatası: %s", e)

            self.qweb_ext_manager.loadFinished.connect(_on_unpacked_load)
            self.qweb_ext_manager.loadExtension(folder)

            QMessageBox.information(
                self,
                "Eklenti Yüklendi",
                f"<b>{name}</b> yerel geliştirici moduyla başarıyla yüklendi!",
            )
            self.refresh_list()
        except Exception as e:
            QMessageBox.critical(self, "Yükleme Hatası", f"Eklenti yüklenirken hata oluştu:\n{e}")
