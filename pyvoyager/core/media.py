"""List formats and download merged files for a public video page."""

import errno
import logging
import os
import re
import shutil
import tempfile
from pathlib import Path

logger = logging.getLogger(__name__)

_ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
_TEMP_SUFFIXES = (".part", ".ytdl", ".temp", ".aria2")
_FRAGMENT_PART_RE = re.compile(r"\.part-Frag\d+", re.IGNORECASE)
_UNMERGED_FORMAT_RE = re.compile(r"\.f\d+\.[^.]+$", re.IGNORECASE)
_VIDEO_EXTENSIONS = {".mp4", ".mkv", ".webm", ".mov", ".flv", ".avi", ".ts", ".m4v"}
_HTTP_403_RE = re.compile(r"\b(?:http\s+error\s+)?403\b")
_HTTP_404_RE = re.compile(r"\b(?:http\s+error\s+)?404\b")
_HTTP_429_RE = re.compile(r"\b(?:http\s+error\s+)?429\b")
_HTTP_5XX_RE = re.compile(r"\bhttp\s+error\s+5\d\d\b")
_JS_RUNTIME_CANDIDATES = (
    ("deno", ("deno",)),
    ("node", ("node",)),
    ("bun", ("bun",)),
    ("quickjs", ("qjs", "quickjs")),
)

_ERROR_MESSAGES = {
    "http_403": (
        "Platform bu videoya erişimi reddetti (HTTP 403). "
        "Erişim kısıtlamaları nedeniyle PyVoyager bu videoyu indiremiyor. "
        "Videoyu çevrimdışı kaydetmek için platformun resmî indirme seçeneklerini kullanın."
    ),
    "http_429": (
        "Platform çok fazla istek nedeniyle erişimi geçici olarak sınırladı (HTTP 429). "
        "Lütfen bir süre sonra yeniden deneyin."
    ),
    "drm": (
        "Bu video kopya koruma (DRM) içerdiği için PyVoyager ile indirilemiyor. "
        "Videoyu kaydetmek için platformun resmî indirme seçeneklerini kullanın."
    ),
    "geo_restricted": (
        "Bu video bölgenizde kullanılamıyor veya coğrafi olarak kısıtlanmış. "
        "Erişim kısıtlamaları nedeniyle indirilemiyor."
    ),
    "age_restricted": (
        "Bu video yaş kısıtlaması içeriyor ve PyVoyager tarafından indirilemiyor. "
        "Lütfen platformun resmî indirme seçeneklerini kullanın."
    ),
    "access_restricted": (
        "Bu video gizli, üyelik gerektiren veya oturum açılması gereken bir içerik. "
        "Erişim kısıtlamaları nedeniyle indirilemiyor; lütfen platformun resmî indirme "
        "seçeneklerini kullanın."
    ),
    "not_found": (
        "Video bulunamadı veya kaldırılmış olabilir. Bağlantıyı kontrol edin."
    ),
    "format_unavailable": (
        "Seçilen video veya ses biçimi şu anda kullanılamıyor. "
        "Video seçeneklerini yeniden açıp başka bir biçim seçin."
    ),
    "ffmpeg": (
        "Video ve ses dosyaları birleştirilemedi. FFmpeg bileşenini, disk alanını "
        "ve hedef klasör izinlerini kontrol edin."
    ),
    "disk_full": (
        "Hedef klasörde yeterli disk alanı yok. Yer açıp yeniden deneyin."
    ),
    "permission": (
        "Hedef klasöre yazılamıyor. Klasör izinlerini kontrol edip başka bir klasör seçin."
    ),
    "network": (
        "Ağ bağlantısı kurulamadı veya zaman aşımına uğradı. "
        "İnternet bağlantınızı kontrol edip yeniden deneyin."
    ),
    "unsupported": (
        "Bu video bağlantısı şu anda yt-dlp tarafından desteklenmiyor. "
        "Bağlantıyı ve yt-dlp sürümünü kontrol edin."
    ),
    "missing_ytdlp": (
        "yt-dlp bileşeni bulunamadı. PyVoyager bağımlılıklarını kontrol edin."
    ),
    "missing_ffmpeg": (
        "FFmpeg bileşeni (imageio-ffmpeg) bulunamadı. "
        "Video ve ses birleştirme işlemi yapılamıyor."
    ),
    "generic_formats": (
        "Video seçenekleri alınamadı. Video herkese açık olmayabilir veya yt-dlp "
        "bu bağlantıyı şu anda desteklemiyor olabilir. Bağlantıyı ve yt-dlp sürümünü kontrol edin."
    ),
    "generic_download": (
        "Video indirilemedi veya birleştirilemedi. "
        "Bağlantıyı ve yt-dlp sürümünü kontrol edip yeniden deneyin."
    ),
}


