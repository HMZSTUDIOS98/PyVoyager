"""Google OAuth 2.0 (PKCE + local loopback) authentication for PyVoyager."""

from __future__ import annotations

import base64
import ctypes
from ctypes import wintypes
from dataclasses import dataclass
import glob
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import logging
import os
import secrets
import sys
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlparse
from urllib.request import Request, urlopen
import webbrowser

from PyQt6.QtCore import QByteArray, QRectF, QStandardPaths, Qt, QThread, pyqtSignal
from PyQt6.QtGui import QIcon, QPainter, QPainterPath, QPixmap
from PyQt6.QtSvg import QSvgRenderer

from ..core import runtime

logger = logging.getLogger(__name__)

GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
GOOGLE_REVOKE_URL = "https://oauth2.googleapis.com/revoke"
GOOGLE_SCOPES = "openid email profile"
MAX_AVATAR_BYTES = 2 * 1024 * 1024

_GOOGLE_G_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
    '<path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92'
    'c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"/>'
    '<path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77'
    'c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84'
    'C3.99 20.53 7.7 23 12 23z"/>'
    '<path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18'
    'C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z"/>'
    '<path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15'
    'C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84'
    'c.87-2.6 3.3-4.53 6.16-4.53z"/>'
    '</svg>'
)


class _DATA_BLOB(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


def protect_secret(plaintext: str) -> str:
    """Encrypt a secret string using Windows DPAPI (current user scope)."""
    if not plaintext:
        return ""
    if sys.platform != "win32":
        return "plain:" + base64.b64encode(plaintext.encode("utf-8")).decode("ascii")
    raw = plaintext.encode("utf-8")
    buf = ctypes.create_string_buffer(raw, len(raw))
    in_blob = _DATA_BLOB(len(raw), buf)
    out_blob = _DATA_BLOB()
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    if not crypt32.CryptProtectData(
        ctypes.byref(in_blob), "PyVoyager", None, None, None, 0, ctypes.byref(out_blob)
    ):
        raise OSError("Windows DPAPI CryptProtectData failed")
    try:
        protected = ctypes.string_at(out_blob.pbData, out_blob.cbData)
        return "dpapi:" + base64.b64encode(protected).decode("ascii")
    finally:
        kernel32.LocalFree(out_blob.pbData)


def unprotect_secret(stored: str) -> str:
    """Decrypt a secret previously protected with protect_secret()."""
    if not stored:
        return ""
    if stored.startswith("plain:"):
        try:
            return base64.b64decode(stored[6:]).decode("utf-8")
        except Exception:
            return ""
    if not stored.startswith("dpapi:"):
        # Legacy plaintext fallback
        return stored
    if sys.platform != "win32":
        return ""
    try:
        raw = base64.b64decode(stored[6:])
    except Exception:
        return ""
    buf = ctypes.create_string_buffer(raw, len(raw))
    in_blob = _DATA_BLOB(len(raw), buf)
    out_blob = _DATA_BLOB()
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    if not crypt32.CryptUnprotectData(
        ctypes.byref(in_blob), None, None, None, None, 0, ctypes.byref(out_blob)
    ):
        return ""
    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData).decode("utf-8")
    finally:
        kernel32.LocalFree(out_blob.pbData)


