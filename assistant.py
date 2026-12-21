#!/usr/bin/env python3
"""On-device Apple Intelligence orchestrator for Bookmarks plain-text UI commands.

Uses macOS 27 FoundationModels via bin/bookmarks-ai with a two-stage
Route -> Extract architecture tuned specifically for small (~3B) on-device models:
1. Deterministic pre-extraction of URLs, date expressions, typos, and candidate items.
2. Constrained enum routing (bookmarks-ai route).
3. Tiny per-skill schema extraction (bookmarks-ai extract).
4. Deterministic Python grounding (exact URL preservation, Python date math,
   strict screen-context scoping, and confirmation gates for bulk deletes).
5. Execution via manage.py with automatic 1-click Undo snapshots.
"""

from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import manage

ROOT_DIR = Path(__file__).resolve().parent
AI_BIN_PATH = ROOT_DIR / "bin" / "bookmarks-ai"
AI_SRC_PATH = ROOT_DIR / "tools" / "bookmarks_ai.swift"

PENDING_LOCK = threading.Lock()
PENDING_PLANS: Dict[str, Dict[str, Any]] = {}
PENDING_TTL_SECONDS = 600

TYPO_MAP = {
    "reogranize": "reorganize",
    "reorganise": "reorganize",
    "reorginize": "reorganize",
    "whishlist": "wishlist",
    "wishist": "wishlist",
    "wathced": "watched",
    "watced": "watched",
    "abandoend": "abandoned",
    "abandonded": "abandoned",
    "delte": "delete",
    "dlete": "delete",
    "remvoe": "remove",
    "refreh": "refresh",
    "refersh": "refresh",
    "bookamrk": "bookmark",
    "bookmared": "bookmarked",
}

CURRENT_SCOPE_WORDS = re.compile(
    r"\b(this|these|those|them|it|current|filtered|shown|visible|on screen|here|remove all|delete all|refresh all|move all)\b",
    re.I,
)
ALL_CATALOG_WORDS = re.compile(r"\b(everything|entire catalog|whole catalog|all items|every item|full catalog)\b", re.I)
ADD_LINK_HINT_WORDS = re.compile(
    r"\b(add\s+link|attach\s+link|purchase\s+link|buy\s+link|watch\s+link|read\s+link|listen\s+link|amazon\s+link|netflix\s+link|where\s+to\s+watch|where\s+to\s+buy)\b",
    re.I,
)
EXPLICIT_CUSTOM_LABEL_WORDS = re.compile(r"\b(label(?:ed)?|called|name\s+it|named)\b", re.I)
URL_RE = re.compile(r"https?://[^\s<>\"']+", re.I)


MODEL_CHOICES: List[Dict[str, str]] = [
    {"id": "apple-on-device", "label": "Apple · On-Device", "short": "On-Device", "provider": "apple", "backend": "on-device"},
    {"id": "groq-gpt-oss-120b", "label": "Groq · GPT-OSS 120B", "short": "Groq", "provider": "groq", "model": "openai/gpt-oss-120b"},
    {"id": "gemini-helium-low", "label": "Gemini · Helium Low", "short": "Helium L", "provider": "gemini", "effort": "low"},
    {"id": "gemini-helium-medium", "label": "Gemini · Helium Medium", "short": "Helium M", "provider": "gemini", "effort": "medium"},
]
MODEL_MAP: Dict[str, Dict[str, str]] = {m["id"]: m for m in MODEL_CHOICES}
DEFAULT_MODEL_ID = "apple-on-device"
GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_DEFAULT_MODEL = "openai/gpt-oss-120b"


def _env_candidate_paths() -> Tuple[Path, ...]:
    return (
        manage.STORAGE_DIR / "secrets" / ".env",
        ROOT_DIR / ".env",
    )


def _load_env_file() -> None:
    """Load simple KEY=VALUE entries from iCloud Bookmarks/secrets/.env (or local .env fallback)."""
    for env_path in _env_candidate_paths():
        if not env_path.exists():
            continue
        try:
            for raw_line in env_path.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, val = line.split("=", 1)
                key = key.strip()
                val = val.strip().strip("\"'")
                if key and key not in os.environ:
                    os.environ[key] = val
        except OSError:
            pass


def _get_groq_api_key() -> str:
    _load_env_file()
    return (os.environ.get("GROQ_API_KEY") or "").strip()


def normalize_model_id(model_id: Optional[str]) -> str:
    raw = str(model_id or "").strip().lower()
    if raw in MODEL_MAP:
        return raw
    aliases = {
        "on-device": "apple-on-device",
        "apple": "apple-on-device",
        "groq": "groq-gpt-oss-120b",
        "gpt-oss-120b": "groq-gpt-oss-120b",
        "openai/gpt-oss-120b": "groq-gpt-oss-120b",
        "helium-low": "gemini-helium-low",
        "gemini-low": "gemini-helium-low",
        "helium-medium": "gemini-helium-medium",
        "gemini-medium": "gemini-helium-medium",
    }
    return aliases.get(raw, DEFAULT_MODEL_ID)


def _find_gemini_cli() -> Optional[Tuple[str, str]]:
    """Locate an installed Gemini / Antigravity CLI binary ('agy' or 'gemini')."""
    search_dirs = [
        "/opt/homebrew/bin",
        "/usr/local/bin",
        str(Path.home() / ".local" / "bin"),
        str(Path.home() / ".gemini" / "antigravity-cli" / "bin"),
    ]
    for name in ("agy", "gemini"):
        found = shutil.which(name)
        if found:
            return name, found
        for d in search_dirs:
            cand = Path(d) / name
            if cand.exists() and os.access(cand, os.X_OK):
                return name, str(cand)
    return None