class VideoDownloadError(RuntimeError):
    """Error carrying a user-facing Turkish message and classification code."""

    def __init__(self, message, code="generic"):
        super().__init__(message)
        self.code = code


class _YtDlpLogger:
    """Route yt-dlp messages into Python logging instead of raw stderr output."""

    def debug(self, msg):
        pass

    def info(self, msg):
        pass

    def warning(self, msg):
        logger.warning("yt-dlp: %s", _strip_ansi(msg))

    def error(self, msg):
        logger.error("yt-dlp: %s", _strip_ansi(msg))


def _strip_ansi(text):
    return _ANSI_ESCAPE_RE.sub("", str(text or "")).strip()


def _extract_error_text(exc):
    parts = [_strip_ansi(exc)]
    cause = getattr(exc, "__cause__", None)
    if cause is not None:
        parts.append(_strip_ansi(cause))
    exc_info = getattr(exc, "exc_info", None)
    if isinstance(exc_info, tuple) and len(exc_info) >= 2 and exc_info[1] is not None:
        parts.append(_strip_ansi(exc_info[1]))
    return " ".join(part for part in parts if part).lower()


def classify_video_error(exc, stage="download"):
    """Return a (code, turkish_message) pair for a video format or download error."""
    if isinstance(exc, VideoDownloadError):
        return exc.code, str(exc)

    if isinstance(exc, ImportError):
        name = (getattr(exc, "name", None) or "").lower()
        msg = _strip_ansi(exc).lower()
        if "imageio_ffmpeg" in name or "imageio_ffmpeg" in msg or "ffmpeg" in msg:
            return "missing_ffmpeg", _ERROR_MESSAGES["missing_ffmpeg"]
        if "yt_dlp" in name or "yt_dlp" in msg or "yt-dlp" in msg:
            return "missing_ytdlp", _ERROR_MESSAGES["missing_ytdlp"]

    if isinstance(exc, PermissionError):
        return "permission", _ERROR_MESSAGES["permission"]

    if isinstance(exc, OSError):
        if exc.errno == errno.ENOSPC:
            return "disk_full", _ERROR_MESSAGES["disk_full"]
        if exc.errno in (errno.EACCES, errno.EROFS, errno.EPERM):
            return "permission", _ERROR_MESSAGES["permission"]

    class_name = exc.__class__.__name__
    text = _extract_error_text(exc)

    if _HTTP_403_RE.search(text) or "forbidden" in text:
        return "http_403", _ERROR_MESSAGES["http_403"]
    if _HTTP_429_RE.search(text) or "too many requests" in text or "rate limit" in text:
        return "http_429", _ERROR_MESSAGES["http_429"]
    if "drm" in text or "copy protection" in text:
        return "drm", _ERROR_MESSAGES["drm"]
    if (
        class_name == "GeoRestrictedError"
        or "geo-restricted" in text
        or "not available in your country" in text
        or "blocked it in your country" in text
    ):
        return "geo_restricted", _ERROR_MESSAGES["geo_restricted"]
    if (
        "confirm your age" in text
        or "age-restricted" in text
        or "age restricted" in text
        or "inappropriate for some users" in text
    ):
        return "age_restricted", _ERROR_MESSAGES["age_restricted"]
    if (
        "private video" in text
        or "members-only" in text
        or "members only" in text
        or "join this channel" in text
        or "sign in" in text
        or "login required" in text
        or "requires authentication" in text
        or "access denied" in text
    ):
        return "access_restricted", _ERROR_MESSAGES["access_restricted"]
    if (
        _HTTP_404_RE.search(text)
        or "video unavailable" in text
        or "has been removed" in text
        or "does not exist" in text
        or "not found" in text
        or "been deleted" in text
        or "no longer available" in text
    ):
        return "not_found", _ERROR_MESSAGES["not_found"]
    if (
        "requested format is not available" in text
        or "format not available" in text
        or "no video formats found" in text
    ):
        return "format_unavailable", _ERROR_MESSAGES["format_unavailable"]
    if (
        class_name == "PostProcessingError"
        or "ffmpeg" in text
        or "ffprobe" in text
        or "postprocess" in text
        or "post-process" in text
        or "merging" in text
        or "muxing" in text
    ):
        return "ffmpeg", _ERROR_MESSAGES["ffmpeg"]
    if "no space left" in text or "disk full" in text or "not enough space" in text:
        return "disk_full", _ERROR_MESSAGES["disk_full"]
    if "permission denied" in text or "access is denied" in text or "read-only file system" in text:
        return "permission", _ERROR_MESSAGES["permission"]
    if (
        "timed out" in text
        or "timeout" in text
        or "connection reset" in text
        or "connection refused" in text
        or "connection aborted" in text
        or "failed to establish" in text
        or "name or service not known" in text
        or "getaddrinfo" in text
        or "network is unreachable" in text
        or "incomplete read" in text
        or "unable to connect" in text
        or "ssl" in text
        or "certificate" in text
        or _HTTP_5XX_RE.search(text)
    ):
        return "network", _ERROR_MESSAGES["network"]
    if class_name in ("UnsupportedError", "ExtractorError") or "unsupported url" in text:
        return "unsupported", _ERROR_MESSAGES["unsupported"]

    fallback_key = "generic_formats" if stage == "formats" else "generic_download"
    return "generic", _ERROR_MESSAGES[fallback_key]


