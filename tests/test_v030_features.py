"""Unit tests for PyVoyager 0.3.0 features, security fixes, and bug fixes."""

import json
import os
import tempfile
import unittest
from unittest.mock import MagicMock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QUrl
from PyQt6.QtWidgets import QApplication

from pyvoyager.core import privacy, runtime, spectre
from pyvoyager.core.webview2 import WebView2DownloadAdapter, WebView2Host
from pyvoyager.login.google_auth import (
    GoogleAccount,
    GoogleAuthManager,
    _pkce_pair,
    circular_avatar_icon,
    google_logo_icon,
    load_oauth_client_config,
    protect_secret,
    unprotect_secret,
)
from pyvoyager.ui.features import CommandPaletteDialog
from pyvoyager.ui.settings_dialog import SettingsDialog
from pyvoyager.ui.tabs import BrowserTab, VoyagerTabWidget
from pyvoyager.ui.window import FloatingStatusPill, PyVoyager

_APP = QApplication.instance() or QApplication([])


class TestV030SecurityAndBugs(unittest.TestCase):
    def test_gitignore_protects_google_client_secret(self):
        gitignore_path = os.path.join(os.path.dirname(runtime.APP_ROOT), ".gitignore")
        with open(gitignore_path, "r", encoding="utf-8") as handle:
            content = handle.read()
        self.assertIn("pyvoyager/login/client_secret_*.json", content)
        self.assertIn("client_secret_*.json", content)

    def test_sanitize_download_filename_handles_invalid_and_reserved_names(self):
        self.assertEqual(PyVoyager.sanitize_download_filename("  report:2026*.pdf "), "report_2026_.pdf")
        self.assertEqual(PyVoyager.sanitize_download_filename("../../evil.exe"), "evil.exe")
        self.assertTrue(PyVoyager.sanitize_download_filename("CON.txt").startswith("download_"))
        self.assertEqual(PyVoyager.sanitize_download_filename("   "), "download")

    def test_chromium_flags_keep_phishing_detection_enabled(self):
        port = runtime.configure_remote_debugging()
        self.assertGreater(port, 0)
        flags = os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "")
        self.assertNotIn("--disable-client-side-phishing-detection", flags)

    def test_version_is_032(self):
        self.assertEqual(runtime.APP_VERSION, "0.3.2")


