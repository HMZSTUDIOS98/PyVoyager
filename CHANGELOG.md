# Changelog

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
