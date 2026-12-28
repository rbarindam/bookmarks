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
DATA_DIR = STORAGE_DIR / "data"
ENTRIES_PATH = DATA_DIR / "entries.json"
CATALOG_JS_PATH = DATA_DIR / "catalog.js"
THUMBNAILS_DIR = STORAGE_DIR / "assets" / "thumbnails"
PRIVATE_THUMBNAILS_DIR = THUMBNAILS_DIR / ".private"
UNDO_DIR = DATA_DIR / "undo"
MAX_UNDO_SNAPSHOTS = 10
CATALOG_VERSION = 2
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

VALID_LINK_KINDS = {"link", "buy", "watch", "read", "listen"}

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
    "link": "Links",
    "links": "Links",
}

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
        "porn": "Porn",
        "adult": "Porn",
        "nsfw": "Porn",
    },
}

MEDIA_TYPES = {"movie", "series", "anime", "anime-movie", "book"}
NSFW_SEGMENTS = {"porn", "nsfw", "xxx", "hentai"}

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
    if canon == "complete":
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


def normalize_custom_link(raw_url: str, label: str = "", kind: str = "link") -> Dict[str, str]:
    clean_url = (raw_url or "").strip()
    parsed = urllib.parse.urlsplit(clean_url)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        raise CatalogError(f"Invalid link URL '{raw_url}': only http:// and https:// URLs are supported.")
    clean_label = re.sub(r"\s+", " ", (label or "").strip())
    if not clean_label:
        clean_label = derive_link_label(clean_url)
    clean_kind = (kind or "link").strip().lower()
    if clean_kind not in VALID_LINK_KINDS:
        clean_kind = "link"
    return {"url": clean_url, "label": clean_label[:32], "kind": clean_kind}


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


def save_catalog(items: List[Dict[str, Any]], version: int = CATALOG_VERSION) -> None:
    with catalog_file_lock():
        catalog = {"version": version, "items": sort_items(items)}
        json_text = json.dumps(catalog, ensure_ascii=False, indent=2) + "\n"
        atomic_write_text(ENTRIES_PATH, json_text)
        atomic_write_text(CATALOG_JS_PATH, render_catalog_js(catalog))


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
    # If restoring reverses a privacy toggle, move the thumbnail file back to match the restored path.
    for it in restored_items:
        rel = str(it.get("thumbnail") or "")
        if not rel or rel.startswith(("http://", "https://")):
            continue
        target = resolve_storage_path(rel)
        if target.exists() or THUMBNAILS_DIR.resolve() not in target.parents:
            continue
        alt_dir = THUMBNAILS_DIR if target.parent.resolve() == PRIVATE_THUMBNAILS_DIR.resolve() else PRIVATE_THUMBNAILS_DIR
        alt_path = alt_dir / target.name
        if alt_path.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(alt_path), str(target))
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
            if item.get("external_id") and item.get("external_id") == external_id:
                return item
    if normalized_url:
        for item in items:
            if item.get("normalized_url") and item.get("normalized_url") == normalized_url:
                return item
    title_key = normalize_title_key(title)
    if title_key:
        for item in items:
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
    """Collapse lonely single-item Anime/<Franchise> subfolders back to Anime."""
    counts: Dict[str, List[Dict[str, Any]]] = {}
    for it in items:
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
    if host == "vimeo.com" or host.endswith(".vimeo.com"):
        return "video"
    if host in {"music.apple.com", "podcasts.apple.com", "open.spotify.com", "spotify.com", "spoti.fi"}:
        if host == "podcasts.apple.com" or any(tok in url.lower() for tok in ("podcast", "/show/", "/episode/")):
            return "podcast"
        return "audio"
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


def _http_fetch(
    url: str,
    *,
    method: str = "GET",
    headers: Optional[Dict[str, str]] = None,
    data: Optional[bytes] = None,
    max_bytes: int = MAX_IMAGE_BYTES,
    timeout: int = HTTP_TIMEOUT,
    allow_truncate: bool = False,
) -> Tuple[bytes, str, str]:
    _assert_public_url(url)
    host = urllib.parse.urlsplit(url).hostname or ""
    default_ua = WIKIMEDIA_USER_AGENT if host.endswith(("wikipedia.org", "wikimedia.org")) else USER_AGENT
    req_headers = {"User-Agent": default_ua, "Accept": "*/*"}
    if headers:
        req_headers.update(headers)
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
    for base in (THUMBNAILS_DIR, PRIVATE_THUMBNAILS_DIR):
        if not base.exists():
            continue
        for f in sorted(base.iterdir()):
            if f.is_file() and f.name != ".DS_Store":
                files.append(f)
    return files


