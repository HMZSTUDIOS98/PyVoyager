import os
import sys

from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication

if __package__ in (None, ""):
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sys.path.insert(0, project_root)
    from pyvoyager.core import runtime
else:
    from .core import runtime


def _install_qt_message_filter():
    """Suppress noisy Qt/Chromium/JS console messages that clutter stderr."""
    from PyQt6.QtCore import QtMsgType, qInstallMessageHandler

    # Messages that are harmless and can be silently dropped
    _IGNORED_SUBSTRINGS = (
        "Unrecognized feature:",          # web-share, etc. — Permissions Policy noise
        "Failed to create WebGPU",        # WebGPU not supported in QtWebEngine
        "was preloaded using link preload but not used",  # YouTube preload hints
        "Invalid total_dict_size",        # Chromium SQLite compression dict bug
        "generate_204",                   # YouTube 204 preload probes
        "NetworkServiceInProcess",        # Internal Chromium process log
    )

    def _handler(msg_type, context, message):
        if msg_type in (QtMsgType.QtDebugMsg, QtMsgType.QtInfoMsg):
            return  # always suppress debug/info
        if any(s in message for s in _IGNORED_SUBSTRINGS):
            return
        # Pass through warnings, critical, and fatal
        print(message, file=sys.stderr)

    qInstallMessageHandler(_handler)


def _install_crash_logger():
    """Log unhandled Python exceptions to crash.log instead of silently dying in console=False builds."""
    import datetime
    import traceback

    def _hook(exc_type, exc_value, exc_tb):
        formatted = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        try:
            local_app = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
            log_dir = os.path.join(local_app, "PyVoyager")
            os.makedirs(log_dir, exist_ok=True)
            log_path = os.path.join(log_dir, "crash.log")
            with open(log_path, "a", encoding="utf-8") as handle:
                handle.write(f"\n--- {datetime.datetime.now().isoformat()} ---\n{formatted}")
        except Exception:
            pass
        if sys.stderr is not None:
            try:
                sys.stderr.write(formatted)
            except Exception:
                pass

    sys.excepthook = _hook


def main():
    _install_crash_logger()
    _install_qt_message_filter()
    # Chromium flags must exist before WebEngine loads.
    runtime.REMOTE_DEBUGGING_PORT = runtime.configure_remote_debugging()
    if __package__ in (None, ""):
        from pyvoyager.ui.window import PyVoyager
    else:
        from .ui.window import PyVoyager

    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon(runtime.APP_ICON_PATH))
    incognito = any(arg in ("--incognito", "--private") for arg in sys.argv[1:])
    window = PyVoyager(incognito=incognito)
    window.show()
    from PyQt6.QtCore import QUrl
    for argument in sys.argv[1:]:
        if argument in ("--incognito", "--private"):
            continue
        lower = argument.lower()
        if lower.startswith(("http://", "https://", "file://")):
            window.add_new_tab(argument)
        elif os.path.isfile(argument) and lower.endswith((".html", ".htm")):
            window.add_new_tab(QUrl.fromLocalFile(os.path.abspath(argument)).toString())
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
