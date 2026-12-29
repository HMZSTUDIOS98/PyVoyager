# Changelog

## 0.3.2 — Stability, Desktop-Mobile Compatibility & Browser Polish

### Added

- **`voyager://bookmarks` Internal Page & Portable Profile Backup:** Searchable in-tab bookmarks manager with `PyVoyager-backup.json` export/import (bookmarks, quick notes, and core preferences in a shared Desktop/Android JSON schema).
- **Tab Gestures & Management:** Middle-click to close tabs, double-click empty tab strip space to open a new tab, right-click **Duplicate Tab**, **Close Tabs to Right**, **Send to Phone (QR)**, and `Ctrl+Shift+A` Quick Tab Switcher.
- **Omnibox Autocomplete, Lock Site Info Menu, PDF Export & Drag-and-Drop:** Address bar autocomplete from bookmarks, history, and `voyager://` routes; clickable lock icon site info menu (HTTPS status, zoom reset, QR share, per-site storage clear); **Save Page as PDF** (`printToPdf`); `Ctrl+Shift+C` clean link copy; drag-and-drop local files (`.html`, `.pdf`, images, `.mp4`) into the window; and a **Open crash log (`crash.log`)** diagnostics button in Settings.

### Fixed

- Fixed `SettingsDialog` crash (`NameError: QIcon` → `Qt6Core.dll 0xc0000409`) when opening Settings while signed in with Google, and added a global `crash.log` exception hook for `console=False` builds.
- Fixed `capture_screenshot()` on `voyager://` internal tabs, live stylesheet refresh inside `voyager://settings` when switching themes, and `add_new_tab("voyager://...")` routing.
- Removed emoji prefixes from tab titles in favor of clean text labels (`[Ses]`, `[Sessiz]`, `[Uyuyor]`) and vector icons.

## 0.3.1 — Packaging & OAuth Bundling Fix

### Fixed

- Updated `PyVoyager.spec` to automatically bundle local `pyvoyager/login/client_secret_*.json` and all lazily imported `0.3.0` modules (`QtMultimedia`, `QtPrintSupport`, `QtSvg`, `spectre`, `internal_pages`, `quick_tools`, `google_auth`, `webview2`) into PyInstaller builds while keeping secrets out of Git.
- Extended `find_client_secret_file()` to also check frozen executable directories (`pyvoyager/login` and `_internal/pyvoyager/login`).

## 0.3.0 — Accounts, Forsaken Spectre, WebView2 & Performance

### Added

- **Google Sign-In & Profile Menu:** OAuth 2.0 (PKCE + local loopback) authentication via `pyvoyager/login/`, Windows DPAPI token encryption, silent `refresh_token` renewal, 4-color Google logo when signed out, circular cached profile avatars when signed in, auto-closing OAuth tab, and an Account card in Settings.
- **Spectre Corruption (Roblox Forsaken Summer Games 4-Phase Edition):** 4 distinct full-browser phases (`Week 1 → Week 4`) with unique palettes, window titles, QSS frames, 4 custom SVG Settings banners, 4 phase icons + phase-corrupted toolbar icon engine, interactive `???` + heat-vision easter egg, takeover transition + audio, secret `???` / `spectre://status` dossier page, and Spectre offline/error screen.
- **Chrome-style `voyager://` Internal Pages:** `voyager://settings`, `voyager://downloads`, `voyager://extensions`, `voyager://history`, and `voyager://shortcuts` (`F1`) now open directly as browser tabs.
- **Automatic Background Updates:** Verified SHA-256 updates download silently in the background and install automatically on restart or exit with silent relaunch support in Inno Setup.
- **WebView2 Downloads & Parity:** Bridged WebView2 `DownloadStarting` (`ICoreWebView2_4`) directly into PyVoyager's Qt Downloads panel (hiding Edge's native popup), plus `target="_blank"` new tabs, `Ctrl+F` find-in-page, `Ctrl+P` printing, and "Open" / "Reveal in folder" download actions.
- **Address Bar Privacy Shield & Clean Link Copy:** Per-site tracker counter, one-click per-site allow/block toggle, and tracking-parameter link cleaner (`utm_*`, `fbclid`, `gclid`, `si`).
- **Productivity & UI Polish:** Floating Chrome-style status pill, hover-only inactive tab close buttons, centered live-filtering Command Palette (`Ctrl+K`), Sleeping Tabs + one-click Game Mode, Split View (`Ctrl+Shift+S`), Mini Media Controls & PiP, Right-side Quick Notes drawer (`Ctrl+Shift+M`), Offline ISO/IEC 18004 QR Code sharing, and live tab audio indicators (`🔊` / `🔇` + `Ctrl+M`).

### Fixed & Hardened

- Upgraded "Clear browsing data" (`Ctrl+Shift+Delete` and Settings) to wipe cookies, active website sessions, cache, DOM/site storage, WebView2 profile data, history, closed tabs, and PyVoyager's Google session.
- Sanitized downloaded filenames against Windows reserved names and invalid characters, restricted bookmark imports to `http`/`https`, enforced `NoLessSafeRedirectPolicy` on update downloads, and protected `client_secret_*.json` in `.gitignore`.
- Re-enabled Chromium client-side phishing protection, fixed WebView2 `setHtml()` buffering and `CoTaskMemFree` pointer handling, guarded `page()` calls in find/reading mode, eliminated the 60-second stylesheet growth bug, and cleaned up background workers on window close.

## 0.2.1 — Browser tools

- Startup preparation screen with a Spawn animation. Place an optional Spawn.gif in pyvoyager/assets.
- Local HTML opening, page search, reading view and per-site zoom.
- New-tab dashboard with a clock and editable shortcuts.
- Tab group labels and colors, command menu and configurable shortcuts.
- Theme gallery and a date-limited Forsaken Spectre Corruption theme.
- Extension catalog with category and name filters.

The Forsaken theme uses a configurable anniversary date and a 30-day window. Official artwork and collaboration approval remain pending. The extension catalog is empty until entries are supplied in pyvoyager/assets/catalog.json.

## 0.2.0 — Feature release

### Added

- Added a redesigned tab strip with pinned tabs, tab reordering, and a dedicated new-tab button.
- Added bookmark import and export, plus updated settings and download panels.
- Added a Cloudflare WARP shortcut. Setup downloads and installs Cloudflare's latest stable client when it is not already installed.

### Improved

- Left DNS resolution to Windows and installed VPN or DNS apps instead of routing browser traffic through PyVoyager's own DNS proxy.
- Fixed WebEngine profile shutdown ordering so pages are released before their profiles.

## 0.1.1 — Patch release

### Improved

- Reworked the top navigation bar around a wide address/search field; secondary tools now live in an overflow menu.
- Reorganized Settings into General, Appearance, Tabs and Privacy, Downloads, Extensions, and Updates sections.
- Synchronized the app's light/dark preference across open tabs and private windows.
- Added an optional Qt WebEngine Force Dark setting for pages without their own dark theme.
- Added controls to restore the previous tab session and clear saved browsing history.
- Replaced the blocking update dialog with an in-app notice offering release notes, install, and dismiss actions.

## 0.1.0 — First stable release

- Published PyVoyager as an open-source project under GPL-3.0.
- Added the Windows installer and GitHub Releases update source.
