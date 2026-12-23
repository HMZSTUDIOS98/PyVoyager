"""Browser security settings, site permission labels, and tracker blocking."""

from PyQt6.QtWebEngineCore import (
    QWebEnginePage,
    QWebEngineSettings,
    QWebEngineUrlRequestInfo,
    QWebEngineUrlRequestInterceptor,
)

SECURITY_WEB_ATTRIBUTES = (
    QWebEngineSettings.WebAttribute.AllowRunningInsecureContent,
    QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls,
    QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls,
    QWebEngineSettings.WebAttribute.JavascriptCanAccessClipboard,
)

PERMISSION_LABELS = {
    QWebEnginePage.Feature.Notifications: "bildirim gönderme",
    QWebEnginePage.Feature.Geolocation: "konum bilgisine erişme",
    QWebEnginePage.Feature.MediaAudioCapture: "mikrofonu kullanma",
    QWebEnginePage.Feature.MediaVideoCapture: "kamerayı kullanma",
    QWebEnginePage.Feature.MediaAudioVideoCapture: "kamera ve mikrofonu kullanma",
    QWebEnginePage.Feature.DesktopVideoCapture: "ekran görüntüsü paylaşma",
    QWebEnginePage.Feature.DesktopAudioVideoCapture: "ekran ve sistem sesini paylaşma",
    QWebEnginePage.Feature.MouseLock: "fare imlecini kilitleme",
    QWebEnginePage.Feature.ClipboardReadWrite: "panoya erişme (okuma/yazma)",
    QWebEnginePage.Feature.LocalFontsAccess: "yerel yazı tiplerine erişme",
}


def apply_security_settings(profile):
    """Apply strict security defaults to a Qt WebEngine profile."""
    settings = profile.settings()
    for attribute in SECURITY_WEB_ATTRIBUTES:
        settings.setAttribute(attribute, False)
    if hasattr(QWebEngineSettings.WebAttribute, "FullScreenSupportEnabled"):
        settings.setAttribute(
            QWebEngineSettings.WebAttribute.FullScreenSupportEnabled,
            True,
        )


def permission_label(feature):
    """Return a clear Turkish label for a Qt WebEngine site permission feature."""
    return PERMISSION_LABELS.get(feature, "özel bir tarayıcı izni kullanma")

BLOCKED_TRACKER_DOMAINS = frozenset({
    "adnxs.com",
    "adservice.google.com",
    "advertising.com",
    "analytics.tiktok.com",
    "clarity.ms",
    "criteo.com",
    "criteo.net",
    "doubleclick.net",
    "google-analytics.com",
    "googleadservices.com",
    "googlesyndication.com",
    "googletagmanager.com",
    "hotjar.com",
    "outbrain.com",
    "pubmatic.com",
    "quantserve.com",
    "rubiconproject.com",
    "scorecardresearch.com",
    "taboola.com",
})


def _normalize_host(url):
    return (url.host() or "").rstrip(".").lower()


def _matches_domain(host, domain):
    return host == domain or host.endswith("." + domain)


def is_third_party_tracker(request_url, first_party_url, resource_type=None):
    """Return True when a request targets a known third-party ad/tracker domain."""
    if resource_type == QWebEngineUrlRequestInfo.ResourceType.ResourceTypeMainFrame:
        return False
    if request_url.scheme().lower() not in ("http", "https"):
        return False
    req_host = _normalize_host(request_url)
    first_host = _normalize_host(first_party_url)
    if not req_host or not first_host:
        return False
    for domain in BLOCKED_TRACKER_DOMAINS:
        if _matches_domain(req_host, domain):
            # Do not block if the user is directly browsing that domain itself.
            return not _matches_domain(first_host, domain)
    return False


class TrackerBlocker(QWebEngineUrlRequestInterceptor):
    """Block known third-party ad/tracker requests before they hit the network."""

    def __init__(self, enabled=True, parent=None):
        super().__init__(parent)
        self._enabled = bool(enabled)

    @property
    def enabled(self):
        return self._enabled

    def set_enabled(self, enabled):
        self._enabled = bool(enabled)

    def interceptRequest(self, info):
        if not self._enabled:
            return
        if is_third_party_tracker(
            info.requestUrl(),
            info.firstPartyUrl(),
            info.resourceType(),
        ):
            info.block(True)
