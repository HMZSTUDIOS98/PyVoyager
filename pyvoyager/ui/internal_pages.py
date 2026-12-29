"""Chrome-style internal voyager:// tab pages and clean URL utilities."""

from __future__ import annotations

import os
import subprocess
import sys
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from PyQt6.QtCore import QSettings, QUrl, Qt, pyqtSignal
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..core import runtime

_TRACKING_PARAMS = frozenset({
    "fbclid", "gclid", "dclid", "gbraid", "wbraid", "msclkid", "yclid",
    "mc_cid", "mc_eid", "igshid", "si", "spm", "ref_src", "ref_url",
    "feature", "pp", "_hsenc", "_hsmi", "vero_id",
})


def clean_tracking_url(url_str: str) -> str:
    """Strip common ad/analytics tracking query parameters while keeping the URL valid."""
    raw = (url_str or "").strip()
    if not raw:
        return ""
    parts = urlsplit(raw)
    if parts.scheme.lower() not in ("http", "https") or not parts.query:
        return raw
    kept = [
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=True)
        if not (k.lower().startswith("utm_") or k.lower() in _TRACKING_PARAMS)
    ]
    new_query = urlencode(kept, doseq=True)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, new_query, parts.fragment))


def reveal_in_file_manager(file_path: str) -> bool:
    """Open Windows Explorer with the file selected (or its folder if missing)."""
    if not file_path:
        return False
    norm = os.path.normpath(file_path)
    if sys.platform == "win32":
        if os.path.isfile(norm):
            subprocess.Popen(["explorer", f"/select,{norm}"])
            return True
        folder = os.path.dirname(norm) if not os.path.isdir(norm) else norm
        if os.path.isdir(folder):
            os.startfile(folder)
            return True
        return False
    folder = os.path.dirname(norm) if os.path.isfile(norm) else norm
    if os.path.isdir(folder):
        QDesktopServices.openUrl(QUrl.fromLocalFile(folder))
        return True
    return False


class _InternalBrowserShim:
    """Minimal browser-like shim so PyVoyager tab helpers work on internal pages."""

    def __init__(self, internal_url: str, title: str):
        self._url = QUrl(internal_url)
        self._title = title

    def url(self) -> QUrl:
        return QUrl(self._url)

    def title(self) -> str:
        return self._title

    def setUrl(self, _url: QUrl):
        pass

    def back(self):
        pass

    def forward(self):
        pass

    def reload(self):
        pass

    def stop(self):
        pass

    def zoomFactor(self) -> float:
        return 1.0

    def setZoomFactor(self, _factor: float):
        pass


class InternalPageTab(QWidget):
    """Wraps any QWidget (Settings, History, Downloads, Extensions, Shortcuts) as a browser tab."""

    def __init__(self, internal_url: str, title: str, content_widget: QWidget, parent=None):
        super().__init__(parent)
        self.internal_url = internal_url
        self.display_title = title
        self.pinned = False
        self.sleeping = False
        self.is_webview2 = False
        self.browser = _InternalBrowserShim(internal_url, title)
        self.content_widget = content_widget

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(content_widget, 1)

    def sleep_tab(self) -> bool:
        return False

    def wake_tab(self) -> bool:
        return False

    def touch_activity(self):
        pass

    def dispose(self):
        pass


