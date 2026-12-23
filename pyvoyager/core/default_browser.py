"""Windows default browser registration and status detection."""

import os
import sys

from . import runtime

PROG_ID = "PyVoyagerURL"
APP_NAME = "PyVoyager"
APP_DESCRIPTION = "PyVoyager Masaüstü Web Tarayıcısı"


def build_launch_command() -> str:
    """Build the shell open command used by Windows URL associations."""
    exe = os.path.abspath(sys.executable)
    if getattr(sys, "frozen", False):
        return f'"{exe}" "%1"'
    main_script = os.path.join(os.path.dirname(runtime.APP_ROOT), "main.py")
    if os.path.isfile(main_script):
        return f'"{exe}" "{main_script}" "%1"'
    return f'"{exe}" -m pyvoyager "%1"'


def is_default_browser() -> bool:
    """Return True when PyVoyager is the user's default HTTP and HTTPS handler."""
    if sys.platform != "win32":
        return False
    import winreg

    for scheme in ("http", "https"):
        subkey = rf"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\{scheme}\UserChoice"
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, subkey) as key:
                prog_id, _ = winreg.QueryValueEx(key, "ProgId")
                if str(prog_id) != PROG_ID:
                    return False
        except OSError:
            return False
    return True


def register_browser_capabilities() -> bool:
    """Register PyVoyager's per-user URL/HTML ProgID and StartMenuInternet entry."""
    if sys.platform != "win32":
        return False
    import ctypes
    import winreg

    command = build_launch_command()
    icon_value = f'"{runtime.APP_ICON_PATH}",0'
    capabilities_path = rf"Software\Clients\StartMenuInternet\{APP_NAME}\Capabilities"

    def set_value(root, path, name, value):
        with winreg.CreateKeyEx(root, path, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)

    try:
        # ProgID for http/https/html
        set_value(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{PROG_ID}", "", APP_NAME)
        set_value(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{PROG_ID}", "URL Protocol", "")
        set_value(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{PROG_ID}\DefaultIcon", "", icon_value)
        set_value(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{PROG_ID}\shell\open\command", "", command)

        # StartMenuInternet + RegisteredApplications so Windows Default Apps lists PyVoyager
        client_root = rf"Software\Clients\StartMenuInternet\{APP_NAME}"
        set_value(winreg.HKEY_CURRENT_USER, client_root, "", APP_NAME)
        set_value(winreg.HKEY_CURRENT_USER, rf"{client_root}\DefaultIcon", "", icon_value)
        set_value(winreg.HKEY_CURRENT_USER, rf"{client_root}\shell\open\command", "", command)

        set_value(winreg.HKEY_CURRENT_USER, capabilities_path, "ApplicationName", APP_NAME)
        set_value(winreg.HKEY_CURRENT_USER, capabilities_path, "ApplicationDescription", APP_DESCRIPTION)
        set_value(winreg.HKEY_CURRENT_USER, capabilities_path, "ApplicationIcon", icon_value)
        set_value(winreg.HKEY_CURRENT_USER, rf"{capabilities_path}\URLAssociations", "http", PROG_ID)
        set_value(winreg.HKEY_CURRENT_USER, rf"{capabilities_path}\URLAssociations", "https", PROG_ID)
        set_value(winreg.HKEY_CURRENT_USER, rf"{capabilities_path}\FileAssociations", ".html", PROG_ID)
        set_value(winreg.HKEY_CURRENT_USER, rf"{capabilities_path}\FileAssociations", ".htm", PROG_ID)

        set_value(
            winreg.HKEY_CURRENT_USER,
            r"Software\RegisteredApplications",
            APP_NAME,
            capabilities_path,
        )

        # Notify Windows Shell of association changes (SHCNE_ASSOCCHANGED = 0x08000000)
        try:
            ctypes.windll.shell32.SHChangeNotify(0x08000000, 0x0000, None, None)
        except Exception:
            pass
        return True
    except OSError:
        return False


def open_default_apps_settings() -> bool:
    """Register capabilities and open Windows Default Apps settings."""
    register_browser_capabilities()
    if sys.platform != "win32":
        return False
    try:
        os.startfile("ms-settings:defaultapps")
        return True
    except OSError:
        return False
