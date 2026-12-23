import logging
from threading import Event

from PyQt6.QtCore import QThread, pyqtSignal

from ..core.media import download_merged_video, format_video_error, video_formats

logger = logging.getLogger(__name__)
_active_workers = set()


def _is_cancelled_exception(exc):
    return exc.__class__.__name__ == "DownloadCancelled"


class VideoFormatsWorker(QThread):
    ready = pyqtSignal(list)
    failed = pyqtSignal(str)

    def __init__(self, url):
        super().__init__()
        self.url = url

    def run(self):
        try:
            self.ready.emit(video_formats(self.url))
        except Exception as exc:
            logger.warning("Video biçimleri alınamadı (%s): %s", self.url, exc)
            self.failed.emit(format_video_error(exc, stage="formats"))

    def start_managed(self):
        _active_workers.add(self)
        self.finished.connect(self._release)
        self.start()

    def _release(self):
        _active_workers.discard(self)
        self.deleteLater()


class MergedVideoWorker(VideoFormatsWorker):
    progress = pyqtSignal(int)
    status_changed = pyqtSignal(str)
    completed = pyqtSignal(str)

    def __init__(self, url, format_id, directory, subtitle=None, combined=False):
        super().__init__(url)
        self.format_id = format_id
        self.directory = directory
        self.subtitle = subtitle
        self.combined = combined
        self.cancelled = Event()

    def run(self):
        try:
            options = {}
            if self.subtitle:
                options = {"subtitle": self.subtitle, "combined": self.combined}
            output_path = download_merged_video(
                self.url,
                self.format_id,
                self.directory,
                self.progress.emit,
                self.cancelled,
                status=self.status_changed.emit,
                **options,
            )
            if not self.cancelled.is_set():
                self.completed.emit(output_path or self.directory)
        except Exception as exc:
            if self.cancelled.is_set() or _is_cancelled_exception(exc):
                logger.info("Video indirme kullanıcı tarafından iptal edildi.")
                return
            logger.warning("Birleşik video indirilemedi (%s): %s", self.url, exc)
            self.failed.emit(format_video_error(exc, stage="download"))
