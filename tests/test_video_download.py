import errno
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from threading import Event
from unittest.mock import MagicMock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QCoreApplication
from PyQt6.QtWidgets import QApplication, QMessageBox, QProgressDialog

from pyvoyager.core import media
from pyvoyager.ui.video_download import MergedVideoWorker, VideoFormatsWorker
from pyvoyager.ui.window import PyVoyager


def _make_fake_yt_dlp(ydl_factory):
    import types

    fake_utils = types.ModuleType("yt_dlp.utils")

    class DownloadCancelled(Exception):
        pass

    class DownloadError(Exception):
        pass

    fake_utils.DownloadCancelled = DownloadCancelled
    fake_utils.DownloadError = DownloadError

    fake_mod = types.ModuleType("yt_dlp")
    fake_mod.YoutubeDL = ydl_factory
    fake_mod.utils = fake_utils
    return fake_mod, fake_utils


def _make_fake_ffmpeg(path="C:/fake/ffmpeg.exe"):
    import types

    mod = types.ModuleType("imageio_ffmpeg")
    mod.get_ffmpeg_exe = lambda: path
    return mod


class TestVideoErrorClassification(unittest.TestCase):
    def test_http_403_ansi_download_error(self):
        class DownloadError(Exception):
            pass

        err = DownloadError(
            "\x1b[0;31mERROR:\x1b[0m unable to download video data: HTTP Error 403: Forbidden"
        )
        code, message = media.classify_video_error(err, stage="download")
        self.assertEqual(code, "http_403")
        self.assertIn("HTTP 403", message)
        self.assertIn("erişimi reddetti", message)
        self.assertIn("resmî indirme seçeneklerini", message)

    def test_http_403_in_cause(self):
        cause = RuntimeError("HTTP Error 403: Forbidden")
        err = RuntimeError("download failed")
        err.__cause__ = cause
        code, message = media.classify_video_error(err)
        self.assertEqual(code, "http_403")
        self.assertIn("HTTP 403", message)

    def test_digits_containing_403_not_false_positive(self):
        err = RuntimeError("Something went wrong for id abc14039xyz")
        code, _ = media.classify_video_error(err)
        self.assertEqual(code, "generic")

    def test_http_429(self):
        code, message = media.classify_video_error(RuntimeError("HTTP Error 429: Too Many Requests"))
        self.assertEqual(code, "http_429")
        self.assertIn("429", message)

    def test_drm(self):
        code, message = media.classify_video_error(RuntimeError("This video is DRM protected"))
        self.assertEqual(code, "drm")
        self.assertIn("resmî indirme seçeneklerini", message)

    def test_geo_restricted(self):
        class GeoRestrictedError(Exception):
            pass

        code, _ = media.classify_video_error(GeoRestrictedError("Not available"))
        self.assertEqual(code, "geo_restricted")

    def test_age_restricted(self):
        code, _ = media.classify_video_error(RuntimeError("Sign in to confirm your age"))
        self.assertEqual(code, "age_restricted")

    def test_private_video(self):
        code, message = media.classify_video_error(RuntimeError("Private video. Sign in if you've been granted access"))
        self.assertEqual(code, "access_restricted")
        self.assertIn("resmî indirme seçeneklerini", message)

    def test_not_found(self):
        code, _ = media.classify_video_error(RuntimeError("HTTP Error 404: Not Found"))
        self.assertEqual(code, "not_found")

    def test_format_unavailable(self):
        code, _ = media.classify_video_error(RuntimeError("Requested format is not available"))
        self.assertEqual(code, "format_unavailable")

    def test_postprocessing_error(self):
        class PostProcessingError(Exception):
            pass

        code, message = media.classify_video_error(PostProcessingError("mux error"))
        self.assertEqual(code, "ffmpeg")
        self.assertIn("FFmpeg", message)

    def test_permission_error_not_confused_with_403(self):
        code, _ = media.classify_video_error(PermissionError(errno.EACCES, "Access is denied"))
        self.assertEqual(code, "permission")

    def test_disk_full(self):
        code, _ = media.classify_video_error(OSError(errno.ENOSPC, "No space left on device"))
        self.assertEqual(code, "disk_full")

    def test_network_timeout(self):
        code, _ = media.classify_video_error(TimeoutError("Read timed out"))
        self.assertEqual(code, "network")

    def test_unsupported_url(self):
        class UnsupportedError(Exception):
            pass

        code, _ = media.classify_video_error(UnsupportedError("bad url"))
        self.assertEqual(code, "unsupported")

    def test_missing_dependencies(self):
        ytdlp_err = ModuleNotFoundError("No module named 'yt_dlp'", name="yt_dlp")
        self.assertEqual(media.classify_video_error(ytdlp_err)[0], "missing_ytdlp")
        ffmpeg_err = ModuleNotFoundError("No module named 'imageio_ffmpeg'", name="imageio_ffmpeg")
        self.assertEqual(media.classify_video_error(ffmpeg_err)[0], "missing_ffmpeg")

    def test_stage_specific_generic_fallback(self):
        self.assertIn("seçenekleri", media.format_video_error(RuntimeError("boom"), stage="formats"))
        self.assertIn("birleştirilemedi", media.format_video_error(RuntimeError("boom"), stage="download"))