def google_logo_icon(size: int = 18) -> QIcon:
    """Render the official 4-color Google 'G' logo as a crisp QIcon."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    renderer = QSvgRenderer(QByteArray(_GOOGLE_G_SVG.encode("utf-8")))
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(painter, QRectF(0, 0, size, size))
    painter.end()
    return QIcon(pixmap)


def circular_avatar_icon(image_path: str, size: int = 28) -> QIcon | None:
    """Load an image file and crop it into a smooth circular QIcon."""
    if not image_path or not os.path.isfile(image_path):
        return None
    src = QPixmap(image_path)
    if src.isNull():
        return None
    scaled = src.scaled(
        size, size,
        Qt.AspectRatioMode.KeepAspectRatioByExpanding,
        Qt.TransformationMode.SmoothTransformation,
    )
    out = QPixmap(size, size)
    out.fill(Qt.GlobalColor.transparent)
    painter = QPainter(out)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    path = QPainterPath()
    path.addEllipse(0, 0, size, size)
    painter.setClipPath(path)
    x = (size - scaled.width()) // 2
    y = (size - scaled.height()) // 2
    painter.drawPixmap(x, y, scaled)
    painter.end()
    return QIcon(out)


@dataclass(frozen=True)
class GoogleAccount:
    sub: str
    email: str
    name: str
    picture: str = ""

    @property
    def display_name(self) -> str:
        return self.name or self.email or "Google Kullanıcısı"

    @property
    def initials(self) -> str:
        source = (self.name or self.email or "G").strip()
        parts = [p for p in source.split() if p]
        if len(parts) >= 2:
            return (parts[0][0] + parts[-1][0]).upper()
        return source[:1].upper() or "G"

    def to_dict(self) -> dict:
        return {
            "sub": self.sub,
            "email": self.email,
            "name": self.name,
            "picture": self.picture,
        }

    @classmethod
    def from_dict(cls, data: dict | None) -> "GoogleAccount | None":
        if not isinstance(data, dict) or not data.get("email"):
            return None
        return cls(
            sub=str(data.get("sub", "")),
            email=str(data.get("email", "")),
            name=str(data.get("name", "")),
            picture=str(data.get("picture", "")),
        )


def _pkce_pair() -> tuple[str, str]:
    verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode("ascii")
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return verifier, challenge


def find_client_secret_file() -> str:
    """Locate a Google Desktop OAuth client_secret_*.json file if present."""
    search_dirs = [
        os.path.join(runtime.APP_ROOT, "login"),
        os.path.join(os.path.dirname(runtime.APP_ROOT), "pyvoyager", "login"),
    ]
    meipass = getattr(sys, "_MEIPASS", "")
    if meipass:
        search_dirs.insert(0, os.path.join(meipass, "pyvoyager", "login"))
    if getattr(sys, "frozen", False):
        exe_dir = os.path.dirname(os.path.abspath(sys.executable))
        search_dirs.insert(0, os.path.join(exe_dir, "pyvoyager", "login"))
        search_dirs.insert(1, os.path.join(exe_dir, "_internal", "pyvoyager", "login"))
    local_app = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation)
    if local_app:
        search_dirs.append(os.path.join(local_app, "auth"))

    for folder in search_dirs:
        if not folder or not os.path.isdir(folder):
            continue
        matches = sorted(glob.glob(os.path.join(folder, "client_secret_*.json")))
        if matches:
            return matches[0]
    return ""


def load_oauth_client_config(secret_path: str = "") -> dict:
    path = secret_path or find_client_secret_file()
    if not path or not os.path.isfile(path):
        raise FileNotFoundError(
            "Google OAuth istemci dosyası (client_secret_*.json) bulunamadı."
        )
    with open(path, "r", encoding="utf-8") as handle:
        raw = json.load(handle)
    section = raw.get("installed") or raw.get("web") or {}
    client_id = str(section.get("client_id", "")).strip()
    client_secret = str(section.get("client_secret", "")).strip()
    auth_uri = str(section.get("auth_uri", "https://accounts.google.com/o/oauth2/auth")).strip()
    token_uri = str(section.get("token_uri", "https://oauth2.googleapis.com/token")).strip()
    if not client_id:
        raise ValueError("Google OAuth dosyasında client_id bulunamadı.")
    return {
        "client_id": client_id,
        "client_secret": client_secret,
        "auth_uri": auth_uri,
        "token_uri": token_uri,
    }


def _default_session_path() -> str:
    base = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation)
    if not base:
        base = os.path.join(os.path.expanduser("~"), ".pyvoyager")
    auth_dir = os.path.join(base, "auth")
    os.makedirs(auth_dir, exist_ok=True)
    return os.path.join(auth_dir, "google_session.json")


class GoogleAuthManager:
    """Manages persisted Google account state and OAuth 2.0 PKCE token exchange."""

    def __init__(self, session_path: str = "", client_secret_path: str = ""):
        self.session_path = session_path or _default_session_path()
        self.client_secret_path = client_secret_path
        self._session = self._load_session()

    def is_configured(self) -> bool:
        path = self.client_secret_path or find_client_secret_file()
        return bool(path and os.path.isfile(path))

    def _load_session(self) -> dict:
        if not os.path.isfile(self.session_path):
            return {}
        try:
            with open(self.session_path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def _save_session(self, data: dict):
        os.makedirs(os.path.dirname(self.session_path), exist_ok=True)
        with open(self.session_path, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
        self._session = dict(data)

    @property
    def account(self) -> GoogleAccount | None:
        return GoogleAccount.from_dict(self._session.get("account"))

    def is_signed_in(self) -> bool:
        return self.account is not None

    def exchange_code(
        self,
        config: dict,
        code: str,
        redirect_uri: str,
        code_verifier: str,
    ) -> GoogleAccount:
        payload = {
            "client_id": config["client_id"],
            "code": code,
            "code_verifier": code_verifier,
            "grant_type": "authorization_code",
            "redirect_uri": redirect_uri,
        }
        if config.get("client_secret"):
            payload["client_secret"] = config["client_secret"]

        req = Request(
            config["token_uri"],
            data=urlencode(payload).encode("utf-8"),
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            method="POST",
        )
        with urlopen(req, timeout=15) as resp:
            token_data = json.loads(resp.read().decode("utf-8"))

        access_token = str(token_data.get("access_token", "")).strip()
        if not access_token:
            raise ValueError("Google erişim belirteci alınamadı.")

        profile_req = Request(
            GOOGLE_USERINFO_URL,
            headers={"Authorization": f"Bearer {access_token}"},
        )
        with urlopen(profile_req, timeout=15) as resp:
            userinfo = json.loads(resp.read().decode("utf-8"))

        account = GoogleAccount(
            sub=str(userinfo.get("sub", "")),
            email=str(userinfo.get("email", "")),
            name=str(userinfo.get("name", "") or userinfo.get("given_name", "")),
            picture=str(userinfo.get("picture", "")),
        )
        if not account.email:
            raise ValueError("Google hesap bilgisi alınamadı.")

        expires_in = int(token_data.get("expires_in", 3600) or 3600)
        self._save_session({
            "account": account.to_dict(),
            "access_token": protect_secret(access_token),
            "refresh_token": protect_secret(str(token_data.get("refresh_token", ""))),
            "expires_at": int(time.time()) + expires_in,
        })
        return account

    def get_access_token(self) -> str:
        return unprotect_secret(str(self._session.get("access_token", "")))

    def get_refresh_token(self) -> str:
        return unprotect_secret(str(self._session.get("refresh_token", "")))

    def is_token_expired(self, skew_seconds: int = 60) -> bool:
        expires_at = int(self._session.get("expires_at", 0) or 0)
        return expires_at <= int(time.time()) + skew_seconds

    def refresh_access_token(self) -> bool:
        """Silently refresh the access token using the persisted refresh token."""
        refresh_token = self.get_refresh_token()
        if not refresh_token:
            return False
        config = load_oauth_client_config(self.client_secret_path)
        payload = {
            "client_id": config["client_id"],
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        }
        if config.get("client_secret"):
            payload["client_secret"] = config["client_secret"]
        req = Request(
            config["token_uri"],
            data=urlencode(payload).encode("utf-8"),
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            method="POST",
        )
        with urlopen(req, timeout=15) as resp:
            token_data = json.loads(resp.read().decode("utf-8"))
        new_access = str(token_data.get("access_token", "")).strip()
        if not new_access:
            return False
        expires_in = int(token_data.get("expires_in", 3600) or 3600)
        updated = dict(self._session)
        updated["access_token"] = protect_secret(new_access)
        if token_data.get("refresh_token"):
            updated["refresh_token"] = protect_secret(str(token_data["refresh_token"]))
        updated["expires_at"] = int(time.time()) + expires_in
        self._save_session(updated)
        return True

    def avatar_cache_path(self) -> str:
        account = self.account
        if account is None or not account.sub:
            return ""
        digest = hashlib.sha256(account.sub.encode("utf-8")).hexdigest()[:16]
        return os.path.join(os.path.dirname(self.session_path), f"avatar_{digest}.img")

    def sign_out(self):
        token = self.get_access_token().strip()
        avatar_path = self.avatar_cache_path()
        if token:
            try:
                req = Request(
                    GOOGLE_REVOKE_URL,
                    data=urlencode({"token": token}).encode("utf-8"),
                    headers={"Content-Type": "application/x-www-form-urlencoded"},
                    method="POST",
                )
                urlopen(req, timeout=5).close()
            except Exception:
                pass
        self._session = {}
        for path in (self.session_path, avatar_path):
            try:
                if path and os.path.isfile(path):
                    os.remove(path)
            except OSError:
                pass


class AvatarFetchWorker(QThread):
    """Download and cache a signed-in Google user's profile avatar off the UI thread."""

    avatar_ready = pyqtSignal(str)

    def __init__(self, url: str, target_path: str, parent=None):
        super().__init__(parent)
        self.url = url
        self.target_path = target_path

    def run(self):
        parsed = urlparse(self.url or "")
        if parsed.scheme.lower() != "https" or not parsed.netloc:
            return
        try:
            req = Request(self.url, headers={"User-Agent": f"PyVoyager/{runtime.APP_VERSION}"})
            with urlopen(req, timeout=10) as resp:
                data = resp.read(MAX_AVATAR_BYTES + 1)
            if not data or len(data) > MAX_AVATAR_BYTES:
                return
            os.makedirs(os.path.dirname(self.target_path), exist_ok=True)
            tmp_path = self.target_path + ".part"
            with open(tmp_path, "wb") as handle:
                handle.write(data)
            os.replace(tmp_path, self.target_path)
            self.avatar_ready.emit(self.target_path)
        except Exception as exc:
            logger.debug("Google profil fotoğrafı indirilemedi: %s", exc)