def format_video_error(exc, stage="download"):
    """Return a clear Turkish user-facing message for a video download failure."""
    _, message = classify_video_error(exc, stage=stage)
    return message


def _is_temp_artifact(path):
    name = path.name.lower()
    return (
        any(name.endswith(suffix) for suffix in _TEMP_SUFFIXES)
        or bool(_FRAGMENT_PART_RE.search(name))
    )


def _find_completed_file(temp_path, info):
    """Locate the final downloaded/merged file inside the temporary staging directory."""
    resolved_temp = temp_path.resolve()
    if isinstance(info, dict):
        for entry in info.get("requested_downloads") or ():
            filepath = entry.get("filepath")
            if not filepath:
                continue
            candidate = Path(filepath)
            if candidate.is_file() and candidate.suffix.lower() in _VIDEO_EXTENSIONS and not _is_temp_artifact(candidate):
                try:
                    candidate.resolve().relative_to(resolved_temp)
                except ValueError:
                    continue
                return candidate

    candidates = [
        item for item in temp_path.iterdir()
        if item.is_file() and item.suffix.lower() in _VIDEO_EXTENSIONS and not _is_temp_artifact(item)
    ]
    if not candidates:
        return None
    merged = [item for item in candidates if not _UNMERGED_FORMAT_RE.search(item.name)]
    pool = merged or candidates
    return max(pool, key=lambda item: (item.stat().st_mtime_ns, item.stat().st_size))


def _unique_destination(directory, filename):
    candidate = directory / filename
    if not candidate.exists():
        return candidate
    stem = candidate.stem
    suffix = candidate.suffix
    index = 1
    while True:
        candidate = directory / f"{stem} ({index}){suffix}"
        if not candidate.exists():
            return candidate
        index += 1


