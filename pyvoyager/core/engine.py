"""Browser engine abstraction and Microsoft Edge WebView2 runtime detection."""

from dataclasses import dataclass
import os
import shutil
import sys

from . import runtime

WEBVIEW2_CLIENT_GUID = "{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
ENGINE_QT = "qt"
ENGINE_WEBVIEW2 = "webview2"


@dataclass(frozen=True)
class WebView2RuntimeInfo:
    installed: bool
    version: str = ""
    loader_path: str = ""

    @property
    def ready_for_embedding(self) -> bool:
        return bool(self.installed and self.loader_path)


@dataclass(frozen=True)
class BrowserEngineStatus:
    preferred: str
    active: str
    qt_chromium_version: str
    webview2: WebView2RuntimeInfo
    fallback_reason: str = ""


def _read_registry_pv(root, subkey):
    if sys.platform != "win32":
        return ""
    try:
        import winreg

        with winreg.OpenKey(root, subkey) as key:
            value, _ = winreg.QueryValueEx(key, "pv")
            return str(value).strip()
    except OSError:
        return ""


def detect_webview2_runtime() -> WebView2RuntimeInfo:
    """Detect installed Microsoft Edge WebView2 Runtime and WebView2Loader.dll."""
    version = ""
    if sys.platform == "win32":
        import winreg

        candidates = (
            (winreg.HKEY_LOCAL_MACHINE, rf"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{WEBVIEW2_CLIENT_GUID}"),
            (winreg.HKEY_LOCAL_MACHINE, rf"SOFTWARE\Microsoft\EdgeUpdate\Clients\{WEBVIEW2_CLIENT_GUID}"),
            (winreg.HKEY_CURRENT_USER, rf"Software\Microsoft\EdgeUpdate\Clients\{WEBVIEW2_CLIENT_GUID}"),
        )
        for root, subkey in candidates:
            version = _read_registry_pv(root, subkey)
            if version:
                break

    loader_path = find_webview2_loader()
    return WebView2RuntimeInfo(
        installed=bool(version),
        version=version,
        loader_path=loader_path,
    )


def find_webview2_loader() -> str:
    """Locate WebView2Loader.dll if bundled with the app or on PATH."""
    if sys.platform != "win32":
        return ""
    search_dirs = [
        runtime.APP_ROOT,
        os.path.join(runtime.APP_ROOT, "bin"),
        os.path.dirname(runtime.APP_ROOT),
    ]
    meipass = getattr(sys, "_MEIPASS", "")
    if meipass:
        search_dirs.insert(0, meipass)
    for folder in search_dirs:
        candidate = os.path.join(folder, "WebView2Loader.dll")
        if os.path.isfile(candidate):
            return candidate
    return shutil.which("WebView2Loader.dll") or ""


def get_qt_chromium_version() -> str:
    try:
        from PyQt6.QtWebEngineCore import qWebEngineChromiumVersion

        return str(qWebEngineChromiumVersion())
    except Exception:
        return ""


def resolve_engine_status(preferred: str = ENGINE_QT) -> BrowserEngineStatus:
    """Resolve the active browser engine, falling back safely to Qt WebEngine."""
    normalized = ENGINE_WEBVIEW2 if preferred == ENGINE_WEBVIEW2 else ENGINE_QT
    wv2 = detect_webview2_runtime()
    qt_ver = get_qt_chromium_version()
    if normalized == ENGINE_WEBVIEW2:
        if not wv2.installed:
            return BrowserEngineStatus(
                preferred=normalized,
                active=ENGINE_QT,
                qt_chromium_version=qt_ver,
                webview2=wv2,
                fallback_reason="Sistemde Microsoft Edge WebView2 Runtime bulunamadı.",
            )
        if not wv2.loader_path:
            return BrowserEngineStatus(
                preferred=normalized,
                active=ENGINE_QT,
                qt_chromium_version=qt_ver,
                webview2=wv2,
                fallback_reason="WebView2Loader.dll bulunamadığı için Qt WebEngine kullanılıyor.",
            )
        return BrowserEngineStatus(
            preferred=normalized,
            active=ENGINE_WEBVIEW2,
            qt_chromium_version=qt_ver,
            webview2=wv2,
        )
    return BrowserEngineStatus(
        preferred=normalized,
        active=ENGINE_QT,
        qt_chromium_version=qt_ver,
        webview2=wv2,
    )
