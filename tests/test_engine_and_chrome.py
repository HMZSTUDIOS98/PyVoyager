import os
import unittest
from unittest.mock import MagicMock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QMetaMethod, QUrl, Qt
from PyQt6.QtGui import QKeySequence
from PyQt6.QtWebEngineCore import QWebEnginePage, QWebEngineSettings
from PyQt6.QtWidgets import QApplication, QWidget

from pyvoyager.core import default_browser, engine
from pyvoyager.core.privacy import apply_security_settings
from pyvoyager.core.webview2 import WebView2Host
from pyvoyager.ui.settings_dialog import SettingsDialog
from pyvoyager.ui.tabs import BrowserTab, VoyagerTabWidget
from pyvoyager.ui.window import PyVoyager


class TestEngineAbstractionAndWebView2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_detect_webview2_runtime_reads_installed_runtime(self):
        info = engine.detect_webview2_runtime()
        self.assertIsInstance(info, engine.WebView2RuntimeInfo)
        if os.name == "nt":
            # Edge WebView2 Runtime is installed on this Windows host.
            self.assertTrue(info.installed)
            self.assertTrue(bool(info.version))

    def test_resolve_engine_status_fallbacks(self):
        with patch(
            "pyvoyager.core.engine.detect_webview2_runtime",
            return_value=engine.WebView2RuntimeInfo(installed=False, version="", loader_path=""),
        ):
            status = engine.resolve_engine_status(engine.ENGINE_WEBVIEW2)
        self.assertEqual(status.active, engine.ENGINE_QT)
        self.assertIn("Runtime", status.fallback_reason)

        with patch(
            "pyvoyager.core.engine.detect_webview2_runtime",
            return_value=engine.WebView2RuntimeInfo(installed=True, version="159.0", loader_path=""),
        ):
            status = engine.resolve_engine_status(engine.ENGINE_WEBVIEW2)
        self.assertEqual(status.active, engine.ENGINE_QT)
        self.assertIn("WebView2Loader.dll", status.fallback_reason)

        with patch(
            "pyvoyager.core.engine.detect_webview2_runtime",
            return_value=engine.WebView2RuntimeInfo(
                installed=True, version="159.0", loader_path="C:/app/WebView2Loader.dll"
            ),
        ):
            status = engine.resolve_engine_status(engine.ENGINE_WEBVIEW2)
        self.assertEqual(status.active, engine.ENGINE_WEBVIEW2)
        self.assertEqual(status.fallback_reason, "")

    def test_webview2_host_signals_unavailable_without_loader(self):
        host = WebView2Host("https://www.google.com")
        errors = []
        host.backend_unavailable.connect(errors.append)
        with patch("pyvoyager.core.webview2.find_webview2_loader", return_value=""):
            self.assertFalse(host.is_available())
            self.assertIsNone(host.load_loader())
        self.assertEqual(len(errors), 1)
        self.assertIn("WebView2Loader.dll", errors[0])

        urls = []
        host.urlChanged.connect(urls.append)
        host.setUrl(QUrl("https://example.com"))
        self.assertEqual(host.url().toString(), "https://example.com")
        self.assertEqual(len(urls), 1)