class TestJsRuntimeDetection(unittest.TestCase):
    def test_detects_available_js_runtimes(self):
        mapping = {"deno": None, "node": "D:/nodejs/node.exe", "bun": None, "qjs": "C:/qjs/qjs.exe", "quickjs": None}
        with patch("pyvoyager.core.media.shutil.which", side_effect=lambda name: mapping.get(name)):
            runtimes = media.detect_js_runtimes()
        self.assertEqual(
            runtimes,
            {"node": {"path": "D:/nodejs/node.exe"}, "quickjs": {"path": "C:/qjs/qjs.exe"}},
        )

    def test_base_options_include_or_omit_js_runtimes(self):
        with patch("pyvoyager.core.media.detect_js_runtimes", return_value={"node": {"path": "node"}}):
            opts = media._base_ytdlp_options()
            self.assertEqual(opts["js_runtimes"], {"node": {"path": "node"}})
        with patch("pyvoyager.core.media.detect_js_runtimes", return_value={}):
            opts = media._base_ytdlp_options()
            self.assertNotIn("js_runtimes", opts)

    def test_video_formats_passes_detected_js_runtimes(self):
        captured = {}

        class FakeYDL:
            def __init__(self, options):
                captured["options"] = options

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def extract_info(self, url, download=False):
                return {"formats": []}

        fake_yt_dlp, fake_utils = _make_fake_yt_dlp(FakeYDL)
        with patch("pyvoyager.core.media.detect_js_runtimes", return_value={"deno": {"path": "deno"}}):
            with patch("pyvoyager.core.media.detect_ffmpeg_location", return_value="C:/fake/ffmpeg.exe"):
                with patch.dict(sys.modules, {"yt_dlp": fake_yt_dlp, "yt_dlp.utils": fake_utils}):
                    self.assertEqual(media.video_formats("https://example.com/v"), [])
        self.assertEqual(captured["options"]["js_runtimes"], {"deno": {"path": "deno"}})
        self.assertEqual(captured["options"]["ffmpeg_location"], "C:/fake/ffmpeg.exe")
        self.assertTrue(captured["options"]["skip_download"])

    def test_detect_ffmpeg_location_prefers_path_then_imageio(self):
        with patch("pyvoyager.core.media.shutil.which", return_value="C:/bin/ffmpeg.exe"):
            self.assertEqual(media.detect_ffmpeg_location(), "C:/bin/ffmpeg.exe")
        with patch("pyvoyager.core.media.shutil.which", return_value=None):
            with patch("pyvoyager.core.media.os.path.isfile", return_value=True):
                with patch.dict(sys.modules, {"imageio_ffmpeg": _make_fake_ffmpeg("C:/bundled/ffmpeg.exe")}):
                    self.assertEqual(media.detect_ffmpeg_location(), "C:/bundled/ffmpeg.exe")

    def test_real_yt_dlp_sees_detected_ffmpeg_and_runtime(self):
        import yt_dlp
        from yt_dlp.postprocessor import FFmpegPostProcessor

        runtimes = media.detect_js_runtimes()
        if not runtimes:
            self.skipTest("No JS runtime installed")
        opts = media._base_ytdlp_options()
        with yt_dlp.YoutubeDL(opts) as ydl:
            supported = [name for name, rt in ydl._js_runtimes.items() if rt and rt.info and rt.info.supported]
            ff = FFmpegPostProcessor(ydl)
        self.assertTrue(supported)
        self.assertTrue(ff.available)


