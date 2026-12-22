# Bookmarks

**A home for the things you mean to come back to.** Bookmarks is a local-first bookmark library for films, series, anime, books, audio, apps, videos, stories, and links. Keep the useful details, add a little context, and let future-you find it again.

[View the styled introduction](about/)

![Bookmarks overview](about/screenshots/bookmarks-overview.png)

## Get started

Bookmarks runs on macOS. You’ll need Python 3 and, for the on-device AI features, a Mac and macOS version that support Apple Intelligence and Foundation Models.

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

Add an item with a title or URL. Choose its type and status, then add a folder, tags, notes, or an optional buy/watch/read link. Bookmarks can fetch a poster, rating, and summary from available public metadata sources; results depend on the title and source. Use **Refresh** in an item’s details to try again later. You can also upload or replace artwork yourself.

Folders and tags make a flexible filing system. Search, sort, filter by status or type, and switch between the available layouts to browse. Drag items onto folders or status filters to move or update them. Edit details and status history, keep custom links, and undo recent changes when you need a do-over.

![An item’s details, status history, and links](about/screenshots/bookmarks-movie-details.png)

![Book details and reading history](about/screenshots/bookmarks-book-details.png)

### Private items

Mark an item **Private** while editing it. The eye control hides or reveals private items in the interface. This is a visual hide/show feature for shoulder-surfing; it does not encrypt items or protect them from someone who can access the app’s files or browser.

### Ask Bookmarks

Use the prompt bar at the bottom (press **⌘J**) for everyday commands in plain language. It understands tasks such as adding an item, recording that you watched or read something, refreshing details, moving items, filtering, or organizing folders. In an item’s detail view, the prompt can work with that item; on the main view, it uses the current browsing context. Destructive bulk actions ask for confirmation and can be undone.

The model button lets you choose an available AI provider. Apple Intelligence runs on-device on supported Macs. Other providers appear only when their integrations are configured and may process prompts remotely; check the selected provider before sending anything you consider private. Bookmarks remains usable for browsing and manual editing without AI.

## Device and network notes

- The server binds to **localhost**, so Bookmarks is intended for the computer running it; it is not a shared multi-device or hosted service.
- CRUD and the library UI run locally. Metadata and poster lookups need an internet connection, and some titles may have no match. Refresh is available when you want to retry.
- Apple’s on-device model requires compatible Apple hardware, software, language, and regional availability. Without it, the AI control may be unavailable; manual catalog features still work.
- The interface can open in a browser, but the bundled launcher and native AI bridge target macOS. There is no mobile app or cross-device sync layer.

## Handy keys

| Key | Action |
| --- | --- |
| `/` or `⌘K` | Focus search |
| `⌘J` | Focus Ask Bookmarks |
| `N` | Add an item |
| `←` / `→` | Previous or next item in details |
| `Esc` | Close a dialog or dismiss an AI reply |

## For development

Run the local server directly with `.venv/bin/python main.py`. To rebuild the native Apple Intelligence bridge when needed:

```bash
mkdir -p bin
swiftc -O -module-cache-path /tmp/swift-module-cache -parse-as-library tools/bookmarks_ai.swift -o bin/bookmarks-ai
```

Optional project checks:

```bash
.venv/bin/python manage.py verify
.venv/bin/python -m unittest discover -s tests -v
```

The library storage can be pointed at a location of your choice with the `BOOKMARKS_DATA_DIR` environment variable. The app and library are separate: keep the project code wherever you develop, and choose a storage location appropriate for your setup.
