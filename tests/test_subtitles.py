import subprocess
import tempfile
import unittest
from pathlib import Path
from threading import Event
from unittest.mock import patch

import imageio_ffmpeg
from yt_dlp import YoutubeDL
from yt_dlp.postprocessor.ffmpeg import FFmpegEmbedSubtitlePP

from pyvoyager.core import media


class SubtitleTests(unittest.TestCase):
    def test_srt_is_kept_with_renamed_video(self):
        captured = {}

        class FakeDownloader:
            def __init__(self, options):
                captured.update(options)
                self._download_retcode = 0

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def extract_info(self, url, download=True):
                folder = Path(captured["outtmpl"]).parent
                (folder / "Example.mkv").write_bytes(b"video")
                (folder / "Example.tr.srt").write_text("subtitle", encoding="utf-8")
                return {}

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "Example.mkv").write_bytes(b"existing")
            with patch("yt_dlp.YoutubeDL", FakeDownloader), patch.object(
                media, "detect_ffmpeg_location", return_value="ffmpeg"
            ):
                output = media.download_merged_video(
                    "https://example.com/video", "137", root, lambda _: None, Event(),
                    subtitle={"language": "tr", "automatic": False},
                )
            self.assertEqual(Path(output).name, "Example (1).mkv")
            self.assertTrue((root / "Example (1).tr.srt").is_file())
            self.assertEqual(captured["subtitleslangs"], ["^tr$"])
            self.assertTrue(captured["writesubtitles"])
            self.assertTrue(captured["postprocessors"][-1]["already_have_subtitle"])

    def test_local_srt_embedding(self):
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            video, subtitle = root / "video.mkv", root / "video.tr.srt"
            subprocess.run([
                ffmpeg, "-loglevel", "error", "-f", "lavfi", "-i",
                "color=c=blue:s=160x90:d=1", "-c:v", "libx264", str(video),
            ], check=True)
            subtitle.write_text("1\n00:00:00,000 --> 00:00:01,000\nMerhaba\n", encoding="utf-8")
            processor = FFmpegEmbedSubtitlePP(
                YoutubeDL({"ffmpeg_location": ffmpeg, "quiet": True}),
                already_have_subtitle=True,
            )
            deleted, _ = processor.run({
                "filepath": str(video), "ext": "mkv",
                "requested_subtitles": {"tr": {"filepath": str(subtitle), "ext": "srt"}},
            })
            result = subprocess.run([ffmpeg, "-i", str(video)], capture_output=True, text=True)
            self.assertIn("Subtitle:", result.stderr)
            self.assertTrue(subtitle.exists())
            self.assertEqual(deleted, [])
