#!/usr/bin/env python3
"""Local in-house CRUD server for Bookmarks.

Run with:
    .venv/bin/python main.py
or press Run in PyCharm. Opening index.html via file:// still works as a read-only fallback.
"""

from __future__ import annotations

import argparse
import atexit
import base64
import errno
import functools
import http.server
import json
import mimetypes
import os
import re
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import webbrowser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import manage

ROOT_DIR = Path(__file__).resolve().parent
AUTH_SRC_PATH = ROOT_DIR / "tools" / "bookmarks_auth.swift"
AUTH_BIN_PATH = ROOT_DIR / "bin" / "bookmarks-auth"
ALLOWED_STATIC_FILES = {"index.html", "styles.css", "app.js", "data/entries.json", "data/catalog.js"}
ALLOWED_PREFIXES = ("assets/thumbnails/",)
MAX_BODY_BYTES = 12 * 1024 * 1024
ALLOWED_UPLOAD_EXTS = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/webp": ".webp",
    "image/gif": ".gif",
    "image/svg+xml": ".svg",
}

POPULAR_BROWSERS: List[Dict[str, Any]] = [
    {
        "id": "safari",
        "label": "Safari",
        "paths": [
            "/Applications/Safari.app",
            "/System/Volumes/Preboot/Cryptexes/App/System/Applications/Safari.app",
        ],
    },
    {"id": "chrome", "label": "Google Chrome", "paths": ["/Applications/Google Chrome.app"]},
    {"id": "firefox", "label": "Firefox", "paths": ["/Applications/Firefox.app"]},
    {"id": "arc", "label": "Arc", "paths": ["/Applications/Arc.app"]},
    {"id": "brave", "label": "Brave", "paths": ["/Applications/Brave Browser.app"]},
    {"id": "edge", "label": "Microsoft Edge", "paths": ["/Applications/Microsoft Edge.app"]},
    {"id": "opera", "label": "Opera", "paths": ["/Applications/Opera.app"]},
    {"id": "vivaldi", "label": "Vivaldi", "paths": ["/Applications/Vivaldi.app"]},
    {"id": "zen", "label": "Zen Browser", "paths": ["/Applications/Zen Browser.app", "/Applications/Zen.app"]},
    {"id": "orion", "label": "Orion", "paths": ["/Applications/Orion.app"]},
    {"id": "duckduckgo", "label": "DuckDuckGo", "paths": ["/Applications/DuckDuckGo.app"]},
    {"id": "chromium", "label": "Chromium", "paths": ["/Applications/Chromium.app"]},
    {"id": "tor", "label": "Tor Browser", "paths": ["/Applications/Tor Browser.app"]},
    {"id": "waterfox", "label": "Waterfox", "paths": ["/Applications/Waterfox.app"]},
    {"id": "librewolf", "label": "LibreWolf", "paths": ["/Applications/LibreWolf.app"]},
]

_DETECTED_BROWSERS: Optional[List[Dict[str, str]]] = None


def detect_installed_browsers(force_refresh: bool = False) -> List[Dict[str, str]]:
    """Detect popular browsers installed on macOS in /Applications or ~/Applications."""
    global _DETECTED_BROWSERS
    if _DETECTED_BROWSERS is not None and not force_refresh:
        return _DETECTED_BROWSERS
    home_apps = Path.home() / "Applications"
    found: List[Dict[str, str]] = []
    for entry in POPULAR_BROWSERS:
        app_path = ""
        for raw_path in entry["paths"]:
            p = Path(raw_path)
            if p.exists():
                app_path = str(p)
                break
            if raw_path.startswith("/Applications/"):
                user_p = home_apps / p.name
                if user_p.exists():
                    app_path = str(user_p)
                    break
        if app_path:
            found.append({"id": entry["id"], "label": entry["label"], "path": app_path})
    _DETECTED_BROWSERS = found
    return found


