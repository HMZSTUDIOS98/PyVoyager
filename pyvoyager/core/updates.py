"""Automatic GitHub Release checks and verified installer downloads."""

import hashlib
import json
import os
import re

from PyQt6.QtCore import QObject, QStandardPaths, QUrl, pyqtSignal
from PyQt6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest

from .updater import DEFAULT_GITHUB_REPOSITORY, is_newer_version
from .runtime import APP_VERSION


class UpdateController(QObject):
    update_available = pyqtSignal(dict)
    check_failed = pyqtSignal(str)
    download_progress = pyqtSignal(int, int)
    download_verified = pyqtSignal(str)
    download_failed = pyqtSignal(str)

    MAX_SETUP_SIZE = 300 * 1024 * 1024

    def __init__(self, parent=None):
        super().__init__(parent)
        self.network = QNetworkAccessManager(self)
        self._check_reply = None
        self._download_reply = None
        self._download_file = None
        self._download_path = ""
        self._digest = None
        self._hasher = None
        self._download_error = ""
        self._cancel_requested = False

    def check(self):
        if self._check_reply is not None or self._download_reply is not None:
            return
        repository = DEFAULT_GITHUB_REPOSITORY
        request = QNetworkRequest(QUrl(f"https://api.github.com/repos/{repository}/releases/latest"))
        request.setRawHeader(b"Accept", b"application/vnd.github+json")
        request.setRawHeader(b"User-Agent", f"PyVoyager/{APP_VERSION}".encode("ascii"))
        self._check_reply = self.network.get(request)
        self._check_reply.finished.connect(self._finish_check)

    def _finish_check(self):
        reply = self._check_reply
        self._check_reply = None
        try:
            if reply.error() != QNetworkReply.NetworkError.NoError:
                if reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute) == 404:
                    return
                self.check_failed.emit(reply.errorString())
                return
            release = json.loads(bytes(reply.readAll()))
            tag = release.get("tag_name", "").strip()
            release_url = release.get("html_url", "").strip()
            if not tag or not release_url or is_newer_version(tag, APP_VERSION) is not True:
                return
            asset = next((
                item for item in release.get("assets", [])
                if re.fullmatch(r"PyVoyager-Setup-[A-Za-z0-9.+_-]+\.exe", item.get("name", ""), re.IGNORECASE)
            ), None)
            details = {
                "tag": tag,
                "url": release_url,
                "notes": release.get("body", ""),
                "asset": asset,
            }
            self.update_available.emit(details)
        except (ValueError, TypeError, AttributeError) as error:
            self.check_failed.emit(f"GitHub sürüm bilgisi okunamadı: {error}")
        finally:
            reply.deleteLater()

    def download_setup(self, asset):
        if self._download_reply is not None:
            return
        if not isinstance(asset, dict):
            self.download_failed.emit("Sürümde kurulum dosyası bulunamadı.")
            return

        url = QUrl(asset.get("browser_download_url", ""))
        name = asset.get("name", "")
        digest = asset.get("digest", "")
        if url.scheme() != "https" or url.host().lower() != "github.com":
            self.download_failed.emit("Kurulum bağlantısı GitHub Release adresi değil.")
            return
        match = re.fullmatch(r"sha256:([0-9a-fA-F]{64})", digest)
        if not match:
            self.download_failed.emit("GitHub bu dosya için SHA-256 özeti sunmadı; otomatik kurulum durduruldu.")
            return

        base_dir = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation)
        update_dir = os.path.join(base_dir, "updates")
        os.makedirs(update_dir, exist_ok=True)
        safe_name = os.path.basename(name)
        if not re.fullmatch(r"PyVoyager-Setup-[A-Za-z0-9.+_-]+\.exe", safe_name, re.IGNORECASE):
            self.download_failed.emit("Kurulum dosyasının adı beklenen biçimde değil.")
            return
        self._download_path = os.path.join(update_dir, safe_name)
        part_path = self._download_path + ".part"
        try:
            self._download_file = open(part_path, "wb")
        except OSError as error:
            self.download_failed.emit(f"İndirme dosyası oluşturulamadı: {error}")
            return

        self._part_path = part_path
        self._digest = match.group(1).lower()
        self._hasher = hashlib.sha256()
        self._download_error = ""
        request = QNetworkRequest(url)
        request.setAttribute(
            QNetworkRequest.Attribute.RedirectPolicyAttribute,
            QNetworkRequest.RedirectPolicy.NoLessSafeRedirectPolicy,
        )
        request.setRawHeader(b"User-Agent", f"PyVoyager/{APP_VERSION}".encode("ascii"))
        self._download_reply = self.network.get(request)
        self._download_reply.readyRead.connect(self._write_download_chunk)
        self._download_reply.downloadProgress.connect(self.download_progress)
        self._download_reply.finished.connect(self._finish_download)

    def _write_download_chunk(self):
        if self._download_reply is None or self._download_file is None:
            return
        chunk = bytes(self._download_reply.readAll())
        if self._download_file.tell() + len(chunk) > self.MAX_SETUP_SIZE:
            self._download_error = "Kurulum dosyası izin verilen boyutu aşıyor."
            self._download_reply.abort()
            return
        self._download_file.write(chunk)
        self._hasher.update(chunk)

    def _finish_download(self):
        reply = self._download_reply
        if reply is not None:
            self._write_download_chunk()
        self._download_reply = None
        error = self._download_error
        cancelled = self._cancel_requested
        if not error and reply is not None and reply.error() != QNetworkReply.NetworkError.NoError:
            error = reply.errorString()
        try:
            if self._download_file is not None:
                self._download_file.flush()
                self._download_file.close()
                self._download_file = None
            if not error and self._hasher.hexdigest().lower() != self._digest:
                error = "İndirilen kurulum dosyasının SHA-256 özeti GitHub bilgisiyle eşleşmiyor."
            if error or cancelled:
                try:
                    os.remove(self._part_path)
                except OSError:
                    pass
                if not cancelled:
                    self.download_failed.emit(error)
            else:
                os.replace(self._part_path, self._download_path)
                self.download_verified.emit(self._download_path)
        except OSError as file_error:
            self.download_failed.emit(f"İndirme dosyası kaydedilemedi: {file_error}")
        finally:
            self._digest = None
            self._hasher = None
            self._cancel_requested = False
            if reply is not None:
                reply.deleteLater()

    def cancel_download(self):
        if self._download_reply is not None:
            self._cancel_requested = True
            self._download_reply.abort()