class TestChromeExperienceFeatures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_apply_security_settings_enables_fullscreen(self):
        settings = MagicMock()
        profile = MagicMock()
        profile.settings.return_value = settings
        apply_security_settings(profile)
        called = {call.args for call in settings.setAttribute.call_args_list}
        self.assertIn((QWebEngineSettings.WebAttribute.FullScreenSupportEnabled, True), called)

    def test_tab_widget_toggles_chrome_visibility(self):
        tabs = VoyagerTabWidget()
        toolbar = MagicMock()
        tabs._toolbar = toolbar
        tabs.set_chrome_visible(False)
        self.assertFalse(tabs._header.isVisible())
        toolbar.setVisible.assert_called_with(False)

        tabs.set_chrome_visible(True)
        self.assertFalse(tabs._header.isHidden())
        toolbar.setVisible.assert_called_with(True)

    def test_url_security_indicator_updates_tooltip(self):
        dummy = MagicMock(spec=PyVoyager)
        dummy.theme = "dark"
        dummy._url_security_action = MagicMock()
        dummy.is_dashboard_url = lambda url: PyVoyager.is_dashboard_url(dummy, url)

        PyVoyager._update_url_security_indicator(dummy, QUrl("https://www.youtube.com/watch?v=1"))
        self.assertIn("HTTPS", dummy._url_security_action.setToolTip.call_args.args[0])

        PyVoyager._update_url_security_indicator(dummy, QUrl("http://example.com/"))
        self.assertIn("HTTP", dummy._url_security_action.setToolTip.call_args.args[0])

        PyVoyager._update_url_security_indicator(dummy, QUrl("about:blank"))
        self.assertIn("Yeni sekme", dummy._url_security_action.setToolTip.call_args.args[0])

        PyVoyager._update_url_security_indicator(dummy, QUrl("file:///C:/test.html"))
        self.assertIn("Yerel", dummy._url_security_action.setToolTip.call_args.args[0])

    def test_fullscreen_request_and_exit(self):
        dummy = MagicMock(spec=PyVoyager)
        dummy._fullscreen_tab = None
        dummy._pre_fullscreen_maximized = False
        dummy.isMaximized.return_value = False
        dummy.isFullScreen.return_value = True
        dummy.tabs = MagicMock()
        dummy.status = MagicMock()
        dummy.downloads_panel = MagicMock()
        dummy.update_notice = MagicMock()
        dummy.exit_fullscreen = lambda: PyVoyager.exit_fullscreen(dummy)

        tab = MagicMock()
        tab.browser = MagicMock()
        tab.browser.page.return_value = MagicMock()

        req_on = MagicMock()
        req_on.toggleOn.return_value = True
        PyVoyager.handle_fullscreen_request(dummy, req_on, tab)
        req_on.accept.assert_called_once()
        dummy.tabs.set_chrome_visible.assert_called_with(False)
        dummy.showFullScreen.assert_called_once()

        req_off = MagicMock()
        req_off.toggleOn.return_value = False
        PyVoyager.handle_fullscreen_request(dummy, req_off, tab)
        req_off.accept.assert_called_once()
        tab.browser.page.return_value.triggerAction.assert_called_with(QWebEnginePage.WebAction.ExitFullScreen)
        dummy.tabs.set_chrome_visible.assert_called_with(True)
        dummy.status.show.assert_called_once()
        dummy.showNormal.assert_called_once()

    def test_browser_tab_fullscreen_signal_signature_matches_qwebengine(self):
        page_sig = QWebEnginePage.staticMetaObject.method(
            QWebEnginePage.staticMetaObject.indexOfSignal("fullScreenRequested(QWebEngineFullScreenRequest)")
        )
        tab_sig = BrowserTab.staticMetaObject.method(
            BrowserTab.staticMetaObject.indexOfSignal("fullscreen_requested(QWebEngineFullScreenRequest)")
        )
        self.assertTrue(page_sig.isValid())
        self.assertTrue(tab_sig.isValid())
        self.assertEqual(page_sig.parameterTypes(), tab_sig.parameterTypes())

    def test_setup_browser_shortcuts_registers_f5_f11_and_chrome_keys(self):
        host = QWidget()
        host._shortcuts = []
        host.tabs = MagicMock()
        for attr in (
            "refresh_page", "hard_refresh_page", "toggle_fullscreen",
            "focus_address_bar", "go_back", "go_forward", "navigate_home",
            "close_tab", "reopen_last_tab", "open_new_window",
            "open_private_window", "switch_tab", "select_tab_number",
            "toggle_downloads_panel", "show_history", "save_library_entry",
            "toggle_bookmarks_bar", "save_page", "print_page",
            "view_page_source", "toggle_devtools", "clear_browsing_data",
            "open_settings", "toggle_split_view", "toggle_side_notes",
            "toggle_current_tab_audio", "open_tab_switcher",
            "copy_clean_link", "show_shortcuts_guide",
        ):
            setattr(host, attr, MagicMock())

        PyVoyager.setup_browser_shortcuts(host)
        keys = {s.key().toString() for s in host._shortcuts}
        for expected in (
            "F5", "Ctrl+R", "Ctrl+F5", "Ctrl+Shift+R", "F11",
            "Ctrl+L", "Alt+D", "F6", "Alt+Left", "Alt+Right", "Alt+Home",
            "Ctrl+W", "Ctrl+F4", "Ctrl+Shift+T", "Ctrl+N", "Ctrl+Shift+N",
            "Ctrl+Tab", "Ctrl+PgDown", "Ctrl+Shift+Tab", "Ctrl+PgUp",
            "Ctrl+1", "Ctrl+9", "Ctrl+J", "Ctrl+H", "Ctrl+D",
            "Ctrl+Shift+B", "Ctrl+S", "Ctrl+P", "Ctrl+U",
            "F12", "Ctrl+Shift+I", "Ctrl+Shift+Del", "Ctrl+,",
        ):
            self.assertIn(expected, keys)

    def test_handle_escape_order_fullscreen_find_stop(self):
        dummy = MagicMock(spec=PyVoyager)
        dummy._fullscreen_tab = None
        dummy.isFullScreen.return_value = True
        dummy.feature_bar = MagicMock()
        dummy.feature_bar.isVisible.return_value = True
        tab = MagicMock()
        dummy.tabs = MagicMock()
        dummy.tabs.currentWidget.return_value = tab

        PyVoyager.handle_escape(dummy)
        dummy.exit_fullscreen.assert_called_once()
        dummy.close_find.assert_not_called()

        dummy.isFullScreen.return_value = False
        PyVoyager.handle_escape(dummy)
        dummy.close_find.assert_called_once()
        tab.browser.stop.assert_not_called()

        dummy.feature_bar.isVisible.return_value = False
        PyVoyager.handle_escape(dummy)
        tab.browser.stop.assert_called_once()

    def test_toggle_fullscreen_and_tab_navigation_helpers(self):
        dummy = MagicMock(spec=PyVoyager)
        dummy._fullscreen_tab = None
        dummy._pre_fullscreen_maximized = False
        dummy.isFullScreen.return_value = False
        dummy.isMaximized.return_value = False
        dummy.tabs = MagicMock()
        dummy.status = MagicMock()
        dummy.downloads_panel = MagicMock()
        dummy.update_notice = MagicMock()
        dummy.exit_fullscreen = MagicMock()

        PyVoyager.toggle_fullscreen(dummy)
        dummy.tabs.set_chrome_visible.assert_called_with(False)
        dummy.showFullScreen.assert_called_once()

        dummy.isFullScreen.return_value = True
        PyVoyager.toggle_fullscreen(dummy)
        dummy.exit_fullscreen.assert_called_once()

        dummy.tabs.count.return_value = 4
        dummy.tabs.currentIndex.return_value = 3
        PyVoyager.switch_tab(dummy, 1)
        dummy.tabs.setCurrentIndex.assert_called_with(0)

        PyVoyager.select_tab_number(dummy, 9)
        dummy.tabs.setCurrentIndex.assert_called_with(3)
        PyVoyager.select_tab_number(dummy, 2)
        dummy.tabs.setCurrentIndex.assert_called_with(1)

    def test_default_browser_detection_and_command(self):
        cmd = default_browser.build_launch_command()
        self.assertIn("%1", cmd)

        mock_key = MagicMock()
        mock_key.__enter__.return_value = mock_key
        with patch("winreg.OpenKey", return_value=mock_key):
            with patch("winreg.QueryValueEx", return_value=(default_browser.PROG_ID, 1)):
                self.assertTrue(default_browser.is_default_browser())
            with patch("winreg.QueryValueEx", return_value=("MSEdgeHTM", 1)):
                self.assertFalse(default_browser.is_default_browser())

        with patch("pyvoyager.core.default_browser.register_browser_capabilities", return_value=True) as reg_mock:
            with patch("os.startfile", create=True) as start_mock:
                self.assertTrue(default_browser.open_default_apps_settings())
        reg_mock.assert_called_once()
        start_mock.assert_called_once_with("ms-settings:defaultapps")

    def test_settings_dialog_shows_engine_selector(self):
        with patch("pyvoyager.ui.settings_dialog.is_default_browser", return_value=False):
            dlg = SettingsDialog(
                "https://www.google.com",
                "https://www.google.com/search?q={query}",
                ".",
                True,
                "dark",
                engine_backend=engine.ENGINE_WEBVIEW2,
            )
        self.assertEqual(dlg.engine_combo.currentData(), engine.ENGINE_WEBVIEW2)
        self.assertIn("Etkin motor", dlg.engine_status_label.text())
        self.assertTrue(dlg.make_default_button.isEnabled())

        with patch("pyvoyager.ui.settings_dialog.is_default_browser", return_value=True):
            dlg_def = SettingsDialog(
                "https://www.google.com",
                "https://www.google.com/search?q={query}",
                ".",
                True,
                "dark",
            )
        self.assertFalse(dlg_def.make_default_button.isEnabled())
        self.assertIn("varsayılan", dlg_def.default_browser_label.text())

    def test_bundled_webview2_loader_and_incognito_host(self):
        from pyvoyager.core.webview2 import WebView2Host

        loader = engine.find_webview2_loader()
        self.assertTrue(loader.endswith("WebView2Loader.dll"), loader)
        status = engine.resolve_engine_status(engine.ENGINE_WEBVIEW2)
        if status.webview2.installed:
            self.assertEqual(status.active, engine.ENGINE_WEBVIEW2)

        host = WebView2Host(homepage="https://example.com", incognito=True)
        temp_dir = host._temp_user_data_dir
        self.assertTrue(os.path.isdir(temp_dir))
        host.dispose()
        self.assertFalse(os.path.exists(temp_dir))

    def test_browser_tab_uses_webview2_when_requested(self):
        from pyvoyager.core.webview2 import WebView2Host

        tab = BrowserTab(homepage="https://example.com", engine=engine.ENGINE_WEBVIEW2, incognito=True)
        try:
            self.assertTrue(tab.is_webview2)
            self.assertIsInstance(tab.browser, WebView2Host)
        finally:
            tab.dispose()


if __name__ == "__main__":
    unittest.main(verbosity=2)
