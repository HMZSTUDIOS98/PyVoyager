"""Browser security settings, site permission labels, and tracker blocking."""

import threading

from PyQt6.QtCore import pyqtSignal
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

    blocked_count_changed = pyqtSignal(str, int)

    def __init__(self, enabled=True, allowed_hosts=None, parent=None):
        super().__init__(parent)
        self._lock = threading.Lock()
        self._enabled = bool(enabled)
        self._allowed_hosts = {
            str(h).rstrip(".").lower() for h in (allowed_hosts or ()) if str(h).strip()
        }
        self._blocked_by_host: dict[str, int] = {}
        self._total_blocked = 0

    @property
    def enabled(self):
        return self._enabled

    def set_enabled(self, enabled):
        self._enabled = bool(enabled)

    @property
    def total_blocked(self) -> int:
        with self._lock:
            return self._total_blocked

    @property
    def allowed_hosts(self) -> list[str]:
        with self._lock:
            return sorted(self._allowed_hosts)

    def is_host_allowed(self, host: str) -> bool:
        normalized = (host or "").rstrip(".").lower()
        if not normalized:
            return False
        with self._lock:
            return normalized in self._allowed_hosts

    def set_host_allowed(self, host: str, allowed: bool):
        normalized = (host or "").rstrip(".").lower()
        if not normalized:
            return
        with self._lock:
            if allowed:
                self._allowed_hosts.add(normalized)
            else:
                self._allowed_hosts.discard(normalized)

    def blocked_count_for_host(self, host: str) -> int:
        normalized = (host or "").rstrip(".").lower()
        if not normalized:
            return 0
        with self._lock:
            return self._blocked_by_host.get(normalized, 0)

    def reset_host_count(self, host: str):
        normalized = (host or "").rstrip(".").lower()
        if not normalized:
            return
        with self._lock:
            self._blocked_by_host.pop(normalized, None)

    def interceptRequest(self, info):
        if not self._enabled:
            return
        first_party = info.firstPartyUrl()
        first_host = _normalize_host(first_party)
        if first_host and self.is_host_allowed(first_host):
            return
        if is_third_party_tracker(
            info.requestUrl(),
            first_party,
            info.resourceType(),
        ):
            info.block(True)
            with self._lock:
                self._total_blocked += 1
                count = self._blocked_by_host.get(first_host, 0) + 1
                if first_host:
                    self._blocked_by_host[first_host] = count
            self.blocked_count_changed.emit(first_host, count)