class TestGoogleAuth(unittest.TestCase):
    def test_pkce_and_account_model(self):
        verifier, challenge = _pkce_pair()
        self.assertGreaterEqual(len(verifier), 43)
        self.assertGreaterEqual(len(challenge), 43)
        self.assertNotEqual(verifier, challenge)

        acc = GoogleAccount(sub="123", email="test@example.com", name="Hamza Yilmaz")
        self.assertEqual(acc.initials, "HY")
        self.assertEqual(GoogleAccount.from_dict(acc.to_dict()), acc)

    def test_auth_manager_persists_and_clears_session(self):
        with tempfile.TemporaryDirectory() as tmp:
            secret_file = os.path.join(tmp, "client_secret_test.json")
            with open(secret_file, "w", encoding="utf-8") as f:
                json.dump({
                    "installed": {
                        "client_id": "test-client-id",
                        "client_secret": "test-secret",
                        "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                        "token_uri": "https://oauth2.googleapis.com/token",
                    }
                }, f)
            cfg = load_oauth_client_config(secret_file)
            self.assertEqual(cfg["client_id"], "test-client-id")

            session_file = os.path.join(tmp, "session.json")
            mgr = GoogleAuthManager(session_path=session_file, client_secret_path=secret_file)
            self.assertTrue(mgr.is_configured())
            self.assertFalse(mgr.is_signed_in())

            acc = GoogleAccount(sub="42", email="u@example.com", name="Oyuncu")
            mgr._save_session({"account": acc.to_dict(), "access_token": ""})
            reloaded = GoogleAuthManager(session_path=session_file, client_secret_path=secret_file)
            self.assertTrue(reloaded.is_signed_in())
            self.assertEqual(reloaded.account.email, "u@example.com")

            reloaded.sign_out()
            self.assertFalse(reloaded.is_signed_in())
            self.assertFalse(os.path.exists(session_file))

    def test_dpapi_protection_logo_avatar_and_settings_card(self):
        raw_token = "ya29.super_secret_test_token_12345"
        protected = protect_secret(raw_token)
        self.assertNotIn(raw_token, protected)
        self.assertEqual(unprotect_secret(protected), raw_token)

        logo = google_logo_icon(18)
        self.assertFalse(logo.isNull())

        with tempfile.TemporaryDirectory() as tmp:
            img_path = os.path.join(tmp, "avatar.png")
            logo.pixmap(32, 32).save(img_path, "PNG")
            avatar = circular_avatar_icon(img_path, 26)
            self.assertIsNotNone(avatar)
            self.assertFalse(avatar.isNull())

            mgr = GoogleAuthManager(session_path=os.path.join(tmp, "s.json"))
            dlg = SettingsDialog(
                "https://www.google.com",
                "https://www.google.com/search?q={query}",
                tmp,
                True,
                "dark",
                auth_manager=mgr,
                on_google_sign_in=lambda: None,
            )
            self.assertIn("bağlı değil", dlg.account_info_label.text())
            self.assertEqual(dlg.account_action_button.text(), "Google ile giriş yap")

            acc = GoogleAccount(sub="99", email="signedin@example.com", name="Hamza")
            mgr._save_session({"account": acc.to_dict(), "access_token": ""})
            dlg_signed = SettingsDialog(
                "https://www.google.com",
                "https://www.google.com/search?q={query}",
                tmp,
                True,
                "dark",
                auth_manager=mgr,
                on_google_sign_out=lambda: None,
            )
            self.assertIn("signedin@example.com", dlg_signed.account_info_label.text())
            self.assertEqual(dlg_signed.account_action_button.text(), "Çıkış yap")


