# PyVoyager

PyVoyager is a Windows desktop web browser built with Python, PyQt6, and Qt WebEngine. It brings everyday browsing tools—tabs, bookmarks, history, downloads, and extensions—into a small, keyboard-friendly desktop app. Its settings and browser data are stored locally through Qt's application settings and profile storage.

## Download

The current stable release is **0.2.0**. Download the Windows installer from the [PyVoyager 0.2.0 release page](https://github.com/HMZSTUDIOS98/PyVoyager/releases/tag/v0.2.0).

### What's new in 0.2.0

- The tab strip supports pinned and reordered tabs, with a dedicated new-tab button.
- Bookmarks can be imported and exported, and Settings and Downloads have refreshed layouts.
- DNS follows Windows and any installed VPN or DNS app. A Cloudflare WARP shortcut opens the installed client.
- Setup installs the latest stable Cloudflare WARP client when it is missing.

See [CHANGELOG.md](CHANGELOG.md) for the complete patch notes.

The installer supports first-time installation and detects an existing PyVoyager installation so you can update, repair, or remove it. If Cloudflare WARP is missing, Setup downloads it from Cloudflare and installs it. Updates are checked when the browser starts and once an hour while it is open. When a newer release is found, PyVoyager can download its setup file, verify the SHA-256 digest published by GitHub, and open the installer after you confirm.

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
- Right-click a YouTube video page and choose **Bu videoyu indir…**. Select a
  **Video + ses · birleştir** format to download and merge video and audio in
  PyVoyager using yt-dlp and FFmpeg. The result is MP4 when compatible,
  otherwise MKV. These merged downloads run in PyVoyager; directly available
  combined formats and audio-only formats can be handed to IDM.
- When a video offers subtitles, choose a language or an automatic track
  after selecting the video format. PyVoyager saves an SRT file alongside
  the video and embeds a selectable subtitle track in the MKV file.
  Subtitled downloads are processed by PyVoyager with FFmpeg.

IDM does not receive the browser's cookies or authorization headers, so downloads that require a signed-in browser session may fail. Browser-generated `blob:` and `data:` downloads stay in PyVoyager.

### Use compatible browser extensions

- Load an unpacked extension from disk and manage installed extensions in PyVoyager.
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
