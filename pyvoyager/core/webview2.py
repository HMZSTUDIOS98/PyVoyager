"""Microsoft Edge WebView2 native host widget for PyQt6 on Windows."""

import ctypes
from ctypes import wintypes
import logging
import os
import shutil
import sys
import tempfile

from PyQt6.QtCore import Qt, QTimer, QUrl, pyqtSignal
from PyQt6.QtWidgets import QVBoxLayout, QWidget

from .engine import find_webview2_loader

logger = logging.getLogger(__name__)

# COM / Win32 constants
S_OK = 0
E_NOINTERFACE = 0x80004002
COINIT_APARTMENTTHREADED = 0x2


def _com_call(obj_ptr: int, vtable_index: int, restype, *argtypes_and_args):
    """Invoke a COM method by vtable index on a raw COM interface pointer."""
    vtable = ctypes.cast(obj_ptr, ctypes.POINTER(ctypes.c_void_p)).contents.value
    fn_ptr = ctypes.cast(vtable, ctypes.POINTER(ctypes.c_void_p))[vtable_index]
    argtypes = [ctypes.c_void_p] + [a[0] for a in argtypes_and_args]
    args = [obj_ptr] + [a[1] for a in argtypes_and_args]
    proto = ctypes.WINFUNCTYPE(restype, *argtypes)
    return proto(fn_ptr)(*args)


def _com_release(obj_ptr: int):
    if obj_ptr:
        _com_call(obj_ptr, 2, ctypes.c_ulong)


def _com_addref(obj_ptr: int):
    if obj_ptr:
        _com_call(obj_ptr, 1, ctypes.c_ulong)


def _free_cotaskmem_str(ptr_value: int):
    if ptr_value:
        ctypes.windll.ole32.CoTaskMemFree(ctypes.c_void_p(ptr_value))


class _ComHandler:
    """Minimal IUnknown + Invoke(this, arg1, arg2) COM callback object."""

    def __init__(self, callback):
        self._callback = callback
        self._refcount = 1
        self._qi_fn = ctypes.WINFUNCTYPE(
            ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)
        )(self._query_interface)
        self._addref_fn = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(self._add_ref)
        self._release_fn = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(self._release)
        self._invoke_fn = ctypes.WINFUNCTYPE(
            ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p
        )(self._invoke)

        vtable_type = ctypes.c_void_p * 4
        self._vtable = vtable_type(
            ctypes.cast(self._qi_fn, ctypes.c_void_p),
            ctypes.cast(self._addref_fn, ctypes.c_void_p),
            ctypes.cast(self._release_fn, ctypes.c_void_p),
            ctypes.cast(self._invoke_fn, ctypes.c_void_p),
        )
        self._obj = ctypes.c_void_p(ctypes.addressof(self._vtable))
        self.ptr = ctypes.addressof(self._obj)

    def _query_interface(self, _this, _riid, ppv):
        if ppv:
            ppv[0] = self.ptr
            self._refcount += 1
            return S_OK
        return E_NOINTERFACE

    def _add_ref(self, _this):
        self._refcount += 1
        return self._refcount

    def _release(self, _this):
        self._refcount = max(0, self._refcount - 1)
        return self._refcount

    def _invoke(self, _this, arg1, arg2):
        try:
            self._callback(arg1, arg2)
        except Exception:
            logger.exception("WebView2 COM callback error")
        return S_OK


