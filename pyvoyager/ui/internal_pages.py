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
