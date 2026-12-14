import os
import time

from PyQt6.QtCore import QSize, QTimer, Qt
from PyQt6.QtGui import QMovie
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .icons import icon as voyager_icon
from PyQt6.QtWebEngineCore import QWebEngineDownloadRequest

from ..core.runtime import APP_ASSETS_DIR, THEME_COLORS


class DownloadItem(QWidget):
    def __init__(self, download, parent_panel):
        super().__init__()
        self.download = download
        self.panel = parent_panel
        self.theme = parent_panel.theme
        self.start_time = time.time()
        self.last_bytes_received = 0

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
        self.remove_button = QPushButton("Kaldır")
        self.remove_button.setIcon(voyager_icon("close", self.theme))
        self.remove_button.clicked.connect(lambda: self.panel.remove_download(self))

        layout.addWidget(self.label)
        layout.addWidget(self.progress)
        layout.addWidget(self.info)
        layout.addWidget(self.pause_button)
        layout.addWidget(self.remove_button)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_info)
        self.timer.start(500)

        download.receivedBytesChanged.connect(self.update_progress)
        download.totalBytesChanged.connect(self.update_progress)
        download.stateChanged.connect(self.update_state)

        self.paused = False

    def update_progress(self):
        received = self.download.receivedBytes()
        total = self.download.totalBytes()
        if total > 0:
            self.progress.setRange(0, total)
            self.progress.setValue(received)
        else:
            self.progress.setRange(0, 0)

        elapsed = time.time() - self.start_time
        speed = (received - self.last_bytes_received) / elapsed if elapsed > 0 else 0
        self.last_bytes_received = received
        self.start_time = time.time()

        speed_str = (
            f"{speed / 1024:.1f} KB/s"
            if speed < 1024 * 1024
            else f"{speed / 1024 / 1024:.1f} MB/s"
        )
        total_str = f"{total / 1024:.1f} KB" if total > 0 else "Boyut bilinmiyor"
        self.info.setText(f"{received / 1024:.1f} KB / {total_str} | {speed_str}")

    def update_info(self):
        if self.download.isFinished():
            self.timer.stop()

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
        filename = os.path.basename(self.download.downloadFileName())
        self.progress.setRange(0, 1)
        self.progress.setValue(1 if result == "completed" else 0)
        labels = {"completed": "tamamlandı", "cancelled": "iptal edildi", "interrupted": "yarıda kesildi"}
        self.label.setText(f"{filename} - {labels[result]}")
        self.pause_button.hide()
        if result == "interrupted":
            reason = self.download.interruptReasonString()
            self.info.setText(f"Hata: {reason}" if reason else "İndirme yarıda kesildi")
        else:
            self.info.setText("Tamamlandı" if result == "completed" else "İndirme iptal edildi")
        self.remove_button.setVisible(True)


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

        self.leafy_label = QLabel(self)
        self.leafy_label.setObjectName("downloadLeafy")
        self.leafy_label.setAccessibleName("İndirme yardımcısı Leafy")
        self.leafy_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.leafy_label.setFixedSize(84, 84)
        self.leafy_movie = QMovie(os.path.join(APP_ASSETS_DIR, "Leafy.gif"), parent=self)
        self.leafy_movie.setScaledSize(QSize(80, 80))
        self.leafy_label.setMovie(self.leafy_movie)
        self.leafy_movie.start()
        panel_layout.addWidget(self.leafy_label, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        self.hide()

    def set_theme(self, theme):
        self.theme = theme
        colors = THEME_COLORS.get(theme, THEME_COLORS["dark"])
        self.setStyleSheet(
            "QFrame { background: %(window)s; border-top: 1px solid %(border)s; color: %(text)s; }"
            " QLabel { color: %(text)s; }"
            " QLabel#downloadLeafy { background: %(surface)s; border-radius: 10px; }"
            " QPushButton { background: %(raised)s; color: %(text)s; border: 1px solid %(border)s; padding: 3px 8px; }"
            " QProgressBar { background: %(surface)s; color: %(text)s; border: 1px solid %(border)s; }"
            " QProgressBar::chunk { background: %(accent)s; }" % colors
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
