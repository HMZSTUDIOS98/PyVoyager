import os
import unittest
from unittest.mock import MagicMock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QUrl
from PyQt6.QtWebEngineCore import QWebEnginePage, QWebEngineSettings, QWebEngineUrlRequestInfo
from PyQt6.QtWidgets import QApplication, QMessageBox

from pyvoyager.core.privacy import (
    SECURITY_WEB_ATTRIBUTES,
    TrackerBlocker,
    apply_security_settings,
    is_third_party_tracker,
    permission_label,
)
from pyvoyager.ui.settings_dialog import SettingsDialog
from pyvoyager.ui.tabs import BrowserTab


def _fake_info(request_url, first_party_url, resource_type=None):
    info = MagicMock()
    info.requestUrl.return_value = QUrl(request_url)
    info.firstPartyUrl.return_value = QUrl(first_party_url)
    info.resourceType.return_value = (
        QWebEngineUrlRequestInfo.ResourceType.ResourceTypeXhr
        if resource_type is None
        else resource_type
    )
    return info


class TestTrackerBlocker(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_blocks_youtube_doubleclick_xhr(self):
        blocker = TrackerBlocker(enabled=True)
        info = _fake_info(
            "https://ad.doubleclick.net/ddm/trackimp/N3329/B30042325?ase=2&nis=6",
            "https://www.youtube.com/watch?v=R7I-_74HV4I",
        )
        blocker.interceptRequest(info)
        info.block.assert_called_once_with(True)

    def test_does_not_block_youtube_media_or_lookalike_domains(self):
        for url in (
            "https://www.youtube.com/watch?v=R7I-_74HV4I",
            "https://rr1---sn-test.googlevideo.com/videoplayback?id=123",
            "https://i.ytimg.com/vi/R7I-_74HV4I/hqdefault.jpg",
            "https://www.gstatic.com/youtube/img/favicon.ico",
            "https://fonts.googleapis.com/css2?family=Roboto",
            "https://notdoubleclick.net/script.js",
            "https://doubleclick.net.example.com/pixel.js",
        ):
            with self.subTest(url=url):
                self.assertFalse(
                    is_third_party_tracker(
                        QUrl(url),
                        QUrl("https://www.youtube.com/watch?v=R7I-_74HV4I"),
                    )
                )

    def test_allows_main_frame_same_party_and_non_http_schemes(self):
        self.assertFalse(
            is_third_party_tracker(
                QUrl("https://ad.doubleclick.net/"),
                QUrl("https://www.youtube.com/"),
                QWebEngineUrlRequestInfo.ResourceType.ResourceTypeMainFrame,
            )
        )
        self.assertFalse(
            is_third_party_tracker(
                QUrl("https://stats.doubleclick.net/ping"),
                QUrl("https://doubleclick.net/"),
            )
        )
        self.assertFalse(
            is_third_party_tracker(
                QUrl("data:text/plain;base64,QQ=="),
                QUrl("https://www.youtube.com/"),
            )
        )

    def test_respects_enabled_toggle(self):
        blocker = TrackerBlocker(enabled=False)
        info = _fake_info(
            "https://ad.doubleclick.net/ddm/trackimp/x",
            "https://www.youtube.com/",
        )
        blocker.interceptRequest(info)
        info.block.assert_not_called()

        blocker.set_enabled(True)
        blocker.interceptRequest(info)
        info.block.assert_called_once_with(True)

    def test_blocks_subdomain_tracker(self):
        blocker = TrackerBlocker(enabled=True)
        info = _fake_info(
            "https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js",
            "https://example.org/article",
        )
        blocker.interceptRequest(info)
        info.block.assert_called_once_with(True)

    def test_settings_dialog_reflects_block_trackers_flag(self):
        dlg_on = SettingsDialog(
            "https://www.google.com",
            "https://www.google.com/search?q={query}",
            ".",
            True,
            "dark",
            block_trackers=True,
        )
        self.assertTrue(dlg_on.block_trackers_check.isChecked())
        dlg_off = SettingsDialog(
            "https://www.google.com",
            "https://www.google.com/search?q={query}",
            ".",
            True,
            "dark",
            block_trackers=False,
        )
        self.assertFalse(dlg_off.block_trackers_check.isChecked())


class TestBrowserSecurityHardening(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_apply_security_settings_disables_risky_web_attributes(self):
        settings = MagicMock()
        profile = MagicMock()
        profile.settings.return_value = settings
        apply_security_settings(profile)
        called = {call.args for call in settings.setAttribute.call_args_list}
        for attr in SECURITY_WEB_ATTRIBUTES:
            self.assertIn((attr, False), called)

    def test_permission_labels_cover_common_features_and_fallback(self):
        self.assertIn("kamera", permission_label(QWebEnginePage.Feature.MediaVideoCapture))
        self.assertIn("mikrofon", permission_label(QWebEnginePage.Feature.MediaAudioCapture))
        self.assertIn("konum", permission_label(QWebEnginePage.Feature.Geolocation))
        self.assertIn("bildirim", permission_label(QWebEnginePage.Feature.Notifications))
        self.assertIn("özel", permission_label(object()))

    def test_certificate_error_explicitly_rejects_certificate(self):
        dummy_tab = MagicMock(spec=BrowserTab)
        dummy_tab.window.return_value = None
        err = MagicMock()
        err.url.return_value = QUrl("https://expired.example.com/")
        err.type.return_value = "CertificateDateInvalid"
        err.isMainFrame.return_value = False
        err.description.return_value = "Sertifika süresi dolmuş."

        BrowserTab.certificate_error(dummy_tab, err)
        err.rejectCertificate.assert_called_once()

    def test_feature_permission_requested_defaults_to_deny_and_escapes_html(self):
        dummy_tab = MagicMock(spec=BrowserTab)
        page = MagicMock()
        dummy_tab.browser = MagicMock()
        dummy_tab.browser.page.return_value = page
        dummy_tab.window.return_value = None
        origin = QUrl("https://example.com/")
        feature = QWebEnginePage.Feature.Geolocation

        captured = {}

        def fake_question(parent, title, text, buttons, default_button):
            captured["default_button"] = default_button
            captured["text"] = text
            return QMessageBox.StandardButton.No

        with patch.object(QMessageBox, "question", side_effect=fake_question):
            BrowserTab.feature_permission_requested(dummy_tab, origin, feature)

        self.assertEqual(captured["default_button"], QMessageBox.StandardButton.No)
        self.assertIn("example.com", captured["text"])
        page.setFeaturePermission.assert_called_once_with(
            origin, feature, QWebEnginePage.PermissionPolicy.PermissionDeniedByUser
        )

        page.reset_mock()
        evil_origin = MagicMock()
        evil_origin.host.return_value = ""
        evil_origin.toString.return_value = "javascript:<script>alert(1)</script>"
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes) as q_mock:
            BrowserTab.feature_permission_requested(dummy_tab, evil_origin, feature)
        self.assertNotIn("<script>", q_mock.call_args.args[2])
        self.assertIn("&lt;script&gt;", q_mock.call_args.args[2])
        page.setFeaturePermission.assert_called_once_with(
            evil_origin, feature, QWebEnginePage.PermissionPolicy.PermissionGrantedByUser
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