class GoogleSignInWorker(QThread):
    """Runs an interactive loopback OAuth 2.0 PKCE sign-in off the UI thread."""

    signed_in = pyqtSignal(object)
    failed = pyqtSignal(str)
    open_url_requested = pyqtSignal(str)

    def __init__(self, manager: GoogleAuthManager, use_internal_tab: bool = True, parent=None):
        super().__init__(parent)
        self.manager = manager
        self.use_internal_tab = use_internal_tab
        self._cancel = threading.Event()
        self._server = None

    def cancel(self):
        self._cancel.set()
        server = self._server
        if server is not None:
            try:
                server.shutdown()
            except Exception:
                pass

    def run(self):
        try:
            config = load_oauth_client_config(self.manager.client_secret_path)
        except Exception as exc:
            self.failed.emit(str(exc))
            return

        verifier, challenge = _pkce_pair()
        expected_state = secrets.token_urlsafe(24)
        result = {"code": "", "error": ""}
        done = threading.Event()

        class _CallbackHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                parsed = urlparse(self.path)
                params = parse_qs(parsed.query)
                state = (params.get("state") or [""])[0]
                if state != expected_state:
                    result["error"] = "Güvenlik doğrulaması (state) eşleşmedi."
                elif "error" in params:
                    result["error"] = f"Google girişi iptal edildi ({params['error'][0]})."
                elif "code" in params:
                    result["code"] = params["code"][0]
                else:
                    result["error"] = "Yetkilendirme kodu alınamadı."

                body = (
                    "<!doctype html><html lang='tr'><head><meta charset='utf-8'>"
                    "<title>PyVoyager Giriş</title>"
                    "<style>body{font-family:'Segoe UI',sans-serif;background:#101925;color:#E7F0FC;"
                    "display:flex;align-items:center;justify-content:center;min-height:100vh;margin:0;}"
                    ".box{background:#192638;border:1px solid #354960;padding:28px 34px;border-radius:14px;"
                    "text-align:center;max-width:420px;}h2{margin:0 0 8px;color:#72D8C5;}</style></head>"
                    "<body><div class='box'><h2>PyVoyager</h2>"
                    "<p>Giriş yanıtı alındı. Bu sekmeyi kapatabilirsiniz.</p></div></body></html>"
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                done.set()

            def log_message(self, format, *args):
                return

        try:
            server = HTTPServer(("127.0.0.1", 0), _CallbackHandler)
            server.timeout = 0.5
            self._server = server
            port = server.server_address[1]
            redirect_uri = f"http://127.0.0.1:{port}/callback"

            auth_params = urlencode({
                "client_id": config["client_id"],
                "redirect_uri": redirect_uri,
                "response_type": "code",
                "scope": GOOGLE_SCOPES,
                "state": expected_state,
                "code_challenge": challenge,
                "code_challenge_method": "S256",
                "access_type": "offline",
                "prompt": "select_account",
            })
            auth_url = f"{config['auth_uri']}?{auth_params}"
            if self.use_internal_tab:
                self.open_url_requested.emit(auth_url)
            else:
                webbrowser.open(auth_url)

            deadline = time.monotonic() + 180.0
            while not done.is_set() and not self._cancel.is_set() and time.monotonic() < deadline:
                server.handle_request()
        except Exception as exc:
            self.failed.emit(f"Yerel giriş sunucusu başlatılamadı: {exc}")
            return
        finally:
            if self._server is not None:
                try:
                    self._server.server_close()
                except Exception:
                    pass
                self._server = None

        if self._cancel.is_set():
            return
        if not done.is_set():
            self.failed.emit("Google ile giriş zaman aşımına uğradı.")
            return
        if result["error"]:
            self.failed.emit(result["error"])
            return

        try:
            account = self.manager.exchange_code(
                config=config,
                code=result["code"],
                redirect_uri=redirect_uri,
                code_verifier=verifier,
            )
            self.signed_in.emit(account)
        except (HTTPError, URLError, ValueError, OSError) as exc:
            logger.warning("Google OAuth token exchange failed: %s", exc)
            self.failed.emit(f"Google oturumu doğrulanamadı: {exc}")