class TestSpectreCorruptionForsaken(unittest.TestCase):
    def test_spectre_dashboard_escapes_html_and_supports_reduced_motion(self):
        shortcuts = [
            {"title": "<script>alert(1)</script>", "url": "https://www.roblox.com"},
            {"title": "Bad", "url": "javascript:alert(1)"},
        ]
        html_full = spectre.build_spectre_dashboard_html(shortcuts=shortcuts, reduced_motion=False, phase=3)
        self.assertIn("FORSAKEN // WEEK 3", html_full)
        self.assertIn("entityBtn", html_full)
        self.assertIn("heatFlash", html_full)
        self.assertIn("@keyframes fogDrift", html_full)
        self.assertNotIn("<script>alert(1)</script>", html_full)
        self.assertNotIn("javascript:alert(1)", html_full)

        html_w1 = spectre.build_spectre_dashboard_html(shortcuts=shortcuts, reduced_motion=False, phase=1)
        self.assertIn("WEEK 1", html_w1)
        self.assertNotIn("entityBtn", html_w1)

        html_w4 = spectre.build_spectre_dashboard_html(shortcuts=shortcuts, reduced_motion=True, phase=4)
        self.assertIn("WEEK 4", html_w4)
        self.assertIn("skewX(-4deg)", html_w4)
        self.assertNotIn("@keyframes fogDrift", html_w4)

        from datetime import date
        self.assertEqual(spectre.resolve_spectre_phase("2"), 2)
        self.assertEqual(spectre.resolve_spectre_phase("auto", "2026-08-29", today=date(2026, 8, 29)), 1)
        self.assertEqual(spectre.resolve_spectre_phase("auto", "2026-08-29", today=date(2026, 9, 5)), 2)
        self.assertEqual(spectre.resolve_spectre_phase("auto", "2026-08-29", today=date(2026, 9, 12)), 3)
        self.assertEqual(spectre.resolve_spectre_phase("auto", "2026-08-29", today=date(2026, 9, 25)), 4)

        self.assertTrue(runtime.spectre_available())
        self.assertEqual(runtime.THEME_COLORS["spectre"]["accent"], "#E6396F")

        palettes = [spectre.spectre_theme_colors(p) for p in (1, 2, 3, 4)]
        self.assertEqual(len({p["window"] for p in palettes}), 4)
        self.assertEqual(len({p["accent"] for p in palettes}), 4)
        self.assertEqual(len({spectre.spectre_phase_spec(p)["window_title"] for p in (1, 2, 3, 4)}), 4)
        self.assertIn("border-left: 3px solid", spectre.spectre_address_bar_qss(2))
        self.assertIn("border-top: 2px solid", spectre.spectre_tabs_qss(3))
        self.assertIn("dashed", spectre.spectre_tabs_qss(4))

        from pyvoyager.ui.icons import icon as voyager_icon, spectre_phase_icon
        for p in (1, 2, 3, 4):
            banner = os.path.join(runtime.APP_ASSETS_DIR, "banners", f"spectre_week{p}_banner.svg")
            self.assertTrue(os.path.isfile(banner), banner)
            self.assertFalse(spectre_phase_icon(p).isNull())
            self.assertFalse(voyager_icon("reload", "spectre", accent=True, spectre_phase=p).isNull())

        status_html = spectre.build_spectre_status_html(phase=3)
        self.assertIn("Spectre Bozulma Günlüğü", status_html)
        self.assertIn("ETKİN", status_html)

        err_html = spectre.build_spectre_error_html("https://example.com/<script>alert(1)</script>", phase=4)
        self.assertIn("Bağlantı Spectre Tarafından Kesildi", err_html)
        self.assertNotIn("<script>alert(1)</script>", err_html)
        self.assertEqual(len({spectre.spectre_phase_spec(p)["placeholder"] for p in (1, 2, 3, 4)}), 4)


class TestPrivacyShield(unittest.TestCase):
    def test_tracker_blocker_counts_and_host_allowlist(self):
        blocker = privacy.TrackerBlocker(enabled=True)
        info = MagicMock()
        info.requestUrl.return_value = QUrl("https://ad.doubleclick.net/pixel")
        info.firstPartyUrl.return_value = QUrl("https://www.youtube.com/watch?v=1")
        info.resourceType.return_value = None

        blocker.interceptRequest(info)
        info.block.assert_called_with(True)
        self.assertEqual(blocker.blocked_count_for_host("www.youtube.com"), 1)
        self.assertEqual(blocker.total_blocked, 1)

        blocker.set_host_allowed("www.youtube.com", True)
        info.block.reset_mock()
        blocker.interceptRequest(info)
        info.block.assert_not_called()


