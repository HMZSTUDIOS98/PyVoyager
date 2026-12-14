"""Locate and launch the installed Cloudflare WARP desktop client."""

import os
import winreg

from PyQt6.QtCore import QProcess


_WARP_EXE_NAMES = ("Cloudflare WARP.exe", "Cloudflare One Client.exe")
_UNINSTALL_ROOTS = (
    winreg.HKEY_LOCAL_MACHINE,
    winreg.HKEY_CURRENT_USER,
)
_UNINSTALL_PATHS = (
    r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall",
    r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall",
)


def _existing_executable(directory):
    if not directory:
        return ""
    for name in _WARP_EXE_NAMES:
        candidate = os.path.join(directory, name)
        if os.path.isfile(candidate):
            return candidate
    return ""


def find_warp_executable():
    """Return the WARP GUI path from its standard install path or registry."""
    program_roots = {
        os.environ.get("ProgramW6432", ""),
        os.environ.get("ProgramFiles", ""),
        os.environ.get("ProgramFiles(x86)", ""),
    }
    for root in program_roots:
        path = _existing_executable(os.path.join(root, "Cloudflare", "Cloudflare WARP"))
        if path:
            return path

    for hive in _UNINSTALL_ROOTS:
        for registry_path in _UNINSTALL_PATHS:
            try:
                with winreg.OpenKey(hive, registry_path) as uninstall_root:
                    subkey_count = winreg.QueryInfoKey(uninstall_root)[0]
                    for index in range(subkey_count):
                        try:
                            subkey_name = winreg.EnumKey(uninstall_root, index)
                            with winreg.OpenKey(uninstall_root, subkey_name) as entry:
                                display_name = winreg.QueryValueEx(entry, "DisplayName")[0]
                                if "cloudflare" not in display_name.lower():
                                    continue
                                install_dir = ""
                                try:
                                    install_dir = winreg.QueryValueEx(entry, "InstallLocation")[0]
                                except OSError:
                                    pass
                                path = _existing_executable(install_dir)
                                if path:
                                    return path
                        except OSError:
                            continue
            except OSError:
                continue
    return ""


def launch_warp():
    executable = find_warp_executable()
    if not executable:
        return False
    started, _process_id = QProcess.startDetached(executable, [], os.path.dirname(executable))
    return started
