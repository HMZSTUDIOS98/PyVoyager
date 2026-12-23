import json
from datetime import date
import os
import re
import socket
from http.client import HTTPConnection

import websocket
from PyQt6.QtCore import QThread

APP_VERSION = "0.2.1"
APP_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_ASSETS_DIR = os.path.join(APP_ROOT, "assets")
APP_ICON_PATH = os.path.join(APP_ASSETS_DIR, "brand", "PyVoyager-Logo.ico")
IDM_EXECUTABLE_NAME = "IDMan.exe"
CDP_ALLOWED_ORIGIN = "http://pyvoyager.invalid"
REMOTE_DEBUGGING_PORT = None

THEME_COLORS = {
    "dark": {
        "window": "#101925", "surface": "#192638", "raised": "#24354A",
        "text": "#E7F0FC", "muted": "#A4B5CB", "border": "#354960",
        "accent": "#72D8C5", "selected_text": "#10251F",
    },
    "forsaken": {
        "window": "#170F13", "surface": "#24171D", "raised": "#35232B",
        "text": "#F8E9E8", "muted": "#C7A5A8", "border": "#51333D",
        "accent": "#E66B70", "selected_text": "#260D12",
    },
    "spectre": {
        "window": "#100D1C", "surface": "#1D1830", "raised": "#302344",
        "text": "#F0E9FF", "muted": "#B7A8D1", "border": "#493760",
        "accent": "#BD8CFF", "selected_text": "#1C102D",
    },
    "light": {
        "window": "#E9F0F5", "surface": "#FFFFFF", "raised": "#DCE8EF",
        "text": "#182C40", "muted": "#50677B", "border": "#B6C9D6",
        "accent": "#16786B", "selected_text": "#FFFFFF",
    },
}


def spectre_available(today=None):
    """Season runs from December 25 until February 25, local time."""
    today = today or date.today()
    return (today.month, today.day) >= (12, 25) or (today.month, today.day) < (2, 25)


def valid_theme(theme, today=None):
    return theme in THEME_COLORS and (theme != "spectre" or spectre_available(today))


def default_idm_executable():
    install_directories = (
        os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
        os.environ.get("ProgramFiles", r"C:\Program Files"),
    )
    candidates = [
        os.path.join(directory, "Internet Download Manager", IDM_EXECUTABLE_NAME)
        for directory in install_directories
    ]
    return next((path for path in candidates if os.path.isfile(path)), candidates[0])


def configure_remote_debugging():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]

    os.environ["QTWEBENGINE_REMOTE_DEBUGGING"] = f"127.0.0.1:{port}"
    chromium_flags = os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "")
    chromium_flags = re.sub(
        r"(?:^|\s)--remote-allow-origins(?:=\S+)?", "", chromium_flags
    ).strip()

    # Suppress noisy Chromium internals:
    # - CompressionDictionaryTransport: fixes "Invalid total_dict_size" SQLite error
    # - Prerender2: reduces spurious preload warnings on YouTube/Google
    # - WebGPU: "Failed to create WebGPU Context Provider" (not supported in QtWebEngine)
    # - WebShare: suppresses "Unrecognized feature: 'web-share'" permissions policy log
    # - AutofillEnableExpirationDateImprovements: noisy autofill internals
    extra_flags = " ".join([
        "--disable-features=CompressionDictionaryTransport,Prerender2,WebGPU,"
        "WebShare,AutofillEnableExpirationDateImprovements,"
        "OptimizationHints,MediaRouter,DialMediaRouteProvider",
        "--disable-background-networking",
        "--disable-client-side-phishing-detection",
        "--disable-sync",
        "--metrics-recording-only",
        "--no-first-run",
        "--log-level=3",          # Only show FATAL in Chromium process log
        "--silent-debugger-extension-api",
        "--enable-features=NetworkServiceInProcess2",
    ])

    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = (
        f"{chromium_flags} --remote-allow-origins={CDP_ALLOWED_ORIGIN} {extra_flags}"
    ).strip()
    return port


class ColorSchemeSyncWorker(QThread):
    def __init__(self, port, color_scheme, connections, parent=None):
        super().__init__(parent)
        self.port = port
        self.color_scheme = color_scheme
        self.connections = dict(connections)

    def run(self):
        http_connection = HTTPConnection("127.0.0.1", self.port, timeout=1)
        try:
            http_connection.request("GET", "/json/list")
            response = http_connection.getresponse()
            if response.status != 200:
                return
            targets = json.loads(response.read())
        except Exception:
            return
        finally:
            http_connection.close()

        active_target_ids = set()
        for target in targets:
            target_id = target.get("id")
            if (
                target.get("type") != "page"
                or not target_id
                or not target.get("webSocketDebuggerUrl")
            ):
                continue
            active_target_ids.add(target_id)
            connection = self.connections.get(target_id)
            try:
                if connection is None:
                    connection = websocket.create_connection(
                        target["webSocketDebuggerUrl"],
                        timeout=1,
                        origin=CDP_ALLOWED_ORIGIN,
                    )
                    self.connections[target_id] = connection
                connection.send(json.dumps({
                    "id": 1,
                    "method": "Emulation.setEmulatedMedia",
                    "params": {
                        "features": [{
                            "name": "prefers-color-scheme",
                            "value": self.color_scheme,
                        }]
                    },
                }))
                result = json.loads(connection.recv())
                if "error" in result:
                    raise RuntimeError(result["error"])
            except Exception:
                if connection is not None:
                    connection.close()
                self.connections.pop(target_id, None)

        for target_id in set(self.connections) - active_target_ids:
            self.connections.pop(target_id).close()
