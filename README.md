# PyVoyager

PyVoyager is a modular PyQt6 browser. The current application entry point is
`pyvoyager/__main__.py`; the older single-file `PyVoyager.py` is kept at the
project root for reference.

Run the modular application from the project root using either entry point:

```powershell
python main.py
```

or:

```powershell
python -m pyvoyager
```

VS Code can also run the package entry file directly:

```powershell
python pyvoyager/__main__.py
```

Check the latest GitHub Release from the repository saved in Settings:

```powershell
python -m pyvoyager.core.updater
```

Or provide a repository directly and optionally open its release page:

```powershell
python -m pyvoyager.core.updater owner/repository --open
```

## Internet Download Manager

Enable IDM in **Settings > General** and select `IDMan.exe` if it is not found
automatically. HTTP, HTTPS, and FTP download URLs are handed to IDM through its
documented command-line interface; IDM can resume downloads when the server
supports resuming. Browser-created `blob:`/`data:` downloads stay in QtWebEngine.
The command-line handoff does not transfer browser cookies or authorization
headers, so downloads that require an authenticated browser session may fail in
IDM.

## Project structure

- `pyvoyager/core/`: runtime, browser profile setup, and release checking.
- `pyvoyager/ui/`: main window, browser tabs, settings, and downloads.
- `pyvoyager/extensions/`: Chrome Web Store installation and extension management.
- `pyvoyager/assets/`: application icon and download animation.
- `installer/`: Inno Setup script and installer build tools.
- `PyVoyager.py`: legacy single-file version, retained for reference.

## Browser features

- Bookmarks, browsing history, and a reading list are available from the toolbar.
- Open tabs are restored at the next normal launch.
- **Gizli pencere** uses an in-memory profile and does not save browsing history or session tabs.
- Search tabs from the toolbar and toggle audio for the active tab.
- Download entries stay visible after finishing until dismissed. IDM handoff may not work for downloads requiring the browser's login session.
- TLS certificate errors block the page and show a warning; the browser does not silently bypass certificate validation.

## Internet Download Manager

Enable IDM in **Settings > General** and select `IDMan.exe` if it is not found
automatically. HTTP, HTTPS, and FTP URLs are handed to IDM. Resuming after a
connection drop depends on the remote server supporting resume requests. IDM's
command-line handoff does not include browser cookies or authorization headers,
so authenticated downloads may fail; browser-generated `blob:` and `data:` URLs
remain with QtWebEngine.
