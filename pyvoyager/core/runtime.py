import json
import os
import re
import socket
from http.client import HTTPConnection

import websocket
from PyQt6.QtCore import QThread

APP_VERSION = "0.1.0-alpha.1"
APP_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_ASSETS_DIR = os.path.join(APP_ROOT, "assets")
APP_ICON_PATH = os.path.join(APP_ASSETS_DIR, "brand", "PyVoyager-Logo.ico")
IDM_EXECUTABLE_NAME = "IDMan.exe"
CDP_ALLOWED_ORIGIN = "http://pyvoyager.invalid"
REMOTE_DEBUGGING_PORT = None

THEME_COLORS = {
    "dark": {
        "window": "#202124", "surface": "#282C2F", "raised": "#323639",
        "text": "#E8EAED", "muted": "#AEB4BA", "border": "#454A50",
        "accent": "#8AB4F8", "selected_text": "#202124",
    },
    "light": {
        "window": "#F4F6F8", "surface": "#FFFFFF", "raised": "#E8EDF2",
        "text": "#202124", "muted": "#5F6368", "border": "#C7CDD4",
        "accent": "#1769AA", "selected_text": "#FFFFFF",
    },
}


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
        f"{chromium_flags} --remote-allow-origins={CDP_ALLOWED_ORIGIN} {extra_flags}".strip()
    )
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
