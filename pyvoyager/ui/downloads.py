import os
import time

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QStyle,
    QVBoxLayout,
    QWidget,
)
from PyQt6.QtWebEngineCore import QWebEngineDownloadRequest

from ..core.runtime import THEME_COLORS


class DownloadItem(QWidget):
    def __init__(self, download, parent_panel):
        super().__init__()
        self.download = download
        self.panel = parent_panel
        self.start_time = time.time()
        self.last_bytes_received = 0

        layout = QHBoxLayout(self)
        filename = os.path.basename(download.downloadFileName())
        self.label = QLabel(filename)
        self.progress = QProgressBar()
        self.progress.setValue(0)
        self.info = QLabel("0 KB / 0 KB")
        self.pause_button = QPushButton()
        self.pause_button.setIcon(
            self.style().standardIcon(QStyle.StandardPixmap.SP_MediaPause)
        )
        self.pause_button.setToolTip("Duraklat")
        self.pause_button.setAccessibleName("Duraklat")
        self.pause_button.clicked.connect(self.toggle_pause_resume)
        self.remove_button = QPushButton("Kaldır")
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
            self.pause_button.setIcon(
                self.style().standardIcon(QStyle.StandardPixmap.SP_MediaPause)
            )
            self.pause_button.setToolTip("Duraklat")
            self.pause_button.setAccessibleName("Duraklat")
        else:
            self.download.pause()
            self.pause_button.setIcon(
                self.style().standardIcon(QStyle.StandardPixmap.SP_MediaPlay)
            )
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
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.set_theme("dark")
        self.setFixedHeight(100)

        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(5, 5, 5, 5)
        self.layout.setSpacing(5)

        self.downloads = []
        self.hide()

    def set_theme(self, theme):
        colors = THEME_COLORS.get(theme, THEME_COLORS["dark"])
        self.setStyleSheet(
            "QFrame { background: %(window)s; border-top: 1px solid %(border)s; color: %(text)s; }"
            " QLabel { color: %(text)s; }"
            " QPushButton { background: %(raised)s; color: %(text)s; border: 1px solid %(border)s; padding: 3px 8px; }"
            " QProgressBar { background: %(surface)s; color: %(text)s; border: 1px solid %(border)s; }"
            " QProgressBar::chunk { background: %(accent)s; }" % colors
        )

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
