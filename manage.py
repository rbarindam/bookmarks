#!/usr/bin/env python3
"""Idempotent CLI & programmatic manager for Bookmarks (bookmarks, media, links, apps).

Pure Python standard library (Python 3.9+). Manages storage under
iCloud Drive (`~/Library/Mobile Documents/com~apple~CloudDocs/Bookmarks`,
overridable via `BOOKMARKS_DATA_DIR`):
- Canonical catalog storage in data/entries.json (schema v2)
- Offline JS mirror in data/catalog.js
- Undo snapshots in data/undo/ (including deleted thumbnails for 1-click undo)
- Local thumbnails saved under assets/thumbnails/ (fetched posters, link previews,
  and auto-generated architecture diagrams for app entries)
"""

from __future__ import annotations

import argparse
import base64
import calendar
from contextlib import contextmanager
import errno
try:
    import fcntl
except ImportError:  # pragma: no cover
    fcntl = None
import hashlib
import html
import html.parser
import ipaddress
import json
import os
import random
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

ROOT_DIR = Path(__file__).resolve().parent
ICLOUD_DRIVE_DIR = Path.home() / "Library" / "Mobile Documents" / "com~apple~CloudDocs"
DEFAULT_STORAGE_DIR = ICLOUD_DRIVE_DIR / "Bookmarks"
STORAGE_DIR = Path(os.environ.get("BOOKMARKS_DATA_DIR") or DEFAULT_STORAGE_DIR).expanduser()
MAP_SRC_PATH = ROOT_DIR / "tools" / "bookmarks_map.swift"
MAP_BIN_PATH = ROOT_DIR / "bin" / "bookmarks-map"
DATA_DIR = STORAGE_DIR / "data"
ENTRIES_PATH = DATA_DIR / "entries.json"
CATALOG_JS_PATH = DATA_DIR / "catalog.js"
THUMBNAILS_DIR = STORAGE_DIR / "assets" / "thumbnails"
PRIVATE_THUMBNAILS_DIR = THUMBNAILS_DIR / ".private"
TRASH_THUMBNAILS_DIR = THUMBNAILS_DIR / ".trash"
TRASH_RETENTION_DAYS = 30
TRASH_CLEANUP_DAYS = 5
UNDO_DIR = DATA_DIR / "undo"
MAX_UNDO_SNAPSHOTS = 10
CATALOG_VERSION = 3
CATALOG_LOCK = threading.RLock()

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)
WIKIMEDIA_USER_AGENT = "BookmarksWishlist/1.0 (personal local wishlist catalog; python urllib)"
HTTP_TIMEOUT = 12
MAX_IMAGE_BYTES = 8 * 1024 * 1024
MIN_RASTER_BYTES = 500
MAX_HTML_BYTES = 512 * 1024

ALLOWED_ROOTS = {
    "Movies",
    "Series",
    "Anime",
    "Books",
    "Audio",
    "Apps",
    "Videos",
    "Stories",
    "Places",
    "Links",
}

LEGACY_ROOT_PREFIXES = {"wishlist", "wishlists", "whishlist", "bookmark", "bookmarks", "bookmarked"}

VALID_TYPES = {
    "movie",
    "series",
    "anime",
    "anime-movie",
    "book",
    "audio",
    "podcast",
    "app",
    "app-link",
    "story",
    "video",
    "place",
    "link",
}

TYPE_ALIASES = {
    "film": "movie",
    "movies": "movie",
    "tv": "series",
    "show": "series",
    "shows": "series",
    "tv-series": "series",
    "web-series": "series",
    "anime_movie": "anime-movie",
    "animemovie": "anime-movie",
    "anime-series": "anime",
    "books": "book",
    "novel": "book",
    "ebook": "book",
    "audiobook": "audio",
    "music": "audio",
    "sound": "audio",
    "podcasts": "podcast",
    "pod": "podcast",
    "episode": "podcast",
    "apps": "app-link",
    "app-link": "app-link",
    "software": "app-link",
    "tool": "app-link",
    "app-idea": "app",
    "idea": "app",
    "project": "app",
    "stories": "story",
    "article": "link",
    "web": "link",
    "url": "link",
    "site": "link",
    "bookmark": "link",
    "bookmarks": "link",
    "videos": "video",
    "clip": "video",
    "youtube": "video",
    "place": "place",
    "places": "place",
    "location": "place",
    "locations": "place",
    "map": "place",
    "maps": "place",
    "restaurant": "place",
    "cafe": "place",
    "hotel": "place",
    "venue": "place",
    "spot": "place",
    "destination": "place",
    "pin": "place",
    "address": "place",
}

DEFAULT_FOLDER_BY_TYPE = {
    "movie": "Movies",
    "series": "Series",
    "anime": "Anime",
    "anime-movie": "Anime/Movie",
    "book": "Books",
    "audio": "Audio",
    "podcast": "Audio",
    "app": "Apps",
    "app-link": "Apps",
    "story": "Stories",
    "video": "Videos",
    "place": "Places",
    "link": "Links",
}

VALID_STATUSES = {
    "booked",
    "bought",
    "rented",
    "wishlisted",
    "in-progress",
    "complete",
    "abandoned",
    "bookmarked",
}

STATUS_ALIASES = {
    # Booked / Bought / Rented
    "reserved": "booked",
    "pre-ordered": "booked",
    "preorder": "booked",
    "ordered": "booked",
    "purchased": "bought",
    "owned": "bought",
    "buy": "bought",
    "rent": "rented",
    "borrowed": "rented",
    "subscribed": "rented",
    # Wishlisted
    "wishlist": "wishlisted",
    "wish": "wishlisted",
    "to-watch": "wishlisted",
    "to_watch": "wishlisted",
    "to-read": "wishlisted",
    "to_read": "wishlisted",
    "to-listen": "wishlisted",
    "to_listen": "wishlisted",
    "to-try": "wishlisted",
    "to_try": "wishlisted",
    "to-build": "wishlisted",
    "to_build": "wishlisted",
    "to-visit": "wishlisted",
    "to_visit": "wishlisted",
    "plan": "wishlisted",
    "plan-to-watch": "wishlisted",
    "planned": "wishlisted",
    "want": "wishlisted",
    "idea": "wishlisted",
    "backlog": "wishlisted",
    "later": "wishlisted",
    "queue": "wishlisted",
    "queued": "wishlisted",
    # In-progress
    "in_progress": "in-progress",
    "inprogress": "in-progress",
    "watching": "in-progress",
    "reading": "in-progress",
    "listening": "in-progress",
    "testing": "in-progress",
    "trying": "in-progress",
    "building": "in-progress",
    "visiting": "in-progress",
    "wip": "in-progress",
    "started": "in-progress",
    "current": "in-progress",
    "currently": "in-progress",
    "ongoing": "in-progress",
    # Complete
    "completed": "complete",
    "watched": "complete",
    "read": "complete",
    "listened": "complete",
    "used": "complete",
    "done": "complete",
    "finished": "complete",
    "built": "complete",
    "visited": "complete",
    "shipped": "complete",
    "seen": "complete",
    "heard": "complete",
    # Abandoned
    "abandon": "abandoned",
    "dropped": "abandoned",
    "drop": "abandoned",
    "dnf": "abandoned",
    "quit": "abandoned",
    "stopped": "abandoned",
    "paused": "abandoned",
    "aborted": "abandoned",
    "gave-up": "abandoned",
    "gaveup": "abandoned",
    # Bookmarked (did it, want to return to it)
    "bookmark": "bookmarked",
    "saved": "bookmarked",
    "rewatch": "bookmarked",
    "re-watch": "bookmarked",
    "reread": "bookmarked",
    "re-read": "bookmarked",
    "relisten": "bookmarked",
    "revisit": "bookmarked",
    "favorite": "bookmarked",
    "favourite": "bookmarked",
    "fav": "bookmarked",
    "keep": "bookmarked",
}

LINK_LABEL_EXACT = {
    "amzn.in": "amazon",
    "amzn.to": "amazon",
    "amzn.eu": "amazon",
    "a.co": "amazon",
    "fkrt.it": "flipkart",
    "youtu.be": "youtube",
    "spoti.fi": "spotify",
    "redd.it": "reddit",
    "podcasts.apple.com": "apple podcasts",
    "apps.apple.com": "app store",
    "books.apple.com": "apple books",
    "music.apple.com": "apple music",
    "tv.apple.com": "apple tv",
    "play.google.com": "google play",
    "books.google.com": "google books",
    "books.google.co.in": "google books",
    "primevideo.com": "prime video",
    "myanimelist.net": "mal",
    "anilist.co": "anilist",
    "openlibrary.org": "open library",
    "thestorygraph.com": "storygraph",
    "disneyplus.com": "disney+",
    "jiohotstar.com": "hotstar",
    "hotstar.com": "hotstar",
    "jiocinema.com": "jiocinema",
    "sonyliv.com": "sonyliv",
    "zee5.com": "zee5",
    "crunchyroll.com": "crunchyroll",
    "letterboxd.com": "letterboxd",
    "goodreads.com": "goodreads",
    "tvmaze.com": "tvmaze",
    "imdb.com": "imdb",
    "netflix.com": "netflix",
    "youtube.com": "youtube",
    "vimeo.com": "vimeo",
    "spotify.com": "spotify",
    "github.com": "github",
    "reddit.com": "reddit",
    "medium.com": "medium",
    "substack.com": "substack",
    "mubi.com": "mubi",
    "kobo.com": "kobo",
    "flipkart.com": "flipkart",
    "maps.app.goo.gl": "google maps",
    "maps.google.com": "google maps",
    "maps.apple.com": "apple maps",
    "maps.apple": "apple maps",
}

LINK_LABEL_PREFIX_MATCH = [
    ("amazon.", "amazon"),
    ("audible.", "audible"),
    ("kindle.", "kindle"),
    ("books.google.", "google books"),
]

TWO_PART_TLDS = {
    "co.in", "co.uk", "co.jp", "co.nz", "co.za", "com.au", "com.br", "com.sg",
    "org.uk", "net.in", "gov.in", "ac.in", "ac.uk",
}

TRACKING_QUERY_PARAMS = {
    "fbclid",
    "gclid",
    "dclid",
    "msclkid",
    "mc_eid",
    "mc_cid",
    "igshid",
    "igsh",
    "si",
    "ref",
    "ref_src",
    "ref_url",
    "spm",
    "feature",
    "ab_channel",
    "share",
}

ROOT_ALIASES = {
    "movie": "Movies",
    "movies": "Movies",
    "film": "Movies",
    "films": "Movies",
    "series": "Series",
    "show": "Series",
    "shows": "Series",
    "tv": "Series",
    "anime": "Anime",
    "animes": "Anime",
    "book": "Books",
    "books": "Books",
    "audio": "Audio",
    "podcast": "Audio",
    "podcasts": "Audio",
    "audiobook": "Audio",
    "audiobooks": "Audio",
    "app": "Apps",
    "apps": "Apps",
    "app-wishlist": "Apps",
    "apps to build": "Apps",
    "ideas": "Apps",
    "story": "Stories",
    "stories": "Stories",
    "video": "Videos",
    "videos": "Videos",
    "place": "Places",
    "places": "Places",
    "location": "Places",
    "locations": "Places",
    "map": "Places",
    "maps": "Places",
    "link": "Links",
    "links": "Links",
}

_LEGACY_ADULT_SEG = base64.b64decode("cG9ybg==").decode("ascii")
SEGMENT_ALIASES = {
    ("Anime",): {
        "movie": "Movie",
        "movies": "Movie",
        "film": "Movie",
        "films": "Movie",
    },
    ("Stories",): {
        "cheesy": "Cheesy",
        "corny": "Cheesy",
    },
    ("Movies",): {
        _LEGACY_ADULT_SEG: _LEGACY_ADULT_SEG.title(),
        "adult": _LEGACY_ADULT_SEG.title(),
        "nsfw": _LEGACY_ADULT_SEG.title(),
    },
}

MEDIA_TYPES = {"movie", "series", "anime", "anime-movie", "book"}
NSFW_SEGMENTS = {_LEGACY_ADULT_SEG, "nsfw", "xxx", "hentai"}

SUMMARY_DANGLING_WORDS = {
    "a", "an", "the", "and", "or", "but", "nor", "of", "to", "in", "on", "at",
    "for", "with", "by", "from", "during", "into", "onto", "over", "under",
    "that", "which", "who", "whom", "whose", "as", "is", "are", "was", "were",
    "be", "been", "being", "has", "have", "had", "this", "these", "those",
    "its", "their", "his", "her", "our", "your",
}

SVG_PALETTES = [
    ("#f59e0b", "#ea580c", "#1d140c", "#2d1d10"),  # amber
    ("#38bdf8", "#6366f1", "#0c1524", "#15233b"),  # sky-indigo
    ("#f43f5e", "#a855f7", "#1e0d1d", "#2e162f"),  # rose-violet
    ("#10b981", "#06b6d4", "#0a1c19", "#112b28"),  # emerald-cyan
    ("#fb923c", "#f43f5e", "#1e1210", "#2f1b19"),  # peach-coral
    ("#a78bfa", "#38bdf8", "#121024", "#1e1b38"),  # lavender-blue
]

DIAGRAM_GROUP_COLORS = {
    "client": ("#38bdf8", "#0c2233"),
    "ui": ("#38bdf8", "#0c2233"),
    "input": ("#f59e0b", "#2a1d08"),
    "ingest": ("#f59e0b", "#2a1d08"),
    "api": ("#818cf8", "#1a1a38"),
    "server": ("#818cf8", "#1a1a38"),
    "core": ("#a78bfa", "#201738"),
    "service": ("#a78bfa", "#201738"),
    "ai": ("#f472b6", "#2c1324"),
    "ml": ("#f472b6", "#2c1324"),
    "data": ("#34d399", "#0c261f"),
    "storage": ("#34d399", "#0c261f"),
    "db": ("#34d399", "#0c261f"),
    "output": ("#fb923c", "#2c180b"),
    "worker": ("#2dd4bf", "#0d2524"),
}


class CatalogError(Exception):
    """Domain error returned cleanly to CLI callers."""


def now_iso() -> str:
    return datetime.now().astimezone().replace(microsecond=0).isoformat()


# ---------------------------------------------------------------------------
# Progress tracking helpers (schema v3): time, multi-season episodes, pages
# ---------------------------------------------------------------------------

_ROMAN_PAIRS = (
    (1000, "m"), (900, "cm"), (500, "d"), (400, "cd"),
    (100, "c"), (90, "xc"), (50, "l"), (40, "xl"),
    (10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i"),
)
_ROMAN_VALUES = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100, "d": 500, "m": 1000}
_ROMAN_STRICT_RE = re.compile(
    r"^m{0,3}(cm|cd|d?c{0,3})(xc|xl|l?x{0,3})(ix|iv|v?i{0,3})$",
    re.I,
)


def int_to_roman(num: int) -> str:
    if not isinstance(num, int) or num <= 0 or num > 3999:
        return str(num)
    rem = num
    out: List[str] = []
    for val, sym in _ROMAN_PAIRS:
        cnt, rem = divmod(rem, val)
        if cnt:
            out.append(sym * cnt)
    return "".join(out)


def parse_roman_or_int(raw: Any, *, allow_zero: bool = True) -> Optional[int]:
    if raw is None or raw == "":
        return None
    if isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        n = int(raw)
        if n < 0 or (n == 0 and not allow_zero) or n > 99999:
            raise CatalogError(f"Invalid page number: {raw}")
        return n
    s = str(raw).strip().lower()
    if not s:
        return None
    if re.fullmatch(r"\d+", s):
        n = int(s)
        if n == 0 and not allow_zero:
            raise CatalogError(f"Invalid page number: {raw}")
        return n
    if not _ROMAN_STRICT_RE.match(s):
        raise CatalogError(f"Invalid Roman numeral or page number: '{raw}'")
    total = 0
    prev = 0
    for ch in reversed(s):
        val = _ROMAN_VALUES[ch]
        if val < prev:
            total -= val
        else:
            total += val
            prev = val
    if total <= 0 or total > 3999:
        raise CatalogError(f"Invalid Roman numeral: '{raw}'")
    return total


def parse_duration_to_seconds(raw: Any) -> Optional[int]:
    """Parse clock ('1:23:45', '12:45'), ISO-8601 ('PT1H23M45S'), or prose ('1 hr 46 min', '45m', '120') into seconds."""
    if raw is None or raw == "":
        return None
    if isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        n = int(round(float(raw)))
        return n if n >= 0 else None
    s = str(raw).strip()
    if not s:
        return None
    # Pure integer -> seconds
    if re.fullmatch(r"\d+", s):
        return int(s)
    # Clock format H:MM:SS or M:SS
    m_clock = re.fullmatch(r"(\d{1,3}):(\d{1,2})(?::(\d{1,2}))?", s)
    if m_clock:
        a = int(m_clock.group(1))
        b = int(m_clock.group(2))
        c = int(m_clock.group(3)) if m_clock.group(3) is not None else None
        if c is not None:
            return a * 3600 + b * 60 + c
        return a * 60 + b
    # ISO-8601 PT#H#M#S
    m_iso = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", s, re.I)
    if m_iso and any(m_iso.groups()):
        days = int(m_iso.group(1) or 0)
        hrs = int(m_iso.group(2) or 0)
        mins = int(m_iso.group(3) or 0)
        secs = int(m_iso.group(4) or 0)
        total = days * 86400 + hrs * 3600 + mins * 60 + secs
        return total if total > 0 else None
    # Prose: e.g. '1 hr 46 min', '2h 10m', '24 min per ep', '95 mins', '30s'
    low = s.lower()
    if "unknown" in low:
        return None
    h_m = re.search(r"(\d+)\s*(?:h|hr|hrs|hour|hours)\b", low)
    m_m = re.search(r"(\d+)\s*(?:m|min|mins|minute|minutes)\b", low)
    s_m = re.search(r"(\d+)\s*(?:s|sec|secs|second|seconds)\b", low)
    if h_m or m_m or s_m:
        total = (
            int(h_m.group(1) if h_m else 0) * 3600
            + int(m_m.group(1) if m_m else 0) * 60
            + int(s_m.group(1) if s_m else 0)
        )
        return total if total > 0 else None
    raise CatalogError(f"Could not parse duration '{raw}'. Use HH:MM:SS, MM:SS, '1h 45m', or seconds.")


def format_seconds_clock(secs: int) -> str:
    s = max(0, int(secs))
    hrs, rem = divmod(s, 3600)
    mins, sec = divmod(rem, 60)
    if hrs > 0:
        return f"{hrs}:{mins:02d}:{sec:02d}"
    return f"{mins}:{sec:02d}"


def progress_kind_for_type(item_type: str) -> Optional[str]:
    t = str(item_type or "").lower()
    if t in {"movie", "anime-movie", "video", "audio", "podcast"}:
        return "time"
    if t in {"series", "anime"}:
        return "episodes"
    if t == "book":
        return "pages"
    return None


def _normalize_season_entry(raw: Any, fallback_idx: int) -> Optional[Dict[str, Any]]:
    if not isinstance(raw, dict):
        return None
    raw_num = raw.get("season", raw.get("number", fallback_idx))
    try:
        s_num = int(raw_num)
    except (TypeError, ValueError):
        return None
    if s_num <= 0:
        return None
    eps_raw = raw.get("episodes", raw.get("episodeOrder"))
    eps: Optional[int] = None
    if eps_raw not in (None, ""):
        try:
            eps_val = int(eps_raw)
            if eps_val > 0:
                eps = eps_val
        except (TypeError, ValueError):
            pass
    entry: Dict[str, Any] = {"season": s_num, "episodes": eps}
    watched_raw = raw.get("watched_episodes")
    if watched_raw not in (None, ""):
        try:
            w_val = int(watched_raw)
            if w_val > 0:
                if eps is not None and w_val > eps:
                    w_val = eps
                entry["watched_episodes"] = w_val
        except (TypeError, ValueError):
            pass
    if raw.get("completed") is True:
        entry["completed"] = True
    title = str(raw.get("title") or raw.get("name") or "").strip()
    if title:
        entry["title"] = title[:120]
    if raw.get("manual"):
        entry["manual"] = True
    return entry


def normalize_progress(raw: Any, item_type: str) -> Optional[Dict[str, Any]]:
    if not raw or not isinstance(raw, dict):
        return None
    kind = progress_kind_for_type(item_type) or str(raw.get("kind") or "").lower()
    if kind == "time":
        cur_raw = raw.get("current_seconds")
        tot_raw = raw.get("total_seconds")
        cur = parse_duration_to_seconds(cur_raw) if cur_raw not in (None, "") else None
        tot = parse_duration_to_seconds(tot_raw) if tot_raw not in (None, "") else None
        if tot is not None and tot <= 0:
            tot = None
        if cur is None and tot is None:
            return None
        return {"kind": "time", "current_seconds": cur, "total_seconds": tot}
    if kind == "episodes":
        seasons_by_num: Dict[int, Dict[str, Any]] = {}
        for idx, s in enumerate(raw.get("seasons") or [], start=1):
            norm = _normalize_season_entry(s, idx)
            if norm:
                seasons_by_num[norm["season"]] = norm
        seasons = [seasons_by_num[k] for k in sorted(seasons_by_num)]
        cs_raw = raw.get("current_season")
        ce_raw = raw.get("current_episode")
        cur_s: Optional[int] = None
        cur_e: Optional[int] = None
        if cs_raw not in (None, ""):
            try:
                v = int(cs_raw)
                if v >= 1:
                    cur_s = v
            except (TypeError, ValueError):
                raise CatalogError(f"Invalid current_season: {cs_raw}")
        if ce_raw not in (None, ""):
            try:
                v = int(ce_raw)
                if v >= 0:
                    cur_e = v
            except (TypeError, ValueError):
                raise CatalogError(f"Invalid current_episode: {ce_raw}")
        if cur_s is None and cur_e is not None:
            cur_s = seasons[0]["season"] if seasons else 1
        if cur_s is not None and cur_e is None:
            match_s = seasons_by_num.get(cur_s)
            if match_s:
                if match_s.get("watched_episodes") is not None:
                    cur_e = match_s["watched_episodes"]
                elif match_s.get("completed") and match_s.get("episodes"):
                    cur_e = match_s["episodes"]
        if not seasons and cur_s is None and cur_e is None:
            return None
        return {
            "kind": "episodes",
            "current_season": cur_s,
            "current_episode": cur_e,
            "seasons": seasons,
        }
    if kind == "pages":
        cur_pref = parse_roman_or_int(raw.get("current_preface"), allow_zero=True)
        tot_pref = parse_roman_or_int(raw.get("total_preface"), allow_zero=False)
        cur_page = parse_roman_or_int(raw.get("current_page"), allow_zero=True)
        tot_page = parse_roman_or_int(raw.get("total_pages"), allow_zero=False)
        if all(v is None for v in (cur_pref, tot_pref, cur_page, tot_page)):
            return None
        return {
            "kind": "pages",
            "current_preface": cur_pref,
            "total_preface": tot_pref,
            "current_page": cur_page,
            "total_pages": tot_page,
        }
    return None


def merge_fetched_progress(item: Dict[str, Any], enriched: Dict[str, Any]) -> bool:
    """Merge auto-fetched duration/seasons/total_pages without overwriting user values."""
    item_type = str(item.get("type") or "link")
    kind = progress_kind_for_type(item_type)
    if not kind:
        return False
    cur = normalize_progress(item.get("progress"), item_type)
    changed = False

    if kind == "time":
        dur = enriched.get("duration_seconds")
        if dur and int(dur) > 0:
            dur_int = int(dur)
            if not cur:
                item["progress"] = {"kind": "time", "current_seconds": None, "total_seconds": dur_int}
                changed = True
            elif not cur.get("total_seconds"):
                cur["total_seconds"] = dur_int
                item["progress"] = cur
                changed = True

    elif kind == "episodes":
        fetched_seasons = enriched.get("seasons") or []
        norm_fetched = [
            n for idx, s in enumerate(fetched_seasons, start=1)
            if (n := _normalize_season_entry(s, idx)) is not None
        ]
        if norm_fetched:
            if not cur:
                item["progress"] = {
                    "kind": "episodes",
                    "current_season": None,
                    "current_episode": None,
                    "seasons": norm_fetched,
                }
                changed = True
            else:
                item_status = STATUS_ALIASES.get(
                    str(item.get("status") or "").lower(),
                    str(item.get("status") or "").lower(),
                )
                was_complete = item_status in {"complete", "bookmarked"}
                existing_map = {s["season"]: dict(s) for s in cur.get("seasons") or []}
                seasons_changed = False
                new_season_nums: List[int] = []
                grown_season_nums: List[int] = []
                prev_existing_keys = list(existing_map.keys())
                for fs in norm_fetched:
                    sn = fs["season"]
                    if sn not in existing_map:
                        if was_complete:
                            fs["completed"] = False
                            fs.pop("watched_episodes", None)
                        existing_map[sn] = fs
                        new_season_nums.append(sn)
                        seasons_changed = True
                    else:
                        ex = existing_map[sn]
                        if ex.get("manual"):
                            continue
                        # Update episode count if missing or API reports a newer count
                        if fs.get("episodes") and not ex.get("episodes"):
                            ex["episodes"] = fs["episodes"]
                            seasons_changed = True
                        elif fs.get("episodes") and ex.get("episodes") and fs["episodes"] > ex["episodes"]:
                            prev_eps = ex["episodes"]
                            if was_complete:
                                if ex.get("watched_episodes") is None or ex["watched_episodes"] < prev_eps:
                                    ex["watched_episodes"] = prev_eps
                                ex["completed"] = False
                                grown_season_nums.append(sn)
                            ex["episodes"] = fs["episodes"]
                            seasons_changed = True
                        if fs.get("title") and not ex.get("title"):
                            ex["title"] = fs["title"]
                            seasons_changed = True
                if seasons_changed:
                    if was_complete and (new_season_nums or grown_season_nums):
                        # Freeze previously existing seasons that didn't grow as watched
                        for prev_sn in prev_existing_keys:
                            if prev_sn in grown_season_nums:
                                continue
                            pex = existing_map[prev_sn]
                            if pex.get("episodes") and (pex.get("watched_episodes") is None or pex["watched_episodes"] < pex["episodes"]):
                                pex["watched_episodes"] = pex["episodes"]
                            pex["completed"] = True
                        if grown_season_nums:
                            first_sn = min(grown_season_nums)
                            cur["current_season"] = first_sn
                            cur["current_episode"] = existing_map[first_sn].get("watched_episodes")
                            record_status_change(item, "in-progress", note="New episode(s) detected on refresh")
                        elif new_season_nums:
                            first_sn = min(new_season_nums)
                            cur["current_season"] = first_sn
                            cur["current_episode"] = 0
                            record_status_change(item, "wishlisted", note="New season detected on refresh")
                    cur["seasons"] = [existing_map[k] for k in sorted(existing_map)]
                    item["progress"] = cur
                    changed = True

    elif kind == "pages":
        tp = enriched.get("total_pages")
        if tp and int(tp) > 0:
            tp_int = int(tp)
            if not cur:
                item["progress"] = {
                    "kind": "pages",
                    "current_preface": None,
                    "total_preface": None,
                    "current_page": None,
                    "total_pages": tp_int,
                }
                changed = True
            elif not cur.get("total_pages"):
                cur["total_pages"] = tp_int
                item["progress"] = cur
                changed = True

    return changed


def status_label_for_type(status: str, item_type: str = "link", folder: str = "") -> str:
    canon = STATUS_ALIASES.get(status, status)
    video_types = {"movie", "series", "anime", "anime-movie", "video"}
    book_types = {"book", "story"}
    audio_types = {"audio", "podcast"}
    is_app_link = item_type == "link" and str(folder or "").lower().startswith("apps")
    if canon == "bookmarked":
        return "Bookmarked"
    if canon == "abandoned":
        return "Abandoned"
    if canon == "booked":
        return "Ordered" if item_type == "book" else "Booked"
    if canon == "bought":
        return "Bought"
    if canon == "rented":
        if item_type == "place":
            return "Booked"
        if is_app_link or item_type == "app-link":
            return "Subscribed"
        if item_type in {"book", "video"}:
            return "Borrowed"
        return "Rented"
    if canon == "complete":
        if item_type == "place":
            return "Visited"
        if item_type in video_types:
            return "Watched"
        if item_type in book_types:
            return "Read"
        if item_type in audio_types:
            return "Listened"
        if item_type == "app":
            return "Built"
        if is_app_link:
            return "Used"
        return "Complete"
    if canon == "in-progress":
        if item_type == "place":
            return "Visiting"
        if item_type in video_types:
            return "Watching"
        if item_type in book_types:
            return "Reading"
        if item_type in audio_types:
            return "Listening"
        if item_type == "app":
            return "Building"
        if is_app_link:
            return "Testing"
        return "In-progress"
    # wishlisted
    if item_type == "place":
        return "To Visit"
    if item_type in video_types:
        return "To Watch"
    if item_type in book_types:
        return "To Read"
    if item_type in audio_types:
        return "To Listen"
    if item_type == "app":
        return "To Build"
    if is_app_link:
        return "To Try"
    return "Wishlisted"


_MONTH_MAP = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}

_WEEKDAY_MAP = {
    "monday": 0, "mon": 0,
    "tuesday": 1, "tue": 1, "tues": 1,
    "wednesday": 2, "wed": 2,
    "thursday": 3, "thu": 3, "thur": 3, "thurs": 3,
    "friday": 4, "fri": 4,
    "saturday": 5, "sat": 5,
    "sunday": 6, "sun": 6,
}


def _date_at_noon_iso(year: int, month: int, day: int, tz) -> str:
    return datetime(year, month, day, 12, 0, 0, tzinfo=tz).isoformat()


def parse_flexible_date(raw_date: Optional[str], reference: Optional[datetime] = None) -> str:
    """Parse ISO, YYYY-MM-DD, relative ('2 days ago', 'yesterday'), or natural ('Nov 3rd') dates."""
    ref = (reference or datetime.now().astimezone()).astimezone().replace(microsecond=0)
    if not raw_date or not str(raw_date).strip():
        return ref.isoformat()
    text = str(raw_date).strip()
    low = re.sub(r"\s+", " ", text.lower()).strip(" .")

    if low in {"now", "today"}:
        return ref.isoformat()
    if low == "yesterday":
        d = ref - timedelta(days=1)
        return _date_at_noon_iso(d.year, d.month, d.day, ref.tzinfo)
    if low == "tomorrow":
        d = ref + timedelta(days=1)
        return _date_at_noon_iso(d.year, d.month, d.day, ref.tzinfo)

    # Full ISO timestamp
    try:
        iso_candidate = text[:-1] + "+00:00" if text.endswith("Z") else text
        if "T" in iso_candidate or " " in iso_candidate and re.match(r"^\d{4}-\d{2}-\d{2}", iso_candidate):
            parsed = datetime.fromisoformat(iso_candidate)
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=ref.tzinfo)
            return parsed.replace(microsecond=0).isoformat()
    except ValueError:
        pass

    # YYYY-MM-DD
    m = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})$", low)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            return _date_at_noon_iso(y, mo, d, ref.tzinfo)
        except ValueError as exc:
            raise CatalogError(f"Invalid date '{raw_date}': {exc}")

    # Relative "N days/weeks/months/years ago" or "a week ago"
    low_rel = re.sub(r"^(on|about|around)\s+", "", low)
    low_rel = re.sub(r"^an?\s+", "1 ", low_rel)
    m = re.match(r"^(\d+)\s+(day|days|week|weeks|month|months|year|years)\s+ago$", low_rel)
    if m:
        n = int(m.group(1))
        unit = m.group(2)
        if unit.startswith("day"):
            d = ref - timedelta(days=n)
            return _date_at_noon_iso(d.year, d.month, d.day, ref.tzinfo)
        if unit.startswith("week"):
            d = ref - timedelta(days=n * 7)
            return _date_at_noon_iso(d.year, d.month, d.day, ref.tzinfo)
        if unit.startswith("month"):
            total_months = ref.year * 12 + (ref.month - 1) - n
            y, mo = divmod(total_months, 12)
            mo += 1
            day = min(ref.day, calendar.monthrange(y, mo)[1])
            return _date_at_noon_iso(y, mo, day, ref.tzinfo)
        if unit.startswith("year"):
            y = ref.year - n
            day = min(ref.day, calendar.monthrange(y, ref.month)[1])
            return _date_at_noon_iso(y, ref.month, day, ref.tzinfo)

    if low_rel == "last week":
        d = ref - timedelta(days=7)
        return _date_at_noon_iso(d.year, d.month, d.day, ref.tzinfo)
    if low_rel == "last month":
        total_months = ref.year * 12 + (ref.month - 1) - 1
        y, mo = divmod(total_months, 12)
        mo += 1
        day = min(ref.day, calendar.monthrange(y, mo)[1])
        return _date_at_noon_iso(y, mo, day, ref.tzinfo)

    m = re.match(r"^(?:last\s+)?(" + "|".join(_WEEKDAY_MAP.keys()) + r")$", low_rel)
    if m:
        target_wd = _WEEKDAY_MAP[m.group(1)]
        delta = (ref.weekday() - target_wd) % 7
        if delta == 0:
            delta = 7
        d = ref - timedelta(days=delta)
        return _date_at_noon_iso(d.year, d.month, d.day, ref.tzinfo)

    # DD/MM/YYYY or DD-MM-YYYY
    m = re.match(r"^(\d{1,2})[/-](\d{1,2})[/-](\d{4})$", low_rel)
    if m:
        a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if a > 12:
            day, mo = a, b
        elif b > 12:
            mo, day = a, b
        else:
            day, mo = a, b  # Prefer DD/MM/YYYY on macOS/IN locale
        try:
            return _date_at_noon_iso(y, mo, day, ref.tzinfo)
        except ValueError as exc:
            raise CatalogError(f"Invalid date '{raw_date}': {exc}")

    # "Nov 3rd", "Nov 3, 2025", "November 3 2026"
    month_pat = "|".join(sorted(_MONTH_MAP.keys(), key=len, reverse=True))
    m = re.match(rf"^({month_pat})\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:\s*,?\s*(\d{{2,4}}))?$", low_rel)
    if m:
        mo = _MONTH_MAP[m.group(1)]
        day = int(m.group(2))
        y_raw = m.group(3)
        y = int(y_raw) + (2000 if y_raw and len(y_raw) == 2 else 0) if y_raw else ref.year
        try:
            cand = datetime(y, mo, day, 12, 0, 0, tzinfo=ref.tzinfo)
            if not y_raw and cand > ref + timedelta(days=1):
                cand = datetime(y - 1, mo, day, 12, 0, 0, tzinfo=ref.tzinfo)
            return cand.isoformat()
        except ValueError as exc:
            raise CatalogError(f"Invalid date '{raw_date}': {exc}")

    # "3rd Nov", "3 Nov 2025"
    m = re.match(rf"^(\d{{1,2}})(?:st|nd|rd|th)?\s+({month_pat})(?:\s*,?\s*(\d{{2,4}}))?$", low_rel)
    if m:
        day = int(m.group(1))
        mo = _MONTH_MAP[m.group(2)]
        y_raw = m.group(3)
        y = int(y_raw) + (2000 if y_raw and len(y_raw) == 2 else 0) if y_raw else ref.year
        try:
            cand = datetime(y, mo, day, 12, 0, 0, tzinfo=ref.tzinfo)
            if not y_raw and cand > ref + timedelta(days=1):
                cand = datetime(y - 1, mo, day, 12, 0, 0, tzinfo=ref.tzinfo)
            return cand.isoformat()
        except ValueError as exc:
            raise CatalogError(f"Invalid date '{raw_date}': {exc}")

    raise CatalogError(
        f"Could not parse date '{raw_date}'. Try YYYY-MM-DD, 'yesterday', '2 days ago', or 'Nov 3rd'."
    )


def extract_date_phrase(text: str) -> Optional[str]:
    """Deterministically pull a date expression from plain text so small LLMs never do date math."""
    if not text:
        return None
    month_pat = "|".join(sorted(_MONTH_MAP.keys(), key=len, reverse=True))
    wd_pat = "|".join(sorted(_WEEKDAY_MAP.keys(), key=len, reverse=True))
    patterns = [
        r"\b(\d{4}-\d{1,2}-\d{1,2})\b",
        r"\b(\d{1,2}[/-]\d{1,2}[/-]\d{4})\b",
        r"\b(\d+\s+(?:day|days|week|weeks|month|months|year|years)\s+ago)\b",
        r"\b(an?\s+(?:day|week|month|year)\s+ago)\b",
        r"\b(yesterday|today|last\s+week|last\s+month)\b",
        rf"\b(last\s+(?:{wd_pat}))\b",
        rf"\b((?:{month_pat})\s+\d{{1,2}}(?:st|nd|rd|th)?(?:\s*,?\s*\d{{2,4}})?)\b",
        rf"\b(\d{{1,2}}(?:st|nd|rd|th)?\s+(?:{month_pat})(?:\s*,?\s*\d{{2,4}})?)\b",
    ]
    for pat in patterns:
        m = re.search(pat, text, flags=re.I)
        if m:
            return m.group(1).strip()
    return None


def derive_link_label(url: str) -> str:
    """Shorten a URL into a clean, concise brand label (e.g. amazon, netflix, youtube)."""
    if not url:
        return "link"
    provider = detect_maps_provider(url)
    if provider == "google-maps":
        return "google maps"
    if provider == "apple-maps":
        return "apple maps"
    try:
        parsed = urllib.parse.urlsplit(url.strip())
        host = (parsed.hostname or "").lower().rstrip(".")
    except Exception:
        return "link"
    if not host:
        return "link"
    for pfx in ("www.", "m.", "en.", "mobile."):
        if host.startswith(pfx):
            host = host[len(pfx):]
    if host in LINK_LABEL_EXACT:
        return LINK_LABEL_EXACT[host]
    for pfx, label in LINK_LABEL_PREFIX_MATCH:
        if host.startswith(pfx):
            return label
    # Check trailing domain segments against exact map (e.g. smile.amazon.in, music.youtube.com)
    parts = host.split(".")
    for i in range(len(parts) - 1):
        suffix = ".".join(parts[i:])
        if suffix in LINK_LABEL_EXACT:
            return LINK_LABEL_EXACT[suffix]
        for pfx, label in LINK_LABEL_PREFIX_MATCH:
            if suffix.startswith(pfx):
                return label
    if len(parts) >= 3 and ".".join(parts[-2:]) in TWO_PART_TLDS:
        return parts[-3]
    if len(parts) >= 2:
        return parts[-2]
    return host


def _history_date_key(entry: Dict[str, Any]) -> str:
    return str(entry.get("at") or "").strip()[:10]


def _reposition_history_entry(hist: List[Dict[str, str]], idx: int) -> None:
    """Reposition a single new/edited entry by date without re-sorting other entries."""
    if not hist or idx < 0 or idx >= len(hist):
        return
    entry = hist.pop(idx)
    key = _history_date_key(entry)
    insert_at = len(hist)
    for pos, other in enumerate(hist):
        if _history_date_key(other) > key:
            insert_at = pos
            break
    hist.insert(insert_at, entry)


def sync_status_history(item: Dict[str, Any], *, sort_all: bool = False) -> None:
    """Normalize status_history and sync status + status_updated_at (preserving manual order by default)."""
    raw_hist = item.get("status_history")
    hist: List[Dict[str, str]] = []
    if isinstance(raw_hist, list):
        for entry in raw_hist:
            if not isinstance(entry, dict):
                continue
            st = STATUS_ALIASES.get(str(entry.get("status") or "").lower(), str(entry.get("status") or "").lower())
            if item.get("type") == "place" and st == "rented":
                st = "booked"
            if st not in VALID_STATUSES:
                continue
            at = str(entry.get("at") or "").strip()
            if not at:
                continue
            row: Dict[str, str] = {"status": st, "at": at}
            note = str(entry.get("note") or "").strip()
            if note:
                row["note"] = note
            hist.append(row)
    if not hist:
        fallback_st = STATUS_ALIASES.get(str(item.get("status") or "").lower(), str(item.get("status") or "").lower())
        if item.get("type") == "place" and fallback_st == "rented":
            fallback_st = "booked"
        if fallback_st not in VALID_STATUSES:
            fallback_st = "wishlisted"
        fallback_at = str(item.get("status_updated_at") or item.get("added_at") or now_iso()).strip()
        hist = [{"status": fallback_st, "at": fallback_at}]
    if sort_all:
        hist.sort(key=lambda e: e["at"])
    item["status_history"] = hist
    item["status"] = hist[-1]["status"]
    item["status_updated_at"] = hist[-1]["at"]


def record_status_change(
    item: Dict[str, Any],
    new_status: str,
    *,
    at: Optional[str] = None,
    note: str = "",
) -> bool:
    """Append a status change entry (with custom date if given) and sync latest state."""
    sync_status_history(item)
    canon = STATUS_ALIASES.get(new_status.lower(), new_status.lower())
    if item.get("type") == "place" and canon == "rented":
        canon = "booked"
    if canon not in VALID_STATUSES:
        raise CatalogError(f"Unknown status '{new_status}'. Valid: {', '.join(sorted(VALID_STATUSES))}")
    ts = parse_flexible_date(at) if at else now_iso()
    clean_note = note.strip()
    latest = item["status_history"][-1]
    if latest["status"] == canon and not at and not clean_note:
        return False
    if latest["status"] == canon and at and len(item["status_history"]) >= 1:
        # Updating date/note for the current status instead of cluttering with duplicate consecutive row
        latest["at"] = ts
        if clean_note:
            latest["note"] = clean_note
        _reposition_history_entry(item["status_history"], len(item["status_history"]) - 1)
        sync_status_history(item)
        return True
    # When logging a backdated status (e.g. "watched 2 days ago") on an item that only has
    # a default unnoted "wishlisted" placeholder stamped later (today), replace that placeholder
    # so the newly logged status becomes the current state rather than sorting behind today.
    if (
        len(item["status_history"]) == 1
        and latest["status"] == "wishlisted"
        and not latest.get("note")
        and canon != "wishlisted"
        and at
        and ts < latest["at"]
    ):
        entry = {"status": canon, "at": ts}
        if clean_note:
            entry["note"] = clean_note
        item["status_history"] = [entry]
        sync_status_history(item)
        return True
    entry: Dict[str, str] = {"status": canon, "at": ts}
    if clean_note:
        entry["note"] = clean_note
    item["status_history"].append(entry)
    _reposition_history_entry(item["status_history"], len(item["status_history"]) - 1)
    sync_status_history(item)
    return True


def clean_summary(text: str, max_len: int = 360) -> str:
    """Clean description text without ever cutting in the middle of a word."""
    s = strip_html(text or "")
    if not s:
        return ""
    # Fix missing space after sentence-ending period (e.g. "instruments.Wharton")
    s = re.sub(r"([a-z0-9\)])\.([A-Z][a-z])", r"\1. \2", s)
    s = re.sub(r"\s+", " ", s).strip()
    if len(s) <= max_len:
        return s

    # Prefer ending on the last complete sentence boundary inside max_len
    window = s[:max_len]
    sentence_ends = [m.end() for m in re.finditer(r"[.!?](?=\s|$|[\"')])", window)]
    min_good = int(max_len * 0.42)
    valid_ends = [pos for pos in sentence_ends if pos >= min_good]
    if valid_ends:
        return s[: valid_ends[-1]].strip()

    # Otherwise cut cleanly at the last word boundary and strip dangling words/punctuation
    limit = max_len - 1
    cut = s[:limit]
    last_space = cut.rfind(" ")
    if last_space > int(max_len * 0.35):
        cut = cut[:last_space]
    cut = cut.rstrip(" ,;:-–—/")
    words = cut.split()
    while len(words) > 4 and words[-1].lower().strip(".,;:") in SUMMARY_DANGLING_WORDS:
        words.pop()
    return " ".join(words).rstrip(" ,;:-–—/") + "…"


def needs_summary_briefing(text: str, max_len: int = 360) -> bool:
    s = (text or "").strip()
    if not s:
        return False
    if len(s) > max_len:
        return True
    if s.endswith("…") or s.endswith("..."):
        return True
    if len(s) >= 120 and s[-1] not in ".!?\"')":
        return True
    return False


def slugify(text: str, max_len: int = 44) -> str:
    normalized = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", normalized.lower()).strip("-")
    if not slug:
        slug = "item"
    return slug[:max_len].strip("-") or "item"


def normalize_title_key(title: str) -> str:
    normalized = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode("ascii")
    cleaned = re.sub(r"[^a-z0-9]+", " ", normalized.lower()).strip()
    return re.sub(r"\s+", " ", cleaned)


def normalize_type(raw_type: Optional[str], folder: Optional[str] = None) -> str:
    if raw_type:
        key = raw_type.strip().lower().replace(" ", "-")
        key = TYPE_ALIASES.get(key, key)
        if key not in VALID_TYPES:
            raise CatalogError(
                f"Unknown type '{raw_type}'. Valid types: {', '.join(sorted(VALID_TYPES))}"
            )
        return key
    if folder:
        parts = [p.lower() for p in folder.split("/") if p]
        if parts and parts[0] in LEGACY_ROOT_PREFIXES:
            parts = parts[1:]
        if parts[:1] == ["anime"]:
            if len(parts) >= 2 and parts[1] == "movie":
                return "anime-movie"
            return "anime"
        if parts[:1] == ["movies"] or parts[:1] == ["movie"]:
            if len(parts) >= 2 and parts[1] in NSFW_SEGMENTS:
                return "video"
            return "movie"
        if parts[:1] == ["series"]:
            return "series"
        if parts[:1] == ["books"] or parts[:1] == ["book"]:
            return "book"
        if parts[:1] == ["audio"] or parts[:1] == ["podcasts"]:
            return "audio"
        if parts[:1] == ["apps"] or parts[:1] == ["app"]:
            return "app"
        if parts[:1] == ["stories"] or parts[:1] == ["story"]:
            return "story"
        if parts[:1] == ["videos"] or parts[:1] == ["video"]:
            return "video"
        if parts[:1] == ["places"] or parts[:1] == ["place"]:
            return "place"
    return "link"


def normalize_folder(raw_folder: Optional[str], item_type: str, allow_new_root: bool = False) -> Tuple[str, List[str]]:
    warnings: List[str] = []
    if not raw_folder or not raw_folder.strip():
        return DEFAULT_FOLDER_BY_TYPE.get(item_type, "Links"), warnings

    text = raw_folder.strip().replace("\\", "/")
    raw_parts = [re.sub(r"\s+", " ", p.strip()) for p in text.split("/") if p.strip() and p.strip() != "."]
    if any(p == ".." for p in raw_parts):
        raise CatalogError(f"Invalid folder path '{raw_folder}': '..' is not allowed.")
    if not raw_parts:
        return DEFAULT_FOLDER_BY_TYPE.get(item_type, "Links"), warnings

    # Dissolve legacy Wishlist/ and Bookmarks/ root wrappers automatically
    if raw_parts[0].lower() in LEGACY_ROOT_PREFIXES:
        legacy_root = raw_parts[0]
        raw_parts = raw_parts[1:]
        if not raw_parts:
            default_f = DEFAULT_FOLDER_BY_TYPE.get(item_type, "Links")
            warnings.append(f"Dissolved legacy root '{legacy_root}' into '{default_f}'.")
            return default_f, warnings

    root_key = raw_parts[0].lower()
    if root_key in ROOT_ALIASES:
        canonical_root = ROOT_ALIASES[root_key]
    elif raw_parts[0] in ALLOWED_ROOTS:
        canonical_root = raw_parts[0]
    elif allow_new_root:
        canonical_root = raw_parts[0].title() if raw_parts[0].islower() else raw_parts[0]
    else:
        raise CatalogError(
            f"Unknown folder '{raw_parts[0]}'. Use one of: {', '.join(sorted(ALLOWED_ROOTS))} "
            "(or pass --allow-new-root)."
        )

    parts = [canonical_root]
    for seg in raw_parts[1:]:
        alias_map = SEGMENT_ALIASES.get(tuple(parts), {})
        seg_key = seg.lower()
        if seg_key in alias_map:
            resolved = alias_map[seg_key]
        elif seg.islower() and len(seg) <= 18 and not re.search(r"[^a-z0-9 -]", seg):
            resolved = seg.title()
        else:
            resolved = seg
        # Collapse accidental duplicate adjacent segment (e.g., Anime/Anime)
        if parts and parts[-1].lower() == resolved.lower():
            warnings.append(f"Collapsed duplicate folder segment '{resolved}'.")
            continue
        parts.append(resolved)

    if len(parts) > 4:
        warnings.append(
            f"Deep folder path '{'/'.join(parts)}' ({len(parts)} levels). "
            "Confirm every level is necessary."
        )

    return "/".join(parts), warnings


def normalize_status(raw_status: Optional[str], folder: str, item_type: str) -> str:
    if raw_status:
        key = raw_status.strip().lower().replace(" ", "-")
        key = STATUS_ALIASES.get(key, key)
        if key not in VALID_STATUSES:
            raise CatalogError(
                f"Unknown status '{raw_status}'. Valid statuses: {', '.join(sorted(VALID_STATUSES))}"
            )
        if item_type == "place":
            if key == "rented":
                return "booked"
            if key == "bought":
                raise CatalogError("Status 'bought' is not applicable for places.")
        return key
    if item_type in {"video", "story", "link"}:
        return "bookmarked"
    return "wishlisted"


def normalize_url(raw_url: str) -> Tuple[str, str]:
    """Return (clean_display_url, normalized_match_key)."""
    url = raw_url.strip()
    if not url:
        return "", ""
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        raise CatalogError(f"Invalid URL '{raw_url}': only http:// and https:// URLs are supported.")

    scheme = parsed.scheme.lower()
    netloc = parsed.netloc.lower()
    if scheme == "http" and netloc.endswith(":80"):
        netloc = netloc[:-3]
    elif scheme == "https" and netloc.endswith(":443"):
        netloc = netloc[:-4]

    path = re.sub(r"/{2,}", "/", parsed.path or "/")
    if len(path) > 1 and path.endswith("/"):
        path = path.rstrip("/")

    pairs = urllib.parse.parse_qsl(parsed.query, keep_blank_values=False)
    filtered_pairs = [
        (k, v)
        for k, v in pairs
        if not k.lower().startswith("utm_") and k.lower() not in TRACKING_QUERY_PARAMS
    ]
    filtered_pairs.sort()
    clean_query = urllib.parse.urlencode(filtered_pairs, doseq=True)
    display_url = urllib.parse.urlunsplit((scheme, netloc, path, clean_query, ""))

    match_host = netloc
    if match_host.startswith("www."):
        match_host = match_host[4:]
    elif match_host.startswith("m."):
        match_host = match_host[2:]

    # Canonicalize YouTube watch/shorts/youtu.be links for reliable deduplication
    yt_id = extract_youtube_id(display_url)
    if yt_id:
        match_key = f"https://youtube.com/watch?v={yt_id}"
        return display_url, match_key

    match_scheme = "https" if scheme in {"http", "https"} else scheme
    match_key = urllib.parse.urlunsplit((match_scheme, match_host, path, clean_query, ""))
    return display_url, match_key


def extract_domain(url: str) -> str:
    if not url:
        return ""
    host = urllib.parse.urlsplit(url).netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    return host


def extract_youtube_id(url: str) -> Optional[str]:
    parsed = urllib.parse.urlsplit(url)
    host = parsed.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    if host.startswith("m."):
        host = host[2:]
    if host == "youtu.be":
        vid = parsed.path.strip("/").split("/")[0]
        return vid if re.fullmatch(r"[A-Za-z0-9_-]{11}", vid) else None
    if host in {"youtube.com", "youtube-nocookie.com"}:
        if parsed.path == "/watch":
            vid = urllib.parse.parse_qs(parsed.query).get("v", [""])[0]
            return vid if re.fullmatch(r"[A-Za-z0-9_-]{11}", vid) else None
        for prefix in ("/shorts/", "/embed/", "/live/"):
            if parsed.path.startswith(prefix):
                vid = parsed.path[len(prefix):].split("/")[0]
                return vid if re.fullmatch(r"[A-Za-z0-9_-]{11}", vid) else None
    return None


def parse_tags(raw_tags: Optional[Sequence[str]]) -> List[str]:
    if not raw_tags:
        return []
    seen = set()
    result: List[str] = []
    for chunk in raw_tags:
        for piece in chunk.split(","):
            tag = re.sub(r"\s+", "-", piece.strip().lower())
            tag = re.sub(r"[^a-z0-9_+#.-]", "", tag).strip("-")
            if tag and tag not in seen:
                seen.add(tag)
                result.append(tag)
    return result


BROWSER_ALIASES = {
    "mozilla firefox": "firefox",
    "firefox": "firefox",
    "google chrome": "chrome",
    "chrome": "chrome",
    "safari": "safari",
    "arc": "arc",
    "brave": "brave",
    "brave browser": "brave",
    "microsoft edge": "edge",
    "edge": "edge",
    "opera": "opera",
    "vivaldi": "vivaldi",
    "zen": "zen",
    "zen browser": "zen",
    "orion": "orion",
    "duckduckgo": "duckduckgo",
    "chromium": "chromium",
    "tor": "tor",
    "tor browser": "tor",
    "waterfox": "waterfox",
    "librewolf": "librewolf",
}


def normalize_browser(raw: Optional[str]) -> str:
    if not raw:
        return ""
    val = re.sub(r"\s+", " ", str(raw).strip().lower())
    if not val or val in {"none", "default", "auto", "system"}:
        return ""
    if val in BROWSER_ALIASES:
        return BROWSER_ALIASES[val]
    return re.sub(r"[^a-z0-9-]+", "-", val).strip("-")


def is_nsfw_folder(folder: str) -> bool:
    return any(seg.lower() in NSFW_SEGMENTS for seg in folder.split("/"))


def is_trashed(item: Dict[str, Any]) -> bool:
    return bool(str(item.get("trashed_at") or "").strip())


def _parse_iso_dt(raw: Any) -> Optional[datetime]:
    text = str(raw or "").strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=datetime.now().astimezone().tzinfo)
    return dt


def _trash_age_days(item: Dict[str, Any], now_dt: Optional[datetime] = None) -> Optional[float]:
    dt = _parse_iso_dt(item.get("trashed_at"))
    if dt is None:
        return None
    ref = now_dt or datetime.now().astimezone()
    return (ref - dt).total_seconds() / 86400.0


def compute_item_id(
    title: str,
    item_type: str,
    normalized_url: str = "",
    external_id: str = "",
    year: Optional[int] = None,
) -> str:
    if external_id:
        seed = f"ext:{external_id}"
    elif normalized_url:
        seed = f"url:{normalized_url}"
    else:
        seed = f"title:{item_type}:{normalize_title_key(title)}:{year or ''}"
    digest = hashlib.sha1(seed.encode("utf-8")).hexdigest()[:8]
    return f"{slugify(title)}-{digest}"


def resolve_storage_path(rel: str) -> Path:
    return (STORAGE_DIR / rel).resolve()


def sanitize_relative_path(path: Path) -> str:
    return path.resolve().relative_to(STORAGE_DIR.resolve()).as_posix()


SF_DATALESS = 0x40000000
_TRANSIENT_REPLACE_ERRNOS = {errno.EBUSY, errno.EAGAIN, errno.EACCES, errno.EPERM}
_FILE_LOCK_STATE = threading.local()


@contextmanager
def catalog_file_lock():
    """Re-entrant thread + cross-process advisory lock stored outside iCloud Drive."""
    with CATALOG_LOCK:
        depth = getattr(_FILE_LOCK_STATE, "depth", 0)
        if depth > 0:
            _FILE_LOCK_STATE.depth = depth + 1
            try:
                yield
            finally:
                _FILE_LOCK_STATE.depth = depth
            return

        lock_key = hashlib.sha1(str(STORAGE_DIR.resolve()).encode("utf-8")).hexdigest()[:12]
        lock_path = Path(tempfile.gettempdir()) / f"bookmarks-catalog-{lock_key}.lock"
        with lock_path.open("a+", encoding="utf-8") as fh:
            if fcntl is not None:
                fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
            _FILE_LOCK_STATE.depth = 1
            try:
                yield
            finally:
                _FILE_LOCK_STATE.depth = 0
                if fcntl is not None:
                    try:
                        fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
                    except OSError:
                        pass


def _icloud_placeholder_path(path: Path) -> Path:
    return path.parent / f".{path.name}.icloud"


def _is_icloud_dataless(path: Path) -> bool:
    """Return True if path is an evicted iCloud placeholder or APFS dataless file."""
    if _icloud_placeholder_path(path).exists():
        return True
    try:
        st = os.lstat(path)
    except OSError:
        return False
    return bool(getattr(st, "st_flags", 0) & SF_DATALESS)


def _wait_for_icloud_file(path: Path, timeout: float = 15.0) -> None:
    """Ensure an iCloud-backed file is materialized locally before reading/replacing it."""
    if not _is_icloud_dataless(path):
        return
    brctl = shutil.which("brctl")
    target = path if path.exists() else _icloud_placeholder_path(path)
    if brctl:
        try:
            subprocess.run([brctl, "download", str(target)], check=False, capture_output=True, timeout=5)
        except Exception:
            pass
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if path.exists() and not _is_icloud_dataless(path):
            return
        time.sleep(0.15)
    raise CatalogError(
        f"File is still syncing/evicted in iCloud Drive: {path}. "
        "Wait for iCloud Drive to finish downloading and try again."
    )


def _fsync_dir(dir_path: Path) -> None:
    try:
        dfd = os.open(str(dir_path), os.O_RDONLY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
    except OSError:
        pass


def _replace_with_retry(src: str, dst: Path, attempts: int = 5) -> None:
    delay = 0.08
    last_exc: Optional[OSError] = None
    for i in range(attempts):
        try:
            os.replace(src, dst)
            return
        except OSError as exc:
            last_exc = exc
            if exc.errno not in _TRANSIENT_REPLACE_ERRNOS or i == attempts - 1:
                raise
            time.sleep(delay)
            delay = min(delay * 2, 0.8)
    if last_exc is not None:
        raise last_exc


def atomic_write_bytes(path: Path, content: bytes) -> None:
    """Atomically write bytes with fsync, retry on transient sync locks, and no-op on identical content."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if _is_icloud_dataless(path):
        _wait_for_icloud_file(path)
    if path.exists():
        try:
            if path.read_bytes() == content:
                return
        except OSError:
            pass
    fd, tmp_name = tempfile.mkstemp(prefix=".tmp-", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        os.chmod(tmp_name, 0o644)
        _replace_with_retry(tmp_name, path)
        _fsync_dir(path.parent)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def atomic_write_text(path: Path, content: str) -> None:
    atomic_write_bytes(path, content.encode("utf-8"))


def load_catalog() -> Dict[str, Any]:
    with catalog_file_lock():
        if _is_icloud_dataless(ENTRIES_PATH):
            _wait_for_icloud_file(ENTRIES_PATH)
        if not ENTRIES_PATH.exists():
            return {"version": CATALOG_VERSION, "items": []}
        last_err: Optional[Exception] = None
        for attempt in range(2):
            try:
                with ENTRIES_PATH.open("r", encoding="utf-8") as fh:
                    data = json.load(fh)
                if not isinstance(data, dict) or not isinstance(data.get("items"), list):
                    raise CatalogError(f"Malformed catalog file: {ENTRIES_PATH}")
                return data
            except json.JSONDecodeError as exc:
                last_err = exc
                if attempt == 0:
                    time.sleep(0.2)
                    continue
        raise CatalogError(f"Malformed catalog file (possible incomplete sync): {ENTRIES_PATH}: {last_err}")


def sort_items(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return sorted(
        items,
        key=lambda x: (
            x.get("folder", "").lower(),
            x.get("title", "").lower(),
            x.get("year") or 0,
            x.get("id", ""),
        ),
    )


def render_catalog_js(catalog: Dict[str, Any]) -> str:
    payload = json.dumps(catalog, ensure_ascii=False, indent=2)
    return f"// Auto-generated by manage.py from data/entries.json. Do not edit manually.\nwindow.__WISHLIST_CATALOG__ = {payload};\n"


def save_catalog(
    items: List[Dict[str, Any]],
    version: int = CATALOG_VERSION,
    folder_meta: Optional[Dict[str, Dict[str, str]]] = None,
) -> None:
    with catalog_file_lock():
        resolved_folder_meta: Dict[str, Dict[str, str]] = {}
        if folder_meta is not None:
            resolved_folder_meta = folder_meta
        elif ENTRIES_PATH.exists():
            try:
                existing = json.loads(ENTRIES_PATH.read_text(encoding="utf-8"))
                if isinstance(existing, dict) and isinstance(existing.get("folder_meta"), dict):
                    resolved_folder_meta = existing["folder_meta"]
            except Exception:
                resolved_folder_meta = {}
        catalog: Dict[str, Any] = {"version": version, "items": sort_items(items)}
        clean_fm = {
            str(k).strip("/"): {str(fk): str(fv) for fk, fv in v.items() if str(fv).strip()}
            for k, v in (resolved_folder_meta or {}).items()
            if str(k).strip("/") and isinstance(v, dict)
        }
        clean_fm = {k: v for k, v in clean_fm.items() if v}
        if clean_fm:
            catalog["folder_meta"] = dict(sorted(clean_fm.items()))
        json_text = json.dumps(catalog, ensure_ascii=False, indent=2) + "\n"
        atomic_write_text(ENTRIES_PATH, json_text)
        atomic_write_text(CATALOG_JS_PATH, render_catalog_js(catalog))


def set_folder_description(folder: str, description: str) -> Dict[str, Any]:
    clean_folder = re.sub(r"/+", "/", str(folder or "").strip()).strip("/")
    if not clean_folder or ".." in Path(clean_folder).parts:
        raise CatalogError("Provide a valid folder path.")
    ensure_catalog_files()
    with catalog_file_lock():
        catalog = load_catalog()
        fm = dict(catalog.get("folder_meta") or {})
        clean_desc = str(description or "").strip()
        if clean_desc:
            entry = dict(fm.get(clean_folder) or {})
            entry["description"] = clean_desc[:240]
            fm[clean_folder] = entry
        else:
            if clean_folder in fm:
                entry = dict(fm[clean_folder])
                entry.pop("description", None)
                if entry:
                    fm[clean_folder] = entry
                else:
                    fm.pop(clean_folder, None)
        save_catalog(catalog["items"], version=int(catalog.get("version") or CATALOG_VERSION), folder_meta=fm)
        return {"ok": True, "folder": clean_folder, "description": clean_desc[:240], "folder_meta": fm}


def ensure_catalog_files() -> None:
    with catalog_file_lock():
        if _is_icloud_dataless(ENTRIES_PATH):
            _wait_for_icloud_file(ENTRIES_PATH)
        if not ENTRIES_PATH.exists():
            save_catalog([])
        elif not CATALOG_JS_PATH.exists():
            data = load_catalog()
            save_catalog(data["items"], version=int(data.get("version") or CATALOG_VERSION))


def _undo_index_path() -> Path:
    return UNDO_DIR / "stack.json"


def _redo_index_path() -> Path:
    return UNDO_DIR / "redo_stack.json"


def _load_snapshot_stack(idx_path: Path) -> List[Dict[str, Any]]:
    if not idx_path.exists():
        return []
    try:
        data = json.loads(idx_path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _save_snapshot_stack(idx_path: Path, stack: List[Dict[str, Any]]) -> None:
    UNDO_DIR.mkdir(parents=True, exist_ok=True)
    atomic_write_text(idx_path, json.dumps(stack, ensure_ascii=False, indent=2) + "\n")


def _load_undo_stack() -> List[Dict[str, Any]]:
    return _load_snapshot_stack(_undo_index_path())


def _save_undo_stack(stack: List[Dict[str, Any]]) -> None:
    _save_snapshot_stack(_undo_index_path(), stack)


def _load_redo_stack() -> List[Dict[str, Any]]:
    return _load_snapshot_stack(_redo_index_path())


def _save_redo_stack(stack: List[Dict[str, Any]]) -> None:
    _save_snapshot_stack(_redo_index_path(), stack)


def _delete_stack_entry_files(entry: Dict[str, Any]) -> None:
    thumbs_dir = UNDO_DIR / "thumbs"
    old_snap = UNDO_DIR / str(entry.get("snapshot") or "")
    if old_snap.exists():
        old_snap.unlink()
    for t in entry.get("thumbs") or []:
        tp = thumbs_dir / str(t.get("bak") or "")
        if tp.exists():
            tp.unlink()


def _clear_redo_stack() -> None:
    stack = _load_redo_stack()
    if not stack:
        return
    for old in stack:
        _delete_stack_entry_files(old)
    _save_redo_stack([])


def _collect_diff_thumbs(items_to_backup: List[Dict[str, Any]], items_after: List[Dict[str, Any]]) -> List[str]:
    after_thumbs = {
        str(it.get("thumbnail") or "")
        for it in items_after
        if it.get("thumbnail") and not str(it.get("thumbnail")).startswith(("http://", "https://"))
    }
    needed: List[str] = []
    seen = set()
    for it in items_to_backup:
        rel = str(it.get("thumbnail") or "")
        if not rel or rel.startswith(("http://", "https://")) or rel in after_thumbs or rel in seen:
            continue
        if resolve_storage_path(rel).exists():
            needed.append(rel)
            seen.add(rel)
    return needed


def _write_stack_entry(
    idx_path: Path,
    prefix: str,
    label: str,
    items: List[Dict[str, Any]],
    backup_thumbs: Optional[Sequence[str]] = None,
) -> None:
    UNDO_DIR.mkdir(parents=True, exist_ok=True)
    thumbs_dir = UNDO_DIR / "thumbs"
    thumbs_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().astimezone().strftime("%Y%m%d%H%M%S%f")
    snap_name = f"{prefix}-{stamp}.json"
    snap_path = UNDO_DIR / snap_name
    payload = {"version": CATALOG_VERSION, "items": items}
    atomic_write_text(snap_path, json.dumps(payload, ensure_ascii=False))

    saved_thumbs: List[Dict[str, str]] = []
    for rel in backup_thumbs or []:
        if not rel or rel.startswith(("http://", "https://")):
            continue
        src = resolve_storage_path(rel)
        if src.exists() and THUMBNAILS_DIR.resolve() in src.parents:
            bak_name = f"{prefix}-{stamp}-{src.name}"
            shutil.copy2(src, thumbs_dir / bak_name)
            saved_thumbs.append({"rel": rel, "bak": bak_name})

    stack = _load_snapshot_stack(idx_path)
    stack.append({"id": stamp, "label": label, "at": now_iso(), "snapshot": snap_name, "thumbs": saved_thumbs})
    while len(stack) > MAX_UNDO_SNAPSHOTS:
        old = stack.pop(0)
        _delete_stack_entry_files(old)
    _save_snapshot_stack(idx_path, stack)


def _restore_stack_entry(entry: Dict[str, Any]) -> Tuple[Optional[List[Dict[str, Any]]], int, Optional[str]]:
    snap_path = UNDO_DIR / str(entry.get("snapshot") or "")
    if not snap_path.exists():
        return None, CATALOG_VERSION, "Snapshot missing."
    data = json.loads(snap_path.read_text(encoding="utf-8"))
    thumbs_dir = UNDO_DIR / "thumbs"
    for t in entry.get("thumbs") or []:
        rel = str(t.get("rel") or "")
        bak = thumbs_dir / str(t.get("bak") or "")
        if rel and bak.exists():
            dest = resolve_storage_path(rel)
            if THUMBNAILS_DIR.resolve() in dest.parents:
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(bak, dest)
            bak.unlink()
    snap_path.unlink()
    restored_items = data.get("items") or []
    # If restoring reverses a privacy or trash toggle, move the thumbnail file back to match the restored path.
    thumb_dirs = (THUMBNAILS_DIR, PRIVATE_THUMBNAILS_DIR, TRASH_THUMBNAILS_DIR)
    for it in restored_items:
        rel = str(it.get("thumbnail") or "")
        if not rel or rel.startswith(("http://", "https://")):
            continue
        target = resolve_storage_path(rel)
        if target.exists() or THUMBNAILS_DIR.resolve() not in target.parents:
            continue
        for alt_dir in thumb_dirs:
            if alt_dir.resolve() == target.parent.resolve():
                continue
            alt_path = alt_dir / target.name
            if alt_path.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(alt_path), str(target))
                break
    return restored_items, int(data.get("version") or CATALOG_VERSION), None


def push_undo_snapshot(label: str, items: List[Dict[str, Any]], backup_thumbs: Optional[Sequence[str]] = None) -> None:
    """Save a lightweight snapshot (plus optional deleted thumbnails) so destructive edits can be undone."""
    with catalog_file_lock():
        _write_stack_entry(_undo_index_path(), "snap", label, items, backup_thumbs=backup_thumbs)
        _clear_redo_stack()


def get_undo_info() -> Dict[str, Any]:
    undo_stack = _load_undo_stack()
    redo_stack = _load_redo_stack()
    latest_undo = undo_stack[-1] if undo_stack else None
    latest_redo = redo_stack[-1] if redo_stack else None
    return {
        "available": bool(latest_undo),
        "count": len(undo_stack),
        "latest": {"id": latest_undo.get("id"), "label": latest_undo.get("label"), "at": latest_undo.get("at")} if latest_undo else None,
        "redo": {
            "available": bool(latest_redo),
            "count": len(redo_stack),
            "latest": {"id": latest_redo.get("id"), "label": latest_redo.get("label"), "at": latest_redo.get("at")} if latest_redo else None,
        },
    }


def undo_last_action() -> Dict[str, Any]:
    with catalog_file_lock():
        stack = _load_undo_stack()
        if not stack:
            return {"ok": False, "status": "empty", "error": "Nothing to undo.", "undo": get_undo_info()}
        entry = stack.pop()
        _save_undo_stack(stack)
        snap_path = UNDO_DIR / str(entry.get("snapshot") or "")
        if not snap_path.exists():
            return {"ok": False, "status": "error", "error": "Undo snapshot missing.", "undo": get_undo_info()}
        target_items = json.loads(snap_path.read_text(encoding="utf-8")).get("items") or []
        current_items = load_catalog()["items"]
        redo_thumbs = _collect_diff_thumbs(current_items, target_items)
        _write_stack_entry(_redo_index_path(), "redo", str(entry.get("label") or ""), current_items, backup_thumbs=redo_thumbs)
        restored_items, version, err = _restore_stack_entry(entry)
        if err or restored_items is None:
            return {"ok": False, "status": "error", "error": err or "Undo snapshot missing.", "undo": get_undo_info()}
        save_catalog(restored_items, version=version)
        return {
            "ok": True,
            "status": "undone",
            "label": entry.get("label", ""),
            "item_count": len(restored_items),
            "undo": get_undo_info(),
        }


def redo_last_action() -> Dict[str, Any]:
    with catalog_file_lock():
        stack = _load_redo_stack()
        if not stack:
            return {"ok": False, "status": "empty", "error": "Nothing to redo.", "undo": get_undo_info()}
        entry = stack.pop()
        _save_redo_stack(stack)
        snap_path = UNDO_DIR / str(entry.get("snapshot") or "")
        if not snap_path.exists():
            return {"ok": False, "status": "error", "error": "Redo snapshot missing.", "undo": get_undo_info()}
        target_items = json.loads(snap_path.read_text(encoding="utf-8")).get("items") or []
        current_items = load_catalog()["items"]
        undo_thumbs = _collect_diff_thumbs(current_items, target_items)
        _write_stack_entry(_undo_index_path(), "snap", str(entry.get("label") or ""), current_items, backup_thumbs=undo_thumbs)
        restored_items, version, err = _restore_stack_entry(entry)
        if err or restored_items is None:
            return {"ok": False, "status": "error", "error": err or "Redo snapshot missing.", "undo": get_undo_info()}
        save_catalog(restored_items, version=version)
        return {
            "ok": True,
            "status": "redone",
            "label": entry.get("label", ""),
            "item_count": len(restored_items),
            "undo": get_undo_info(),
        }


def find_existing_item(
    items: List[Dict[str, Any]],
    *,
    explicit_id: Optional[str] = None,
    external_id: str = "",
    normalized_url: str = "",
    title: str = "",
    item_type: str = "",
    year: Optional[int] = None,
) -> Optional[Dict[str, Any]]:
    if explicit_id:
        for item in items:
            if item.get("id") == explicit_id:
                return item
    if external_id:
        for item in items:
            if is_trashed(item):
                continue
            if item.get("external_id") and item.get("external_id") == external_id:
                return item
    if normalized_url:
        for item in items:
            if is_trashed(item):
                continue
            if item.get("normalized_url") and item.get("normalized_url") == normalized_url:
                return item
    title_key = normalize_title_key(title)
    if title_key:
        for item in items:
            if is_trashed(item):
                continue
            if item.get("type") != item_type:
                continue
            if normalize_title_key(item.get("title", "")) != title_key:
                continue
            existing_year = item.get("year")
            if year and existing_year and year != existing_year:
                continue
            return item
    return None


def _compact_match(item: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": item.get("id", ""),
        "title": item.get("title", ""),
        "type": item.get("type", ""),
        "folder": item.get("folder", ""),
        "year": item.get("year"),
    }


def resolve_target(
    items: List[Dict[str, Any]],
    target: str,
    *,
    year: Optional[int] = None,
    folder: Optional[str] = None,
) -> Tuple[Optional[Dict[str, Any]], List[Dict[str, Any]]]:
    """Resolve an entry by ID, URL, external_id, exact title, or unique substring.

    Returns (match, ambiguous_matches).
    """
    raw = (target or "").strip()
    if not raw:
        return None, []

    # 1. Exact ID
    for it in items:
        if it.get("id") == raw:
            return it, []

    # 2. Exact external_id
    for it in items:
        if it.get("external_id") and it.get("external_id") == raw:
            return it, []

    # 3. URL match
    if re.match(r"^https?://", raw, re.I):
        try:
            _, norm_url = normalize_url(raw)
        except CatalogError:
            norm_url = ""
        if norm_url:
            for it in items:
                if it.get("normalized_url") == norm_url:
                    return it, []

    # Apply optional narrowing filters for title matching
    pool = items
    if year is not None:
        narrowed = [it for it in pool if it.get("year") == year]
        if narrowed:
            pool = narrowed
    if folder:
        f_low = folder.strip("/").lower()
        narrowed = [
            it for it in pool
            if it.get("folder", "").lower() == f_low or it.get("folder", "").lower().startswith(f_low + "/")
        ]
        if narrowed:
            pool = narrowed

    t_key = normalize_title_key(raw)
    if not t_key:
        return None, []

    # 4. Exact normalized title match
    exact = [it for it in pool if normalize_title_key(it.get("title", "")) == t_key]
    if len(exact) == 1:
        return exact[0], []
    if len(exact) > 1:
        return None, exact

    # 5. Unique substring match on normalized title or id
    partial = [
        it for it in pool
        if t_key in normalize_title_key(it.get("title", "")) or raw.lower() in it.get("id", "").lower()
    ]
    if len(partial) == 1:
        return partial[0], []
    if len(partial) > 1:
        return None, partial

    return None, []


def _collapse_single_anime_subfolders(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Collapse lonely single-item Anime/<Franchise> subfolders back to Anime (ignoring trashed items)."""
    counts: Dict[str, List[Dict[str, Any]]] = {}
    for it in items:
        if is_trashed(it):
            continue
        counts.setdefault(it["folder"], []).append(it)
    moved: List[Dict[str, Any]] = []
    for folder, group in sorted(counts.items()):
        parts = folder.split("/")
        if len(parts) == 2 and parts[0] == "Anime" and parts[1] != "Movie" and len(group) == 1:
            sole = group[0]
            sole["folder"] = "Anime"
            sole["updated_at"] = now_iso()
            moved.append({"id": sole["id"], "title": sole["title"], "from": folder, "to": "Anime"})
    return moved


def _infer_type_from_url(url: str) -> Optional[str]:
    if not url:
        return None
    if extract_youtube_id(url):
        return "video"
    host = extract_domain(url)
    if (
        host in {"vimeo.com", "dailymotion.com", "dai.ly", "tiktok.com"}
        or host.endswith((".vimeo.com", ".dailymotion.com", ".tiktok.com"))
    ):
        return "video"
    if host in {
        "music.apple.com",
        "podcasts.apple.com",
        "open.spotify.com",
        "spotify.com",
        "spoti.fi",
        "soundcloud.com",
        "deezer.com",
    } or host.endswith((".bandcamp.com", ".soundcloud.com", ".deezer.com")):
        if host == "podcasts.apple.com" or any(tok in url.lower() for tok in ("podcast", "/show/", "/episode/")):
            return "podcast"
        return "audio"
    if host == "apps.apple.com":
        return "app-link"
    if is_maps_url(url):
        return "place"
    return "link"


def _title_from_url_fallback(url: str) -> str:
    parsed = urllib.parse.urlsplit(url)
    seg = [p for p in parsed.path.split("/") if p]
    if seg:
        raw = urllib.parse.unquote(seg[-1])
        raw = re.sub(r"\.(html?|php|aspx?|md)$", "", raw, flags=re.I)
        raw = re.sub(r"[-_]+", " ", raw).strip()
        if raw and len(raw) >= 2:
            return raw[:100]
    return extract_domain(url) or url[:80]


# ---------------------------------------------------------------------------
# Network safety & HTTP helpers
# ---------------------------------------------------------------------------

def _assert_public_url(url: str) -> None:
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme.lower() not in {"http", "https"}:
        raise ValueError(f"Unsupported URL scheme: {parsed.scheme}")
    host = parsed.hostname
    if not host:
        raise ValueError("Missing URL hostname")
    if host.lower() in {"localhost"} or host.lower().endswith(".local"):
        raise ValueError(f"Blocked local hostname: {host}")
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            raise ValueError(f"Blocked non-public IP: {host}")
        return
    except ValueError as exc:
        if "Blocked" in str(exc):
            raise
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror:
        # Let urlopen raise the DNS error cleanly if offline.
        return
    for info in infos:
        addr = info[4][0]
        try:
            ip = ipaddress.ip_address(addr)
        except ValueError:
            continue
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            raise ValueError(f"Blocked non-public target address for {host}: {addr}")


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        abs_url = urllib.parse.urljoin(req.full_url, newurl)
        _assert_public_url(abs_url)
        return super().redirect_request(req, fp, code, msg, headers, abs_url)


def _describe_http_error(exc: BaseException) -> str:
    if isinstance(exc, urllib.error.HTTPError):
        reason = f" {exc.reason}" if getattr(exc, "reason", None) else ""
        return f"HTTP {exc.code}{reason}"
    if isinstance(exc, urllib.error.URLError):
        return f"Network error: {exc.reason}"
    if isinstance(exc, (TimeoutError, socket.timeout)):
        return "Request timed out"
    return f"{type(exc).__name__}: {exc}"


def _http_fetch(
    url: str,
    *,
    method: str = "GET",
    headers: Optional[Dict[str, str]] = None,
    data: Optional[bytes] = None,
    max_bytes: int = MAX_IMAGE_BYTES,
    timeout: int = HTTP_TIMEOUT,
    allow_truncate: bool = False,
    max_attempts: int = 5,
) -> Tuple[bytes, str, str]:
    _assert_public_url(url)
    host = urllib.parse.urlsplit(url).hostname or ""
    default_ua = (
        WIKIMEDIA_USER_AGENT
        if host.endswith(("wikipedia.org", "wikimedia.org", "wikidata.org", "musicbrainz.org"))
        else USER_AGENT
    )
    req_headers = {"User-Agent": default_ua, "Accept": "*/*"}
    if headers:
        req_headers.update(headers)
    attempts = max(1, int(max_attempts))
    last_exc: Optional[BaseException] = None
    for attempt in range(1, attempts + 1):
        try:
            req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
            opener = urllib.request.build_opener(_SafeRedirectHandler())
            with opener.open(req, timeout=timeout) as resp:
                content_type = resp.headers.get("Content-Type", "").split(";")[0].strip().lower()
                final_url = resp.geturl()
                if allow_truncate:
                    body = resp.read(max_bytes)
                else:
                    body = resp.read(max_bytes + 1)
                    if len(body) > max_bytes:
                        raise ValueError(f"Response exceeded {max_bytes} bytes")
                return body, content_type, final_url
        except ValueError:
            # SSRF / blocked host / oversized response: do not retry.
            raise
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, socket.timeout, ConnectionError, OSError) as exc:
            last_exc = exc
            if attempt >= attempts:
                break
            time.sleep(min(0.4 * (2 ** (attempt - 1)), 2.0))
    detail = _describe_http_error(last_exc) if last_exc is not None else "Unknown error"
    raise RuntimeError(f"Failed to load {host or url} after {attempts} attempts ({detail})") from last_exc


def _http_json(
    url: str,
    *,
    method: str = "GET",
    body_obj: Optional[Dict[str, Any]] = None,
    headers: Optional[Dict[str, str]] = None,
) -> Any:
    req_headers = {"Accept": "application/json"}
    data = None
    if body_obj is not None:
        data = json.dumps(body_obj).encode("utf-8")
        req_headers["Content-Type"] = "application/json"
    if headers:
        req_headers.update(headers)
    raw, _, _ = _http_fetch(url, method=method, headers=req_headers, data=data, max_bytes=2 * 1024 * 1024)
    return json.loads(raw.decode("utf-8", errors="replace"))


# ---------------------------------------------------------------------------
# Image inspection & validation
# ---------------------------------------------------------------------------

def sniff_image_format(data: bytes, content_type: str = "") -> Optional[str]:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    if len(data) >= 12 and data[4:8] == b"ftyp" and data[8:12] in {b"avif", b"avis"}:
        return "avif"
    head = data[:512].lstrip().lower()
    if b"<svg" in head and (
        content_type in {"", "image/svg+xml", "text/xml", "application/xml", "text/plain"}
        or head.startswith(b"<?xml")
        or head.startswith(b"<svg")
    ):
        return "svg"
    return None


def validate_svg_safe(data: bytes) -> None:
    text = data.decode("utf-8", errors="ignore").lower()
    forbidden = ("<script", "javascript:", "onerror=", "onload=", "onclick=", "<foreignobject")
    for token in forbidden:
        if token in text:
            raise CatalogError(f"Unsafe SVG rejected (contains '{token}').")


def sniff_image_dimensions(data: bytes, ext: str) -> Optional[Tuple[int, int]]:
    try:
        if ext == "png" and len(data) >= 24:
            w, h = struct.unpack(">II", data[16:24])
            return (w, h) if w > 0 and h > 0 else None
        if ext == "gif" and len(data) >= 10:
            w, h = struct.unpack("<HH", data[6:10])
            return (w, h) if w > 0 and h > 0 else None
        if ext == "jpg":
            i = 2
            n = len(data)
            while i < n - 9:
                if data[i] != 0xFF:
                    i += 1
                    continue
                marker = data[i + 1]
                if marker == 0xFF:
                    i += 1
                    continue
                if marker in {0xD8, 0xD9} or 0xD0 <= marker <= 0xD7:
                    i += 2
                    continue
                length = struct.unpack(">H", data[i + 2 : i + 4])[0]
                if marker in {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}:
                    h, w = struct.unpack(">HH", data[i + 5 : i + 9])
                    return (w, h) if w > 0 and h > 0 else None
                i += 2 + length
        if ext == "webp" and len(data) >= 30:
            chunk = data[12:16]
            if chunk == b"VP8X":
                w = 1 + int.from_bytes(data[24:27], "little")
                h = 1 + int.from_bytes(data[27:30], "little")
                return (w, h)
            if chunk == b"VP8L":
                bits = int.from_bytes(data[21:25], "little")
                w = (bits & 0x3FFF) + 1
                h = ((bits >> 14) & 0x3FFF) + 1
                return (w, h)
            if chunk == b"VP8 ":
                w = struct.unpack("<H", data[26:28])[0] & 0x3FFF
                h = struct.unpack("<H", data[28:30])[0] & 0x3FFF
                return (w, h) if w > 0 and h > 0 else None
        if ext == "svg":
            text = data[:2048].decode("utf-8", errors="ignore")
            m = re.search(r'viewBox=["\']\s*[-\d.]+\s+[-\d.]+\s+([\d.]+)\s+([\d.]+)\s*["\']', text, re.I)
            if m:
                w, h = int(float(m.group(1))), int(float(m.group(2)))
                if w > 0 and h > 0:
                    return (w, h)
            mw = re.search(r'\bwidth=["\']([\d.]+)(?:px)?["\']', text, re.I)
            mh = re.search(r'\bheight=["\']([\d.]+)(?:px)?["\']', text, re.I)
            if mw and mh:
                w, h = int(float(mw.group(1))), int(float(mh.group(1)))
                if w > 0 and h > 0:
                    return (w, h)
    except Exception:
        return None
    return None


def aspect_from_dimensions(dims: Optional[Tuple[int, int]], default: str) -> str:
    if not dims:
        return default
    w, h = dims
    ratio = w / h
    if ratio < 0.85:
        return "portrait"
    if ratio > 1.18:
        return "landscape"
    return "square"


def iter_all_thumbnail_files() -> List[Path]:
    files: List[Path] = []
    for base in (THUMBNAILS_DIR, PRIVATE_THUMBNAILS_DIR, TRASH_THUMBNAILS_DIR):
        if not base.exists():
            continue
        for f in sorted(base.iterdir()):
            if f.is_file() and f.name != ".DS_Store":
                files.append(f)
    return files


def sync_item_thumbnail_location(item: Dict[str, Any]) -> bool:
    """Ensure an item's thumbnail lives in .trash/ when trashed, .private/ when nsfw=True, and root thumbnails/ otherwise."""
    thumb = str(item.get("thumbnail") or "").strip()
    if not thumb or thumb.startswith(("http://", "https://")):
        return False
    src = resolve_storage_path(thumb)
    thumbs_root = THUMBNAILS_DIR.resolve()
    if is_trashed(item):
        target_dir = TRASH_THUMBNAILS_DIR.resolve()
    elif item.get("nsfw"):
        target_dir = PRIVATE_THUMBNAILS_DIR.resolve()
    else:
        target_dir = THUMBNAILS_DIR.resolve()
    dest = target_dir / src.name
    expected_rel = sanitize_relative_path(dest)

    if not src.exists():
        # Check if the file is already in the target directory (e.g. moved out-of-band)
        if dest.exists() and thumb != expected_rel:
            item["thumbnail"] = expected_rel
            return True
        return False
    if thumbs_root not in src.parents:
        return False
    if src.parent.resolve() == target_dir:
        return False
    target_dir.mkdir(parents=True, exist_ok=True)
    shutil.move(str(src), str(dest))
    item["thumbnail"] = expected_rel
    return True


def remove_old_item_thumbnails(item_id: str, keep_path: Optional[Path] = None) -> None:
    keep_resolved = keep_path.resolve() if keep_path else None
    for base in (THUMBNAILS_DIR, PRIVATE_THUMBNAILS_DIR, TRASH_THUMBNAILS_DIR):
        if not base.exists():
            continue
        for candidate in base.glob(f"{item_id}.*"):
            if keep_resolved and candidate.resolve() == keep_resolved:
                continue
            if candidate.is_file():
                candidate.unlink()


def save_thumbnail_bytes(item_id: str, data: bytes, content_type: str = "", *, private: bool = False) -> Tuple[str, str]:
    ext = sniff_image_format(data, content_type)
    if not ext:
        raise ValueError("Downloaded/provided file is not a valid PNG, JPEG, WebP, GIF, or SVG image.")
    if ext == "svg":
        if len(data) < 80:
            raise ValueError("SVG file appears empty or truncated.")
        validate_svg_safe(data)
    else:
        if len(data) < MIN_RASTER_BYTES:
            raise ValueError(f"Image too small ({len(data)} bytes); likely a broken pixel or error response.")
    target_dir = PRIVATE_THUMBNAILS_DIR if private else THUMBNAILS_DIR
    out_path = target_dir / f"{item_id}.{ext}"
    atomic_write_bytes(out_path, data)
    remove_old_item_thumbnails(item_id, keep_path=out_path)
    dims = sniff_image_dimensions(data, ext)
    aspect = aspect_from_dimensions(dims, "landscape" if ext == "svg" else "portrait")
    return sanitize_relative_path(out_path), aspect


def download_and_save_thumbnail(
    item_id: str,
    image_url: str,
    referer: str = "",
    *,
    max_attempts: int = 5,
) -> Tuple[str, str]:
    # Omit image/avif from Accept so CDNs serve widely compatible WebP/PNG/JPEG.
    headers = {"Accept": "image/webp,image/png,image/jpeg,image/gif,*/*;q=0.8"}
    if referer:
        headers["Referer"] = referer
    last_exc: Optional[BaseException] = None
    attempts = max(1, max_attempts)
    for attempt in range(1, attempts + 1):
        try:
            data, content_type, _ = _http_fetch(
                image_url,
                headers=headers,
                max_bytes=MAX_IMAGE_BYTES,
                max_attempts=1,
            )
            return save_thumbnail_bytes(item_id, data, content_type)
        except urllib.error.HTTPError as exc:
            last_exc = exc
            if attempt >= attempts:
                break
        except ValueError as exc:
            if "Blocked" in str(exc) or "Unsupported URL scheme" in str(exc):
                raise
            last_exc = exc
            if attempt >= attempts:
                break
        except (urllib.error.URLError, TimeoutError, socket.timeout, ConnectionError, OSError, RuntimeError) as exc:
            last_exc = exc
            if attempt >= attempts:
                break
        time.sleep(min(0.4 * (2 ** (attempt - 1)), 2.0))
    detail = _describe_http_error(last_exc) if last_exc is not None else "Unknown error"
    raise RuntimeError(f"Failed to download thumbnail after {attempts} attempts ({detail})") from last_exc


def copy_local_thumbnail(item_id: str, source: str) -> Tuple[str, str]:
    src = Path(source).expanduser()
    if not src.exists() or not src.is_file():
        raise CatalogError(f"Local thumbnail file not found: {source}")
    data = src.read_bytes()
    if len(data) > MAX_IMAGE_BYTES:
        raise CatalogError(f"Local thumbnail exceeds {MAX_IMAGE_BYTES // (1024 * 1024)} MB limit: {source}")
    ext_hint = {
        ".svg": "image/svg+xml",
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
        ".gif": "image/gif",
    }.get(src.suffix.lower(), "")
    try:
        return save_thumbnail_bytes(item_id, data, ext_hint)
    except ValueError as exc:
        raise CatalogError(str(exc)) from exc


# ---------------------------------------------------------------------------
# HTML meta / OpenGraph extraction
# ---------------------------------------------------------------------------

class _MetaParser(html.parser.HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.meta: Dict[str, str] = {}
        self.meta_multi: Dict[str, List[str]] = {}
        self.links: Dict[str, str] = {}
        self.data_durations: List[str] = []
        self.labeled_tags: List[str] = []
        self.in_labeled_tag = False
        self.labeled_tag_parts: List[str] = []
        self.in_title = False
        self.title_parts: List[str] = []
        self.in_ld_json = False
        self.ld_json_parts: List[str] = []
        self.ld_json_blocks: List[str] = []

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        tag = tag.lower()
        attr_map = {k.lower(): (v or "").strip() for k, v in attrs}
        data_dur = attr_map.get("data-duration", "")
        if data_dur:
            self.data_durations.append(data_dur)
        if tag == "meta":
            key = (attr_map.get("property") or attr_map.get("name") or attr_map.get("itemprop") or "").lower()
            content = attr_map.get("content", "")
            if key and content:
                unescaped = html.unescape(content)
                if key not in self.meta:
                    self.meta[key] = unescaped
                if key in {"keywords", "article:tag", "video:tag", "og:video:tag"}:
                    self.meta_multi.setdefault(key, []).append(unescaped)
            for ctx_attr in ("data-context-category", "data-context-tag"):
                val = attr_map.get(ctx_attr, "")
                if val:
                    self.meta_multi.setdefault(ctx_attr, []).append(html.unescape(val))
        elif tag == "link":
            rel = attr_map.get("rel", "").lower()
            href = attr_map.get("href", "")
            if rel in {"image_src", "apple-touch-icon"} and href and rel not in self.links:
                self.links[rel] = html.unescape(href)
        elif tag == "a" and attr_map.get("data-label", "").lower() in {"category", "tag"}:
            self.in_labeled_tag = True
            self.labeled_tag_parts = []
        elif tag == "title":
            self.in_title = True
        elif tag == "script" and "ld+json" in attr_map.get("type", "").lower():
            self.in_ld_json = True
            self.ld_json_parts = []

    def handle_endtag(self, tag: str) -> None:
        tag_l = tag.lower()
        if tag_l == "title":
            self.in_title = False
        elif tag_l == "a" and self.in_labeled_tag:
            self.in_labeled_tag = False
            label = re.sub(r"\s+", " ", html.unescape("".join(self.labeled_tag_parts))).strip()
            if label:
                self.labeled_tags.append(label)
            self.labeled_tag_parts = []
        elif tag_l == "script" and self.in_ld_json:
            self.in_ld_json = False
            block = "".join(self.ld_json_parts).strip()
            if block:
                self.ld_json_blocks.append(block)
            self.ld_json_parts = []

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title_parts.append(data)
        elif self.in_labeled_tag:
            self.labeled_tag_parts.append(data)
        elif self.in_ld_json:
            self.ld_json_parts.append(data)

    @property
    def title(self) -> str:
        return re.sub(r"\s+", " ", html.unescape("".join(self.title_parts))).strip()


def _iter_json_ld_objects(raw_blocks: Sequence[str]) -> List[Dict[str, Any]]:
    objs: List[Dict[str, Any]] = []
    for block in raw_blocks:
        try:
            data = json.loads(block)
        except Exception:
            continue
        stack: List[Any] = [data]
        while stack:
            node = stack.pop(0)
            if isinstance(node, list):
                stack.extend(node)
            elif isinstance(node, dict):
                if "@graph" in node and isinstance(node["@graph"], list):
                    stack.extend(node["@graph"])
                objs.append(node)
    return objs


def _extract_json_ld_metadata(raw_blocks: Sequence[str], base_url: str = "") -> Dict[str, Any]:
    """Extract normalized public Schema.org JSON-LD metadata (VideoObject, Article, Book, etc.)."""
    out: Dict[str, Any] = {}
    tags: List[str] = []
    seen_tags = set()
    preferred_types = (
        "videoobject",
        "audioobject",
        "musicrecording",
        "musicalbum",
        "podcastepisode",
        "podcastseries",
        "movie",
        "tvseries",
        "book",
        "softwareapplication",
        "restaurant",
        "cafeorcoffeeshop",
        "localbusiness",
        "hotel",
        "lodgingbusiness",
        "touristattraction",
        "store",
        "place",
        "article",
        "newsarticle",
        "blogposting",
        "webpage",
    )
    objs = _iter_json_ld_objects(raw_blocks)

    def _type_rank(obj: Dict[str, Any]) -> int:
        raw_t = obj.get("@type")
        types = [raw_t] if isinstance(raw_t, str) else (raw_t if isinstance(raw_t, list) else [])
        for t in types:
            tl = str(t).lower()
            if tl in preferred_types:
                return preferred_types.index(tl)
        return len(preferred_types)

    for obj in sorted(objs, key=_type_rank):
        if not out.get("title"):
            name = obj.get("name") or obj.get("headline")
            if isinstance(name, str) and name.strip():
                out["title"] = strip_html(name)[:160]
        if not out.get("summary"):
            desc = obj.get("description")
            if isinstance(desc, str) and desc.strip():
                out["summary"] = strip_html(desc)
        if not out.get("image_url"):
            img = obj.get("thumbnailUrl") or obj.get("image")
            candidate = ""
            if isinstance(img, str):
                candidate = img
            elif isinstance(img, list):
                for entry in img:
                    if isinstance(entry, str) and entry.strip():
                        candidate = entry
                        break
                    if isinstance(entry, dict) and entry.get("url"):
                        candidate = str(entry["url"])
                        break
            elif isinstance(img, dict) and img.get("url"):
                candidate = str(img["url"])
            if candidate:
                out["image_url"] = urllib.parse.urljoin(base_url, candidate.strip()) if base_url else candidate.strip()
        if not out.get("duration_seconds") and obj.get("duration"):
            try:
                secs = parse_duration_to_seconds(str(obj["duration"]))
                if secs and secs > 0:
                    out["duration_seconds"] = secs
            except Exception:
                pass
        if not out.get("year"):
            for date_key in ("uploadDate", "datePublished", "dateCreated", "releaseDate"):
                if obj.get(date_key):
                    yr = _extract_year(obj.get(date_key))
                    if yr:
                        out["year"] = yr
                        break
        if not out.get("meta"):
            author = obj.get("author") or obj.get("creator") or obj.get("publisher")
            author_name = ""
            if isinstance(author, str):
                author_name = author.strip()
            elif isinstance(author, dict):
                author_name = str(author.get("name") or "").strip()
            elif isinstance(author, list) and author:
                first = author[0]
                if isinstance(first, str):
                    author_name = first.strip()
                elif isinstance(first, dict):
                    author_name = str(first.get("name") or "").strip()
            if author_name:
                out["meta"] = strip_html(author_name)[:80]
        if not out.get("telephone") and isinstance(obj.get("telephone"), str) and obj["telephone"].strip():
            out["telephone"] = strip_html(obj["telephone"]).strip()
        if not out.get("email") and isinstance(obj.get("email"), str) and obj["email"].strip():
            out["email"] = strip_html(obj["email"]).strip().replace("mailto:", "")
        if not out.get("website") and isinstance(obj.get("url"), str) and obj["url"].strip().startswith(("http://", "https://")):
            out["website"] = obj["url"].strip()
        if not out.get("opening_hours"):
            oh = obj.get("openingHours")
            if isinstance(oh, str) and oh.strip():
                out["opening_hours"] = oh.strip()
            elif isinstance(oh, list) and oh:
                out["opening_hours"] = "; ".join(str(x).strip() for x in oh if str(x).strip())[:240]
            else:
                specs = obj.get("openingHoursSpecification")
                if isinstance(specs, dict):
                    specs = [specs]
                if isinstance(specs, list):
                    bits: List[str] = []
                    for sp in specs[:7]:
                        if not isinstance(sp, dict):
                            continue
                        days = sp.get("dayOfWeek")
                        if isinstance(days, list):
                            d_lbl = ", ".join(str(d).rsplit("/", 1)[-1][:3] for d in days if d)
                        elif isinstance(days, str):
                            d_lbl = days.rsplit("/", 1)[-1][:3]
                        else:
                            d_lbl = ""
                        op = str(sp.get("opens") or "").strip()
                        cl = str(sp.get("closes") or "").strip()
                        if op and cl:
                            bits.append(f"{d_lbl} {op}-{cl}".strip())
                    if bits:
                        out["opening_hours"] = "; ".join(bits)[:240]
        if not out.get("address"):
            addr = obj.get("address")
            if isinstance(addr, str) and addr.strip():
                out["address"] = strip_html(addr).strip()
            elif isinstance(addr, dict):
                a_parts = [
                    str(addr.get(k) or "").strip()
                    for k in ("streetAddress", "addressLocality", "addressRegion", "postalCode", "addressCountry")
                    if str(addr.get(k) or "").strip()
                ]
                if a_parts:
                    out["address"] = ", ".join(a_parts)
        if out.get("lat") is None and isinstance(obj.get("geo"), dict):
            try:
                glat = float(obj["geo"].get("latitude"))
                glon = float(obj["geo"].get("longitude"))
                if -90 <= glat <= 90 and -180 <= glon <= 180:
                    out["lat"] = glat
                    out["lon"] = glon
            except (TypeError, ValueError):
                pass
        if not out.get("place_type"):
            raw_t = obj.get("@type")
            types = [raw_t] if isinstance(raw_t, str) else (raw_t if isinstance(raw_t, list) else [])
            for t in types:
                tl = str(t).strip()
                if tl.lower() in {
                    "restaurant", "cafeorcoffeeshop", "hotel", "barorpub", "bakery",
                    "museum", "park", "store", "touristattraction", "lodgingbusiness",
                    "localbusiness", "fastfoodrestaurant", "icecreamshop", "gym",
                    "bookStore".lower(), "hospital", "library", "movietheater",
                }:
                    pretty = re.sub(r"(?<!^)(?=[A-Z])", " ", tl)
                    out["place_type"] = pretty.replace("Cafe Or Coffee Shop", "Cafe").capitalize()
                    break
        if not out.get("rating"):
            agg = obj.get("aggregateRating")
            if isinstance(agg, dict) and agg.get("ratingValue") is not None:
                try:
                    rv = float(agg["ratingValue"])
                    best = float(agg.get("bestRating") or 5.0)
                    if best > 0 and rv > 0:
                        scaled = (rv / best) * 10.0
                        if 0 < scaled <= 10.0:
                            out["rating"] = round(scaled, 1)
                except (TypeError, ValueError):
                    pass
        if not out.get("likes"):
            stats = obj.get("interactionStatistic")
            stat_list = [stats] if isinstance(stats, dict) else (stats if isinstance(stats, list) else [])
            for stat in stat_list:
                if not isinstance(stat, dict):
                    continue
                itype = str(stat.get("interactionType") or "").lower()
                if "likeaction" in itype:
                    cnt = stat.get("userInteractionCount")
                    if cnt is not None:
                        try:
                            n = int(float(cnt))
                            if n > 0:
                                out["likes"] = n
                                break
                        except (TypeError, ValueError):
                            pass
            if not out.get("likes"):
                for lkey in ("likeCount", "upvoteCount"):
                    if obj.get(lkey) is not None:
                        try:
                            n = int(float(obj[lkey]))
                            if n > 0:
                                out["likes"] = n
                                break
                        except (TypeError, ValueError):
                            pass
        kw = obj.get("keywords") or obj.get("genre")
        kw_items: List[str] = []
        if isinstance(kw, str):
            kw_items = re.split(r"[,;|]", kw)
        elif isinstance(kw, list):
            kw_items = [str(x) for x in kw if isinstance(x, (str, int))]
        for part in kw_items:
            tc = normalize_tag_value(part)
            if tc and len(tc) <= 32 and tc not in seen_tags and len(tags) < 8:
                tags.append(tc)
                seen_tags.add(tc)
    if tags:
        out["tags"] = tags
    return out


def _extract_apple_music_lookup(url: str) -> Optional[Tuple[str, str]]:
    """Return (country, lookup_id) for music.apple.com album/song URLs."""
    parsed = urllib.parse.urlsplit(url)
    host = (parsed.hostname or "").lower()
    if host != "music.apple.com":
        return None
    parts = [p for p in parsed.path.split("/") if p]
    country = "us"
    if parts and re.fullmatch(r"[a-z]{2}", parts[0], re.I):
        country = parts[0].lower()
    qs = urllib.parse.parse_qs(parsed.query)
    track_ids = qs.get("i") or []
    if track_ids and re.fullmatch(r"\d+", track_ids[0]):
        return (country, track_ids[0])
    for seg in reversed(parts):
        m = re.fullmatch(r"(?:id)?(\d{4,})", seg, re.I)
        if m:
            return (country, m.group(1))
    return None


def _apple_music_artwork_url(artwork_url: str, size: int = 1000) -> str:
    if not artwork_url:
        return ""
    return re.sub(
        r"/\d+x\d+[a-z]*\.(jpg|jpeg|png|webp)$",
        f"/{size}x{size}bb.jpg",
        artwork_url,
        flags=re.I,
    )


def fetch_apple_music_preview(url: str) -> Optional[Dict[str, str]]:
    """Fetch square album/track artwork and metadata from the keyless iTunes Lookup API."""
    parsed = _extract_apple_music_lookup(url)
    if not parsed:
        return None
    country, lookup_id = parsed
    countries = [country] if country == "us" else [country, "us"]
    item: Optional[Dict[str, Any]] = None
    for code in countries:
        lookup_url = f"https://itunes.apple.com/lookup?id={lookup_id}&country={code}"
        try:
            data = _http_json(lookup_url)
            results = data.get("results") or []
            if results:
                item = results[0]
                break
        except Exception:
            continue
    if not item:
        return None

    artwork = str(item.get("artworkUrl100") or item.get("artworkUrl60") or "")
    image_url = _apple_music_artwork_url(artwork, 1000)
    if not image_url:
        return None

    result: Dict[str, str] = {
        "image_url": image_url,
        "fallback_image_url": _apple_music_artwork_url(artwork, 600),
        "source": "apple-music",
    }
    title = str(item.get("trackName") or item.get("collectionName") or "").strip()
    if title:
        result["title"] = title[:160]
    artist = str(item.get("artistName") or "").strip()
    result["meta"] = f"Apple Music · {artist}"[:80] if artist else "Apple Music"

    summary_parts: List[str] = []
    kind = str(item.get("wrapperType") or item.get("collectionType") or "").strip().lower()
    if kind == "track":
        summary_parts.append("Song")
    elif "album" in kind or kind == "collection":
        summary_parts.append("Album")
    release = str(item.get("releaseDate") or "")
    ym = re.match(r"^(\d{4})", release)
    if ym:
        summary_parts.append(ym.group(1))
    track_count = item.get("trackCount")
    if isinstance(track_count, int) and track_count > 0:
        summary_parts.append(f"{track_count} {'Song' if track_count == 1 else 'Songs'}")
    genre = str(item.get("primaryGenreName") or "").strip()
    if genre:
        summary_parts.append(genre)
    if summary_parts:
        result["summary"] = " · ".join(summary_parts)
    return result


def is_youtube_shorts_url(url: str) -> bool:
    parts = urllib.parse.urlsplit(str(url or "").strip())
    host = (parts.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    if host.startswith("m."):
        host = host[2:]
    return host in {"youtube.com", "youtube-nocookie.com"} and bool(
        re.match(r"^/shorts/[^/?#]+", parts.path or "")
    )


def fetch_youtube_page_meta(url: str) -> Dict[str, Any]:
    """Fetch public YouTube watch HTML metadata to extract duration_seconds and likes."""
    yt_id = extract_youtube_id(url)
    if not yt_id:
        return {}
    target = f"https://www.youtube.com/watch?v={yt_id}"
    out: Dict[str, Any] = {}
    try:
        raw, content_type, _ = _http_fetch(
            target,
            headers={"Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.5", "Accept-Language": "en-US,en;q=0.9"},
            max_bytes=2 * 1024 * 1024,
            allow_truncate=True,
        )
        if content_type and "html" not in content_type:
            return out
        text = raw.decode("utf-8", errors="ignore")
        # Duration: 1. microdata <meta itemprop="duration" content="PT12M45S">
        m_meta = re.search(r'itemprop=["\']duration["\'][^>]*content=["\'](PT[0-9HMS]+)["\']', text, re.I)
        if not m_meta:
            m_meta = re.search(r'content=["\'](PT[0-9HMS]+)["\'][^>]*itemprop=["\']duration["\']', text, re.I)
        if m_meta:
            secs = parse_duration_to_seconds(m_meta.group(1))
            if secs and secs > 0:
                out["duration_seconds"] = secs
        # Duration: 2. player response lengthSeconds
        if not out.get("duration_seconds"):
            m_len = re.search(r'"lengthSeconds"\s*:\s*"(\d+)"', text)
            if m_len:
                secs = int(m_len.group(1))
                if secs > 0:
                    out["duration_seconds"] = secs
        # Duration: 3. approxDurationMs
        if not out.get("duration_seconds"):
            m_ms = re.search(r'"approxDurationMs"\s*:\s*"(\d+)"', text)
            if m_ms:
                secs = round(int(m_ms.group(1)) / 1000)
                if secs > 0:
                    out["duration_seconds"] = secs
        # Likes: 1. JSON likeCount field
        m_like = re.search(r'"likeCount"\s*:\s*"?(\d+)"?', text)
        if m_like:
            n = int(m_like.group(1))
            if n > 0:
                out["likes"] = n
        # Likes: 2. accessibility label fallback
        if not out.get("likes"):
            m_lbl = re.search(r'like this video along with ([\d,]+) other people', text, re.I)
            if m_lbl:
                n = int(m_lbl.group(1).replace(",", ""))
                if n > 0:
                    out["likes"] = n
    except Exception:
        return out
    return out


def fetch_youtube_duration_seconds(url: str) -> Optional[int]:
    """Fetch public YouTube watch/shorts HTML metadata to extract duration in seconds (graceful no-op if unavailable)."""
    return fetch_youtube_page_meta(url).get("duration_seconds")


def _fetch_itunes_id_preview(url: str, source: str, default_label: str) -> Optional[Dict[str, Any]]:
    """Fetch public metadata from iTunes Lookup API for Apple Podcasts or App Store URLs."""
    parsed = urllib.parse.urlsplit(url)
    parts = [p for p in parsed.path.split("/") if p]
    country = "us"
    if parts and re.fullmatch(r"[a-z]{2}", parts[0], re.I):
        country = parts[0].lower()
    lookup_id = None
    for seg in reversed(parts):
        m = re.fullmatch(r"(?:id)?(\d{5,})", seg, re.I)
        if m:
            lookup_id = m.group(1)
            break
    if not lookup_id:
        return None
    item: Optional[Dict[str, Any]] = None
    for code in ([country] if country == "us" else [country, "us"]):
        try:
            data = _http_json(f"https://itunes.apple.com/lookup?id={lookup_id}&country={code}")
            results = data.get("results") or []
            if results:
                item = results[0]
                break
        except Exception:
            continue
    if not item:
        return None
    artwork = str(item.get("artworkUrl600") or item.get("artworkUrl512") or item.get("artworkUrl100") or "")
    image_url = _apple_music_artwork_url(artwork, 1000) if artwork else ""
    out: Dict[str, Any] = {"source": source}
    if image_url:
        out["image_url"] = image_url
        out["fallback_image_url"] = artwork
    title = str(item.get("trackName") or item.get("collectionName") or "").strip()
    if title:
        out["title"] = title[:160]
    artist = str(item.get("artistName") or item.get("sellerName") or "").strip()
    out["meta"] = f"{default_label} · {artist}"[:80] if artist else default_label
    desc = str(item.get("description") or "").strip()
    if desc:
        out["summary"] = strip_html(desc)
    else:
        summary_parts: List[str] = []
        rel_year = _extract_year(item.get("releaseDate"))
        if rel_year:
            summary_parts.append(str(rel_year))
        if item.get("trackCount"):
            summary_parts.append(f"{item['trackCount']} eps")
        genre = str(item.get("primaryGenreName") or "").strip()
        if genre:
            summary_parts.append(genre)
        if summary_parts:
            out["summary"] = " · ".join(summary_parts)
    rel_year = _extract_year(item.get("releaseDate"))
    if rel_year:
        out["year"] = rel_year
    avg_rating = item.get("averageUserRating")
    if avg_rating:
        try:
            out["rating"] = round(float(avg_rating) * 2.0, 1)
        except (TypeError, ValueError):
            pass
    genres = [item.get("primaryGenreName")] + list(item.get("genres") or [])
    tags: List[str] = []
    seen = set()
    for g in genres:
        if not g:
            continue
        tc = normalize_tag_value(str(g))
        if tc and tc not in seen and len(tags) < 6:
            tags.append(tc)
            seen.add(tc)
    if tags:
        out["tags"] = tags
    out["external_id"] = f"itunes:{lookup_id}"
    return out


def fetch_github_repo_preview(url: str) -> Optional[Dict[str, Any]]:
    """Fetch public repository metadata from the keyless GitHub REST API."""
    parsed = urllib.parse.urlsplit(url)
    parts = [p for p in parsed.path.split("/") if p]
    if len(parts) < 2:
        return None
    owner, repo = parts[0], parts[1]
    if owner.lower() in {"features", "topics", "explore", "settings", "notifications", "orgs", "marketplace", "sponsors", "login", "signup", "search"}:
        return None
    repo = re.sub(r"\.git$", "", repo)
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", owner) or not re.fullmatch(r"[A-Za-z0-9_.-]+", repo):
        return None
    try:
        data = _http_json(
            f"https://api.github.com/repos/{urllib.parse.quote(owner)}/{urllib.parse.quote(repo)}",
            headers={"Accept": "application/vnd.github+json"},
        )
        if not isinstance(data, dict) or not data.get("full_name"):
            return None
        full_name = str(data["full_name"])
        out: Dict[str, Any] = {
            "source": "github",
            "title": full_name[:160],
            "image_url": f"https://opengraph.githubassets.com/1/{full_name}",
            "external_id": f"github:{full_name}",
        }
        owner_avatar = (data.get("owner") or {}).get("avatar_url") or ""
        if owner_avatar:
            out["fallback_image_url"] = str(owner_avatar)
        if data.get("description"):
            out["summary"] = strip_html(str(data["description"]))
        meta_parts: List[str] = ["GitHub"]
        if data.get("language"):
            meta_parts.append(str(data["language"]))
        stars = data.get("stargazers_count")
        if isinstance(stars, int) and stars > 0:
            meta_parts.append(f"{stars / 1000:.1f}k ★" if stars >= 1000 else f"{stars} ★")
        out["meta"] = " · ".join(meta_parts)[:80]
        yr = _extract_year(data.get("created_at"))
        if yr:
            out["year"] = yr
        tags: List[str] = []
        seen = set()
        raw_tags = list(data.get("topics") or [])
        if data.get("language"):
            raw_tags.insert(0, str(data["language"]))
        for t in raw_tags:
            tc = normalize_tag_value(str(t))
            if tc and tc not in seen and len(tags) < 6:
                tags.append(tc)
                seen.add(tc)
        if tags:
            out["tags"] = tags
        return out
    except Exception:
        return None


def fetch_pypi_preview(url: str) -> Optional[Dict[str, Any]]:
    """Fetch public package metadata from the PyPI JSON API."""
    m = re.match(r"^/project/([^/?#]+)", urllib.parse.urlsplit(url).path or "")
    if not m:
        return None
    pkg = m.group(1)
    try:
        data = _http_json(f"https://pypi.org/pypi/{urllib.parse.quote(pkg)}/json")
        info = data.get("info") or {}
        if not info.get("name"):
            return None
        meta_parts = ["PyPI"]
        if info.get("version"):
            meta_parts.append(f"v{info['version']}")
        if info.get("license") and len(str(info["license"])) <= 24:
            meta_parts.append(str(info["license"]))
        out: Dict[str, Any] = {
            "source": "pypi",
            "title": str(info["name"])[:160],
            "meta": " · ".join(meta_parts)[:80],
            "external_id": f"pypi:{info['name']}",
        }
        if info.get("summary"):
            out["summary"] = strip_html(str(info["summary"]))
        kw = str(info.get("keywords") or "")
        tags = [normalize_tag_value(t) for t in re.split(r"[,;\s]+", kw) if normalize_tag_value(t)]
        if tags:
            out["tags"] = list(dict.fromkeys(tags))[:6]
        return out
    except Exception:
        return None


def fetch_npm_preview(url: str) -> Optional[Dict[str, Any]]:
    """Fetch public package metadata from the npm registry JSON API."""
    m = re.match(r"^/package/((?:@[^/?#]+/)?[^/?#]+)", urllib.parse.urlsplit(url).path or "")
    if not m:
        return None
    pkg = urllib.parse.unquote(m.group(1))
    try:
        data = _http_json(f"https://registry.npmjs.org/{urllib.parse.quote(pkg, safe='@')}")
        if not data.get("name"):
            return None
        meta_parts = ["npm"]
        latest = (data.get("dist-tags") or {}).get("latest")
        if latest:
            meta_parts.append(f"v{latest}")
        if isinstance(data.get("license"), str) and len(data["license"]) <= 24:
            meta_parts.append(data["license"])
        out: Dict[str, Any] = {
            "source": "npm",
            "title": str(data["name"])[:160],
            "meta": " · ".join(meta_parts)[:80],
            "external_id": f"npm:{data['name']}",
        }
        if data.get("description"):
            out["summary"] = strip_html(str(data["description"]))
        kw = data.get("keywords") or []
        if isinstance(kw, list):
            tags = [normalize_tag_value(str(t)) for t in kw if normalize_tag_value(str(t))]
            if tags:
                out["tags"] = list(dict.fromkeys(tags))[:6]
        return out
    except Exception:
        return None


def fetch_hackernews_preview(url: str) -> Optional[Dict[str, Any]]:
    """Fetch public item metadata from the Hacker News Firebase API."""
    qs = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
    item_ids = qs.get("id") or []
    if not item_ids or not re.fullmatch(r"\d+", item_ids[0]):
        return None
    item_id = item_ids[0]
    try:
        data = _http_json(f"https://hacker-news.firebaseio.com/v0/item/{item_id}.json")
        if not isinstance(data, dict) or not data.get("id"):
            return None
        out: Dict[str, Any] = {
            "source": "hackernews",
            "external_id": f"hn:{item_id}",
        }
        if data.get("title"):
            out["title"] = strip_html(str(data["title"]))[:160]
        if data.get("text"):
            out["summary"] = strip_html(str(data["text"]))
        meta_parts = ["Hacker News"]
        if data.get("by"):
            meta_parts.append(f"@{data['by']}")
        if isinstance(data.get("score"), int):
            meta_parts.append(f"{data['score']} pts")
        if isinstance(data.get("descendants"), int):
            meta_parts.append(f"{data['descendants']} comments")
        out["meta"] = " · ".join(meta_parts)[:80]
        return out
    except Exception:
        return None


def fetch_reddit_preview(url: str) -> Optional[Dict[str, Any]]:
    """Fetch public post metadata from Reddit JSON (graceful no-op if rate-limited or blocked)."""
    parsed = urllib.parse.urlsplit(url)
    if "/comments/" not in (parsed.path or ""):
        return None
    clean_path = parsed.path.rstrip("/")
    if not clean_path.endswith(".json"):
        clean_path += ".json"
    json_url = f"https://www.reddit.com{clean_path}?raw_json=1"
    try:
        data = _http_json(json_url)
        if not isinstance(data, list) or not data:
            return None
        children = ((data[0].get("data") or {}).get("children")) or []
        if not children:
            return None
        post = children[0].get("data") or {}
        if not post.get("title"):
            return None
        out: Dict[str, Any] = {
            "source": "reddit",
            "title": strip_html(str(post["title"]))[:160],
        }
        sub = post.get("subreddit_name_prefixed") or (f"r/{post['subreddit']}" if post.get("subreddit") else "")
        meta_parts = [sub or "Reddit"]
        if post.get("author"):
            meta_parts.append(f"u/{post['author']}")
        if isinstance(post.get("score"), int):
            meta_parts.append(f"{post['score']} pts")
        out["meta"] = " · ".join(meta_parts)[:80]
        if post.get("selftext"):
            out["summary"] = strip_html(str(post["selftext"]))
        thumb = ""
        preview_imgs = ((post.get("preview") or {}).get("images")) or []
        if preview_imgs:
            src_url = ((preview_imgs[0].get("source") or {}).get("url")) or ""
            if src_url.startswith(("http://", "https://")):
                thumb = html.unescape(src_url)
        if not thumb:
            cand = str(post.get("thumbnail") or "")
            if cand.startswith(("http://", "https://")):
                thumb = cand
        if thumb:
            out["image_url"] = thumb
        if post.get("subreddit"):
            out["tags"] = [normalize_tag_value(str(post["subreddit"]))]
        return out
    except Exception:
        return None


def _fetch_oembed_preview(endpoint: str, source: str, provider_label: str = "") -> Optional[Dict[str, Any]]:
    try:
        data = _http_json(endpoint)
        if not isinstance(data, dict):
            return None
        out: Dict[str, Any] = {"source": source}
        if data.get("thumbnail_url"):
            out["image_url"] = str(data["thumbnail_url"])
        if data.get("title"):
            out["title"] = strip_html(str(data["title"]))[:160]
        if data.get("description"):
            out["summary"] = strip_html(str(data["description"]))
        elif data.get("html") and source == "twitter":
            out["summary"] = strip_html(str(data["html"]))
        author = str(data.get("author_name") or "").strip()
        label = provider_label or str(data.get("provider_name") or "").strip()
        if label and author:
            out["meta"] = f"{label} · {author}"[:80]
        elif label or author:
            out["meta"] = (label or author)[:80]
        if data.get("duration"):
            try:
                d_sec = int(data["duration"])
                if d_sec > 0:
                    out["duration_seconds"] = d_sec
            except (TypeError, ValueError):
                pass
        if not any(out.get(k) for k in ("image_url", "title", "summary")):
            return None
        return out
    except Exception:
        return None


def _extract_generic_video_duration_seconds(text: str, parser: _MetaParser, ld: Dict[str, Any]) -> Optional[int]:
    """Extract video duration in seconds from standard HTML/OG/JSON-LD/player metadata."""
    # 1. Schema.org JSON-LD VideoObject.duration (ISO 8601, e.g. PT00H06M13S)
    if ld.get("duration_seconds"):
        return int(ld["duration_seconds"])
    # 2. <meta property="video:duration" | itemprop="duration" | name="duration">
    for meta_key in ("video:duration", "duration"):
        raw = parser.meta.get(meta_key)
        if raw:
            try:
                secs = parse_duration_to_seconds(raw)
                if secs and 0 < secs <= 86400:
                    return secs
            except Exception:
                pass
    # 3. HTML data-duration attribute (e.g. <div id="js-shareData" data-duration="373">)
    for raw_dur in parser.data_durations:
        try:
            secs = parse_duration_to_seconds(raw_dur)
            if secs and 0 < secs <= 86400:
                return secs
        except Exception:
            pass
    # 4. Inline JS/JSON player metadata (flashvars, CLIPS_DATA, microdata, duration element)
    for pattern in (
        r'"video_duration"\s*:\s*"?(\d{1,5})"?',
        r'"videoDuration"\s*:\s*"?(\d{1,5})"?',
        r'"duration_seconds"\s*:\s*"?(\d{1,5})"?',
        r'"lengthSeconds"\s*:\s*"?(\d{1,5})"?',
        r'"duration"\s*:\s*"?(PT[0-9HMS]+)"?',
        r'"duration"\s*:\s*"(\d{1,2}:\d{2}(?::\d{2})?)"',
        r'itemprop=["\']duration["\'][^>]*content=["\'](PT[0-9HMS]+)["\']',
        r'content=["\'](PT[0-9HMS]+)["\'][^>]*itemprop=["\']duration["\']',
        r'class=["\'][^"\']*\bduration\b[^"\']*["\'][^>]*>\s*(\d{1,2}:\d{2}(?::\d{2})?)\s*<',
        r'"duration"\s*:\s*"?(\d{1,5})"?',
    ):
        m = re.search(pattern, text, re.I)
        if m:
            try:
                secs = parse_duration_to_seconds(m.group(1))
                if secs and 0 < secs <= 86400:
                    return secs
            except Exception:
                continue
    return None


def _extract_generic_page_tags(text: str, parser: _MetaParser, ld: Dict[str, Any], limit: int = 8) -> List[str]:
    """Extract tags/categories from standard meta tags, JSON-LD, dataLayer, and public HTML wrappers."""
    tags: List[str] = []
    seen = set()
    skip_words = {"suggest", "add tag", "tags", "edit", "more", "view all", "categories", "category", "hd"}

    def _add_tag(raw_val: str) -> None:
        if len(tags) >= limit:
            return
        cleaned = strip_html(html.unescape(str(raw_val or ""))).strip()
        if not cleaned or len(cleaned) > 32:
            return
        low = cleaned.lower()
        if low in skip_words:
            return
        tc = normalize_tag_value(cleaned)
        if tc and len(tc) >= 2 and tc not in seen:
            tags.append(tc)
            seen.add(tc)

    # 1. Standard meta tags (article:tag, video:tag, og:video:tag, keywords)
    for tag_key in ("article:tag", "video:tag", "og:video:tag", "keywords"):
        for raw_val in parser.meta_multi.get(tag_key, []):
            for part in re.split(r"[,;|]", raw_val):
                _add_tag(part)

    # 2. Meta context category / tag attributes (e.g. data-context-category, data-context-tag)
    for ctx_key in ("data-context-category", "data-context-tag"):
        for raw_val in parser.meta_multi.get(ctx_key, []):
            for part in re.split(r"[,;|]", raw_val):
                _add_tag(part)

    # 3. JSON-LD keywords / genre
    for t in list(ld.get("tags") or []):
        _add_tag(str(t))

    # 4. Inline dataLayer / JS category strings & arrays
    if len(tags) < limit:
        for pat in (
            r"""['"](?:categories_in_video|tags_in_video)['"]\s*:\s*['"]([^'"]{2,1000})['"]""",
            r'data-tags=["\']([^"\']{1,1000})["\']',
        ):
            for m in re.finditer(pat, text, re.I):
                for part in re.split(r"[,;|]", m.group(1)):
                    _add_tag(part)
                if len(tags) >= limit:
                    return tags
    if len(tags) < limit:
        for m in re.finditer(r'"(?:video_tags|tags|categories)"\s*:\s*\[([^\]]{1,2000})\]', text, re.I):
            blob = m.group(1)
            for item in re.findall(r'"([^"\\]{2,32})"', blob) or re.split(r"[,;|]", blob):
                _add_tag(item)
            if len(tags) >= limit:
                return tags

    # 5. Public HTML labeled category/tag links (data-label="category" | "tag")
    if len(tags) < limit:
        for label in parser.labeled_tags:
            _add_tag(label)
            if len(tags) >= limit:
                return tags

    # 6. Public HTML wrapper containers (.categoriesWrapper, .tagsWrapper) & search links
    if len(tags) < limit:
        for m_wrap in re.finditer(
            r'class=["\'][^"\']*\b(?:categoriesWrapper|tagsWrapper)\b[^"\']*["\'][^>]*>(.*?)</div>',
            text,
            re.I | re.S,
        ):
            for m_link in re.finditer(r'<a[^>]*>\s*([^<]{2,32}?)\s*</a>', m_wrap.group(1), re.I):
                _add_tag(m_link.group(1))
                if len(tags) >= limit:
                    return tags
    if len(tags) < limit:
        for m_link in re.finditer(r'href=["\']/video/search\?search=[^"\']+["\'][^>]*>\s*([^<]{2,32}?)\s*</a>', text, re.I):
            _add_tag(m_link.group(1))
            if len(tags) >= limit:
                return tags

    return tags


def _parse_generic_html_preview(text: str, final_url: str) -> Dict[str, Any]:
    """Parse generic public HTML metadata (OG, Twitter, meta, JSON-LD, dataLayer, duration, likes, tags)."""
    result: Dict[str, Any] = {}
    parser = _MetaParser()
    parser.feed(text)
    ld = _extract_json_ld_metadata(parser.ld_json_blocks, base_url=final_url)

    for key in ("og:image:secure_url", "og:image", "twitter:image", "twitter:image:src"):
        if parser.meta.get(key):
            result["image_url"] = urllib.parse.urljoin(final_url, parser.meta[key])
            break
    if not result.get("image_url") and ld.get("image_url"):
        result["image_url"] = ld["image_url"]
    if not result.get("image_url") and parser.links.get("image_src"):
        result["image_url"] = urllib.parse.urljoin(final_url, parser.links["image_src"])
    if not result.get("image_url"):
        for img_pat in (
            r'"image_url"\s*:\s*"(https?:[^"]+)"',
            r'"posterUrl"\s*:\s*"(https?:[^"]+)"',
        ):
            m_img = re.search(img_pat, text)
            if m_img:
                result["image_url"] = m_img.group(1).replace("\\/", "/")
                break

    title = parser.meta.get("og:title") or ld.get("title") or parser.meta.get("twitter:title") or parser.title
    if title:
        result["title"] = title[:160]
    desc = (
        parser.meta.get("og:description")
        or parser.meta.get("twitter:description")
        or parser.meta.get("description")
        or ld.get("summary")
    )
    if desc:
        result["summary"] = strip_html(desc)
    site = parser.meta.get("og:site_name") or ld.get("meta")
    if site:
        result["meta"] = str(site)[:80]

    dur_secs = _extract_generic_video_duration_seconds(text, parser, ld)
    if dur_secs:
        result["duration_seconds"] = dur_secs
    if ld.get("year"):
        result["year"] = ld["year"]
    elif parser.meta.get("video:release_date"):
        yr = _extract_year(parser.meta.get("video:release_date"))
        if yr:
            result["year"] = yr
    if ld.get("rating") not in (None, "", 0):
        result["rating"] = ld["rating"]
    if ld.get("likes") not in (None, "", 0):
        result["likes"] = int(ld["likes"])

    page_tags = _extract_generic_page_tags(text, parser, ld, limit=8)
    if page_tags:
        result["tags"] = page_tags  # type: ignore[assignment]
    result["source"] = "json-ld" if (ld and not parser.meta.get("og:image")) else "og-preview"
    return result


# ---------------------------------------------------------------------------
# Google Maps / Apple Maps parsing, enrichment & pinpointed previews
# ---------------------------------------------------------------------------

_GOOGLE_MAPS_HOST_RE = re.compile(r"^(?:maps\.)?google\.(?:com|[a-z]{2}|co\.[a-z]{2}|com\.[a-z]{2})$", re.I)
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b")
_EMAIL_IGNORE_DOMAINS = (
    "example.com", "example.org", "example.net", "google.com", "gstatic.com",
    "apple.com", "schema.org", "w3.org", "sentry.io", "wixpress.com",
    "cloudflare.com", "googleapis.com", "googleusercontent.com", "facebook.com",
    "instagram.com", "twitter.com", "x.com", "domain.com", "email.com",
)
_WEBSITE_SKIP_HOSTS = (
    "google.", "goo.gl", "apple.com", "maps.apple", "facebook.com", "fb.com",
    "instagram.com", "twitter.com", "x.com", "tiktok.com", "youtube.com",
    "youtu.be", "wikipedia.org", "yelp.com", "tripadvisor.", "zomato.com",
    "swiggy.com", "booking.com", "agoda.com", "makemytrip.com", "ubereats.com",
    "doordash.com", "linkedin.com", "wa.me", "whatsapp.com",
)


def detect_maps_provider(url: str) -> Optional[str]:
    """Return 'google-maps', 'apple-maps', or None for a given URL."""
    if not url:
        return None
    try:
        parsed = urllib.parse.urlsplit(url.strip())
    except Exception:
        return None
    host = (parsed.hostname or "").lower().rstrip(".")
    if host.startswith("www."):
        host = host[4:]
    elif host.startswith("m."):
        host = host[2:]
    path = (parsed.path or "").lower()

    if host in {"maps.app.goo.gl"}:
        return "google-maps"
    if host == "goo.gl" and path.startswith("/maps"):
        return "google-maps"
    if host.startswith("maps.google."):
        return "google-maps"
    if _GOOGLE_MAPS_HOST_RE.match(host) and (path == "/maps" or path.startswith("/maps/")):
        return "google-maps"
    if host in {"maps.apple.com", "maps.apple"} or host.endswith(".maps.apple.com"):
        return "apple-maps"
    return None


def is_maps_url(url: str) -> bool:
    return detect_maps_provider(url) is not None


def _parse_lat_lon_pair(raw: str) -> Optional[Tuple[float, float]]:
    if not raw:
        return None
    m = re.search(r"(-?\d{1,3}(?:\.\d+)?)\s*,\s*(-?\d{1,3}(?:\.\d+)?)", str(raw))
    if not m:
        return None
    try:
        lat = float(m.group(1))
        lon = float(m.group(2))
    except ValueError:
        return None
    if -90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0:
        return lat, lon
    return None


def _clean_maps_place_name(raw: str) -> str:
    if not raw:
        return ""
    text = urllib.parse.unquote_plus(str(raw)).strip()
    text = strip_html(text)
    # Strip trailing " - Google Maps" / " · Google Maps" / " - Apple Maps"
    text = re.sub(r"\s*[-·|]\s*(?:Google|Apple)\s+Maps\s*$", "", text, flags=re.I).strip()
    text = re.sub(r"\s+", " ", text)
    if text.lower() in {"google maps", "apple maps", "maps", "place", "search", "dir"}:
        return ""
    # Reject bare coordinate strings as titles
    if re.fullmatch(r"-?\d{1,3}(?:\.\d+)?\s*,\s*-?\d{1,3}(?:\.\d+)?", text):
        return ""
    return text[:160]


def _unwrap_google_redirect_url(raw_url: str) -> str:
    if not raw_url:
        return ""
    u = raw_url.strip()
    try:
        parsed = urllib.parse.urlsplit(u)
        host = (parsed.hostname or "").lower()
        if ("google." in host) and parsed.path in {"/url", "/local/url"}:
            qs = urllib.parse.parse_qs(parsed.query)
            for key in ("q", "url"):
                vals = qs.get(key)
                if vals and vals[0].startswith(("http://", "https://")):
                    return vals[0].strip()
    except Exception:
        pass
    return u


def _zoom_to_span_meters(zoom: Optional[float]) -> float:
    """Convert a web map zoom level (typically 12..19) to a tight vertical span in meters."""
    if zoom is None or zoom <= 0:
        return 600.0
    # Approximate visible height in meters around mid-latitudes for an 800px tall viewport.
    z = max(8.0, min(20.0, float(zoom)))
    span = 600.0 * (2.0 ** (16.5 - z))
    return max(160.0, min(25000.0, span))


def parse_maps_url(url: str) -> Optional[Dict[str, Any]]:
    """Extract provider, exact pin coordinates, zoom, name, address, and IDs from a Maps URL."""
    provider = detect_maps_provider(url)
    if not provider:
        return None
    parsed = urllib.parse.urlsplit(url.strip())
    host = (parsed.hostname or "").lower().rstrip(".")
    path = parsed.path or ""
    qs = urllib.parse.parse_qs(parsed.query, keep_blank_values=False)
    is_short = (
        host in {"maps.app.goo.gl"}
        or (host == "goo.gl" and path.lower().startswith("/maps"))
        or (host == "maps.apple" and path.lower().startswith("/p/"))
    )

    info: Dict[str, Any] = {
        "provider": provider,
        "url": url.strip(),
        "is_short": is_short,
        "lat": None,
        "lon": None,
        "zoom": None,
        "place_name": "",
        "address": "",
        "external_id": "",
    }

    if provider == "google-maps":
        # Prefer exact pin coordinates (!3d<lat>!4d<lon>) over camera center (@<lat>,<lon>).
        decoded_full = urllib.parse.unquote(url)
        m_pin = re.search(r"!3d(-?\d{1,3}\.\d+)!4d(-?\d{1,3}\.\d+)", decoded_full)
        if m_pin:
            pair = _parse_lat_lon_pair(f"{m_pin.group(1)},{m_pin.group(2)}")
            if pair:
                info["lat"], info["lon"] = pair

        m_at = re.search(r"@(-?\d{1,3}\.\d+),(-?\d{1,3}\.\d+)(?:,(\d+(?:\.\d+)?)z)?", decoded_full)
        if m_at:
            if info["lat"] is None:
                pair = _parse_lat_lon_pair(f"{m_at.group(1)},{m_at.group(2)}")
                if pair:
                    info["lat"], info["lon"] = pair
            if m_at.group(3):
                try:
                    info["zoom"] = float(m_at.group(3))
                except ValueError:
                    pass

        for z_key in ("z",):
            if info["zoom"] is None and qs.get(z_key):
                try:
                    info["zoom"] = float(qs[z_key][0])
                except ValueError:
                    pass

        for c_key in ("ll", "sll", "center", "q", "query", "destination"):
            vals = qs.get(c_key) or []
            if vals:
                raw_v = vals[0].strip()
                if info["lat"] is None and re.fullmatch(r"\s*-?\d{1,3}(?:\.\d+)?\s*,\s*-?\d{1,3}(?:\.\d+)?\s*", raw_v):
                    pair = _parse_lat_lon_pair(raw_v)
                    if pair:
                        info["lat"], info["lon"] = pair

        m_place = re.search(r"/maps/place/([^/@?#]+)", path, flags=re.I)
        if m_place:
            info["place_name"] = _clean_maps_place_name(m_place.group(1))
        if not info["place_name"]:
            for n_key in ("q", "query", "destination"):
                vals = qs.get(n_key) or []
                if vals:
                    candidate = vals[0].strip()
                    if candidate.lower().startswith("place_id:"):
                        info["external_id"] = f"gmaps:place:{candidate.split(':', 1)[1].strip()}"
                        continue
                    cleaned = _clean_maps_place_name(candidate)
                    if cleaned:
                        info["place_name"] = cleaned
                        break

        m_ftid = re.search(r"!1s(0x[0-9a-f]+:0x[0-9a-f]+)", decoded_full, flags=re.I)
        if m_ftid:
            info["external_id"] = f"gmaps:ftid:{m_ftid.group(1).lower()}"
        elif qs.get("cid"):
            info["external_id"] = f"gmaps:cid:{qs['cid'][0].strip()}"
        elif qs.get("query_place_id"):
            info["external_id"] = f"gmaps:place:{qs['query_place_id'][0].strip()}"
        elif qs.get("ftid"):
            info["external_id"] = f"gmaps:ftid:{qs['ftid'][0].strip().lower()}"

    else:  # apple-maps
        for c_key in ("coordinate", "ll", "sll", "daddr", "q"):
            vals = qs.get(c_key) or []
            if vals:
                raw_v = vals[0].strip()
                if c_key == "q" and not re.fullmatch(r"\s*-?\d{1,3}(?:\.\d+)?\s*,\s*-?\d{1,3}(?:\.\d+)?\s*", raw_v):
                    continue
                pair = _parse_lat_lon_pair(raw_v)
                if pair:
                    info["lat"], info["lon"] = pair
                    break

        if qs.get("z"):
            try:
                info["zoom"] = float(qs["z"][0])
            except ValueError:
                pass
        elif qs.get("spn"):
            pair = _parse_lat_lon_pair(qs["spn"][0])
            if pair and pair[0] > 0:
                # Rough conversion from latitude delta degrees to zoom level
                import math
                approx_z = max(8.0, min(19.0, 10.0 - math.log2(max(pair[0], 1e-5))))
                info["zoom"] = approx_z

        for n_key in ("name", "q"):
            vals = qs.get(n_key) or []
            if vals:
                cleaned = _clean_maps_place_name(vals[0])
                if cleaned:
                    info["place_name"] = cleaned
                    break
        if qs.get("address"):
            info["address"] = strip_html(qs["address"][0]).strip()
        if qs.get("auid"):
            info["external_id"] = f"amaps:auid:{qs['auid'][0].strip()}"
        elif qs.get("place-id"):
            info["external_id"] = f"amaps:place:{qs['place-id'][0].strip()}"

    return info


def expand_maps_short_url(url: str) -> str:
    """Safely follow redirects on short Google/Apple Maps share links and return final URL."""
    try:
        _, _, final_url = _http_fetch(
            url,
            headers={
                "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.5",
                "Accept-Language": "en-US,en;q=0.9",
            },
            max_bytes=128 * 1024,
            allow_truncate=True,
            max_attempts=3,
        )
        return final_url or url
    except Exception:
        return url


def _extract_email_from_text(text: str) -> str:
    if not text:
        return ""
    candidates: List[str] = []
    for m in re.finditer(r"mailto:([A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,})", text, flags=re.I):
        candidates.append(m.group(1))
    if not candidates:
        candidates = _EMAIL_RE.findall(text)
    for raw in candidates:
        em = raw.strip().lower().strip(".,;:'\"<>()")
        if "@" not in em:
            continue
        local, domain = em.split("@", 1)
        if not local or not domain:
            continue
        if any(em.endswith(ext) for ext in (".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif", ".css", ".js")):
            continue
        if any(bad in domain for bad in _EMAIL_IGNORE_DOMAINS):
            continue
        if local in {"noreply", "no-reply", "donotreply"}:
            continue
        return em
    return ""


def _parse_star_rating_to_10(raw_text: str) -> Optional[float]:
    if not raw_text:
        return None
    m = re.search(r"(\d(?:\.\d)?)\s*(?:stars?|out of 5|/\s*5|★)", raw_text, flags=re.I)
    if not m:
        m = re.search(r"★+\s*·?\s*(\d(?:\.\d)?)", raw_text)
    if not m:
        return None
    try:
        val = float(m.group(1))
        if 0.0 < val <= 5.0:
            return round(val * 2.0, 1)
    except ValueError:
        pass
    return None


def _extract_place_details_from_html(html_text: str, final_url: str, provider: str) -> Dict[str, Any]:
    """Extract whatever public place metadata exists in static HTML / JSON-LD / meta tags."""
    out: Dict[str, Any] = {}
    if not html_text:
        return out
    head_low = html_text[:8000].lower()
    if any(marker in head_low for marker in (
        "cf-browser-verification",
        "<title>just a moment...</title>",
        "attention required! | cloudflare",
        "verify you are human",
        "g-recaptcha-response",
        "/sorry/index",
    )):
        return out

    parser = _MetaParser()
    try:
        parser.feed(html_text)
    except Exception:
        pass

    ld = _extract_json_ld_metadata(parser.ld_json_blocks, base_url=final_url)
    for k in ("title", "summary", "rating", "telephone", "email", "website", "opening_hours", "address", "lat", "lon", "place_type", "image_url"):
        if ld.get(k) not in (None, "", []):
            out[k] = ld[k]

    og_title = parser.meta.get("og:title") or parser.meta.get("twitter:title") or parser.title
    og_desc = parser.meta.get("og:description") or parser.meta.get("twitter:description") or parser.meta.get("description")
    og_img = parser.meta.get("og:image") or parser.meta.get("twitter:image") or ""

    if not out.get("title") and og_title:
        cleaned_t = _clean_maps_place_name(og_title.split(" · ")[0])
        if cleaned_t:
            out["title"] = cleaned_t

    if og_desc:
        desc_clean = strip_html(og_desc).strip()
        if not out.get("rating"):
            r = _parse_star_rating_to_10(desc_clean)
            if r is not None:
                out["rating"] = r
        # Google Maps og:description often looks like "★★★★★ · Coffee shop · Indiranagar" or "Find local businesses..."
        parts = [p.strip() for p in re.split(r"\s*·\s*", desc_clean) if p.strip()]
        if parts and "find local businesses" not in desc_clean.lower() and "view maps and get driving directions" not in desc_clean.lower():
            filtered = [p for p in parts if not re.fullmatch(r"[★☆⭐\s]+", p) and not re.fullmatch(r"\d(?:\.\d)?(?:\s*\([\d,]+\))?", p)]
            if not out.get("place_type") and filtered:
                # First concise non-star part is usually the category/type
                cand = filtered[0]
                if 2 <= len(cand) <= 48 and "," not in cand and not re.search(r"\b\d{5,6}\b", cand):
                    out["place_type"] = cand
            if not out.get("summary") and len(desc_clean) >= 18 and not desc_clean.startswith("★"):
                out["summary"] = desc_clean
        if not out.get("email"):
            em = _extract_email_from_text(desc_clean)
            if em:
                out["email"] = em

    if not out.get("image_url") and og_img:
        out["image_url"] = urllib.parse.urljoin(final_url, og_img.strip())

    # If og:image is a Google staticmap URL, record whether it centers on our place coordinate.
    img_u = str(out.get("image_url") or "")
    if "staticmap" in img_u.lower():
        try:
            sm_qs = urllib.parse.parse_qs(urllib.parse.urlsplit(img_u).query)
            if sm_qs.get("center"):
                pair = _parse_lat_lon_pair(sm_qs["center"][0])
                if pair:
                    if out.get("lat") is None:
                        out["lat"], out["lon"] = pair
                    out["staticmap_centered"] = True
        except Exception:
            pass

    # Extract email from static HTML mailto links if present
    if not out.get("email"):
        m_mailto = re.findall(r"href=[\"']mailto:([^\"'?]+)", html_text, flags=re.I)
        for cand in m_mailto:
            em = _extract_email_from_text(f"mailto:{cand}")
            if em:
                out["email"] = em
                break

    # Best-effort extraction from Google Maps inline APP_INITIALIZATION_STATE (no JS execution)
    if provider == "google-maps" and "APP_INITIALIZATION_STATE" in html_text:
        m_state = re.search(r"window\.APP_INITIALIZATION_STATE\s*=\s*(\[.*?\]);", html_text, flags=re.S)
        if m_state:
            raw_state = m_state.group(1)
            # Extract unescaped URLs/phones only when clearly structured
            if not out.get("telephone"):
                m_tel = re.search(r'"tel:(\+?[0-9][0-9\-\s()]{6,20})"', raw_state)
                if m_tel:
                    out["telephone"] = m_tel.group(1).strip()
            if not out.get("website"):
                for m_url in re.finditer(r'"(https?://[^"\\]{6,180})"', raw_state):
                    cand_u = _unwrap_google_redirect_url(m_url.group(1))
                    host = extract_domain(cand_u)
                    if host and not any(skip in host for skip in _WEBSITE_SKIP_HOSTS) and not any(host.endswith(ext) for ext in ("gstatic.com", "ggpht.com", "googleapis.com")):
                        out["website"] = cand_u
                        break

    return out


def _find_chrome_binary() -> Optional[str]:
    candidates = [
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
    ]
    return next((c for c in candidates if c and os.path.exists(c)), None)


def _scrape_maps_dom_with_chrome(url: str, provider: str) -> Dict[str, Any]:
    """Best-effort JS-rendered DOM read for public Maps pages using local Chrome (bails on CAPTCHA/login)."""
    chrome_bin = _find_chrome_binary()
    if not chrome_bin:
        return {}
    try:
        _assert_public_url(url)
    except Exception:
        return {}
    try:
        proc = subprocess.run(
            [
                chrome_bin,
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--dump-dom",
                "--virtual-time-budget=9000",
                url,
            ],
            capture_output=True,
            text=True,
            timeout=28,
            errors="replace",
        )
        dom = proc.stdout or ""
    except Exception:
        return {}
    if not dom or len(dom) < 500:
        return {}

    low = dom[:25000].lower()
    if any(marker in low for marker in (
        "verify you are human",
        "g-recaptcha",
        "cf-browser-verification",
        "/sorry/index",
        "unusual traffic from your computer",
        "accounts.google.com/servicelogin",
    )):
        return {}

    out: Dict[str, Any] = {}
    if provider == "google-maps":
        # Title: h1 (e.g. DUwDvf)
        for pat in (
            r'<h1[^>]*class="[^"]*DUwDvf[^"]*"[^>]*>(.*?)</h1>',
            r"<h1[^>]*>(.*?)</h1>",
        ):
            m = re.search(pat, dom, flags=re.S | re.I)
            if m:
                t = _clean_maps_place_name(m.group(1))
                if t:
                    out["title"] = t
                    break

        # Rating (e.g. aria-label="4.5 stars")
        m_rat = re.search(r'aria-label="(\d(?:\.\d)?)\s*stars?"', dom, flags=re.I)
        if m_rat:
            try:
                rv = float(m_rat.group(1))
                if 0 < rv <= 5.0:
                    out["rating"] = round(rv * 2.0, 1)
            except ValueError:
                pass

        # Place category/type (right under star rating below title)
        for pat in (
            r'<button[^>]*jsaction="[^"]*\.category"[^>]*>(.*?)</button>',
            r'<button[^>]*class="[^"]*DkEaL[^"]*"[^>]*>(.*?)</button>',
        ):
            m = re.search(pat, dom, flags=re.S | re.I)
            if m:
                cat = strip_html(m.group(1)).strip()
                if cat and 2 <= len(cat) <= 60:
                    out["place_type"] = cat
                    break

        # About / editorial description
        for pat in (
            r'<div[^>]*class="[^"]*PYvSYb[^"]*"[^>]*>(.*?)</div>',
            r'<button[^>]*data-section-id="editorial"[^>]*>(.*?)</button>',
            r'<div[^>]*aria-label="About [^"]*"[^>]*>(.*?)</div>',
        ):
            m = re.search(pat, dom, flags=re.S | re.I)
            if m:
                desc = strip_html(m.group(1)).strip()
                if desc and len(desc) >= 12:
                    out["summary"] = desc
                    break

        # Address
        m_addr = re.search(r'data-item-id="address"[^>]*aria-label="Address:\s*([^"]+)"', dom, flags=re.I)
        if not m_addr:
            m_addr = re.search(r'aria-label="Address:\s*([^"]+)"[^>]*data-item-id="address"', dom, flags=re.I)
        if m_addr:
            out["address"] = html.unescape(m_addr.group(1)).strip()

        # Phone
        m_ph = re.search(r'data-item-id="phone:tel:([^"]+)"', dom, flags=re.I)
        if m_ph:
            out["telephone"] = urllib.parse.unquote(m_ph.group(1)).strip()
        else:
            m_ph2 = re.search(r'aria-label="Phone:\s*([^"]+)"', dom, flags=re.I)
            if m_ph2:
                out["telephone"] = html.unescape(m_ph2.group(1)).strip()

        # Website
        for pat in (
            r'<a[^>]*data-item-id="authority"[^>]*href="([^"]+)"',
            r'<a[^>]*href="([^"]+)"[^>]*data-item-id="authority"',
        ):
            m_web = re.search(pat, dom, flags=re.I)
            if m_web:
                raw_w = html.unescape(m_web.group(1)).strip()
                out["website"] = _unwrap_google_redirect_url(raw_w)
                break

        # Hours
        m_oh = re.search(r'aria-label="(Hours:\s*[^"]+)"', dom, flags=re.I)
        if not m_oh:
            m_oh = re.search(r'data-item-id="oh"[^>]*aria-label="([^"]+)"', dom, flags=re.I)
        if m_oh:
            oh_txt = html.unescape(m_oh.group(1)).strip()
            oh_txt = re.sub(r"^Hours:\s*", "", oh_txt, flags=re.I)
            oh_txt = re.sub(r"\.\s*Hide open hours for the week.*$", "", oh_txt, flags=re.I)
            oh_txt = re.sub(r"\s+", " ", oh_txt).strip()
            if oh_txt:
                out["opening_hours"] = oh_txt[:240]
        else:
            m_open = re.search(r'((?:Open|Closed)(?:\s+24 hours|\s+now)?(?:\s*⋅|\s*·)?\s*(?:Closes|Opens)\s+[0-9:\sAPMapm]+)', dom)
            if m_open:
                out["opening_hours"] = re.sub(r"\s+", " ", html.unescape(m_open.group(1))).strip()

    else:  # apple-maps
        m_h1 = re.search(r"<h1[^>]*>(.*?)</h1>", dom, flags=re.S | re.I)
        if m_h1:
            t = _clean_maps_place_name(m_h1.group(1))
            if t:
                out["title"] = t
        m_rat = re.search(r'aria-label="(\d(?:\.\d)?)\s*(?:out of 5|stars?)"', dom, flags=re.I)
        if m_rat:
            try:
                rv = float(m_rat.group(1))
                if 0 < rv <= 5.0:
                    out["rating"] = round(rv * 2.0, 1)
            except ValueError:
                pass
        m_tel = re.search(r'href="tel:([^"]+)"', dom, flags=re.I)
        if m_tel:
            out["telephone"] = urllib.parse.unquote(m_tel.group(1)).strip()
        m_web = re.search(r'aria-label="[^"]*Website[^"]*"[^>]*href="(https?://[^"]+)"', dom, flags=re.I)
        if m_web:
            out["website"] = html.unescape(m_web.group(1)).strip()

    # Email from mailto anywhere in rendered DOM
    em = _extract_email_from_text(dom)
    if em:
        out["email"] = em

    return out


def _ensure_map_binary() -> Optional[Path]:
    if sys.platform != "darwin":
        return None
    if MAP_BIN_PATH.exists():
        return MAP_BIN_PATH
    if not MAP_SRC_PATH.exists():
        return None
    swiftc_bin = shutil.which("swiftc") or ("/usr/bin/swiftc" if os.path.exists("/usr/bin/swiftc") else None)
    if not swiftc_bin:
        return None
    try:
        MAP_BIN_PATH.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [swiftc_bin, "-O", str(MAP_SRC_PATH), "-o", str(MAP_BIN_PATH)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=60,
        )
        return MAP_BIN_PATH if MAP_BIN_PATH.exists() else None
    except Exception:
        return None


def _lookup_mapkit_place(lat: float, lon: float, query: str = "") -> Dict[str, Any]:
    """Query macOS native MKLocalSearch (keyless) for place name, category, phone, website, address."""
    bin_path = _ensure_map_binary()
    if not bin_path:
        return {}
    cmd = [str(bin_path), "lookup", f"{lat:.7f}", f"{lon:.7f}"]
    if query:
        cmd.append(query)
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
        raw = (proc.stdout or "").strip()
        if not raw:
            return {}
        data = json.loads(raw)
        if isinstance(data, dict) and data.get("ok"):
            return data
    except Exception:
        pass
    return {}


def _lookup_nominatim_place(lat: float, lon: float, query: str = "") -> Dict[str, Any]:
    """Query OpenStreetMap Nominatim (keyless, respectful UA) for place metadata & extratags."""
    headers = {"User-Agent": WIKIMEDIA_USER_AGENT, "Accept": "application/json"}
    out: Dict[str, Any] = {}
    hit: Optional[Dict[str, Any]] = None
    try:
        rev_url = (
            "https://nominatim.openstreetmap.org/reverse"
            f"?format=jsonv2&lat={lat:.7f}&lon={lon:.7f}&zoom=18&extratags=1&addressdetails=1"
        )
        raw, _, _ = _http_fetch(rev_url, headers=headers, max_bytes=256 * 1024, max_attempts=2, timeout=8)
        data = json.loads(raw.decode("utf-8", errors="replace"))
        if isinstance(data, dict) and data.get("display_name"):
            hit = data
    except Exception:
        pass

    # If reverse result name doesn't match the requested place name, try a bounded search near (lat, lon).
    if query:
        q_key = normalize_title_key(query)
        h_name = normalize_title_key(str((hit or {}).get("name") or ""))
        if not h_name or (q_key not in h_name and h_name not in q_key):
            try:
                delta = 0.015
                viewbox = f"{lon - delta:.6f},{lat + delta:.6f},{lon + delta:.6f},{lat - delta:.6f}"
                s_url = (
                    "https://nominatim.openstreetmap.org/search"
                    f"?format=jsonv2&q={urllib.parse.quote(query)}&viewbox={viewbox}&bounded=1&limit=3&extratags=1&addressdetails=1"
                )
                raw, _, _ = _http_fetch(s_url, headers=headers, max_bytes=256 * 1024, max_attempts=2, timeout=8)
                results = json.loads(raw.decode("utf-8", errors="replace"))
                if isinstance(results, list) and results:
                    hit = results[0]
            except Exception:
                pass

    if not hit:
        return out
    extra = hit.get("extratags") if isinstance(hit.get("extratags"), dict) else {}
    if hit.get("name"):
        out["name"] = str(hit["name"]).strip()
    if hit.get("display_name"):
        out["address"] = str(hit["display_name"]).strip()
    raw_type = str(hit.get("type") or "").strip()
    if raw_type and raw_type not in {"yes", "building", "house", "residential", "road", "unclassified"}:
        out["place_type"] = raw_type.replace("_", " ").capitalize()
    for ph_k in ("phone", "contact:phone", "contact:mobile"):
        if extra.get(ph_k):
            out["telephone"] = str(extra[ph_k]).strip()
            break
    for w_k in ("website", "contact:website", "url"):
        val = str(extra.get(w_k) or "").strip()
        if val.startswith(("http://", "https://")):
            out["website"] = val
            break
    for e_k in ("email", "contact:email"):
        val = _extract_email_from_text(str(extra.get(e_k) or ""))
        if val:
            out["email"] = val
            break
    if extra.get("opening_hours"):
        out["opening_hours"] = str(extra["opening_hours"]).strip()
    if extra.get("description"):
        out["summary"] = str(extra["description"]).strip()
    return out


def _fetch_website_place_extras(website_url: str) -> Dict[str, Any]:
    """Fetch a place's official homepage once to extract missing email, about text, phone, or hours."""
    if not website_url:
        return {}
    host = extract_domain(website_url)
    if not host or any(skip in host for skip in _WEBSITE_SKIP_HOSTS):
        return {}
    out: Dict[str, Any] = {}
    try:
        raw, ct, final_url = _http_fetch(
            website_url,
            headers={
                "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.5",
                "Accept-Language": "en-US,en;q=0.9",
            },
            max_bytes=512 * 1024,
            allow_truncate=True,
            max_attempts=2,
            timeout=8,
        )
        if "html" not in ct and ct != "":
            return out
        text = raw.decode("utf-8", errors="replace")
        head_low = text[:6000].lower()
        if any(m in head_low for m in ("cf-browser-verification", "<title>just a moment...</title>", "verify you are human", "g-recaptcha-response")):
            return out
        parser = _MetaParser()
        try:
            parser.feed(text)
        except Exception:
            pass
        ld = _extract_json_ld_metadata(parser.ld_json_blocks, base_url=final_url)
        for k in ("summary", "telephone", "email", "opening_hours", "rating", "address", "place_type"):
            if ld.get(k) not in (None, "", []):
                out[k] = ld[k]
        if not out.get("email"):
            em = _extract_email_from_text(text)
            if em:
                out["email"] = em
        if not out.get("summary"):
            desc = parser.meta.get("og:description") or parser.meta.get("description") or ""
            desc_c = strip_html(desc).strip()
            if desc_c and len(desc_c) >= 24:
                out["summary"] = desc_c
    except Exception:
        return {}
    return out


def _format_place_summary(
    *,
    about: str = "",
    address: str = "",
    hours: str = "",
    phone: str = "",
    website: str = "",
    email: str = "",
) -> str:
    """Format a place's description with contact details and opening hours cleanly at the bottom."""
    clean_about = clean_summary(about, max_len=360) if about else ""
    clean_addr = re.sub(r"\s+", " ", strip_html(address)).strip() if address else ""
    details: List[str] = []

    if clean_addr and (not clean_about or normalize_title_key(clean_addr[:24]) not in normalize_title_key(clean_about)):
        if clean_about:
            details.append(f"Address: {clean_addr}")
        else:
            clean_about = clean_addr
    if hours:
        details.append(f"Hours: {' '.join(hours.split())}")
    if phone:
        details.append(f"Phone: {' '.join(phone.split())}")
    if website:
        details.append(f"Website: {website.strip()}")
    if email:
        details.append(f"Email: {email.strip()}")

    if clean_about and details:
        return clean_about + "\n\n" + "\n".join(details)
    if details:
        return "\n".join(details)
    return clean_about


def try_mapkit_snapshot(
    lat: float,
    lon: float,
    item_id: str,
    *,
    title: str = "",
    zoom: Optional[float] = None,
) -> Optional[Tuple[str, str]]:
    """Render a crisp 1280x800 pinpointed Apple Maps PNG via bin/bookmarks-map (MKMapSnapshotter)."""
    bin_path = _ensure_map_binary()
    if not bin_path:
        return None
    span = _zoom_to_span_meters(zoom)
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as pf:
        png_path = Path(pf.name)
    try:
        cmd = [str(bin_path), "snapshot", f"{lat:.7f}", f"{lon:.7f}", str(png_path), title[:60], f"{span:.1f}"]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=28)
        data = png_path.read_bytes()
        if len(data) < MIN_RASTER_BYTES:
            return None
        return save_thumbnail_bytes(item_id, data, "image/png")
    except Exception:
        return None
    finally:
        if png_path.exists():
            png_path.unlink()


def _wrap_staticmap_with_pin_svg(image_bytes: bytes, content_type: str, title: str = "") -> bytes:
    """Overlay a sharp teardrop pin at the center of a centered static map image (pure-stdlib fallback)."""
    mime = content_type if content_type in {"image/png", "image/jpeg", "image/webp"} else "image/png"
    b64 = base64.b64encode(image_bytes).decode("ascii")
    lbl = html.escape((title[:36] + "…") if len(title) > 37 else title) if title else ""
    pill_svg = ""
    if lbl:
        pw = max(110, min(420, len(lbl) * 10 + 30))
        px = 640 - pw / 2
        pill_svg = (
            f'<rect x="{px:.1f}" y="294" width="{pw:.1f}" height="36" rx="18" fill="rgba(255,255,255,0.95)" stroke="rgba(15,23,42,0.12)" stroke-width="1"/>'
            f'<text x="640" y="318" text-anchor="middle" font-family="-apple-system, BlinkMacSystemFont, sans-serif" font-size="16" font-weight="600" fill="#111827">{lbl}</text>'
        )
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 800" width="1280" height="800">'
        f'<image href="data:{mime};base64,{b64}" x="0" y="0" width="1280" height="800" preserveAspectRatio="xMidYMid slice"/>'
        '<ellipse cx="640" cy="400" rx="26" ry="11" fill="rgba(225,29,72,0.20)" stroke="rgba(225,29,72,0.40)" stroke-width="1.5"/>'
        '<path d="M640 400 C635 381 618 369 618 353 A22 22 0 1 1 662 353 C662 369 645 381 640 400 Z" fill="#e11d48" stroke="#ffffff" stroke-width="3"/>'
        '<circle cx="640" cy="353" r="8" fill="#ffffff"/>'
        f'{pill_svg}'
        '</svg>'
    )
    return svg.encode("utf-8")


def render_place_fallback_svg(
    title: str,
    domain: str,
    place_type: str = "",
    lat: Optional[float] = None,
    lon: Optional[float] = None,
) -> bytes:
    """Clean map-styled SVG fallback with a central pin icon and coordinates."""
    safe_title = html.escape((title[:42] + "…") if len(title) > 43 else (title or "Saved Place"))
    safe_sub = html.escape(" · ".join(p for p in (place_type, domain) if p)[:60])
    coord_txt = f"{lat:.5f}, {lon:.5f}" if (lat is not None and lon is not None) else ""
    coord_svg = (
        f'<text x="640" y="576" text-anchor="middle" font-family="ui-monospace, SFMono-Regular, monospace" font-size="18" fill="#64748b">{html.escape(coord_txt)}</text>'
        if coord_txt
        else ""
    )
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 800" width="1280" height="800">'
        '<defs><pattern id="grid" width="80" height="80" patternUnits="userSpaceOnUse">'
        '<path d="M 80 0 L 0 0 0 80" fill="none" stroke="rgba(148,163,184,0.22)" stroke-width="1.5"/></pattern></defs>'
        '<rect width="1280" height="800" fill="#eef4f0"/>'
        '<rect width="1280" height="800" fill="url(#grid)"/>'
        '<path d="M-20 560 Q320 440 640 500 T1300 410" fill="none" stroke="#dbeafe" stroke-width="34" stroke-linecap="round"/>'
        '<path d="M220 -20 Q420 260 640 400 T1060 820" fill="none" stroke="#ffffff" stroke-width="26"/>'
        '<path d="M-20 260 Q480 320 1300 220" fill="none" stroke="#ffffff" stroke-width="18"/>'
        '<ellipse cx="640" cy="400" rx="34" ry="14" fill="rgba(225,29,72,0.18)"/>'
        '<path d="M640 400 C633 374 610 358 610 336 A30 30 0 1 1 670 336 C670 358 647 374 640 400 Z" fill="#e11d48" stroke="#ffffff" stroke-width="4"/>'
        '<circle cx="640" cy="336" r="11" fill="#ffffff"/>'
        f'<text x="640" y="492" text-anchor="middle" font-family="-apple-system, BlinkMacSystemFont, sans-serif" font-size="38" font-weight="700" fill="#0f172a">{safe_title}</text>'
        f'<text x="640" y="534" text-anchor="middle" font-family="-apple-system, BlinkMacSystemFont, sans-serif" font-size="22" fill="#475569">{safe_sub}</text>'
        f'{coord_svg}'
        '</svg>'
    )
    return svg.encode("utf-8")


def fetch_maps_preview(url: str) -> Dict[str, Any]:
    """Fetch place metadata and pin coordinates for Google Maps or Apple Maps links."""
    parsed = parse_maps_url(url)
    if not parsed:
        return {}
    provider = parsed["provider"]
    final_url = url

    # 1. Expand shortened links (maps.app.goo.gl, goo.gl/maps, maps.apple/p/...)
    if parsed.get("is_short"):
        expanded = expand_maps_short_url(url)
        if expanded and expanded != url:
            final_url = expanded
            reparsed = parse_maps_url(expanded)
            if reparsed:
                parsed = reparsed

    lat: Optional[float] = parsed.get("lat")
    lon: Optional[float] = parsed.get("lon")
    zoom: Optional[float] = parsed.get("zoom")
    title = parsed.get("place_name") or ""
    address = parsed.get("address") or ""
    place_type = ""
    about = ""
    phone = ""
    website = ""
    email = ""
    hours = ""
    rating: Optional[float] = None
    ext_id = parsed.get("external_id") or ""
    image_url = ""
    staticmap_centered = False

    def _merge(src: Dict[str, Any], *, prefer: bool = False) -> None:
        nonlocal lat, lon, title, address, place_type, about, phone, website, email, hours, rating, image_url, staticmap_centered
        if src.get("lat") is not None and src.get("lon") is not None and (prefer or lat is None):
            lat = float(src["lat"])
            lon = float(src["lon"])
        for val, cur_name in (
            (src.get("title") or src.get("name"), "title"),
            (src.get("address"), "address"),
            (src.get("place_type") or src.get("category"), "place_type"),
            (src.get("summary") or src.get("about"), "about"),
            (src.get("telephone") or src.get("phone"), "phone"),
            (src.get("website"), "website"),
            (src.get("email"), "email"),
            (src.get("opening_hours") or src.get("hours"), "hours"),
            (src.get("image_url"), "image_url"),
        ):
            s = str(val or "").strip()
            if not s:
                continue
            if cur_name == "title" and (prefer or not title):
                cleaned_t = _clean_maps_place_name(s)
                if cleaned_t:
                    title = cleaned_t
            elif cur_name == "address" and (prefer or not address):
                address = s
            elif cur_name == "place_type" and (prefer or not place_type):
                place_type = s
            elif cur_name == "about" and (prefer or not about):
                about = s
            elif cur_name == "phone" and (prefer or not phone):
                phone = s
            elif cur_name == "website" and (prefer or not website):
                website = _unwrap_google_redirect_url(s)
            elif cur_name == "email" and (prefer or not email):
                email = s
            elif cur_name == "hours" and (prefer or not hours):
                hours = s
            elif cur_name == "image_url" and (prefer or not image_url):
                image_url = s
        if src.get("rating") is not None and (prefer or rating is None):
            try:
                rv = float(src["rating"])
                if 0 < rv <= 10.0:
                    rating = round(rv, 1)
            except (TypeError, ValueError):
                pass
        if src.get("staticmap_centered"):
            staticmap_centered = True

    # 2. Static HTML fetch (fast, extracts og:*, JSON-LD, APP_INITIALIZATION_STATE, staticmap URL)
    try:
        raw, ct, fetched_final = _http_fetch(
            final_url,
            headers={
                "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.5",
                "Accept-Language": "en-US,en;q=0.9",
            },
            max_bytes=2 * 1024 * 1024,
            allow_truncate=True,
            max_attempts=3,
            timeout=10,
        )
        if fetched_final and fetched_final != final_url:
            final_url = fetched_final
            reparsed2 = parse_maps_url(fetched_final)
            if reparsed2:
                if lat is None and reparsed2.get("lat") is not None:
                    lat, lon = reparsed2["lat"], reparsed2["lon"]
                if zoom is None and reparsed2.get("zoom") is not None:
                    zoom = reparsed2["zoom"]
                if not title and reparsed2.get("place_name"):
                    title = reparsed2["place_name"]
                if not ext_id and reparsed2.get("external_id"):
                    ext_id = reparsed2["external_id"]
        if "html" in ct or ct == "":
            html_meta = _extract_place_details_from_html(raw.decode("utf-8", errors="replace"), final_url, provider)
            _merge(html_meta)
    except Exception:
        pass

    # 3. Headless Chrome DOM read for JS-rendered place details (only if key details still missing)
    if not (rating is not None and place_type and phone and website and hours):
        dom_meta = _scrape_maps_dom_with_chrome(final_url, provider)
        if dom_meta:
            _merge(dom_meta)

    # 4. Native macOS MKLocalSearch enrichment (great for Apple Maps & missing Google Maps phone/website/type)
    if lat is not None and lon is not None and not (title and place_type and phone and website and address):
        mk_meta = _lookup_mapkit_place(lat, lon, query=title)
        if mk_meta:
            # Prefer MKLocalSearch coordinates ONLY when URL didn't supply a tight pin
            _merge(mk_meta, prefer=False)

    # 5. OpenStreetMap Nominatim enrichment (keyless fallback for hours/email/description/type/phone/website)
    if lat is not None and lon is not None and not (place_type and phone and website and email and hours and about):
        nom_meta = _lookup_nominatim_place(lat, lon, query=title)
        if nom_meta:
            _merge(nom_meta)

    # 6. Official website homepage lookup for missing email / about / hours / phone
    if website and (not email or not about or not hours or not phone):
        web_meta = _fetch_website_place_extras(website)
        if web_meta:
            _merge(web_meta)

    result: Dict[str, Any] = {
        "source": provider,
        "preserve_summary": True,
    }
    if title:
        result["title"] = title
    if place_type:
        result["meta"] = place_type
        tag_val = normalize_tag_value(place_type)
        if tag_val:
            result["tags"] = [tag_val]
    if rating is not None:
        result["rating"] = rating
    formatted_summary = _format_place_summary(
        about=about,
        address=address,
        hours=hours,
        phone=phone,
        website=website,
        email=email,
    )
    if formatted_summary:
        result["summary"] = formatted_summary
    if ext_id:
        result["external_id"] = ext_id
    if lat is not None and lon is not None:
        result["lat"] = lat
        result["lon"] = lon
    if zoom is not None:
        result["zoom"] = zoom
    if image_url:
        result["image_url"] = image_url
    if staticmap_centered:
        result["staticmap_centered"] = True
    return result


def fetch_page_preview(url: str) -> Dict[str, Any]:
    result: Dict[str, Any] = {}
    yt_id = extract_youtube_id(url)
    if yt_id:
        if is_youtube_shorts_url(url):
            result["image_url"] = f"https://i.ytimg.com/vi/{yt_id}/oardefault.jpg"
            result["fallback_image_url"] = f"https://i.ytimg.com/vi/{yt_id}/maxresdefault.jpg"
        else:
            result["image_url"] = f"https://i.ytimg.com/vi/{yt_id}/maxresdefault.jpg"
            result["fallback_image_url"] = f"https://i.ytimg.com/vi/{yt_id}/hqdefault.jpg"
        result["source"] = "youtube"
        try:
            oembed_url = "https://www.youtube.com/oembed?format=json&url=" + urllib.parse.quote(url, safe="")
            data = _http_json(oembed_url)
            if data.get("title"):
                result["title"] = str(data["title"]).strip()
            if data.get("author_name"):
                result["meta"] = f"YouTube · {data['author_name']}"
        except Exception:
            pass
        yt_meta = fetch_youtube_page_meta(url)
        if yt_meta.get("duration_seconds"):
            result["duration_seconds"] = yt_meta["duration_seconds"]
        if yt_meta.get("likes"):
            result["likes"] = yt_meta["likes"]
        return result

    host = extract_domain(url)
    if host.endswith("wikipedia.org"):
        m = re.match(r"^/wiki/([^?#]+)", urllib.parse.urlsplit(url).path)
        if m:
            try:
                lang = host.split(".")[0] if host.count(".") >= 2 else "en"
                page_slug = m.group(1)
                summary_url = f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{page_slug}"
                summary = _http_json(summary_url)
                img = (summary.get("originalimage") or {}).get("source") or (summary.get("thumbnail") or {}).get("source") or ""
                if img:
                    result["image_url"] = img
                if summary.get("title"):
                    result["title"] = str(summary["title"])[:160]
                if summary.get("extract"):
                    result["summary"] = strip_html(str(summary["extract"]))
                result["meta"] = summary.get("description") or "Wikipedia"
                result["source"] = "wikipedia"
                return result
            except Exception:
                pass

    if host == "vimeo.com" or host.endswith(".vimeo.com"):
        v_preview = _fetch_oembed_preview(
            "https://vimeo.com/api/oembed.json?url=" + urllib.parse.quote(url, safe=""),
            "vimeo",
            "Vimeo",
        )
        if v_preview:
            return v_preview

    if host in {"dailymotion.com", "dai.ly"} or host.endswith(".dailymotion.com"):
        dm_preview = _fetch_oembed_preview(
            "https://www.dailymotion.com/services/oembed?format=json&url=" + urllib.parse.quote(url, safe=""),
            "dailymotion",
            "Dailymotion",
        )
        if dm_preview:
            return dm_preview

    if host == "tiktok.com" or host.endswith(".tiktok.com"):
        tt_preview = _fetch_oembed_preview(
            "https://www.tiktok.com/oembed?url=" + urllib.parse.quote(url, safe=""),
            "tiktok",
            "TikTok",
        )
        if tt_preview:
            return tt_preview

    if host == "music.apple.com":
        am_preview = fetch_apple_music_preview(url)
        if am_preview:
            return am_preview

    if host == "podcasts.apple.com":
        ap_preview = _fetch_itunes_id_preview(url, "apple-podcasts", "Apple Podcasts")
        if ap_preview:
            return ap_preview

    if host == "apps.apple.com":
        app_preview = _fetch_itunes_id_preview(url, "app-store", "App Store")
        if app_preview:
            return app_preview

    if host in {"open.spotify.com", "spotify.com"} or host.endswith(".spotify.com"):
        sp_preview = _fetch_oembed_preview(
            "https://open.spotify.com/oembed?url=" + urllib.parse.quote(url, safe=""),
            "spotify",
            "Spotify",
        )
        if sp_preview:
            return sp_preview

    if host == "soundcloud.com" or host.endswith(".soundcloud.com"):
        sc_preview = _fetch_oembed_preview(
            "https://soundcloud.com/oembed?format=json&url=" + urllib.parse.quote(url, safe=""),
            "soundcloud",
            "SoundCloud",
        )
        if sc_preview:
            return sc_preview

    if host == "github.com":
        gh_preview = fetch_github_repo_preview(url)
        if gh_preview:
            return gh_preview

    if host == "pypi.org":
        pypi_preview = fetch_pypi_preview(url)
        if pypi_preview:
            return pypi_preview

    if host in {"npmjs.com", "www.npmjs.com"}:
        npm_preview = fetch_npm_preview(url)
        if npm_preview:
            return npm_preview

    if host == "news.ycombinator.com":
        hn_preview = fetch_hackernews_preview(url)
        if hn_preview:
            return hn_preview

    if host == "reddit.com" or host.endswith(".reddit.com"):
        rd_preview = fetch_reddit_preview(url)
        if rd_preview:
            return rd_preview

    if is_maps_url(url):
        maps_preview = fetch_maps_preview(url)
        if maps_preview:
            return maps_preview

    if host in {"x.com", "twitter.com"} and "/status/" in (urllib.parse.urlsplit(url).path or ""):
        tw_preview = _fetch_oembed_preview(
            "https://publish.twitter.com/oembed?omit_script=true&url=" + urllib.parse.quote(url, safe=""),
            "twitter",
            "X",
        )
        if tw_preview:
            return tw_preview

    raw, content_type, final_url = _http_fetch(
        url,
        headers={
            "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.5",
            "Accept-Language": "en-US,en;q=0.9",
        },
        max_bytes=2 * 1024 * 1024,
        allow_truncate=True,
        max_attempts=5,
    )
    if "html" not in content_type and content_type != "":
        return result
    text = raw.decode("utf-8", errors="replace")
    # Detect actual CAPTCHA / anti-bot challenge pages (avoid false positives on inline JS config mentioning "captcha").
    head_low = text[:6000].lower()
    if any(marker in head_low for marker in (
        "cf-browser-verification",
        "<title>just a moment...</title>",
        "attention required! | cloudflare",
        "verify you are human",
        "g-recaptcha-response",
    )):
        raise RuntimeError(f"{host or url} returned a CAPTCHA or anti-bot challenge (not bypassed)")
    return _parse_generic_html_preview(text, final_url)


WEBKIT_SNAP_SWIFT = r"""
import AppKit
import Foundation
import WebKit

guard CommandLine.arguments.count >= 3 else { exit(1) }
let rawURL = CommandLine.arguments[1]
let outPath = CommandLine.arguments[2]
guard let url = URL(string: rawURL), let scheme = url.scheme?.lowercased(), (scheme == "http" || scheme == "https") else {
    exit(2)
}

class Snapper: NSObject, WKNavigationDelegate {
    let window: NSWindow
    let webView: WKWebView
    let outPath: String
    var didFinish = false
    var failedError: Error?

    init(outPath: String) {
        self.outPath = outPath
        let rect = NSRect(x: 0, y: 0, width: 1280, height: 800)
        self.window = NSWindow(contentRect: rect, styleMask: [.borderless], backing: .buffered, defer: false)
        let config = WKWebViewConfiguration()
        config.websiteDataStore = .nonPersistent()
        self.webView = WKWebView(frame: rect, configuration: config)
        self.window.contentView = self.webView
        super.init()
        self.webView.navigationDelegate = self
    }

    func load(_ url: URL) {
        var req = URLRequest(url: url, timeoutInterval: 15)
        req.setValue("en-US,en;q=0.9", forHTTPHeaderField: "Accept-Language")
        webView.load(req)
    }

    func webView(_ webView: WKWebView, decidePolicyFor navigationAction: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        if let u = navigationAction.request.url, let s = u.scheme?.lowercased(), (s == "http" || s == "https" || s == "about") {
            decisionHandler(.allow)
        } else {
            decisionHandler(.cancel)
        }
    }

    func capture() {
        let cfg = WKSnapshotConfiguration()
        cfg.rect = webView.bounds
        cfg.snapshotWidth = NSNumber(value: 1280)
        webView.takeSnapshot(with: cfg) { image, err in
            if let err = err {
                self.failedError = err
                self.didFinish = true
                return
            }
            guard let image = image,
                  let tiff = image.tiffRepresentation,
                  let rep = NSBitmapImageRep(data: tiff),
                  let png = rep.representation(using: .png, properties: [:]) else {
                self.failedError = NSError(domain: "Snapper", code: 3, userInfo: [NSLocalizedDescriptionKey: "PNG encode failed"])
                self.didFinish = true
                return
            }
            do {
                try png.write(to: URL(fileURLWithPath: self.outPath), options: .atomic)
            } catch {
                self.failedError = error
            }
            self.didFinish = true
        }
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        DispatchQueue.main.asyncAfter(deadline: .now() + 1.2) { self.capture() }
    }
    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) {
        self.failedError = error
        self.didFinish = true
    }
    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        self.failedError = error
        self.didFinish = true
    }
}

let app = NSApplication.shared
app.setActivationPolicy(.prohibited)
let snapper = Snapper(outPath: outPath)
snapper.load(url)
let deadline = Date().addingTimeInterval(22)
while !snapper.didFinish && Date() < deadline {
    RunLoop.main.run(mode: .default, before: Date().addingTimeInterval(0.15))
}
if !snapper.didFinish || snapper.failedError != nil {
    if let err = snapper.failedError { fputs("\(err.localizedDescription)\n", stderr) }
    exit(4)
}
"""


def try_webkit_screenshot(url: str, item_id: str) -> Optional[Tuple[str, str]]:
    """Capture a 1280x800 snapshot using macOS native WKWebView (via /usr/bin/swift)."""
    swift_bin = shutil.which("swift") or ("/usr/bin/swift" if os.path.exists("/usr/bin/swift") else None)
    if sys.platform != "darwin" or not swift_bin:
        return None
    _assert_public_url(url)
    with tempfile.NamedTemporaryFile(mode="w", suffix=".swift", delete=False, encoding="utf-8") as sf:
        sf.write(WEBKIT_SNAP_SWIFT)
        script_path = Path(sf.name)
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as pf:
        png_path = Path(pf.name)
    try:
        subprocess.run(
            [swift_bin, str(script_path), url, str(png_path)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=35,
        )
        data = png_path.read_bytes()
        return save_thumbnail_bytes(item_id, data, "image/png")
    except Exception:
        return None
    finally:
        for p in (script_path, png_path):
            if p.exists():
                p.unlink()


def try_chrome_screenshot(url: str, item_id: str) -> Optional[Tuple[str, str]]:
    candidates = [
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
    ]
    chrome_bin = next((c for c in candidates if c and os.path.exists(c)), None)
    if not chrome_bin:
        return None
    _assert_public_url(url)
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        tmp_path = Path(tmp.name)
    try:
        cmd = [
            chrome_bin,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--hide-scrollbars",
            "--window-size=1280,800",
            "--virtual-time-budget=6000",
            f"--screenshot={tmp_path}",
            url,
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=25)
        data = tmp_path.read_bytes()
        return save_thumbnail_bytes(item_id, data, "image/png")
    except Exception:
        return None
    finally:
        if tmp_path.exists():
            tmp_path.unlink()


# ---------------------------------------------------------------------------
# Public metadata & poster lookup (keyless APIs)
# ---------------------------------------------------------------------------

def strip_html(text: str) -> str:
    cleaned = re.sub(r"<br\s*/?>", " ", text or "", flags=re.I)
    cleaned = re.sub(r"<[^>]+>", "", cleaned)
    return re.sub(r"\s+", " ", html.unescape(cleaned)).strip()


def _title_match_score(query: str, candidate: str, query_year: Optional[int], cand_year: Optional[int]) -> int:
    q = normalize_title_key(query)
    c = normalize_title_key(candidate)
    if not q or not c:
        return 0
    score = 0
    if q == c:
        score += 100
    elif c.startswith(q) or q.startswith(c):
        score += 65
    else:
        q_tokens = set(q.split())
        c_tokens = set(c.split())
        overlap = len(q_tokens & c_tokens)
        score += int(50 * overlap / max(len(q_tokens), 1))
    if query_year and cand_year:
        if query_year == cand_year:
            score += 40
        elif abs(query_year - cand_year) == 1:
            score += 15
        else:
            score -= 25
    return score


def _extract_year(raw: Any) -> Optional[int]:
    if raw is None:
        return None
    m = re.search(r"\b(18|19|20)\d{2}\b", str(raw))
    return int(m.group(0)) if m else None


def _anilist_fetch_seasons(start_id: int, base_node: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """Follow AniList PREQUEL/SEQUEL TV edges to build an ordered multi-season list."""
    query = """
    query ($id: Int) {
      Media(id: $id, type: ANIME) {
        id
        format
        episodes
        title { romaji english }
        relations {
          edges {
            relationType
            node {
              id
              type
              format
              episodes
              title { romaji english }
            }
          }
        }
      }
    }
    """
    valid_formats = {"TV", "TV_SHORT", "ONA"}

    def _fetch(mid: int) -> Optional[Dict[str, Any]]:
        try:
            payload = _http_json(
                "https://graphql.anilist.co",
                method="POST",
                body_obj={"query": query, "variables": {"id": int(mid)}},
            )
            return ((payload.get("data") or {}).get("Media")) or None
        except Exception:
            return None

    node = base_node if (base_node and base_node.get("relations")) else _fetch(start_id)
    if not node:
        return []

    # Walk backward to first season (max 5 hops)
    visited = {int(node["id"])}
    for _ in range(5):
        edges = ((node.get("relations") or {}).get("edges")) or []
        preq = next(
            (
                e.get("node")
                for e in edges
                if e.get("relationType") == "PREQUEL"
                and (e.get("node") or {}).get("type") == "ANIME"
                and (e.get("node") or {}).get("format") in valid_formats
                and int((e.get("node") or {}).get("id") or 0) not in visited
            ),
            None,
        )
        if not preq:
            break
        nxt_node = _fetch(int(preq["id"]))
        if not nxt_node:
            break
        visited.add(int(nxt_node["id"]))
        node = nxt_node

    # Walk forward collecting seasons (max 10 hops)
    seasons: List[Dict[str, Any]] = []
    seen_fwd = set()
    cur = node
    idx = 1
    while cur and idx <= 10:
        cid = int(cur.get("id") or 0)
        if cid in seen_fwd:
            break
        seen_fwd.add(cid)
        titles = cur.get("title") or {}
        s_title = str(titles.get("english") or titles.get("romaji") or f"Season {idx}").strip()
        eps = int(cur["episodes"]) if cur.get("episodes") else None
        seasons.append({"season": idx, "episodes": eps, "title": s_title[:120]})
        edges = ((cur.get("relations") or {}).get("edges")) or []
        seq = next(
            (
                e.get("node")
                for e in edges
                if e.get("relationType") == "SEQUEL"
                and (e.get("node") or {}).get("type") == "ANIME"
                and (e.get("node") or {}).get("format") in valid_formats
                and int((e.get("node") or {}).get("id") or 0) not in seen_fwd
            ),
            None,
        )
        if not seq:
            break
        cur = _fetch(int(seq["id"]))
        idx += 1
    return seasons


def lookup_tvmaze_seasons(show_id: int) -> List[Dict[str, Any]]:
    """Fetch multi-season episode counts from TVMaze."""
    seasons_out: List[Dict[str, Any]] = []
    try:
        raw_seasons = _http_json(f"https://api.tvmaze.com/shows/{int(show_id)}/seasons")
        if not isinstance(raw_seasons, list):
            return []
        ep_counts_by_season: Optional[Dict[int, int]] = None
        for s in raw_seasons:
            if not isinstance(s, dict):
                continue
            num = s.get("number")
            if not num or int(num) <= 0:
                continue
            s_num = int(num)
            ep_order = s.get("episodeOrder")
            eps = int(ep_order) if ep_order and int(ep_order) > 0 else None
            if eps is None:
                if ep_counts_by_season is None:
                    ep_counts_by_season = {}
                    try:
                        raw_eps = _http_json(f"https://api.tvmaze.com/shows/{int(show_id)}/episodes")
                        for ep in raw_eps or []:
                            if not isinstance(ep, dict):
                                continue
                            sn = ep.get("season")
                            if sn and int(sn) > 0 and ep.get("type", "regular") != "insignificant_special":
                                ep_counts_by_season[int(sn)] = ep_counts_by_season.get(int(sn), 0) + 1
                    except Exception:
                        ep_counts_by_season = {}
                eps = ep_counts_by_season.get(s_num)
            name = str(s.get("name") or "").strip()
            entry: Dict[str, Any] = {"season": s_num, "episodes": eps}
            if name:
                entry["title"] = name[:120]
            seasons_out.append(entry)
    except Exception:
        return []
    return sorted(seasons_out, key=lambda x: x["season"])


def _merge_lookup_metadata(primary: Optional[Dict[str, Any]], secondary: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Fill missing fields in primary lookup result from secondary without overwriting primary data."""
    if not primary:
        return dict(secondary) if secondary else None
    if not secondary:
        return primary
    merged = dict(primary)
    for field in ("external_id", "image_url", "year", "rating", "summary", "meta", "url", "duration_seconds", "seasons", "total_pages"):
        if merged.get(field) in (None, "", []) and secondary.get(field) not in (None, "", []):
            merged[field] = secondary[field]
    if not merged.get("tags") and secondary.get("tags"):
        merged["tags"] = list(secondary["tags"])
    return merged


def lookup_imdb_suggestion(title: str, year: Optional[int] = None, kind: str = "movie") -> Optional[Dict[str, Any]]:
    """Lookup movie/series poster, year, IMDb ID, and cast via the public IMDb suggestion JSON CDN."""
    norm = re.sub(r"[^a-z0-9 ]+", " ", (title or "").lower()).strip()
    if not norm:
        return None
    slug = re.sub(r"\s+", "_", norm)
    first = slug[0]
    url = f"https://v3.sg.media-imdb.com/suggestion/{urllib.parse.quote(first)}/{urllib.parse.quote(slug)}.json"
    try:
        payload = _http_json(url)
        candidates = payload.get("d") or []
        best = None
        best_score = -1
        want_qids = {"movie", "tvmovie"} if kind == "movie" else {"tvseries", "tvminiseries", "tvspecial"}
        for cand in candidates:
            if not isinstance(cand, dict):
                continue
            cand_id = str(cand.get("id") or "")
            if not cand_id.startswith("tt"):
                continue
            cand_title = str(cand.get("l") or "")
            cand_year = _extract_year(cand.get("y"))
            score = _title_match_score(title, cand_title, year, cand_year)
            qid = str(cand.get("qid") or "").lower()
            if qid in want_qids:
                score += 18
            elif qid and qid not in {"feature"}:
                score -= 10
            if (cand.get("i") or {}).get("imageUrl"):
                score += 5
            if score > best_score:
                best_score = score
                best = cand
        if best and best_score >= 45:
            img_url = str((best.get("i") or {}).get("imageUrl") or "")
            cast = str(best.get("s") or "").strip()
            imdb_id = str(best.get("id") or "")
            meta_parts: List[str] = []
            if best.get("q"):
                meta_parts.append(str(best["q"]))
            if cast:
                meta_parts.append(cast)
            return {
                "external_id": f"imdb:{imdb_id}" if imdb_id else "",
                "image_url": img_url,
                "source": "imdb",
                "year": _extract_year(best.get("y")),
                "rating": None,
                "summary": "",
                "tags": [],
                "meta": " · ".join(meta_parts)[:80],
                "url": f"https://www.imdb.com/title/{imdb_id}/" if imdb_id else "",
            }
    except Exception:
        return None
    return None


def lookup_wikidata_media(title: str, year: Optional[int] = None, kind: str = "movie") -> Optional[Dict[str, Any]]:
    """Lookup structured year, runtime, IMDb ID, and description from public Wikidata API."""
    hint = f"{title} {year or ''} {'TV series' if kind == 'series' else 'film'}".strip()
    try:
        search_url = (
            "https://www.wikidata.org/w/api.php?action=wbsearchentities&language=en&format=json&limit=5&search="
            + urllib.parse.quote(hint)
        )
        sdata = _http_json(search_url)
        hits = sdata.get("search") or []
        best_hit = None
        best_score = -1
        for h in hits:
            desc = str(h.get("description") or "").lower()
            label = str(h.get("label") or "")
            score = _title_match_score(title, label, year, _extract_year(desc))
            if kind == "movie" and any(tok in desc for tok in ("film", "movie")):
                score += 20
            elif kind == "series" and any(tok in desc for tok in ("television series", "tv series", "miniseries", "sitcom", "drama series")):
                score += 20
            if score > best_score:
                best_score = score
                best_hit = h
        if not best_hit or best_score < 45:
            return None
        qid = str(best_hit.get("id") or "")
        if not qid:
            return None
        ent_data = _http_json(
            f"https://www.wikidata.org/wiki/Special:EntityData/{urllib.parse.quote(qid)}.json"
        )
        entity = ((ent_data.get("entities") or {}).get(qid)) or {}
        claims = entity.get("claims") or {}
        out: Dict[str, Any] = {
            "external_id": f"wikidata:{qid}",
            "image_url": "",
            "source": "wikidata",
            "year": _extract_year(best_hit.get("description") or ""),
            "rating": None,
            "summary": strip_html(str(best_hit.get("description") or "")),
            "tags": [],
            "meta": strip_html(str(best_hit.get("description") or ""))[:80],
            "url": f"https://www.wikidata.org/wiki/{qid}",
        }
        # P345: IMDb ID
        p345 = claims.get("P345") or []
        if p345:
            imdb_val = (((p345[0].get("mainsnak") or {}).get("datavalue") or {}).get("value"))
            if isinstance(imdb_val, str) and imdb_val.startswith("tt"):
                out["external_id"] = f"imdb:{imdb_val}"
                out["url"] = f"https://www.imdb.com/title/{imdb_val}/"
        # P577: publication date
        p577 = claims.get("P577") or []
        if p577:
            tval = ((((p577[0].get("mainsnak") or {}).get("datavalue") or {}).get("value") or {}).get("time"))
            yr = _extract_year(tval)
            if yr:
                out["year"] = yr
        # P2047: duration (minutes typically)
        p2047 = claims.get("P2047") or []
        if p2047 and kind == "movie":
            dval = (((p2047[0].get("mainsnak") or {}).get("datavalue") or {}).get("value")) or {}
            amt = dval.get("amount")
            unit = str(dval.get("unit") or "")
            if amt is not None:
                try:
                    num = float(str(amt).lstrip("+"))
                    # Q7727 = minute, Q11574 = second, Q25235 = hour
                    if unit.endswith("Q11574") and 600 <= num <= 36000:
                        out["duration_seconds"] = int(round(num))
                    elif unit.endswith("Q25235") and 0.5 <= num <= 10:
                        out["duration_seconds"] = int(round(num * 3600))
                    elif 30 <= num <= 480:
                        out["duration_seconds"] = int(round(num * 60))
                except (TypeError, ValueError):
                    pass
        return out
    except Exception:
        return None


def lookup_kitsu_anime(title: str, year: Optional[int], anime_movie: bool) -> Optional[Dict[str, Any]]:
    """Lookup anime metadata via the free keyless Kitsu JSON:API."""
    url = "https://kitsu.io/api/edge/anime?page[limit]=6&filter[text]=" + urllib.parse.quote(title)
    try:
        payload = _http_json(url, headers={"Accept": "application/vnd.api+json"})
        candidates = payload.get("data") or []
        best = None
        best_score = -1
        for cand in candidates:
            attrs = cand.get("attributes") or {}
            titles = attrs.get("titles") or {}
            cand_titles = [
                attrs.get("canonicalTitle") or "",
                titles.get("en") or "",
                titles.get("en_jp") or "",
                titles.get("ja_jp") or "",
            ]
            cand_year = _extract_year(attrs.get("startDate"))
            score = max((_title_match_score(title, ct, year, cand_year) for ct in cand_titles if ct), default=-1)
            subtype = str(attrs.get("subtype") or "").lower()
            if anime_movie and subtype == "movie":
                score += 15
            if not anime_movie and subtype == "tv":
                score += 10
            if score > best_score:
                best_score = score
                best = cand
        if best and best_score >= 40:
            attrs = best.get("attributes") or {}
            poster = attrs.get("posterImage") or {}
            img_url = poster.get("large") or poster.get("original") or poster.get("medium") or ""
            episodes = attrs.get("episodeCount")
            ep_len = attrs.get("episodeLength")
            meta_parts: List[str] = []
            if attrs.get("subtype"):
                st = str(attrs["subtype"])
                meta_parts.append(st.upper() if st.lower() in {"tv", "ova", "ona"} else st.title())
            if episodes and int(episodes) > 1:
                meta_parts.append(f"{episodes} eps")
            st_map = {"finished": "Finished", "current": "Airing", "upcoming": "Upcoming", "tba": "TBA"}
            if attrs.get("status") in st_map:
                meta_parts.append(st_map[attrs["status"]])
            rating = None
            if attrs.get("averageRating"):
                try:
                    rating = round(float(attrs["averageRating"]) / 10.0, 1)
                except (TypeError, ValueError):
                    rating = None
            slug = attrs.get("slug") or best.get("id")
            res: Dict[str, Any] = {
                "external_id": f"kitsu:{best['id']}" if best.get("id") else "",
                "image_url": str(img_url),
                "source": "kitsu",
                "year": _extract_year(attrs.get("startDate")),
                "rating": rating,
                "summary": strip_html(attrs.get("synopsis") or attrs.get("description") or ""),
                "tags": [],
                "meta": " · ".join(meta_parts[:3]),
                "url": f"https://kitsu.io/anime/{slug}" if slug else "",
            }
            if anime_movie and ep_len:
                try:
                    res["duration_seconds"] = int(ep_len) * 60
                except (TypeError, ValueError):
                    pass
            elif not anime_movie and episodes:
                try:
                    res["seasons"] = [{"season": 1, "episodes": int(episodes), "title": attrs.get("canonicalTitle") or "Season 1"}]
                except (TypeError, ValueError):
                    pass
            return res
    except Exception:
        return None
    return None


def lookup_itunes_tv_show(title: str, year: Optional[int] = None) -> Optional[Dict[str, Any]]:
    """Lookup TV series artwork, genre tags, season/episode counts via iTunes Search API."""
    url = (
        "https://itunes.apple.com/search?country=US&media=tvShow&entity=tvSeason&limit=6&term="
        + urllib.parse.quote(title)
    )
    try:
        payload = _http_json(url)
        candidates = payload.get("results") or []
        best = None
        best_score = -1
        for cand in candidates:
            name = str(cand.get("artistName") or cand.get("collectionName") or "")
            cand_year = _extract_year(cand.get("releaseDate"))
            score = _title_match_score(title, name, year, cand_year)
            if cand.get("artworkUrl100"):
                score += 5
            if score > best_score:
                best_score = score
                best = cand
        if best and best_score >= 45:
            art = str(best.get("artworkUrl100") or "")
            if art:
                art = re.sub(r"\d+x\d+bb(\.\w+)$", r"600x900bb\1", art)
            genre = str(best.get("primaryGenreName") or "")
            meta_parts: List[str] = []
            if genre:
                meta_parts.append(genre)
            if best.get("trackCount"):
                meta_parts.append(f"{best['trackCount']} eps")
            return {
                "external_id": f"itunes:{best['collectionId']}" if best.get("collectionId") else "",
                "image_url": art,
                "source": "itunes",
                "year": _extract_year(best.get("releaseDate")),
                "rating": None,
                "summary": strip_html(best.get("longDescription") or best.get("shortDescription") or ""),
                "tags": _split_genre_tags(genre),
                "meta": " · ".join(meta_parts),
                "url": str(best.get("collectionViewUrl") or best.get("artistViewUrl") or ""),
            }
    except Exception:
        return None
    return None


def lookup_google_books(title: str, year: Optional[int] = None, author: str = "") -> Optional[Dict[str, Any]]:
    """Lookup book cover, pages, rating, categories, and description via public Google Books API."""
    first_author = re.split(r"[&,;/]", author or "")[0].strip()
    q = f"{title} {first_author}".strip() if first_author else title
    url = "https://www.googleapis.com/books/v1/volumes?maxResults=6&q=" + urllib.parse.quote(q)
    try:
        payload = _http_json(url)
        items = payload.get("items") or []
        best = None
        best_score = -1
        author_key = normalize_title_key(author)
        for item in items:
            vi = item.get("volumeInfo") or {}
            cand_year = _extract_year(vi.get("publishedDate"))
            score = _title_match_score(title, vi.get("title") or "", year, cand_year)
            if (vi.get("imageLinks") or {}).get("thumbnail"):
                score += 15
            authors_str = " ".join(vi.get("authors") or [])
            if author_key and any(tok in normalize_title_key(authors_str) for tok in author_key.split() if len(tok) > 2):
                score += 20
            if vi.get("averageRating"):
                score += 5
            if score > best_score:
                best_score = score
                best = item
        if best and best_score >= 45:
            vi = best.get("volumeInfo") or {}
            img_links = vi.get("imageLinks") or {}
            img_url = str(img_links.get("thumbnail") or img_links.get("smallThumbnail") or "")
            if img_url.startswith("http://"):
                img_url = "https://" + img_url[len("http://"):]
            img_url = img_url.replace("&edge=curl", "")
            authors = [str(a) for a in (vi.get("authors") or [])[:2]]
            meta_parts: List[str] = []
            if authors:
                meta_parts.append(" & ".join(authors))
            if vi.get("pageCount"):
                meta_parts.append(f"{vi['pageCount']}p")
            avg_rating = vi.get("averageRating")
            rating = round(float(avg_rating) * 2.0, 1) if avg_rating and float(avg_rating) > 0 else None
            tags: List[str] = []
            for cat in (vi.get("categories") or [])[:4]:
                for tc in _split_genre_tags(str(cat)):
                    if tc not in tags and len(tags) < 5:
                        tags.append(tc)
            res: Dict[str, Any] = {
                "external_id": f"gbooks:{best['id']}" if best.get("id") else "",
                "image_url": img_url,
                "source": "google-books",
                "year": _extract_year(vi.get("publishedDate")),
                "rating": rating,
                "summary": strip_html(vi.get("description") or ""),
                "tags": tags,
                "meta": " · ".join(meta_parts),
                "url": str(vi.get("infoLink") or ""),
            }
            if vi.get("pageCount"):
                try:
                    tp = int(vi["pageCount"])
                    if tp > 0:
                        res["total_pages"] = tp
                except (TypeError, ValueError):
                    pass
            return res
    except Exception:
        return None
    return None


def lookup_itunes_books(title: str, year: Optional[int] = None, author: str = "") -> Optional[Dict[str, Any]]:
    """Lookup ebook cover, rating, genres, and summary via the public iTunes Search API."""
    first_author = re.split(r"[&,;/]", author or "")[0].strip()
    q = f"{title} {first_author}".strip() if first_author else title
    url = "https://itunes.apple.com/search?country=US&media=ebook&limit=6&term=" + urllib.parse.quote(q)
    try:
        payload = _http_json(url)
        candidates = payload.get("results") or []
        best = None
        best_score = -1
        author_key = normalize_title_key(author)
        for cand in candidates:
            cand_year = _extract_year(cand.get("releaseDate"))
            score = _title_match_score(title, cand.get("trackName") or "", year, cand_year)
            if cand.get("artworkUrl100"):
                score += 10
            if author_key and any(tok in normalize_title_key(cand.get("artistName") or "") for tok in author_key.split() if len(tok) > 2):
                score += 20
            if score > best_score:
                best_score = score
                best = cand
        if best and best_score >= 45:
            art = str(best.get("artworkUrl100") or "")
            if art:
                art = re.sub(r"\d+x\d+bb(\.\w+)$", r"600x900bb\1", art)
            artist = str(best.get("artistName") or "").strip()
            tags: List[str] = []
            for g in (best.get("genres") or [])[:4]:
                tc = normalize_tag_value(str(g))
                if tc and tc not in tags and len(tags) < 5:
                    tags.append(tc)
            avg_rating = best.get("averageUserRating")
            rating = round(float(avg_rating) * 2.0, 1) if avg_rating and float(avg_rating) > 0 else None
            return {
                "external_id": f"itunes-book:{best['trackId']}" if best.get("trackId") else "",
                "image_url": art,
                "source": "itunes-books",
                "year": _extract_year(best.get("releaseDate")),
                "rating": rating,
                "summary": strip_html(best.get("description") or ""),
                "tags": tags,
                "meta": artist[:80],
                "url": str(best.get("trackViewUrl") or ""),
            }
    except Exception:
        return None
    return None


def lookup_itunes_audio(title: str, year: Optional[int] = None, podcast: bool = False) -> Optional[Dict[str, Any]]:
    """Lookup music album/track or podcast artwork & metadata via iTunes Search API."""
    media = "podcast" if podcast else "music"
    entity = "podcast" if podcast else "album"
    url = f"https://itunes.apple.com/search?country=US&media={media}&entity={entity}&limit=6&term=" + urllib.parse.quote(title)
    try:
        payload = _http_json(url)
        candidates = payload.get("results") or []
        best = None
        best_score = -1
        for cand in candidates:
            name = str(cand.get("collectionName") or cand.get("trackName") or "")
            cand_year = _extract_year(cand.get("releaseDate"))
            score = _title_match_score(title, name, year, cand_year)
            if cand.get("artworkUrl100"):
                score += 5
            if score > best_score:
                best_score = score
                best = cand
        if best and best_score >= 45:
            artwork = str(best.get("artworkUrl600") or best.get("artworkUrl100") or "")
            img_url = _apple_music_artwork_url(artwork, 1000) if artwork else ""
            artist = str(best.get("artistName") or "").strip()
            genre = str(best.get("primaryGenreName") or "").strip()
            label = "Apple Podcasts" if podcast else "Apple Music"
            meta = f"{label} · {artist}"[:80] if artist else label
            return {
                "external_id": f"itunes:{best.get('collectionId') or best.get('trackId') or ''}".rstrip(":"),
                "image_url": img_url,
                "source": "apple-podcasts" if podcast else "itunes-audio",
                "year": _extract_year(best.get("releaseDate")),
                "rating": None,
                "summary": " · ".join(x for x in (
                    "Podcast" if podcast else "Album",
                    str(_extract_year(best.get("releaseDate")) or ""),
                    f"{best['trackCount']} {'eps' if podcast else 'tracks'}" if best.get("trackCount") else "",
                    genre,
                ) if x),
                "tags": _split_genre_tags(genre),
                "meta": meta,
                "url": str(best.get("collectionViewUrl") or best.get("trackViewUrl") or ""),
            }
    except Exception:
        return None
    return None


def lookup_deezer_audio(title: str, year: Optional[int] = None, podcast: bool = False) -> Optional[Dict[str, Any]]:
    """Lookup music album or podcast cover & metadata via keyless Deezer public API."""
    kind = "podcast" if podcast else "album"
    url = f"https://api.deezer.com/search/{kind}?limit=6&q=" + urllib.parse.quote(title)
    try:
        payload = _http_json(url)
        candidates = payload.get("data") or []
        best = None
        best_score = -1
        for cand in candidates:
            name = str(cand.get("title") or "")
            score = _title_match_score(title, name, year, None)
            if cand.get("cover_xl") or cand.get("cover_big") or cand.get("picture_xl"):
                score += 5
            if score > best_score:
                best_score = score
                best = cand
        if best and best_score >= 45:
            img_url = str(
                best.get("cover_xl")
                or best.get("picture_xl")
                or best.get("cover_big")
                or best.get("picture_big")
                or ""
            )
            artist = str((best.get("artist") or {}).get("name") or "").strip()
            meta = f"Deezer · {artist}"[:80] if artist else "Deezer"
            summary = strip_html(str(best.get("description") or ""))
            if not summary and best.get("nb_tracks"):
                summary = f"Album · {best['nb_tracks']} tracks"
            return {
                "external_id": f"deezer:{best['id']}" if best.get("id") else "",
                "image_url": img_url,
                "source": "deezer",
                "year": _extract_year(best.get("release_date")),
                "rating": None,
                "summary": summary,
                "tags": [],
                "meta": meta,
                "url": str(best.get("link") or ""),
            }
    except Exception:
        return None
    return None


def lookup_musicbrainz_audio(title: str, year: Optional[int] = None) -> Optional[Dict[str, Any]]:
    """Lookup music release-group metadata via MusicBrainz + Cover Art Archive."""
    url = (
        "https://musicbrainz.org/ws/2/release-group/?fmt=json&limit=5&query="
        + urllib.parse.quote(title)
    )
    try:
        payload = _http_json(url)
        candidates = payload.get("release-groups") or []
        best = None
        best_score = -1
        for cand in candidates:
            cand_year = _extract_year(cand.get("first-release-date"))
            score = _title_match_score(title, cand.get("title") or "", year, cand_year)
            if score > best_score:
                best_score = score
                best = cand
        if best and best_score >= 50 and best.get("id"):
            rgid = str(best["id"])
            artists = [str((ac.get("artist") or {}).get("name") or ac.get("name") or "") for ac in (best.get("artist-credit") or [])]
            artists = [a for a in artists if a][:2]
            tags = [
                normalize_tag_value(str(t.get("name") or ""))
                for t in (best.get("tags") or [])[:5]
                if t.get("name")
            ]
            meta_parts = ["MusicBrainz"]
            if artists:
                meta_parts.append(" & ".join(artists))
            return {
                "external_id": f"musicbrainz:{rgid}",
                "image_url": f"https://coverartarchive.org/release-group/{rgid}/front-500",
                "source": "musicbrainz",
                "year": _extract_year(best.get("first-release-date")),
                "rating": None,
                "summary": str(best.get("primary-type") or "Release"),
                "tags": [t for t in tags if t],
                "meta": " · ".join(meta_parts)[:80],
                "url": f"https://musicbrainz.org/release-group/{rgid}",
            }
    except Exception:
        return None
    return None


def lookup_audio(title: str, year: Optional[int] = None, podcast: bool = False) -> Optional[Dict[str, Any]]:
    """Lookup audio/podcast metadata via iTunes Search -> Deezer -> MusicBrainz -> Wikipedia."""
    res = lookup_itunes_audio(title, year, podcast=podcast)
    if not res or not res.get("image_url"):
        res = _merge_lookup_metadata(res, lookup_deezer_audio(title, year, podcast=podcast))
    if not podcast and (not res or not res.get("image_url") or not res.get("tags")):
        res = _merge_lookup_metadata(res, lookup_musicbrainz_audio(title, year))
    if not res or not res.get("image_url"):
        res = _merge_lookup_metadata(res, lookup_wikipedia_fallback(title, year, "podcast" if podcast else "album"))
    return res


def lookup_anime(title: str, year: Optional[int], anime_movie: bool, mal_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
    # 1. Jikan (MyAnimeList)
    try:
        if mal_id:
            payload = _http_json(f"https://api.jikan.moe/v4/anime/{urllib.parse.quote(str(mal_id))}")
            candidates = [payload.get("data")] if payload.get("data") else []
        else:
            url = (
                "https://api.jikan.moe/v4/anime?limit=6&q="
                + urllib.parse.quote(title)
                + ("&type=movie" if anime_movie else "")
            )
            payload = _http_json(url)
            candidates = payload.get("data") or []
        best = None
        best_score = -1
        for cand in candidates:
            if not isinstance(cand, dict):
                continue
            cand_titles = [
                cand.get("title") or "",
                cand.get("title_english") or "",
                cand.get("title_japanese") or "",
            ]
            cand_year = cand.get("year") or _extract_year((cand.get("aired") or {}).get("from"))
            score = max(_title_match_score(title, ct, year, cand_year) for ct in cand_titles if ct)
            if anime_movie and (cand.get("type") or "").lower() == "movie":
                score += 15
            if not anime_movie and (cand.get("type") or "").lower() == "tv":
                score += 10
            if mal_id:
                score = 999
            if score > best_score:
                best_score = score
                best = cand
        if best and best_score >= 40:
            images = best.get("images") or {}
            jpg = images.get("jpg") or {}
            webp = images.get("webp") or {}
            image_url = jpg.get("large_image_url") or webp.get("large_image_url") or jpg.get("image_url")
            genres = [g.get("name", "").lower() for g in (best.get("genres") or []) if g.get("name")]
            episodes = best.get("episodes")
            duration = best.get("duration") or ""
            meta_parts = []
            if best.get("type"):
                meta_parts.append(str(best["type"]))
            if best.get("episodes") and best["episodes"] > 1:
                meta_parts.append(f"{best['episodes']} eps")
            if best.get("status"):
                st_map = {
                    "Finished Airing": "Finished",
                    "Currently Airing": "Airing",
                    "Not yet aired": "Upcoming",
                }
                meta_parts.append(st_map.get(str(best["status"]), str(best["status"])))
            studios = [s.get("name") for s in (best.get("studios") or []) if s.get("name")]
            if studios and len(meta_parts) < 3:
                meta_parts.append(studios[0])
            cand_year = best.get("year") or _extract_year((best.get("aired") or {}).get("from"))
            dur_secs = None
            if anime_movie and duration:
                try:
                    dur_secs = parse_duration_to_seconds(duration)
                except CatalogError:
                    dur_secs = None
            seasons_list: List[Dict[str, Any]] = []
            if not anime_movie and episodes:
                seasons_list = [{"season": 1, "episodes": int(episodes), "title": best.get("title_english") or best.get("title") or "Season 1"}]
            res_dict: Dict[str, Any] = {
                "external_id": f"mal:{best['mal_id']}" if best.get("mal_id") else "",
                "image_url": image_url or "",
                "source": "jikan",
                "year": cand_year,
                "rating": round(float(best["score"]), 1) if best.get("score") else None,
                "summary": strip_html(best.get("synopsis") or ""),
                "tags": genres[:5],
                "meta": " · ".join(meta_parts[:3]),
                "url": best.get("url") or "",
            }
            if dur_secs:
                res_dict["duration_seconds"] = dur_secs
            if seasons_list:
                res_dict["seasons"] = seasons_list
            return res_dict
    except Exception:
        pass

    # 2. AniList GraphQL fallback
    try:
        query = """
        query ($search: String) {
          Page(page: 1, perPage: 5) {
            media(search: $search, type: ANIME) {
              id
              title { romaji english }
              seasonYear
              format
              episodes
              duration
              status
              nextAiringEpisode { episode }
              averageScore
              genres
              description(asHtml: false)
              siteUrl
              coverImage { extraLarge large }
              relations {
                edges {
                  relationType
                  node {
                    id
                    type
                    format
                    episodes
                    title { romaji english }
                  }
                }
              }
            }
          }
        }
        """
        payload = _http_json(
            "https://graphql.anilist.co",
            method="POST",
            body_obj={"query": query, "variables": {"search": title}},
        )
        candidates = ((payload.get("data") or {}).get("Page") or {}).get("media") or []
        best = None
        best_score = -1
        for cand in candidates:
            titles = cand.get("title") or {}
            cand_year = cand.get("seasonYear")
            score = max(
                _title_match_score(title, ct, year, cand_year)
                for ct in (titles.get("english") or "", titles.get("romaji") or "")
                if ct
            )
            if anime_movie and cand.get("format") == "MOVIE":
                score += 15
            if score > best_score:
                best_score = score
                best = cand
        if best and best_score >= 40:
            cover = best.get("coverImage") or {}
            meta_parts = []
            if best.get("format"):
                fmt = str(best["format"])
                meta_parts.append(fmt if fmt in {"TV", "OVA", "ONA", "TV_SHORT"} else fmt.replace("_", " ").title())
            if best.get("episodes") and best["episodes"] > 1:
                meta_parts.append(f"{best['episodes']} eps")
            st_map = {
                "RELEASING": "Airing",
                "FINISHED": "Finished",
                "NOT_YET_RELEASED": "Upcoming",
                "CANCELLED": "Cancelled",
                "HIATUS": "Hiatus",
            }
            if best.get("status") in st_map:
                meta_parts.append(st_map[best["status"]])
            nxt = (best.get("nextAiringEpisode") or {}).get("episode")
            if nxt:
                meta_parts.append(f"Next ep {nxt}")
            res_al: Dict[str, Any] = {
                "external_id": f"anilist:{best['id']}" if best.get("id") else "",
                "image_url": cover.get("extraLarge") or cover.get("large") or "",
                "source": "anilist",
                "year": best.get("seasonYear"),
                "rating": round(float(best["averageScore"]) / 10.0, 1) if best.get("averageScore") else None,
                "summary": strip_html(best.get("description") or ""),
                "tags": [g.lower() for g in (best.get("genres") or [])[:5]],
                "meta": " · ".join(meta_parts),
                "url": best.get("siteUrl") or "",
            }
            if anime_movie and best.get("duration"):
                res_al["duration_seconds"] = int(best["duration"]) * 60
            elif not anime_movie and best.get("id"):
                al_seasons = _anilist_fetch_seasons(int(best["id"]), base_node=best)
                if al_seasons:
                    res_al["seasons"] = al_seasons
                elif best.get("episodes"):
                    res_al["seasons"] = [{"season": 1, "episodes": int(best["episodes"])}]
            return res_al
    except Exception:
        pass

    # 3. Kitsu JSON:API fallback (keyless, free)
    kitsu = lookup_kitsu_anime(title, year, anime_movie)
    if kitsu:
        return kitsu

    # 4. Wikipedia fallback
    return lookup_wikipedia_fallback(title, year, "anime film" if anime_movie else "anime")


def lookup_series(title: str, year: Optional[int]) -> Optional[Dict[str, Any]]:
    res: Optional[Dict[str, Any]] = None
    try:
        url = "https://api.tvmaze.com/search/shows?q=" + urllib.parse.quote(title)
        results = _http_json(url)
        best = None
        best_score = -1
        for entry in results or []:
            show = entry.get("show") or {}
            cand_year = _extract_year(show.get("premiered"))
            score = _title_match_score(title, show.get("name") or "", year, cand_year)
            if show.get("image"):
                score += 5
            if score > best_score:
                best_score = score
                best = show
        if best and best_score >= 40:
            img = best.get("image") or {}
            rating = (best.get("rating") or {}).get("average")
            network = (best.get("network") or best.get("webChannel") or {}).get("name") or ""
            runtime = best.get("averageRuntime") or best.get("runtime")
            meta_parts = []
            if network:
                meta_parts.append(network)
            if runtime:
                meta_parts.append(f"{runtime}m/ep")
            if best.get("status"):
                meta_parts.append(best["status"])
            res_tv: Dict[str, Any] = {
                "external_id": f"tvmaze:{best['id']}" if best.get("id") else "",
                "image_url": img.get("original") or img.get("medium") or "",
                "source": "tvmaze",
                "year": _extract_year(best.get("premiered")),
                "rating": round(float(rating), 1) if rating else None,
                "summary": strip_html(best.get("summary") or ""),
                "tags": [g.lower() for g in (best.get("genres") or [])[:5]],
                "meta": " · ".join(meta_parts[:3]),
                "url": best.get("officialSite") or best.get("url") or "",
            }
            if best.get("id"):
                tv_seasons = lookup_tvmaze_seasons(int(best["id"]))
                if tv_seasons:
                    res_tv["seasons"] = tv_seasons
            res = res_tv
    except Exception:
        pass
    if res and res.get("image_url") and res.get("summary") and res.get("tags"):
        return res
    res = _merge_lookup_metadata(res, lookup_itunes_tv_show(title, year))
    if not res or not res.get("image_url"):
        res = _merge_lookup_metadata(res, lookup_imdb_suggestion(title, year, kind="series"))
    if not res or not res.get("summary") or not res.get("year"):
        res = _merge_lookup_metadata(res, lookup_wikidata_media(title, year, kind="series"))
    if not res or not res.get("image_url") or not res.get("summary"):
        res = _merge_lookup_metadata(res, lookup_wikipedia_fallback(title, year, "TV series"))
    return res


def normalize_tag_value(raw: str) -> str:
    return re.sub(r"[^a-z0-9_+#.-]", "", str(raw or "").lower().strip().replace(" ", "-")).strip("-")


def _split_genre_tags(raw_genre: str) -> List[str]:
    if not raw_genre:
        return []
    parts = re.split(r"\s*(?:&|/| and |,)\s*", str(raw_genre), flags=re.I)
    out: List[str] = []
    for p in parts:
        tc = normalize_tag_value(p)
        if tc and tc not in out:
            out.append(tc)
    return out


_TAG_KEYWORDS: List[Tuple[str, str]] = [
    (r"\b(sci-?fi|science fiction)\b", "sci-fi"),
    (r"\b(neo-?noir)\b", "neo-noir"),
    (r"\bpsychological\b", "psychological"),
    (r"\bthrillers?\b", "thriller"),
    (r"\bmyster(?:y|ies)\b", "mystery"),
    (r"\b(biographical|biopic|biography|true story)\b", "biography"),
    (r"\bhistorical\b", "history"),
    (r"\bdocumentar(?:y|ies)\b", "documentary"),
    (r"\bsuperhero(?:es)?\b|\bmarvel\b|\bdc comics?\b|\bspider-?man\b|\bavengers\b", "superhero"),
    (r"\baction\b", "action"),
    (r"\badventure\b", "adventure"),
    (r"\bcomed(?:y|ies)|hilarious|satirical|satire\b", "comedy"),
    (r"\bromantic\b|\brom-?com\b|\blove story\b", "romance"),
    (r"\bdrama(?:tic)?\b", "drama"),
    (r"\bhorror\b|\bslasher\b|\bsupernatural\b", "horror"),
    (r"\bfantasy\b|\bmagic(?:al)?\b", "fantasy"),
    (r"\bcrime\b|\bdetective\b|\bheist\b|\bmurder\b", "crime"),
    (r"\banimated\b|\banimation\b", "animation"),
    (r"\bmusical\b", "musical"),
    (r"\bfamily\b|\bdyslexia\b|\bschool\b|\bteacher\b", "family"),
    (r"\bsports?\b", "sports"),
    (r"\bwar\b|\bmilitary\b", "war"),
    (r"\bspace\b|\bnasa\b|\bastronaut\b|\bmoon\b", "space"),
    (r"\b(artificial intelligence|\bai\b|machine learning|llm)\b", "ai"),
    (r"\bprivacy\b|\bencryption\b|\bsecurity\b", "privacy"),
    (r"\bproductivity\b|\btracker\b|\bhabit\b", "productivity"),
    (r"\bmental health\b|\bwellness\b|\bmindfulness\b", "wellness"),
    (r"\bfinance\b|\bbudget\b|\bmoney\b|\bwallet\b", "finance"),
    (r"\btravel\b|\bpacking\b|\btrip\b", "travel"),
    (r"\bdesign(?:er|s)?\b|\bui/ux\b|\barchitecture\b", "design"),
    (r"\bpsychology\b|\bcognitive\b|\bbehavioral\b", "psychology"),
    (r"\bscience\b|\bphysics\b|\bmathematician\b", "science"),
    (r"\bbusiness\b|\bstartup\b|\bmanagement\b", "business"),
    (r"\bself-?help\b|\bcommunication\b|\binfluence\b", "self-help"),
    (r"\bphilosophy\b", "philosophy"),
    (r"\btechnology\b|\bsoftware\b|\bdeveloper\b|\bprogramming\b", "technology"),
    (r"\bvideo\b|\bcompress(?:or|ion)\b", "video"),
    (r"\b(?:podcast|audiobook)\b", "audio"),
]


def extract_tags_from_summary(
    summary: str,
    meta: str = "",
    title: str = "",
    item_type: str = "",
    limit: int = 4,
) -> List[str]:
    """Deterministically generate clean genre/topic tags from description, meta, and title."""
    hay = " ".join(x for x in (meta, summary, title) if x).strip()
    if not hay:
        return []
    found: List[str] = []
    for pattern, tag in _TAG_KEYWORDS:
        if re.search(pattern, hay, flags=re.I):
            if tag not in found:
                found.append(tag)
            if len(found) >= limit:
                break
    return found


def lookup_itunes_movie(title: str, year: Optional[int] = None) -> Optional[Dict[str, Any]]:
    """Lookup movie metadata (poster, genre tags, runtime, summary) via iTunes Search API."""
    try:
        url = (
            "https://itunes.apple.com/search?country=US&media=movie&entity=movie&limit=6&term="
            + urllib.parse.quote(title)
        )
        payload = _http_json(url)
        candidates = payload.get("results") or []
        best = None
        best_score = -1
        for cand in candidates:
            cand_year = _extract_year(cand.get("releaseDate"))
            score = _title_match_score(title, cand.get("trackName") or "", year, cand_year)
            if cand.get("artworkUrl100"):
                score += 5
            if score > best_score:
                best_score = score
                best = cand
        if best and best_score >= 45:
            art = best.get("artworkUrl100") or ""
            if art:
                art = re.sub(r"\d+x\d+bb(\.\w+)$", r"600x900bb\1", art)
            millis = best.get("trackTimeMillis")
            meta_parts = []
            if millis:
                mins = round(int(millis) / 60000)
                if mins > 0:
                    meta_parts.append(f"{mins // 60}h {mins % 60}m" if mins >= 60 else f"{mins}m")
            genre = best.get("primaryGenreName") or ""
            if genre:
                meta_parts.append(genre)
            dur_secs = round(int(millis) / 1000) if millis and int(millis) > 0 else None
            res_it: Dict[str, Any] = {
                "external_id": f"itunes:{best['trackId']}" if best.get("trackId") else "",
                "image_url": art,
                "source": "itunes",
                "year": _extract_year(best.get("releaseDate")),
                "rating": None,
                "summary": strip_html(best.get("longDescription") or best.get("shortDescription") or ""),
                "tags": _split_genre_tags(genre),
                "meta": " · ".join(meta_parts),
                "url": best.get("trackViewUrl") or "",
            }
            if dur_secs:
                res_it["duration_seconds"] = dur_secs
            return res_it
    except Exception:
        pass
    return None


def enrich_tags_for_item(
    title: str,
    item_type: str,
    summary: str = "",
    meta: str = "",
    year: Optional[int] = None,
    existing_tags: Optional[List[str]] = None,
    lookup_online: bool = True,
    limit: int = 6,
) -> List[str]:
    """Ensure an item has tags: keep existing -> search other sources -> generate from description."""
    merged: List[str] = []
    seen = set()
    for raw in existing_tags or []:
        tc = normalize_tag_value(raw)
        if tc and tc not in seen:
            merged.append(tc)
            seen.add(tc)
    if len(merged) >= limit:
        return merged[:limit]

    if lookup_online:
        alt: Optional[Dict[str, Any]] = None
        if item_type == "movie":
            alt = lookup_itunes_movie(title, year)
        elif item_type == "series":
            alt = lookup_series(title, year)
        elif item_type in {"anime", "anime-movie"}:
            alt = lookup_anime(title, year, anime_movie=(item_type == "anime-movie"))
        elif item_type == "book":
            alt = lookup_book(title, year)
        elif item_type in {"audio", "podcast"}:
            alt = lookup_audio(title, year, podcast=(item_type == "podcast"))
        if alt:
            for raw in alt.get("tags") or []:
                tc = normalize_tag_value(raw)
                if tc and tc not in seen and len(merged) < limit:
                    merged.append(tc)
                    seen.add(tc)
            if not summary and alt.get("summary"):
                summary = str(alt["summary"])
            if not meta and alt.get("meta"):
                meta = str(alt["meta"])

    if len(merged) < limit:
        for raw in extract_tags_from_summary(summary, meta=meta, title=title, item_type=item_type, limit=limit):
            tc = normalize_tag_value(raw)
            if tc and tc not in seen and len(merged) < limit:
                merged.append(tc)
                seen.add(tc)

    return merged[:limit]


def lookup_wikipedia_movie_runtime_seconds(title: str, year: Optional[int] = None) -> Optional[int]:
    """Best-effort runtime lookup from Wikipedia film infobox wikitext."""
    try:
        query = f"{title} {year or ''} film".strip()
        search_url = (
            "https://en.wikipedia.org/w/api.php?action=query&list=search&format=json&srlimit=2&srsearch="
            + urllib.parse.quote(query)
        )
        data = _http_json(search_url)
        hits = ((data.get("query") or {}).get("search")) or []
        if not hits:
            return None
        page_title = hits[0].get("title") or ""
        if not page_title:
            return None
        rev_url = (
            "https://en.wikipedia.org/w/api.php?action=query&prop=revisions&rvprop=content&rvslots=main&rvsection=0&format=json&titles="
            + urllib.parse.quote(page_title)
        )
        rev = _http_json(rev_url)
        pages = ((rev.get("query") or {}).get("pages")) or {}
        for p in pages.values():
            revs = p.get("revisions") or []
            if not revs:
                continue
            wikitext = ((revs[0].get("slots") or {}).get("main") or {}).get("*") or ""
            m = re.search(r"\|\s*runtime\s*=\s*([^\n|]+)", wikitext, re.I)
            if m:
                raw_rt = m.group(1)
                m_min = re.search(r"(\d{2,3})\s*(?:min|minutes?)", raw_rt, re.I)
                if m_min:
                    return int(m_min.group(1)) * 60
                m_num = re.search(r"(\d{2,3})", raw_rt)
                if m_num and 30 <= int(m_num.group(1)) <= 480:
                    return int(m_num.group(1)) * 60
    except Exception:
        return None
    return None


def lookup_movie(title: str, year: Optional[int] = None) -> Optional[Dict[str, Any]]:
    """Lookup movie metadata via Wikipedia REST, iTunes Search, IMDb Suggestion, and Wikidata."""
    # 1. Wikipedia REST summary (respects Wikimedia User-Agent policy; returns official posters & synopsis)
    wiki = lookup_wikipedia_fallback(title, year, "film")
    itunes = lookup_itunes_movie(title, year)
    if wiki and wiki.get("image_url"):
        result = _merge_lookup_metadata(wiki, itunes)
        if result and not result.get("duration_seconds"):
            wd = lookup_wikidata_media(title, year, kind="movie")
            result = _merge_lookup_metadata(result, wd)
        if result and not result.get("duration_seconds"):
            rt = lookup_wikipedia_movie_runtime_seconds(title, year)
            if rt:
                result["duration_seconds"] = rt
        if result and not result.get("tags"):
            result["tags"] = extract_tags_from_summary(
                result.get("summary") or "",
                meta=result.get("meta") or "",
                title=title,
                item_type="movie",
            )
        return result

    # 2. Fallback: iTunes Search API (US storefront)
    result = _merge_lookup_metadata(itunes, wiki)
    # 3. Fallback / enrichment: IMDb suggestion JSON CDN (poster, IMDb ID, cast)
    if not result or not result.get("image_url") or not result.get("external_id"):
        imdb = lookup_imdb_suggestion(title, year, kind="movie")
        result = _merge_lookup_metadata(result, imdb)
    # 4. Fallback / enrichment: Wikidata (runtime, release year, IMDb ID, description)
    if not result or not result.get("duration_seconds") or not result.get("summary") or not result.get("year"):
        wd = lookup_wikidata_media(title, year, kind="movie")
        result = _merge_lookup_metadata(result, wd)
    if result and not result.get("duration_seconds"):
        rt = lookup_wikipedia_movie_runtime_seconds(title, year)
        if rt:
            result["duration_seconds"] = rt
    if result and not result.get("tags"):
        result["tags"] = extract_tags_from_summary(
            result.get("summary") or "",
            meta=result.get("meta") or "",
            title=title,
            item_type="movie",
        )
    return result


def lookup_book(title: str, year: Optional[int] = None, author: str = "") -> Optional[Dict[str, Any]]:
    """Lookup book cover, author, year, rating, pages, and summary via Open Library -> Google Books -> iTunes Books -> Wikipedia."""
    res: Optional[Dict[str, Any]] = None
    try:
        first_author = re.split(r"[&,;/]", author or "")[0].strip()
        query_str = f"{title} {first_author}".strip() if first_author else title
        url = (
            "https://openlibrary.org/search.json?limit=6"
            "&fields=key,title,author_name,first_publish_year,cover_i,ratings_average,number_of_pages_median,subject"
            "&q=" + urllib.parse.quote(query_str)
        )
        data = _http_json(url)
        docs = data.get("docs") or []
        best = None
        best_score = -1
        author_key = normalize_title_key(author)
        for doc in docs:
            cand_year = _extract_year(doc.get("first_publish_year"))
            score = _title_match_score(title, doc.get("title") or "", year, cand_year)
            if doc.get("cover_i"):
                score += 20
            authors_str = " ".join(doc.get("author_name") or [])
            if author_key and any(tok in normalize_title_key(authors_str) for tok in author_key.split() if len(tok) > 2):
                score += 25
            if doc.get("ratings_average"):
                score += 5
            if score > best_score:
                best_score = score
                best = doc
        if best and best_score >= 45:
            cover_id = best.get("cover_i")
            work_key = str(best.get("key") or "")
            authors = [str(a) for a in (best.get("author_name") or [])[:2]]
            meta_parts = []
            if authors:
                meta_parts.append(" & ".join(authors))
            if best.get("number_of_pages_median"):
                meta_parts.append(f"{best['number_of_pages_median']}p")
            summary = ""
            if work_key.startswith("/works/"):
                try:
                    w = _http_json(f"https://openlibrary.org{work_key}.json")
                    desc = w.get("description")
                    if isinstance(desc, dict):
                        desc = desc.get("value")
                    if isinstance(desc, str):
                        summary = strip_html(desc)
                except Exception:
                    pass
            avg_rating = best.get("ratings_average")
            rating = round(float(avg_rating) * 2.0, 1) if avg_rating and float(avg_rating) > 0 else None
            tags = [
                re.sub(r"[^a-z0-9_+#.-]", "", str(s).lower().replace(" ", "-")).strip("-")
                for s in (best.get("subject") or [])[:5]
                if len(str(s)) <= 24
            ]
            res_bk: Dict[str, Any] = {
                "external_id": f"ol:{work_key.rsplit('/', 1)[-1]}" if work_key else "",
                "image_url": f"https://covers.openlibrary.org/b/id/{cover_id}-L.jpg" if cover_id else "",
                "source": "openlibrary",
                "year": _extract_year(best.get("first_publish_year")),
                "rating": rating,
                "summary": summary,
                "tags": [t for t in tags if t][:4],
                "meta": " · ".join(meta_parts),
                "url": f"https://openlibrary.org{work_key}" if work_key else "",
            }
            if best.get("number_of_pages_median"):
                try:
                    tp = int(best["number_of_pages_median"])
                    if tp > 0:
                        res_bk["total_pages"] = tp
                except (TypeError, ValueError):
                    pass
            res = res_bk
    except Exception:
        pass
    if not res or not res.get("image_url") or not res.get("summary") or not res.get("total_pages") or not res.get("rating"):
        res = _merge_lookup_metadata(res, lookup_google_books(title, year, author=author))
    if not res or not res.get("image_url") or not res.get("summary") or not res.get("rating"):
        res = _merge_lookup_metadata(res, lookup_itunes_books(title, year, author=author))
    if not res or not res.get("image_url") or not res.get("summary"):
        res = _merge_lookup_metadata(res, lookup_wikipedia_fallback(title, year, "book"))
    return res


def lookup_wikipedia_fallback(title: str, year: Optional[int], kind_hint: str) -> Optional[Dict[str, Any]]:
    try:
        query = f"{title} {year or ''} {kind_hint}".strip()
        search_url = (
            "https://en.wikipedia.org/w/api.php?action=query&list=search&format=json&srlimit=3&srsearch="
            + urllib.parse.quote(query)
        )
        data = _http_json(search_url)
        hits = ((data.get("query") or {}).get("search")) or []
        if not hits:
            return None
        page_title = hits[0].get("title") or ""
        if not page_title:
            return None
        summary_url = (
            "https://en.wikipedia.org/api/rest_v1/page/summary/"
            + urllib.parse.quote(page_title.replace(" ", "_"), safe="")
        )
        summary = _http_json(summary_url)
        img = (summary.get("originalimage") or {}).get("source") or (summary.get("thumbnail") or {}).get("source") or ""
        if not img:
            return None
        content_url = ((summary.get("content_urls") or {}).get("desktop") or {}).get("page") or ""
        return {
            "external_id": "",
            "image_url": img,
            "source": "wikipedia",
            "year": year or _extract_year(summary.get("description") or ""),
            "rating": None,
            "summary": strip_html(summary.get("extract") or ""),
            "tags": [],
            "meta": summary.get("description") or "",
            "url": content_url,
        }
    except Exception:
        return None


# ---------------------------------------------------------------------------
# SVG generation: diagrams (apps), poster fallbacks, link preview fallbacks
# ---------------------------------------------------------------------------

def _xml(text: str) -> str:
    return html.escape(str(text or ""), quote=True)


def _wrap_text(text: str, max_chars: int, max_lines: int) -> List[str]:
    clean = re.sub(r"\s+", " ", (text or "").strip())
    if not clean:
        return []
    words = clean.split(" ")
    lines: List[str] = []
    current = ""
    for word in words:
        while len(word) > max_chars:
            if current:
                lines.append(current)
                current = ""
                if len(lines) >= max_lines:
                    break
            lines.append(word[: max_chars - 1] + "…")
            word = word[max_chars - 1 :]
            if len(lines) >= max_lines:
                break
        if len(lines) >= max_lines:
            break
        candidate = f"{current} {word}".strip()
        if len(candidate) <= max_chars:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
            if len(lines) >= max_lines:
                break
    if current and len(lines) < max_lines:
        lines.append(current)
    elif current and len(lines) == max_lines:
        last = lines[-1]
        if len(last) >= max_chars:
            lines[-1] = last[: max(1, max_chars - 1)].rstrip() + "…"
        elif not last.endswith("…"):
            lines[-1] = (last[: max(1, max_chars - 1)].rstrip() + "…")
    return lines


def _pick_palette(seed: str) -> Tuple[str, str, str, str]:
    idx = int(hashlib.md5(seed.encode("utf-8")).hexdigest(), 16) % len(SVG_PALETTES)
    return SVG_PALETTES[idx]


def render_poster_fallback_svg(
    item_id: str,
    title: str,
    item_type: str,
    year: Optional[int],
    tags: List[str],
    meta: str,
) -> bytes:
    c1, c2, bg1, bg2 = _pick_palette(item_id + title)
    badge = {
        "movie": "MOVIE",
        "series": "SERIES",
        "anime": "ANIME",
        "anime-movie": "ANIME FILM",
        "book": "BOOK",
    }.get(item_type, item_type.upper())
    title_lines = _wrap_text(title, 15, 5)
    font_size = 54 if len(title_lines) <= 2 else (44 if len(title_lines) == 3 else 36)
    line_h = int(font_size * 1.16)
    start_y = 430 - int((len(title_lines) - 1) * line_h * 0.45)

    title_svg = "\n".join(
        f'  <text x="56" y="{start_y + i * line_h}" font-family="ui-sans-serif, -apple-system, BlinkMacSystemFont, Helvetica, Arial, sans-serif" '
        f'font-size="{font_size}" font-weight="800" letter-spacing="-0.02em" fill="#f8fafc">{_xml(line)}</text>'
        for i, line in enumerate(title_lines)
    )
    meta_parts = [p for p in [str(year) if year else "", meta] if p]
    meta_text = " · ".join(meta_parts)[:36]
    tag_pills = []
    tx = 56
    for tag in tags[:3]:
        label = tag.upper()[:14]
        w = max(68, len(label) * 9 + 24)
        if tx + w > 544:
            break
        tag_pills.append(
            f'  <rect x="{tx}" y="766" width="{w}" height="32" rx="16" fill="#ffffff" fill-opacity="0.09" stroke="#ffffff" stroke-opacity="0.16"/>\n'
            f'  <text x="{tx + w // 2}" y="787" text-anchor="middle" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="12" font-weight="600" fill="#e2e8f0">{_xml(label)}</text>'
        )
        tx += w + 10

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 900" width="600" height="900">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{bg2}"/>
      <stop offset="100%" stop-color="{bg1}"/>
    </linearGradient>
    <radialGradient id="glow1" cx="0.82" cy="0.18" r="0.65">
      <stop offset="0%" stop-color="{c1}" stop-opacity="0.48"/>
      <stop offset="100%" stop-color="{c1}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="glow2" cx="0.15" cy="0.86" r="0.6">
      <stop offset="0%" stop-color="{c2}" stop-opacity="0.34"/>
      <stop offset="100%" stop-color="{c2}" stop-opacity="0"/>
    </radialGradient>
    <pattern id="grid" width="36" height="36" patternUnits="userSpaceOnUse">
      <circle cx="1" cy="1" r="1" fill="#ffffff" fill-opacity="0.07"/>
    </pattern>
  </defs>
  <rect width="600" height="900" fill="url(#bg)"/>
  <rect width="600" height="900" fill="url(#glow1)"/>
  <rect width="600" height="900" fill="url(#glow2)"/>
  <rect width="600" height="900" fill="url(#grid)"/>
  <circle cx="490" cy="150" r="165" fill="none" stroke="{c1}" stroke-opacity="0.22" stroke-width="1.5"/>
  <circle cx="490" cy="150" r="108" fill="none" stroke="#ffffff" stroke-opacity="0.12" stroke-width="1"/>
  <line x1="56" y1="98" x2="544" y2="98" stroke="#ffffff" stroke-opacity="0.14"/>
  <rect x="56" y="132" width="{max(84, len(badge) * 11 + 28)}" height="32" rx="8" fill="{c1}" fill-opacity="0.18" stroke="{c1}" stroke-opacity="0.55"/>
  <text x="{56 + max(84, len(badge) * 11 + 28) // 2}" y="153" text-anchor="middle" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="12" font-weight="700" letter-spacing="0.12em" fill="{c1}">{_xml(badge)}</text>
  <text x="544" y="80" text-anchor="end" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="12" letter-spacing="0.16em" fill="#94a3b8">LOCAL POSTER</text>
{title_svg}
  <line x1="56" y1="734" x2="544" y2="734" stroke="#ffffff" stroke-opacity="0.14"/>
{chr(10).join(tag_pills)}
  <text x="56" y="842" font-family="ui-sans-serif, -apple-system, Helvetica, Arial, sans-serif" font-size="18" font-weight="500" fill="#cbd5e1">{_xml(meta_text or "Saved in Wishlist")}</text>
</svg>
"""
    return svg.encode("utf-8")


def render_preview_fallback_svg(
    item_id: str,
    title: str,
    domain: str,
    folder: str,
    summary: str,
    tags: List[str],
) -> bytes:
    c1, c2, bg1, bg2 = _pick_palette(item_id + (domain or title))
    monogram = (domain[:1] if domain else title[:1] or "L").upper()
    title_lines = _wrap_text(title, 30, 3)
    desc_lines = _wrap_text(summary or f"Bookmarked in {folder}", 54, 3)
    ty = 236
    title_svg = "\n".join(
        f'  <text x="72" y="{ty + i * 54}" font-family="ui-sans-serif, -apple-system, BlinkMacSystemFont, Helvetica, Arial, sans-serif" '
        f'font-size="42" font-weight="800" letter-spacing="-0.02em" fill="#f8fafc">{_xml(line)}</text>'
        for i, line in enumerate(title_lines)
    )
    dy = ty + len(title_lines) * 54 + 20
    desc_svg = "\n".join(
        f'  <text x="72" y="{dy + i * 32}" font-family="ui-sans-serif, -apple-system, Helvetica, Arial, sans-serif" '
        f'font-size="21" font-weight="400" fill="#cbd5e1">{_xml(line)}</text>'
        for i, line in enumerate(desc_lines)
    )
    pills = []
    px = 72
    for tag in tags[:4]:
        lbl = f"#{tag[:16]}"
        w = max(72, len(lbl) * 10 + 26)
        if px + w > 888:
            break
        pills.append(
            f'  <rect x="{px}" y="492" width="{w}" height="34" rx="17" fill="#ffffff" fill-opacity="0.08" stroke="#ffffff" stroke-opacity="0.16"/>\n'
            f'  <text x="{px + w // 2}" y="514" text-anchor="middle" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="13" fill="#e2e8f0">{_xml(lbl)}</text>'
        )
        px += w + 10

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 600" width="960" height="600">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{bg2}"/>
      <stop offset="100%" stop-color="{bg1}"/>
    </linearGradient>
    <radialGradient id="g1" cx="0.88" cy="0.2" r="0.62">
      <stop offset="0%" stop-color="{c1}" stop-opacity="0.4"/>
      <stop offset="100%" stop-color="{c1}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="g2" cx="0.1" cy="0.9" r="0.5">
      <stop offset="0%" stop-color="{c2}" stop-opacity="0.25"/>
      <stop offset="100%" stop-color="{c2}" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <rect width="960" height="600" fill="url(#bg)"/>
  <rect width="960" height="600" fill="url(#g1)"/>
  <rect width="960" height="600" fill="url(#g2)"/>
  <rect x="28" y="28" width="904" height="544" rx="22" fill="#0b1018" fill-opacity="0.55" stroke="#ffffff" stroke-opacity="0.12"/>
  <rect x="28" y="28" width="904" height="52" rx="22" fill="#ffffff" fill-opacity="0.04"/>
  <circle cx="62" cy="54" r="6" fill="#f87171" fill-opacity="0.7"/>
  <circle cx="82" cy="54" r="6" fill="#fbbf24" fill-opacity="0.7"/>
  <circle cx="102" cy="54" r="6" fill="#34d399" fill-opacity="0.7"/>
  <rect x="132" y="40" width="520" height="28" rx="14" fill="#ffffff" fill-opacity="0.07"/>
  <text x="150" y="59" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="13" fill="#cbd5e1">{_xml((domain or folder)[:52])}</text>
  <text x="900" y="59" text-anchor="end" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="11" letter-spacing="0.1em" fill="#94a3b8">LINK PREVIEW</text>
  <rect x="72" y="116" width="58" height="58" rx="14" fill="{c1}" fill-opacity="0.2" stroke="{c1}" stroke-opacity="0.6"/>
  <text x="101" y="156" text-anchor="middle" font-family="ui-sans-serif, -apple-system, Helvetica, Arial, sans-serif" font-size="28" font-weight="800" fill="{c1}">{_xml(monogram)}</text>
  <text x="148" y="142" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="13" font-weight="600" letter-spacing="0.06em" fill="{c1}">{_xml(folder.upper()[:46])}</text>
  <text x="148" y="166" font-family="ui-sans-serif, -apple-system, Helvetica, Arial, sans-serif" font-size="16" fill="#94a3b8">{_xml((domain or "Local preview card")[:46])}</text>
{title_svg}
{desc_svg}
{chr(10).join(pills)}
</svg>
"""
    return svg.encode("utf-8")


def _diagram_group_style(group: str) -> Tuple[str, str]:
    key = (group or "").strip().lower()
    if key in DIAGRAM_GROUP_COLORS:
        return DIAGRAM_GROUP_COLORS[key]
    for prefix, style in DIAGRAM_GROUP_COLORS.items():
        if prefix in key:
            return style
    return ("#2dd4bf", "#0d2524")


def _is_placeholder_flow(flow: Optional[str]) -> bool:
    if not flow or not flow.strip():
        return True
    raw_steps = [s.split(":", 1)[0].strip() for s in re.split(r"->|→|\|", flow) if s.strip()]
    if len(raw_steps) < 2:
        return True
    if all(len(s) <= 2 for s in raw_steps):
        return True
    lows = [s.lower() for s in raw_steps]
    if all(re.match(r"^(step\s*\d+|foo|bar|baz|input\s*\d+|node\s*\d+|x|y|z|[a-z])$", s) for s in lows):
        return True
    return False


def build_default_diagram_spec(
    title: str,
    summary: str,
    flow: Optional[str],
    tags: List[str],
    stack: Optional[List[str]] = None,
) -> Dict[str, Any]:
    nodes: List[Dict[str, str]] = []
    edges: List[Dict[str, str]] = []

    if flow and not _is_placeholder_flow(flow):
        raw_steps = [s.strip() for s in re.split(r"->|→|\|", flow) if s.strip()]
        for i, step in enumerate(raw_steps[:8]):
            if ":" in step:
                lbl, detail = step.split(":", 1)
                lbl, detail = lbl.strip(), detail.strip()
            else:
                lbl, detail = step, ""
            group = ["input", "core", "ai", "data", "output"][min(i, 4)]
            low = lbl.lower()
            for kw, grp in (
                ("ui", "ui"),
                ("web", "ui"),
                ("html", "ui"),
                ("app", "ui"),
                ("client", "client"),
                ("cli", "input"),
                ("upload", "input"),
                ("api", "api"),
                ("server", "server"),
                ("llm", "ai"),
                ("model", "ai"),
                ("transcri", "ai"),
                ("summar", "ai"),
                ("db", "db"),
                ("json", "db"),
                ("sqlite", "db"),
                ("postgres", "db"),
                ("store", "storage"),
                ("cache", "storage"),
                ("worker", "worker"),
                ("sync", "worker"),
                ("export", "output"),
                ("report", "output"),
            ):
                if kw in low:
                    group = grp
                    break
            nid = f"n{i+1}"
            nodes.append({"id": nid, "label": lbl[:28], "detail": detail[:52], "group": group})
            if i > 0:
                edges.append({"from": f"n{i}", "to": nid})
    else:
        nodes = [
            {"id": "n1", "label": "Capture Input", "detail": "Entries & sources", "group": "input"},
            {"id": "n2", "label": "Core Engine", "detail": (clean_summary(summary, 46) if summary else "Workflow & tracking rules"), "group": "core"},
            {"id": "n3", "label": "Local Store", "detail": "Structured data & index", "group": "data"},
            {"id": "n4", "label": "Clean Interface", "detail": "Search, status & details", "group": "ui"},
        ]
        edges = [
            {"from": "n1", "to": "n2"},
            {"from": "n2", "to": "n3"},
            {"from": "n3", "to": "n4"},
        ]

    return {
        "subtitle": (clean_summary(summary, 82) if summary else "System architecture & core flow"),
        "stack": (stack if stack else tags)[:4],
        "nodes": nodes,
        "edges": edges,
    }


def render_diagram_svg(title: str, spec: Dict[str, Any]) -> bytes:
    """Render a crisp 960x600 SVG architecture diagram from a structured spec."""
    width, height = 960, 600
    subtitle = str(spec.get("subtitle") or "Architecture blueprint")[:92]
    stack = [str(s)[:16] for s in (spec.get("stack") or [])[:4]]
    raw_nodes = spec.get("nodes") or []
    raw_edges = spec.get("edges") or []

    if not raw_nodes:
        raw_nodes = build_default_diagram_spec(title, subtitle, None, stack)["nodes"]

    nodes: List[Dict[str, Any]] = []
    for i, node in enumerate(raw_nodes[:10]):
        if isinstance(node, str):
            node = {"id": f"n{i+1}", "label": node}
        nid = str(node.get("id") or f"n{i+1}")
        nodes.append(
            {
                "id": nid,
                "label": str(node.get("label") or nid),
                "detail": str(node.get("detail") or ""),
                "group": str(node.get("group") or "core"),
                "row": node.get("row"),
            }
        )

    # Group into 1 or 2 clean horizontal rows to keep labels large and legible
    explicit_rows = any(n.get("row") is not None for n in nodes)
    rows: List[List[Dict[str, Any]]] = []
    if explicit_rows:
        row_buckets: Dict[int, List[Dict[str, Any]]] = {}
        for n in nodes:
            r = int(n["row"] or 0)
            row_buckets.setdefault(r, []).append(n)
        for r in sorted(row_buckets.keys()):
            rows.append(row_buckets[r])
    elif len(nodes) <= 4:
        rows = [nodes]
    else:
        split_at = (len(nodes) + 1) // 2
        rows = [nodes[:split_at], nodes[split_at:]]

    # Compute node rectangles inside canvas area (x: 56..904, y: 150..500)
    area_x, area_w = 56, 848
    area_y, area_h = 152, 344
    n_rows = len(rows)
    row_gap = 62 if n_rows > 1 else 0
    box_h = min(168 if n_rows == 1 else 132, (area_h - row_gap * (n_rows - 1)) // max(1, n_rows))
    total_h = n_rows * box_h + (n_rows - 1) * row_gap
    y0 = area_y + (area_h - total_h) // 2

    pos: Dict[str, Dict[str, float]] = {}
    node_map: Dict[str, Dict[str, Any]] = {}
    has_edge_labels = any(bool(e.get("label")) for e in raw_edges if isinstance(e, dict))
    for r_idx, row in enumerate(rows):
        count = len(row)
        col_gap = (64 if has_edge_labels else 40) if count <= 3 else (44 if has_edge_labels else 28)
        box_w = min(240, (area_w - col_gap * (count - 1)) // max(1, count))
        row_total_w = count * box_w + (count - 1) * col_gap
        x0 = area_x + (area_w - row_total_w) // 2
        y = y0 + r_idx * (box_h + row_gap)
        for c_idx, n in enumerate(row):
            x = x0 + c_idx * (box_w + col_gap)
            pos[n["id"]] = {"x": x, "y": y, "w": box_w, "h": box_h, "r": r_idx, "c": c_idx}
            node_map[n["id"]] = n

    # Default sequential edges if none specified
    edges = []
    for e in raw_edges:
        if isinstance(e, dict) and e.get("from") in pos and e.get("to") in pos:
            edges.append({"from": e["from"], "to": e["to"], "label": str(e.get("label") or "")[:16]})
    if not edges and len(nodes) > 1:
        for i in range(len(nodes) - 1):
            edges.append({"from": nodes[i]["id"], "to": nodes[i + 1]["id"], "label": ""})

    # Stack badges top-right
    stack_svg = []
    sx = 904
    for badge in reversed(stack):
        lbl = badge.upper()
        bw = max(56, len(lbl) * 8 + 20)
        sx -= bw
        if sx < 590:
            break
        stack_svg.append(
            f'  <rect x="{sx}" y="44" width="{bw}" height="26" rx="13" fill="#1e293b" stroke="#334155"/>\n'
            f'  <text x="{sx + bw / 2:.1f}" y="61" text-anchor="middle" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="11" font-weight="600" fill="#cbd5e1">{_xml(lbl)}</text>'
        )
        sx -= 8

    # Arrow edges (paths behind nodes, pill labels rendered on top of nodes)
    edge_path_svg = []
    edge_label_svg = []
    for e in edges:
        a = pos[e["from"]]
        b = pos[e["to"]]
        if abs(a["r"] - b["r"]) == 0:
            if a["x"] < b["x"]:
                x1, y1 = a["x"] + a["w"], a["y"] + a["h"] / 2
                x2, y2 = b["x"], b["y"] + b["h"] / 2
            else:
                x1, y1 = a["x"], a["y"] + a["h"] / 2
                x2, y2 = b["x"] + b["w"], b["y"] + b["h"] / 2
            d = f"M {x1:.1f} {y1:.1f} L {x2:.1f} {y2:.1f}"
            lx, ly = (x1 + x2) / 2, (y1 + y2) / 2 - 14
        else:
            going_down = a["y"] < b["y"]
            x1 = a["x"] + a["w"] / 2
            y1 = (a["y"] + a["h"]) if going_down else a["y"]
            x2 = b["x"] + b["w"] / 2
            y2 = b["y"] if going_down else (b["y"] + b["h"])
            mid_y = (y1 + y2) / 2
            d = f"M {x1:.1f} {y1:.1f} C {x1:.1f} {mid_y:.1f}, {x2:.1f} {mid_y:.1f}, {x2:.1f} {y2:.1f}"
            lx, ly = (x1 + x2) / 2, mid_y
        edge_path_svg.append(
            f'  <path d="{d}" fill="none" stroke="#64748b" stroke-width="2" stroke-linecap="round" marker-end="url(#arrow)"/>'
        )
        if e["label"]:
            lw = max(46, len(e["label"]) * 7 + 14)
            edge_label_svg.append(
                f'  <rect x="{lx - lw / 2:.1f}" y="{ly - 9:.1f}" width="{lw}" height="18" rx="9" fill="#0f172a" stroke="#334155"/>\n'
                f'  <text x="{lx:.1f}" y="{ly + 4:.1f}" text-anchor="middle" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="10" fill="#cbd5e1">{_xml(e["label"])}</text>'
            )

    # Node cards
    node_svg = []
    for idx, n in enumerate(nodes):
        rect = pos[n["id"]]
        x, y, w, h = rect["x"], rect["y"], rect["w"], rect["h"]
        accent, fill = _diagram_group_style(n["group"])
        label_chars = max(12, int((w - 30) / 8.8))
        detail_chars = max(14, int((w - 30) / 6.7))
        label_lines = _wrap_text(n["label"], label_chars, 2)
        detail_lines = _wrap_text(n["detail"], detail_chars, 3 if n_rows == 1 else 2)
        group_tag = n["group"].upper()[:12]

        lines_markup = [
            f'  <g>',
            f'    <rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="16" fill="{fill}" stroke="{accent}" stroke-opacity="0.55" stroke-width="1.6"/>',
            f'    <rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="6" rx="3" fill="{accent}" fill-opacity="0.85"/>',
            f'    <text x="{x + 16:.1f}" y="{y + 28:.1f}" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="10" font-weight="700" letter-spacing="0.09em" fill="{accent}">0{idx + 1} · {_xml(group_tag)}</text>',
        ]
        ly_text = y + 56
        for line in label_lines:
            lines_markup.append(
                f'    <text x="{x + 16:.1f}" y="{ly_text:.1f}" font-family="ui-sans-serif, -apple-system, BlinkMacSystemFont, Helvetica, Arial, sans-serif" font-size="16" font-weight="700" fill="#f8fafc">{_xml(line)}</text>'
            )
            ly_text += 21
        dy_text = ly_text + 8
        for line in detail_lines:
            if dy_text > y + h - 12:
                break
            lines_markup.append(
                f'    <text x="{x + 16:.1f}" y="{dy_text:.1f}" font-family="ui-sans-serif, -apple-system, Helvetica, Arial, sans-serif" font-size="12.5" fill="#cbd5e1">{_xml(line)}</text>'
            )
            dy_text += 17
        lines_markup.append("  </g>")
        node_svg.append("\n".join(lines_markup))

    footer_note = spec.get("caption") or f"{len(nodes)} components · {len(edges)} flows · App Wishlist Blueprint"
    title_trimmed = title if len(title) <= 38 else title[:37] + "…"
    subtitle_trimmed = subtitle if len(subtitle) <= 78 else subtitle[:77] + "…"

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#111827"/>
      <stop offset="100%" stop-color="#0b1019"/>
    </linearGradient>
    <radialGradient id="glow" cx="0.18" cy="0.1" r="0.65">
      <stop offset="0%" stop-color="#10b981" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="#10b981" stop-opacity="0"/>
    </radialGradient>
    <pattern id="dots" width="24" height="24" patternUnits="userSpaceOnUse">
      <circle cx="1.5" cy="1.5" r="1" fill="#94a3b8" fill-opacity="0.14"/>
    </pattern>
    <marker id="arrow" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#94a3b8"/>
    </marker>
  </defs>
  <rect width="{width}" height="{height}" fill="url(#bg)"/>
  <rect width="{width}" height="{height}" fill="url(#glow)"/>
  <rect width="{width}" height="{height}" fill="url(#dots)"/>
  <rect x="24" y="24" width="912" height="552" rx="20" fill="none" stroke="#334155" stroke-opacity="0.7" stroke-width="1"/>
  <rect x="56" y="46" width="10" height="10" rx="3" fill="#34d399"/>
  <text x="76" y="55" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="11" font-weight="700" letter-spacing="0.14em" fill="#34d399">APP WISHLIST · ARCHITECTURE</text>
{chr(10).join(stack_svg)}
  <text x="56" y="96" font-family="ui-sans-serif, -apple-system, BlinkMacSystemFont, Helvetica, Arial, sans-serif" font-size="30" font-weight="800" letter-spacing="-0.02em" fill="#f8fafc">{_xml(title_trimmed)}</text>
  <text x="56" y="122" font-family="ui-sans-serif, -apple-system, Helvetica, Arial, sans-serif" font-size="14.5" fill="#94a3b8">{_xml(subtitle_trimmed)}</text>
  <line x1="56" y1="140" x2="904" y2="140" stroke="#1e293b" stroke-width="1.5"/>
{chr(10).join(edge_path_svg)}
{chr(10).join(node_svg)}
{chr(10).join(edge_label_svg)}
  <line x1="56" y1="524" x2="904" y2="524" stroke="#1e293b" stroke-width="1.2"/>
  <text x="56" y="550" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="11.5" fill="#64748b">{_xml(str(footer_note)[:90])}</text>
  <text x="904" y="550" text-anchor="end" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="11" fill="#475569">GENERATED LOCALLY · SVG</text>
</svg>
"""
    return svg.encode("utf-8")


# ---------------------------------------------------------------------------
# Thumbnail resolution pipeline
# ---------------------------------------------------------------------------

APP_SPLASH_STYLES: List[Dict[str, str]] = [
    {"id": "obsidian-amber", "bg1": "#111318", "bg2": "#1f1812", "accent": "#f59e0b", "accent2": "#ea580c", "ink": "#fff7ed", "sub": "#fdba74", "font": "sans", "pattern": "halo"},
    {"id": "indigo-aurora", "bg1": "#0b1021", "bg2": "#1b1d45", "accent": "#818cf8", "accent2": "#38bdf8", "ink": "#f8fafc", "sub": "#c7d2fe", "font": "sans", "pattern": "aurora"},
    {"id": "paper-editorial", "bg1": "#fbf7f0", "bg2": "#f0e6d6", "accent": "#b45309", "accent2": "#1c1917", "ink": "#1c1917", "sub": "#78716c", "font": "serif", "pattern": "editorial"},
    {"id": "sunset-mesh", "bg1": "#ff6b6b", "bg2": "#f59e0b", "accent": "#fde68a", "accent2": "#c026d3", "ink": "#ffffff", "sub": "#fff7ed", "font": "sans", "pattern": "orbs"},
    {"id": "emerald-studio", "bg1": "#071c19", "bg2": "#0f312b", "accent": "#34d399", "accent2": "#06b6d4", "ink": "#ecfdf5", "sub": "#6ee7b7", "font": "sans", "pattern": "dots"},
    {"id": "cobalt-swiss", "bg1": "#1d4ed8", "bg2": "#0f2e8a", "accent": "#ffffff", "accent2": "#93c5fd", "ink": "#ffffff", "sub": "#dbeafe", "font": "sans", "pattern": "stripe"},
    {"id": "sakura-pastel", "bg1": "#fff1f5", "bg2": "#e8defa", "accent": "#e11d48", "accent2": "#8b5cf6", "ink": "#3b0a2a", "sub": "#9f1239", "font": "serif", "pattern": "waves"},
    {"id": "ocean-glass", "bg1": "#0e7490", "bg2": "#0f172a", "accent": "#22d3ee", "accent2": "#67e8f9", "ink": "#f0f9ff", "sub": "#bae6fd", "font": "sans", "pattern": "glass"},
    {"id": "sandstone-mono", "bg1": "#f5ede4", "bg2": "#e4d2be", "accent": "#9a3412", "accent2": "#431407", "ink": "#291810", "sub": "#7c4a32", "font": "serif", "pattern": "brackets"},
    {"id": "cyber-slate", "bg1": "#0e1117", "bg2": "#161b26", "accent": "#38bdf8", "accent2": "#a78bfa", "ink": "#f1f5f9", "sub": "#7dd3fc", "font": "mono", "pattern": "grid"},
    {"id": "matcha-calm", "bg1": "#edf4eb", "bg2": "#cfe0cb", "accent": "#2f6b48", "accent2": "#14532d", "ink": "#163022", "sub": "#3f6a52", "font": "serif", "pattern": "arch"},
    {"id": "plum-velvet", "bg1": "#230f2b", "bg2": "#42123c", "accent": "#f472b6", "accent2": "#fbbf24", "ink": "#fdf2f8", "sub": "#f9a8d4", "font": "sans", "pattern": "rings"},
    {"id": "solar-minimal", "bg1": "#fef9ec", "bg2": "#fdecc8", "accent": "#d97706", "accent2": "#1e1b18", "ink": "#1e1b18", "sub": "#92400e", "font": "sans", "pattern": "band"},
    {"id": "arctic-ink", "bg1": "#eef4fb", "bg2": "#d7e5f7", "accent": "#0284c7", "accent2": "#0f172a", "ink": "#0f172a", "sub": "#334155", "font": "sans", "pattern": "pillar"},
]


def _splash_font_family(kind: str) -> str:
    if kind == "serif":
        return "Georgia, 'New York', 'Iowan Old Style', serif"
    if kind == "mono":
        return "'SF Mono', 'JetBrains Mono', ui-monospace, Menlo, monospace"
    return "-apple-system, BlinkMacSystemFont, 'SF Pro Display', 'Inter', 'Helvetica Neue', sans-serif"


def render_app_splash_svg(title: str, style_id: Optional[str] = None) -> Tuple[bytes, str]:
    """Render a stylized 1280x800 splash-screen SVG for app ideas with a randomly chosen visual style."""
    clean_title = re.sub(r"\s+", " ", str(title or "Untitled App").strip()) or "Untitled App"
    if style_id:
        style = next((s for s in APP_SPLASH_STYLES if s["id"] == style_id), random.choice(APP_SPLASH_STYLES))
    else:
        style = random.choice(APP_SPLASH_STYLES)

    sid = style["id"]
    bg1, bg2 = style["bg1"], style["bg2"]
    a1, a2 = style["accent"], style["accent2"]
    ink, sub = style["ink"], style["sub"]
    font_fam = _splash_font_family(style["font"])
    pattern = style["pattern"]

    # Choose enlarged font size & wrap cleanly without mid-word breaks
    tlen = len(clean_title)
    if tlen <= 10:
        font_size, max_chars, max_lines = 136, 12, 2
    elif tlen <= 18:
        font_size, max_chars, max_lines = 112, 14, 2
    elif tlen <= 28:
        font_size, max_chars, max_lines = 92, 17, 2
    elif tlen <= 42:
        font_size, max_chars, max_lines = 74, 21, 3
    else:
        font_size, max_chars, max_lines = 62, 24, 3

    if style["font"] == "mono":
        font_size = int(font_size * 0.84)
        max_chars = max(10, int(max_chars * 0.92))

    lines = _wrap_text(clean_title, max_chars=max_chars, max_lines=max_lines) or [clean_title]
    line_h = int(font_size * 1.12)
    block_h = line_h * len(lines)
    start_y = int((800 - block_h) / 2 + font_size * 0.82)

    decor = ""
    text_anchor = "middle"
    text_x = 640
    eyebrow_x = 640
    eyebrow_anchor = "middle"
    eyebrow_y = max(90, start_y - font_size - 28)

    if pattern == "halo":
        decor = (
            f'<radialGradient id="halo-{sid}" cx="50%" cy="50%" r="52%">'
            f'<stop offset="0%" stop-color="{a1}" stop-opacity="0.34"/>'
            f'<stop offset="55%" stop-color="{a2}" stop-opacity="0.08"/>'
            f'<stop offset="100%" stop-color="{bg1}" stop-opacity="0"/></radialGradient>'
            f'<rect width="1280" height="800" fill="url(#halo-{sid})"/>'
            f'<circle cx="640" cy="400" r="290" fill="none" stroke="{a1}" stroke-opacity="0.16" stroke-width="2"/>'
        )
    elif pattern == "aurora":
        decor = (
            f'<ellipse cx="280" cy="210" rx="430" ry="260" fill="{a1}" opacity="0.28"/>'
            f'<ellipse cx="1010" cy="610" rx="460" ry="290" fill="{a2}" opacity="0.24"/>'
            f'<ellipse cx="660" cy="420" rx="340" ry="210" fill="{a1}" opacity="0.12"/>'
        )
    elif pattern == "editorial":
        text_anchor = "start"
        text_x = 120
        eyebrow_x = 120
        eyebrow_anchor = "start"
        decor = (
            f'<line x1="120" y1="118" x2="1160" y2="118" stroke="{ink}" stroke-opacity="0.22" stroke-width="2"/>'
            f'<line x1="120" y1="682" x2="1160" y2="682" stroke="{ink}" stroke-opacity="0.22" stroke-width="2"/>'
            f'<rect x="120" y="678" width="160" height="8" rx="4" fill="{a1}"/>'
        )
    elif pattern == "orbs":
        decor = (
            f'<circle cx="1040" cy="180" r="240" fill="{a1}" opacity="0.28"/>'
            f'<circle cx="210" cy="660" r="280" fill="{a2}" opacity="0.26"/>'
            f'<circle cx="640" cy="400" r="320" fill="#ffffff" opacity="0.06"/>'
        )
    elif pattern == "dots":
        dots = []
        for dx in range(64, 1280, 72):
            for dy in range(64, 800, 72):
                dots.append(f'<circle cx="{dx}" cy="{dy}" r="2.6" fill="{a1}" opacity="0.18"/>')
        decor = "".join(dots) + f'<rect x="560" y="{start_y + block_h - line_h + 44}" width="160" height="8" rx="4" fill="{a1}"/>'
    elif pattern == "stripe":
        text_anchor = "start"
        text_x = 118
        eyebrow_x = 118
        eyebrow_anchor = "start"
        decor = (
            f'<polygon points="940,0 1280,0 1280,800 720,800" fill="{a2}" opacity="0.18"/>'
            f'<polygon points="1080,0 1280,0 1280,800 880,800" fill="{a1}" opacity="0.12"/>'
            f'<rect x="118" y="670" width="96" height="10" rx="5" fill="{a1}"/>'
        )
    elif pattern == "waves":
        decor = (
            f'<path d="M0 570 Q320 470 640 560 T1280 530 L1280 800 L0 800 Z" fill="{a2}" opacity="0.16"/>'
            f'<path d="M0 645 Q340 565 680 650 T1280 620 L1280 800 L0 800 Z" fill="{a1}" opacity="0.15"/>'
            f'<circle cx="1010" cy="190" r="110" fill="{a1}" opacity="0.14"/>'
        )
    elif pattern == "glass":
        decor = (
            f'<circle cx="240" cy="180" r="220" fill="{a1}" opacity="0.28"/>'
            f'<circle cx="1050" cy="640" r="240" fill="{a2}" opacity="0.22"/>'
            f'<rect x="96" y="108" width="1088" height="584" rx="42" fill="#ffffff" fill-opacity="0.09" stroke="#ffffff" stroke-opacity="0.24" stroke-width="2"/>'
        )
    elif pattern == "brackets":
        decor = (
            f'<path d="M92 180 L92 92 L180 92" fill="none" stroke="{a1}" stroke-width="6" stroke-linecap="round"/>'
            f'<path d="M1188 180 L1188 92 L1100 92" fill="none" stroke="{a1}" stroke-width="6" stroke-linecap="round"/>'
            f'<path d="M92 620 L92 708 L180 708" fill="none" stroke="{a1}" stroke-width="6" stroke-linecap="round"/>'
            f'<path d="M1188 620 L1188 708 L1100 708" fill="none" stroke="{a1}" stroke-width="6" stroke-linecap="round"/>'
        )
    elif pattern == "grid":
        gl = []
        for gx in range(0, 1281, 80):
            gl.append(f'<line x1="{gx}" y1="0" x2="{gx}" y2="800" stroke="{a1}" stroke-opacity="0.08" stroke-width="1"/>')
        for gy in range(0, 801, 80):
            gl.append(f'<line x1="0" y1="{gy}" x2="1280" y2="{gy}" stroke="{a1}" stroke-opacity="0.08" stroke-width="1"/>')
        decor = "".join(gl) + f'<rect x="490" y="{start_y + block_h - line_h + 44}" width="300" height="5" rx="2.5" fill="{a1}" opacity="0.85"/>'
    elif pattern == "arch":
        decor = (
            f'<path d="M290 800 L290 420 A350 350 0 0 1 990 420 L990 800 Z" fill="#ffffff" opacity="0.34"/>'
            f'<circle cx="980" cy="180" r="68" fill="{a1}" opacity="0.18"/>'
        )
    elif pattern == "rings":
        decor = (
            f'<circle cx="640" cy="400" r="190" fill="none" stroke="{a1}" stroke-opacity="0.22" stroke-width="2"/>'
            f'<circle cx="640" cy="400" r="290" fill="none" stroke="{a1}" stroke-opacity="0.15" stroke-width="2"/>'
            f'<circle cx="640" cy="400" r="395" fill="none" stroke="{a2}" stroke-opacity="0.14" stroke-width="2"/>'
            f'<circle cx="640" cy="400" r="495" fill="none" stroke="{a1}" stroke-opacity="0.08" stroke-width="2"/>'
        )
    elif pattern == "band":
        text_anchor = "start"
        text_x = 120
        eyebrow_x = 120
        eyebrow_anchor = "start"
        decor = (
            f'<rect x="0" y="656" width="1280" height="144" fill="{a2}" opacity="0.92"/>'
            f'<rect x="120" y="656" width="220" height="10" fill="{a1}"/>'
            f'<circle cx="1110" cy="170" r="120" fill="{a1}" opacity="0.22"/>'
        )
    elif pattern == "pillar":
        text_anchor = "start"
        text_x = 160
        eyebrow_x = 160
        eyebrow_anchor = "start"
        decor = (
            f'<rect x="0" y="0" width="38" height="800" fill="{a1}"/>'
            f'<rect x="38" y="0" width="10" height="800" fill="{a2}" opacity="0.15"/>'
            f'<circle cx="1130" cy="640" r="230" fill="{a1}" opacity="0.12"/>'
        )

    title_els = []
    for i, ln in enumerate(lines):
        ly = start_y + i * line_h
        title_els.append(
            f'<text x="{text_x}" y="{ly}" text-anchor="{text_anchor}" font-family="{font_fam}" '
            f'font-size="{font_size}" font-weight="800" letter-spacing="-0.03em" fill="{ink}">{_xml(ln)}</text>'
        )

    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="800" viewBox="0 0 1280 800">'
        f'<defs>'
        f'<linearGradient id="bg-{sid}" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0%" stop-color="{bg1}"/>'
        f'<stop offset="100%" stop-color="{bg2}"/>'
        f'</linearGradient>'
        f'</defs>'
        f'<rect width="1280" height="800" fill="url(#bg-{sid})"/>'
        f'{decor}'
        f'<text x="{eyebrow_x}" y="{eyebrow_y}" text-anchor="{eyebrow_anchor}" font-family="{font_fam}" '
        f'font-size="22" font-weight="700" letter-spacing="0.22em" fill="{sub}" opacity="0.88">APP IDEA</text>'
        f'{"".join(title_els)}'
        f'</svg>'
    )
    return svg.encode("utf-8"), sid


def _has_real_existing_thumbnail(existing: Optional[Dict[str, Any]]) -> bool:
    """Return True if existing item already has a non-fallback thumbnail file present on disk."""
    if not existing:
        return False
    rel = str(existing.get("thumbnail") or "").strip()
    source = str(existing.get("thumbnail_source") or "").strip()
    if not rel or source in {"", "fallback-svg"}:
        return False
    try:
        return resolve_storage_path(rel).exists()
    except Exception:
        return False


def resolve_thumbnail(
    *,
    item_id: str,
    title: str,
    item_type: str,
    folder: str,
    url: str,
    year: Optional[int],
    summary: str,
    meta: str,
    tags: List[str],
    thumbnail_arg: Optional[str],
    diagram_spec: Optional[Dict[str, Any]],
    flow: Optional[str],
    stack: Optional[List[str]] = None,
    mal_id: Optional[str],
    no_fetch: bool,
    screenshot: bool,
    warnings: List[str],
    existing_thumbnail: Optional[Dict[str, Any]] = None,
) -> Tuple[str, str, str, str, Dict[str, Any]]:
    """Return (thumbnail_relpath, thumbnail_kind, thumbnail_source, aspect, enriched_meta)."""
    enriched: Dict[str, Any] = {}

    # 1. Explicit thumbnail argument (local file or remote URL)
    if thumbnail_arg:
        if re.match(r"^https?://", thumbnail_arg, re.I):
            try:
                rel, aspect = download_and_save_thumbnail(item_id, thumbnail_arg, referer=url)
                kind = "splash" if item_type == "app" else ("poster" if item_type in MEDIA_TYPES else "preview")
                return rel, kind, "explicit-url", aspect, enriched
            except Exception as exc:
                warnings.append(f"Failed to download explicit --thumbnail URL ({exc}); falling back.")
        else:
            rel, aspect = copy_local_thumbnail(item_id, thumbnail_arg)
            kind = "splash" if item_type == "app" else ("poster" if item_type in MEDIA_TYPES else "preview")
            return rel, kind, "local-file", aspect, enriched

    # 2. App idea -> stylized random splash-screen SVG with enlarged title (no diagram)
    if item_type == "app":
        svg_bytes, style_id = render_app_splash_svg(title)
        rel, aspect = save_thumbnail_bytes(item_id, svg_bytes, "image/svg+xml")
        enriched["diagram_spec"] = None
        enriched["splash_style"] = style_id
        return rel, "splash", "splash-screen", aspect, enriched

    # 3. Movie / Series / Anime -> fetch official poster from keyless public API
    if item_type in MEDIA_TYPES and not no_fetch:
        info = None
        if item_type in {"anime", "anime-movie"}:
            info = lookup_anime(title, year, anime_movie=(item_type == "anime-movie"), mal_id=mal_id)
        elif item_type == "series":
            info = lookup_series(title, year)
        elif item_type == "movie":
            info = lookup_movie(title, year)
        elif item_type == "book":
            info = lookup_book(title, year, author=meta)

        if info:
            for field in ("external_id", "year", "rating", "summary", "tags", "meta", "url", "duration_seconds", "seasons", "total_pages"):
                if info.get(field) not in (None, "", []):
                    enriched[field] = info[field]
            image_url = info.get("image_url") or ""
            if image_url:
                try:
                    rel, aspect = download_and_save_thumbnail(item_id, image_url)
                    return rel, "poster", str(info.get("source") or "poster-api"), aspect, enriched
                except Exception as exc:
                    warnings.append(f"Poster download from {info.get('source')} failed ({exc}); using fallback SVG.")

    # 4. Link / Bookmark / Story / Video -> fetch OG/JSON-LD/oEmbed/API preview image
    if url and not no_fetch:
        page_reachable = False
        try:
            preview = fetch_page_preview(url)
            page_reachable = True
            for field in ("summary", "meta", "duration_seconds", "tags", "rating", "likes", "year", "external_id"):
                if preview.get(field) not in (None, "", []):
                    enriched[field] = preview[field]
            if preview.get("title"):
                enriched["page_title"] = preview["title"]
            if preview.get("preserve_summary"):
                enriched["preserve_summary"] = True
            # Pinpointed map preview for Google Maps / Apple Maps items
            if preview.get("source") in {"google-maps", "apple-maps"}:
                map_title = preview.get("title") or (title if normalize_title_key(title) != normalize_title_key(_title_from_url_fallback(url)) else "")
                p_lat = preview.get("lat")
                p_lon = preview.get("lon")
                p_zoom = preview.get("zoom")
                if p_lat is not None and p_lon is not None:
                    shot = try_mapkit_snapshot(float(p_lat), float(p_lon), item_id, title=map_title, zoom=p_zoom)
                    if shot:
                        rel, aspect = shot
                        return rel, "preview", str(preview["source"]), aspect, enriched
                img_url_map = preview.get("image_url") or ""
                if img_url_map and preview.get("staticmap_centered"):
                    try:
                        sm_raw, sm_ct, _ = _http_fetch(img_url_map, headers={"Referer": url}, max_bytes=MAX_IMAGE_BYTES)
                        if len(sm_raw) >= MIN_RASTER_BYTES:
                            pin_svg = _wrap_staticmap_with_pin_svg(sm_raw, sm_ct, title=map_title)
                            rel, aspect = save_thumbnail_bytes(item_id, pin_svg, "image/svg+xml")
                            return rel, "preview", str(preview["source"]), aspect, enriched
                    except Exception:
                        pass
                if p_lat is not None and p_lon is not None and not _has_real_existing_thumbnail(existing_thumbnail):
                    svg = render_place_fallback_svg(
                        map_title or title,
                        extract_domain(url),
                        place_type=str(preview.get("meta") or meta or ""),
                        lat=float(p_lat),
                        lon=float(p_lon),
                    )
                    rel, aspect = save_thumbnail_bytes(item_id, svg, "image/svg+xml")
                    warnings.append("Saved pinpointed SVG map fallback; native MapKit snapshot unavailable.")
                    return rel, "preview", "fallback-svg", aspect, enriched
            img_url = preview.get("image_url") or ""
            if img_url:
                try:
                    rel, aspect = download_and_save_thumbnail(item_id, img_url, referer=url)
                    return rel, "preview", str(preview.get("source") or "og-preview"), aspect, enriched
                except Exception as exc:
                    fallback_img = preview.get("fallback_image_url") or ""
                    if fallback_img:
                        try:
                            rel, aspect = download_and_save_thumbnail(item_id, fallback_img, referer=url)
                            return rel, "preview", str(preview.get("source") or "og-preview"), aspect, enriched
                        except Exception:
                            pass
                    warnings.append(f"Preview image download failed ({exc}).")
        except Exception as exc:
            warnings.append(f"Could not fetch webpage preview for {extract_domain(url)} ({exc}).")

        if screenshot and page_reachable:
            shot = try_webkit_screenshot(url, item_id) or try_chrome_screenshot(url, item_id)
            if shot:
                rel, aspect = shot
                return rel, "preview", "screenshot", aspect, enriched
            warnings.append("Page screenshot unavailable or failed.")

    # 4b. Audio / Podcast title-based fallback (iTunes -> Deezer -> MusicBrainz -> Wikipedia)
    if item_type in {"audio", "podcast"} and not no_fetch:
        info = lookup_audio(title, year, podcast=(item_type == "podcast"))
        if info:
            for field in ("external_id", "year", "rating", "summary", "tags", "meta", "url"):
                if info.get(field) not in (None, "", []) and enriched.get(field) in (None, "", []):
                    enriched[field] = info[field]
            image_url = info.get("image_url") or ""
            if image_url:
                try:
                    rel, aspect = download_and_save_thumbnail(item_id, image_url)
                    return rel, "preview", str(info.get("source") or "audio-api"), aspect, enriched
                except Exception as exc:
                    warnings.append(f"Audio artwork download from {info.get('source')} failed ({exc}); using fallback SVG.")

    # 5. Preserve an existing real cover image on refresh failure; only use fallback SVG when empty or already fallback.
    if _has_real_existing_thumbnail(existing_thumbnail):
        assert existing_thumbnail is not None
        warnings.append("Kept existing cover image because refresh could not fetch a new image.")
        return (
            str(existing_thumbnail["thumbnail"]),
            str(existing_thumbnail.get("thumbnail_kind") or ("poster" if item_type in MEDIA_TYPES else "preview")),
            str(existing_thumbnail.get("thumbnail_source") or "existing"),
            str(existing_thumbnail.get("aspect") or ("portrait" if item_type in MEDIA_TYPES else "landscape")),
            enriched,
        )

    # 6. Clean local SVG fallback (never broken, upgradeable later via refresh-thumbnails)
    if item_type in MEDIA_TYPES:
        svg = render_poster_fallback_svg(
            item_id,
            title,
            item_type,
            enriched.get("year") or year,
            tags or enriched.get("tags") or [],
            meta or enriched.get("meta") or "",
        )
        rel, aspect = save_thumbnail_bytes(item_id, svg, "image/svg+xml")
        warnings.append("Saved fallback SVG poster; run 'refresh-thumbnails' online or supply --thumbnail.")
        return rel, "poster", "fallback-svg", aspect, enriched

    preview_title = title
    if enriched.get("page_title") and url and normalize_title_key(title) == normalize_title_key(_title_from_url_fallback(url)):
        preview_title = enriched["page_title"]

    svg = render_preview_fallback_svg(
        item_id,
        preview_title,
        extract_domain(url),
        folder,
        summary or enriched.get("summary") or "",
        tags,
    )
    rel, aspect = save_thumbnail_bytes(item_id, svg, "image/svg+xml")
    warnings.append("Saved fallback SVG preview; run 'refresh-thumbnails' or supply --thumbnail.")
    return rel, "preview", "fallback-svg", aspect, enriched


# ---------------------------------------------------------------------------
# Subcommands
# ---------------------------------------------------------------------------

def _load_diagram_spec_arg(raw_path: Optional[str], raw_json: Optional[str]) -> Optional[Dict[str, Any]]:
    if raw_path and raw_json:
        raise CatalogError("Pass either --diagram-spec or --diagram-json, not both.")
    if raw_path:
        path = Path(raw_path).expanduser()
        if not path.exists():
            raise CatalogError(f"Diagram spec file not found: {raw_path}")
        try:
            spec = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise CatalogError(f"Invalid JSON in {raw_path}: {exc}") from exc
    elif raw_json:
        try:
            spec = json.loads(raw_json)
        except json.JSONDecodeError as exc:
            raise CatalogError(f"Invalid JSON in --diagram-json: {exc}") from exc
    else:
        return None
    if not isinstance(spec, dict):
        raise CatalogError("Diagram spec must be a JSON object.")
    return spec


def _parse_stack(raw_stack: Optional[Sequence[str]]) -> List[str]:
    if not raw_stack:
        return []
    out: List[str] = []
    seen = set()
    for chunk in raw_stack:
        for piece in re.split(r"[,/+]|\bwith\b|\band\b", str(chunk), flags=re.I):
            val = re.sub(r"\s+", " ", piece.strip(" .;-"))
            if not val:
                continue
            if len(val) > 16:
                words = val.split()
                acc = []
                for w in words:
                    if len(" ".join(acc + [w])) <= 16:
                        acc.append(w)
                    else:
                        break
                val = " ".join(acc) if acc else val[:16]
            if val and val.lower() not in seen:
                seen.add(val.lower())
                out.append(val)
    return out[:4]


def _print_ambiguous(target: str, matches: List[Dict[str, Any]]) -> int:
    print(
        json.dumps(
            {
                "status": "ambiguous",
                "target": target,
                "message": "Multiple entries matched. Re-run using the exact 'id' (or add --match-year / --match-folder).",
                "matches": [_compact_match(m) for m in matches],
            },
            indent=2,
        )
    )
    return 2


def cmd_add(args: argparse.Namespace) -> int:
    ensure_catalog_files()
    warnings: List[str] = []

    raw_url = (args.url or "").strip()
    display_url, norm_url = normalize_url(raw_url) if raw_url else ("", "")

    raw_type = args.type or (None if args.folder else _infer_type_from_url(display_url))
    item_type = normalize_type(raw_type, args.folder)
    folder, folder_warnings = normalize_folder(args.folder, item_type, allow_new_root=args.allow_new_root)
    warnings.extend(folder_warnings)

    title = re.sub(r"\s+", " ", (args.title or "").strip())
    if not title and not display_url:
        raise CatalogError("Provide --title (or --url so the title can be fetched automatically).")

    status = normalize_status(args.status, folder, item_type)
    tags = parse_tags(args.tags)
    stack = _parse_stack(args.stack)
    year = args.year
    if year is not None and not (1880 <= year <= 2100):
        raise CatalogError(f"Invalid --year '{year}'. Expected 1880..2100.")
    rating = args.rating
    if rating is not None and not (0.0 <= rating <= 10.0):
        raise CatalogError(f"Invalid --rating '{rating}'. Expected 0..10.")

    diagram_spec = _load_diagram_spec_arg(args.diagram_spec, args.diagram_json)
    nsfw = args.nsfw if args.nsfw is not None else is_nsfw_folder(folder)

    catalog = load_catalog()
    items: List[Dict[str, Any]] = catalog["items"]

    explicit_ext_id = f"mal:{args.mal_id}" if args.mal_id else (args.external_id or "")
    existing = find_existing_item(
        items,
        explicit_id=args.id,
        external_id=explicit_ext_id,
        normalized_url=norm_url,
        title=title,
        item_type=item_type,
        year=year,
    )

    if existing:
        item_id = existing["id"]
        before = json.dumps(existing, sort_keys=True, ensure_ascii=False)
        changed_fields: List[str] = []

        if args.move and existing.get("folder") != folder:
            existing["folder"] = folder
            changed_fields.append("folder")
        elif args.folder and existing.get("folder") != folder:
            warnings.append(
                f"Entry already exists in '{existing['folder']}'; kept existing folder. Pass --move to relocate to '{folder}'."
            )

        def _maybe_update(field: str, value: Any, *, only_if_empty: bool = False) -> None:
            if value is None or value == "":
                return
            if only_if_empty and existing.get(field) not in (None, "", []):
                return
            if existing.get(field) != value:
                existing[field] = value
                changed_fields.append(field)

        if title and existing.get("title") != title and args.force_title:
            _maybe_update("title", title)
        if args.type:
            _maybe_update("type", item_type)
        if args.status:
            status_dt = getattr(args, "status_date", None) or getattr(args, "date", None)
            if record_status_change(existing, status, at=status_dt, note=getattr(args, "status_note", "") or ""):
                changed_fields.append("status")
        elif getattr(args, "status_date", None) or getattr(args, "date", None):
            status_dt = getattr(args, "status_date", None) or getattr(args, "date", None)
            if record_status_change(existing, existing.get("status") or status, at=status_dt, note=getattr(args, "status_note", "") or ""):
                changed_fields.append("status_history")
        if display_url and not existing.get("url"):
            _maybe_update("url", display_url)
            _maybe_update("normalized_url", norm_url)
            _maybe_update("domain", extract_domain(display_url))
        elif display_url and existing.get("normalized_url") != norm_url:
            _maybe_update("url", display_url)
            _maybe_update("normalized_url", norm_url)
            _maybe_update("domain", extract_domain(display_url))
        if explicit_ext_id:
            _maybe_update("external_id", explicit_ext_id)
        if year is not None:
            _maybe_update("year", year)
        if rating is not None:
            _maybe_update("rating", round(rating, 1))
        if args.meta:
            _maybe_update("meta", args.meta.strip())
        if args.summary:
            _maybe_update("summary", args.summary.strip())
        if args.notes:
            _maybe_update("notes", args.notes.strip())
        if args.nsfw is not None:
            _maybe_update("nsfw", bool(args.nsfw))
            if not args.dry_run and sync_item_thumbnail_location(existing):
                changed_fields.append("thumbnail")
        if getattr(args, "browser", None) is not None:
            _maybe_update("browser", normalize_browser(args.browser))
        if getattr(args, "url_label", None) is not None:
            _maybe_update("url_label", str(args.url_label).strip())
        if tags:
            merged = list(existing.get("tags") or [])
            seen = set(merged)
            for t in tags:
                if t not in seen:
                    merged.append(t)
                    seen.add(t)
            if merged != existing.get("tags"):
                existing["tags"] = merged
                changed_fields.append("tags")

        thumb_missing = not (existing.get("thumbnail") and resolve_storage_path(existing["thumbnail"]).exists())
        candidate_diagram_spec = diagram_spec
        if not candidate_diagram_spec and (args.flow or stack) and (existing.get("type") == "app" or item_type == "app"):
            candidate_diagram_spec = build_default_diagram_spec(
                existing["title"],
                existing.get("summary") or args.summary or "",
                args.flow,
                existing.get("tags") or [],
                stack=stack or None,
            )
        diagram_changed = bool(
            candidate_diagram_spec
            and (existing.get("type") == "app" or item_type == "app")
            and candidate_diagram_spec != existing.get("diagram_spec")
        )
        need_thumb = args.refresh_thumbnail or bool(args.thumbnail) or thumb_missing or diagram_changed

        if need_thumb and not args.dry_run:
            rel, kind, source, aspect, enriched = resolve_thumbnail(
                item_id=item_id,
                title=existing["title"],
                item_type=existing["type"],
                folder=existing["folder"],
                url=existing.get("url") or display_url,
                year=existing.get("year"),
                summary=existing.get("summary") or "",
                meta=existing.get("meta") or "",
                tags=existing.get("tags") or [],
                thumbnail_arg=args.thumbnail,
                diagram_spec=candidate_diagram_spec or existing.get("diagram_spec"),
                flow=args.flow,
                stack=stack or None,
                mal_id=args.mal_id,
                no_fetch=args.no_fetch,
                screenshot=args.screenshot,
                warnings=warnings,
                existing_thumbnail=existing,
            )
            thumb_changed = (
                rel != existing.get("thumbnail")
                or source != existing.get("thumbnail_source")
            )
            existing["thumbnail"] = rel
            existing["thumbnail_kind"] = kind
            existing["thumbnail_source"] = source
            existing["aspect"] = aspect
            if thumb_changed:
                changed_fields.append("thumbnail")
            if kind == "splash":
                existing["diagram_spec"] = None
            elif enriched.get("diagram_spec"):
                existing["diagram_spec"] = enriched["diagram_spec"]
            for field in ("external_id", "year", "rating", "likes", "summary", "meta", "url"):
                if enriched.get(field) not in (None, "") and existing.get(field) in (None, ""):
                    existing[field] = enriched[field]
                    if field == "url":
                        _, nurl = normalize_url(enriched["url"])
                        existing["normalized_url"] = nurl
                        existing["domain"] = extract_domain(enriched["url"])
            if enriched.get("tags"):
                merged_ex_tags = list(existing.get("tags") or [])
                seen_ex = set(merged_ex_tags)
                for t in enriched["tags"]:
                    tc = normalize_tag_value(t)
                    if tc and tc not in seen_ex and len(merged_ex_tags) < 8:
                        merged_ex_tags.append(tc)
                        seen_ex.add(tc)
                if merged_ex_tags != list(existing.get("tags") or []):
                    existing["tags"] = merged_ex_tags
                    changed_fields.append("tags")
            if merge_fetched_progress(existing, enriched):
                changed_fields.append("progress")

        after = json.dumps(existing, sort_keys=True, ensure_ascii=False)
        if before == after and not need_thumb:
            print(
                json.dumps(
                    {
                        "ok": True,
                        "status": "unchanged",
                        "id": item_id,
                        "title": existing["title"],
                        "folder": existing["folder"],
                        "type": existing["type"],
                        "thumbnail": existing.get("thumbnail", ""),
                        "thumbnail_source": existing.get("thumbnail_source", ""),
                        "item_count": len(items),
                        "warnings": warnings,
                    },
                    indent=2,
                )
            )
            return 0

        existing["updated_at"] = now_iso()
        if not args.dry_run:
            save_catalog(items)
        print(
            json.dumps(
                {
                    "ok": True,
                    "status": "updated",
                    "id": item_id,
                    "title": existing["title"],
                    "folder": existing["folder"],
                    "type": existing["type"],
                    "changed": changed_fields,
                    "thumbnail": existing.get("thumbnail", ""),
                    "thumbnail_source": existing.get("thumbnail_source", ""),
                    "item_count": len(items),
                    "warnings": warnings,
                    "dry_run": bool(args.dry_run),
                },
                indent=2,
            )
        )
        return 0

    # Auto-derive title from URL when omitted
    provisional_title = title or _title_from_url_fallback(display_url)
    item_id = args.id or compute_item_id(
        provisional_title,
        item_type,
        normalized_url=norm_url,
        external_id=explicit_ext_id,
        year=year,
    )
    if any(it.get("id") == item_id for it in items):
        extra = hashlib.sha1(f"{provisional_title}:{folder}:{item_type}:{len(items)}".encode("utf-8")).hexdigest()[:4]
        item_id = f"{item_id}-{extra}"

    if args.dry_run:
        print(
            json.dumps(
                {
                    "ok": True,
                    "status": "would-create",
                    "id": item_id,
                    "title": provisional_title,
                    "folder": folder,
                    "type": item_type,
                    "status_label": status,
                    "url": display_url,
                    "nsfw": bool(nsfw),
                    "warnings": warnings,
                },
                indent=2,
            )
        )
        return 0

    rel, kind, source, aspect, enriched = resolve_thumbnail(
        item_id=item_id,
        title=provisional_title,
        item_type=item_type,
        folder=folder,
        url=display_url,
        year=year,
        summary=args.summary or "",
        meta=args.meta or "",
        tags=tags,
        thumbnail_arg=args.thumbnail,
        diagram_spec=diagram_spec,
        flow=args.flow,
        stack=stack or None,
        mal_id=args.mal_id,
        no_fetch=args.no_fetch,
        screenshot=args.screenshot,
        warnings=warnings,
    )

    final_title = title or re.sub(r"\s+", " ", (enriched.get("page_title") or "").strip()) or provisional_title
    final_url = display_url or enriched.get("url") or ""
    final_norm_url = norm_url
    if not final_norm_url and final_url:
        try:
            final_url, final_norm_url = normalize_url(final_url)
        except CatalogError:
            final_url, final_norm_url = "", ""

    merged_tags = list(tags)
    for t in enriched.get("tags") or []:
        t_clean = normalize_tag_value(t)
        if t_clean and t_clean not in merged_tags:
            merged_tags.append(t_clean)
    if not merged_tags:
        merged_tags = enrich_tags_for_item(
            title=final_title,
            item_type=item_type,
            summary=(args.summary or enriched.get("summary") or "").strip(),
            meta=(args.meta or enriched.get("meta") or "").strip(),
            year=year if year is not None else enriched.get("year"),
            existing_tags=merged_tags,
            lookup_online=not bool(getattr(args, "no_fetch", False)),
        )

    # Check whether enriched external_id / normalized_url matches an already existing entry!
    final_ext_id = explicit_ext_id or enriched.get("external_id") or ""
    dup_existing = find_existing_item(
        items,
        external_id=final_ext_id,
        normalized_url=final_norm_url,
    )
    if dup_existing:
        remove_old_item_thumbnails(item_id)
        warnings.append(
            f"Resolved to existing entry '{dup_existing['id']}' ({dup_existing['title']}) in '{dup_existing['folder']}'; skipped duplicate."
        )
        print(
            json.dumps(
                {
                    "ok": True,
                    "status": "unchanged",
                    "id": dup_existing["id"],
                    "title": dup_existing["title"],
                    "folder": dup_existing["folder"],
                    "type": dup_existing["type"],
                    "thumbnail": dup_existing.get("thumbnail", ""),
                    "thumbnail_source": dup_existing.get("thumbnail_source", ""),
                    "item_count": len(items),
                    "warnings": warnings,
                },
                indent=2,
            )
        )
        return 0

    ts = now_iso()
    added_ts = parse_flexible_date(getattr(args, "added_at", None) or getattr(args, "date", None)) if (getattr(args, "added_at", None) or getattr(args, "date", None)) else ts
    status_ts = parse_flexible_date(getattr(args, "status_date", None) or getattr(args, "date", None)) if (getattr(args, "status_date", None) or getattr(args, "date", None)) else added_ts
    raw_summary = (args.summary or enriched.get("summary") or "").strip()
    final_summary = raw_summary if (args.summary or enriched.get("preserve_summary")) else clean_summary(raw_summary, max_len=320)
    init_hist: List[Dict[str, str]] = [{"status": status, "at": status_ts}]
    if getattr(args, "status_note", None):
        init_hist[0]["note"] = str(args.status_note).strip()

    record: Dict[str, Any] = {
        "id": item_id,
        "title": final_title,
        "type": item_type,
        "folder": folder,
        "status": status,
        "status_updated_at": status_ts,
        "status_history": init_hist,
        "url": final_url,
        "normalized_url": final_norm_url,
        "external_id": final_ext_id,
        "year": year if year is not None else enriched.get("year"),
        "rating": round(rating, 1) if rating is not None else enriched.get("rating"),
        "likes": int(enriched["likes"]) if enriched.get("likes") not in (None, "", 0) else None,
        "meta": (args.meta or enriched.get("meta") or "").strip(),
        "summary": final_summary,
        "notes": (args.notes or "").strip(),
        "tags": merged_tags[:8],
        "nsfw": bool(nsfw),
        "browser": normalize_browser(getattr(args, "browser", None)),
        "url_label": str(getattr(args, "url_label", None) or "").strip(),
        "thumbnail": rel,
        "thumbnail_kind": kind,
        "thumbnail_source": source,
        "aspect": aspect,
        "domain": extract_domain(final_url),
        "diagram_spec": enriched.get("diagram_spec"),
        "progress": None,
        "added_at": added_ts,
        "updated_at": ts,
    }
    merge_fetched_progress(record, enriched)
    items.append(record)
    if not args.dry_run:
        sync_item_thumbnail_location(record)
    _auto_group_franchise(items, record, args.franchise, warnings)
    save_catalog(items)
    print(
        json.dumps(
            {
                "ok": True,
                "status": "created",
                "id": record["id"],
                "title": record["title"],
                "folder": record["folder"],
                "type": record["type"],
                "thumbnail": record["thumbnail"],
                "thumbnail_source": record["thumbnail_source"],
                "aspect": record["aspect"],
                "item_count": len(items),
                "warnings": warnings,
            },
            indent=2,
        )
    )
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    ensure_catalog_files()
    items = load_catalog()["items"]
    if args.folder:
        prefix = args.folder.strip("/").lower()
        items = [
            it for it in items
            if it["folder"].lower() == prefix or it["folder"].lower().startswith(prefix + "/")
        ]
    if args.type:
        t = normalize_type(args.type)
        items = [it for it in items if it.get("type") == t]
    if args.status:
        s = STATUS_ALIASES.get(args.status.lower(), args.status.lower())
        items = [it for it in items if it.get("status") == s]
    if args.tag:
        tag = args.tag.lower().lstrip("#")
        items = [it for it in items if tag in [x.lower() for x in (it.get("tags") or [])]]
    if args.query:
        q = args.query.lower()
        items = [
            it for it in items
            if q in (it.get("title", "") + " " + it.get("summary", "") + " " + it.get("notes", "") + " " + it.get("folder", "") + " " + it.get("url", "")).lower()
        ]
    if args.json:
        print(json.dumps(items, ensure_ascii=False, indent=2))
        return 0
    if not items:
        print("No matching entries.")
        return 0
    for it in items:
        yr = f" ({it['year']})" if it.get("year") else ""
        print(f"{it['id']}  [{it['folder']}]  {it['title']}{yr}  ({it['type']}, {it['thumbnail_source']})")
    return 0


def cmd_tree(_args: argparse.Namespace) -> int:
    ensure_catalog_files()
    items = load_catalog()["items"]
    if not items:
        print("(empty catalog — no folders yet)")
        return 0
    counts: Dict[str, int] = {}
    for it in items:
        counts[it["folder"]] = counts.get(it["folder"], 0) + 1
    tree: Dict[str, Any] = {}
    for folder, count in sorted(counts.items()):
        node = tree
        for part in folder.split("/"):
            node = node.setdefault(part, {"__children__": {}, "__direct__": 0})
            prev = node
            node = node["__children__"]
        prev["__direct__"] = count

    def _print_node(children: Dict[str, Any], indent: str = "") -> None:
        for name in sorted(children.keys()):
            entry = children[name]
            sub = entry["__children__"]
            # Compress single-child empty intermediate folders
            label_parts = [name]
            while entry["__direct__"] == 0 and len(sub) == 1:
                only_name = next(iter(sub.keys()))
                label_parts.append(only_name)
                entry = sub[only_name]
                sub = entry["__children__"]
            total = _count_total(entry)
            direct_note = f" ({entry['__direct__']} direct)" if sub and entry["__direct__"] > 0 else ""
            print(f"{indent}{' / '.join(label_parts)}/  — {total} item(s){direct_note}")
            _print_node(sub, indent + "  ")

    def _count_total(entry: Dict[str, Any]) -> int:
        return entry["__direct__"] + sum(_count_total(c) for c in entry["__children__"].values())

    _print_node(tree)
    return 0


def cmd_edit(args: argparse.Namespace) -> int:
    ensure_catalog_files()
    items = load_catalog()["items"]
    match, ambiguous = resolve_target(items, args.target, year=args.match_year, folder=args.match_folder)
    if ambiguous:
        return _print_ambiguous(args.target, ambiguous)
    if not match:
        print(json.dumps({"ok": False, "status": "not-found", "target": args.target}, indent=2))
        return 1

    warnings: List[str] = []
    before = json.dumps(match, sort_keys=True, ensure_ascii=False)
    changed: List[str] = []

    def _set(field: str, val: Any) -> None:
        if match.get(field) != val:
            match[field] = val
            changed.append(field)

    if args.title is not None:
        new_title = re.sub(r"\s+", " ", args.title.strip())
        if not new_title:
            raise CatalogError("--title cannot be empty.")
        _set("title", new_title)

    if args.type is not None:
        _set("type", normalize_type(args.type, match.get("folder")))
        if match.get("type") == "place" and match.get("status") == "rented":
            sync_status_history(match)
            if "status" not in changed:
                changed.append("status")

    if args.folder is not None:
        new_folder, f_warnings = normalize_folder(args.folder, match["type"], allow_new_root=args.allow_new_root)
        warnings.extend(f_warnings)
        old_folder = match.get("folder")
        if new_folder != old_folder:
            _set("folder", new_folder)
            if args.nsfw is None:
                _set("nsfw", is_nsfw_folder(new_folder))

    if args.status is not None or getattr(args, "status_date", None) or getattr(args, "status_note", None):
        target_status = normalize_status(args.status, match["folder"], match["type"]) if args.status is not None else (match.get("status") or "wishlisted")
        st_date = getattr(args, "status_date", None)
        st_note = getattr(args, "status_note", None) or ""
        if record_status_change(match, target_status, at=st_date, note=st_note):
            changed.append("status")

    if getattr(args, "added_at", None):
        _set("added_at", parse_flexible_date(args.added_at))

    if args.clear_year:
        _set("year", None)
    elif args.year is not None:
        if not (1880 <= args.year <= 2100):
            raise CatalogError(f"Invalid --year '{args.year}'. Expected 1880..2100.")
        _set("year", args.year)

    if args.clear_rating:
        _set("rating", None)
    elif args.rating is not None:
        if not (0.0 <= args.rating <= 10.0):
            raise CatalogError(f"Invalid --rating '{args.rating}'. Expected 0..10.")
        _set("rating", round(args.rating, 1))

    if args.url is not None:
        if args.url.strip() == "":
            _set("url", "")
            _set("normalized_url", "")
            _set("domain", "")
        else:
            disp, norm = normalize_url(args.url)
            clash = next((it for it in items if it["id"] != match["id"] and not is_trashed(it) and it.get("normalized_url") == norm), None)
            if clash:
                raise CatalogError(f"URL already belongs to '{clash['id']}' ({clash['title']}).")
            _set("url", disp)
            _set("normalized_url", norm)
            _set("domain", extract_domain(disp))

    if args.meta is not None:
        _set("meta", args.meta.strip())
    if args.clear_summary:
        _set("summary", "")
    elif args.summary is not None:
        _set("summary", args.summary.strip())
    if args.clear_notes:
        _set("notes", "")
    elif args.notes is not None:
        _set("notes", args.notes.strip())
    if args.nsfw is not None:
        _set("nsfw", bool(args.nsfw))
    if getattr(args, "clear_browser", False):
        _set("browser", "")
    elif getattr(args, "browser", None) is not None:
        _set("browser", normalize_browser(args.browser))
    if getattr(args, "clear_url_label", False):
        _set("url_label", "")
    elif getattr(args, "url_label", None) is not None:
        _set("url_label", str(args.url_label).strip())
    if args.mal_id:
        _set("external_id", f"mal:{args.mal_id}")
    elif args.external_id is not None:
        _set("external_id", args.external_id.strip())

    # Tags: replace / add / remove
    cur_tags = list(match.get("tags") or [])
    if args.tags is not None:
        cur_tags = parse_tags(args.tags)
    if args.add_tags:
        seen = set(cur_tags)
        for t in parse_tags(args.add_tags):
            if t not in seen:
                cur_tags.append(t)
                seen.add(t)
    if args.remove_tags:
        drop = set(parse_tags(args.remove_tags))
        cur_tags = [t for t in cur_tags if t not in drop]
    if cur_tags != (match.get("tags") or []):
        _set("tags", cur_tags[:12])

    diagram_spec = _load_diagram_spec_arg(args.diagram_spec, args.diagram_json)
    stack = _parse_stack(args.stack)
    candidate_spec = diagram_spec
    if not candidate_spec and (args.flow or stack) and match.get("type") == "app":
        candidate_spec = build_default_diagram_spec(
            match["title"],
            match.get("summary") or "",
            args.flow,
            match.get("tags") or [],
            stack=stack or None,
        )
    diagram_changed = bool(candidate_spec and match.get("type") == "app" and candidate_spec != match.get("diagram_spec"))
    need_thumb = bool(args.thumbnail or args.refresh_thumbnail or diagram_changed)

    if need_thumb and not args.dry_run:
        mal_id = args.mal_id or (match["external_id"].split(":", 1)[1] if match.get("external_id", "").startswith("mal:") else None)
        rel, kind, source, aspect, enriched = resolve_thumbnail(
            item_id=match["id"],
            title=match["title"],
            item_type=match["type"],
            folder=match["folder"],
            url=match.get("url") or "",
            year=match.get("year"),
            summary=match.get("summary") or "",
            meta=match.get("meta") or "",
            tags=match.get("tags") or [],
            thumbnail_arg=args.thumbnail,
            diagram_spec=candidate_spec or match.get("diagram_spec"),
            flow=args.flow,
            stack=stack or None,
            mal_id=mal_id,
            no_fetch=args.no_fetch,
            screenshot=args.screenshot,
            warnings=warnings,
            existing_thumbnail=match,
        )
        thumb_changed = rel != match.get("thumbnail") or source != match.get("thumbnail_source")
        match["thumbnail"] = rel
        match["thumbnail_kind"] = kind
        match["thumbnail_source"] = source
        match["aspect"] = aspect
        if thumb_changed:
            changed.append("thumbnail")
        if kind == "splash":
            match["diagram_spec"] = None
        elif enriched.get("diagram_spec"):
            match["diagram_spec"] = enriched["diagram_spec"]
        for field in ("external_id", "year", "rating", "likes", "summary", "meta"):
            if enriched.get(field) not in (None, "") and match.get(field) in (None, ""):
                match[field] = enriched[field]
                if field not in changed:
                    changed.append(field)
        if enriched.get("tags"):
            merged_ed_tags = list(match.get("tags") or [])
            seen_ed = set(merged_ed_tags)
            for t in enriched["tags"]:
                tc = normalize_tag_value(t)
                if tc and tc not in seen_ed and len(merged_ed_tags) < 8:
                    merged_ed_tags.append(tc)
                    seen_ed.add(tc)
            if merged_ed_tags != list(match.get("tags") or []):
                match["tags"] = merged_ed_tags
                if "tags" not in changed:
                    changed.append("tags")

    if not args.dry_run and sync_item_thumbnail_location(match):
        if "thumbnail" not in changed:
            changed.append("thumbnail")

    if args.franchise:
        _auto_group_franchise(items, match, args.franchise, warnings)
        if "folder" not in changed and json.dumps(match, sort_keys=True, ensure_ascii=False) != before:
            changed.append("folder")

    collapsed = _collapse_single_anime_subfolders(items) if not args.dry_run and "folder" in changed else []
    after = json.dumps(match, sort_keys=True, ensure_ascii=False)
    if before == after and not need_thumb and not collapsed:
        print(
            json.dumps(
                {
                    "ok": True,
                    "status": "unchanged",
                    "id": match["id"],
                    "title": match["title"],
                    "folder": match["folder"],
                    "thumbnail": match.get("thumbnail", ""),
                    "thumbnail_source": match.get("thumbnail_source", ""),
                    "item_count": len(items),
                    "warnings": warnings,
                },
                indent=2,
            )
        )
        return 0

    match["updated_at"] = now_iso()
    if not args.dry_run:
        push_undo_snapshot(f"Edit '{match['title']}'", load_catalog()["items"])
        save_catalog(items)
    print(
        json.dumps(
            {
                "ok": True,
                "status": "updated",
                "id": match["id"],
                "title": match["title"],
                "folder": match["folder"],
                "changed": changed,
                "collapsed": collapsed,
                "thumbnail": match.get("thumbnail", ""),
                "thumbnail_source": match.get("thumbnail_source", ""),
                "item_count": len(items),
                "warnings": warnings,
                "dry_run": bool(args.dry_run),
            },
            indent=2,
        )
    )
    return 0


def cmd_preview(args: argparse.Namespace) -> int:
    """Read-only lookup showing metadata & thumbnail URL without modifying the catalog."""
    raw_url = (args.url or "").strip()
    if raw_url:
        disp, norm = normalize_url(raw_url)
        info = fetch_page_preview(disp)
        print(json.dumps({"ok": True, "url": disp, "normalized_url": norm, "inferred_type": _infer_type_from_url(disp), "preview": info}, indent=2))
        return 0
    if not args.title:
        raise CatalogError("Provide --url or --title.")
    item_type = normalize_type(args.type or "movie")
    if item_type in {"anime", "anime-movie"}:
        info = lookup_anime(args.title, args.year, anime_movie=(item_type == "anime-movie"), mal_id=args.mal_id)
    elif item_type == "series":
        info = lookup_series(args.title, args.year)
    elif item_type == "book":
        info = lookup_book(args.title, args.year)
    else:
        info = lookup_movie(args.title, args.year)
    print(json.dumps({"ok": bool(info), "title": args.title, "type": item_type, "preview": info}, indent=2))
    return 0


def cmd_get(args: argparse.Namespace) -> int:
    ensure_catalog_files()
    items = load_catalog()["items"]
    match, ambiguous = resolve_target(items, args.id, year=args.year, folder=args.folder)
    if ambiguous:
        return _print_ambiguous(args.id, ambiguous)
    if not match:
        raise CatalogError(f"Entry not found: {args.id}")
    print(json.dumps(match, ensure_ascii=False, indent=2))
    return 0


def cmd_move(args: argparse.Namespace) -> int:
    ensure_catalog_files()
    catalog = load_catalog()
    items = catalog["items"]
    moved: List[Dict[str, Any]] = []
    warnings: List[str] = []

    if args.from_folder:
        src = args.from_folder.strip("/").lower()
        target_folder, warnings = normalize_folder(args.folder, "link", allow_new_root=args.allow_new_root)
        for it in items:
            if it["folder"].lower() == src or it["folder"].lower().startswith(src + "/"):
                suffix = it["folder"][len(src) :].lstrip("/")
                new_f = f"{target_folder}/{suffix}" if suffix else target_folder
                if it["folder"] != new_f:
                    it["folder"] = new_f
                    it["nsfw"] = is_nsfw_folder(new_f)
                    sync_item_thumbnail_location(it)
                    it["updated_at"] = now_iso()
                    moved.append({"id": it["id"], "title": it["title"], "folder": new_f})
    else:
        if not args.id:
            raise CatalogError("Provide an entry id/title/URL or --from-folder.")
        match, ambiguous = resolve_target(items, args.id)
        if ambiguous:
            return _print_ambiguous(args.id, ambiguous)
        if not match:
            raise CatalogError(f"Entry not found: {args.id}")
        target_folder, warnings = normalize_folder(args.folder, match["type"], allow_new_root=args.allow_new_root)
        if match["folder"] != target_folder:
            match["folder"] = target_folder
            match["nsfw"] = is_nsfw_folder(target_folder)
            sync_item_thumbnail_location(match)
            match["updated_at"] = now_iso()
            moved.append({"id": match["id"], "title": match["title"], "folder": target_folder})

    collapsed = _collapse_single_anime_subfolders(items) if moved else []
    if moved or collapsed:
        save_catalog(items)
    print(
        json.dumps(
            {
                "ok": True,
                "status": "updated" if (moved or collapsed) else "unchanged",
                "moved": moved,
                "collapsed": collapsed,
                "item_count": len(items),
                "warnings": warnings,
            },
            indent=2,
        )
    )
    return 0


def cmd_remove(args: argparse.Namespace) -> int:
    ensure_catalog_files()
    items = load_catalog()["items"]
    match, ambiguous = resolve_target(items, args.id, year=args.year, folder=args.folder)
    if ambiguous:
        return _print_ambiguous(args.id, ambiguous)
    if not match:
        print(json.dumps({"ok": bool(args.ignore_missing), "status": "not-found", "target": args.id, "item_count": len(items)}, indent=2))
        return 0 if args.ignore_missing else 1

    target_id = match["id"]
    if args.dry_run:
        print(json.dumps({"ok": True, "status": "would-remove", "id": target_id, "title": match["title"], "folder": match["folder"]}, indent=2))
        return 0

    items_before = load_catalog()["items"]
    removed_thumb = match.get("thumbnail") or ""
    push_undo_snapshot(f"Remove '{match['title']}'", items_before, backup_thumbs=[removed_thumb] if removed_thumb else None)
    kept = [it for it in items if it["id"] != target_id]
    thumb = removed_thumb
    if thumb and not thumb.startswith(("http://", "https://")):
        thumb_path = resolve_storage_path(thumb)
        if thumb_path.exists() and THUMBNAILS_DIR.resolve() in thumb_path.parents:
            thumb_path.unlink()
    remove_old_item_thumbnails(target_id)
    collapsed = [] if args.keep_empty_parent else _collapse_single_anime_subfolders(kept)
    save_catalog(kept)
    print(
        json.dumps(
            {
                "ok": True,
                "status": "removed",
                "id": target_id,
                "title": match["title"],
                "folder": match["folder"],
                "collapsed": collapsed,
                "item_count": len(kept),
            },
            indent=2,
        )
    )
    return 0


def cmd_refresh(args: argparse.Namespace) -> int:
    """Refresh latest ratings, episode counts, airing status, summaries, and
    optionally thumbnails for all items or a selected subset.
    Preserves personal notes, status, folder, franchise, and custom URLs.
    """
    ensure_catalog_files()
    items = load_catalog()["items"]

    selected: List[Dict[str, Any]] = []
    if getattr(args, "ids", None):
        want_ids = set(x.strip() for x in args.ids if x.strip())
        selected = [it for it in items if it.get("id") in want_ids]
    elif args.target:
        match, ambiguous = resolve_target(items, args.target, year=args.year, folder=args.folder)
        if ambiguous:
            return _print_ambiguous(args.target, ambiguous)
        if not match:
            raise CatalogError(f"Entry not found: {args.target}")
        selected = [match]
    else:
        for it in items:
            if args.folder:
                prefix = args.folder.strip("/").lower()
                if not (it["folder"].lower() == prefix or it["folder"].lower().startswith(prefix + "/")):
                    continue
            if args.type:
                if it.get("type") != normalize_type(args.type):
                    continue
            if args.status:
                s = STATUS_ALIASES.get(args.status.lower(), args.status.lower())
                if it.get("status") != s:
                    continue
            if args.stale_days is not None:
                upd = it.get("updated_at") or it.get("added_at") or ""
                if upd:
                    try:
                        age = (datetime.now().astimezone() - datetime.fromisoformat(upd)).total_seconds() / 86400.0
                        if age < args.stale_days:
                            continue
                    except ValueError:
                        pass
            selected.append(it)

    updated: List[Dict[str, Any]] = []
    unchanged = 0
    skipped = 0
    warnings_all: List[str] = []

    for it in selected:
        item_type = it.get("type") or "link"
        if item_type == "app" and not args.thumbnails:
            skipped += 1
            continue

        warnings: List[str] = []
        changes: Dict[str, Dict[str, Any]] = {}

        def _apply_change(field: str, new_val: Any) -> None:
            if new_val in (None, "", []):
                return
            old_val = it.get(field)
            if old_val != new_val:
                changes[field] = {"from": old_val, "to": new_val}
                if not args.dry_run:
                    it[field] = new_val

        enriched: Dict[str, Any] = {}
        thumb_missing = not (it.get("thumbnail") and resolve_storage_path(it["thumbnail"]).exists())
        want_thumb = bool(args.thumbnails or it.get("thumbnail_source") == "fallback-svg" or thumb_missing)
        mal_id = it["external_id"].split(":", 1)[1] if it.get("external_id", "").startswith("mal:") else None

        if item_type == "app":
            if want_thumb and not args.dry_run:
                old_thumb = it.get("thumbnail")
                svg_bytes, _ = render_app_splash_svg(it["title"])
                rel, aspect = save_thumbnail_bytes(it["id"], svg_bytes, "image/svg+xml")
                it["thumbnail"] = rel
                it["thumbnail_kind"] = "splash"
                it["thumbnail_source"] = "splash-screen"
                it["diagram_spec"] = None
                it["aspect"] = aspect
                changes["thumbnail"] = {"from": old_thumb, "to": rel}
        elif item_type in MEDIA_TYPES:
            info = None
            if item_type in {"anime", "anime-movie"}:
                info = lookup_anime(it["title"], it.get("year"), anime_movie=(item_type == "anime-movie"), mal_id=mal_id)
            elif item_type == "series":
                info = lookup_series(it["title"], it.get("year"))
            elif item_type == "movie":
                info = lookup_movie(it["title"], it.get("year"))
            elif item_type == "book":
                info = lookup_book(it["title"], it.get("year"), author=(it.get("meta") or "").split("·")[0].strip())

            if not info:
                warnings.append("No online metadata match found.")
            else:
                enriched = info
                for field in ("rating", "meta", "summary", "year", "external_id"):
                    val = info.get(field)
                    if field == "external_id" and it.get("external_id"):
                        continue
                    if field == "summary" and val:
                        cur_sum = str(it.get("summary") or "")
                        val = clean_summary(str(val), max_len=320)
                        if cur_sum and not needs_summary_briefing(cur_sum, 360) and val and cur_sum.startswith(val[:40]):
                            # Keep existing clean summary if already matching the start cleanly
                            if len(cur_sum) <= 360 and cur_sum[-1] in ".!?\"')":
                                continue
                    _apply_change(field, val)
                if info.get("tags"):
                    merged_tags = list(it.get("tags") or [])
                    seen = set(merged_tags)
                    for t in info["tags"]:
                        tc = re.sub(r"[^a-z0-9_+#.-]", "", str(t).lower().replace(" ", "-")).strip("-")
                        if tc and tc not in seen and len(merged_tags) < 8:
                            merged_tags.append(tc)
                            seen.add(tc)
                    if merged_tags != (it.get("tags") or []):
                        _apply_change("tags", merged_tags)
                if want_thumb and info.get("image_url") and not args.dry_run:
                    try:
                        rel, aspect = download_and_save_thumbnail(it["id"], info["image_url"])
                        if it.get("thumbnail") != rel or it.get("thumbnail_source") != str(info.get("source") or "poster-api"):
                            changes["thumbnail"] = {"from": it.get("thumbnail"), "to": rel}
                        it["thumbnail"] = rel
                        it["thumbnail_kind"] = "poster"
                        it["thumbnail_source"] = str(info.get("source") or "poster-api")
                        it["aspect"] = aspect
                    except Exception as exc:
                        warnings.append(f"Poster download failed ({exc}).")
        elif it.get("url"):
            try:
                preview = fetch_page_preview(it["url"])
                enriched = preview
                if preview.get("title"):
                    slug_fallback = _title_from_url_fallback(it["url"])
                    if normalize_title_key(it.get("title", "")) == normalize_title_key(slug_fallback):
                        _apply_change("title", preview["title"])
                for field in ("summary", "meta", "rating", "likes", "year", "external_id"):
                    if field == "external_id" and it.get("external_id"):
                        continue
                    if preview.get(field) not in (None, ""):
                        val = preview[field]
                        if field == "summary" and not preview.get("preserve_summary"):
                            val = clean_summary(str(val), max_len=320)
                        _apply_change(field, val)
                if preview.get("tags"):
                    merged_tags = list(it.get("tags") or [])
                    seen = set(merged_tags)
                    for t in preview["tags"]:
                        tc = normalize_tag_value(t)
                        if tc and tc not in seen and len(merged_tags) < 8:
                            merged_tags.append(tc)
                            seen.add(tc)
                    if merged_tags != list(it.get("tags") or []):
                        _apply_change("tags", merged_tags)
                if want_thumb and not args.dry_run:
                    got_thumb = False
                    if preview.get("source") in {"google-maps", "apple-maps"}:
                        map_title = preview.get("title") or it.get("title") or ""
                        p_lat = preview.get("lat")
                        p_lon = preview.get("lon")
                        p_zoom = preview.get("zoom")
                        if p_lat is not None and p_lon is not None:
                            shot = try_mapkit_snapshot(float(p_lat), float(p_lon), it["id"], title=map_title, zoom=p_zoom)
                            if shot:
                                rel, aspect = shot
                                if it.get("thumbnail") != rel or it.get("thumbnail_source") != str(preview["source"]):
                                    changes["thumbnail"] = {"from": it.get("thumbnail"), "to": rel}
                                it["thumbnail"] = rel
                                it["thumbnail_kind"] = "preview"
                                it["thumbnail_source"] = str(preview["source"])
                                it["aspect"] = aspect
                                got_thumb = True
                        if not got_thumb and preview.get("image_url") and preview.get("staticmap_centered"):
                            try:
                                sm_raw, sm_ct, _ = _http_fetch(preview["image_url"], headers={"Referer": it["url"]}, max_bytes=MAX_IMAGE_BYTES)
                                if len(sm_raw) >= MIN_RASTER_BYTES:
                                    pin_svg = _wrap_staticmap_with_pin_svg(sm_raw, sm_ct, title=map_title)
                                    rel, aspect = save_thumbnail_bytes(it["id"], pin_svg, "image/svg+xml")
                                    changes["thumbnail"] = {"from": it.get("thumbnail"), "to": rel}
                                    it["thumbnail"] = rel
                                    it["thumbnail_kind"] = "preview"
                                    it["thumbnail_source"] = str(preview["source"])
                                    it["aspect"] = aspect
                                    got_thumb = True
                            except Exception:
                                pass
                    img_url = preview.get("image_url") or ""
                    if not got_thumb and img_url:
                        try:
                            rel, aspect = download_and_save_thumbnail(it["id"], img_url, referer=it["url"])
                            if it.get("thumbnail") != rel or it.get("thumbnail_source") != str(preview.get("source") or "og-preview"):
                                changes["thumbnail"] = {"from": it.get("thumbnail"), "to": rel}
                            it["thumbnail"] = rel
                            it["thumbnail_kind"] = "preview"
                            it["thumbnail_source"] = str(preview.get("source") or "og-preview")
                            it["aspect"] = aspect
                            got_thumb = True
                        except Exception as exc:
                            fb = preview.get("fallback_image_url") or ""
                            if fb:
                                try:
                                    rel, aspect = download_and_save_thumbnail(it["id"], fb, referer=it["url"])
                                    changes["thumbnail"] = {"from": it.get("thumbnail"), "to": rel}
                                    it["thumbnail"] = rel
                                    it["thumbnail_kind"] = "preview"
                                    it["thumbnail_source"] = str(preview.get("source") or "og-preview")
                                    it["aspect"] = aspect
                                    got_thumb = True
                                except Exception:
                                    pass
                            if not got_thumb:
                                warnings.append(f"Preview download failed ({exc}).")
                    if not got_thumb and args.screenshot:
                        shot = try_webkit_screenshot(it["url"], it["id"]) or try_chrome_screenshot(it["url"], it["id"])
                        if shot:
                            rel, aspect = shot
                            changes["thumbnail"] = {"from": it.get("thumbnail"), "to": rel}
                            it["thumbnail"] = rel
                            it["thumbnail_kind"] = "preview"
                            it["thumbnail_source"] = "screenshot"
                            it["aspect"] = aspect
            except Exception as exc:
                warnings.append(f"Could not reach {extract_domain(it['url'])} ({exc}).")
        elif item_type in {"audio", "podcast"}:
            info = lookup_audio(it["title"], it.get("year"), podcast=(item_type == "podcast"))
            if not info:
                warnings.append("No online audio metadata match found.")
            else:
                enriched = info
                for field in ("rating", "meta", "summary", "year", "external_id"):
                    if field == "external_id" and it.get("external_id"):
                        continue
                    val = info.get(field)
                    if field == "summary" and val:
                        val = clean_summary(str(val), max_len=320)
                    _apply_change(field, val)
                if info.get("tags"):
                    merged_tags = list(it.get("tags") or [])
                    seen = set(merged_tags)
                    for t in info["tags"]:
                        tc = normalize_tag_value(t)
                        if tc and tc not in seen and len(merged_tags) < 8:
                            merged_tags.append(tc)
                            seen.add(tc)
                    if merged_tags != list(it.get("tags") or []):
                        _apply_change("tags", merged_tags)
                if want_thumb and info.get("image_url") and not args.dry_run:
                    try:
                        rel, aspect = download_and_save_thumbnail(it["id"], info["image_url"])
                        if it.get("thumbnail") != rel or it.get("thumbnail_source") != str(info.get("source") or "audio-api"):
                            changes["thumbnail"] = {"from": it.get("thumbnail"), "to": rel}
                        it["thumbnail"] = rel
                        it["thumbnail_kind"] = "preview"
                        it["thumbnail_source"] = str(info.get("source") or "audio-api")
                        it["aspect"] = aspect
                    except Exception as exc:
                        warnings.append(f"Audio artwork download failed ({exc}).")

        if enriched:
            prev_status = it.get("status")
            if merge_fetched_progress(it, enriched):
                changes["progress"] = {"to": it.get("progress")}
                if it.get("status") != prev_status:
                    changes["status"] = {"from": prev_status, "to": it.get("status")}

        # Enrich tags via secondary sources or description fallback; add any newly found tags
        cur_tags = list(changes["tags"]["to"]) if (args.dry_run and changes.get("tags")) else list(it.get("tags") or [])
        auto_tags = enrich_tags_for_item(
            title=it["title"],
            item_type=item_type,
            summary=str(enriched.get("summary") or it.get("summary") or ""),
            meta=str(enriched.get("meta") or it.get("meta") or ""),
            year=it.get("year"),
            existing_tags=cur_tags,
            lookup_online=(item_type in MEDIA_TYPES or item_type in {"audio", "podcast"}),
        )
        if auto_tags:
            merged_tags = list(cur_tags)
            seen = set(merged_tags)
            for t in auto_tags:
                tc = re.sub(r"[^a-z0-9_+#.-]", "", str(t).lower().replace(" ", "-")).strip("-")
                if tc and tc not in seen and len(merged_tags) < 8:
                    merged_tags.append(tc)
                    seen.add(tc)
            if merged_tags != list(it.get("tags") or []):
                _apply_change("tags", merged_tags)

        for w in warnings:
            warnings_all.append(f"{it['id']}: {w}")

        if changes:
            if not args.dry_run:
                it["updated_at"] = now_iso()
            updated.append({"id": it["id"], "title": it["title"], "folder": it["folder"], "changes": changes})
        else:
            unchanged += 1

    if updated and not args.dry_run:
        save_catalog(items)
    print(
        json.dumps(
            {
                "ok": True,
                "status": "updated" if updated else "unchanged",
                "checked": len(selected),
                "updated": updated,
                "unchanged": unchanged,
                "skipped": skipped,
                "warnings": warnings_all,
                "dry_run": bool(args.dry_run),
            },
            indent=2,
        )
    )
    return 0


def cmd_refresh_thumbnails(args: argparse.Namespace) -> int:
    ensure_catalog_files()
    items = load_catalog()["items"]
    target_id: Optional[str] = args.id
    if args.target and not target_id:
        match, ambiguous = resolve_target(items, args.target)
        if ambiguous:
            return _print_ambiguous(args.target, ambiguous)
        if not match:
            raise CatalogError(f"Entry not found: {args.target}")
        target_id = match["id"]

    updated = []
    skipped = 0
    warnings_all: List[str] = []

    for it in items:
        if target_id and it["id"] != target_id:
            continue
        source = it.get("thumbnail_source") or ""
        thumb_missing = not (it.get("thumbnail") and resolve_storage_path(it["thumbnail"]).exists())
        is_fallback = source == "fallback-svg" or thumb_missing
        if not (args.all or target_id or is_fallback):
            skipped += 1
            continue
        warnings: List[str] = []
        mal_id = it["external_id"].split(":", 1)[1] if it.get("external_id", "").startswith("mal:") else None
        rel, kind, new_source, aspect, enriched = resolve_thumbnail(
            item_id=it["id"],
            title=it["title"],
            item_type=it["type"],
            folder=it["folder"],
            url=it.get("url") or "",
            year=it.get("year"),
            summary=it.get("summary") or "",
            meta=it.get("meta") or "",
            tags=it.get("tags") or [],
            thumbnail_arg=None,
            diagram_spec=it.get("diagram_spec"),
            flow=None,
            mal_id=mal_id,
            no_fetch=False,
            screenshot=args.screenshot,
            warnings=warnings,
            existing_thumbnail=it,
        )
        thumb_changed = rel != it.get("thumbnail") or new_source != it.get("thumbnail_source")
        if thumb_changed:
            it["thumbnail"] = rel
            it["thumbnail_kind"] = kind
            it["thumbnail_source"] = new_source
            it["aspect"] = aspect
            it["updated_at"] = now_iso()
        if kind == "splash":
            it["diagram_spec"] = None
        elif enriched.get("diagram_spec"):
            it["diagram_spec"] = enriched["diagram_spec"]
        if enriched.get("page_title") and it.get("url"):
            slug_fallback = _title_from_url_fallback(it["url"])
            if normalize_title_key(it.get("title", "")) == normalize_title_key(slug_fallback):
                it["title"] = enriched["page_title"]
        for field in ("external_id", "year", "rating", "likes", "summary", "meta"):
            if enriched.get(field) not in (None, "") and it.get(field) in (None, ""):
                it[field] = enriched[field]
        updated.append({"id": it["id"], "title": it["title"], "thumbnail": rel, "source": new_source})
        for w in warnings:
            warnings_all.append(f"{it['id']}: {w}")

    if updated:
        save_catalog(items)
    print(json.dumps({"ok": True, "updated": updated, "skipped": skipped, "warnings": warnings_all}, indent=2))
    return 0


def cmd_prune(args: argparse.Namespace) -> int:
    ensure_catalog_files()
    items = load_catalog()["items"]
    referenced = {
        resolve_storage_path(it["thumbnail"])
        for it in items
        if it.get("thumbnail") and not it["thumbnail"].startswith(("http://", "https://"))
    }
    orphans: List[str] = []
    for f in iter_all_thumbnail_files():
        if f.resolve() not in referenced:
            orphans.append(sanitize_relative_path(f))
            if not args.dry_run:
                f.unlink()
    print(json.dumps({"orphans": orphans, "removed": 0 if args.dry_run else len(orphans), "dry_run": bool(args.dry_run)}, indent=2))
    return 0


def cmd_verify(_args: argparse.Namespace) -> int:
    ensure_catalog_files()
    catalog = load_catalog()
    items = catalog["items"]
    errors: List[str] = []
    warnings: List[str] = []

    seen_ids = set()
    seen_urls: Dict[str, str] = {}
    seen_ext: Dict[str, str] = {}
    referenced_files = set()
    folder_counts: Dict[str, int] = {}

    for it in items:
        iid = it.get("id", "")
        if not iid:
            errors.append("Item missing 'id'.")
            continue
        if iid in seen_ids:
            errors.append(f"Duplicate id: {iid}")
        seen_ids.add(iid)

        trashed = is_trashed(it)
        nurl = it.get("normalized_url") or ""
        if nurl and not trashed:
            if nurl in seen_urls:
                errors.append(f"Duplicate normalized URL between '{seen_urls[nurl]}' and '{iid}': {nurl}")
            seen_urls[nurl] = iid

        ext_id = it.get("external_id") or ""
        if ext_id and not trashed:
            if ext_id in seen_ext:
                errors.append(f"Duplicate external_id between '{seen_ext[ext_id]}' and '{iid}': {ext_id}")
            seen_ext[ext_id] = iid

        folder = it.get("folder") or ""
        if not folder or "//" in folder or folder.startswith("/") or folder.endswith("/"):
            errors.append(f"Invalid folder path on '{iid}': '{folder}'")
        if not trashed:
            folder_counts[folder] = folder_counts.get(folder, 0) + 1

        thumb = it.get("thumbnail") or ""
        if not thumb:
            errors.append(f"Missing thumbnail path on '{iid}'.")
        elif thumb.startswith(("http://", "https://")):
            errors.append(f"External thumbnail URL not allowed on '{iid}': {thumb}")
        else:
            tpath = resolve_storage_path(thumb)
            if not tpath.exists():
                errors.append(f"Thumbnail file missing on disk for '{iid}': {thumb}")
            elif THUMBNAILS_DIR.resolve() not in tpath.parents:
                errors.append(f"Thumbnail path escapes assets/thumbnails on '{iid}': {thumb}")
            else:
                referenced_files.add(tpath)
                in_private = tpath.parent.resolve() == PRIVATE_THUMBNAILS_DIR.resolve()
                in_trash = tpath.parent.resolve() == TRASH_THUMBNAILS_DIR.resolve()
                if trashed and not in_trash:
                    warnings.append(f"Trashed item '{iid}' thumbnail is not in assets/thumbnails/.trash/: {thumb}")
                elif not trashed and in_trash:
                    warnings.append(f"Active item '{iid}' thumbnail is inside assets/thumbnails/.trash/: {thumb}")
                elif not trashed and bool(it.get("nsfw")) and not in_private:
                    warnings.append(f"Private item '{iid}' thumbnail is not in assets/thumbnails/.private/: {thumb}")
                elif not trashed and not bool(it.get("nsfw")) and in_private:
                    warnings.append(f"Non-private item '{iid}' thumbnail is inside assets/thumbnails/.private/: {thumb}")
                if it.get("thumbnail_source") == "fallback-svg":
                    warnings.append(f"'{iid}' ({it['title']}) currently uses a fallback SVG thumbnail.")

    for f in iter_all_thumbnail_files():
        if f.resolve() not in referenced_files:
            warnings.append(f"Orphan thumbnail file (run 'manage.py prune'): {sanitize_relative_path(f)}")

    expected_js = render_catalog_js(catalog)
    if not CATALOG_JS_PATH.exists() or CATALOG_JS_PATH.read_text(encoding="utf-8") != expected_js:
        errors.append("data/catalog.js is out of sync with data/entries.json (run 'manage.py build').")

    # Check for iCloud Drive conflict copies or evicted placeholder files
    if DATA_DIR.exists():
        for pattern in ("entries *.json", "catalog *.js", "stack *.json"):
            for conflict in sorted(DATA_DIR.glob(pattern)):
                warnings.append(f"Possible iCloud conflict copy detected: {sanitize_relative_path(conflict)}")
        if _icloud_placeholder_path(ENTRIES_PATH).exists():
            errors.append("data/entries.json is currently evicted as an iCloud placeholder.")

    # Informational hygiene check for single-item deep franchise folders
    for folder, count in sorted(folder_counts.items()):
        parts = folder.split("/")
        if len(parts) == 2 and parts[0] == "Anime" and parts[1] != "Movie" and count == 1:
            warnings.append(
                f"Single-item subfolder '{folder}'. Consider placing directly in 'Anime' unless more entries belong here."
            )
        if parts and parts[0].lower() in LEGACY_ROOT_PREFIXES:
            warnings.append(f"Legacy root folder '{folder}' detected (run 'manage.py migrate').")

    result = {
        "ok": len(errors) == 0,
        "item_count": len(items),
        "folder_count": len(folder_counts),
        "errors": errors,
        "warnings": warnings,
    }
    print(json.dumps(result, indent=2))
    return 0 if not errors else 1


def _auto_group_franchise(
    items: List[Dict[str, Any]],
    new_record: Dict[str, Any],
    franchise: Optional[str],
    warnings: List[str],
) -> None:
    """Dynamically promote standalone Anime entries into Anime/<Franchise>
    once 2+ related entries share the same franchise, avoiding lonely wrapper folders.
    """
    if not franchise or not franchise.strip():
        return
    clean_franchise = re.sub(r"\s+", " ", franchise.strip()).strip("/")
    if not clean_franchise or clean_franchise.lower() == "movie":
        return
    if not new_record.get("folder", "").startswith("Anime"):
        return

    new_record["franchise"] = clean_franchise
    f_key = normalize_title_key(clean_franchise)
    matches = [
        it for it in items
        if it.get("folder", "").startswith("Anime")
        and it.get("folder") != "Anime/Movie"
        and (
            normalize_title_key(it.get("franchise") or "") == f_key
            or f_key in normalize_title_key(it.get("title") or "")
        )
    ]
    if len(matches) >= 2:
        target = f"Anime/{clean_franchise}"
        for it in matches:
            if it.get("folder") != target:
                old = it["folder"]
                it["folder"] = target
                it["franchise"] = clean_franchise
                it["updated_at"] = now_iso()
                warnings.append(f"Auto-grouped '{it['title']}' from '{old}' into '{target}'.")


def cmd_organize(args: argparse.Namespace) -> int:
    """Dissolve any legacy Wishlist/Bookmarks folders, fix anomalies, and collapse single-item Anime subfolders."""
    ensure_catalog_files()
    items = load_catalog()["items"]
    moved: List[Dict[str, Any]] = []

    # 1. Normalize any legacy root prefixes (Wishlist/..., Bookmarks/...)
    for it in items:
        if is_trashed(it):
            continue
        cur_f = it.get("folder") or ""
        parts = cur_f.split("/")
        if parts and parts[0].lower() in LEGACY_ROOT_PREFIXES:
            new_f, _ = normalize_folder(cur_f, it.get("type") or "link", allow_new_root=True)
            if new_f != cur_f:
                if not args.dry_run:
                    it["folder"] = new_f
                    it["updated_at"] = now_iso()
                moved.append({"id": it["id"], "title": it["title"], "from": cur_f, "to": new_f})

    # 2. Collapse lonely single-item Anime/<Franchise> subfolders back to Anime
    counts: Dict[str, List[Dict[str, Any]]] = {}
    for it in items:
        if is_trashed(it):
            continue
        target_f = it["folder"]
        if args.dry_run:
            hit = next((m for m in moved if m["id"] == it["id"]), None)
            if hit:
                target_f = hit["to"]
        counts.setdefault(target_f, []).append(it)

    for folder, group in sorted(counts.items()):
        parts = folder.split("/")
        if len(parts) == 2 and parts[0] == "Anime" and parts[1] != "Movie" and len(group) == 1:
            sole = group[0]
            if not args.dry_run:
                sole["folder"] = "Anime"
                sole["updated_at"] = now_iso()
            moved.append({"id": sole["id"], "title": sole["title"], "from": folder, "to": "Anime"})

    if moved and not args.dry_run:
        push_undo_snapshot("Organize folders", load_catalog()["items"])
        save_catalog(items)
    print(json.dumps({"ok": True, "status": "updated" if moved else "unchanged", "moved": moved, "dry_run": bool(args.dry_run)}, indent=2))
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    ensure_catalog_files()
    items = load_catalog()["items"]
    match, ambiguous = resolve_target(items, args.target, year=args.match_year, folder=args.match_folder)
    if ambiguous:
        return _print_ambiguous(args.target, ambiguous)
    if not match:
        print(json.dumps({"ok": False, "status": "not-found", "target": args.target}, indent=2))
        return 1
    canon = normalize_status(args.status, match["folder"], match["type"])
    before_items = load_catalog()["items"]
    changed = record_status_change(match, canon, at=args.date, note=args.note or "")
    if changed and not args.dry_run:
        match["updated_at"] = now_iso()
        push_undo_snapshot(f"Status '{match['title']}' → {canon}", before_items)
        save_catalog(items)
    label = status_label_for_type(match["status"], match["type"], match.get("folder", ""))
    print(
        json.dumps(
            {
                "ok": True,
                "status": "updated" if changed else "unchanged",
                "id": match["id"],
                "title": match["title"],
                "item_status": match["status"],
                "item_status_label": label,
                "status_updated_at": match.get("status_updated_at"),
                "status_history": match.get("status_history", []),
                "dry_run": bool(args.dry_run),
            },
            indent=2,
        )
    )
    return 0


def cmd_history(args: argparse.Namespace) -> int:
    ensure_catalog_files()
    items = load_catalog()["items"]
    match, ambiguous = resolve_target(items, args.target)
    if ambiguous:
        return _print_ambiguous(args.target, ambiguous)
    if not match:
        print(json.dumps({"ok": False, "status": "not-found", "target": args.target}, indent=2))
        return 1
    sync_status_history(match)
    before_items = load_catalog()["items"]
    changed = False

    if args.add:
        canon = normalize_status(args.add, match["folder"], match["type"])
        at = parse_flexible_date(args.date) if args.date else now_iso()
        entry: Dict[str, str] = {"status": canon, "at": at}
        if args.note:
            entry["note"] = args.note.strip()
        match["status_history"].append(entry)
        _reposition_history_entry(match["status_history"], len(match["status_history"]) - 1)
        sync_status_history(match)
        changed = True
    elif args.edit_index is not None:
        idx = args.edit_index
        hist = match["status_history"]
        if idx < 0 or idx >= len(hist):
            raise CatalogError(f"History index {idx} out of range (0..{len(hist) - 1}).")
        date_changed = False
        if args.status:
            hist[idx]["status"] = normalize_status(args.status, match["folder"], match["type"])
        if args.date:
            new_at = parse_flexible_date(args.date)
            date_changed = _history_date_key({"at": new_at}) != _history_date_key(hist[idx])
            hist[idx]["at"] = new_at
        if args.note is not None:
            if args.note.strip():
                hist[idx]["note"] = args.note.strip()
            else:
                hist[idx].pop("note", None)
        if date_changed:
            _reposition_history_entry(hist, idx)
        sync_status_history(match)
        changed = True
    elif args.delete_index is not None:
        idx = args.delete_index
        hist = match["status_history"]
        if idx < 0 or idx >= len(hist):
            raise CatalogError(f"History index {idx} out of range (0..{len(hist) - 1}).")
        if len(hist) <= 1:
            raise CatalogError("Cannot delete the only status history entry.")
        hist.pop(idx)
        sync_status_history(match)
        changed = True

    if changed:
        match["updated_at"] = now_iso()
        push_undo_snapshot(f"Edit history '{match['title']}'", before_items)
        save_catalog(items)
    print(
        json.dumps(
            {
                "ok": True,
                "status": "updated" if changed else "ok",
                "id": match["id"],
                "title": match["title"],
                "item_status": match["status"],
                "status_updated_at": match["status_updated_at"],
                "status_history": match["status_history"],
            },
            indent=2,
        )
    )
    return 0


def reorder_status_history(item_id: str, order: List[int]) -> Dict[str, Any]:
    """Reorder an item's status_history according to an index permutation."""
    ensure_catalog_files()
    items = load_catalog()["items"]
    match, ambiguous = resolve_target(items, item_id)
    if ambiguous or not match:
        return {"ok": False, "error": f"Item '{item_id}' not found."}
    sync_status_history(match)
    hist = match["status_history"]
    if len(order) != len(hist) or sorted(order) != list(range(len(hist))):
        return {"ok": False, "error": "Invalid history reorder permutation."}
    before_items = load_catalog()["items"]
    match["status_history"] = [hist[i] for i in order]
    sync_status_history(match)
    match["updated_at"] = now_iso()
    push_undo_snapshot(f"Reorder history '{match['title']}'", before_items)
    save_catalog(items)
    return {
        "ok": True,
        "id": match["id"],
        "title": match["title"],
        "item_status": match["status"],
        "status_updated_at": match["status_updated_at"],
        "status_history": match["status_history"],
        "undo": get_undo_info(),
    }


def migrate_v2(dry_run: bool = False) -> Dict[str, Any]:
    """Idempotently migrate v1 Wishlist/Bookmarks schema to v2 unified Bookmark model."""
    ensure_catalog_files()
    catalog = load_catalog()
    items = catalog["items"]
    before_version = int(catalog.get("version") or 1)
    changes: List[Dict[str, Any]] = []

    for it in items:
        item_changes: List[str] = []
        old_folder = it.get("folder") or ""
        new_folder, _ = normalize_folder(old_folder, it.get("type") or "link", allow_new_root=True)
        if new_folder != old_folder:
            it["folder"] = new_folder
            item_changes.append(f"folder: {old_folder} -> {new_folder}")

        old_status = str(it.get("status") or "").lower()
        new_status = STATUS_ALIASES.get(old_status, old_status)
        if new_status not in VALID_STATUSES:
            new_status = normalize_status(None, new_folder, it.get("type") or "link")
        if new_status != old_status:
            it["status"] = new_status
            item_changes.append(f"status: {old_status} -> {new_status}")

        if not it.get("status_history"):
            # Try recovering an explicit past date mentioned in personal note (e.g., "Watched on Nov 3rd")
            note_date_phrase = extract_date_phrase(str(it.get("notes") or ""))
            ref_dt = None
            if it.get("added_at"):
                try:
                    ref_dt = datetime.fromisoformat(str(it["added_at"]))
                except ValueError:
                    ref_dt = None
            inferred_at = str(it.get("added_at") or it.get("updated_at") or now_iso())
            if note_date_phrase:
                try:
                    inferred_at = parse_flexible_date(note_date_phrase, reference=ref_dt)
                except CatalogError:
                    pass
            it["status_history"] = [{"status": it["status"], "at": inferred_at}]
            it["status_updated_at"] = inferred_at
            item_changes.append(f"status_history: init@{inferred_at[:10]}")
        else:
            sync_status_history(it)

        # Clean summary punctuation/spacing without changing valid full text
        old_sum = str(it.get("summary") or "")
        if old_sum:
            fixed_sum = re.sub(r"([a-z0-9\)])\.([A-Z][a-z])", r"\1. \2", old_sum)
            if fixed_sum != old_sum:
                it["summary"] = fixed_sum
                item_changes.append("summary: spacing")

        if item_changes:
            changes.append({"id": it["id"], "title": it["title"], "changes": item_changes})

    did_write = False
    if (changes or before_version != 2) and not dry_run:
        push_undo_snapshot("Migrate catalog to v2", load_catalog()["items"])
        save_catalog(items, version=2)
        did_write = True
    return {
        "ok": True,
        "status": "migrated" if (changes or before_version != 2) else "unchanged",
        "from_version": before_version,
        "to_version": 2,
        "changed_count": len(changes),
        "changes": changes,
        "wrote": did_write,
        "dry_run": dry_run,
    }


def migrate_v3(dry_run: bool = False) -> Dict[str, Any]:
    """Idempotently migrate catalog to v3 (adds progress tracking field & extracts known pages/episodes from meta)."""
    ensure_catalog_files()
    catalog = load_catalog()
    before_version = int(catalog.get("version") or 1)
    if before_version < 2:
        migrate_v2(dry_run=dry_run)
        if not dry_run:
            catalog = load_catalog()

    items = catalog["items"]
    changes: List[Dict[str, Any]] = []

    for it in items:
        item_changes: List[str] = []
        item_type = str(it.get("type") or "link")
        if "progress" not in it:
            it["progress"] = None
            item_changes.append("progress: init null")
        norm_p = normalize_progress(it.get("progress"), item_type)
        if norm_p != it.get("progress"):
            it["progress"] = norm_p
            item_changes.append("progress: normalized")

        meta_str = str(it.get("meta") or "")
        if item_type == "book" and not (it.get("progress") or {}).get("total_pages"):
            m_pg = re.search(r"\b(\d{2,5})\s*p(?:ages?)?\b", meta_str, re.I)
            if m_pg:
                tp = int(m_pg.group(1))
                if tp > 0:
                    cur = dict(it.get("progress") or {"kind": "pages", "current_preface": None, "total_preface": None, "current_page": None, "total_pages": None})
                    cur["total_pages"] = tp
                    it["progress"] = cur
                    item_changes.append(f"progress.total_pages: {tp}")
        elif item_type == "anime" and not (it.get("progress") or {}).get("seasons"):
            m_ep = re.search(r"\b(\d{1,4})\s*eps?\b", meta_str, re.I)
            if m_ep:
                ep = int(m_ep.group(1))
                if ep > 0:
                    cur = dict(it.get("progress") or {"kind": "episodes", "current_season": None, "current_episode": None, "seasons": []})
                    cur["seasons"] = [{"season": 1, "episodes": ep}]
                    it["progress"] = cur
                    item_changes.append(f"progress.seasons: [S1:{ep}]")

        if item_changes:
            changes.append({"id": it["id"], "title": it["title"], "changes": item_changes})

    did_write = False
    if (changes or before_version != CATALOG_VERSION) and not dry_run:
        push_undo_snapshot("Migrate catalog to v3", load_catalog()["items"])
        save_catalog(items, version=CATALOG_VERSION, folder_meta=catalog.get("folder_meta"))
        did_write = True
    return {
        "ok": True,
        "status": "migrated" if (changes or before_version != CATALOG_VERSION) else "unchanged",
        "from_version": before_version,
        "to_version": CATALOG_VERSION,
        "changed_count": len(changes),
        "changes": changes,
        "wrote": did_write,
        "dry_run": dry_run,
    }


def update_item_progress(item_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Update an item's progress object (time, episodes/seasons, or dual-set book pages)."""
    ensure_catalog_files()
    with catalog_file_lock():
        catalog = load_catalog()
        items = catalog["items"]
        match = next((it for it in items if it.get("id") == item_id), None)
        if not match:
            raise CatalogError(f"Entry not found: {item_id}")
        item_type = str(match.get("type") or "link")
        if payload.get("clear") is True:
            existing = normalize_progress(match.get("progress"), item_type) or {}
            if existing.get("kind") == "episodes" and existing.get("seasons"):
                cleaned_seasons: List[Dict[str, Any]] = []
                for s in existing["seasons"]:
                    if not isinstance(s, dict):
                        continue
                    entry: Dict[str, Any] = {"season": s["season"]}
                    if s.get("episodes") is not None:
                        entry["episodes"] = s["episodes"]
                    if s.get("title"):
                        entry["title"] = s["title"]
                    cleaned_seasons.append(entry)
                new_prog = {
                    "kind": "episodes",
                    "current_season": None,
                    "current_episode": None,
                    "seasons": cleaned_seasons,
                }
            else:
                new_prog = None
        else:
            kind = progress_kind_for_type(item_type) or str(payload.get("kind") or "").lower()
            if not kind:
                raise CatalogError(f"Progress tracking is not configured for item type '{item_type}'.")
            existing = normalize_progress(match.get("progress"), item_type) or {}
            merged = dict(existing)
            merged["kind"] = kind
            if kind == "time":
                if "current_seconds" in payload:
                    merged["current_seconds"] = payload["current_seconds"]
                elif "time" in payload:
                    merged["current_seconds"] = payload["time"]
                if "total_seconds" in payload:
                    merged["total_seconds"] = payload["total_seconds"]
                elif "duration" in payload:
                    merged["total_seconds"] = payload["duration"]
            elif kind == "episodes":
                base_seasons = existing.get("seasons") or []
                if "seasons" in payload and isinstance(payload["seasons"], list):
                    # Preserve per-season progress when updating season metadata unless explicitly provided
                    prev_by_num = {int(s["season"]): s for s in base_seasons if isinstance(s, dict) and s.get("season")}
                    merged_seasons: List[Dict[str, Any]] = []
                    for s in payload["seasons"]:
                        if not isinstance(s, dict):
                            continue
                        sc = dict(s)
                        s_num_raw = sc.get("season", sc.get("number"))
                        try:
                            s_num = int(s_num_raw)
                        except (TypeError, ValueError):
                            s_num = 0
                        prev = prev_by_num.get(s_num)
                        if prev:
                            if "watched_episodes" not in sc and prev.get("watched_episodes") is not None:
                                sc["watched_episodes"] = prev["watched_episodes"]
                            if "completed" not in sc and prev.get("completed") is True:
                                sc["completed"] = True
                        merged_seasons.append(sc)
                    merged["seasons"] = merged_seasons
                elif base_seasons:
                    merged["seasons"] = [dict(s) for s in base_seasons]

                seasons_list = merged.get("seasons") or []
                season_map: Dict[int, Dict[str, Any]] = {}
                for idx, s in enumerate(seasons_list, start=1):
                    norm_s = _normalize_season_entry(s, idx)
                    if norm_s:
                        season_map[norm_s["season"]] = norm_s

                target_s_raw = payload.get("current_season", payload.get("season"))
                target_s: Optional[int] = None
                if target_s_raw not in (None, ""):
                    try:
                        v = int(target_s_raw)
                        if v >= 1:
                            target_s = v
                    except (TypeError, ValueError):
                        raise CatalogError(f"Invalid current_season: {target_s_raw}")

                if "current_season" in payload:
                    merged["current_season"] = target_s
                elif target_s is not None and merged.get("current_season") is None:
                    merged["current_season"] = target_s

                eff_s = target_s if target_s is not None else merged.get("current_season")
                if eff_s is not None and eff_s not in season_map and (
                    "season_completed" in payload or "completed" in payload or "watched_episodes" in payload
                ):
                    season_map[eff_s] = {"season": eff_s, "episodes": None}

                if "season_completed" in payload or "completed" in payload:
                    is_done = bool(payload.get("season_completed", payload.get("completed")))
                    if eff_s is not None and eff_s in season_map:
                        s_obj = season_map[eff_s]
                        if is_done:
                            s_obj["completed"] = True
                            if s_obj.get("episodes"):
                                s_obj["watched_episodes"] = s_obj["episodes"]
                                if target_s is None or "current_season" in payload or eff_s == merged.get("current_season"):
                                    merged["current_episode"] = s_obj["episodes"]
                        else:
                            s_obj.pop("completed", None)
                            if payload.get("reset_episodes") is True or (
                                "current_episode" not in payload and "watched_episodes" not in payload
                            ):
                                s_obj.pop("watched_episodes", None)
                                if eff_s == merged.get("current_season"):
                                    merged["current_episode"] = 0
                elif "current_episode" in payload or "watched_episodes" in payload:
                    raw_ep = payload.get("current_episode", payload.get("watched_episodes"))
                    if raw_ep not in (None, ""):
                        try:
                            ep_val = int(raw_ep)
                        except (TypeError, ValueError):
                            raise CatalogError(f"Invalid current_episode: {raw_ep}")
                        if ep_val < 0:
                            raise CatalogError(f"Invalid current_episode: {raw_ep}")
                        if eff_s is not None and eff_s in season_map:
                            s_obj = season_map[eff_s]
                            max_ep = s_obj.get("episodes")
                            if max_ep is not None and ep_val > max_ep:
                                ep_val = max_ep
                            if ep_val > 0:
                                s_obj["watched_episodes"] = ep_val
                            else:
                                s_obj.pop("watched_episodes", None)
                            if max_ep is not None and ep_val >= max_ep:
                                s_obj["completed"] = True
                            else:
                                s_obj.pop("completed", None)
                        if "current_episode" in payload or eff_s == merged.get("current_season"):
                            merged["current_episode"] = ep_val
                    elif "current_episode" in payload:
                        merged["current_episode"] = None
                elif "current_season" in payload and target_s is not None:
                    # Switching seasons without specifying an episode loads that season's saved progress
                    s_obj = season_map.get(target_s)
                    if s_obj:
                        if s_obj.get("watched_episodes") is not None:
                            merged["current_episode"] = s_obj["watched_episodes"]
                        elif s_obj.get("completed") and s_obj.get("episodes"):
                            merged["current_episode"] = s_obj["episodes"]
                        else:
                            merged["current_episode"] = 0
                    else:
                        merged["current_episode"] = 0

                if season_map:
                    merged["seasons"] = [season_map[k] for k in sorted(season_map)]
            elif kind == "pages":
                for k in ("current_preface", "total_preface", "current_page", "total_pages"):
                    if k in payload:
                        merged[k] = payload[k]
            new_prog = normalize_progress(merged, item_type)

        before = match.get("progress")
        if before == new_prog:
            return {"ok": True, "status": "unchanged", "id": item_id, "progress": new_prog, "undo": get_undo_info()}

        push_undo_snapshot(f"Update progress for '{match['title']}'", items)
        match["progress"] = new_prog
        match["updated_at"] = now_iso()
        save_catalog(items, version=int(catalog.get("version") or CATALOG_VERSION), folder_meta=catalog.get("folder_meta"))
        return {"ok": True, "status": "updated", "id": item_id, "progress": new_prog, "undo": get_undo_info()}


def cmd_progress(args: argparse.Namespace) -> int:
    ensure_catalog_files()
    items = load_catalog()["items"]
    match, ambiguous = resolve_target(items, args.target)
    if ambiguous:
        return _print_ambiguous(args.target, ambiguous)
    if not match:
        raise CatalogError(f"Entry not found: {args.target}")
    payload: Dict[str, Any] = {}
    if args.clear:
        payload["clear"] = True
    else:
        if args.time is not None:
            payload["current_seconds"] = args.time
        if args.duration is not None:
            payload["total_seconds"] = args.duration
        if args.season is not None:
            payload["current_season"] = args.season
        if args.episode is not None:
            payload["current_episode"] = args.episode
        if getattr(args, "mark_complete", False):
            payload["completed"] = True
        elif getattr(args, "mark_unwatched", False):
            payload["completed"] = False
            payload["reset_episodes"] = True
        if args.seasons_json is not None:
            try:
                payload["seasons"] = json.loads(args.seasons_json)
            except Exception as exc:
                raise CatalogError(f"Invalid --seasons-json: {exc}")
        if args.preface is not None:
            payload["current_preface"] = args.preface
        if args.total_preface is not None:
            payload["total_preface"] = args.total_preface
        if args.page is not None:
            payload["current_page"] = args.page
        if args.total_pages is not None:
            payload["total_pages"] = args.total_pages
    res = update_item_progress(match["id"], payload)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


def cmd_migrate(args: argparse.Namespace) -> int:
    print(json.dumps(migrate_v3(dry_run=bool(args.dry_run)), ensure_ascii=False, indent=2))
    return 0


def cmd_undo(_args: argparse.Namespace) -> int:
    res = undo_last_action()
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res.get("ok") else 1


def cmd_redo(_args: argparse.Namespace) -> int:
    res = redo_last_action()
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res.get("ok") else 1


def _match_folder_prefix(item_folder: str, target_folders: Sequence[str]) -> Optional[str]:
    """Return the matching folder from target_folders if item_folder equals or is nested under it."""
    norm = (item_folder or "").strip("/")
    for f in target_folders:
        if norm == f or norm.startswith(f + "/"):
            return f
    return None


def _dedupe_top_folders(folders: Sequence[str]) -> List[str]:
    """Normalize folder paths and drop strict descendants of other included folders."""
    cleaned = sorted({str(f).strip().strip("/") for f in folders if str(f).strip().strip("/")})
    result: List[str] = []
    for f in cleaned:
        if any(f.startswith(parent + "/") for parent in result):
            continue
        result.append(f)
    return result


def _delete_items_permanently(
    items: List[Dict[str, Any]],
    to_remove: List[Dict[str, Any]],
    label: str,
    *,
    keep_empty_parent: bool = False,
    record_undo: bool = True,
) -> Dict[str, Any]:
    """Delete exact item records permanently, removing thumbnails from disk."""
    thumbs = [it.get("thumbnail") or "" for it in to_remove if it.get("thumbnail")]
    if record_undo:
        push_undo_snapshot(label, items, backup_thumbs=thumbs)

    remove_ids = {it["id"] for it in to_remove}
    kept = [it for it in items if it["id"] not in remove_ids]
    removed_info = []
    for m in to_remove:
        thumb = m.get("thumbnail") or ""
        if thumb and not thumb.startswith(("http://", "https://")):
            tp = resolve_storage_path(thumb)
            if tp.exists() and THUMBNAILS_DIR.resolve() in tp.parents:
                tp.unlink()
        remove_old_item_thumbnails(m["id"])
        removed_info.append({"id": m["id"], "title": m["title"], "folder": m["folder"]})

    collapsed = [] if keep_empty_parent else _collapse_single_anime_subfolders(kept)
    save_catalog(kept)
    return {
        "ok": True,
        "status": "removed",
        "removed": removed_info,
        "collapsed": collapsed,
        "item_count": len(kept),
        "undo": get_undo_info(),
    }


def remove_items_by_ids(
    item_ids: Sequence[str],
    *,
    keep_empty_parent: bool = False,
    folders: Optional[Sequence[str]] = None,
    only_trashed: Optional[bool] = None,
) -> Dict[str, Any]:
    """Programmatically remove one or more entries (and/or whole folders) permanently with a single undo snapshot."""
    ensure_catalog_files()
    want = set(i for i in item_ids if i)
    top_folders = _dedupe_top_folders(folders or [])
    if not want and not top_folders:
        return {"ok": True, "status": "unchanged", "removed": [], "item_count": len(load_catalog()["items"])}
    items = load_catalog()["items"]
    to_remove = [
        it for it in items
        if (only_trashed is None or is_trashed(it) == only_trashed)
        and (it["id"] in want or (top_folders and _match_folder_prefix(it.get("folder") or "", top_folders)))
    ]
    if not to_remove:
        return {"ok": True, "status": "not-found", "removed": [], "item_count": len(items)}

    if top_folders and not want and len(top_folders) == 1:
        label = f"Delete folder '{top_folders[0]}' ({len(to_remove)} item(s))"
    elif len(to_remove) == 1:
        label = f"Delete '{to_remove[0]['title']}'"
    else:
        label = f"Delete {len(to_remove)} items"
    return _delete_items_permanently(items, to_remove, label, keep_empty_parent=keep_empty_parent)


def trash_items_by_ids(
    item_ids: Sequence[str],
    *,
    folders: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    """Move one or more entries (and/or whole folders) to Trash, retaining folder structure and moving thumbnails to .trash/."""
    ensure_catalog_files()
    want = set(i for i in item_ids if i)
    top_folders = _dedupe_top_folders(folders or [])
    if not want and not top_folders:
        return {"ok": True, "status": "unchanged", "trashed": [], "item_count": len(load_catalog()["items"])}
    with catalog_file_lock():
        items_before = load_catalog()["items"]
        items = load_catalog()["items"]
        ts = now_iso()
        trashed_info = []
        for it in items:
            if is_trashed(it):
                continue
            if it["id"] in want or (top_folders and _match_folder_prefix(it.get("folder") or "", top_folders)):
                it["trashed_at"] = ts
                it["updated_at"] = ts
                sync_item_thumbnail_location(it)
                trashed_info.append({"id": it["id"], "title": it["title"], "folder": it["folder"], "trashed_at": ts})
        if not trashed_info:
            return {"ok": True, "status": "unchanged", "trashed": [], "item_count": len(items), "undo": get_undo_info()}
        if top_folders and not want and len(top_folders) == 1:
            label = f"Trash folder '{top_folders[0]}' ({len(trashed_info)} item(s))"
        elif len(trashed_info) == 1:
            label = f"Trash '{trashed_info[0]['title']}'"
        else:
            label = f"Trash {len(trashed_info)} items"
        push_undo_snapshot(label, items_before)
        save_catalog(items)
        return {
            "ok": True,
            "status": "trashed",
            "trashed": trashed_info,
            "item_count": len(items),
            "undo": get_undo_info(),
        }


def restore_items_by_ids(
    item_ids: Sequence[str],
    *,
    to_folder: Optional[str] = None,
    allow_new_root: bool = False,
    folders: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    """Restore one or more trashed entries (and/or whole folders) to their original or new folder, moving thumbnails out of .trash/."""
    ensure_catalog_files()
    want = set(i for i in item_ids if i)
    top_folders = _dedupe_top_folders(folders or [])
    dest_norm = str(to_folder or "").strip().strip("/")
    if not want and not top_folders:
        return {"ok": True, "status": "unchanged", "restored": [], "item_count": len(load_catalog()["items"])}
    with catalog_file_lock():
        items_before = load_catalog()["items"]
        items = load_catalog()["items"]
        ts = now_iso()
        restored_info = []
        warnings: List[str] = []
        for it in items:
            if not is_trashed(it):
                continue
            src_folder = _match_folder_prefix(it.get("folder") or "", top_folders) if top_folders else None
            if not src_folder and it["id"] not in want:
                continue
            it.pop("trashed_at", None)
            if dest_norm:
                if src_folder:
                    folder_name = src_folder.rsplit("/", 1)[-1]
                    cur_norm = (it.get("folder") or "").strip("/")
                    rel = "" if cur_norm == src_folder else cur_norm[len(src_folder) + 1:]
                    if dest_norm.lower() == src_folder.lower() or dest_norm.lower().endswith("/" + folder_name.lower()):
                        raw_dest = f"{dest_norm}" + (f"/{rel}" if rel else "")
                    else:
                        raw_dest = f"{dest_norm}/{folder_name}" + (f"/{rel}" if rel else "")
                else:
                    raw_dest = dest_norm
                target_f, f_warns = normalize_folder(raw_dest, it.get("type") or "link", allow_new_root=allow_new_root)
                warnings.extend(f_warns)
                it["folder"] = target_f
                it["nsfw"] = is_nsfw_folder(target_f)
            sync_item_thumbnail_location(it)
            it["updated_at"] = ts
            restored_info.append({"id": it["id"], "title": it["title"], "folder": it["folder"]})
        if not restored_info:
            return {"ok": True, "status": "unchanged", "restored": [], "item_count": len(items), "warnings": warnings, "undo": get_undo_info()}
        if top_folders and not want and len(top_folders) == 1:
            label = f"Restore folder '{top_folders[0]}' ({len(restored_info)} item(s))"
        elif len(restored_info) == 1:
            label = f"Restore '{restored_info[0]['title']}'"
        else:
            label = f"Restore {len(restored_info)} items"
        push_undo_snapshot(label, items_before)
        save_catalog(items)
        return {
            "ok": True,
            "status": "restored",
            "restored": restored_info,
            "item_count": len(items),
            "warnings": warnings,
            "undo": get_undo_info(),
        }


def cleanup_trash(
    *,
    days: int = TRASH_CLEANUP_DAYS,
    item_ids: Optional[Sequence[str]] = None,
    folders: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    """Delete selected trashed items/folders, or all trashed items older than `days` days (default 5)."""
    ensure_catalog_files()
    want = set(i for i in (item_ids or []) if i)
    top_folders = _dedupe_top_folders(folders or [])
    with catalog_file_lock():
        items = load_catalog()["items"]
        if want or top_folders:
            to_remove = [
                it for it in items
                if is_trashed(it)
                and (it["id"] in want or (top_folders and _match_folder_prefix(it.get("folder") or "", top_folders)))
            ]
            label = (
                f"Delete '{to_remove[0]['title']}' permanently"
                if len(to_remove) == 1
                else f"Delete {len(to_remove)} trashed items permanently"
            )
        else:
            now_dt = datetime.now().astimezone()
            to_remove = [
                it for it in items
                if is_trashed(it) and (_trash_age_days(it, now_dt) or 0.0) >= float(days)
            ]
            label = f"Cleanup trash ({len(to_remove)} item(s) older than {days}d)"
        if not to_remove:
            return {"ok": True, "status": "unchanged", "removed": [], "item_count": len(items), "undo": get_undo_info()}
        return _delete_items_permanently(items, to_remove, label, keep_empty_parent=True)


def empty_trash() -> Dict[str, Any]:
    """Permanently delete all items currently in Trash with a single undo snapshot."""
    ensure_catalog_files()
    with catalog_file_lock():
        items = load_catalog()["items"]
        to_remove = [it for it in items if is_trashed(it)]
        if not to_remove:
            return {"ok": True, "status": "unchanged", "removed": [], "item_count": len(items), "undo": get_undo_info()}
        return _delete_items_permanently(
            items,
            to_remove,
            f"Empty trash ({len(to_remove)} item(s))",
            keep_empty_parent=True,
        )


def purge_expired_trash(days: int = TRASH_RETENTION_DAYS) -> Dict[str, Any]:
    """Silently auto-delete trashed items older than `days` days (default 30)."""
    ensure_catalog_files()
    with catalog_file_lock():
        items = load_catalog()["items"]
        now_dt = datetime.now().astimezone()
        expired = [
            it for it in items
            if is_trashed(it) and (_trash_age_days(it, now_dt) or 0.0) >= float(days)
        ]
        if not expired:
            return {"ok": True, "status": "unchanged", "removed": [], "item_count": len(items)}
        return _delete_items_permanently(
            items,
            expired,
            f"Auto-delete expired trash ({len(expired)} item(s))",
            keep_empty_parent=True,
            record_undo=False,
        )


def move_items_by_ids(
    item_ids: Sequence[str],
    to_folder: str,
    *,
    allow_new_root: bool = False,
    franchise: Optional[str] = None,
    folders: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    ensure_catalog_files()
    want = set(i for i in item_ids if i)
    top_folders = _dedupe_top_folders(folders or [])
    dest_norm = str(to_folder or "").strip().strip("/")
    items_before = load_catalog()["items"]
    items = load_catalog()["items"]
    moved = []
    warnings: List[str] = []

    valid_folders: List[str] = []
    for f in top_folders:
        if dest_norm == f or dest_norm.startswith(f + "/"):
            warnings.append(f"Cannot move folder '{f}' into itself or its subfolder '{dest_norm}'.")
            continue
        valid_folders.append(f)

    for it in items:
        src_folder = _match_folder_prefix(it.get("folder") or "", valid_folders) if valid_folders else None
        if src_folder:
            folder_name = src_folder.rsplit("/", 1)[-1]
            cur_norm = (it.get("folder") or "").strip("/")
            rel = "" if cur_norm == src_folder else cur_norm[len(src_folder) + 1:]
            raw_dest = f"{dest_norm}/{folder_name}" + (f"/{rel}" if rel else "")
        elif it["id"] in want:
            raw_dest = dest_norm
        else:
            continue
        target_f, f_warns = normalize_folder(raw_dest, it.get("type") or "link", allow_new_root=allow_new_root)
        warnings.extend(f_warns)
        was_trashed = is_trashed(it)
        if was_trashed:
            it.pop("trashed_at", None)
        if it.get("folder") != target_f or was_trashed:
            it["folder"] = target_f
            it["nsfw"] = is_nsfw_folder(target_f)
            sync_item_thumbnail_location(it)
            it["updated_at"] = now_iso()
            moved.append({"id": it["id"], "title": it["title"], "folder": target_f, "restored": was_trashed})
        if franchise and not src_folder and not is_trashed(it):
            _auto_group_franchise(items, it, franchise, warnings)
    collapsed = _collapse_single_anime_subfolders(items) if moved else []
    if moved or collapsed:
        push_undo_snapshot(f"Move {len(moved)} item(s) to {dest_norm}", items_before)
        save_catalog(items)
    return {
        "ok": True,
        "status": "updated" if (moved or collapsed) else "unchanged",
        "moved": moved,
        "collapsed": collapsed,
        "item_count": len(items),
        "warnings": warnings,
        "undo": get_undo_info(),
    }


def set_status_by_ids(
    item_ids: Sequence[str],
    raw_status: str,
    *,
    date: Optional[str] = None,
    note: str = "",
) -> Dict[str, Any]:
    ensure_catalog_files()
    want = set(i for i in item_ids if i)
    items_before = load_catalog()["items"]
    items = load_catalog()["items"]
    updated = []
    for it in items:
        if it["id"] not in want:
            continue
        canon = normalize_status(raw_status, it["folder"], it["type"])
        if record_status_change(it, canon, at=date, note=note):
            it["updated_at"] = now_iso()
            updated.append({
                "id": it["id"],
                "title": it["title"],
                "status": it["status"],
                "status_label": status_label_for_type(it["status"], it["type"], it.get("folder", "")),
                "status_updated_at": it["status_updated_at"],
            })
    if updated:
        label = f"Mark '{updated[0]['title']}' {updated[0]['status_label']}" if len(updated) == 1 else f"Update status on {len(updated)} items"
        push_undo_snapshot(label, items_before)
        save_catalog(items)
    return {
        "ok": True,
        "status": "updated" if updated else "unchanged",
        "updated": updated,
        "undo": get_undo_info(),
    }


def run_cli_capture(argv: Sequence[str]) -> Tuple[int, Dict[str, Any]]:
    """Run manage.py subcommand in-process and capture JSON response."""
    import io
    from contextlib import redirect_stderr, redirect_stdout

    out_buf = io.StringIO()
    err_buf = io.StringIO()
    with CATALOG_LOCK:
        with redirect_stdout(out_buf), redirect_stderr(err_buf):
            try:
                code = main(list(argv))
            except SystemExit as exc:
                code = int(exc.code) if isinstance(exc.code, int) else 1
    out = out_buf.getvalue().strip()
    err = err_buf.getvalue().strip()
    if out:
        try:
            data = json.loads(out)
            if isinstance(data, dict):
                return code, data
            return code, {"ok": code == 0, "data": data}
        except json.JSONDecodeError:
            return code, {"ok": code == 0, "output": out}
    if err:
        try:
            data = json.loads(err)
            if isinstance(data, dict):
                return code, data
        except json.JSONDecodeError:
            return code, {"ok": False, "error": err}
    return code, {"ok": code == 0}


def cmd_build(_args: argparse.Namespace) -> int:
    ensure_catalog_files()
    catalog = load_catalog()
    save_catalog(catalog["items"])
    print(json.dumps({"status": "built", "item_count": len(catalog["items"])}, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="manage.py",
        description="Idempotent catalog & local thumbnail manager for bookmarks.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_add = sub.add_parser("add", help="Idempotently add or update an entry and save its thumbnail locally.")
    p_add.add_argument("--title", help="Display title (optional when --url is given; auto-fetched).")
    p_add.add_argument("--type", help=f"Entry type: {', '.join(sorted(VALID_TYPES))}")
    p_add.add_argument("--folder", help="Canonical folder path, e.g. 'Movies', 'Anime/Movie', 'Books', 'Videos/Tech', 'Stories/Cheesy'.")
    p_add.add_argument("--url", help="Source link (for bookmarks, stories, videos, or official pages).")
    p_add.add_argument("--status", help=f"Status: {', '.join(sorted(VALID_STATUSES))} (also accepts watched/read/listened/used/watching/reading/listening/testing/etc.)")
    p_add.add_argument("--date", help="Date for added/status (YYYY-MM-DD, 'yesterday', '2 days ago', 'Nov 3rd').")
    p_add.add_argument("--status-date", help="Specific date for the status entry.")
    p_add.add_argument("--status-note", help="Optional note for the initial status history entry.")
    p_add.add_argument("--added-at", help="Specific date when item was added.")
    p_add.add_argument("--year", type=int, help="Release year (for movies/series/anime).")
    p_add.add_argument("--rating", type=float, help="Personal or reference rating (0-10).")
    p_add.add_argument("--meta", help="Short metadata string, e.g. '2h 44m · Sci-Fi' or '12 eps · Studio'.")
    p_add.add_argument("--summary", help="Concise description / synopsis.")
    p_add.add_argument("--notes", help="Personal note about why it is saved.")
    p_add.add_argument("--tags", action="append", help="Comma-separated or repeatable tags.")
    p_add.add_argument("--thumbnail", help="Explicit local image path or http(s) image URL.")
    p_add.add_argument("--flow", help="Simple flow for app diagrams, e.g. 'Audio -> Whisper -> Summary -> Notes UI'.")
    p_add.add_argument("--stack", action="append", help="Comma-separated tech stack badges for app diagrams (up to 4).")
    p_add.add_argument("--diagram-spec", help="Path to JSON diagram spec file for app entries.")
    p_add.add_argument("--diagram-json", help="Inline JSON diagram spec string for app entries.")
    p_add.add_argument("--mal-id", help="Optional MyAnimeList numeric ID for exact anime lookup.")
    p_add.add_argument("--franchise", help="Optional anime franchise name; auto-groups into Wishlist/Anime/<Franchise> once 2+ entries exist.")
    p_add.add_argument("--external-id", help="Optional stable external ID (e.g. 'imdb:tt1375666').")
    p_add.add_argument("--id", help="Optional explicit stable entry ID.")
    p_add.add_argument("--nsfw", dest="nsfw", action="store_true", default=None, help="Mark entry as sensitive/private (enables optional UI blur toggle).")
    p_add.add_argument("--no-nsfw", dest="nsfw", action="store_false", help="Explicitly mark entry as non-NSFW.")
    p_add.add_argument("--browser", help="Preferred browser to open links for this item (e.g. 'firefox', 'chrome', 'safari').")
    p_add.add_argument("--url-label", help="Custom display label for the primary source URL.")
    p_add.add_argument("--move", action="store_true", help="If entry already exists in another folder, move it to --folder.")
    p_add.add_argument("--force-title", action="store_true", help="Allow updating title on an existing matched entry.")
    p_add.add_argument("--refresh-thumbnail", action="store_true", help="Re-fetch or re-generate thumbnail even if one exists.")
    p_add.add_argument("--no-fetch", action="store_true", help="Skip internet lookups (generate local SVG fallback if needed).")
    p_add.add_argument("--screenshot", dest="screenshot", action="store_true", default=True, help="Capture a webpage snapshot when no OG preview image exists (default: on).")
    p_add.add_argument("--no-screenshot", dest="screenshot", action="store_false", help="Disable webpage snapshot fallback.")
    p_add.add_argument("--allow-new-root", action="store_true", help="Allow a root folder other than Wishlist/Bookmarks.")
    p_add.add_argument("--dry-run", action="store_true", help="Preview action without modifying files.")
    p_add.set_defaults(func=cmd_add)

    p_edit = sub.add_parser("edit", help="Edit an existing entry matched by ID, title, or URL.")
    p_edit.add_argument("target", help="Entry ID, title, or URL.")
    p_edit.add_argument("--match-year", type=int, help="Optional year to disambiguate duplicate titles.")
    p_edit.add_argument("--match-folder", help="Optional folder prefix to disambiguate duplicate titles.")
    p_edit.add_argument("--title", help="New display title.")
    p_edit.add_argument("--type", help=f"New entry type: {', '.join(sorted(VALID_TYPES))}")
    p_edit.add_argument("--folder", help="Move to a new folder path.")
    p_edit.add_argument("--url", help="Set or replace URL (pass '' to clear).")
    p_edit.add_argument("--status", help=f"New status: {', '.join(sorted(VALID_STATUSES))} (or type-specific verb like watched/read/used/listened).")
    p_edit.add_argument("--status-date", help="Custom date for the status change (YYYY-MM-DD, 'yesterday', '2 days ago', 'Nov 3rd').")
    p_edit.add_argument("--status-note", help="Optional note for the status history entry.")
    p_edit.add_argument("--added-at", help="Update added date (YYYY-MM-DD or flexible date).")
    p_edit.add_argument("--year", type=int)
    p_edit.add_argument("--clear-year", action="store_true")
    p_edit.add_argument("--rating", type=float)
    p_edit.add_argument("--clear-rating", action="store_true")
    p_edit.add_argument("--meta")
    p_edit.add_argument("--summary")
    p_edit.add_argument("--clear-summary", action="store_true")
    p_edit.add_argument("--notes")
    p_edit.add_argument("--clear-notes", action="store_true")
    p_edit.add_argument("--tags", action="append", help="Replace all tags with this comma-separated list.")
    p_edit.add_argument("--add-tags", action="append", help="Add tags without dropping existing tags.")
    p_edit.add_argument("--remove-tags", action="append", help="Remove specified tags.")
    p_edit.add_argument("--franchise", help="Assign anime franchise (auto-groups when 2+ share it).")
    p_edit.add_argument("--mal-id")
    p_edit.add_argument("--external-id")
    p_edit.add_argument("--nsfw", dest="nsfw", action="store_true", default=None)
    p_edit.add_argument("--no-nsfw", dest="nsfw", action="store_false")
    p_edit.add_argument("--browser", help="Preferred browser to open links for this item (pass '' to clear).")
    p_edit.add_argument("--clear-browser", action="store_true", help="Clear preferred browser for this item.")
    p_edit.add_argument("--url-label", help="Custom display label for the primary source URL.")
    p_edit.add_argument("--clear-url-label", action="store_true", help="Clear custom source URL label (revert to auto).")
    p_edit.add_argument("--thumbnail", help="Replace thumbnail from local file or http(s) URL.")
    p_edit.add_argument("--refresh-thumbnail", action="store_true", help="Re-fetch poster/preview or regenerate diagram.")
    p_edit.add_argument("--flow", help="Update app diagram linear flow.")
    p_edit.add_argument("--stack", action="append", help="Update app diagram stack badges.")
    p_edit.add_argument("--diagram-spec", help="Update app diagram from JSON spec file.")
    p_edit.add_argument("--diagram-json", help="Update app diagram from inline JSON spec.")
    p_edit.add_argument("--no-fetch", action="store_true")
    p_edit.add_argument("--screenshot", dest="screenshot", action="store_true", default=True)
    p_edit.add_argument("--no-screenshot", dest="screenshot", action="store_false")
    p_edit.add_argument("--allow-new-root", action="store_true")
    p_edit.add_argument("--dry-run", action="store_true")
    p_edit.set_defaults(func=cmd_edit)

    p_prev = sub.add_parser("preview", help="Read-only metadata & thumbnail preview without modifying the catalog.")
    p_prev.add_argument("--url")
    p_prev.add_argument("--title")
    p_prev.add_argument("--type", default="movie")
    p_prev.add_argument("--year", type=int)
    p_prev.add_argument("--mal-id")
    p_prev.set_defaults(func=cmd_preview)

    p_list = sub.add_parser("list", help="List entries with optional filters.")
    p_list.add_argument("--folder")
    p_list.add_argument("--type")
    p_list.add_argument("--status")
    p_list.add_argument("--tag")
    p_list.add_argument("--query")
    p_list.add_argument("--json", action="store_true")
    p_list.set_defaults(func=cmd_list)

    p_tree = sub.add_parser("tree", help="Show compact folder tree with counts (no empty folders).")
    p_tree.set_defaults(func=cmd_tree)

    p_get = sub.add_parser("get", help="Print full JSON details for one entry (ID, title, or URL).")
    p_get.add_argument("id", help="Entry ID, title, or URL.")
    p_get.add_argument("--year", type=int)
    p_get.add_argument("--folder")
    p_get.set_defaults(func=cmd_get)

    p_move = sub.add_parser("move", help="Move an entry (ID, title, or URL) or entire folder to a new folder.")
    p_move.add_argument("id", nargs="?", help="Entry ID, title, or URL to move.")
    p_move.add_argument("--from-folder", help="Move all entries under this folder prefix.")
    p_move.add_argument("--folder", required=True, help="Destination folder path.")
    p_move.add_argument("--allow-new-root", action="store_true")
    p_move.set_defaults(func=cmd_move)

    p_rm = sub.add_parser("remove", help="Remove an entry (ID, title, or URL) and delete its local thumbnail.")
    p_rm.add_argument("id", help="Entry ID, title, or URL.")
    p_rm.add_argument("--year", type=int, help="Optional year to disambiguate duplicate titles.")
    p_rm.add_argument("--folder", help="Optional folder prefix to disambiguate duplicate titles.")
    p_rm.add_argument("--ignore-missing", action="store_true")
    p_rm.add_argument("--keep-empty-parent", action="store_true", help="Do not collapse lonely anime franchise subfolder.")
    p_rm.add_argument("--dry-run", action="store_true")
    p_rm.set_defaults(func=cmd_remove)

    p_r = sub.add_parser("refresh", help="Refresh latest ratings, episode counts, airing status, summaries, and missing thumbnails.")
    p_r.add_argument("target", nargs="?", help="Optional entry ID, title, or URL to refresh.")
    p_r.add_argument("--folder", help="Refresh only entries under this folder.")
    p_r.add_argument("--type", help=f"Refresh only entries of this type: {', '.join(sorted(VALID_TYPES))}")
    p_r.add_argument("--status", help=f"Refresh only entries with this status: {', '.join(sorted(VALID_STATUSES))}")
    p_r.add_argument("--year", type=int, help="Optional year to disambiguate duplicate titles.")
    p_r.add_argument("--stale-days", type=float, help="Only refresh entries not updated in this many days.")
    p_r.add_argument("--ids", action="append", help="Refresh only specific item ID(s).")
    p_r.add_argument("--thumbnails", action="store_true", help="Also re-download existing valid thumbnails/posters.")
    p_r.add_argument("--screenshot", dest="screenshot", action="store_true", default=True)
    p_r.add_argument("--no-screenshot", dest="screenshot", action="store_false")
    p_r.add_argument("--dry-run", action="store_true", help="Show what would change without writing files.")
    p_r.set_defaults(func=cmd_refresh)

    p_ref = sub.add_parser("refresh-thumbnails", help="Refresh missing/fallback thumbnails (or a target / --all).")
    p_ref.add_argument("target", nargs="?", help="Optional entry ID, title, or URL.")
    p_ref.add_argument("--id", help="Refresh only one entry ID.")
    p_ref.add_argument("--all", action="store_true", help="Refresh every entry thumbnail.")
    p_ref.add_argument("--screenshot", dest="screenshot", action="store_true", default=True)
    p_ref.add_argument("--no-screenshot", dest="screenshot", action="store_false")
    p_ref.set_defaults(func=cmd_refresh_thumbnails)

    p_prune = sub.add_parser("prune", help="Delete orphaned files in assets/thumbnails/.")
    p_prune.add_argument("--dry-run", action="store_true")
    p_prune.set_defaults(func=cmd_prune)

    p_ver = sub.add_parser("verify", help="Verify catalog integrity, local thumbnails, and sync.")
    p_ver.set_defaults(func=cmd_verify)

    p_org = sub.add_parser("organize", help="Dissolve legacy roots and collapse lonely single-item Anime subfolders.")
    p_org.add_argument("--dry-run", action="store_true")
    p_org.set_defaults(func=cmd_organize)

    p_st = sub.add_parser("status", help="Set an item's status with optional custom/relative date and note.")
    p_st.add_argument("target", help="Entry ID, title, or URL.")
    p_st.add_argument("status", help="New status (wishlisted, in-progress, complete, abandoned, bookmarked, or watched/read/etc.).")
    p_st.add_argument("--date", help="Date for status change (YYYY-MM-DD, '2 days ago', 'yesterday', 'Nov 3rd').")
    p_st.add_argument("--note", help="Optional note for this status change.")
    p_st.add_argument("--match-year", type=int)
    p_st.add_argument("--match-folder")
    p_st.add_argument("--dry-run", action="store_true")
    p_st.set_defaults(func=cmd_status)

    p_hist = sub.add_parser("history", help="View or edit an item's status change history.")
    p_hist.add_argument("target", help="Entry ID, title, or URL.")
    p_hist.add_argument("--add", help="Append a historical status entry.")
    p_hist.add_argument("--edit-index", type=int, help="Edit entry at chronological index.")
    p_hist.add_argument("--delete-index", type=int, help="Delete entry at chronological index.")
    p_hist.add_argument("--status", help="New status when editing an entry.")
    p_hist.add_argument("--date", help="Date for added/edited entry.")
    p_hist.add_argument("--note", help="Optional note for added/edited entry.")
    p_hist.set_defaults(func=cmd_history)

    p_mig = sub.add_parser("migrate", help="Idempotently migrate catalog to latest schema (v3 with progress tracking).")
    p_mig.add_argument("--dry-run", action="store_true")
    p_mig.set_defaults(func=cmd_migrate)

    p_prog = sub.add_parser("progress", help="View or update progress (time, multi-season episodes, or preface/main book pages).")
    p_prog.add_argument("target", help="Entry ID, title, or URL.")
    p_prog.add_argument("--time", help="Current timestamp (e.g. 3:45, 1:12:00, 45m, seconds).")
    p_prog.add_argument("--duration", help="Total duration (e.g. 12:45, 2:07:00, 127m, seconds).")
    p_prog.add_argument("--season", type=int, help="Current season number (1-indexed).")
    p_prog.add_argument("--episode", type=int, help="Episodes watched in current season.")
    p_prog.add_argument("--mark-complete", action="store_true", help="Mark the selected season as watched/complete.")
    p_prog.add_argument("--mark-unwatched", action="store_true", help="Reset/unmark the selected season as unwatched.")
    p_prog.add_argument("--seasons-json", help="JSON array of seasons: '[{\"season\":1,\"episodes\":12}]'.")
    p_prog.add_argument("--preface", help="Preface pages read (integer or Roman numeral e.g. xii).")
    p_prog.add_argument("--total-preface", help="Total preface pages (integer or Roman numeral e.g. xxiv).")
    p_prog.add_argument("--page", type=int, help="Current main page read.")
    p_prog.add_argument("--total-pages", type=int, help="Total main pages.")
    p_prog.add_argument("--clear", action="store_true", help="Clear progress metadata.")
    p_prog.set_defaults(func=cmd_progress)

    p_undo = sub.add_parser("undo", help="Undo the most recent catalog mutation.")
    p_undo.set_defaults(func=cmd_undo)

    p_redo = sub.add_parser("redo", help="Redo the most recently undone catalog mutation.")
    p_redo.set_defaults(func=cmd_redo)

    p_build = sub.add_parser("build", help="Rebuild data/catalog.js from data/entries.json.")
    p_build.set_defaults(func=cmd_build)

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except CatalogError as exc:
        print(json.dumps({"status": "error", "error": str(exc)}, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