def _cleanup_temp_dir(temp_path):
    if not temp_path.exists():
        return
    try:
        shutil.rmtree(temp_path)
    except OSError as exc:
        logger.warning("Geçici indirme klasörü temizlenemedi (%s): %s", temp_path, exc)
        shutil.rmtree(temp_path, ignore_errors=True)


def detect_js_runtimes():
    """Return installed JS runtimes in yt-dlp's documented js_runtimes format."""
    runtimes = {}
    for runtime_name, executables in _JS_RUNTIME_CANDIDATES:
        for exe in executables:
            path = shutil.which(exe)
            if path:
                runtimes[runtime_name] = {"path": path}
                break
    return runtimes


def detect_ffmpeg_location():
    """Return a usable ffmpeg executable path from PATH or imageio-ffmpeg."""
    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return system_ffmpeg
    try:
        import imageio_ffmpeg

        bundled = imageio_ffmpeg.get_ffmpeg_exe()
        if bundled and os.path.isfile(bundled):
            return bundled
    except Exception:
        pass
    return ""


def _base_ytdlp_options(ffmpeg_location=None):
    options = {
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "noplaylist": True,
        "socket_timeout": 15,
        "logger": _YtDlpLogger(),
    }
    js_runtimes = detect_js_runtimes()
    if js_runtimes:
        options["js_runtimes"] = js_runtimes
    resolved_ffmpeg = detect_ffmpeg_location() if ffmpeg_location is None else ffmpeg_location
    if resolved_ffmpeg:
        options["ffmpeg_location"] = resolved_ffmpeg
    return options


def video_formats(page_url):
    import yt_dlp

    options = _base_ytdlp_options()
    options["skip_download"] = True
    with yt_dlp.YoutubeDL(options) as downloader:
        info = downloader.extract_info(page_url, download=False)
    if not info or info.get("_type") == "playlist":
        return []
    subtitle_choices = []
    for automatic, tracks in ((False, info.get("subtitles") or {}),
                              (True, info.get("automatic_captions") or {})):
        for language, formats in tracks.items():
            if not formats or language == "live_chat":
                continue
            name = next((f.get("name") for f in formats if f.get("name")), language)
            subtitle_choices.append({"language": language, "name": name, "automatic": automatic})
    subtitle_choices.sort(key=lambda sub: (sub["automatic"], sub["language"]))
    choices = []
    for fmt in info.get("formats") or []:
        if (fmt.get("protocol") not in ("http", "https")
                or not fmt.get("url") or fmt.get("fragments")
                or fmt.get("has_drm")):
            continue
        audio = fmt.get("acodec") not in (None, "none")
        video = fmt.get("vcodec") not in (None, "none")
        if audio and video:
            label = f"Video + ses · {fmt.get('height') or '?'}p"
            rank = 0
        elif video and not audio:
            label = f"Video + ses · {fmt.get('height') or '?'}p · birleştir"
            rank = 1
        elif audio and not video:
            label = f"Yalnızca ses · {fmt.get('abr') or '?'} kbps"
            rank = 2
        else:
            continue
        label += f" · {fmt.get('ext', '?')} · {fmt.get('format_id', '?')}"
        quality = (fmt.get("height") or 0) if video else (fmt.get("abr") or 0)
        choices.append((rank, quality, {
            "label": label, "url": fmt["url"], "format_id": fmt.get("format_id"),
            "merge": rank == 1, "video": video, "subtitles": subtitle_choices,
        }))
    return [choice for _, _, choice in
            sorted(choices, key=lambda item: (item[0], -item[1]))]


