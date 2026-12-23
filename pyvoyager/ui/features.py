from PyQt6.QtCore import QDate, Qt, QUrl
from PyQt6.QtGui import QAction, QColor, QKeySequence, QShortcut
from PyQt6.QtWidgets import (QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout,
    QInputDialog, QLabel, QLineEdit, QListWidget, QPushButton, QVBoxLayout, QWidget)
import html
import json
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
        from PyQt6.QtCore import QTimer
        self.collab_timer = QTimer(self)
        self.collab_timer.timeout.connect(self.refresh_collab)
        self.collab_timer.start(60000)
        QTimer.singleShot(0, self.refresh_collab)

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
                        view = self.tabs.widget(index).browser
                        if view.title() == "Yeni sekme" and self.is_dashboard_url(view.url()):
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
        from PyQt6.QtWebEngineCore import QWebEnginePage
        flags = QWebEnginePage.FindFlag.FindBackward if backward else QWebEnginePage.FindFlag(0)
        view.page().findText(self.find_edit.text(), flags)

    def update_find_result(self, result, view):
        if view is self.active_browser():
            self.find_count.setText(f"{result.activeMatch()} / {result.numberOfMatches()}")

    def close_find(self):
        self.feature_bar.hide()
        view = self.active_browser()
        if view:
            view.page().findText("")
    def command_menu(self):
        choices = {name: action.trigger for name, action in self.feature_actions.items()
                   if name != "Komut menüsü"}
        for i in range(self.tabs.count()):
            choices[f"Sekme {i+1}: {self.tabs.tabText(i)}"] = lambda i=i: self.tabs.setCurrentIndex(i)
        name, ok = QInputDialog.getItem(self, "Komut menüsü", "Komut veya sekme", list(choices), 0, True)
        if ok and name in choices:
            choices[name]()
    def reading_mode(self):
        view = self.active_browser()
        if not view:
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
                                          ["Açık", "Koyu", "Forsaken Spectre"], 0, False)
        if ok:
            if choice == "Forsaken Spectre":
                self.forsaken_theme()
            else:
                self.settings.setValue("collab/enabled", False)
                self._collab_applied = False
                self.theme = "light" if choice == "Açık" else "dark"
                self.settings.setValue("theme", self.theme)
                self.apply_interface_theme()
    def refresh_collab(self):
        from datetime import date, timedelta
        enabled = self.settings.value("collab/enabled", False, type=bool)
        saved = str(self.settings.value("collab/anniversary", ""))
        today = date.today()
        active = False
        for year in (today.year - 1, today.year):
            try:
                start = date.fromisoformat(f"{year}-{saved}")
                active |= start <= today < start + timedelta(days=30)
            except ValueError:
                pass
        if enabled and active:
            self.apply_collab_colors()
        elif getattr(self, "_collab_applied", False):
            self._collab_applied = False
            self.apply_interface_theme()

    def apply_collab_colors(self):
        self._collab_applied = True
        self.setStyleSheet(self.styleSheet() + " QToolBar { background: #30203f; }")

    def forsaken_theme(self):
        from datetime import date, timedelta
        today = date.today()
        saved = str(self.settings.value("collab/anniversary", ""))
        if not saved:
            value, ok = QInputDialog.getText(self, "Forsaken Spectre Corruption",
                                             "Yıl dönümü (AA-GG)", text=today.strftime("%m-%d"))
            if not ok:
                return
            try:
                date.fromisoformat("2000-" + value)
            except ValueError:
                self.status.showMessage("Geçersiz tarih", 4000)
                return
            saved = value
            self.settings.setValue("collab/anniversary", saved)
        starts = []
        for year in (today.year - 1, today.year):
            try:
                starts.append(date.fromisoformat(f"{year}-{saved}"))
            except ValueError:
                pass
        if not any(start <= today < start + timedelta(days=30) for start in starts):
            self.status.showMessage("Yıl dönümü teması henüz etkin değil.", 5000)
            return
        self.settings.setValue("collab/enabled", True)
        self.theme = "dark"
        self.apply_interface_theme()
        self.apply_collab_colors()
        self.status.showMessage("Forsaken Spectre Corruption teması etkin", 6000)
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