class HistoryPageWidget(QWidget):
    """In-tab searchable browsing history page (voyager://history)."""

    open_url_requested = pyqtSignal(str)
    clear_data_requested = pyqtSignal()

    def __init__(self, incognito: bool = False, parent=None):
        super().__init__(parent)
        self.incognito = incognito
        self._entries: list[dict] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 22, 28, 22)
        layout.setSpacing(14)

        header = QHBoxLayout()
        title = QLabel("Geçmiş")
        title.setStyleSheet("font-size: 22px; font-weight: 700;")
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Geçmişte ara…")
        self.search_edit.setMaximumWidth(340)
        self.search_edit.textChanged.connect(self._render)
        clear_btn = QPushButton("Tüm verileri ve oturumları temizle")
        clear_btn.clicked.connect(self.clear_data_requested.emit)
        header.addWidget(title)
        header.addStretch(1)
        header.addWidget(self.search_edit)
        header.addWidget(clear_btn)
        layout.addLayout(header)

        self.list_widget = QListWidget()
        self.list_widget.itemActivated.connect(self._on_activate)
        layout.addWidget(self.list_widget, 1)
        self.refresh()

    def refresh(self):
        if self.incognito:
            self._entries = []
        else:
            self._entries = list(QSettings("PyVoyager", "PyVoyager").value("history", [], type=list))
        self._render(self.search_edit.text())

    def _render(self, query: str = ""):
        needle = (query or "").strip().casefold()
        self.list_widget.clear()
        if self.incognito:
            item = QListWidgetItem("Gizli pencerede gezinme geçmişi kaydedilmez.")
            item.setFlags(Qt.ItemFlag.NoItemFlags)
            self.list_widget.addItem(item)
            return
        shown = 0
        for entry in self._entries:
            title = str(entry.get("title") or entry.get("url") or "")
            url = str(entry.get("url") or "")
            if not url:
                continue
            if needle and needle not in title.casefold() and needle not in url.casefold():
                continue
            item = QListWidgetItem(f"{title}  —  {url}")
            item.setData(Qt.ItemDataRole.UserRole, url)
            self.list_widget.addItem(item)
            shown += 1
        if shown == 0:
            empty = QListWidgetItem("Eşleşen geçmiş kaydı bulunamadı.")
            empty.setFlags(Qt.ItemFlag.NoItemFlags)
            self.list_widget.addItem(empty)

    def _on_activate(self, item: QListWidgetItem):
        url = item.data(Qt.ItemDataRole.UserRole)
        if url:
            self.open_url_requested.emit(str(url))


class DownloadsPageWidget(QWidget):
    """In-tab downloads manager page (voyager://downloads)."""

    def __init__(self, download_directory: str, get_downloads=None, parent=None):
        super().__init__(parent)
        self.download_directory = download_directory
        self._get_downloads = get_downloads

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 22, 28, 22)
        layout.setSpacing(14)

        header = QHBoxLayout()
        title = QLabel("İndirilenler")
        title.setStyleSheet("font-size: 22px; font-weight: 700;")
        folder_btn = QPushButton("İndirme klasörünü aç")
        folder_btn.clicked.connect(lambda: reveal_in_file_manager(self.download_directory))
        refresh_btn = QPushButton("Yenile")
        refresh_btn.clicked.connect(self.refresh)
        header.addWidget(title)
        header.addStretch(1)
        header.addWidget(refresh_btn)
        header.addWidget(folder_btn)
        layout.addLayout(header)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.rows_host = QWidget()
        self.rows_layout = QVBoxLayout(self.rows_host)
        self.rows_layout.setSpacing(10)
        self.rows_layout.setContentsMargins(0, 0, 0, 0)
        self.scroll.setWidget(self.rows_host)
        layout.addWidget(self.scroll, 1)
        self.refresh()

    def refresh(self):
        while self.rows_layout.count():
            child = self.rows_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

        items = self._get_downloads() if callable(self._get_downloads) else []
        if not items:
            empty = QLabel("Bu oturumda henüz indirme yapılmadı.")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.rows_layout.addWidget(empty)
            self.rows_layout.addStretch(1)
            return

        for dl_item in items:
            dl = getattr(dl_item, "download", None)
            if dl is None:
                continue
            card = QFrame()
            card.setFrameShape(QFrame.Shape.StyledPanel)
            row = QHBoxLayout(card)
            row.setContentsMargins(14, 10, 14, 10)
            fname = os.path.basename(dl.downloadFileName())
            folder = dl.downloadDirectory() or self.download_directory
            full_path = os.path.join(folder, fname)

            info_col = QVBoxLayout()
            name_lbl = QLabel(fname)
            name_lbl.setStyleSheet("font-weight: 600; font-size: 13px;")
            status_lbl = QLabel(dl_item.info.text())
            info_col.addWidget(name_lbl)
            info_col.addWidget(status_lbl)
            row.addLayout(info_col, 1)

            open_btn = QPushButton("Aç")
            open_btn.setEnabled(os.path.isfile(full_path))
            open_btn.clicked.connect(lambda _c=False, p=full_path: QDesktopServices.openUrl(QUrl.fromLocalFile(p)))
            reveal_btn = QPushButton("Klasörde göster")
            reveal_btn.clicked.connect(lambda _c=False, p=full_path: reveal_in_file_manager(p))
            row.addWidget(open_btn)
            row.addWidget(reveal_btn)
            self.rows_layout.addWidget(card)
        self.rows_layout.addStretch(1)


