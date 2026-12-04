# PyVoyager

PyVoyager is a Windows desktop web browser built with Python, PyQt6, and Qt WebEngine. It brings everyday browsing tools—tabs, bookmarks, history, downloads, and extensions—into a small, keyboard-friendly desktop app. Its settings and browser data are stored locally through Qt's application settings and profile storage.

## Download

The current stable release is **0.1.1**. Download the Windows installer from the [PyVoyager 0.1.1 release page](https://github.com/HMZSTUDIOS98/PyVoyager/releases/tag/v0.1.1).

### What's new in 0.1.1

- A compact, Chrome-inspired navigation bar keeps the address field prominent and moves less-used tools into an overflow menu.
- Appearance, tab/privacy, downloads, extensions, and update options now have separate settings sections.
- Light and dark page preferences are synchronized across open tabs. An optional Force Dark setting can render pages dark even when a site does not provide a dark theme.
- Session restore can be switched off, and saved browsing history can be cleared from Settings.
- Update notices appear in a small in-app banner with release notes, install, and dismiss actions.

See [CHANGELOG.md](CHANGELOG.md) for the complete patch notes.

The installer supports first-time installation and detects an existing PyVoyager installation so you can update, repair, or remove it. Updates are checked when the browser starts and once an hour while it is open. When a newer release is found, PyVoyager can download its setup file, verify the SHA-256 digest published by GitHub, and open the installer after you confirm.

## What PyVoyager does

### Browse and manage tabs

- Visit web addresses or search from the address bar. Choose Google, Bing, or DuckDuckGo as the search engine.
- Use multiple tabs, restore the previous normal browsing session, and reopen recently closed tabs.
- Pin tabs, search open tabs by title or address, mute a tab, or close the other tabs from the tab context menu.
- Save a page as a screenshot.

### Keep a personal library

- Save pages to bookmarks or a reading list, and revisit pages from browsing history.
- Import and export bookmarks as JSON so you can back them up or move them.

### Manage downloads

- Choose a download folder and decide whether PyVoyager should ask where to save each file.
- View progress, transfer speed, and file size; pause or resume active downloads, and dismiss completed entries.
- Optionally hand HTTP, HTTPS, and FTP downloads to Internet Download Manager (IDM).

IDM does not receive the browser's cookies or authorization headers, so downloads that require a signed-in browser session may fail. Browser-generated `blob:` and `data:` downloads stay in PyVoyager.

### Use compatible browser extensions

- Install extensions from the Chrome Web Store using a store link or extension ID, or load an unpacked extension from disk.
- Review an extension's requested permissions, enable or disable it, and remove it.

Extension support depends on Qt WebEngine and the extension's APIs; some Chrome extensions may not work or may need a browser restart after installation. Extensions are unavailable in private windows.

### Choose appearance and privacy settings

- Switch between light and dark themes, set a home page, and choose a search engine.
- Keep all open pages in sync with the app's light/dark preference, or optionally use Qt WebEngine's Force Dark mode for sites without a dark theme.
- Choose whether normal browsing tabs are restored at startup, and clear saved browsing history from Settings.
- Open a private window with a separate in-memory web profile, memory cache, and non-persistent cookies. Private-window visits are not added to PyVoyager's saved history or restored tab session.

Private browsing limits data saved by PyVoyager on this device; it does not make web activity anonymous to websites, networks, or internet providers.

### Check pages safely

PyVoyager blocks pages with TLS certificate errors and displays a warning instead of silently bypassing certificate validation.

## Run from source

Use Python 3.13 and install the project dependencies:

```powershell
python -m pip install -r requirements.txt
```

Run the browser from the project root:

```powershell
python -m pyvoyager
```

You can also use `python main.py` or `python pyvoyager/__main__.py`.

## Build the Windows installer

Install PyInstaller in the active Python environment and install Inno Setup 7. Then run:

```powershell
python -m pip install pyinstaller
./build_setup.ps1
```

The script builds the onedir application with PyInstaller, then compiles `installer/setup.iss` with Inno Setup. The resulting installer is written to `.release-build/installer-output/`. The build script checks `D:\Inno Setup 7\ISCC.exe` first and also looks for Inno Setup in common Program Files folders.

## Project layout

- `pyvoyager/core/` — runtime paths, browser profile support, and GitHub release updater.
- `pyvoyager/ui/` — browser window, tabs, settings, and downloads.
- `pyvoyager/extensions/` — extension download, storage, and management.
- `pyvoyager/assets/` — application branding and installer art.
- `installer/setup.iss` — Inno Setup configuration, including update/repair/removal choices.
- `build_exe.ps1` and `build_setup.ps1` — Windows packaging scripts.

## License

PyVoyager is licensed under the GNU General Public License v3.0. See [LICENSE](LICENSE).