def get_ai_status() -> Dict[str, Any]:
    """Check availability of selectable models (Apple On-Device, Groq GPT-OSS 120B, Gemini Helium Low/Medium)."""
    on_dev = {"available": False, "reason": "binary_missing", "model": "Apple Intelligence (On-Device)"}

    if os.environ.get("BOOKMARKS_DISABLE_AI") == "1":
        on_dev["reason"] = "disabled_by_env"
    elif AI_BIN_PATH.exists():
        try:
            proc = subprocess.run(
                [str(AI_BIN_PATH), "status"],
                capture_output=True,
                text=True,
                timeout=6,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                data = json.loads(proc.stdout.strip())
                od_raw = data.get("on_device") if isinstance(data.get("on_device"), dict) else data
                on_dev = {
                    "available": bool(od_raw.get("available")),
                    "reason": str(od_raw.get("reason") or ""),
                    "model": str(od_raw.get("model") or "Apple Intelligence (On-Device)"),
                }
            else:
                on_dev["reason"] = f"exit_{proc.returncode}"
        except Exception as exc:
            on_dev["reason"] = str(exc)

    groq_avail = bool(_get_groq_api_key())
    groq_reason = "api_key" if groq_avail else "api_key_missing"

    cli = _find_gemini_cli()
    gemini_avail = cli is not None
    gemini_reason = f"cli:{cli[0]}" if cli else "cli_not_installed"

    models_out = []
    for meta in MODEL_CHOICES:
        provider = meta.get("provider")
        if provider == "apple":
            avail, reason = on_dev["available"], on_dev["reason"]
        elif provider == "groq":
            avail, reason = groq_avail, groq_reason
        else:
            avail, reason = gemini_avail, gemini_reason
        models_out.append({**meta, "available": avail, "reason": reason})

    return {
        "available": bool(on_dev["available"] or groq_avail or gemini_avail),
        "reason": on_dev["reason"],
        "model": on_dev["model"],
        "default_model": DEFAULT_MODEL_ID,
        "models": models_out,
    }


def _call_bookmarks_ai(
    mode: str,
    payload: Dict[str, Any],
    timeout: int = 18,
    backend: str = "on-device",
) -> Optional[Dict[str, Any]]:
    if os.environ.get("BOOKMARKS_DISABLE_AI") == "1" or not AI_BIN_PATH.exists():
        return None
    req = dict(payload)
    try:
        proc = subprocess.run(
            [str(AI_BIN_PATH), mode],
            input=json.dumps(req, ensure_ascii=False),
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        if not proc.stdout.strip():
            return None
        data = json.loads(proc.stdout.strip())
        if isinstance(data, dict):
            return data
        return None
    except Exception:
        return None


def _extract_json_object(raw_text: str) -> Optional[Dict[str, Any]]:
    text = (raw_text or "").strip()
    if not text:
        return None
    # Strip markdown code fences if present
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.I)
    text = re.sub(r"\s*```$", "", text)
    try:
        obj = json.loads(text)
        return obj if isinstance(obj, dict) else None
    except Exception:
        pass
    m = re.search(r"\{.*\}", text, re.S)
    if m:
        try:
            obj = json.loads(m.group(0))
            return obj if isinstance(obj, dict) else None
        except Exception:
            return None
    return None


def _schema_hint(mode: str, payload: Dict[str, Any]) -> str:
    return {
        "route": '{"skill":"add_item|set_status|edit_item|add_link|remove_link|remove_items|refresh_items|move_items|organize|prune_orphans|verify|filter_view|help_chat","target_scope":"current|named|all|none","target_query":"","confidence":"high|medium|low","reason":""}',
        "extract": f'JSON object matching Bookmarks skill "{payload.get("skill", "")}" arguments only.',
        "categorize": '{"assignments":[{"id":"<exact item id>","subfolder":"<Short Title Case Name>"}]}',
        "diagram": '{"subtitle":"","steps":[{"label":"","detail":"","group":"input|core|ai|db|storage|worker|api|ui|output"}],"stack":["..."]}',
    }.get(mode, "{}")


def _call_groq_api(
    mode: str,
    payload: Dict[str, Any],
    model: str = GROQ_DEFAULT_MODEL,
    timeout: int = 30,
) -> Dict[str, Any]:
    api_key = _get_groq_api_key()
    if not api_key:
        return {
            "ok": False,
            "available": False,
            "reason": "api_key_missing",
            "error": (
                "GROQ_API_KEY is not configured. "
                "Add GROQ_API_KEY=... to Bookmarks/secrets/.env in iCloud Drive or your environment, or click the model icon to switch models."
            ),
        }
    schema_hint = _schema_hint(mode, payload)
    prompt = (
        f"You are Bookmarks's JSON command backend (mode={mode}).\n"
        f"Return ONLY valid JSON with no prose or markdown fences matching:\n{schema_hint}\n\n"
        f"Input JSON:\n{json.dumps(payload, ensure_ascii=False)}"
    )
    body = json.dumps(
        {
            "model": model,
            "messages": [
                {
                    "role": "system",
                    "content": "You are a strict JSON API backend. Always respond with a single valid JSON object and nothing else.",
                },
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.2,
            "max_completion_tokens": 2048,
            "top_p": 1,
            "reasoning_effort": "medium",
            "stream": False,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        GROQ_API_URL,
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
            "User-Agent": "Bookmarks/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            err_body = exc.read().decode("utf-8", errors="replace")
            err_json = json.loads(err_body)
            detail = str((err_json.get("error") or {}).get("message") or err_body[:200])
        except Exception:
            detail = str(exc.reason or exc.code)
        return {"ok": False, "available": True, "error": f"Groq API HTTP {exc.code}: {detail[:240]}"}
    except Exception as exc:
        return {"ok": False, "available": True, "error": f"Groq API request failed: {exc}"}

    try:
        data = json.loads(raw)
        content = (((data.get("choices") or [{}])[0]).get("message") or {}).get("content") or ""
    except Exception as exc:
        return {"ok": False, "available": True, "error": f"Invalid Groq response envelope: {exc}"}

    parsed = _extract_json_object(content)
    if not parsed:
        return {"ok": False, "available": True, "error": "Groq did not return valid JSON."}
    parsed["ok"] = True
    parsed["available"] = True
    return parsed


def _call_gemini_cli(mode: str, payload: Dict[str, Any], effort: str = "low", timeout: int = 45) -> Dict[str, Any]:
    cli = _find_gemini_cli()
    if not cli:
        return {
            "ok": False,
            "available": False,
            "reason": "cli_not_installed",
            "error": (
                "Gemini CLI ('agy' or 'gemini') is not installed on PATH. "
                "Install and sign in via terminal, or click the model icon to switch to Apple · On-Device."
            ),
        }
    cli_name, cli_path = cli
    schema_hint = _schema_hint(mode, payload)
    prompt = (
        f"You are Bookmarks's JSON command backend (effort={effort}, mode={mode}).\n"
        f"Return ONLY valid JSON with no prose or markdown fences matching:\n{schema_hint}\n\n"
        f"Input JSON:\n{json.dumps(payload, ensure_ascii=False)}"
    )
    if cli_name == "agy":
        model_slug = f"gemini-helium-{effort}"
        cmd = [
            cli_path,
            "--model", model_slug,
            "--effort", effort,
            "--disable-slash-commands",
            "--print-timeout", f"{timeout}s",
            "-p", prompt,
        ]
    else:
        cmd = [cli_path, "-p", prompt]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"ok": False, "available": True, "error": f"{cli_name} CLI timed out after {timeout}s."}
    except Exception as exc:
        return {"ok": False, "available": True, "error": f"Failed to run {cli_name}: {exc}"}

    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or f"exit {proc.returncode}").strip()
        return {"ok": False, "available": True, "error": f"{cli_name} error: {err[:240]}"}

    parsed = _extract_json_object(proc.stdout)
    if not parsed:
        return {"ok": False, "available": True, "error": f"{cli_name} did not return valid JSON."}
    parsed["ok"] = True
    parsed["available"] = True
    return parsed


def _call_model(
    mode: str,
    payload: Dict[str, Any],
    model_id: str = DEFAULT_MODEL_ID,
    timeout: int = 18,
) -> Optional[Dict[str, Any]]:
    meta = MODEL_MAP.get(normalize_model_id(model_id), MODEL_MAP[DEFAULT_MODEL_ID])
    if meta["provider"] == "groq":
        return _call_groq_api(mode, payload, model=meta.get("model", GROQ_DEFAULT_MODEL), timeout=max(timeout, 30))
    if meta["provider"] == "gemini":
        return _call_gemini_cli(mode, payload, effort=meta.get("effort", "low"), timeout=max(timeout, 45))
    return _call_bookmarks_ai(mode, payload, timeout=timeout, backend=meta.get("backend", "on-device"))


def _normalize_typos(text: str) -> str:
    def _repl(match: re.Match[str]) -> str:
        w = match.group(0)
        fixed = TYPO_MAP.get(w.lower())
        if not fixed:
            return w
        return fixed.capitalize() if w[:1].isupper() else fixed

    return re.sub(r"\b[A-Za-z]+\b", _repl, text)


def extract_urls(text: str) -> List[str]:
    urls: List[str] = []
    for raw in URL_RE.findall(text or ""):
        cleaned = raw.rstrip(".,;:!?\"'")
        while cleaned.endswith(")") and cleaned.count(")") > cleaned.count("("):
            cleaned = cleaned[:-1]
        if cleaned and cleaned not in urls:
            urls.append(cleaned)
    return urls


def _compact_item(item: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": item.get("id", ""),
        "title": item.get("title", ""),
        "type": item.get("type", ""),
        "folder": item.get("folder", ""),
        "status": item.get("status", ""),
        "year": item.get("year"),
    }


def _find_candidate_items(prompt: str, items: List[Dict[str, Any]], limit: int = 6) -> List[Dict[str, Any]]:
    """Strict deterministic matcher so single words like 'on' or 'day' never match random items."""
    import math

    norm_prompt = manage.normalize_title_key(URL_RE.sub(" ", prompt or ""))
    stop = {
        "the", "and", "for", "with", "this", "that", "these", "those", "them", "all",
        "from", "into", "just", "add", "edit", "mark", "set", "move", "remove", "delete",
        "refresh", "update", "watched", "watching", "read", "reading", "listened",
        "listening", "used", "testing", "wishlist", "wishlisted", "abandoned", "dropped",
        "bookmarked", "bookmark", "link", "days", "day", "ago", "yesterday", "today",
        "note", "notes", "rating", "tag", "tags", "folder", "movie", "series", "anime",
        "book", "books", "app", "apps", "video", "videos", "podcast", "audio", "please",
        "on", "in", "at", "to", "of", "by", "is", "be", "an", "as", "or", "it", "my",
        "me", "no", "so", "up", "if", "has", "had", "was", "are", "not", "but", "off",
        "out", "its", "her", "him", "his", "our", "who", "how", "why", "got", "put",
        "jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "sept", "oct",
        "nov", "dec", "january", "february", "march", "april", "june", "july", "august",
        "september", "october", "november", "december", "mall", "cinema", "theater", "theatre",
    }
    p_tokens = set(t for t in norm_prompt.split() if len(t) >= 2 and t not in stop)
    scored: List[Tuple[int, Dict[str, Any]]] = []
    for it in items:
        t_norm = manage.normalize_title_key(it.get("title") or "")
        if not t_norm:
            continue
        score = 0
        if len(t_norm) >= 4 and re.search(rf"\b{re.escape(t_norm)}\b", norm_prompt):
            score += 100 + len(t_norm)
        t_tokens = set(tok for tok in t_norm.split() if len(tok) >= 2 and tok not in stop)
        if p_tokens and t_tokens:
            overlap = len(p_tokens & t_tokens)
            # Require majority of the title's meaningful tokens to match (prevents "day" matching "Day Progress"!)
            min_needed = max(2, math.ceil(len(t_tokens) * 0.6)) if len(t_tokens) >= 2 else 1
            if len(t_tokens) == 1 and overlap == 1 and len(next(iter(t_tokens))) < 4:
                overlap = 0
            if overlap >= min_needed:
                score += overlap * 25
                if overlap == len(t_tokens):
                    score += 40
        if score > 0:
            scored.append((score, it))
    scored.sort(key=lambda x: (-x[0], x[1].get("title", "")))
    return [_compact_item(x[1]) for x in scored[:limit]]


def _resolve_scope(context: Dict[str, Any], items: List[Dict[str, Any]]) -> Tuple[str, Optional[Dict[str, Any]], List[str]]:
    by_id = {it["id"]: it for it in items}
    modal_id = str(context.get("modal_item_id") or "").strip()
    if modal_id and modal_id in by_id:
        return "modal", by_id[modal_id], [modal_id]

    has_filter = bool(
        str(context.get("folder") or "").strip()
        or str(context.get("type_filter") or "").strip()
        or str(context.get("status_filter") or "").strip()
        or str(context.get("tag_filter") or "").strip()
        or str(context.get("query") or "").strip()
    )
    raw_visible = context.get("visible_ids")
    visible_ids = [str(i) for i in raw_visible if str(i) in by_id] if isinstance(raw_visible, list) else []
    if has_filter:
        return "filtered", None, visible_ids
    return "all", None, [it["id"] for it in items]


def _rule_fallback_route(
    prompt: str,
    scope: str,
    urls: List[str],
    candidates: List[Dict[str, Any]],
) -> Dict[str, Any]:
    low = prompt.lower().strip()
    if re.search(r"\b(reorganize|reorganise|organize|organise|categorize|categorise|group\s+(?:my\s+)?\w+|clean\s*up\s*folders?|collapse\s+folders?|sort\s+.+\s+into\s+folders?)\b", low):
        return {"skill": "organize", "target_scope": "none", "target_query": "", "confidence": "high", "reason": "Organize folders"}
    if re.search(r"\b(prune|orphan)\b", low):
        return {"skill": "prune_orphans", "target_scope": "none", "target_query": "", "confidence": "high", "reason": "Prune orphan images"}
    if re.search(r"\b(verify|integrity|health\s*check)\b", low):
        return {"skill": "verify", "target_scope": "none", "target_query": "", "confidence": "high", "reason": "Catalog integrity check"}
    if re.search(r"\b(remove|delete|drop|unbookmark)\b", low) and "link" not in low:
        t_scope = "current" if (CURRENT_SCOPE_WORDS.search(low) or not candidates) else "named"
        return {
            "skill": "remove_items",
            "target_scope": t_scope,
            "target_query": candidates[0]["title"] if (t_scope == "named" and candidates) else "",
            "confidence": "medium",
            "reason": "Remove item(s)",
        }
    if urls and (ADD_LINK_HINT_WORDS.search(low) or (scope == "modal" and not re.search(r"\b(new|bookmark this url|save this url|add movie|add book)\b", low))):
        return {"skill": "add_link", "target_scope": "current" if scope == "modal" else ("named" if candidates else "current"), "target_query": candidates[0]["title"] if candidates and scope != "modal" else "", "confidence": "medium", "reason": "Attach custom link"}
    if re.search(r"\b(remove|delete)\s+.*link\b", low):
        return {"skill": "remove_link", "target_scope": "current" if scope == "modal" else "named", "target_query": "", "confidence": "medium", "reason": "Remove custom link"}
    if re.search(r"\b(refresh|re-?sync|latest rating|latest episode)\b", low):
        t_scope = "current" if scope in {"modal", "filtered"} else ("named" if candidates else "all")
        return {"skill": "refresh_items", "target_scope": t_scope, "target_query": candidates[0]["title"] if t_scope == "named" else "", "confidence": "medium", "reason": "Refresh metadata"}
    if re.search(r"\b(move|put)\b.+\bto\b", low):
        return {"skill": "move_items", "target_scope": "current" if scope in {"modal", "filtered"} else "named", "target_query": candidates[0]["title"] if candidates else "", "confidence": "medium", "reason": "Move item(s)"}
    if re.search(r"\b(add|save|bookmark)\b", low) or (urls and scope != "modal"):
        if re.search(r"\bto\s+(wishlist|wishlisted|watchlist|to-watch|to-read)\b", low) and candidates and not urls:
            return {"skill": "set_status", "target_scope": "named", "target_query": candidates[0]["title"], "confidence": "medium", "reason": "Mark wishlisted"}
        return {"skill": "add_item", "target_scope": "none", "target_query": "", "confidence": "medium", "reason": "Add new bookmark"}
    if re.search(r"\b(watched|watching|finished|read|reading|listened|listening|used|testing|abandoned|dropped|dnf|rewatch|bookmarked|wishlist|wishlisted|complete)\b", low):
        if candidates or scope in {"modal", "filtered"}:
            return {"skill": "set_status", "target_scope": "named" if (candidates and scope != "modal") else "current", "target_query": candidates[0]["title"] if candidates and scope != "modal" else "", "confidence": "medium", "reason": "Update status"}
    if re.search(r"\b(show|filter|find|search|only)\b", low):
        return {"skill": "filter_view", "target_scope": "none", "target_query": "", "confidence": "medium", "reason": "Filter catalog view"}
    if re.search(r"\b(note|rating|rate|tag|rename|title|summary|description|date|nsfw|blur)\b", low):
        return {"skill": "edit_item", "target_scope": "named" if (candidates and scope != "modal") else "current", "target_query": candidates[0]["title"] if candidates and scope != "modal" else "", "confidence": "medium", "reason": "Edit item"}
    return {"skill": "help_chat", "target_scope": "none", "target_query": "", "confidence": "low", "reason": "Needs clarification"}


def _detect_status_from_text(text: str) -> Optional[str]:
    low = text.lower()
    checks = [
        ("abandoned", r"\b(abandoned|abandon|dropped|drop|dnf|quit|gave up)\b"),
        ("bookmarked", r"\b(rewatch|re-?watch|reread|re-?read|relisten|revisit|bookmarked|return to|fav(?:orite|ourite)?)\b"),
        ("wishlisted", r"\b(wishlisted|wishlist|to[\s-]watch|to[\s-]read|to[\s-]listen|to[\s-]try|plan to watch|want to watch|want to read|want to listen)\b"),
        ("in-progress", r"\b(watching|reading|listening|testing|trying|building|in[\s-]progress|started|currently)\b"),
        ("complete", r"\b(watched|finished|completed|complete|done|used|listened|read it|seen)\b"),
    ]
    for status, pat in checks:
        if re.search(pat, low):
            return status
    return None


def _store_pending_plan(plan: Dict[str, Any]) -> str:
    now = time.time()
    token = secrets.token_urlsafe(12)
    with PENDING_LOCK:
        stale = [k for k, v in PENDING_PLANS.items() if now - v.get("created_at", 0) > PENDING_TTL_SECONDS]
        for k in stale:
            PENDING_PLANS.pop(k, None)
        plan["created_at"] = now
        PENDING_PLANS[token] = plan
    return token


def _pop_pending_plan(token: str) -> Optional[Dict[str, Any]]:
    now = time.time()
    with PENDING_LOCK:
        plan = PENDING_PLANS.pop(token, None)
    if not plan:
        return None
    if now - plan.get("created_at", 0) > PENDING_TTL_SECONDS:
        return None
    return plan


def _resolve_target_ids(
    *,
    scope: str,
    modal_item: Optional[Dict[str, Any]],
    visible_ids: List[str],
    items: List[Dict[str, Any]],
    route_scope: str,
    target_id: str,
    target_query: str,
    candidates: List[Dict[str, Any]],
    prompt: str,
    year: Optional[int] = None,
) -> Tuple[List[str], Optional[Dict[str, Any]]]:
    """Deterministically ground target IDs. Returns (ids, error_or_ambiguous_response)."""
    by_id = {it["id"]: it for it in items}
    low = prompt.lower()

    # If user explicitly asked for entire catalog
    if ALL_CATALOG_WORDS.search(low) and route_scope == "all":
        return [it["id"] for it in items], None

    # Explicit pronoun / current-screen command while in modal or filtered view
    wants_current = bool(re.search(r"\b(this|these|those|them|it|on screen|filtered|remove all|delete all|refresh all)\b", low))
    if scope == "modal" and modal_item and (route_scope == "current" or wants_current or (not target_id and not target_query)):
        return [modal_item["id"]], None

    # If target_id came back from LLM and exists in catalog, prefer it unless user clearly said "these/all" on filtered view
    if scope == "filtered" and wants_current and not (candidates and target_query and manage.normalize_title_key(target_query) in manage.normalize_title_key(low)):
        return visible_ids, None

    if target_id and target_id in by_id:
        return [target_id], None

    if target_query:
        match, ambiguous = manage.resolve_target(items, target_query, year=year)
        if match:
            return [match["id"]], None
        if ambiguous:
            return [], {
                "ok": False,
                "status": "ambiguous",
                "message": f"Multiple items matched '{target_query}'. Pick one:",
                "matches": [_compact_item(m) for m in ambiguous],
            }

    # Only auto-accept candidates[0] if it is a genuinely strong match (never a random weak word!)
    if candidates and not wants_current and scope == "all":
        top = candidates[0]
        if re.search(rf"\b{re.escape(manage.normalize_title_key(top['title']))}\b", manage.normalize_title_key(low)):
            return [top["id"]], None

    if route_scope == "current" and not target_query:
        if scope == "modal" and modal_item:
            return [modal_item["id"]], None
        if scope == "filtered":
            return visible_ids, None
        if route_scope == "all":
            return [it["id"] for it in items], None

    return [], {"ok": False, "status": "not-found", "message": "Could not find a matching item in your list."}


def _human_titles(items: List[Dict[str, Any]], ids: Sequence[str], max_show: int = 3) -> str:
    by_id = {it["id"]: it["title"] for it in items}
    names = [by_id[i] for i in ids if i in by_id]
    if not names:
        return "0 items"
    if len(names) <= max_show:
        return ", ".join(f"'{n}'" for n in names)
    return f"{', '.join(repr(n) for n in names[:max_show])} (+{len(names) - max_show} more)"


def _strip_add_boilerplate(line: str) -> str:
    s = re.sub(
        r"^(?:please\s+)?(?:add|save|bookmark|create|put|log)\s+(?:(?:an?|the|this|new)\s+)?(?:(?:app\s+wishlist|app\s+idea|wishlist|movie|film|series|tv\s+show|show|anime|book|novel|podcast|audio|app|video|story|link)\s+)?",
        "",
        line.strip(),
        flags=re.I,
    )
    s = re.sub(r"^(?:this|that)\s+", "", s, flags=re.I)
    s = re.sub(r"\s+to\s+(?:my\s+)?(?:wishlist|wishlisted|watchlist|bookmarks?)\s*$", "", s, flags=re.I)
    s = re.sub(r"\s+(?:anime(?:\s+(?:movie|film|series|show))?|movie|film|tv\s+show|series|show|book|novel|podcast)\s*$", "", s, flags=re.I)
    return re.sub(r"\s+", " ", s).strip(" ,:-–—.")


def _clean_media_title(title: str, item_type: str, quoted: bool = False) -> str:
    """Strip redundant leading/trailing media-type words (e.g. 'Plunderer anime' -> 'Plunderer')."""
    t = re.sub(r"\s+", " ", (title or "").strip()).strip('"“”')
    if quoted or not t:
        return t
    words_by_type = {
        "anime": (r"anime\s+series", r"anime\s+show", r"anime"),
        "anime-movie": (r"anime\s+movie", r"anime\s+film", r"anime", r"movie", r"film"),
        "movie": (r"movie", r"film"),
        "series": (r"tv\s+series", r"tv\s+show", r"web\s+series", r"series", r"show"),
        "book": (r"book", r"novel"),
        "podcast": (r"podcast",),
        "audio": (r"audiobook", r"audio"),
    }
    patterns = words_by_type.get(item_type, ())
    if not patterns:
        return t
    alt = "|".join(patterns)
    # Strip trailing qualifier only if meaningful title remains before it
    stripped = re.sub(rf"\s+(?:{alt})\s*$", "", t, flags=re.I).strip(" ,:-–—.")
    if stripped and len(stripped) >= 2:
        t = stripped
    # Strip leading qualifier only if meaningful title remains after it
    stripped = re.sub(rf"^(?:{alt})\s+", "", t, flags=re.I).strip(" ,:-–—.")
    if stripped and len(stripped) >= 2:
        t = stripped
    return t


def _extract_multiline_parts(prompt: str) -> Tuple[str, str]:
    lines = [ln.strip() for ln in (prompt or "").splitlines() if ln.strip()]
    if len(lines) >= 2:
        return lines[0], " ".join(lines[1:])
    return (lines[0] if lines else ""), ""


def _parse_organize_request(prompt: str, context: Dict[str, Any], extracted: Dict[str, Any]) -> Tuple[str, List[str]]:
    """Extract target root folder and optional requested subfolders from an organize prompt."""
    text = (prompt or "").strip()
    target_folder = ""

    raw_target = str(extracted.get("target_folder") or "").strip()
    if raw_target:
        try:
            norm_f, _ = manage.normalize_folder(raw_target, "link")
            target_folder = norm_f.split("/")[0]
        except manage.CatalogError:
            target_folder = ""

    if not target_folder:
        folder_patterns = [
            ("Books", r"\bbooks?(?:\s+folder)?\b"),
            ("Movies", r"\bmovies?(?:\s+folder)?\b"),
            ("Series", r"\bseries(?:\s+folder)?\b"),
            ("Anime", r"\banime(?:\s+folder)?\b"),
            ("Audio", r"\b(?:audio|podcasts?)(?:\s+folder)?\b"),
            ("Apps", r"\bapps?(?:\s+folder)?\b"),
            ("Videos", r"\bvideos?(?:\s+folder)?\b"),
            ("Stories", r"\bstories(?:\s+folder)?\b"),
            ("Links", r"\blinks?(?:\s+folder)?\b"),
        ]
        for canon, pat in folder_patterns:
            if re.search(pat, text, re.I):
                target_folder = canon
                break

    if not target_folder:
        ctx_folder = str(context.get("folder") or "").strip()
        if ctx_folder and re.search(r"\b(this\s+folder|these|here|into\s+subfolders?|in\s+folders?\s+like|like\s+)\b", text, re.I):
            target_folder = ctx_folder.split("/")[0]

    def _clean_sub_list(raw: str) -> List[str]:
        out: List[str] = []
        for part in re.split(r"\s*(?:,|/|;|\band\b)\s*", raw):
            seg = re.sub(r"^(?:like|such\s+as|e\.?g\.?|for\s+example|etc\.?)\s+", "", part.strip(), flags=re.I)
            seg = re.sub(r"\b(?:etc\.?|and\s+more|folders?)\s*$", "", seg, flags=re.I).strip(" .,:;\"'()")
            if not seg or len(seg) < 2 or len(seg) > 32:
                continue
            seg = seg.title() if seg.islower() else seg
            if seg not in out:
                out.append(seg)
        return out

    subfolders: List[str] = []
    # Prefer deterministic parsing of "like finance, psychology, personal relationships"
    m = re.search(
        r"(?:in\s+(?:sub)?folders?\s+like|folders?\s+like|into\s+(?:categories\s+like|folders?\s+like)?|such\s+as|like)\s+(.+?)(?:[.!?]|$)",
        text,
        re.I,
    )
    if m:
        subfolders = _clean_sub_list(m.group(1))
    if not subfolders:
        raw_subs = str(extracted.get("subfolders") or "").strip()
        if raw_subs:
            subfolders = _clean_sub_list(raw_subs)

    return target_folder, subfolders[:10]


def _run_semantic_organize(
    *,
    target_folder: str,
    suggested_subfolders: List[str],
    prompt: str,
    items: List[Dict[str, Any]],
    model_id: str,
    reason: str,
) -> Dict[str, Any]:
    """Use the selected AI model to sort items inside target_folder into topical subfolders."""
    matching = [
        it for it in items
        if it.get("folder") == target_folder or str(it.get("folder") or "").startswith(target_folder + "/")
    ]
    meta = MODEL_MAP.get(normalize_model_id(model_id), MODEL_MAP[DEFAULT_MODEL_ID])
    if not matching:
        return {
            "ok": True,
            "status": "unchanged",
            "engine": model_id,
            "model": meta["label"],
            "skill": "organize",
            "message": f"No items found in '{target_folder}'.",
            "reload": False,
        }

    compact_items = [
        {
            "id": it["id"],
            "title": it.get("title", ""),
            "tags": (it.get("tags") or [])[:5],
            "summary": manage.clean_summary(it.get("summary") or "", 140),
        }
        for it in matching
    ]

    cat_payload = {
        "folder": target_folder,
        "prompt": prompt,
        "suggested_subfolders": suggested_subfolders,
        "items": compact_items,
    }
    res = _call_model("categorize", cat_payload, model_id=model_id, timeout=45)
    if not res or not res.get("ok"):
        err_msg = (res or {}).get("error") or f"{meta['label']} could not categorize '{target_folder}'."
        if meta["id"] == "apple-on-device":
            err_msg += " Try rephrasing or specifying fewer subfolders."
        return {
            "ok": False,
            "status": "error",
            "engine": model_id,
            "model": meta["label"],
            "skill": "organize",
            "message": err_msg,
        }

    raw_assignments = res.get("assignments")
    if not isinstance(raw_assignments, list) or not raw_assignments:
        return {
            "ok": False,
            "status": "error",
            "engine": model_id,
            "model": meta["label"],
            "skill": "organize",
            "message": f"{meta['label']} returned no folder assignments. Try Apple · Private Cloud.",
        }

    by_id = {it["id"]: it for it in items}
    norm_to_id = {re.sub(r"[^a-z0-9]+", "-", it["id"].lower()).strip("-"): it["id"] for it in matching}
    title_to_id = {manage.normalize_title_key(it.get("title") or ""): it["id"] for it in matching if it.get("title")}
    valid_ids = {it["id"] for it in matching}
    before_items = manage.load_catalog()["items"]
    moved: List[Dict[str, Any]] = []
    counts: Dict[str, int] = {}

    for entry in raw_assignments:
        if not isinstance(entry, dict):
            continue
        raw_iid = str(entry.get("id") or "").strip()
        iid = raw_iid if raw_iid in valid_ids else (
            norm_to_id.get(re.sub(r"[^a-z0-9]+", "-", raw_iid.lower()).strip("-"))
            or title_to_id.get(manage.normalize_title_key(raw_iid))
            or ""
        )
        sub = str(entry.get("subfolder") or "").strip().replace("\\", "/").split("/")[-1].strip()
        sub = re.sub(r"\s+", " ", sub).strip(" .,-–—")
        if iid not in valid_ids or not sub:
            continue
        if sub.lower() == target_folder.lower():
            new_folder = target_folder
        else:
            sub_clean = sub.title() if sub.islower() else sub
            new_folder = f"{target_folder}/{sub_clean}"
        try:
            new_folder, _ = manage.normalize_folder(new_folder, by_id[iid].get("type") or "link")
        except manage.CatalogError:
            continue
        it = by_id[iid]
        old_folder = it.get("folder") or ""
        if old_folder != new_folder:
            it["folder"] = new_folder
            it["updated_at"] = manage.now_iso()
            moved.append({"id": iid, "title": it.get("title", ""), "from": old_folder, "to": new_folder})
        label = new_folder.split("/", 1)[1] if "/" in new_folder else new_folder
        counts[label] = counts.get(label, 0) + 1

    if moved:
        manage.push_undo_snapshot(f"Organize {target_folder}", before_items)
        manage.save_catalog(items)

    breakdown = ", ".join(f"{k} ({v})" for k, v in sorted(counts.items(), key=lambda x: (-x[1], x[0])))
    if moved:
        msg = f"Organized '{target_folder}' with {meta['short']} · moved {len(moved)} item(s): {breakdown}."
    else:
        msg = f"'{target_folder}' is already grouped: {breakdown}." if breakdown else f"No changes needed in '{target_folder}'."

    return {
        "ok": True,
        "status": "executed" if moved else "unchanged",
        "engine": model_id,
        "model": meta["label"],
        "skill": "organize",
        "reason": reason,
        "message": msg,
        "result": {"moved": moved, "groups": counts, "folder": target_folder},
        "reload": bool(moved),
        "undo": manage.get_undo_info(),
    }


def _generate_app_diagram_spec(title: str, description: str, model_id: str = DEFAULT_MODEL_ID) -> Optional[Dict[str, Any]]:
    """Ask the selected AI model to design a tailored architecture diagram for an app idea."""
    if not title or not description:
        return None
    res = _call_model("diagram", {"title": title, "description": description[:2000]}, model_id=model_id, timeout=18)
    if not res or not res.get("ok"):
        return None
    raw_steps = res.get("steps")
    if not isinstance(raw_steps, list) or len(raw_steps) < 2:
        return None
    nodes = []
    edges = []
    for i, step in enumerate(raw_steps[:5]):
        if not isinstance(step, dict):
            continue
        lbl = re.sub(r"\s+", " ", str(step.get("label") or "").strip())
        if len(lbl) <= 2:
            return None
        detail = re.sub(r"\s+", " ", str(step.get("detail") or "").strip())
        group = str(step.get("group") or "core").strip().lower()
        nid = f"n{i+1}"
        nodes.append({"id": nid, "label": lbl[:24], "detail": detail[:46], "group": group})
        if i > 0:
            edges.append({"from": f"n{i}", "to": nid})
    if len(nodes) < 2:
        return None
    raw_stack = res.get("stack") if isinstance(res.get("stack"), list) else []
    stack = manage._parse_stack([",".join(str(s) for s in raw_stack)]) if raw_stack else []
    subtitle = manage.clean_summary(str(res.get("subtitle") or description), 80)
    return {"subtitle": subtitle, "stack": stack[:4], "nodes": nodes, "edges": edges}


def _extract_quoted_title(text: str) -> str:
    m = re.search(r'["“”]([^"“”\n]{2,64})["“”]', text or "")
    return m.group(1).strip() if m else ""


def _build_add_args(
    prompt: str,
    extracted: Dict[str, Any],
    urls: List[str],
    date_phrase: Optional[str],
    model_id: str = DEFAULT_MODEL_ID,
) -> List[str]:
    argv = ["add"]
    url = str(extracted.get("url") or "").strip()
    if urls and (not url or url not in urls):
        url = urls[0]

    quoted_title = _extract_quoted_title(prompt)
    title = str(extracted.get("title") or "").strip().strip('"“”')
    # Reject obvious command-phrase titles if the model slipped
    if re.match(r"^(?:please\s+)?(?:add|save|bookmark|to\s+bookmark)\b.*\b(?:app|movie|book|video|follow)", title, re.I):
        title = ""
    if not title and quoted_title:
        title = quoted_title
    elif title and quoted_title and (len(title) > 56 or ". " in title):
        title = quoted_title
    elif not title and not url:
        first_line, body_lines = _extract_multiline_parts(prompt)
        cand = _strip_add_boilerplate(URL_RE.sub("", first_line))
        if body_lines and (not cand or re.search(r"\b(as follows|want to build|to bookmark)\b", cand, re.I)):
            cand = _strip_add_boilerplate(body_lines.split(".")[0])
        if cand:
            title = cand[:64]
    elif title and (len(title) > 56 or ". " in title):
        first_line, body_lines = _extract_multiline_parts(prompt)
        cand = _strip_add_boilerplate(URL_RE.sub("", first_line))
        if body_lines and cand and len(cand) <= 48 and not re.search(r"\b(as follows|want to build|to bookmark)\b", cand, re.I):
            title = cand
        else:
            short_head = re.split(r"[.!?\n]", title, maxsplit=1)[0].strip()
            if 2 <= len(short_head) <= 64:
                title = short_head

    item_type = str(extracted.get("type") or "auto").strip().lower()
    if item_type == "auto" and re.search(r"\b(app\s+wishlist|app\s+idea|want\s+to\s+build|tool\s+to\s+build|to\s+build)\b", prompt, re.I):
        item_type = "app"
    elif item_type == "auto" and not url:
        if re.search(r"\banime\s+(?:movie|film)\b", prompt, re.I):
            item_type = "anime-movie"
        elif re.search(r"\b(anime)\b", prompt, re.I):
            item_type = "anime"
        elif re.search(r"\b(3d|imax|mall|theatre|theater|cinema|film|movie)\b", prompt, re.I):
            item_type = "movie"
        elif re.search(r"\b(watched)\b", prompt, re.I):
            item_type = "movie"
        elif re.search(r"\b(book|novel|read)\b", prompt, re.I):
            item_type = "book"
        elif re.search(r"\b(podcast|listened)\b", prompt, re.I):
            item_type = "podcast"
        elif re.search(r"\b(series|show|season|episode)\b", prompt, re.I):
            item_type = "series"

    if title:
        title = _clean_media_title(title, item_type, quoted=bool(quoted_title))
        argv += ["--title", title]
    if url:
        argv += ["--url", url]

    if item_type and item_type != "auto" and item_type in manage.VALID_TYPES:
        argv += ["--type", item_type]

    st = str(extracted.get("status") or "auto").strip().lower()
    explicit_add_st = _detect_status_from_text(prompt)
    if re.search(r"\b(want\s+to\s+build|would\s+like\s+to\s+build|to\s+build|app\s+wishlist|wishlist)\b", prompt, re.I):
        st = "wishlisted"
    elif st and st != "auto":
        if explicit_add_st and st == "in-progress" and explicit_add_st == "wishlisted":
            st = "wishlisted"
    elif explicit_add_st:
        st = explicit_add_st
    if st and st != "auto":
        argv += ["--status", st]

    # Guardrail: only honor an explicit folder if its root word actually appears in the prompt
    # (prevents "bookmark" from being misrouted into "Books"!)
    folder = str(extracted.get("folder") or "").strip()
    if folder:
        try:
            norm_f, _ = manage.normalize_folder(folder, item_type if item_type in manage.VALID_TYPES else "link")
            root_seg = norm_f.split("/")[0].lower()
            root_mentioned = bool(re.search(rf"\b{re.escape(root_seg)}\b", prompt, re.I))
            if root_mentioned and not (item_type == "app" and root_seg != "apps"):
                argv += ["--folder", norm_f]
        except manage.CatalogError:
            pass

    # Guardrail: ONLY accept year or rating if that exact number actually appears in the prompt
    yr = extracted.get("year")
    if isinstance(yr, int) and 1880 <= yr <= 2100 and re.search(rf"\b{yr}\b", prompt):
        argv += ["--year", str(yr)]
    rt = extracted.get("rating")
    if isinstance(rt, (int, float)) and 0 <= rt <= 10:
        rt_int = int(rt) if float(rt).is_integer() else None
        if (rt_int is not None and re.search(rf"\b{rt_int}(?:\.0)?\b", prompt)) or (str(round(float(rt), 1)) in prompt):
            argv += ["--rating", str(rt)]

    # Guardrail: only accept date_text if a real date phrase appears in the prompt
    dt_text = (date_phrase or "").strip()
    if not dt_text:
        cand_dt = str(extracted.get("date_text") or "").strip()
        if cand_dt and cand_dt.lower() in prompt.lower():
            dt_text = cand_dt
    if dt_text:
        try:
            parsed = manage.parse_flexible_date(dt_text)
            argv += ["--date", parsed]
        except manage.CatalogError:
            pass

    # Trust the model's intelligent summary; fall back to clean body lines only if empty
    raw_summary = str(extracted.get("summary") or "").strip()
    if not raw_summary:
        _, body_lines = _extract_multiline_parts(prompt)
        raw_summary = body_lines
    summary = manage.clean_summary(raw_summary, max_len=420) if raw_summary else ""
    if summary:
        argv += ["--summary", summary]

    notes = str(extracted.get("notes") or "").strip()
    if notes and summary:
        n_key = manage.normalize_title_key(notes)
        s_key = manage.normalize_title_key(summary)
        if n_key == s_key or (len(n_key) >= 24 and (n_key in s_key or s_key in n_key)):
            notes = ""
    if notes:
        argv += ["--notes", notes]

    for flag, key in (("--meta", "meta"), ("--franchise", "franchise")):
        val = str(extracted.get(key) or "").strip()
        if val:
            argv += [flag, val]

    # Guardrail: reject placeholder/dummy LLM flows like "A -> B -> C"
    flow = str(extracted.get("flow") or "").strip()
    if flow and not manage._is_placeholder_flow(flow):
        argv += ["--flow", flow]
    elif item_type == "app" and title and (summary or prompt):
        ai_spec = _generate_app_diagram_spec(title, f"{summary}\n{prompt}", model_id=model_id)
        if ai_spec:
            argv += ["--diagram-json", json.dumps(ai_spec, ensure_ascii=False)]

    raw_tags = str(extracted.get("tags") or "").strip()
    if raw_tags:
        argv += ["--tags", raw_tags]

    raw_stack = str(extracted.get("stack") or "").strip()
    if raw_stack:
        parsed_stack = manage._parse_stack([raw_stack])
        if parsed_stack:
            argv += ["--stack", ",".join(parsed_stack)]
    return argv


def _extract_edit_fallbacks(prompt: str, extracted: Dict[str, Any]) -> Dict[str, Any]:
    """Deterministically parse explicit field edits when the on-device LLM omits or declines them."""
    out = dict(extracted or {})
    text = (prompt or "").strip()

    # Exact quoted title (always preserves punctuation, #, casing verbatim)
    m = re.search(
        r'(?:change|set|update|edit|rename)\s+(?:(?:the|its|this)\s+)?title\s+(?:to|as)\s+["“](.+?)["”]\s*$',
        text,
        re.I | re.S,
    )
    if not m:
        m = re.search(
            r'rename\s+(?:(?:it|this|item|entry)\s+)?(?:to|as)\s+["“](.+?)["”]\s*$',
            text,
            re.I | re.S,
        )
    if not m and not str(out.get("title") or "").strip():
        m = re.search(
            r'(?:change|set|update|edit|rename)\s+(?:(?:the|its|this)\s+)?title\s+(?:to|as)\s+(.+)$',
            text,
            re.I | re.S,
        )
    if m:
        out["title"] = m.group(1).strip()

    # Clear notes
    if not out.get("clear_notes") and re.search(r'\b(clear|delete|remove)\s+(?:the\s+)?notes?\b', text, re.I):
        out["clear_notes"] = True

    # Notes
    if not str(out.get("notes") or "").strip() and not out.get("clear_notes"):
        mn = re.search(
            r'(?:change|set|update|add)\s+(?:(?:the|its)\s+)?notes?\s+(?:to|as|:)?\s*["“](.+?)["”]\s*$',
            text,
            re.I | re.S,
        )
        if not mn:
            mn = re.search(
                r'(?:change|set|update|add)\s+(?:(?:the|its)\s+)?notes?\s+(?:to|as|:)\s+(.+)$',
                text,
                re.I | re.S,
            )
        if mn:
            out["notes"] = mn.group(1).strip()

    # Summary / description
    if not str(out.get("summary") or "").strip():
        ms = re.search(
            r'(?:change|set|update)\s+(?:(?:the|its)\s+)?(?:summary|description)\s+(?:to|as)\s+["“]?(.+?)["”]?\s*$',
            text,
            re.I | re.S,
        )
        if ms:
            out["summary"] = ms.group(1).strip()

    # Rating
    if out.get("rating") is None:
        mr = re.search(r'\b(?:rate(?:\s+it|\s+this)?|rating\s+(?:to|as|=)?)\s*(\d+(?:\.\d+)?)\b', text, re.I)
        if mr:
            val = float(mr.group(1))
            if 0.0 <= val <= 10.0:
                out["rating"] = val

    # Tags add / remove
    if not str(out.get("add_tags") or "").strip():
        mt = re.search(r'\badd\s+tags?\s+(.+)$', text, re.I)
        if mt:
            out["add_tags"] = ",".join(t.strip().lstrip("#") for t in re.split(r"[,\s]+", mt.group(1).strip()) if t.strip())
    if not str(out.get("remove_tags") or "").strip():
        mt = re.search(r'\bremove\s+tags?\s+(.+)$', text, re.I)
        if mt:
            out["remove_tags"] = ",".join(t.strip().lstrip("#") for t in re.split(r"[,\s]+", mt.group(1).strip()) if t.strip())

    # NSFW / blur toggle
    if out.get("nsfw") is None:
        if re.search(r'\b(unblur|no\s+nsfw|not\s+nsfw|remove\s+blur|mark\s+(?:as\s+)?safe)\b', text, re.I):
            out["nsfw"] = False
        elif re.search(r'\b(blur(?:\s+it|\s+this)?|mark\s+(?:as\s+)?(?:nsfw|sensitive|private))\b', text, re.I):
            out["nsfw"] = True

    return out


def execute_prompt(
    prompt: str,
    context: Optional[Dict[str, Any]] = None,
    confirm_token: Optional[str] = None,
    model_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Orchestrate a plain-text user command using the selected AI model + manage.py."""
    manage.ensure_catalog_files()
    items = manage.load_catalog()["items"]
    selected_model = normalize_model_id(model_id or (context or {}).get("model"))
    model_meta = MODEL_MAP[selected_model]

    # Handle confirmed destructive bulk operation first
    if confirm_token:
        plan = _pop_pending_plan(confirm_token)
        if not plan:
            return {"ok": False, "status": "expired", "message": "Confirmation expired. Please run the command again."}
        if plan.get("action") == "remove_items":
            ids = plan.get("ids") or []
            res = manage.remove_items_by_ids(ids)
            return {
                "ok": True,
                "status": "executed",
                "engine": plan.get("engine", "apple-intelligence"),
                "skill": "remove_items",
                "message": f"Removed {len(res.get('removed') or [])} item(s). You can undo this.",
                "result": res,
                "reload": True,
                "close_modal": bool(plan.get("close_modal")),
                "undo": res.get("undo"),
            }
        return {"ok": False, "status": "error", "message": "Unknown confirmation action."}

    raw_prompt = (prompt or "").strip()
    if not raw_prompt:
        return {"ok": False, "status": "empty", "message": "Type a command first."}

    ctx = context or {}
    clean_prompt = _normalize_typos(raw_prompt)
    urls = extract_urls(raw_prompt)
    date_phrase = manage.extract_date_phrase(clean_prompt)
    scope, modal_item, visible_ids = _resolve_scope(ctx, items)
    candidates = _find_candidate_items(clean_prompt, items)
    available_folders = sorted({it.get("folder") or "" for it in items if it.get("folder")})
    today_iso = manage.now_iso()[:10]

    active_filters = {
        k: v for k, v in {
            "folder": ctx.get("folder"),
            "type": ctx.get("type_filter"),
            "status": ctx.get("status_filter"),
            "tag": ctx.get("tag_filter"),
            "query": ctx.get("query"),
        }.items() if v
    }

    route_payload = {
        "prompt": clean_prompt,
        "today": today_iso,
        "scope": scope,
        "modal_item": _compact_item(modal_item) if modal_item else None,
        "active_filters": active_filters,
        "visible_count": len(visible_ids),
        "extracted_urls": urls,
        "extracted_date_text": date_phrase or "",
        "candidate_items": candidates,
        "available_folders": available_folders[:15],
    }

    engine = selected_model
    route = _call_model("route", route_payload, model_id=selected_model)
    if route is None or not route.get("ok"):
        # If the user explicitly picked a remote provider (Groq/Gemini) and it failed, tell them plainly instead of silently downgrading!
        if model_meta["provider"] in {"groq", "gemini"} and route and route.get("error"):
            return {
                "ok": False,
                "status": "error",
                "engine": selected_model,
                "model": model_meta["label"],
                "skill": "help_chat",
                "message": str(route["error"]),
            }
        engine = "rule-fallback"
        route = _rule_fallback_route(clean_prompt, scope, urls, candidates)

    skill = str(route.get("skill") or "help_chat")
    route_scope = str(route.get("target_scope") or "current")
    route_query = str(route.get("target_query") or "").strip()
    reason = str(route.get("reason") or "")

    # Guardrail: "add X, mark watched on july 31" is ALWAYS add_item (not editing a random existing item!)
    if (
        skill in {"set_status", "edit_item"}
        and re.match(r"^(?:please\s+)?(?:add|save|create|log)\b", clean_prompt, re.I)
        and not re.match(r"^(?:please\s+)?add\s+(?:a\s+|an\s+|the\s+)?(?:link|note|tag|rating|comment)\b", clean_prompt, re.I)
        and not re.match(r"^(?:please\s+)?add\s+\S+\s+link\b", clean_prompt, re.I)
        and not candidates
    ):
        skill = "add_item"
        route_scope = "none"

    # Guardrail: small models occasionally pick add_item when user is pasting a purchase/watch link onto an open item
    if urls and skill == "add_item" and (ADD_LINK_HINT_WORDS.search(clean_prompt) or (scope == "modal" and not re.search(r"\b(new bookmark|new item|save this page|add movie|add book|add anime|add series|add app)\b", clean_prompt, re.I))):
        skill = "add_link"
        route_scope = "current" if scope == "modal" else ("named" if candidates else "current")

    # Guardrail: "show only abandoned", "filter books", etc. are UI filter actions, never mutations
    if skill in {"set_status", "edit_item", "help_chat"} and re.match(r"^(?:show|filter|display|list|find|view)\b", clean_prompt, re.I):
        if not re.search(r"\b(mark|set|change|update|rename|rate|add|remove|delete)\b", clean_prompt, re.I):
            skill = "filter_view"
            route_scope = "none"

    # Guardrail: "organize books folder in folders like ..." is always organize
    if re.search(r"\b(organize|organise|reorganize|reorganise|categorize|categorise|group)\b.*\b(folder|books|movies|series|anime|videos|audio|apps|stories|links|subfolders?)\b", clean_prompt, re.I):
        skill = "organize"
        route_scope = "none"

    if skill == "organize":
        org_ext: Dict[str, Any] = {}
        if engine != "rule-fallback":
            ep = {k: v for k, v in route_payload.items() if k != "today"}
            ep["skill"] = "organize"
            res_ext = _call_model("extract", ep, model_id=selected_model)
            if res_ext and res_ext.get("ok"):
                org_ext = res_ext
        target_folder, suggested_subfolders = _parse_organize_request(clean_prompt, ctx, org_ext)
        if target_folder:
            return _run_semantic_organize(
                target_folder=target_folder,
                suggested_subfolders=suggested_subfolders,
                prompt=clean_prompt,
                items=items,
                model_id=selected_model,
                reason=reason or f"Categorize {target_folder}",
            )
        code, data = manage.run_cli_capture(["organize"])
        moved = data.get("moved") or []
        msg = f"Organized folders: moved {len(moved)} item(s)." if moved else "Folders are already clean and organized."
        return {
            "ok": code == 0,
            "status": "executed",
            "engine": engine,
            "model": model_meta["label"],
            "skill": skill,
            "reason": reason,
            "message": msg,
            "result": data,
            "reload": bool(moved),
            "undo": manage.get_undo_info(),
        }

    if skill == "prune_orphans":
        code, data = manage.run_cli_capture(["prune"])
        removed = data.get("removed", 0)
        msg = f"Pruned {removed} orphaned thumbnail file(s)." if removed else "No orphaned thumbnails found."
        return {
            "ok": code == 0,
            "status": "executed",
            "engine": engine,
            "skill": skill,
            "reason": reason,
            "message": msg,
            "result": data,
            "reload": False,
        }

    if skill == "verify":
        code, data = manage.run_cli_capture(["verify"])
        errs = data.get("errors") or []
        warns = data.get("warnings") or []
        msg = (
            f"Catalog OK · {data.get('item_count', 0)} items across {data.get('folder_count', 0)} folders"
            + (f" ({len(warns)} warning(s))." if warns else ".")
            if not errs
            else f"Found {len(errs)} error(s): {'; '.join(errs[:2])}"
        )
        return {
            "ok": code == 0,
            "status": "executed",
            "engine": engine,
            "skill": skill,
            "reason": reason,
            "message": msg,
            "result": data,
            "reload": False,
        }

    # Stage 2: focused skill-specific extraction (omit "today" so small models never copy today into date_text;
    # omit "available_folders" for add_item so "bookmark" never confuses the model into picking "Books"!)
    omit_keys = {"today"} | ({"available_folders"} if skill == "add_item" else set())
    extract_payload = {k: v for k, v in route_payload.items() if k not in omit_keys}
    extract_payload["skill"] = skill
    ext_res = _call_model("extract", extract_payload, model_id=selected_model) if engine != "rule-fallback" else None
    extracted = ext_res if (ext_res and ext_res.get("ok")) else {}

    # Smart auto-add: if user said "watched <new movie> on july 31 in 3D ..." and it's NOT in the catalog yet,
    # promote cleanly to add_item so they can log & create in a single natural sentence!
    if (
        skill == "set_status"
        and scope == "all"
        and not candidates
        and not re.search(r"\b(this|these|those|them|all|everything)\b", clean_prompt, re.I)
        and str(extracted.get("target_query") or route_query or "").strip()
    ):
        skill = "add_item"
        route_scope = "none"
        omit_keys = {"today", "available_folders"}
        add_extract_payload = {k: v for k, v in route_payload.items() if k not in omit_keys}
        add_extract_payload["skill"] = "add_item"
        re_ext = _call_model("extract", add_extract_payload, model_id=selected_model) if engine != "rule-fallback" else None
        if re_ext and re_ext.get("ok"):
            extracted = re_ext

    if skill == "add_item":
        argv = _build_add_args(clean_prompt, extracted, urls, date_phrase, model_id=selected_model)
        before_items = manage.load_catalog()["items"]
        code, data = manage.run_cli_capture(argv)
        if code == 0:
            if data.get("status") == "created":
                manage.push_undo_snapshot(f"Add '{data.get('title')}'", before_items)
            msg = {
                "created": f"Added '{data.get('title')}' to {data.get('folder')}.",
                "updated": f"Updated existing '{data.get('title')}' in {data.get('folder')}.",
                "unchanged": f"'{data.get('title')}' is already saved in {data.get('folder')}.",
            }.get(data.get("status"), f"Saved '{data.get('title', 'item')}'.")
            if (
                data.get("status") == "created"
                and data.get("thumbnail_source") == "fallback-svg"
                and not urls
            ):
                msg += " (Poster lookup didn't find a match — click Refresh or upload an image in Edit.)"
            return {
                "ok": True,
                "status": "executed",
                "engine": engine,
                "skill": skill,
                "reason": reason,
                "message": msg,
                "result": data,
                "reload": True,
                "undo": manage.get_undo_info(),
            }
        return {"ok": False, "status": "error", "engine": engine, "skill": skill, "message": data.get("error") or "Failed to add item."}

    if skill == "set_status":
        target_ids, err = _resolve_target_ids(
            scope=scope,
            modal_item=modal_item,
            visible_ids=visible_ids,
            items=items,
            route_scope=route_scope,
            target_id=str(extracted.get("target_id") or ""),
            target_query=str(extracted.get("target_query") or route_query),
            candidates=candidates,
            prompt=clean_prompt,
        )
        if err:
            return {**err, "engine": engine, "skill": skill}
        st_val = str(extracted.get("status") or "").strip()
        explicit_st = _detect_status_from_text(clean_prompt)
        # Always trust unmistakable explicit status verbs over a small on-device model's enum slip
        if explicit_st:
            st_val = explicit_st
        if not st_val:
            return {"ok": False, "status": "clarify", "engine": engine, "skill": skill, "message": "Which status should I set (Wishlisted, In-progress, Complete, Abandoned, or Bookmarked)?"}
        # Always prefer deterministically extracted date phrase (e.g. "2 days ago") over LLM output
        dt_text = (date_phrase or str(extracted.get("date_text") or "")).strip() or None
        parsed_dt = None
        if dt_text:
            try:
                parsed_dt = manage.parse_flexible_date(dt_text)
            except manage.CatalogError:
                parsed_dt = None
        note = str(extracted.get("note") or "").strip()
        res = manage.set_status_by_ids(target_ids, st_val, date=parsed_dt, note=note)
        updated = res.get("updated") or []
        if updated:
            date_disp = f" ({updated[0]['status_updated_at'][:10]})" if parsed_dt else ""
            if len(updated) == 1:
                msg = f"Marked '{updated[0]['title']}' as {updated[0]['status_label']}{date_disp}."
            else:
                msg = f"Updated status on {len(updated)} items to {st_val}{date_disp}."
        else:
            msg = "No status changes needed."
        return {
            "ok": True,
            "status": "executed",
            "engine": engine,
            "skill": skill,
            "reason": reason,
            "message": msg,
            "result": res,
            "reload": bool(updated),
            "undo": res.get("undo"),
        }

    if skill == "add_link":
        target_ids, err = _resolve_target_ids(
            scope=scope,
            modal_item=modal_item,
            visible_ids=visible_ids,
            items=items,
            route_scope=route_scope,
            target_id=str(extracted.get("target_id") or ""),
            target_query=str(extracted.get("target_query") or route_query),
            candidates=candidates,
            prompt=clean_prompt,
        )
        if err:
            return {**err, "engine": engine, "skill": skill}
        if len(target_ids) != 1:
            return {"ok": False, "status": "clarify", "engine": engine, "skill": skill, "message": "Open a single item or name which bookmark should get that link."}
        url = str(extracted.get("url") or "").strip()
        if urls and (not url or url not in urls):
            url = urls[0]
        if not url:
            return {"ok": False, "status": "clarify", "engine": engine, "skill": skill, "message": "Paste the http/https URL you want to attach."}
        custom_label = str(extracted.get("label") or "").strip() if EXPLICIT_CUSTOM_LABEL_WORDS.search(clean_prompt) else ""
        kind = str(extracted.get("kind") or "link").strip().lower()
        if kind == "auto":
            if re.search(r"\b(buy|purchase|amazon|flipkart|store|book)\b", clean_prompt, re.I):
                kind = "buy"
            elif re.search(r"\b(watch|stream|netflix|prime|hotstar|crunchyroll)\b", clean_prompt, re.I):
                kind = "watch"
            elif re.search(r"\b(listen|spotify|podcast|audible)\b", clean_prompt, re.I):
                kind = "listen"
            elif re.search(r"\b(read|kindle|kobo)\b", clean_prompt, re.I):
                kind = "read"
            else:
                kind = "link"
        argv = ["link", "add", target_ids[0], url, "--kind", kind]
        if custom_label:
            argv += ["--label", custom_label]
        code, data = manage.run_cli_capture(argv)
        label_used = custom_label or manage.derive_link_label(url)
        return {
            "ok": code == 0,
            "status": "executed" if code == 0 else "error",
            "engine": engine,
            "skill": skill,
            "reason": reason,
            "message": f"Added '{label_used}' link to '{data.get('title')}'." if code == 0 else data.get("error", "Could not add link."),
            "result": data,
            "reload": code == 0,
            "undo": manage.get_undo_info(),
        }

    if skill == "remove_link":
        target_ids, err = _resolve_target_ids(
            scope=scope,
            modal_item=modal_item,
            visible_ids=visible_ids,
            items=items,
            route_scope=route_scope,
            target_id=str(extracted.get("target_id") or ""),
            target_query=str(extracted.get("target_query") or route_query),
            candidates=candidates,
            prompt=clean_prompt,
        )
        if err:
            return {**err, "engine": engine, "skill": skill}
        if len(target_ids) != 1:
            return {"ok": False, "status": "clarify", "engine": engine, "skill": skill, "message": "Open a single item or name which item's link to remove."}
        match_str = str(extracted.get("match") or "").strip()
        if not match_str:
            m = re.search(r"(?:remove|delete)\s+(?:the\s+)?(\w+)\s+link", clean_prompt, re.I)
            if m:
                match_str = m.group(1)
        if not match_str:
            return {"ok": False, "status": "clarify", "engine": engine, "skill": skill, "message": "Which link label or domain should I remove?"}
        code, data = manage.run_cli_capture(["link", "remove", target_ids[0], match_str])
        return {
            "ok": code == 0,
            "status": "executed",
            "engine": engine,
            "skill": skill,
            "reason": reason,
            "message": f"Removed link matching '{match_str}' from '{data.get('title')}'." if data.get("status") == "updated" else f"No link matched '{match_str}'.",
            "result": data,
            "reload": data.get("status") == "updated",
            "undo": manage.get_undo_info(),
        }

    if skill == "edit_item":
        target_ids, err = _resolve_target_ids(
            scope=scope,
            modal_item=modal_item,
            visible_ids=visible_ids,
            items=items,
            route_scope=route_scope,
            target_id=str(extracted.get("target_id") or ""),
            target_query=str(extracted.get("target_query") or route_query),
            candidates=candidates,
            prompt=clean_prompt,
        )
        if err:
            return {**err, "engine": engine, "skill": skill}
        if len(target_ids) != 1:
            return {"ok": False, "status": "clarify", "engine": engine, "skill": skill, "message": "Open a single item or name which bookmark to edit."}
        extracted = _extract_edit_fallbacks(clean_prompt, extracted)
        argv = ["edit", target_ids[0]]
        for flag, key in (
            ("--title", "title"),
            ("--folder", "folder"),
            ("--notes", "notes"),
            ("--summary", "summary"),
            ("--add-tags", "add_tags"),
            ("--remove-tags", "remove_tags"),
            ("--flow", "flow"),
            ("--stack", "stack"),
        ):
            val = str(extracted.get(key) or "").strip()
            if val:
                argv += [flag, val]
        if isinstance(extracted.get("year"), int) and re.search(rf"\b{extracted['year']}\b", clean_prompt):
            argv += ["--year", str(extracted["year"])]
        if isinstance(extracted.get("rating"), (int, float)) and 0 <= extracted["rating"] <= 10:
            rt_val = extracted["rating"]
            rt_int = int(rt_val) if float(rt_val).is_integer() else None
            if (rt_int is not None and re.search(rf"\b{rt_int}(?:\.0)?\b", clean_prompt)) or (str(round(float(rt_val), 1)) in clean_prompt):
                argv += ["--rating", str(rt_val)]
        if extracted.get("clear_notes") is True:
            argv.append("--clear-notes")
        if extracted.get("nsfw") is True:
            argv.append("--nsfw")
        elif extracted.get("nsfw") is False:
            argv.append("--no-nsfw")
        if extracted.get("refresh_thumbnail") is True:
            argv.append("--refresh-thumbnail")
        st_dt = (date_phrase or str(extracted.get("date_text") or "")).strip()
        if st_dt:
            try:
                argv += ["--status-date", manage.parse_flexible_date(st_dt)]
            except manage.CatalogError:
                pass
        add_dt = str(extracted.get("added_date_text") or "").strip()
        if add_dt:
            try:
                argv += ["--added-at", manage.parse_flexible_date(add_dt)]
            except manage.CatalogError:
                pass
        if len(argv) == 2:
            return {"ok": False, "status": "clarify", "engine": engine, "skill": skill, "message": "Tell me what field you want to change (title, notes, rating, tags, date, or folder)."}
        code, data = manage.run_cli_capture(argv)
        return {
            "ok": code == 0,
            "status": "executed" if code == 0 else "error",
            "engine": engine,
            "skill": skill,
            "reason": reason,
            "message": f"Updated '{data.get('title')}' ({', '.join(data.get('changed') or ['no changes'])})." if code == 0 else data.get("error", "Edit failed."),
            "result": data,
            "reload": code == 0 and data.get("status") == "updated",
            "undo": manage.get_undo_info(),
        }

    if skill == "remove_items":
        ext_scope = str(extracted.get("scope") or route_scope)
        year = extracted.get("year") if isinstance(extracted.get("year"), int) else None
        target_ids, err = _resolve_target_ids(
            scope=scope,
            modal_item=modal_item,
            visible_ids=visible_ids,
            items=items,
            route_scope=ext_scope,
            target_id=str(extracted.get("target_id") or ""),
            target_query=str(extracted.get("target_query") or route_query),
            candidates=candidates,
            prompt=clean_prompt,
            year=year,
        )
        if err:
            return {**err, "engine": engine, "skill": skill}
        if not target_ids:
            return {"ok": True, "status": "unchanged", "engine": engine, "skill": skill, "message": "No matching items to remove."}
        if len(target_ids) > 1:
            by_id = {it["id"]: it for it in items}
            preview = [_compact_item(by_id[i]) for i in target_ids if i in by_id]
            token = _store_pending_plan({
                "action": "remove_items",
                "ids": [p["id"] for p in preview],
                "engine": engine,
                "close_modal": False,
            })
            return {
                "ok": True,
                "status": "confirm_required",
                "engine": engine,
                "skill": skill,
                "reason": reason,
                "confirm_token": token,
                "action": "remove_items",
                "count": len(preview),
                "items": preview,
                "message": f"Confirm deleting {len(preview)} item(s): {_human_titles(items, [p['id'] for p in preview])}?",
            }
        # Single item delete -> immediate with 1-click Undo backup!
        res = manage.remove_items_by_ids(target_ids)
        removed = res.get("removed") or []
        return {
            "ok": True,
            "status": "executed",
            "engine": engine,
            "skill": skill,
            "reason": reason,
            "message": f"Removed '{removed[0]['title']}'." if removed else "Nothing removed.",
            "result": res,
            "reload": bool(removed),
            "close_modal": bool(modal_item and modal_item["id"] in target_ids),
            "undo": res.get("undo"),
        }

    if skill == "refresh_items":
        ext_scope = str(extracted.get("scope") or route_scope)
        target_ids, err = _resolve_target_ids(
            scope=scope,
            modal_item=modal_item,
            visible_ids=visible_ids,
            items=items,
            route_scope=ext_scope,
            target_id=str(extracted.get("target_id") or ""),
            target_query=str(extracted.get("target_query") or route_query),
            candidates=candidates,
            prompt=clean_prompt,
        )
        if err:
            return {**err, "engine": engine, "skill": skill}
        argv = ["refresh"]
        if len(target_ids) < len(items):
            for tid in target_ids:
                argv += ["--ids", tid]
        if extracted.get("thumbnails") is True or re.search(r"\b(poster|thumbnail|cover|image)s?\b", clean_prompt, re.I):
            argv.append("--thumbnails")
        code, data = manage.run_cli_capture(argv)
        upd = data.get("updated") or []
        checked = data.get("checked", 0)
        warns = data.get("warnings") or []
        if upd:
            msg = f"Refreshed {len(upd)} of {checked} item(s)" + (f" · {len(warns)} warning(s)." if warns else ".")
        else:
            msg = f"Checked {checked} item(s) — already up to date" + (f" · {len(warns)} warning(s)." if warns else ".")
        return {
            "ok": code == 0,
            "status": "executed",
            "engine": engine,
            "skill": skill,
            "reason": reason,
            "message": msg,
            "result": data,
            "reload": bool(upd),
        }

    if skill == "move_items":
        to_folder = str(extracted.get("to_folder") or "").strip()
        if not to_folder:
            m = re.search(r"\bto\s+([A-Za-z0-9/_ -]+)$", clean_prompt, re.I)
            if m:
                to_folder = m.group(1).strip()
        if not to_folder:
            return {"ok": False, "status": "clarify", "engine": engine, "skill": skill, "message": "Which folder should I move them to?"}
        from_folder = str(extracted.get("from_folder") or "").strip()
        if extracted.get("scope") == "from_folder" and from_folder:
            code, data = manage.run_cli_capture(["move", "--from-folder", from_folder, "--folder", to_folder])
            return {
                "ok": code == 0,
                "status": "executed" if code == 0 else "error",
                "engine": engine,
                "skill": skill,
                "reason": reason,
                "message": f"Moved {len(data.get('moved') or [])} item(s) from {from_folder} to {to_folder}." if code == 0 else data.get("error", "Move failed."),
                "result": data,
                "reload": code == 0,
                "undo": manage.get_undo_info(),
            }
        target_ids, err = _resolve_target_ids(
            scope=scope,
            modal_item=modal_item,
            visible_ids=visible_ids,
            items=items,
            route_scope=str(extracted.get("scope") or route_scope),
            target_id=str(extracted.get("target_id") or ""),
            target_query=str(extracted.get("target_query") or route_query),
            candidates=candidates,
            prompt=clean_prompt,
        )
        if err:
            return {**err, "engine": engine, "skill": skill}
        res = manage.move_items_by_ids(target_ids, to_folder, franchise=str(extracted.get("franchise") or "").strip() or None)
        moved = res.get("moved") or []
        return {
            "ok": True,
            "status": "executed",
            "engine": engine,
            "skill": skill,
            "reason": reason,
            "message": f"Moved {len(moved)} item(s) to {to_folder}." if moved else "Already in that folder.",
            "result": res,
            "reload": bool(moved),
            "undo": res.get("undo"),
        }

    if skill == "filter_view":
        inferred_status = _detect_status_from_text(clean_prompt)
        clear_flag = bool(extracted.get("clear")) or bool(re.search(r"\b(clear|reset)\s+filters?\b|\bshow\s+all\b", clean_prompt, re.I))
        raw_type = str(extracted.get("type") or "").strip().lower()
        clean_type = manage.TYPE_ALIASES.get(raw_type, raw_type) if raw_type else ""
        if clean_type not in manage.VALID_TYPES:
            clean_type = ""
        raw_st = str(extracted.get("status") or inferred_status or "").strip().lower()
        clean_st = manage.STATUS_ALIASES.get(raw_st, raw_st) if raw_st else ""
        if clean_st not in manage.VALID_STATUSES:
            clean_st = inferred_status or ""
        raw_folder = str(extracted.get("folder") or "").strip()
        clean_folder = ""
        if raw_folder:
            try:
                clean_folder, _ = manage.normalize_folder(raw_folder, clean_type or "link")
            except manage.CatalogError:
                clean_folder = ""
        filters = {
            "query": str(extracted.get("query") or "").strip(),
            "folder": clean_folder,
            "type": clean_type,
            "status": clean_st,
            "tag": str(extracted.get("tag") or "").strip().lstrip("#"),
            "clear": clear_flag,
        }
        return {
            "ok": True,
            "status": "filter",
            "engine": engine,
            "skill": skill,
            "reason": reason,
            "filters": filters,
            "message": "Cleared filters." if filters["clear"] else "Updated view filters.",
        }

    reply = str(extracted.get("reply") or "").strip()
    if not reply:
        reply = (
            "Try commands like: 'add Dune 2021', 'I just watched Hidden Figures 2 days ago', "
            "'add amazon link https://...', 'refresh', 'remove these', or 'reorganize'."
        )
    return {
        "ok": True,
        "status": "message",
        "engine": engine,
        "skill": "help_chat",
        "message": reply,
    }