class ShortcutsPageWidget(QWidget):
    """In-tab keyboard shortcuts guide (voyager://shortcuts, F1)."""

    SHORTCUTS = [
        ("Gezinme", [
            ("F5 / Ctrl+R", "Sayfayı yenile"),
            ("Ctrl+F5 / Ctrl+Shift+R", "Önbelleği atlayarak yenile"),
            ("Alt+Sol / Alt+Sağ", "Geri / İleri"),
            ("Alt+Home", "Ana sayfaya git"),
            ("Ctrl+L / Alt+D / F6", "Adres çubuğuna odaklan"),
            ("F11", "Tam ekranı aç / kapat"),
            ("Esc", "Tam ekrandan çık, bul çubuğunu kapat veya yüklemeyi durdur"),
        ]),
        ("Sekmeler & Pencereler", [
            ("Ctrl+T", "Yeni sekme"),
            ("Ctrl+W / Ctrl+F4", "Etkin sekmeyi kapat"),
            ("Ctrl+Shift+T", "Son kapatılan sekmeyi geri aç"),
            ("Ctrl+Tab / Ctrl+Shift+Tab", "Sonraki / Önceki sekme"),
            ("Ctrl+1 .. Ctrl+9", "Sekme numarasına geç (9: son sekme)"),
            ("Ctrl+N / Ctrl+Shift+N", "Yeni pencere / Gizli pencere"),
            ("Ctrl+M", "Etkin sekme sesini aç / kapat"),
        ]),
        ("PyVoyager Araçları & Dahili Sayfalar", [
            ("Ctrl+K", "Command Palette (Komut ve sekme araması)"),
            ("Ctrl+Shift+S", "Bölünmüş Ekran (Split View)"),
            ("Ctrl+Shift+M", "Hızlı Notlar yan paneli"),
            ("Ctrl+F", "Sayfada bul"),
            ("Ctrl+D / Ctrl+Shift+B", "Yer imi ekle / Yer imleri çubuğunu aç-kapat"),
            ("Ctrl+J / voyager://downloads", "İndirilenler sekmesi"),
            ("Ctrl+H / voyager://history", "Geçmiş sekmesi"),
            ("Ctrl+, / voyager://settings", "Ayarlar sekmesi"),
            ("voyager://extensions", "Eklentiler sekmesi"),
            ("F1 / voyager://shortcuts", "Bu kısayol rehberi"),
            ("Ctrl+Shift+Delete", "Tüm tarama verilerini ve oturumları temizle"),
            ("F12 / Ctrl+Shift+I", "Geliştirici Araçları (DevTools)"),
            ("??? / spectre://status", "Gizli Spectre Bozulma Günlüğü"),
        ]),
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 22, 28, 22)
        layout.setSpacing(14)

        title = QLabel("PyVoyager Klavye Kısayolları")
        title.setStyleSheet("font-size: 22px; font-weight: 700;")
        layout.addWidget(title)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        body = QWidget()
        body_layout = QVBoxLayout(body)
        body_layout.setSpacing(16)

        for section_name, pairs in self.SHORTCUTS:
            sec_lbl = QLabel(section_name)
            sec_lbl.setStyleSheet("font-size: 15px; font-weight: 700; margin-top: 4px;")
            body_layout.addWidget(sec_lbl)
            for key_text, desc in pairs:
                row = QHBoxLayout()
                k_lbl = QLabel(key_text)
                k_lbl.setFixedWidth(230)
                k_lbl.setStyleSheet("font-family: Consolas, monospace; font-weight: 600;")
                d_lbl = QLabel(desc)
                row.addWidget(k_lbl)
                row.addWidget(d_lbl, 1)
                body_layout.addLayout(row)

        body_layout.addStretch(1)
        scroll.setWidget(body)
        layout.addWidget(scroll, 1)