def sync_item_thumbnail_location(item: Dict[str, Any]) -> bool:
    """Ensure an item's thumbnail lives in .private/ when nsfw=True, and root thumbnails/ otherwise."""
    thumb = str(item.get("thumbnail") or "").strip()
    if not thumb or thumb.startswith(("http://", "https://")):
        return False
    src = resolve_storage_path(thumb)
    thumbs_root = THUMBNAILS_DIR.resolve()
    target_dir = (PRIVATE_THUMBNAILS_DIR if item.get("nsfw") else THUMBNAILS_DIR).resolve()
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
    for base in (THUMBNAILS_DIR, PRIVATE_THUMBNAILS_DIR):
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
            data, content_type, _ = _http_fetch(image_url, headers=headers, max_bytes=MAX_IMAGE_BYTES)
            return save_thumbnail_bytes(item_id, data, content_type)
        except urllib.error.HTTPError as exc:
            last_exc = exc
            if exc.code not in (408, 429, 500, 502, 503, 504) or attempt >= attempts:
                raise
        except (urllib.error.URLError, TimeoutError, socket.timeout, ConnectionError, OSError) as exc:
            last_exc = exc
            if attempt >= attempts:
                raise
        time.sleep(min(0.5 * (2 ** (attempt - 1)), 2.0))
    if last_exc is not None:
        raise last_exc
    raise RuntimeError("Failed to download thumbnail")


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
        self.in_title = False
        self.title_parts: List[str] = []

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        tag = tag.lower()
        attr_map = {k.lower(): (v or "").strip() for k, v in attrs}
        if tag == "meta":
            key = (attr_map.get("property") or attr_map.get("name") or "").lower()
            content = attr_map.get("content", "")
            if key and content:
                unescaped = html.unescape(content)
                if key not in self.meta:
                    self.meta[key] = unescaped
                if key in {"keywords", "article:tag", "video:tag", "og:video:tag"}:
                    self.meta_multi.setdefault(key, []).append(unescaped)
        elif tag == "link":
            rel = attr_map.get("rel", "").lower()
            href = attr_map.get("href", "")
            if rel in {"image_src", "apple-touch-icon"} and href and rel not in self.links:
                self.links[rel] = html.unescape(href)
        elif tag == "title":
            self.in_title = True

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "title":
            self.in_title = False

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title_parts.append(data)

    @property
    def title(self) -> str:
        return re.sub(r"\s+", " ", html.unescape("".join(self.title_parts))).strip()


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


