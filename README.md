# Bookmarks

**A home for the things you mean to come back to.** Bookmarks is a local-first bookmark library for films, series, anime, books, audio, apps, videos, stories, and links. Keep the useful details, add a little context, and let future-you find it again.

[View the styled introduction](docs/)

![Bookmarks overview](docs/screenshots/bookmarks-overview.png)

## Get started

Bookmarks runs on macOS. You’ll need Python 3 (and `swiftc` from Xcode Command Line Tools if you want to rebuild the native Touch ID authentication helper for revealing private items).

1. Open Terminal in this project folder.
2. Start Bookmarks:

   ```bash
   .venv/bin/python main.py --open
   ```

   Or double-click **Start Bookmarks.command** in Finder. If the included virtual environment is missing, create one and start the app (it currently has no third-party Python dependencies):

   ```bash
   python3 -m venv .venv
   .venv/bin/python main.py --open
   ```

3. Bookmarks opens in your browser at `http://localhost:8000/`. If that port is busy, it tries the next available port automatically.

Press **Ctrl+C** in the Terminal to stop the server, or use the power button in Bookmarks.

## Keep your library tidy

Add an item with a title or URL. Choose its type and status, then add a folder, tags, notes, or an optional buy/watch/read link. Bookmarks fetches posters, ratings, summaries, durations, multi-season episode lists, and book page counts from available public metadata sources; app ideas automatically receive a randomly styled splash-screen thumbnail. Use **Refresh** in an item’s details to update metadata later, or upload/replace artwork yourself.

Folders and tags make a flexible filing system, with **Highlight** surfacing items rated 80% and above and live item counts on every tag. Search, sort via the dropdown menu, filter by status (without leaving folder view), and switch between four layouts. Drag items onto folders, status filters, **Private**, or the trash button to move, update, or delete them. Track progress right in an item’s details (time for movies and videos, multi-season episodes for series and anime, and Roman-numeral preface plus main pages for books).

![Scrolled grid view with slim docked top bar and stylized app idea splash screens](docs/screenshots/bookmarks-splash-grid.png)

### Private items

Mark an item **Private** while editing it. The eye control hides or reveals private items in the interface, prompting for macOS Touch ID (or your system login password) when revealing them. This is a UI visibility gate; it does not encrypt items on disk or protect them from someone with direct file access.

## Device and network notes

- The server binds to **localhost**, so Bookmarks is intended for the computer running it; it is not a shared multi-device or hosted service.
- CRUD and the library UI run locally. Metadata and poster lookups need an internet connection, and some titles may have no match. Refresh is available when you want to retry.
- The interface opens in a browser, and the bundled launcher and native Touch ID helper target macOS. There is no mobile app or cross-device sync layer.

## Handy keys

| Key | Action |
| --- | --- |
| `/` or `⌘K` | Focus search |
| `Ctrl+N` or `N` | Add an item |
| `⌘⌫` / `⌥⌫` | Delete selected items (undoable) |
| `Option + Scroll` | Adjust card zoom level |
| `←` / `→` | Previous or next item in details |
| `Esc` | Close a dialog, menu, or selection |

## For development

Run the local server directly with `.venv/bin/python main.py`. To rebuild the native Touch ID authentication helper when needed:

```bash
mkdir -p bin
swiftc -O -module-cache-path /tmp/swift-module-cache tools/bookmarks_auth.swift -o bin/bookmarks-auth
```

Optional project checks:

```bash
.venv/bin/python manage.py verify
.venv/bin/python -m unittest discover -s tests -v
```

The library storage can be pointed at a location of your choice with the `BOOKMARKS_DATA_DIR` environment variable. The app and library are separate: keep the project code wherever you develop, and choose a storage location appropriate for your setup.