def build_profile_backup_payload(settings: QSettings) -> dict:
    """Build the portable Desktop/Android PyVoyager-backup.json payload."""
    raw_bookmarks = settings.value("bookmarks", [], type=list)
    clean_bookmarks = []
    for entry in raw_bookmarks:
        if not isinstance(entry, dict):
            continue
        url = str(entry.get("url", "")).strip()
        if url.lower().startswith(("http://", "https://")):
            clean_bookmarks.append({
                "title": str(entry.get("title") or url),
                "url": url,
            })
    return {
        "schema_version": 1,
        "app_version": runtime.APP_VERSION,
        "bookmarks": clean_bookmarks,
        "notes": str(settings.value("notes/content", "")),
        "preferences": {
            "theme": str(settings.value("theme", "dark")),
            "spectre_phase": str(settings.value("appearance/spectre_phase", "auto")),
            "block_trackers": bool(settings.value("privacy/block_trackers", True, type=bool)),
        },
    }


def export_profile_backup(settings: QSettings, file_path: str) -> dict:
    import json

    payload = build_profile_backup_payload(settings)
    with open(file_path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
    return payload


def import_profile_backup(settings: QSettings, file_path: str) -> dict:
    import json

    with open(file_path, "r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict) or "bookmarks" not in data:
        raise ValueError("Geçerli bir PyVoyager yedek dosyası değil.")

    existing = list(settings.value("bookmarks", [], type=list))
    known = {str(x.get("url", "")) for x in existing if isinstance(x, dict)}
    added = 0
    for entry in data.get("bookmarks") or []:
        if not isinstance(entry, dict):
            continue
        raw_url = str(entry.get("url", "")).strip()
        parsed = QUrl(raw_url)
        if parsed.scheme().lower() not in ("http", "https") or not parsed.host():
            continue
        norm = parsed.toString()
        if norm not in known:
            known.add(norm)
            existing.append({"title": str(entry.get("title") or parsed.host()), "url": norm})
            added += 1
    settings.setValue("bookmarks", existing)

    if isinstance(data.get("notes"), str) and data["notes"]:
        settings.setValue("notes/content", data["notes"])

    prefs = data.get("preferences")
    if isinstance(prefs, dict):
        theme = str(prefs.get("theme", ""))
        if runtime.valid_theme(theme):
            settings.setValue("theme", theme)
        phase = str(prefs.get("spectre_phase", ""))
        if phase in ("auto", "1", "2", "3", "4"):
            settings.setValue("appearance/spectre_phase", phase)
        if isinstance(prefs.get("block_trackers"), bool):
            settings.setValue("privacy/block_trackers", prefs["block_trackers"])
    settings.sync()
    return {"bookmarks_added": added, "has_notes": bool(data.get("notes"))}


class BookmarksPageWidget(QWidget):
    """In-tab searchable bookmarks manager (voyager://bookmarks)."""

    open_url_requested = pyqtSignal(str)
    bookmarks_changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._entries: list[dict] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 22, 28, 22)
        layout.setSpacing(14)

        header = QHBoxLayout()
        title = QLabel("Yer İmleri")
        title.setStyleSheet("font-size: 22px; font-weight: 700;")
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Yer imlerinde ara…")
        self.search_edit.setMaximumWidth(320)
        self.search_edit.textChanged.connect(self._render)
        delete_btn = QPushButton("Seçiliyi sil")
        delete_btn.clicked.connect(self.delete_selected)
        export_btn = QPushButton("Yedek dışa aktar")
        export_btn.clicked.connect(self._export_backup)
        import_btn = QPushButton("Yedek içe aktar")
        import_btn.clicked.connect(self._import_backup)
        header.addWidget(title)
        header.addStretch(1)
        header.addWidget(self.search_edit)
        header.addWidget(delete_btn)
        header.addWidget(export_btn)
        header.addWidget(import_btn)
        layout.addLayout(header)

        self.list_widget = QListWidget()
        self.list_widget.itemActivated.connect(self._on_activate)
        layout.addWidget(self.list_widget, 1)
        self.refresh()

    def refresh(self):
        self._entries = list(QSettings("PyVoyager", "PyVoyager").value("bookmarks", [], type=list))
        self._render(self.search_edit.text())

    def _render(self, query: str = ""):
        needle = (query or "").strip().casefold()
        self.list_widget.clear()
        shown = 0
        for entry in self._entries:
            if not isinstance(entry, dict):
                continue
            title = str(entry.get("title") or entry.get("url") or "")
            url = str(entry.get("url") or "")
            if not url:
                continue
            if needle and needle not in title.casefold() and needle not in url.casefold():
                continue
            item = QListWidgetItem(f"{title}  —  {url}")
            item.setData(Qt.ItemDataRole.UserRole, url)
            self.list_widget.addItem(item)
            shown += 1
        if shown == 0:
            empty = QListWidgetItem("Kayıtlı yer imi bulunamadı.")
            empty.setFlags(Qt.ItemFlag.NoItemFlags)
            self.list_widget.addItem(empty)

    def _on_activate(self, item: QListWidgetItem):
        url = item.data(Qt.ItemDataRole.UserRole)
        if url:
            self.open_url_requested.emit(str(url))

    def delete_selected(self):
        item = self.list_widget.currentItem()
        if item is None:
            return
        target_url = item.data(Qt.ItemDataRole.UserRole)
        if not target_url:
            return
        remaining = [e for e in self._entries if not (isinstance(e, dict) and e.get("url") == target_url)]
        s = QSettings("PyVoyager", "PyVoyager")
        s.setValue("bookmarks", remaining)
        s.sync()
        self.refresh()
        self.bookmarks_changed.emit()

    def _export_backup(self):
        from PyQt6.QtWidgets import QFileDialog, QMessageBox

        path, _ = QFileDialog.getSaveFileName(self, "Profil yedeğini kaydet", "PyVoyager-backup.json", "JSON (*.json)")
        if not path:
            return
        try:
            export_profile_backup(QSettings("PyVoyager", "PyVoyager"), path)
            QMessageBox.information(self, "Yedek kaydedildi", "Profil yedeği başarıyla dışa aktarıldı.")
        except OSError as exc:
            QMessageBox.warning(self, "Dışa aktarılamadı", str(exc))

    def _import_backup(self):
        from PyQt6.QtWidgets import QFileDialog, QMessageBox

        path, _ = QFileDialog.getOpenFileName(self, "Profil yedeğini içe aktar", "", "JSON (*.json)")
        if not path:
            return
        try:
            res = import_profile_backup(QSettings("PyVoyager", "PyVoyager"), path)
            self.refresh()
            self.bookmarks_changed.emit()
            QMessageBox.information(
                self,
                "Yedek içe aktarıldı",
                f"{res['bookmarks_added']} yeni yer imi eklendi.",
            )
        except Exception as exc:
            QMessageBox.warning(self, "İçe aktarılamadı", str(exc))
