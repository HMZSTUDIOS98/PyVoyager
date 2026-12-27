import os
import time

from PyQt6.QtCore import QRectF, QSettings, QSize, QTimer, Qt, QUrl
from PyQt6.QtGui import QColor, QDesktopServices, QFont, QMovie, QPainter, QPixmap
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .icons import icon as voyager_icon, loading_speed_factor
from PyQt6.QtWebEngineCore import QWebEngineDownloadRequest

from ..core.runtime import APP_ASSETS_DIR, THEME_COLORS


class DownloadSpinner(QWidget):
    """İndirme hızını Spawn simgesinin dönüşüyle gösterir."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(52, 52)
        self.source = QPixmap(os.path.join(APP_ASSETS_DIR, "brand", "SpawnSymbol.webp"))
        self.movie = QMovie(os.path.join(APP_ASSETS_DIR, "Leafy.gif"), parent=self)
        self.movie.setScaledSize(QSize(48, 48))
        self.movie.frameChanged.connect(lambda _: self.update())
        self.art = str(QSettings("PyVoyager", "PyVoyager").value("appearance/loading_art", "spawn"))
        self.speed_mode = str(QSettings("PyVoyager", "PyVoyager").value("appearance/loading_speed", "normal"))
        self.angle = 0.0
        self.speed = 0.0
        self.result = None
        self.clock = QTimer(self)
        self.clock.setInterval(32)
        self.clock.timeout.connect(self.advance)
        self.setAccessibleName("İndirme durakladı")

    def set_speed(self, bytes_per_second):
        self.speed = max(0.0, bytes_per_second)
        if self.speed > 0 and self.result is None:
            if self.art == "leafy":
                self.clock.stop()
                self.movie.setSpeed(int(min(500, (65 + 65 * (self.speed / 1048576) ** 0.5)
                                            * loading_speed_factor(self.speed_mode))))
                if self.movie.state() != QMovie.MovieState.Running:
                    self.movie.start()
            elif not self.clock.isActive():
                self.movie.stop()
                self.clock.start()
            self.setAccessibleName("İndirme sürüyor")
        else:
            self.clock.stop()
            self.movie.stop()
            self.setAccessibleName("İndirme durakladı")
        self.update()

    def advance(self):
        degrees_per_second = min(600.0, 65.0 + 80.0 * (self.speed / 1048576) ** 0.5)
        self.angle = (self.angle + degrees_per_second * 0.032 * loading_speed_factor(self.speed_mode)) % 360
        self.update()

    def finish(self, result):
        self.result = result
        self.clock.stop()
        self.movie.stop()
        self.setAccessibleName("Tamamlandı" if result == "completed" else "İndirme durdu")
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.translate(self.width() / 2, self.height() / 2)
        if self.art == "leafy" and not self.movie.currentPixmap().isNull():
            frame = self.movie.currentPixmap()
            painter.drawPixmap(QRectF(-24, -24, 48, 48), frame, QRectF(frame.rect()))
        else:
            painter.rotate(self.angle)
            painter.drawPixmap(QRectF(-24, -24, 48, 48), self.source, QRectF(self.source.rect()))
            painter.rotate(-self.angle)
        if self.speed <= 0 or self.result is not None:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#176B66" if self.result == "completed" else "#9A541A"))
            painter.drawEllipse(QRectF(-9, -9, 18, 18))
            painter.setPen(QColor("#FFFFFF"))
            painter.setFont(QFont("Segoe UI", 12, QFont.Weight.Bold))
            painter.drawText(QRectF(-9, -9, 18, 18), Qt.AlignmentFlag.AlignCenter,
                             "✓" if self.result == "completed" else "!")
        painter.end()

    def set_art(self, art):
        self.clock.stop()
        self.movie.stop()
        self.art = art
        self.set_speed(self.speed)

    def set_speed_mode(self, speed_mode):
        self.speed_mode = speed_mode
        self.set_speed(self.speed)


class DownloadItem(QWidget):
    def __init__(self, download, parent_panel):
        super().__init__()
        self.download = download
        self.panel = parent_panel
        self.theme = parent_panel.theme
        self.start_time = time.time()
        self.last_bytes_received = 0
        self.spinner = DownloadSpinner(self)
        self.paused = False

        layout = QHBoxLayout(self)
        filename = os.path.basename(download.downloadFileName())
        self.label = QLabel(filename)
        self.progress = QProgressBar()
        self.progress.setValue(0)
        self.info = QLabel("0 KB / 0 KB")
        self.pause_button = QPushButton()
        self.pause_button.setIcon(voyager_icon("pause", self.theme))
        self.pause_button.setToolTip("Duraklat")
        self.pause_button.setAccessibleName("Duraklat")
        self.pause_button.clicked.connect(self.toggle_pause_resume)
        self.open_button = QPushButton("Aç")
        self.open_button.clicked.connect(self.open_downloaded_file)
        self.open_button.hide()
        self.reveal_button = QPushButton("Klasörde göster")
        self.reveal_button.clicked.connect(self.reveal_downloaded_file)
        self.reveal_button.hide()
        self.remove_button = QPushButton("Kaldır")
        self.remove_button.setIcon(voyager_icon("close", self.theme))
        self.remove_button.clicked.connect(lambda: self.panel.remove_download(self))

        layout.addWidget(self.spinner)
        layout.addWidget(self.label)
        layout.addWidget(self.progress)
        layout.addWidget(self.info)
        layout.addWidget(self.pause_button)
        layout.addWidget(self.open_button)
        layout.addWidget(self.reveal_button)
        layout.addWidget(self.remove_button)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_info)
        self.timer.start(500)

        download.receivedBytesChanged.connect(self.update_progress)
        download.totalBytesChanged.connect(self.update_progress)
        download.stateChanged.connect(self.update_state)

    def update_progress(self):
        received = self.download.receivedBytes()
        total = self.download.totalBytes()
        if total > 0:
            # Qt progress bars accept signed 32-bit integers, while downloads
            # can be much larger. Scale only the display value.
            self.progress.setRange(0, 1000)
            self.progress.setValue(max(0, min(1000, received * 1000 // total)))
        else:
            self.progress.setRange(0, 0)

    def update_info(self):
        if self.download.isFinished():
            self.timer.stop()
            return
        received = self.download.receivedBytes()
        total = self.download.totalBytes()
        elapsed = time.time() - self.start_time
        speed = (received - self.last_bytes_received) / elapsed if elapsed > 0 else 0
        self.last_bytes_received = received
        self.start_time = time.time()
        self.spinner.set_speed(0 if self.paused else speed)

        speed_str = (
            f"{speed / 1024:.1f} KB/s"
            if speed < 1024 * 1024
            else f"{speed / 1024 / 1024:.1f} MB/s"
        )
        total_str = f"{total / 1024:.1f} KB" if total > 0 else "Boyut bilinmiyor"
        self.info.setText(f"{received / 1024:.1f} KB / {total_str} | {speed_str}")

    def toggle_pause_resume(self):
        if self.download.isFinished():
            return
        if self.paused:
            self.download.resume()
            self.pause_button.setIcon(voyager_icon("pause", self.theme))
            self.pause_button.setToolTip("Duraklat")
            self.pause_button.setAccessibleName("Duraklat")
        else:
            self.download.pause()
            self.pause_button.setIcon(voyager_icon("play", self.theme))
            self.pause_button.setToolTip("Sürdür")
            self.pause_button.setAccessibleName("Sürdür")
        self.paused = not self.paused
        if self.paused:
            self.spinner.set_speed(0)

    def update_state(self, state):
        if state == QWebEngineDownloadRequest.DownloadState.DownloadCompleted:
            self.finish("completed")
        elif state in (
            QWebEngineDownloadRequest.DownloadState.DownloadCancelled,
            QWebEngineDownloadRequest.DownloadState.DownloadInterrupted,
        ):
            self.finish("cancelled" if state == QWebEngineDownloadRequest.DownloadState.DownloadCancelled else "interrupted")

    def finish(self, result):
        self.timer.stop()
        self.spinner.finish(result)
        filename = os.path.basename(self.download.downloadFileName())
        self.progress.setRange(0, 1)
        self.progress.setValue(1 if result == "completed" else 0)
        labels = {"completed": "tamamlandı", "cancelled": "iptal edildi", "interrupted": "yarıda kesildi"}
        self.label.setText(f"{filename} - {labels[result]}")
        self.pause_button.hide()
        if result == "interrupted":
            reason = self.download.interruptReasonString() if hasattr(self.download, "interruptReasonString") else ""
            self.info.setText(f"Hata: {reason}" if reason else "İndirme yarıda kesildi")
        else:
            self.info.setText("Tamamlandı" if result == "completed" else "İndirme iptal edildi")
        if result == "completed":
            self.open_button.show()
            self.reveal_button.show()
        self.remove_button.setVisible(True)

    def _downloaded_file_path(self) -> str:
        folder = self.download.downloadDirectory() or ""
        fname = os.path.basename(self.download.downloadFileName())
        return os.path.join(folder, fname) if folder else fname

    def open_downloaded_file(self):
        path = self._downloaded_file_path()
        if path and os.path.isfile(path):
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    def reveal_downloaded_file(self):
        from .internal_pages import reveal_in_file_manager
        reveal_in_file_manager(self._downloaded_file_path())


class DownloadsBar(QFrame):
    def __init__(self):
        super().__init__()
        self.downloads = []
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.set_theme("dark")
        self.setFixedHeight(112)

        panel_layout = QHBoxLayout(self)
        panel_layout.setContentsMargins(8, 5, 8, 5)
        panel_layout.setSpacing(10)
        self.downloads_container = QWidget(self)
        self.layout = QVBoxLayout(self.downloads_container)
        self.layout.setContentsMargins(5, 5, 5, 5)
        self.layout.setSpacing(5)
        panel_layout.addWidget(self.downloads_container, 1)

        self.hide()

    def set_theme(self, theme):
        self.theme = theme
        colors = THEME_COLORS.get(theme, THEME_COLORS["dark"])
        self.setStyleSheet(
            "QFrame { background: %(window)s; border-top: 1px solid %(border)s; color: %(text)s; }"
            " QLabel { color: %(text)s; }"
            " QLabel#downloadLeafy { background: %(surface)s; border-radius: 10px; }"
            " QPushButton { background: %(raised)s; color: %(text)s; border: 1px solid %(border)s; padding: 4px 10px; border-radius: 8px; }"
            " QPushButton:hover { border-color: %(accent)s; }"
            " QProgressBar { background: %(surface)s; color: %(text)s; border: 1px solid %(border)s; border-radius: 6px; }"
            " QProgressBar::chunk { background: %(accent)s; border-radius: 5px; }" % colors
        )
        for item in self.downloads:
            item.theme = theme
            item.pause_button.setIcon(voyager_icon("play" if item.paused else "pause", theme))
            item.remove_button.setIcon(voyager_icon("close", theme))

    def add_download(self, download):
        item = DownloadItem(download, self)
        self.downloads.append(item)
        self.layout.addWidget(item)
        self.show()

    def remove_download(self, item):
        self.layout.removeWidget(item)
        self.downloads.remove(item)
        item.deleteLater()
        if not self.downloads:
            self.hide()