def fetch_page_preview(url: str) -> Dict[str, str]:
    result: Dict[str, str] = {}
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
        try:
            oembed_url = "https://vimeo.com/api/oembed.json?url=" + urllib.parse.quote(url, safe="")
            data = _http_json(oembed_url)
            if data.get("thumbnail_url"):
                result["image_url"] = str(data["thumbnail_url"])
            if data.get("title"):
                result["title"] = str(data["title"]).strip()
            if data.get("description"):
                result["summary"] = strip_html(str(data["description"]))
            result["source"] = "vimeo"
            return result
        except Exception:
            pass

    if host == "music.apple.com":
        am_preview = fetch_apple_music_preview(url)
        if am_preview:
            return am_preview

    raw, content_type, final_url = _http_fetch(
        url,
        headers={"Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.5"},
        max_bytes=MAX_HTML_BYTES,
        allow_truncate=True,
    )
    if "html" not in content_type and content_type != "":
        return result
    text = raw.decode("utf-8", errors="replace")
    parser = _MetaParser()
    parser.feed(text)

    for key in ("og:image:secure_url", "og:image", "twitter:image", "twitter:image:src"):
        if parser.meta.get(key):
            result["image_url"] = urllib.parse.urljoin(final_url, parser.meta[key])
            break
    if not result.get("image_url") and parser.links.get("image_src"):
        result["image_url"] = urllib.parse.urljoin(final_url, parser.links["image_src"])

    title = parser.meta.get("og:title") or parser.meta.get("twitter:title") or parser.title
    if title:
        result["title"] = title[:160]
    desc = (
        parser.meta.get("og:description")
        or parser.meta.get("twitter:description")
        or parser.meta.get("description")
    )
    if desc:
        result["summary"] = strip_html(desc)
    site = parser.meta.get("og:site_name")
    if site:
        result["meta"] = site[:80]
    page_tags: List[str] = []
    seen_tags = set()
    for tag_key in ("article:tag", "video:tag", "og:video:tag", "keywords"):
        for raw_val in parser.meta_multi.get(tag_key, []):
            for part in re.split(r"[,;|]", raw_val):
                tc = normalize_tag_value(part)
                if tc and len(tc) <= 32 and tc not in seen_tags and len(page_tags) < 8:
                    page_tags.append(tc)
                    seen_tags.add(tc)
    if page_tags:
        result["tags"] = page_tags  # type: ignore[assignment]
    result["source"] = "og-preview"
    return result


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
            return {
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
              status
              nextAiringEpisode { episode }
              averageScore
              genres
              description(asHtml: false)
              siteUrl
              coverImage { extraLarge large }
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
            return {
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
    except Exception:
        pass
    return None


def lookup_series(title: str, year: Optional[int]) -> Optional[Dict[str, Any]]:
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
            return {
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
    except Exception:
        pass
    return lookup_wikipedia_fallback(title, year, "TV series")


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
            return {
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


def lookup_movie(title: str, year: Optional[int] = None) -> Optional[Dict[str, Any]]:
    """Lookup movie poster, tags, and synopsis via Wikipedia REST summary, enriched with iTunes genres."""
    # 1. Wikipedia REST summary (respects Wikimedia User-Agent policy; returns official posters & synopsis)
    wiki = lookup_wikipedia_fallback(title, year, "film")
    itunes = lookup_itunes_movie(title, year)
    if wiki and wiki.get("image_url"):
        if not wiki.get("tags") and itunes and itunes.get("tags"):
            wiki["tags"] = list(itunes["tags"])
        if not wiki.get("tags"):
            wiki["tags"] = extract_tags_from_summary(
                wiki.get("summary") or "",
                meta=wiki.get("meta") or "",
                title=title,
                item_type="movie",
            )
        return wiki

    # 2. Fallback: iTunes Search API (US storefront)
    if itunes:
        if not itunes.get("tags"):
            itunes["tags"] = extract_tags_from_summary(
                itunes.get("summary") or "",
                meta=itunes.get("meta") or "",
                title=title,
                item_type="movie",
            )
        return itunes
    return wiki


def lookup_book(title: str, year: Optional[int] = None, author: str = "") -> Optional[Dict[str, Any]]:
    """Lookup book cover, author, year, rating, pages, and summary via Open Library."""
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
            return {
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
    except Exception:
        pass
    return lookup_wikipedia_fallback(title, year, "book")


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
) -> Tuple[str, str, str, str, Dict[str, Any]]:
    """Return (thumbnail_relpath, thumbnail_kind, thumbnail_source, aspect, enriched_meta)."""
    enriched: Dict[str, Any] = {}

    # 1. Explicit thumbnail argument (local file or remote URL)
    if thumbnail_arg:
        if re.match(r"^https?://", thumbnail_arg, re.I):
            try:
                rel, aspect = download_and_save_thumbnail(item_id, thumbnail_arg, referer=url)
                kind = "diagram" if item_type == "app" else ("poster" if item_type in MEDIA_TYPES else "preview")
                return rel, kind, "explicit-url", aspect, enriched
            except Exception as exc:
                warnings.append(f"Failed to download explicit --thumbnail URL ({exc}); falling back.")
        else:
            rel, aspect = copy_local_thumbnail(item_id, thumbnail_arg)
            kind = "diagram" if item_type == "app" else ("poster" if item_type in MEDIA_TYPES else "preview")
            return rel, kind, "local-file", aspect, enriched

    # 2. App wishlist -> generated architecture diagram SVG
    if item_type == "app":
        spec = diagram_spec or build_default_diagram_spec(title, summary, flow, tags, stack=stack)
        svg_bytes = render_diagram_svg(title, spec)
        rel, aspect = save_thumbnail_bytes(item_id, svg_bytes, "image/svg+xml")
        enriched["diagram_spec"] = spec
        return rel, "diagram", "generated-diagram", aspect, enriched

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
            for field in ("external_id", "year", "rating", "summary", "tags", "meta", "url"):
                if info.get(field) not in (None, "", []):
                    enriched[field] = info[field]
            image_url = info.get("image_url") or ""
            if image_url:
                try:
                    rel, aspect = download_and_save_thumbnail(item_id, image_url)
                    return rel, "poster", str(info.get("source") or "poster-api"), aspect, enriched
                except Exception as exc:
                    warnings.append(f"Poster download from {info.get('source')} failed ({exc}); using fallback SVG.")

    # 4. Link / Bookmark / Story / Video -> fetch OG/YouTube/Vimeo preview image
    if url and not no_fetch:
        page_reachable = False
        try:
            preview = fetch_page_preview(url)
            page_reachable = True
            for field in ("summary", "meta"):
                if preview.get(field):
                    enriched[field] = preview[field]
            if preview.get("title"):
                enriched["page_title"] = preview["title"]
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

    # 5. Clean local SVG fallback (never broken, upgradeable later via refresh-thumbnails)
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
        if getattr(args, "add_link", None):
            links = list(existing.get("links") or [])
            for raw_lnk in args.add_link:
                lnk = normalize_custom_link(raw_lnk)
                if not any(x.get("url") == lnk["url"] for x in links):
                    links.append(lnk)
            if links != (existing.get("links") or []):
                existing["links"] = links
                changed_fields.append("links")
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
            )
            existing["thumbnail"] = rel
            existing["thumbnail_kind"] = kind
            existing["thumbnail_source"] = source
            existing["aspect"] = aspect
            changed_fields.append("thumbnail")
            if enriched.get("diagram_spec"):
                existing["diagram_spec"] = enriched["diagram_spec"]
            for field in ("external_id", "year", "rating", "summary", "meta", "url"):
                if enriched.get(field) not in (None, "") and existing.get(field) in (None, ""):
                    existing[field] = enriched[field]
                    if field == "url":
                        _, nurl = normalize_url(enriched["url"])
                        existing["normalized_url"] = nurl
                        existing["domain"] = extract_domain(enriched["url"])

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
    final_summary = raw_summary if args.summary else clean_summary(raw_summary, max_len=320)
    init_links: List[Dict[str, str]] = []
    for raw_lnk in getattr(args, "add_link", None) or []:
        lnk = normalize_custom_link(raw_lnk)
        if not any(x["url"] == lnk["url"] for x in init_links):
            init_links.append(lnk)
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
        "links": init_links,
        "year": year if year is not None else enriched.get("year"),
        "rating": round(rating, 1) if rating is not None else enriched.get("rating"),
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
        "added_at": added_ts,
        "updated_at": ts,
    }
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

    if getattr(args, "add_link", None) or getattr(args, "remove_link", None):
        cur_links = list(match.get("links") or [])
        for raw_lnk in getattr(args, "add_link", None) or []:
            lnk = normalize_custom_link(raw_lnk)
            if not any(x.get("url") == lnk["url"] for x in cur_links):
                cur_links.append(lnk)
        for drop_pat in getattr(args, "remove_link", None) or []:
            pat = drop_pat.strip().lower()
            cur_links = [
                x for x in cur_links
                if pat not in (x.get("label") or "").lower() and pat not in (x.get("url") or "").lower()
            ]
        if cur_links != (match.get("links") or []):
            _set("links", cur_links)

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
            clash = next((it for it in items if it["id"] != match["id"] and it.get("normalized_url") == norm), None)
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
        )
        match["thumbnail"] = rel
        match["thumbnail_kind"] = kind
        match["thumbnail_source"] = source
        match["aspect"] = aspect
        changed.append("thumbnail")
        if enriched.get("diagram_spec"):
            match["diagram_spec"] = enriched["diagram_spec"]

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

        if item_type in MEDIA_TYPES:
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
                for field in ("summary", "meta"):
                    if preview.get(field):
                        val = preview[field]
                        if field == "summary":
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
                    img_url = preview.get("image_url") or ""
                    got_thumb = False
                    if img_url:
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
        elif item_type == "app" and args.thumbnails and not args.dry_run:
            spec = it.get("diagram_spec") or build_default_diagram_spec(it["title"], it.get("summary") or "", None, it.get("tags") or [])
            old_thumb = it.get("thumbnail")
            rel, aspect = save_thumbnail_bytes(it["id"], render_diagram_svg(it["title"], spec), "image/svg+xml")
            it["thumbnail"] = rel
            it["aspect"] = aspect
            changes["thumbnail"] = {"from": old_thumb, "to": rel}

        # Enrich tags via secondary sources or description fallback; add any newly found tags
        cur_tags = list(changes["tags"]["to"]) if (args.dry_run and changes.get("tags")) else list(it.get("tags") or [])
        auto_tags = enrich_tags_for_item(
            title=it["title"],
            item_type=item_type,
            summary=str(enriched.get("summary") or it.get("summary") or ""),
            meta=str(enriched.get("meta") or it.get("meta") or ""),
            year=it.get("year"),
            existing_tags=cur_tags,
            lookup_online=(item_type in MEDIA_TYPES),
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
        )
        it["thumbnail"] = rel
        it["thumbnail_kind"] = kind
        it["thumbnail_source"] = new_source
        it["aspect"] = aspect
        it["updated_at"] = now_iso()
        if enriched.get("diagram_spec"):
            it["diagram_spec"] = enriched["diagram_spec"]
        if enriched.get("page_title") and it.get("url"):
            slug_fallback = _title_from_url_fallback(it["url"])
            if normalize_title_key(it.get("title", "")) == normalize_title_key(slug_fallback):
                it["title"] = enriched["page_title"]
        for field in ("external_id", "year", "rating", "summary", "meta"):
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

        nurl = it.get("normalized_url") or ""
        if nurl:
            if nurl in seen_urls:
                errors.append(f"Duplicate normalized URL between '{seen_urls[nurl]}' and '{iid}': {nurl}")
            seen_urls[nurl] = iid

        ext_id = it.get("external_id") or ""
        if ext_id:
            if ext_id in seen_ext:
                errors.append(f"Duplicate external_id between '{seen_ext[ext_id]}' and '{iid}': {ext_id}")
            seen_ext[ext_id] = iid

        folder = it.get("folder") or ""
        if not folder or "//" in folder or folder.startswith("/") or folder.endswith("/"):
            errors.append(f"Invalid folder path on '{iid}': '{folder}'")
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
                if bool(it.get("nsfw")) and not in_private:
                    warnings.append(f"Private item '{iid}' thumbnail is not in assets/thumbnails/.private/: {thumb}")
                elif not bool(it.get("nsfw")) and in_private:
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


def cmd_link(args: argparse.Namespace) -> int:
    ensure_catalog_files()
    items = load_catalog()["items"]
    match, ambiguous = resolve_target(items, args.target)
    if ambiguous:
        return _print_ambiguous(args.target, ambiguous)
    if not match:
        print(json.dumps({"ok": False, "status": "not-found", "target": args.target}, indent=2))
        return 1
    before_items = load_catalog()["items"]
    cur_links = list(match.get("links") or [])
    changed = False

    if args.action == "add":
        lnk = normalize_custom_link(args.value, label=args.label or "", kind=args.kind or "link")
        existing_idx = next((i for i, x in enumerate(cur_links) if x.get("url") == lnk["url"]), None)
        if existing_idx is not None:
            if cur_links[existing_idx] != lnk:
                cur_links[existing_idx] = lnk
                changed = True
        else:
            cur_links.append(lnk)
            changed = True
    elif args.action == "remove":
        val = args.value.strip()
        if val.isdigit() and 0 <= int(val) < len(cur_links):
            cur_links.pop(int(val))
            changed = True
        else:
            pat = val.lower()
            kept = [
                x for x in cur_links
                if pat not in (x.get("label") or "").lower() and pat not in (x.get("url") or "").lower()
            ]
            if len(kept) != len(cur_links):
                cur_links = kept
                changed = True
    else:
        raise CatalogError(f"Unknown link action '{args.action}'.")

    if changed:
        match["links"] = cur_links
        match["updated_at"] = now_iso()
        push_undo_snapshot(f"Update links on '{match['title']}'", before_items)
        save_catalog(items)
    print(
        json.dumps(
            {
                "ok": True,
                "status": "updated" if changed else "unchanged",
                "id": match["id"],
                "title": match["title"],
                "links": match.get("links") or [],
            },
            indent=2,
        )
    )
    return 0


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

        if "links" not in it or not isinstance(it.get("links"), list):
            it["links"] = []
            item_changes.append("links: []")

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
    if (changes or before_version != CATALOG_VERSION) and not dry_run:
        push_undo_snapshot("Migrate catalog to v2", load_catalog()["items"])
        save_catalog(items, version=CATALOG_VERSION)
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


def cmd_migrate(args: argparse.Namespace) -> int:
    print(json.dumps(migrate_v2(dry_run=bool(args.dry_run)), ensure_ascii=False, indent=2))
    return 0


def cmd_undo(_args: argparse.Namespace) -> int:
    res = undo_last_action()
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res.get("ok") else 1


def cmd_redo(_args: argparse.Namespace) -> int:
    res = redo_last_action()
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res.get("ok") else 1


def remove_items_by_ids(item_ids: Sequence[str], *, keep_empty_parent: bool = False) -> Dict[str, Any]:
    """Programmatically remove one or more entries with a single undo snapshot."""
    ensure_catalog_files()
    want = set(i for i in item_ids if i)
    if not want:
        return {"ok": True, "status": "unchanged", "removed": [], "item_count": len(load_catalog()["items"])}
    items_before = load_catalog()["items"]
    items = load_catalog()["items"]
    to_remove = [it for it in items if it["id"] in want]
    if not to_remove:
        return {"ok": True, "status": "not-found", "removed": [], "item_count": len(items)}

    thumbs = [it.get("thumbnail") or "" for it in to_remove if it.get("thumbnail")]
    label = f"Remove '{to_remove[0]['title']}'" if len(to_remove) == 1 else f"Remove {len(to_remove)} items"
    push_undo_snapshot(label, items_before, backup_thumbs=thumbs)

    kept = [it for it in items if it["id"] not in want]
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


def move_items_by_ids(
    item_ids: Sequence[str],
    to_folder: str,
    *,
    allow_new_root: bool = False,
    franchise: Optional[str] = None,
) -> Dict[str, Any]:
    ensure_catalog_files()
    want = set(i for i in item_ids if i)
    items_before = load_catalog()["items"]
    items = load_catalog()["items"]
    moved = []
    warnings: List[str] = []
    for it in items:
        if it["id"] not in want:
            continue
        target_f, f_warns = normalize_folder(to_folder, it.get("type") or "link", allow_new_root=allow_new_root)
        warnings.extend(f_warns)
        if it.get("folder") != target_f:
            it["folder"] = target_f
            it["nsfw"] = is_nsfw_folder(target_f)
            sync_item_thumbnail_location(it)
            it["updated_at"] = now_iso()
            moved.append({"id": it["id"], "title": it["title"], "folder": target_f})
        if franchise:
            _auto_group_franchise(items, it, franchise, warnings)
    collapsed = _collapse_single_anime_subfolders(items) if moved else []
    if moved or collapsed:
        push_undo_snapshot(f"Move {len(moved)} item(s) to {to_folder}", items_before)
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
    p_add.add_argument("--add-link", action="append", help="Attach a custom watch/purchase/extra URL (auto-shortened label).")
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
    p_edit.add_argument("--add-link", action="append", help="Add a custom link URL (label auto-shortened).")
    p_edit.add_argument("--remove-link", action="append", help="Remove custom link(s) matching label or URL fragment.")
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

    p_lnk = sub.add_parser("link", help="Add or remove shortened custom links (watch/buy/read/listen).")
    p_lnk.add_argument("action", choices=["add", "remove"])
    p_lnk.add_argument("target", help="Entry ID, title, or URL.")
    p_lnk.add_argument("value", help="URL (for add) or label/URL fragment/index (for remove).")
    p_lnk.add_argument("--label", help="Optional custom short label (auto-derived from URL if omitted).")
    p_lnk.add_argument("--kind", default="link", choices=sorted(VALID_LINK_KINDS))
    p_lnk.set_defaults(func=cmd_link)

    p_mig = sub.add_parser("migrate", help="Idempotently migrate v1 catalog to unified v2 Bookmark schema.")
    p_mig.add_argument("--dry-run", action="store_true")
    p_mig.set_defaults(func=cmd_migrate)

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