def download_merged_video(page_url, format_id, directory, progress, cancelled, status=None,
                          subtitle=None, combined=False):
    """Download and merge video + audio in a temporary directory, then move the result."""
    import yt_dlp
    from yt_dlp.utils import DownloadCancelled

    ffmpeg_location = detect_ffmpeg_location()
    if not ffmpeg_location:
        raise VideoDownloadError(_ERROR_MESSAGES["missing_ffmpeg"], code="missing_ffmpeg")

    if not format_id:
        raise VideoDownloadError(_ERROR_MESSAGES["format_unavailable"], code="format_unavailable")

    target_dir = Path(directory)
    if not target_dir.is_dir():
        raise VideoDownloadError(
            "Seçilen hedef klasör bulunamadı. Lütfen geçerli bir klasör seçin.",
            code="permission",
        )

    def notify_status(text):
        if status is not None:
            status(text)

    def hook(info):
        if cancelled.is_set():
            raise DownloadCancelled("İndirme iptal edildi.")
        if info.get("status") == "downloading":
            total = info.get("total_bytes") or info.get("total_bytes_estimate")
            downloaded = info.get("downloaded_bytes", 0)
            progress(min(99, int(downloaded * 100 / total)) if total else -1)
        elif info.get("status") == "finished":
            progress(-1)
            notify_status("Video ve ses birleştiriliyor…")

    def pp_hook(info):
        if cancelled.is_set():
            raise DownloadCancelled("İndirme iptal edildi.")
        if info.get("status") == "started":
            progress(-1)
            notify_status("Video ve ses birleştiriliyor…")

    temp_path = Path(tempfile.mkdtemp(prefix=".pv-", dir=os.fspath(target_dir)))
    try:
        options = _base_ytdlp_options(ffmpeg_location=ffmpeg_location)
        options.update({
            "format": str(format_id) if combined else f"{format_id}+bestaudio[ext=m4a]/{format_id}+bestaudio",
            "outtmpl": str(temp_path / "%(title)s [%(id)s].%(ext)s"),
            "merge_output_format": "mp4/mkv",
            "windowsfilenames": True,
            "progress_hooks": [hook],
            "postprocessor_hooks": [pp_hook],
        })
        if subtitle:
            language = subtitle["language"]
            options.update({
                "writesubtitles": not subtitle.get("automatic", False),
                "writeautomaticsub": subtitle.get("automatic", False),
                "subtitleslangs": [f"^{re.escape(language)}$"],
                "subtitlesformat": "srt/best",
                "merge_output_format": "mkv",
                "postprocessors": [
                    {"key": "FFmpegVideoRemuxer", "preferedformat": "mkv"},
                    {"key": "FFmpegSubtitlesConvertor", "format": "srt"},
                    {"key": "FFmpegEmbedSubtitle", "already_have_subtitle": True},
                ],
            })
        with yt_dlp.YoutubeDL(options) as downloader:
            info = downloader.extract_info(page_url, download=True)
            retcode = getattr(downloader, "_download_retcode", 0)
        if cancelled.is_set():
            raise DownloadCancelled("İndirme iptal edildi.")
        if retcode:
            raise VideoDownloadError(_ERROR_MESSAGES["generic_download"], code="generic")
        completed_file = _find_completed_file(temp_path, info)
        if completed_file is None:
            raise VideoDownloadError(_ERROR_MESSAGES["generic_download"], code="generic")
        subtitles = list(temp_path.glob("*.srt")) if subtitle else []
        if subtitle and not subtitles:
            raise VideoDownloadError(
                "Seçilen altyazı SRT biçiminde indirilemedi. Başka bir altyazı seçip yeniden deneyin.",
                code="subtitle",
            )
        if cancelled.is_set():
            raise DownloadCancelled("İndirme iptal edildi.")
        destination = _unique_destination(target_dir, completed_file.name)
        for sub_file in subtitles:
            suffix = sub_file.name[len(completed_file.stem):] if sub_file.name.startswith(completed_file.stem + ".") else ".srt"
            sidecar = destination.with_name(destination.stem + suffix)
            if sidecar.exists():
                raise VideoDownloadError("Hedefte aynı adlı altyazı dosyası var. Başka bir klasör seçin.", code="subtitle")
        shutil.move(str(completed_file), str(destination))
        for sub_file in subtitles:
            suffix = sub_file.name[len(completed_file.stem):] if sub_file.name.startswith(completed_file.stem + ".") else ".srt"
            shutil.move(str(sub_file), str(destination.with_name(destination.stem + suffix)))
        return str(destination)
    finally:
        _cleanup_temp_dir(temp_path)
