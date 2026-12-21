# Repository Guidelines

- Bookmarks is a **local, in-house full CRUD app** running on `localhost` via `main.py`, with an on-device **Apple Intelligence (`FoundationModels`)** natural-language command bar powered by `tools/bookmarks_ai.swift` → `bin/bookmarks-ai` and `assistant.py`.
- **Never edit `data/entries.json` or `data/catalog.js` directly.** Every content mutation runs through `manage.py` (using `.venv/bin/python` or `/opt/homebrew/bin/python3` for OpenSSL 3 TLS) — either directly via CLI, via `main.py`'s local `/api/*` endpoints, or via `assistant.py`.
- **iCloud Drive storage**: catalog data (`data/entries.json`, `data/catalog.js`, `data/undo/`), thumbnails (`assets/thumbnails/`), and API keys (`secrets/.env`) live in `~/Library/Mobile Documents/com~apple~CloudDocs/Bookmarks` (overridable via `BOOKMARKS_DATA_DIR`). Only code/executables stay in this repo.
- **Unified Bookmark model (schema v2)**: no separate `Wishlist` vs `Bookmarks` roots. Flat category folders (`Movies`, `Series`, `Anime`, `Books`, `Audio`, `Apps`, `Videos`, `Stories`, `Links`). Canonical statuses: `wishlisted`, `in-progress`, `complete`, `abandoned`, `bookmarked` — displayed with type-aware verbs (`Watched`/`Read`/`Listened`/`Used`, `Watching`/`Reading`/`Listening`/`Testing`, `To Watch`/`To Read`/`To Listen`/`To Try`, `Abandoned`, `Bookmarked`).
- **Status history & custom links**: every status change appends to chronological `status_history` (supporting backdated/relative dates); custom watch/purchase links are added explicitly (never prepopulated) with auto-shortened labels (e.g. `amzn.in` → `amazon`).
- **Clean descriptions**: never slice descriptions mid-word. Use `clean_summary()` / `brief_summary_with_ai()`.
- **Skills** (`.agents/skills/` + `skills/registry.json`): `bookmark-add`, `bookmark-status`, `bookmark-edit`, `bookmark-link`, `bookmark-remove`, `bookmark-refresh`, `bookmark-move`, `bookmark-diagram`, `bookmark-maintain`.
- **Folder hygiene**: no empty folders or single-item `Anime/<Franchise>` wrapper folders.
- **Local assets only**: every poster, preview, and diagram lives under `assets/thumbnails/` inside `manage.STORAGE_DIR` (iCloud Drive `Bookmarks/assets/thumbnails/`), stored as a relative path (`assets/thumbnails/...`).
- Never bypass logins, paywalls, anti-bot checks, or CAPTCHAs.