class TestWebView2ParityAndSleep(unittest.TestCase):
    def test_webview2_pending_html_and_download_adapter(self):
        host = WebView2Host(homepage="https://example.com", incognito=True)
        try:
            host.setHtml("<h1>Gizli</h1>", QUrl("about:blank"))
            self.assertEqual(host._pending_html, "<h1>Gizli</h1>")
            host.find_text("test")
            host.print_page()

            adapter = WebView2DownloadAdapter(0, "https://example.com/a.zip", r"C:\tmp\a.zip")
            self.assertEqual(adapter.downloadFileName(), "a.zip")
            self.assertEqual(adapter.url().toString(), "https://example.com/a.zip")
            self.assertFalse(adapter.isFinished())
            adapter.cancel()
            self.assertTrue(adapter.isFinished())
        finally:
            host.dispose()

    def test_tab_sleep_and_wake_lifecycle(self):
        tab = BrowserTab(homepage="https://example.com", engine="webview2", incognito=True)
        try:
            self.assertFalse(tab.sleeping)
            self.assertTrue(tab.sleep_tab())
            self.assertTrue(tab.sleeping)
            self.assertEqual(tab.browser.url().toString(), "about:blank")
            self.assertTrue(tab.wake_tab())
            self.assertFalse(tab.sleeping)
            self.assertEqual(tab.browser.url().toString(), "https://example.com")
        finally:
            tab.dispose()

    def test_media_and_pip_dispatch_on_both_engines(self):
        qt_tab = MagicMock()
        qt_tab.browser = MagicMock()
        dummy_win = MagicMock()
        dummy_win._find_media_tab.return_value = qt_tab
        dummy_win._run_js_on_tab = lambda t, s: PyVoyager._run_js_on_tab(dummy_win, t, s)
        PyVoyager.toggle_media_playback(dummy_win)
        qt_tab.browser.page().runJavaScript.assert_called_once()
        PyVoyager.toggle_picture_in_picture(dummy_win)
        self.assertEqual(qt_tab.browser.page().runJavaScript.call_count, 2)

        wv2_tab = MagicMock()
        wv2_tab.browser = MagicMock(spec=["execute_script"])
        dummy_win._find_media_tab.return_value = wv2_tab
        PyVoyager.toggle_media_playback(dummy_win)
        wv2_tab.browser.execute_script.assert_called_once()

    def test_floating_status_pill_and_command_palette(self):
        from PyQt6.QtWidgets import QWidget

        parent = QWidget()
        parent.resize(800, 600)
        pill = FloatingStatusPill(parent)
        self.assertFalse(pill.isVisible())
        pill.show()
        self.assertFalse(pill.isVisible())
        pill.showMessage("https://example.com", 0)
        self.assertTrue(pill.isVisibleTo(parent))
        self.assertIn("example.com", pill.text())
        pill.clearMessage()
        self.assertFalse(pill.isVisible())

        called = []
        palette = CommandPaletteDialog(
            [
                ("Bölünmüş ekran", "Ctrl+Shift+S", lambda: called.append("split")),
                ("Okuma modu", "", lambda: called.append("reader")),
            ],
            theme="dark",
        )
        palette.search_edit.setText("okuma")
        self.assertEqual(palette.results.count(), 1)
        palette._activate_item(palette.results.item(0))
        self.assertTrue(callable(palette.selected_callback))
        palette.selected_callback()
        self.assertEqual(called, ["reader"])

    def test_tab_close_button_visible_only_on_active_tab(self):
        from PyQt6.QtWidgets import QWidget

        tabs = VoyagerTabWidget()
        tabs.setTabsClosable(True)
        w1, w2 = QWidget(), QWidget()
        tabs.addTab(w1, "Bir")
        tabs.addTab(w2, "İki")
        tabs.setCurrentIndex(0)
        self.assertTrue(tabs._close_buttons[w1].isVisibleTo(tabs._tab_bar))
        self.assertFalse(tabs._close_buttons[w2].isVisibleTo(tabs._tab_bar))
        tabs.setCurrentIndex(1)
        self.assertFalse(tabs._close_buttons[w1].isVisibleTo(tabs._tab_bar))
        self.assertTrue(tabs._close_buttons[w2].isVisibleTo(tabs._tab_bar))

    def test_auto_update_background_download_and_silent_install(self):
        dummy = MagicMock()
        dummy.settings.value.return_value = ""
        dummy.auto_install_updates = True
        dummy._verified_installer_path = ""
        dummy._silent_update_download = False
        dummy._update_progress = None
        asset = {"name": "PyVoyager-Setup-0.4.0.exe", "digest": "sha256:" + "a" * 64}
        release = {"tag": "v0.4.0", "url": "https://github.com/HMZSTUDIOS98/PyVoyager/releases/tag/v0.4.0", "asset": asset}

        PyVoyager.handle_update_available(dummy, release)
        self.assertTrue(dummy._silent_update_download)
        dummy.update_controller.download_setup.assert_called_once_with(asset)

        with tempfile.NamedTemporaryFile(suffix=".exe", delete=False) as tf:
            installer_path = tf.name
        try:
            PyVoyager.handle_verified_setup(dummy, installer_path)
            self.assertEqual(dummy._verified_installer_path, installer_path)
            self.assertFalse(dummy._silent_update_download)
            dummy.update_install_button.setText.assert_called_with("Şimdi kur ve yeniden başlat")

            with patch("pyvoyager.ui.window.QProcess.startDetached", return_value=(True, 1234)) as mock_start:
                self.assertTrue(PyVoyager.launch_verified_installer(dummy, silent=True, close_after=False))
            mock_start.assert_called_once_with(
                installer_path,
                ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS", "/PVUPDATE=1"],
            )
            self.assertEqual(dummy._verified_installer_path, "")
        finally:
            if os.path.exists(installer_path):
                os.remove(installer_path)

    def test_wipe_all_browsing_data_clears_cookies_storage_and_sessions(self):
        with tempfile.TemporaryDirectory() as tmp:
            wv2_dir = os.path.join(tmp, "webview2")
            ls_dir = os.path.join(tmp, "Local Storage")
            os.makedirs(wv2_dir)
            os.makedirs(ls_dir)
            cookies_file = os.path.join(tmp, "Cookies")
            with open(cookies_file, "wb") as f:
                f.write(b"cookie-data")

            dummy = MagicMock()
            dummy.profile_dir = tmp
            dummy._closed_tabs = ["https://example.com"]
            dummy.tabs.count.return_value = 1
            tab = MagicMock()
            dummy.tabs.widget.return_value = tab
            blocker = privacy.TrackerBlocker(enabled=True, allowed_hosts=["example.com"])
            blocker._total_blocked = 5
            blocker._blocked_by_host["example.com"] = 5
            dummy._tracker_blocker = blocker
            dummy._run_js_on_tab = MagicMock()

            PyVoyager.wipe_all_browsing_data(dummy)

            dummy.web_profile.cookieStore().deleteAllCookies.assert_called_once()
            dummy.web_profile.cookieStore().deleteSessionCookies.assert_called_once()
            dummy.web_profile.clearAllVisitedLinks.assert_called_once()
            dummy.web_profile.clearHttpCache.assert_called_once()
            dummy._run_js_on_tab.assert_called_once()
            dummy.auth_manager.sign_out.assert_called_once()
            dummy.refresh_profile_menu.assert_called_once()
            self.assertEqual(dummy._closed_tabs, [])
            self.assertFalse(os.path.exists(wv2_dir))
            self.assertFalse(os.path.exists(ls_dir))
            self.assertFalse(os.path.exists(cookies_file))
            self.assertEqual(blocker.total_blocked, 0)
            self.assertEqual(blocker.allowed_hosts, [])

    def test_qr_generator_side_notes_and_tab_audio_indicator(self):
        from pyvoyager.ui.quick_tools import SideNotesDock, generate_qr_matrix, render_qr_pixmap

        matrix = generate_qr_matrix("https://github.com/HMZSTUDIOS98/PyVoyager")
        self.assertGreaterEqual(len(matrix), 21)
        self.assertEqual(len(matrix), len(matrix[0]))
        # Top-left 7x7 finder border must be dark
        self.assertTrue(all(matrix[0][c] for c in range(7)))
        self.assertTrue(all(matrix[6][c] for c in range(7)))
        pm = render_qr_pixmap("https://example.com")
        self.assertFalse(pm.isNull())

        dock = SideNotesDock(incognito=True, get_active_page=lambda: ("Example", "https://example.com"))
        dock.insert_active_page_link()
        self.assertIn("https://example.com", dock.editor.toPlainText())
        dock.clear_notes()
        self.assertEqual(dock.editor.toPlainText(), "")

        tab = MagicMock()
        tab.browser.page().isAudioMuted.return_value = False
        tab.browser.page().recentlyAudible.return_value = True
        self.assertEqual(PyVoyager._tab_audio_prefix(MagicMock(), tab), "[Ses] ")
        tab.browser.page().isAudioMuted.return_value = True
        self.assertEqual(PyVoyager._tab_audio_prefix(MagicMock(), tab), "[Sessiz] ")

    def test_internal_pages_and_clean_tracking_url(self):
        from pyvoyager.ui.internal_pages import (
            DownloadsPageWidget,
            HistoryPageWidget,
            InternalPageTab,
            ShortcutsPageWidget,
            clean_tracking_url,
        )

        dirty = "https://www.youtube.com/watch?v=abc123&si=trackme&utm_source=x&fbclid=zzz"
        self.assertEqual(clean_tracking_url(dirty), "https://www.youtube.com/watch?v=abc123")
        self.assertEqual(clean_tracking_url("voyager://settings"), "voyager://settings")

        hist = HistoryPageWidget(incognito=True)
        tab = InternalPageTab("voyager://history", "Geçmiş", hist)
        self.assertEqual(tab.browser.url().toString(), "voyager://history")
        self.assertEqual(tab.browser.title(), "Geçmiş")
        self.assertFalse(tab.sleep_tab())

        dl_page = DownloadsPageWidget(".", get_downloads=lambda: [])
        self.assertIsNotNone(dl_page)
        sc_page = ShortcutsPageWidget()
        self.assertGreater(len(sc_page.SHORTCUTS), 0)

        dlg = SettingsDialog(
            "https://www.google.com",
            "https://www.google.com/search?q={query}",
            ".",
            True,
            "dark",
        )
        fired = []
        dlg.settings_changed.connect(lambda: fired.append(True))
        dlg.set_embedded_mode(True)
        self.assertFalse(dlg.button_box.isVisible())
        dlg.block_trackers_check.toggle()
        self.assertGreaterEqual(len(fired), 1)

    def test_profile_backup_roundtrip_and_no_emojis_in_window(self):
        from PyQt6.QtCore import QSettings
        from pyvoyager.ui.internal_pages import (
            BookmarksPageWidget,
            export_profile_backup,
            import_profile_backup,
        )

        with tempfile.TemporaryDirectory() as tmp:
            ini1 = os.path.join(tmp, "s1.ini")
            ini2 = os.path.join(tmp, "s2.ini")
            backup_path = os.path.join(tmp, "PyVoyager-backup.json")
            s1 = QSettings(ini1, QSettings.Format.IniFormat)
            s1.setValue("bookmarks", [
                {"title": "Roblox", "url": "https://www.roblox.com"},
                {"title": "Bad", "url": "javascript:alert(1)"},
            ])
            s1.setValue("notes/content", "Test notu")
            s1.setValue("theme", "spectre")
            s1.setValue("appearance/spectre_phase", "3")
            s1.setValue("privacy/block_trackers", True)

            payload = export_profile_backup(s1, backup_path)
            self.assertEqual(payload["schema_version"], 1)
            self.assertEqual(len(payload["bookmarks"]), 1)

            s2 = QSettings(ini2, QSettings.Format.IniFormat)
            res = import_profile_backup(s2, backup_path)
            self.assertEqual(res["bookmarks_added"], 1)
            self.assertEqual(s2.value("notes/content"), "Test notu")
            self.assertEqual(s2.value("theme"), "spectre")

        bm_page = BookmarksPageWidget()
        self.assertIsNotNone(bm_page)

        with open(os.path.join(runtime.APP_ROOT, "ui", "window.py"), encoding="utf-8") as handle:
            window_src = handle.read()
        for emoji in ("🔊", "🔇", "💤"):
            self.assertNotIn(emoji, window_src)


if __name__ == "__main__":
    unittest.main(verbosity=2)
