from PyQt6.QtCore import QDate, QEvent, Qt, QUrl
from PyQt6.QtGui import QAction, QColor, QKeySequence, QShortcut
from PyQt6.QtWidgets import (QDialog, QDialogButtonBox, QFileDialog, QFrame, QHBoxLayout,
    QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout, QWidget)
import html
import json


class CommandPaletteDialog(QDialog):
    """Centered, live-filtering command & tab palette (Ctrl+K)."""

    def __init__(self, entries: list[tuple[str, str, object]], theme: str = "dark", parent=None):
        super().__init__(parent)
        self._entries = entries
        self.selected_callback = None
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Dialog)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, False)
        self.setModal(True)
        self.setFixedWidth(540)

        from ..core import runtime
        if theme == "spectre":
            from PyQt6.QtCore import QSettings
            from ..core.spectre import resolve_spectre_phase, spectre_phase_spec, spectre_theme_colors
            s = QSettings("PyVoyager", "PyVoyager")
            phase = resolve_spectre_phase(
                str(s.value("appearance/spectre_phase", "auto")),
                str(s.value("appearance/spectre_started", "")),
            )
            colors = spectre_theme_colors(phase)
            spec = spectre_phase_spec(phase)
            border_style = spec["border_style"]
            radius = spec["radius"]
        else:
            colors = runtime.THEME_COLORS.get(theme, runtime.THEME_COLORS["dark"])
            border_style = "solid"
            radius = "14px"
        self.setStyleSheet(
            f"QDialog {{ background: {colors['surface']}; color: {colors['text']}; border: 1px {border_style} {colors['border']}; border-radius: {radius}; }}"
            f" QLineEdit {{ background: {colors['window']}; color: {colors['text']}; border: 1px {border_style} {colors['border']};"
            f" border-radius: 10px; padding: 10px 14px; font-size: 14px; }}"
            f" QLineEdit:focus {{ border-color: {colors['accent']}; }}"
            f" QListWidget {{ background: transparent; color: {colors['text']}; border: none; outline: 0; font-size: 13px; }}"
            " QListWidget::item { padding: 8px 12px; border-radius: 8px; }"
            f" QListWidget::item:selected {{ background: {colors['raised']}; color: {colors['accent']}; }}"
            f" QLabel#paletteHint {{ color: {colors['muted']}; font-size: 11px; }}"
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 10)
        layout.setSpacing(10)

        self.search_edit = QLineEdit(self)
        self.search_edit.setPlaceholderText("Komut veya açık sekme ara…")
        self.search_edit.textChanged.connect(self._filter_items)
        self.search_edit.installEventFilter(self)
        layout.addWidget(self.search_edit)

        self.results = QListWidget(self)
        self.results.setMaximumHeight(320)
        self.results.itemActivated.connect(self._activate_item)
        layout.addWidget(self.results)

        hint = QLabel("↑↓ gezin · Enter çalıştır · Esc kapat", self)
        hint.setObjectName("paletteHint")
        layout.addWidget(hint)

        self._filter_items("")
        self.search_edit.setFocus()

    def _filter_items(self, query: str):
        needle = (query or "").strip().casefold()
        self.results.clear()
        for label, shortcut, callback in self._entries:
            if needle and needle not in label.casefold() and needle not in shortcut.casefold():
                continue
            text = f"{label}    [{shortcut}]" if shortcut else label
            item = QListWidgetItem(text)
            item.setData(Qt.ItemDataRole.UserRole, callback)
            self.results.addItem(item)
        if self.results.count() > 0:
            self.results.setCurrentRow(0)

    def _activate_item(self, item: QListWidgetItem | None):
        if item is None:
            return
        self.selected_callback = item.data(Qt.ItemDataRole.UserRole)
        self.accept()

    def eventFilter(self, obj, event):
        if obj is self.search_edit and event.type() == QEvent.Type.KeyPress:
            key = event.key()
            if key == Qt.Key.Key_Down and self.results.count() > 0:
                self.results.setCurrentRow((self.results.currentRow() + 1) % self.results.count())
                return True
            if key == Qt.Key.Key_Up and self.results.count() > 0:
                self.results.setCurrentRow((self.results.currentRow() - 1) % self.results.count())
                return True
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self._activate_item(self.results.currentItem())
                return True
            if key == Qt.Key.Key_Escape:
                self.reject()
                return True
        return super().eventFilter(obj, event)