class WebView2Host(QWidget):
    """QWidget container hosting a native Microsoft Edge WebView2 HWND surface."""

    urlChanged = pyqtSignal(QUrl)
    titleChanged = pyqtSignal(str)
    loadStarted = pyqtSignal()
    loadFinished = pyqtSignal(bool)
    iconChanged = pyqtSignal(object)
    backend_unavailable = pyqtSignal(str)

    def __init__(self, homepage="https://www.google.com", user_data_dir="", incognito=False, parent=None):
        super().__init__(parent)
        self._homepage = homepage
        self._incognito = bool(incognito)
        self._temp_user_data_dir = ""
        if self._incognito and not user_data_dir:
            self._temp_user_data_dir = tempfile.mkdtemp(prefix="pyvoyager_wv2_incognito_")
            self._user_data_dir = self._temp_user_data_dir
        else:
            self._user_data_dir = user_data_dir
        self._current_url = QUrl(homepage)
        self._pending_url = QUrl(homepage) if homepage else QUrl()
        self._title = "Yeni Sekme"
        self._loader = None
        self._env_ptr = 0
        self._controller_ptr = 0
        self._webview_ptr = 0
        self._handlers = []
        self._tokens = []
        self._initializing = False
        self._initialized = False
        self._disposed = False
        self._can_go_back = False
        self._can_go_forward = False

        self.setAttribute(Qt.WidgetAttribute.WA_NativeWindow, True)
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(0)

    def is_available(self) -> bool:
        return sys.platform == "win32" and bool(find_webview2_loader())

    def load_loader(self):
        if self._loader is not None:
            return self._loader
        loader_path = find_webview2_loader()
        if not loader_path or not os.path.isfile(loader_path):
            reason = "WebView2Loader.dll bulunamadı."
            self.backend_unavailable.emit(reason)
            return None
        try:
            dll = ctypes.WinDLL(loader_path)
            if not hasattr(dll, "CreateCoreWebView2EnvironmentWithOptions"):
                raise AttributeError("CreateCoreWebView2EnvironmentWithOptions eksik")
            self._loader = dll
            return dll
        except Exception as exc:
            logger.warning("WebView2Loader yüklenemedi: %s", exc)
            self.backend_unavailable.emit(str(exc))
            return None

    def showEvent(self, event):
        super().showEvent(event)
        if not self._initialized and not self._initializing and not self._disposed:
            QTimer.singleShot(0, self.initialize)
        else:
            self._sync_bounds()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._sync_bounds()

    def initialize(self) -> bool:
        if self._initialized or self._initializing or self._disposed:
            return self._initialized
        dll = self.load_loader()
        if dll is None:
            return False

        self._initializing = True
        try:
            ctypes.windll.ole32.CoInitializeEx(None, COINIT_APARTMENTTHREADED)
        except Exception:
            pass

        env_handler = _ComHandler(self._on_environment_created)
        self._handlers.append(env_handler)

        create_env = dll.CreateCoreWebView2EnvironmentWithOptions
        create_env.argtypes = [
            ctypes.c_wchar_p,
            ctypes.c_wchar_p,
            ctypes.c_void_p,
            ctypes.c_void_p,
        ]
        create_env.restype = ctypes.c_long

        user_data = self._user_data_dir or None
        if user_data:
            os.makedirs(user_data, exist_ok=True)
        hr = create_env(None, user_data, None, env_handler.ptr)
        if hr < 0:
            self._initializing = False
            msg = f"WebView2 ortamı başlatılamadı (0x{hr & 0xFFFFFFFF:08X})."
            logger.warning(msg)
            self.backend_unavailable.emit(msg)
            return False
        return True

    def _on_environment_created(self, hr_ptr, env_ptr):
        hr = ctypes.c_long(hr_ptr or 0).value
        if self._disposed or hr < 0 or not env_ptr:
            self._initializing = False
            self.backend_unavailable.emit(
                f"WebView2 ortamı oluşturulamadı (0x{hr & 0xFFFFFFFF:08X})."
            )
            return

        _com_addref(env_ptr)
        self._env_ptr = env_ptr

        ctrl_handler = _ComHandler(self._on_controller_created)
        self._handlers.append(ctrl_handler)

        hwnd = int(self.winId())
        hr_ctrl = _com_call(
            self._env_ptr,
            3,  # CreateCoreWebView2Controller
            ctypes.c_long,
            (wintypes.HWND, hwnd),
            (ctypes.c_void_p, ctrl_handler.ptr),
        )
        if hr_ctrl < 0:
            self._initializing = False
            self.backend_unavailable.emit(
                f"WebView2 denetleyicisi başlatılamadı (0x{hr_ctrl & 0xFFFFFFFF:08X})."
            )

    def _on_controller_created(self, hr_ptr, controller_ptr):
        hr = ctypes.c_long(hr_ptr or 0).value
        if self._disposed or hr < 0 or not controller_ptr:
            self._initializing = False
            self.backend_unavailable.emit(
                f"WebView2 denetleyicisi oluşturulamadı (0x{hr & 0xFFFFFFFF:08X})."
            )
            return

        _com_addref(controller_ptr)
        self._controller_ptr = controller_ptr

        wv_out = ctypes.c_void_p()
        hr_wv = _com_call(
            self._controller_ptr,
            25,  # get_CoreWebView2
            ctypes.c_long,
            (ctypes.POINTER(ctypes.c_void_p), ctypes.byref(wv_out)),
        )
        if hr_wv < 0 or not wv_out.value:
            self._initializing = False
            self.backend_unavailable.emit("CoreWebView2 arayüzü alınamadı.")
            return

        self._webview_ptr = wv_out.value
        self._initializing = False
        self._initialized = True

        self._wire_events()
        _com_call(self._controller_ptr, 4, ctypes.c_long, (wintypes.BOOL, True))  # put_IsVisible
        self._sync_bounds()

        target = self._pending_url.toString() if self._pending_url.isValid() else self._homepage
        if target:
            self._navigate_raw(target)

    def _wire_events(self):
        if not self._webview_ptr:
            return
        events = [
            (7, self._on_navigation_starting),   # add_NavigationStarting
            (11, self._on_source_changed),       # add_SourceChanged
            (15, self._on_navigation_completed), # add_NavigationCompleted
            (46, self._on_title_changed),        # add_DocumentTitleChanged
        ]
        for vtable_idx, cb in events:
            handler = _ComHandler(cb)
            self._handlers.append(handler)
            token = ctypes.c_int64()
            _com_call(
                self._webview_ptr,
                vtable_idx,
                ctypes.c_long,
                (ctypes.c_void_p, handler.ptr),
                (ctypes.POINTER(ctypes.c_int64), ctypes.byref(token)),
            )
            self._tokens.append((vtable_idx + 1, token))

    def _on_navigation_starting(self, _sender, _args):
        self.loadStarted.emit()

    def _on_source_changed(self, _sender, _args):
        if not self._webview_ptr:
            return
        uri_ptr = ctypes.c_wchar_p()
        hr = _com_call(
            self._webview_ptr,
            4,  # get_Source
            ctypes.c_long,
            (ctypes.POINTER(ctypes.c_wchar_p), ctypes.byref(uri_ptr)),
        )
        if hr >= 0 and uri_ptr.value:
            self._current_url = QUrl(uri_ptr.value)
            _free_cotaskmem_str(ctypes.cast(uri_ptr, ctypes.c_void_p).value)
            self.urlChanged.emit(QUrl(self._current_url))

    def _on_navigation_completed(self, _sender, _args):
        self._refresh_nav_state()
        self._on_source_changed(None, None)
        self.loadFinished.emit(True)

    def _on_title_changed(self, _sender, _args):
        if not self._webview_ptr:
            return
        title_ptr = ctypes.c_wchar_p()
        hr = _com_call(
            self._webview_ptr,
            48,  # get_DocumentTitle
            ctypes.c_long,
            (ctypes.POINTER(ctypes.c_wchar_p), ctypes.byref(title_ptr)),
        )
        if hr >= 0 and title_ptr.value is not None:
            self._title = str(title_ptr.value) or "Yeni Sekme"
            _free_cotaskmem_str(ctypes.cast(title_ptr, ctypes.c_void_p).value)
            self.titleChanged.emit(self._title)

    def _refresh_nav_state(self):
        if not self._webview_ptr:
            return
        b_back = wintypes.BOOL()
        b_fwd = wintypes.BOOL()
        if _com_call(self._webview_ptr, 38, ctypes.c_long, (ctypes.POINTER(wintypes.BOOL), ctypes.byref(b_back))) >= 0:
            self._can_go_back = bool(b_back.value)
        if _com_call(self._webview_ptr, 39, ctypes.c_long, (ctypes.POINTER(wintypes.BOOL), ctypes.byref(b_fwd))) >= 0:
            self._can_go_forward = bool(b_fwd.value)

    def _sync_bounds(self):
        if not self._controller_ptr:
            return
        dpr = max(1.0, float(self.devicePixelRatioF()))
        rect = wintypes.RECT(0, 0, int(self.width() * dpr), int(self.height() * dpr))
        _com_call(
            self._controller_ptr,
            6,  # put_Bounds
            ctypes.c_long,
            (ctypes.POINTER(wintypes.RECT), ctypes.byref(rect)),
        )

    def _navigate_raw(self, url_str: str):
        if not self._webview_ptr:
            return
        _com_call(
            self._webview_ptr,
            5,  # Navigate
            ctypes.c_long,
            (ctypes.c_wchar_p, url_str),
        )

    def setUrl(self, url: QUrl):
        qurl = QUrl(url)
        self._pending_url = qurl
        self._current_url = qurl
        if self._webview_ptr:
            self._navigate_raw(qurl.toString())
        else:
            self.urlChanged.emit(QUrl(qurl))

    def setHtml(self, html: str, base_url: QUrl | None = None):
        if base_url is not None:
            self._current_url = QUrl(base_url)
        if self._webview_ptr:
            _com_call(
                self._webview_ptr,
                6,  # NavigateToString
                ctypes.c_long,
                (ctypes.c_wchar_p, html),
            )

    def url(self) -> QUrl:
        return QUrl(self._current_url)

    def title(self) -> str:
        return self._title

    def canGoBack(self) -> bool:
        return self._can_go_back

    def canGoForward(self) -> bool:
        return self._can_go_forward

    def back(self):
        if self._webview_ptr:
            _com_call(self._webview_ptr, 40, ctypes.c_long)

    def forward(self):
        if self._webview_ptr:
            _com_call(self._webview_ptr, 41, ctypes.c_long)

    def reload(self):
        if self._webview_ptr:
            _com_call(self._webview_ptr, 31, ctypes.c_long)
        else:
            self.loadStarted.emit()
            self.loadFinished.emit(True)

    def stop(self):
        if self._webview_ptr:
            _com_call(self._webview_ptr, 43, ctypes.c_long)

    def setZoomFactor(self, factor: float):
        if self._controller_ptr:
            _com_call(self._controller_ptr, 8, ctypes.c_long, (ctypes.c_double, float(factor)))

    def zoomFactor(self) -> float:
        if not self._controller_ptr:
            return 1.0
        factor = ctypes.c_double(1.0)
        if _com_call(self._controller_ptr, 7, ctypes.c_long, (ctypes.POINTER(ctypes.c_double), ctypes.byref(factor))) >= 0:
            return float(factor.value)
        return 1.0

    def open_devtools(self):
        if self._webview_ptr:
            _com_call(self._webview_ptr, 51, ctypes.c_long)

    def closeEvent(self, event):
        self.dispose()
        super().closeEvent(event)

    def dispose(self):
        if self._disposed:
            return
        self._disposed = True
        if self._controller_ptr:
            try:
                _com_call(self._controller_ptr, 24, ctypes.c_long)  # Close
            except Exception:
                pass
            _com_release(self._controller_ptr)
            self._controller_ptr = 0
        if self._webview_ptr:
            _com_release(self._webview_ptr)
            self._webview_ptr = 0
        if self._env_ptr:
            _com_release(self._env_ptr)
            self._env_ptr = 0
        self._handlers.clear()
        if self._temp_user_data_dir and os.path.isdir(self._temp_user_data_dir):
            shutil.rmtree(self._temp_user_data_dir, ignore_errors=True)
            self._temp_user_data_dir = ""