def open_url_in_browser(url: str, browser_id: str) -> Tuple[bool, Dict[str, Any]]:
    """Validate an http(s) URL and open it in the specified installed browser on macOS."""
    raw_url = str(url or "").strip()
    if not raw_url:
        return False, {"ok": False, "error": "Missing 'url'."}
    parsed = urllib.parse.urlsplit(raw_url)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        return False, {"ok": False, "error": "Only http:// and https:// URLs can be opened."}
    norm_id = manage.normalize_browser(browser_id)
    if not norm_id:
        return False, {"ok": False, "error": "Missing 'browser'."}
    browsers = detect_installed_browsers()
    match = next((b for b in browsers if b["id"] == norm_id), None)
    if not match:
        return False, {"ok": False, "error": f"Browser '{browser_id}' is not installed on this system."}
    try:
        subprocess.Popen(
            ["open", "-a", match["path"], "--", raw_url],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except Exception as exc:
        return False, {"ok": False, "error": f"Failed to launch {match['label']}: {exc}"}
    return True, {"ok": True, "browser": match["id"], "label": match["label"], "url": raw_url}

mimetypes.add_type("image/svg+xml", ".svg")
mimetypes.add_type("image/webp", ".webp")
mimetypes.add_type("application/javascript", ".js")


class CatalogRequestHandler(http.server.SimpleHTTPRequestHandler):
    """Serve the Bookmarks web UI, local thumbnails, and localhost-only CRUD APIs."""

    def __init__(self, *args, directory: Optional[str] = None, **kwargs):
        super().__init__(*args, directory=directory or str(ROOT_DIR), **kwargs)

    def translate_path(self, path: str) -> str:
        parsed = urllib.parse.urlsplit(path).path
        clean = urllib.parse.unquote(parsed)
        rel = clean.lstrip("/")
        if rel == "data/entries.json":
            return str(manage.ENTRIES_PATH)
        if rel == "data/catalog.js":
            return str(manage.CATALOG_JS_PATH)
        if rel.startswith("assets/thumbnails/"):
            if ".." not in Path(rel).parts:
                candidate = manage.resolve_storage_path(rel)
                if manage.THUMBNAILS_DIR.resolve() in candidate.parents:
                    return str(candidate)
            return str(manage.THUMBNAILS_DIR / "__not_found__")
        return super().translate_path(path)

    def _is_allowed_relpath(self, raw_path: str) -> bool:
        parsed = urllib.parse.urlsplit(raw_path).path
        clean = urllib.parse.unquote(parsed)
        if clean == "/":
            return True
        rel = clean.lstrip("/")
        if ".." in Path(rel).parts or rel.startswith("."):
            return False
        if rel in ALLOWED_STATIC_FILES:
            return True
        return any(rel.startswith(prefix) and not rel.endswith("/") for prefix in ALLOWED_PREFIXES)

    def _is_local_host(self) -> bool:
        host = (self.headers.get("Host") or "").strip().lower()
        if not host:
            return True
        hostname = host.split(":", 1)[0]
        if host.startswith("["):
            hostname = host.split("]", 1)[0] + "]"
        return hostname in {"127.0.0.1", "localhost", "[::1]"}

    def _is_same_origin_mutation(self) -> bool:
        if not self._is_local_host():
            return False
        origin = (self.headers.get("Origin") or "").strip().lower()
        if origin:
            parsed = urllib.parse.urlsplit(origin)
            if parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
                return False
        return self.headers.get("X-Bookmarks-Local") == "1" or bool(origin)

    def _send_json(self, status: int, payload: Dict[str, Any]) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store, max-age=0")
        self.end_headers()
        self.wfile.write(raw)

    def _read_json_body(self) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        raw_len = self.headers.get("Content-Length") or "0"
        try:
            length = int(raw_len)
        except ValueError:
            return None, "Invalid Content-Length."
        if length < 0 or length > MAX_BODY_BYTES:
            return None, "Request payload too large."
        if length == 0:
            return {}, None
        body = self.rfile.read(length)
        try:
            data = json.loads(body.decode("utf-8"))
        except Exception:
            return None, "Invalid JSON body."
        if not isinstance(data, dict):
            return None, "JSON body must be an object."
        return data, None

    def _require_local_mutation(self) -> bool:
        if not self._is_same_origin_mutation():
            self._send_json(403, {"ok": False, "error": "Forbidden: local same-origin request required."})
            return False
        return True

    def _catalog_snapshot(self) -> Dict[str, Any]:
        manage.ensure_catalog_files()
        manage.purge_expired_trash()
        cat = manage.load_catalog()
        return {
            "ok": True,
            "version": int(cat.get("version") or manage.CATALOG_VERSION),
            "items": cat.get("items") or [],
            "folder_meta": cat.get("folder_meta") or {},
            "undo": manage.get_undo_info(),
            "browsers": [{"id": b["id"], "label": b["label"]} for b in detect_installed_browsers()],
        }

    def do_GET(self) -> None:
        if not self._is_local_host():
            self.send_error(403, "Forbidden")
            return
        parsed = urllib.parse.urlsplit(self.path)
        path = urllib.parse.unquote(parsed.path)
        if path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        if path == "/api/catalog":
            self._send_json(200, self._catalog_snapshot())
            return
        if path == "/api/browsers":
            browsers = [{"id": b["id"], "label": b["label"]} for b in detect_installed_browsers()]
            self._send_json(200, {"ok": True, "browsers": browsers})
            return
        if path == "/api/skills":
            reg = ROOT_DIR / "skills" / "registry.json"
            if reg.exists():
                self._send_json(200, json.loads(reg.read_text(encoding="utf-8")))
            else:
                self._send_json(200, {"skills": []})
            return
        if path == "/api/auth/status":
            self._send_json(200, {"ok": True, **LOCK_MONITOR.snapshot()})
            return
        if path == "/api/auth/events":
            self._stream_auth_events()
            return
        if not self._is_allowed_relpath(self.path):
            self.send_error(404, "Not found")
            return
        super().do_GET()

    def _stream_auth_events(self) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store, no-cache")
        self.send_header("Connection", "keep-alive")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()

        def _send_sse(event_name: str, payload: Dict[str, Any]) -> None:
            raw = f"event: {event_name}\ndata: {json.dumps(payload)}\n\n".encode("utf-8")
            self.wfile.write(raw)
            self.wfile.flush()

        try:
            snap = LOCK_MONITOR.snapshot()
            seen_epoch = int(snap["lock_epoch"])
            _send_sse("ready", snap)
            while True:
                new_epoch, screen_locked, source, stopping = LOCK_MONITOR.wait_for_change(seen_epoch, timeout=15.0)
                if stopping:
                    break
                if new_epoch != seen_epoch:
                    seen_epoch = new_epoch
                    _send_sse("locked", {
                        "lock_epoch": new_epoch,
                        "screen_locked": screen_locked,
                        "source": source or "screen_locked",
                    })
                else:
                    self.wfile.write(b": keepalive\n\n")
                    self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            return

    def do_HEAD(self) -> None:
        if not self._is_local_host() or not self._is_allowed_relpath(self.path):
            self.send_error(404, "Not found")
            return
        super().do_HEAD()

    def do_POST(self) -> None:
        if not self._require_local_mutation():
            return
        parsed = urllib.parse.urlsplit(self.path)
        path = urllib.parse.unquote(parsed.path)
        body, err = self._read_json_body()
        if err:
            self._send_json(400, {"ok": False, "error": err})
            return
        assert body is not None

        try:
            # Create bookmark
            if path == "/api/items":
                argv = ["add"]
                for flag, key in (
                    ("--title", "title"),
                    ("--type", "type"),
                    ("--folder", "folder"),
                    ("--url", "url"),
                    ("--status", "status"),
                    ("--meta", "meta"),
                    ("--summary", "summary"),
                    ("--date", "date"),
                    ("--status-date", "status_date"),
                    ("--status-note", "status_note"),
                    ("--added-at", "added_at"),
                    ("--franchise", "franchise"),
                    ("--mal-id", "mal_id"),
                    ("--thumbnail", "thumbnail"),
                    ("--flow", "flow"),
                    ("--browser", "browser"),
                    ("--url-label", "url_label"),
                ):
                    val = body.get(key)
                    if val is not None and str(val).strip() != "":
                        argv += [flag, str(val).strip()]
                if body.get("notes") is not None and str(body.get("notes")).strip() != "":
                    argv.append(f"--notes={str(body.get('notes')).strip()}")
                if body.get("year") not in (None, ""):
                    argv += ["--year", str(int(body["year"]))]
                if body.get("rating") not in (None, ""):
                    argv += ["--rating", str(float(body["rating"]))]
                tags = body.get("tags")
                if isinstance(tags, list):
                    joined = ",".join(str(t).strip() for t in tags if str(t).strip())
                    if joined:
                        argv += ["--tags", joined]
                elif isinstance(tags, str) and tags.strip():
                    argv += ["--tags", tags.strip()]
                stack = body.get("stack")
                if isinstance(stack, list):
                    joined = ",".join(str(s).strip() for s in stack if str(s).strip())
                    if joined:
                        argv += ["--stack", joined]
                elif isinstance(stack, str) and stack.strip():
                    argv += ["--stack", stack.strip()]
                if body.get("nsfw") is True:
                    argv.append("--nsfw")
                elif body.get("nsfw") is False:
                    argv.append("--no-nsfw")
                if body.get("no_fetch") is True:
                    argv.append("--no-fetch")

                before_items = manage.load_catalog()["items"]
                code, res = manage.run_cli_capture(argv)
                if code == 0 and res.get("status") == "created":
                    if isinstance(body.get("progress"), dict) and body["progress"]:
                        try:
                            manage.update_item_progress(res["id"], body["progress"])
                        except manage.CatalogError:
                            pass
                    manage.push_undo_snapshot(f"Add '{res.get('title')}'", before_items)
                self._send_json(200 if code == 0 else 400, {**res, "undo": manage.get_undo_info()})
                return

            # Update folder description metadata (for hero description editor)
            if path == "/api/folders/meta":
                folder = str(body.get("folder") or "").strip()
                desc = str(body.get("description") or "")
                res = manage.set_folder_description(folder, desc)
                self._send_json(200, res)
                return

            # Update item progress (POST alias for convenience)
            m = re.match(r"^/api/items/([^/]+)/progress$", path)
            if m:
                item_id = m.group(1)
                res = manage.update_item_progress(item_id, body)
                self._send_json(200 if res.get("ok") else 400, res)
                return

            # Quick status update
            m = re.match(r"^/api/items/([^/]+)/status$", path)
            if m:
                item_id = m.group(1)
                status = str(body.get("status") or "").strip()
                if not status:
                    self._send_json(400, {"ok": False, "error": "Missing 'status'."})
                    return
                argv = ["status", item_id, status]
                if body.get("date"):
                    argv += ["--date", str(body["date"]).strip()]
                if body.get("note") is not None:
                    argv += ["--note", str(body["note"]).strip()]
                code, res = manage.run_cli_capture(argv)
                self._send_json(200 if code == 0 else 400, {**res, "undo": manage.get_undo_info()})
                return

            # Reorder status history entries
            m = re.match(r"^/api/items/([^/]+)/history/reorder$", path)
            if m:
                item_id = m.group(1)
                raw_order = body.get("order")
                if not isinstance(raw_order, list):
                    self._send_json(400, {"ok": False, "error": "Provide 'order' index list."})
                    return
                try:
                    order = [int(x) for x in raw_order]
                except (TypeError, ValueError):
                    self._send_json(400, {"ok": False, "error": "Order indices must be integers."})
                    return
                res = manage.reorder_status_history(item_id, order)
                self._send_json(200 if res.get("ok") else 400, res)
                return

            # Add status history entry
            m = re.match(r"^/api/items/([^/]+)/history$", path)
            if m:
                item_id = m.group(1)
                st = str(body.get("status") or "").strip()
                if not st:
                    self._send_json(400, {"ok": False, "error": "Missing 'status'."})
                    return
                argv = ["history", item_id, "--add", st]
                if body.get("date"):
                    argv += ["--date", str(body["date"]).strip()]
                if body.get("note"):
                    argv += ["--note", str(body["note"]).strip()]
                code, res = manage.run_cli_capture(argv)
                self._send_json(200 if code == 0 else 400, {**res, "undo": manage.get_undo_info()})
                return

            # Upload or replace thumbnail (local image base64, image URL, or auto re-fetch)
            m = re.match(r"^/api/items/([^/]+)/thumbnail$", path)
            if m:
                item_id = m.group(1)
                if body.get("refresh") is True:
                    code, res = manage.run_cli_capture(["edit", item_id, "--refresh-thumbnail"])
                    self._send_json(200 if code == 0 else 400, {**res, "undo": manage.get_undo_info()})
                    return

                img_url = str(body.get("url") or "").strip()
                data_url = str(body.get("data_url") or "").strip()
                raw_b64 = str(body.get("data_base64") or "").strip()
                filename = str(body.get("filename") or "").strip()

                if data_url or raw_b64:
                    ext = ""
                    if data_url.startswith("data:") and ";base64," in data_url:
                        header, b64_part = data_url.split(",", 1)
                        mime = header[5:].split(";", 1)[0].strip().lower()
                        ext = ALLOWED_UPLOAD_EXTS.get(mime, "")
                        raw_b64 = b64_part.strip()
                    if not ext and filename:
                        suf = Path(filename).suffix.lower()
                        if suf in {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"}:
                            ext = ".jpg" if suf == ".jpeg" else suf
                    if not ext:
                        ext = ".png"
                    try:
                        img_bytes = base64.b64decode(raw_b64, validate=False)
                    except Exception:
                        self._send_json(400, {"ok": False, "error": "Invalid base64 image data."})
                        return
                    if not img_bytes:
                        self._send_json(400, {"ok": False, "error": "Uploaded image is empty."})
                        return
                    if len(img_bytes) > manage.MAX_IMAGE_BYTES:
                        self._send_json(400, {"ok": False, "error": f"Image exceeds {manage.MAX_IMAGE_BYTES // (1024 * 1024)} MB limit."})
                        return
                    with tempfile.TemporaryDirectory(prefix="bookmarks-thumb-") as tmpdir:
                        tmp_path = Path(tmpdir) / f"upload{ext}"
                        tmp_path.write_bytes(img_bytes)
                        code, res = manage.run_cli_capture(["edit", item_id, "--thumbnail", str(tmp_path)])
                    self._send_json(200 if code == 0 else 400, {**res, "undo": manage.get_undo_info()})
                    return

                if img_url:
                    code, res = manage.run_cli_capture(["edit", item_id, "--thumbnail", img_url])
                    self._send_json(200 if code == 0 else 400, {**res, "undo": manage.get_undo_info()})
                    return

                self._send_json(400, {"ok": False, "error": "Provide an uploaded image, image URL, or refresh: true."})
                return

            # Refresh single item
            m = re.match(r"^/api/items/([^/]+)/refresh$", path)
            if m:
                item_id = m.group(1)
                argv = ["refresh", item_id]
                if body.get("thumbnails") is True:
                    argv.append("--thumbnails")
                code, res = manage.run_cli_capture(argv)
                self._send_json(200 if code == 0 else 400, res)
                return

            # Bulk actions
            if path == "/api/bulk":
                action = str(body.get("action") or "").strip()
                ids = [str(x) for x in (body.get("ids") or []) if str(x).strip()]
                folders = [str(x).strip().strip("/") for x in (body.get("folders") or []) if str(x).strip().strip("/")]
                if not ids and not folders:
                    self._send_json(400, {"ok": False, "error": "Provide non-empty 'ids' or 'folders'."})
                    return
                if action == "remove":
                    res = manage.remove_items_by_ids(ids, folders=folders)
                    self._send_json(200, res)
                    return
                if action == "trash":
                    res = manage.trash_items_by_ids(ids, folders=folders)
                    self._send_json(200, res)
                    return
                if action == "restore":
                    to_folder = str(body.get("folder") or "").strip() or None
                    allow_new_root = bool(body.get("allow_new_root"))
                    res = manage.restore_items_by_ids(ids, to_folder=to_folder, allow_new_root=allow_new_root, folders=folders)
                    self._send_json(200, res)
                    return
                if action == "move":
                    folder = str(body.get("folder") or "").strip()
                    if not folder:
                        self._send_json(400, {"ok": False, "error": "Missing 'folder'."})
                        return
                    allow_new_root = bool(body.get("allow_new_root"))
                    res = manage.move_items_by_ids(ids, folder, allow_new_root=allow_new_root, folders=folders)
                    self._send_json(200, res)
                    return
                if action == "set_status":
                    status = str(body.get("status") or "").strip()
                    res = manage.set_status_by_ids(ids, status, date=body.get("date"), note=str(body.get("note") or ""))
                    self._send_json(200, res)
                    return
                if action == "refresh":
                    argv = ["refresh"]
                    for iid in ids:
                        argv += ["--ids", iid]
                    if body.get("thumbnails") is True:
                        argv.append("--thumbnails")
                    code, res = manage.run_cli_capture(argv)
                    self._send_json(200 if code == 0 else 400, res)
                    return
                self._send_json(400, {"ok": False, "error": f"Unknown bulk action '{action}'."})
                return

            # Trash maintenance endpoints
            if path == "/api/trash/cleanup":
                ids = [str(x) for x in (body.get("ids") or []) if str(x).strip()]
                folders = [str(x).strip().strip("/") for x in (body.get("folders") or []) if str(x).strip().strip("/")]
                raw_days = body.get("days")
                days = manage.TRASH_CLEANUP_DAYS
                if raw_days not in (None, ""):
                    try:
                        days = max(0, int(raw_days))
                    except (TypeError, ValueError):
                        self._send_json(400, {"ok": False, "error": "Invalid 'days' value."})
                        return
                res = manage.cleanup_trash(days=days, item_ids=ids or None, folders=folders or None)
                self._send_json(200, res)
                return
            if path == "/api/trash/empty":
                res = manage.empty_trash()
                self._send_json(200, res)
                return

            # Maintenance endpoints
            if path == "/api/organize":
                code, res = manage.run_cli_capture(["organize"])
                self._send_json(200 if code == 0 else 400, {**res, "undo": manage.get_undo_info()})
                return
            if path == "/api/refresh":
                argv = ["refresh"]
                if body.get("folder"):
                    argv += ["--folder", str(body["folder"])]
                if body.get("type"):
                    argv += ["--type", str(body["type"])]
                if body.get("status"):
                    argv += ["--status", str(body["status"])]
                if body.get("thumbnails") is True:
                    argv.append("--thumbnails")
                code, res = manage.run_cli_capture(argv)
                self._send_json(200 if code == 0 else 400, res)
                return
            if path == "/api/refresh-thumbnails":
                code, res = manage.run_cli_capture(["refresh-thumbnails"])
                self._send_json(200 if code == 0 else 400, res)
                return
            if path == "/api/prune":
                code, res = manage.run_cli_capture(["prune"])
                self._send_json(200 if code == 0 else 400, res)
                return
            if path == "/api/verify":
                code, res = manage.run_cli_capture(["verify"])
                self._send_json(200 if code == 0 else 400, res)
                return
            if path == "/api/undo":
                res = manage.undo_last_action()
                self._send_json(200 if res.get("ok") else 400, res)
                return
            if path == "/api/redo":
                res = manage.redo_last_action()
                self._send_json(200 if res.get("ok") else 400, res)
                return
            if path == "/api/auth/private":
                ok, res = authenticate_device_owner("Authenticate to show private bookmarks.")
                self._send_json(200 if ok else 401, {**res, **LOCK_MONITOR.snapshot()})
                return
            if path == "/api/shutdown":
                with manage.CATALOG_LOCK:
                    pass
                LOCK_MONITOR.stop()
                self._send_json(200, {"ok": True})
                threading.Thread(target=self.server.shutdown, daemon=True).start()
                return

            # Open a URL in a specific installed browser
            if path == "/api/open-link":
                ok, res = open_url_in_browser(str(body.get("url") or ""), str(body.get("browser") or ""))
                self._send_json(200 if ok else 400, res)
                return

            self._send_json(404, {"ok": False, "error": f"Unknown API endpoint: {path}"})
        except manage.CatalogError as exc:
            self._send_json(400, {"ok": False, "error": str(exc)})
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": f"Server error: {exc}"})

    def do_PATCH(self) -> None:
        if not self._require_local_mutation():
            return
        parsed = urllib.parse.urlsplit(self.path)
        path = urllib.parse.unquote(parsed.path)
        body, err = self._read_json_body()
        if err:
            self._send_json(400, {"ok": False, "error": err})
            return
        assert body is not None

        try:
            # Update item progress
            m = re.match(r"^/api/items/([^/]+)/progress$", path)
            if m:
                item_id = m.group(1)
                res = manage.update_item_progress(item_id, body)
                self._send_json(200 if res.get("ok") else 400, res)
                return

            # Edit status history entry
            m = re.match(r"^/api/items/([^/]+)/history/(\d+)$", path)
            if m:
                item_id, idx = m.group(1), m.group(2)
                argv = ["history", item_id, "--edit-index", idx]
                if body.get("status"):
                    argv += ["--status", str(body["status"]).strip()]
                if body.get("date"):
                    argv += ["--date", str(body["date"]).strip()]
                if "note" in body:
                    argv += ["--note", str(body["note"] or "")]
                code, res = manage.run_cli_capture(argv)
                self._send_json(200 if code == 0 else 400, {**res, "undo": manage.get_undo_info()})
                return

            # Edit item fields
            m = re.match(r"^/api/items/([^/]+)$", path)
            if m:
                item_id = m.group(1)
                argv = ["edit", item_id]
                for flag, key in (
                    ("--title", "title"),
                    ("--type", "type"),
                    ("--folder", "folder"),
                    ("--meta", "meta"),
                    ("--status", "status"),
                    ("--status-date", "status_date"),
                    ("--status-note", "status_note"),
                    ("--added-at", "added_at"),
                    ("--franchise", "franchise"),
                    ("--thumbnail", "thumbnail"),
                    ("--flow", "flow"),
                ):
                    if key in body and body[key] is not None and str(body[key]).strip() != "":
                        argv += [flag, str(body[key]).strip()]
                if "url" in body:
                    argv += ["--url", str(body["url"] or "").strip()]
                if "summary" in body:
                    val = str(body["summary"] or "").strip()
                    argv += ["--summary", val] if val else ["--clear-summary"]
                if "notes" in body:
                    val = str(body["notes"] or "").strip()
                    argv.append(f"--notes={val}" if val else "--clear-notes")
                if "year" in body:
                    if body["year"] in (None, ""):
                        argv.append("--clear-year")
                    else:
                        argv += ["--year", str(int(body["year"]))]
                if "rating" in body:
                    if body["rating"] in (None, ""):
                        argv.append("--clear-rating")
                    else:
                        argv += ["--rating", str(float(body["rating"]))]
                if "tags" in body:
                    tags = body["tags"]
                    joined = ",".join(str(t).strip() for t in tags if str(t).strip()) if isinstance(tags, list) else str(tags or "").strip()
                    argv += ["--tags", joined]
                if "stack" in body:
                    stack = body["stack"]
                    joined = ",".join(str(s).strip() for s in stack if str(s).strip()) if isinstance(stack, list) else str(stack or "").strip()
                    if joined:
                        argv += ["--stack", joined]
                if body.get("nsfw") is True:
                    argv.append("--nsfw")
                elif body.get("nsfw") is False:
                    argv.append("--no-nsfw")
                if "browser" in body:
                    b_val = str(body["browser"] or "").strip()
                    argv += ["--browser", b_val] if b_val else ["--clear-browser"]
                if "url_label" in body:
                    lbl_val = str(body["url_label"] or "").strip()
                    argv += ["--url-label", lbl_val] if lbl_val else ["--clear-url-label"]
                if body.get("refresh_thumbnail") is True:
                    argv.append("--refresh-thumbnail")

                code, res = manage.run_cli_capture(argv)
                if code == 0 and "progress" in body:
                    prog_payload = body.get("progress")
                    if prog_payload is None:
                        manage.update_item_progress(item_id, {"clear": True})
                    elif isinstance(prog_payload, dict):
                        manage.update_item_progress(item_id, prog_payload)
                self._send_json(200 if code == 0 else 400, {**res, "undo": manage.get_undo_info()})
                return

            self._send_json(404, {"ok": False, "error": f"Unknown API endpoint: {path}"})
        except manage.CatalogError as exc:
            self._send_json(400, {"ok": False, "error": str(exc)})
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": f"Server error: {exc}"})

    def do_DELETE(self) -> None:
        if not self._require_local_mutation():
            return
        parsed = urllib.parse.urlsplit(self.path)
        path = urllib.parse.unquote(parsed.path)

        try:
            m = re.match(r"^/api/items/([^/]+)/history/(\d+)$", path)
            if m:
                item_id, idx = m.group(1), m.group(2)
                code, res = manage.run_cli_capture(["history", item_id, "--delete-index", idx])
                self._send_json(200 if code == 0 else 400, {**res, "undo": manage.get_undo_info()})
                return

            m = re.match(r"^/api/items/([^/]+)$", path)
            if m:
                item_id = m.group(1)
                res = manage.remove_items_by_ids([item_id])
                self._send_json(200 if res.get("ok") else 400, res)
                return

            self._send_json(404, {"ok": False, "error": f"Unknown API endpoint: {path}"})
        except manage.CatalogError as exc:
            self._send_json(400, {"ok": False, "error": str(exc)})
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": f"Server error: {exc}"})

    def end_headers(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        path = urllib.parse.urlsplit(self.path).path
        if path.startswith("/api/") or path in {"/", "/index.html", "/styles.css", "/app.js", "/data/entries.json", "/data/catalog.js"}:
            self.send_header("Cache-Control", "no-store, max-age=0")
        else:
            self.send_header("Cache-Control", "public, max-age=3600")
        super().end_headers()

    def log_message(self, format: str, *args) -> None:
        if len(args) >= 2 and str(args[1]) not in {"200", "304"}:
            super().log_message(format, *args)


class ThreadedTCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def handle_error(self, request: Any, client_address: Any) -> None:
        exc = sys.exc_info()[1]
        if isinstance(exc, (BrokenPipeError, ConnectionResetError, ConnectionAbortedError)):
            return
        if isinstance(exc, OSError) and exc.errno in {errno.EPIPE, errno.ECONNRESET, errno.ECONNABORTED}:
            return
        super().handle_error(request, client_address)


class DeviceLockMonitor:
    """Watches macOS screen lock / sleep events via `bin/bookmarks-auth --watch-lock`."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._cond = threading.Condition(self._lock)
        self._stopping = False
        self._proc: Optional[subprocess.Popen[str]] = None
        self._thread: Optional[threading.Thread] = None
        self._lock_epoch = 0
        self._screen_locked = False
        self._watch_active = False
        self._last_source: Optional[str] = None

    def snapshot(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "lock_epoch": self._lock_epoch,
                "screen_locked": self._screen_locked,
                "watch_active": self._watch_active,
                "last_lock_source": self._last_source,
            }

    def wait_for_change(self, seen_epoch: int, timeout: float = 15.0) -> Tuple[int, bool, Optional[str], bool]:
        with self._cond:
            if not self._stopping and self._lock_epoch == seen_epoch:
                self._cond.wait(timeout=timeout)
            return self._lock_epoch, self._screen_locked, self._last_source, self._stopping

    def start(self) -> None:
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._stopping = False
            self._thread = threading.Thread(target=self._run, name="bookmarks-lock-monitor", daemon=True)
            self._thread.start()

    def stop(self) -> None:
        with self._cond:
            self._stopping = True
            proc = self._proc
            self._proc = None
            self._watch_active = False
            self._cond.notify_all()
        if proc is not None:
            try:
                if proc.stdin:
                    proc.stdin.close()
            except Exception:
                pass
            try:
                proc.terminate()
                proc.wait(timeout=2)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass

    def _run(self) -> None:
        while True:
            with self._lock:
                if self._stopping:
                    return
            _ensure_auth_binary()
            if not AUTH_BIN_PATH.exists():
                time.sleep(5.0)
                continue
            proc: Optional[subprocess.Popen[str]] = None
            try:
                proc = subprocess.Popen(
                    [str(AUTH_BIN_PATH), "--watch-lock"],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    text=True,
                    bufsize=1,
                )
            except Exception:
                time.sleep(5.0)
                continue
            with self._cond:
                if self._stopping:
                    try:
                        proc.terminate()
                    except Exception:
                        pass
                    return
                self._proc = proc
            try:
                assert proc.stdout is not None
                for raw_line in proc.stdout:
                    line = raw_line.strip()
                    if not line:
                        continue
                    try:
                        msg = json.loads(line)
                    except Exception:
                        continue
                    if not isinstance(msg, dict):
                        continue
                    evt = str(msg.get("event") or "")
                    source = str(msg.get("source") or "") or None
                    with self._cond:
                        if evt == "ready":
                            self._watch_active = True
                            if msg.get("locked") is True:
                                self._screen_locked = True
                        elif evt == "locked":
                            self._screen_locked = True
                            self._lock_epoch += 1
                            self._last_source = source or "screen_locked"
                            self._cond.notify_all()
                        elif evt == "unlocked":
                            self._screen_locked = False
            except Exception:
                pass
            finally:
                with self._cond:
                    if self._proc is proc:
                        self._proc = None
                    self._watch_active = False
                try:
                    if proc.stdin:
                        proc.stdin.close()
                except Exception:
                    pass
                try:
                    proc.wait(timeout=1)
                except Exception:
                    try:
                        proc.kill()
                    except Exception:
                        pass
            with self._lock:
                if self._stopping:
                    return
            time.sleep(2.0)


LOCK_MONITOR = DeviceLockMonitor()
atexit.register(LOCK_MONITOR.stop)


def _ensure_auth_binary() -> None:
    needs_build = not AUTH_BIN_PATH.exists()
    if not needs_build and AUTH_SRC_PATH.exists():
        try:
            needs_build = AUTH_BIN_PATH.stat().st_mtime < AUTH_SRC_PATH.stat().st_mtime
        except OSError:
            needs_build = False
    if not needs_build:
        return
    if not AUTH_SRC_PATH.exists():
        return
    try:
        AUTH_BIN_PATH.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            ["swiftc", "-O", str(AUTH_SRC_PATH), "-o", str(AUTH_BIN_PATH)],
            check=True,
            capture_output=True,
        )
    except Exception:
        pass


def authenticate_device_owner(reason: str = "Authenticate to show private bookmarks.") -> Tuple[bool, Dict[str, Any]]:
    """Prompt macOS Touch ID / Face ID / device passcode via bin/bookmarks-auth."""
    _ensure_auth_binary()
    if not AUTH_BIN_PATH.exists():
        return False, {
            "ok": False,
            "authenticated": False,
            "error": "Device authentication helper (bin/bookmarks-auth) is unavailable.",
        }
    try:
        proc = subprocess.run(
            [str(AUTH_BIN_PATH), reason],
            capture_output=True,
            text=True,
            timeout=125,
        )
    except subprocess.TimeoutExpired:
        return False, {"ok": False, "authenticated": False, "cancelled": True, "error": "Authentication timed out."}
    except Exception as exc:
        return False, {"ok": False, "authenticated": False, "error": f"Authentication error: {exc}"}

    raw = (proc.stdout or "").strip()
    if raw:
        try:
            data = json.loads(raw)
            if isinstance(data, dict):
                return bool(data.get("authenticated")), data
        except Exception:
            pass
    err_msg = (proc.stderr or "").strip() or "Authentication failed."
    return False, {"ok": False, "authenticated": False, "error": err_msg}


def serve(port: int = 8000, open_browser: bool = False) -> None:
    manage.ensure_catalog_files()
    manage.purge_expired_trash()
    _ensure_auth_binary()
    LOCK_MONITOR.start()
    handler = functools.partial(CatalogRequestHandler, directory=str(ROOT_DIR))
    httpd = None
    chosen_port = port
    for candidate in range(port, port + 25):
        try:
            httpd = ThreadedTCPServer(("localhost", candidate), handler)
            chosen_port = candidate
            break
        except OSError:
            continue
    if httpd is None:
        raise RuntimeError(f"Could not bind to any port in {port}..{port + 24}.")

    browsers = detect_installed_browsers(force_refresh=True)
    browser_note = ", ".join(b["label"] for b in browsers) if browsers else "none detected"
    auth_note = "Touch ID / device auth: ready" if AUTH_BIN_PATH.exists() else "Touch ID / device auth: unavailable"
    url = f"http://localhost:{chosen_port}/"
    print(f"Bookmarks running at {url}")
    print(f"Data dir: {manage.STORAGE_DIR}")
    print(f"Browsers detected: {browser_note}")
    print(f"In-house CRUD mode · {auth_note} · Use the power button or Ctrl+C to stop.")
    if open_browser:
        webbrowser.open(url)
    try:
        with httpd:
            httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        LOCK_MONITOR.stop()


def main() -> None:
    parser = argparse.ArgumentParser(description="Serve the local Bookmarks CRUD web app.")
    parser.add_argument("--port", type=int, default=8000, help="Starting port on localhost (default: 8000).")
    parser.add_argument("--open", action="store_true", help="Open Bookmarks in the default browser.")
    args = parser.parse_args()
    serve(port=args.port, open_browser=args.open)


if __name__ == "__main__":
    main()