class BrowserFeatures:
    """Additional browser controls for the main window."""
    def setup_features(self):
        self.feature_bar = QWidget(self)
        row = QHBoxLayout(self.feature_bar)
        self.find_edit = QLineEdit()
        self.find_edit.setPlaceholderText("Sayfada bul")
        row.addWidget(self.find_edit)
        self.find_count = QLabel("0 / 0")
        row.addWidget(self.find_count)
        for label, callback in [("↑", lambda: self.find_step(True)),
                                ("↓", lambda: self.find_step(False)),
                                ("×", self.close_find)]:
            button = QPushButton(label)
            button.clicked.connect(callback)
            row.addWidget(button)
        self.tabs._layout.insertWidget(2, self.feature_bar)
        self.feature_bar.hide()
        self.find_edit.textChanged.connect(lambda _: self.find_step(False))
        self.find_edit.returnPressed.connect(lambda: self.find_step(False))
        self.feature_actions = {}
        commands = [
            ("Dosya aç", "Ctrl+O", self.open_html),
            ("Sayfada bul", "Ctrl+F", self.show_find),
            ("Komut menüsü", "Ctrl+K", self.command_menu),
            ("Okuma modu", "", self.reading_mode),
            ("Tema galerisi", "", self.theme_gallery),
            ("Eklenti mağazası", "", self.extension_catalog),
            ("Sekme grubu oluştur", "", self.group_tab),
            ("Akıllı sekmeleri grupla", "", self.smart_group_tabs),
            ("Forsaken teması", "", self.forsaken_theme),
            ("Kısayolları düzenle", "", self.edit_shortcuts),
            ("Yakınlaştır", "Ctrl++", lambda: self.change_zoom(0.1)),
            ("Uzaklaştır", "Ctrl+-", lambda: self.change_zoom(-0.1)),
            ("Yakınlaştırmayı sıfırla", "Ctrl+0", lambda: self.change_zoom(0, reset=True)),
        ]
        for name, default, callback in commands:
            action = QAction(name, self)
            shortcut = str(self.settings.value("shortcuts/" + name, default))
            if shortcut:
                action.setShortcut(QKeySequence(shortcut))
            action.triggered.connect(callback)
            self.addAction(action)
            self.feature_actions[name] = action
        self._zoom_host = {}
        self._group_colors = {}
        self.tabs.tabBar().tabMoved.connect(lambda *_: self.refresh_groups())

    def load_news(self):
        from PyQt6.QtNetwork import QNetworkAccessManager, QNetworkRequest
        self.news_network = QNetworkAccessManager(self)
        request = QNetworkRequest(QUrl("https://news.google.com/rss?hl=tr&gl=TR&ceid=TR:tr"))
        request.setTransferTimeout(10000)
        reply = self.news_network.get(request)
        def finished():
            import xml.etree.ElementTree as ET
            try:
                if reply.error().value == 0:
                    root = ET.fromstring(bytes(reply.readAll()))
                    self._news_items = [
                        (item.findtext("title", ""), item.findtext("link", ""))
                        for item in root.findall("./channel/item")[:6]
                        if QUrl(item.findtext("link", "")).scheme() == "https"
                    ]
                    for index in range(self.tabs.count()):
                        tab = self.tabs.widget(index)
                        view = getattr(tab, "browser", None)
                        if view and view.title() == "Yeni sekme" and self.is_dashboard_url(view.url()):
                            self.load_dashboard(view)
            except (ET.ParseError, ValueError):
                pass
            finally:
                reply.deleteLater()
        reply.finished.connect(finished)
    def active_browser(self):
        tab = self.tabs.currentWidget()
        return tab.browser if tab else None
    def change_zoom(self, delta, reset=False):
        view = self.active_browser()
        if not view:
            return
        factor = 1.0 if reset else min(5.0, max(0.25, round(view.zoomFactor() + delta, 2)))
        view.setZoomFactor(factor)
        host = view.url().host().lower()
        if host and not self.incognito:
            self.settings.setValue("zoom/" + host, factor)
        self.status.showMessage(f"Yakınlaştırma: %{round(factor * 100)}", 2500)
    def load_dashboard(self, view):
        if getattr(self, "incognito", False):
            html_page = (
                "<!doctype html><html lang='tr'><head><meta charset='utf-8'>"
                "<title>Gizli Sekme</title>"
                "<style>"
                "body{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;"
                "background:#14161F;color:#E7EAF6;font-family:'Segoe UI',system-ui,sans-serif;}"
                ".card{max-width:560px;padding:32px 36px;border-radius:16px;background:#1D202C;"
                "border:1px solid #353B52;box-shadow:0 12px 32px rgba(0,0,0,.35);}"
                "h1{margin:0 0 10px;font-size:24px;color:#C4B5FD;}"
                "p{margin:0 0 14px;line-height:1.55;color:#B8C0D9;font-size:14px;}"
                "ul{margin:0;padding-left:18px;color:#9CA6C4;font-size:13px;line-height:1.7;}"
                "</style></head><body><main class='card'>"
                "<h1>Gizli Gezinti Modu</h1>"
                "<p>Artık gizli pencerede geziniyorsunuz. Bu penceredeki etkinlikler PyVoyager tarafından kaydedilmez.</p>"
                "<ul>"
                "<li>Tarama geçmişi, arama kayıtları ve site ziyaretleri saklanmaz.</li>"
                "<li>Çerezler ve site verileri yalnızca bellekte tutulur; pencere kapanınca silinir.</li>"
                "<li>İndirilen dosyalar ve yer imleri cihazınızda kalmaya devam eder.</li>"
                "</ul></main></body></html>"
            )
            view.setHtml(html_page, QUrl("about:blank"))
            return
        if getattr(self, "theme", "") == "spectre":
            from ..core.spectre import build_spectre_dashboard_html, resolve_spectre_phase
            from datetime import date as _date
            started = str(self.settings.value("appearance/spectre_started", ""))
            if not started:
                started = _date.today().isoformat()
                self.settings.setValue("appearance/spectre_started", started)
            phase = resolve_spectre_phase(
                str(self.settings.value("appearance/spectre_phase", "auto")),
                started,
            )
            shortcuts = self.settings.value("bookmarks", [], type=list)[:8]
            view.setHtml(
                build_spectre_dashboard_html(
                    shortcuts=shortcuts or None,
                    reduced_motion=getattr(self, "game_mode", False),
                    phase=phase,
                ),
                QUrl("about:blank"),
            )
            return
        view.setUrl(QUrl(self.homepage))

    def new_dashboard_tab(self):
        return self.add_new_tab()
    def open_html(self):
        path, _ = QFileDialog.getOpenFileName(self, "HTML dosyası aç", "", "HTML (*.html *.htm)")
        if path:
            self.add_new_tab(QUrl.fromLocalFile(path).toString())
    def show_find(self):
        self.feature_bar.show()
        self.find_edit.setFocus()
        self.find_edit.selectAll()
    def find_step(self, backward=False):
        view = self.active_browser()
        if not view:
            return
        query = self.find_edit.text()
        if hasattr(view, "page"):
            from PyQt6.QtWebEngineCore import QWebEnginePage
            flags = QWebEnginePage.FindFlag.FindBackward if backward else QWebEnginePage.FindFlag(0)
            view.page().findText(query, flags)
        elif hasattr(view, "find_text"):
            view.find_text(query, backward=backward)

    def update_find_result(self, result, view):
        if view is self.active_browser():
            self.find_count.setText(f"{result.activeMatch()} / {result.numberOfMatches()}")

    def close_find(self):
        self.feature_bar.hide()
        view = self.active_browser()
        if not view:
            return
        if hasattr(view, "page"):
            view.page().findText("")
        elif hasattr(view, "find_text"):
            view.find_text("")
    def command_menu(self):
        entries = []
        for name, action in self.feature_actions.items():
            if name == "Komut menüsü":
                continue
            entries.append((name, action.shortcut().toString(), action.trigger))
        if hasattr(self, "toggle_split_view"):
            entries.append(("Bölünmüş ekranı aç/kapat", "Ctrl+Shift+S", self.toggle_split_view))
        if hasattr(self, "toggle_side_notes"):
            entries.append(("Hızlı Notlar paneli", "Ctrl+Shift+M", self.toggle_side_notes))
        if hasattr(self, "show_qr_share"):
            entries.append(("QR kod ile paylaş", "", self.show_qr_share))
        if hasattr(self, "copy_clean_link"):
            entries.append(("Temiz bağlantıyı kopyala", "Ctrl+Shift+C", self.copy_clean_link))
        if hasattr(self, "save_page_as_pdf"):
            entries.append(("Sayfayı PDF olarak kaydet", "", self.save_page_as_pdf))
        if hasattr(self, "open_tab_switcher"):
            entries.append(("Hızlı sekme atlayıcı", "Ctrl+Shift+A", self.open_tab_switcher))
        if hasattr(self, "open_internal_page"):
            entries.append(("Yer imleri yöneticisi", "voyager://bookmarks", lambda: self.open_internal_page("voyager://bookmarks")))
        if hasattr(self, "show_shortcuts_guide"):
            entries.append(("Klavye kısayolları", "F1", self.show_shortcuts_guide))
        if hasattr(self, "toggle_game_mode"):
            entries.append(("Oyun Modunu aç/kapat", "", lambda: self.game_mode_button.toggle()))
        for i in range(self.tabs.count()):
            entries.append((f"Sekme {i+1}: {self.tabs.tabText(i)}", "", lambda i=i: self.tabs.setCurrentIndex(i)))
        dialog = CommandPaletteDialog(entries, theme=getattr(self, "theme", "dark"), parent=self)
        if self.geometry().isValid():
            geo = self.frameGeometry()
            dialog.move(
                geo.center().x() - dialog.width() // 2,
                geo.top() + 90,
            )
        if dialog.exec() == QDialog.DialogCode.Accepted and callable(dialog.selected_callback):
            dialog.selected_callback()
    def reading_mode(self):
        view = self.active_browser()
        if not view:
            return
        if not hasattr(view, "page"):
            self.status.showMessage("Okuma modu yalnızca Qt WebEngine sekmelerinde kullanılabilir.", 4000)
            return
        view.page().runJavaScript(
            "(() => {const a=document.querySelector('article, main') || document.body;"
            "return {title:document.title, text:a.innerText};})()",
            lambda data: self.open_reader(data))
    def open_reader(self, data):
        if not isinstance(data, dict):
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("Okuma modu")
        dialog.resize(720, 680)
        layout = QVBoxLayout(dialog)
        from PyQt6.QtWidgets import QTextBrowser
        reader = QTextBrowser()
        reader.setPlainText(data.get("title", "") + "\n\n" + data.get("text", ""))
        layout.addWidget(reader)
        dialog.exec()
    def theme_gallery(self):
        choice, ok = QInputDialog.getItem(self, "Tema galerisi", "Tema",
                                          ["Açık", "Koyu", "Forsaken", "Spectre Corruption (Forsaken)"], 0, False)
        if ok:
            if choice == "Spectre Corruption (Forsaken)":
                self.forsaken_theme()
            else:
                theme_map = {"Açık": "light", "Koyu": "dark", "Forsaken": "forsaken"}
                self.theme = theme_map.get(choice, "dark")
                self.settings.setValue("theme", self.theme)
                self.apply_interface_theme()

    def forsaken_theme(self):
        self.theme = "spectre"
        self.settings.setValue("theme", "spectre")
        self.apply_interface_theme()
        self.status.showMessage("Spectre Corruption (Roblox Forsaken) teması etkin", 6000)
    def extension_catalog(self):
        from pathlib import Path
        from ..core import runtime
        page = Path(runtime.APP_ASSETS_DIR) / "store" / "index.html"
        if not page.is_file():
            self.status.showMessage("Mağaza sayfası bulunamadı.", 5000)
            return
        self.add_new_tab(QUrl.fromLocalFile(str(page)).toString())

    def smart_group_tabs(self):
        """Group ungrouped tabs locally using their titles and host names."""
        import re
        topics = {
            "Yazılım": ("github", "gitlab", "stackoverflow", "python", "javascript", "code", "programlama"),
            "Oyun": ("roblox", "steam", "minecraft", "forsaken", "oyun", "gaming"),
            "Haberler": ("news", "haber", "bbc", "reuters", "gündem"),
            "Eğitim": ("wikipedia", "wikipedia.org", "ders", "lesson", "education", "udemy"),
            "Video": ("youtube", "netflix", "twitch", "video"),
            "Yapay zekâ": ("gemini", "chatgpt", "claude", "perplexity"),
        }
        count = 0
        for i in range(self.tabs.count()):
            tab = self.tabs.widget(i)
            if getattr(tab, "group_name", ""):
                continue
            url = tab.browser.url()
            words = (url.host() + " " + tab.browser.title()).casefold()
            for topic, terms in topics.items():
                if any(re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", words) for term in terms):
                    tab.group_name = topic
                    count += 1
                    break
        self.refresh_groups()
        self.status.showMessage(f"{count} sekme gruplandı.", 4000)

    def group_tab(self):
        index = self.tabs.currentIndex()
        if index < 0:
            return
        groups = sorted({getattr(self.tabs.widget(i), "group_name", "")
                         for i in range(self.tabs.count())} - {""})
        current = getattr(self.tabs.widget(index), "group_name", "")
        name, ok = QInputDialog.getItem(self, "Sekme grubu", "Grup adı (boş bırakılırsa kaldırılır)",
                                        [""] + groups, groups.index(current) + 1 if current in groups else 0, True)
        if not ok:
            return
        tab = self.tabs.widget(index)
        tab.group_name = name.strip()
        if tab.group_name and tab.group_name not in self._group_colors:
            from PyQt6.QtWidgets import QColorDialog
            color = QColorDialog.getColor(QColor("#7b61a8"), self, "Grup rengini seç")
            if color.isValid():
                self._group_colors[tab.group_name] = color.name()
        self.refresh_groups()
    def refresh_groups(self):
        palette = ["#7b61a8", "#3979a7", "#38856c", "#a46a39"]
        for i in range(self.tabs.count()):
            name = getattr(self.tabs.widget(i), "group_name", "")
            if name:
                if name not in self._group_colors:
                    self._group_colors[name] = palette[len(self._group_colors) % len(palette)]
                self.tabs.tabBar().setTabTextColor(i, QColor(self._group_colors[name]))
                self.tabs.setTabToolTip(i, "Grup: " + name)
            else:
                self.tabs.tabBar().setTabTextColor(i, QColor())
    def edit_shortcuts(self):
        name, ok = QInputDialog.getItem(self, "Kısayollar", "Komut", list(self.feature_actions), 0, False)
        if not ok:
            return
        action = self.feature_actions[name]
        shortcut, ok = QInputDialog.getText(self, "Kısayol", "Örnek Ctrl+Shift+F",
                                              text=action.shortcut().toString())
        if ok:
            action.setShortcut(QKeySequence(shortcut))
            self.settings.setValue("shortcuts/" + name, shortcut)
