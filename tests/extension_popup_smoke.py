"""Exercise a local Qt WebEngine extension popup with a temporary profile."""

import json
import sys
import tempfile
from pathlib import Path

from PyQt6.QtCore import QTimer, QUrl
from PyQt6.QtWebEngineCore import QWebEngineExtensionInfo, QWebEnginePage, QWebEngineProfile
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWidgets import QApplication


def main():
    app = QApplication(sys.argv)
    result = [1]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
        root = Path(temporary)
        extension = root / "example"
        extension.mkdir()
        (extension / "manifest.json").write_text(json.dumps({
            "manifest_version": 3,
            "name": "Popup smoke test",
            "version": "1.0",
            "action": {"default_popup": "popup.html"},
        }), encoding="utf-8")
        (extension / "popup.html").write_text(
            "<!doctype html><title>Popup ready</title><p>Popup ready</p>",
            encoding="utf-8",
        )
        profile = QWebEngineProfile("popup-smoke", app)
        profile.setPersistentStoragePath(str(root / "profile"))
        profile.setCachePath(str(root / "cache"))
        manager = profile.extensionManager()
        view = QWebEngineView()
        view.setPage(QWebEnginePage(profile, view))

        def page_loaded(ok):
            print(f"popup page loaded: {ok}; title: {view.title()}", flush=True)
            if ok and view.title() == "Popup ready":
                result[0] = 0
            app.quit()

        def extension_loaded(info):
            print(f"extension loaded: {info.isLoaded()}; error: {info.error()}", flush=True)
            if not info.isLoaded():
                app.quit()
                return
            saved = QWebEngineExtensionInfo(info)
            QTimer.singleShot(0, lambda: enable_extension(saved))

        def enable_extension(info):
            matches = [item for item in manager.extensions() if item.path() == info.path()]
            print(f"matching manager entries: {len(matches)}", flush=True)
            if not matches:
                app.quit()
                return
            info = matches[0]
            if "--skip-enable" not in sys.argv:
                manager.setExtensionEnabled(info, True)
            url = info.actionPopupUrl()
            print(f"enabled: {info.isEnabled()}; popup URL: {url.toString()}", flush=True)
            if url.isEmpty():
                app.quit()
                return
            view.loadFinished.connect(page_loaded)
            view.setUrl(url)

        def timeout():
            print("Timed out waiting for Qt WebEngine", flush=True)
            app.quit()

        if "--install" in sys.argv:
            manager.installFinished.connect(extension_loaded)
        else:
            manager.loadFinished.connect(extension_loaded)
        QTimer.singleShot(30000, timeout)
        def start_extension(_ok):
            view.loadFinished.disconnect(start_extension)
            if "--install" in sys.argv:
                manager.installExtension(str(extension))
            else:
                manager.loadExtension(str(extension))

        view.loadFinished.connect(start_extension)
        view.show()
        view.setUrl(QUrl("about:blank"))
        app.exec()
        view.close()
        view.deleteLater()
        app.processEvents()
        profile.deleteLater()
        app.processEvents()
    return result[0]


if __name__ == "__main__":
    sys.exit(main())