class TestDownloadMergedVideo(unittest.TestCase):
    def test_successful_merge_moves_output_and_cleans_temp(self):
        captured = {}

        class FakeYDL:
            def __init__(self, options):
                self.options = options
                captured["options"] = options
                self._download_retcode = 0

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def extract_info(self, url, download=True):
                self.options["progress_hooks"][0](
                    {"status": "downloading", "downloaded_bytes": 50, "total_bytes": 100}
                )
                self.options["progress_hooks"][0]({"status": "finished"})
                self.options["postprocessor_hooks"][0]({"status": "started"})
                temp_dir = Path(self.options["outtmpl"]).parent
                (temp_dir / "Sample [abc].f137.mp4").write_bytes(b"v")
                (temp_dir / "Sample [abc].f140.m4a").write_bytes(b"a")
                (temp_dir / "Sample [abc].part").write_bytes(b"p")
                merged = temp_dir / "Sample [abc].mp4"
                merged.write_bytes(b"merged-content")
                return {"requested_downloads": [{"filepath": str(merged)}]}

        fake_yt_dlp, fake_utils = _make_fake_yt_dlp(FakeYDL)
        progress_values = []
        status_values = []

        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            # Pre-existing file to verify collision-safe rename.
            (target / "Sample [abc].mp4").write_bytes(b"existing")
            with patch("pyvoyager.core.media.detect_ffmpeg_location", return_value="C:/fake/ffmpeg.exe"):
                with patch.dict(
                    sys.modules,
                    {"yt_dlp": fake_yt_dlp, "yt_dlp.utils": fake_utils, "imageio_ffmpeg": _make_fake_ffmpeg()},
                ):
                    output = media.download_merged_video(
                        "https://www.youtube.com/watch?v=abc",
                        "137",
                        tmp,
                        progress_values.append,
                        Event(),
                        status=status_values.append,
                    )

            opts = captured["options"]
            self.assertEqual(opts["format"], "137+bestaudio[ext=m4a]/137+bestaudio")
            self.assertEqual(opts["merge_output_format"], "mp4/mkv")
            self.assertEqual(opts["ffmpeg_location"], "C:/fake/ffmpeg.exe")
            self.assertTrue(opts["noplaylist"])
            self.assertIsNotNone(opts["logger"])
            self.assertEqual(progress_values, [50, -1, -1])
            self.assertTrue(any("birleştiriliyor" in s for s in status_values))

            self.assertEqual(Path(output).name, "Sample [abc] (1).mp4")
            self.assertEqual(Path(output).read_bytes(), b"merged-content")
            self.assertEqual((target / "Sample [abc].mp4").read_bytes(), b"existing")
            self.assertEqual(sorted(p.name for p in target.iterdir()), ["Sample [abc] (1).mp4", "Sample [abc].mp4"])

    def test_403_cleans_temp_artifacts_and_preserves_user_files(self):
        class FakeYDL:
            def __init__(self, options):
                self.options = options

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def extract_info(self, url, download=True):
                temp_dir = Path(self.options["outtmpl"]).parent
                (temp_dir / "Sample [abc].f137.mp4").write_bytes(b"video")
                (temp_dir / "Sample [abc].f140.m4a.part").write_bytes(b"partial")
                (temp_dir / "Sample [abc].f140.m4a.ytdl").write_bytes(b"meta")
                raise fake_utils.DownloadError("ERROR: unable to download video data: HTTP Error 403: Forbidden")

        fake_yt_dlp, fake_utils = _make_fake_yt_dlp(FakeYDL)

        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            keep = target / "existing.txt"
            keep.write_text("keep", encoding="utf-8")
            with patch("pyvoyager.core.media.detect_ffmpeg_location", return_value="C:/fake/ffmpeg.exe"):
                with patch.dict(
                    sys.modules,
                    {"yt_dlp": fake_yt_dlp, "yt_dlp.utils": fake_utils, "imageio_ffmpeg": _make_fake_ffmpeg()},
                ):
                    with self.assertRaises(fake_utils.DownloadError) as ctx:
                        media.download_merged_video(
                            "https://www.youtube.com/watch?v=abc",
                            "137",
                            tmp,
                            lambda _: None,
                            Event(),
                        )
            self.assertEqual(media.classify_video_error(ctx.exception)[0], "http_403")
            self.assertEqual([p.name for p in target.iterdir()], ["existing.txt"])

    def test_cancel_during_hook_removes_temp_dir(self):
        cancelled = Event()

        class FakeYDL:
            def __init__(self, options):
                self.options = options

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def extract_info(self, url, download=True):
                temp_dir = Path(self.options["outtmpl"]).parent
                (temp_dir / "partial.part").write_bytes(b"partial")
                cancelled.set()
                self.options["progress_hooks"][0](
                    {"status": "downloading", "downloaded_bytes": 10, "total_bytes": 100}
                )
                return {}

        fake_yt_dlp, fake_utils = _make_fake_yt_dlp(FakeYDL)

        with tempfile.TemporaryDirectory() as tmp:
            with patch("pyvoyager.core.media.detect_ffmpeg_location", return_value="C:/fake/ffmpeg.exe"):
                with patch.dict(
                    sys.modules,
                    {"yt_dlp": fake_yt_dlp, "yt_dlp.utils": fake_utils, "imageio_ffmpeg": _make_fake_ffmpeg()},
                ):
                    with self.assertRaises(fake_utils.DownloadCancelled):
                        media.download_merged_video(
                            "https://www.youtube.com/watch?v=abc",
                            "137",
                            tmp,
                            lambda _: None,
                            cancelled,
                        )
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_cancel_right_before_move_does_not_leave_output(self):
        cancelled = Event()

        class FakeYDL:
            def __init__(self, options):
                self.options = options
                self._download_retcode = 0

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def extract_info(self, url, download=True):
                temp_dir = Path(self.options["outtmpl"]).parent
                merged = temp_dir / "Sample [abc].mp4"
                merged.write_bytes(b"merged")
                cancelled.set()
                return {"requested_downloads": [{"filepath": str(merged)}]}

        fake_yt_dlp, fake_utils = _make_fake_yt_dlp(FakeYDL)

        with tempfile.TemporaryDirectory() as tmp:
            with patch("pyvoyager.core.media.detect_ffmpeg_location", return_value="C:/fake/ffmpeg.exe"):
                with patch.dict(
                    sys.modules,
                    {"yt_dlp": fake_yt_dlp, "yt_dlp.utils": fake_utils, "imageio_ffmpeg": _make_fake_ffmpeg()},
                ):
                    with self.assertRaises(fake_utils.DownloadCancelled):
                        media.download_merged_video(
                            "https://www.youtube.com/watch?v=abc",
                            "137",
                            tmp,
                            lambda _: None,
                            cancelled,
                        )
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_missing_directory_and_missing_format_id(self):
        with self.assertRaises(media.VideoDownloadError) as ctx1:
            media.download_merged_video("https://example.com", "", ".", lambda _: None, Event())
        self.assertEqual(ctx1.exception.code, "format_unavailable")

        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "does-not-exist"
            with self.assertRaises(media.VideoDownloadError) as ctx2:
                media.download_merged_video("https://example.com", "137", missing, lambda _: None, Event())
            self.assertEqual(ctx2.exception.code, "permission")

    def test_nonzero_retcode_fails_and_cleans_up(self):
        class FakeYDL:
            def __init__(self, options):
                self.options = options
                self._download_retcode = 1

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def extract_info(self, url, download=True):
                temp_dir = Path(self.options["outtmpl"]).parent
                (temp_dir / "leftover.part").write_bytes(b"x")
                return {}

        fake_yt_dlp, fake_utils = _make_fake_yt_dlp(FakeYDL)
        with tempfile.TemporaryDirectory() as tmp:
            with patch("pyvoyager.core.media.detect_ffmpeg_location", return_value="C:/fake/ffmpeg.exe"):
                with patch.dict(
                    sys.modules,
                    {"yt_dlp": fake_yt_dlp, "yt_dlp.utils": fake_utils, "imageio_ffmpeg": _make_fake_ffmpeg()},
                ):
                    with self.assertRaises(media.VideoDownloadError):
                        media.download_merged_video(
                            "https://example.com", "137", tmp, lambda _: None, Event()
                        )
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_local_ffmpeg_mux_smoke(self):
        import imageio_ffmpeg

        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            video_only = tmp_path / "v.mp4"
            audio_only = tmp_path / "a.m4a"
            merged = tmp_path / "merged.mp4"

            subprocess.run(
                [
                    ffmpeg, "-y", "-f", "lavfi", "-i", "color=c=black:s=64x64:d=0.5",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(video_only),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            subprocess.run(
                [
                    ffmpeg, "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
                    "-t", "0.5", "-c:a", "aac", str(audio_only),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            subprocess.run(
                [
                    ffmpeg, "-y", "-i", str(video_only), "-i", str(audio_only),
                    "-c", "copy", str(merged),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            self.assertTrue(merged.is_file())
            self.assertGreater(merged.stat().st_size, 0)


class TestWorkersAndDialogLifecycle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_formats_worker_emits_403_message(self):
        worker = VideoFormatsWorker("https://www.youtube.com/watch?v=abc")
        errors = []
        worker.failed.connect(errors.append)
        with patch("pyvoyager.ui.video_download.video_formats", side_effect=RuntimeError("HTTP Error 403: Forbidden")):
            worker.run()
        QCoreApplication.processEvents()
        self.assertEqual(len(errors), 1)
        self.assertIn("HTTP 403", errors[0])
        self.assertIn("resmî indirme seçeneklerini", errors[0])

    def test_merged_worker_emits_completed_failed_and_silent_cancel(self):
        ok_worker = MergedVideoWorker("https://example.com", "137", "C:/out")
        completed = []
        failed = []
        ok_worker.completed.connect(completed.append)
        ok_worker.failed.connect(failed.append)
        with patch("pyvoyager.ui.video_download.download_merged_video", return_value="C:/out/video.mp4"):
            ok_worker.run()
        self.assertEqual(completed, ["C:/out/video.mp4"])
        self.assertEqual(failed, [])

        err_worker = MergedVideoWorker("https://example.com", "137", "C:/out")
        err_failed = []
        err_worker.failed.connect(err_failed.append)
        with patch("pyvoyager.ui.video_download.download_merged_video", side_effect=RuntimeError("HTTP Error 403: Forbidden")):
            err_worker.run()
        self.assertEqual(len(err_failed), 1)
        self.assertIn("HTTP 403", err_failed[0])

        class DownloadCancelled(Exception):
            pass

        cancel_worker = MergedVideoWorker("https://example.com", "137", "C:/out")
        cancel_completed = []
        cancel_failed = []
        cancel_worker.completed.connect(cancel_completed.append)
        cancel_worker.failed.connect(cancel_failed.append)
        with patch("pyvoyager.ui.video_download.download_merged_video", side_effect=DownloadCancelled("cancelled")):
            cancel_worker.run()
        self.assertEqual(cancel_completed, [])
        self.assertEqual(cancel_failed, [])

    def test_window_merge_dialog_handles_none_and_closes_before_messagebox(self):
        dummy = MagicMock(spec=PyVoyager)
        dummy._merge_dialog = None
        dummy._merge_worker = None
        dummy._merge_directory = "C:/out"
        dummy._close_merge_dialog = lambda: PyVoyager._close_merge_dialog(dummy)

        # Must not crash when dialog is already None.
        PyVoyager._update_merge_progress(dummy, 50)
        PyVoyager._update_merge_progress(dummy, -1)
        PyVoyager._update_merge_status(dummy, "Birleştiriliyor…")
        PyVoyager._merged_video_finished(dummy)

        # Programmatic close must NOT trigger worker cancellation.
        dialog = QProgressDialog("İndiriliyor…", "İptal", 0, 100)
        cancelled_flag = Event()
        dialog.canceled.connect(cancelled_flag.set)
        dummy._merge_dialog = dialog
        dialog.show()

        observed = {}

        def fake_warning(parent, title, text):
            observed["dialog_is_none"] = dummy._merge_dialog is None
            observed["dialog_hidden"] = not dialog.isVisible()
            observed["title"] = title
            observed["text"] = text

        http_403_msg = media.format_video_error(RuntimeError("HTTP Error 403: Forbidden"))
        with patch.object(QMessageBox, "warning", side_effect=fake_warning):
            PyVoyager._merged_video_failed(dummy, http_403_msg)

        self.assertTrue(observed["dialog_is_none"])
        self.assertTrue(observed["dialog_hidden"])
        self.assertFalse(cancelled_flag.is_set())
        self.assertIn("HTTP 403", observed["title"])
        self.assertIn("resmî indirme seçeneklerini", observed["text"])

        # Completed path closes dialog before showing info with saved path.
        dialog2 = QProgressDialog("İndiriliyor…", "İptal", 0, 100)
        dummy._merge_dialog = dialog2
        dialog2.show()
        info_observed = {}

        def fake_info(parent, title, text):
            info_observed["dialog_is_none"] = dummy._merge_dialog is None
            info_observed["text"] = text

        with patch.object(QMessageBox, "information", side_effect=fake_info):
            PyVoyager._merged_video_completed(dummy, "C:/out/final.mp4")

        self.assertTrue(info_observed["dialog_is_none"])
        self.assertIn("C:/out/final.mp4", info_observed["text"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
