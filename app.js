(() => {
  "use strict";

  const TYPE_META = {
    movie: { label: "Movie", plural: "Movies", color: "#f59e0b" },
    series: { label: "Series", plural: "Series", color: "#38bdf8" },
    anime: { label: "Anime", plural: "Anime", color: "#fb7185" },
    "anime-movie": { label: "Anime Movie", plural: "Anime Movies", color: "#fb7185" },
    book: { label: "Book", plural: "Books", color: "#2dd4bf" },
    audio: { label: "Audio", plural: "Audio", color: "#c084fc" },
    podcast: { label: "Podcast", plural: "Podcasts", color: "#e879f9" },
    app: { label: "App Idea", plural: "App Ideas", color: "#34d399" },
    "app-link": { label: "App", plural: "Apps", color: "#10b981" },
    story: { label: "Story", plural: "Stories", color: "#fb923c" },
    video: { label: "Video", plural: "Videos", color: "#a78bfa" },
    link: { label: "Link", plural: "Links", color: "#818cf8" },
  };

  const STATUS_ORDER = ["wishlisted", "in-progress", "complete", "abandoned", "bookmarked", "booked", "bought", "rented"];
  const STATUS_COLORS = {
    booked: "var(--status-booked)",
    bought: "var(--status-bought)",
    rented: "var(--status-rented)",
    wishlisted: "var(--status-wishlisted)",
    "in-progress": "var(--status-progress)",
    complete: "var(--status-complete)",
    abandoned: "var(--status-abandoned)",
    bookmarked: "var(--status-bookmarked)",
  };
  const CANONICAL_STATUS_LABELS = {
    booked: "Booked",
    bought: "Bought",
    rented: "Rented",
    wishlisted: "Wishlisted",
    "in-progress": "In-progress",
    complete: "Complete",
    abandoned: "Abandoned",
    bookmarked: "Bookmarked",
  };
  const VIDEO_TYPES = new Set(["movie", "series", "anime", "anime-movie", "video"]);
  const BOOK_TYPES = new Set(["book", "story"]);
  const AUDIO_TYPES = new Set(["audio", "podcast"]);
  const RENTED_TYPES = new Set(["movie", "series", "app-link", "book", "video"]);
  const BOOKED_TYPES = new Set(["movie", "book"]);

  const FOLDER_ORDER = ["Movies", "Series", "Anime", "Books", "Audio", "Apps", "Videos", "Stories", "Links"];

  const LINK_LABEL_EXACT = {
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
  };

  const LINK_PREFIX_MATCH = [
    ["amazon.", "amazon"],
    ["audible.", "audible"],
    ["kindle.", "kindle"],
    ["books.google.", "google books"],
  ];

  const TWO_PART_TLDS = new Set([
    "co.in", "co.uk", "co.jp", "co.nz", "co.za", "com.au", "com.br", "com.sg",
    "org.uk", "net.in", "gov.in", "ac.in", "ac.uk",
  ]);

  const THEME_ORDER = ["auto", "light", "dark"];
  const mqlDark = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;
  const isHttp = window.location.protocol === "http:" || window.location.protocol === "https:";

  const state = {
    items: [],
    browsers: [],
    serverOnline: false,
    aiStatus: { available: false, reason: "offline" },
    undo: { available: false, count: 0, latest: null },
    folder: "",
    typeFilter: "",
    statusFilter: "",
    tag: "",
    query: "",
    sort: "recent",
    view: "drive",
    tagsExpanded: false,
    themeMode: "auto",
    cardZoom: 1,
    hidePrivate: true,
    modalItemId: null,
    modalMode: "view", // "view" | "edit"
    modalZoomed: false,
    showAddHistoryForm: false,
    draggingHistoryIdx: null,
    editingHistoryIdx: null,
    showAddLinkForm: false,
    currentFiltered: [], // items shown in active view (for arrow-key modal stepping)
    allMatching: [], // ALL items matching folder (incl. subfolders) + active filters (for AI context!)
    selectedIds: new Set(),
    lastSelectedId: null,
    draggingIds: [],
    aiBusy: false,
    aiModel: (() => {
      try {
        const saved = localStorage.getItem("bookmarks-ai-model");
        return ["apple-on-device", "groq-gpt-oss-120b", "gemini-helium-low", "gemini-helium-medium"].includes(saved) ? saved : "apple-on-device";
      } catch {
        return "apple-on-device";
      }
    })(),
    aiAutoCloseTimer: null,
    aiCountdown: 0,
    aiTimerCancelled: false,
  };

  const els = {
    homeBtn: document.getElementById("homeBtn"),
    breadcrumbs: document.getElementById("breadcrumbs"),
    searchInput: document.getElementById("searchInput"),
    sortSelect: document.getElementById("sortSelect"),
    blurToggle: document.getElementById("blurToggle"),
    eyeIconShown: document.getElementById("eyeIconShown"),
    eyeIconHidden: document.getElementById("eyeIconHidden"),
    addBtn: document.getElementById("addBtn"),
    themeToggle: document.getElementById("themeToggle"),
    themeIconAuto: document.getElementById("themeIconAuto"),
    themeIconLight: document.getElementById("themeIconLight"),
    themeIconDark: document.getElementById("themeIconDark"),
    themeLabel: document.getElementById("themeLabel"),
    zoomControl: document.getElementById("zoomControl"),
    zoomSlider: document.getElementById("zoomSlider"),
    zoomResetBtn: document.getElementById("zoomResetBtn"),
    headEyebrow: document.getElementById("headEyebrow"),
    headTitle: document.getElementById("headTitle"),
    undoBtn: document.getElementById("undoBtn"),
    statusBar: document.getElementById("statusBar"),
    countsBar: document.getElementById("countsBar"),
    tagsBar: document.getElementById("tagsBar"),
    activeFilters: document.getElementById("activeFilters"),
    catalogContainer: document.getElementById("catalogContainer"),
    footerStats: document.getElementById("footerStats"),
    footerMode: document.getElementById("footerMode"),
    detailModal: document.getElementById("detailModal"),
    modalCard: document.getElementById("modalCard"),
    modalBody: document.getElementById("modalBody"),
    modalPrev: document.getElementById("modalPrev"),
    modalNext: document.getElementById("modalNext"),
    modalZoomBtn: document.getElementById("modalZoomBtn"),
    modalRefreshBtn: document.getElementById("modalRefreshBtn"),
    modalEditBtn: document.getElementById("modalEditBtn"),
    modalClose: document.getElementById("modalClose"),
    modalEditLeft: document.getElementById("modalEditLeft"),
    modalEditRight: document.getElementById("modalEditRight"),
    addModal: document.getElementById("addModal"),
    addModalCancel: document.getElementById("addModalCancel"),
    addModalSubmit: document.getElementById("addModalSubmit"),
    addForm: document.getElementById("addForm"),
    aiDock: document.getElementById("aiDock"),
    aiReply: document.getElementById("aiReply"),
    aiForm: document.getElementById("aiForm"),
    aiModelBtn: document.getElementById("aiModelBtn"),
    aiModelIcon: document.getElementById("aiModelIcon"),
    aiModelSup: document.getElementById("aiModelSup"),
    aiContextChip: document.getElementById("aiContextChip"),
    aiInput: document.getElementById("aiInput"),
    aiSendBtn: document.getElementById("aiSendBtn"),
    toastStack: document.getElementById("toastStack"),
  };

  function h(tag, attrs = {}, children = []) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === null || v === undefined || v === false) continue;
      if (k === "className") {
        node.className = v;
      } else if (k === "dataset") {
        for (const [dk, dv] of Object.entries(v)) node.dataset[dk] = dv;
      } else if (k.startsWith("on") && typeof v === "function") {
        node.addEventListener(k.slice(2).toLowerCase(), v);
      } else if (v === true) {
        node.setAttribute(k, "");
      } else {
        node.setAttribute(k, String(v));
      }
    }
    const list = Array.isArray(children) ? children : [children];
    for (const child of list) {
      if (child === null || child === undefined || child === false) continue;
      node.appendChild(
        typeof child === "string" || typeof child === "number"
          ? document.createTextNode(String(child))
          : child
      );
    }
    return node;
  }

  function svgIcon(paths, size = 15, fill = "none") {
    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(ns, "svg");
    svg.setAttribute("width", String(size));
    svg.setAttribute("height", String(size));
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("fill", fill);
    svg.setAttribute("stroke", "currentColor");
    svg.setAttribute("stroke-width", "1.9");
    svg.setAttribute("stroke-linecap", "round");
    svg.setAttribute("stroke-linejoin", "round");
    for (const d of paths) {
      const p = document.createElementNS(ns, "path");
      p.setAttribute("d", d);
      svg.appendChild(p);
    }
    return svg;
  }

  function safeHttpUrl(url) {
    if (!url || typeof url !== "string") return "";
    try {
      const parsed = new URL(url.trim());
      return parsed.protocol === "http:" || parsed.protocol === "https:" ? parsed.href : "";
    } catch {
      return "";
    }
  }

  function safeThumbPath(path, version = "") {
    if (!path || typeof path !== "string") return "";
    if (!path.startsWith("assets/thumbnails/") || path.includes("..")) return "";
    return version ? `${path}?v=${encodeURIComponent(version)}` : path;
  }

  function deriveLinkLabel(url) {
    if (!url) return "link";
    try {
      let host = new URL(url.trim()).hostname.toLowerCase().replace(/\.$/, "");
      for (const pfx of ["www.", "m.", "en.", "mobile."]) {
        if (host.startsWith(pfx)) host = host.slice(pfx.length);
      }
      if (LINK_LABEL_EXACT[host]) return LINK_LABEL_EXACT[host];
      for (const [pfx, label] of LINK_PREFIX_MATCH) {
        if (host.startsWith(pfx)) return label;
      }
      const parts = host.split(".");
      for (let i = 0; i < parts.length - 1; i++) {
        const suffix = parts.slice(i).join(".");
        if (LINK_LABEL_EXACT[suffix]) return LINK_LABEL_EXACT[suffix];
        for (const [pfx, label] of LINK_PREFIX_MATCH) {
          if (suffix.startsWith(pfx)) return label;
        }
      }
      if (parts.length >= 3 && TWO_PART_TLDS.has(parts.slice(-2).join("."))) return parts[parts.length - 3];
      if (parts.length >= 2) return parts[parts.length - 2];
      return host || "link";
    } catch {
      return "link";
    }
  }

  function normalizeStatusKey(raw) {
    const k = String(raw || "").toLowerCase();
    if (STATUS_ORDER.includes(k)) return k;
    if (["watched", "read", "listened", "used", "built", "done"].includes(k)) return "complete";
    if (["watching", "reading", "listening", "testing", "building"].includes(k)) return "in-progress";
    if (["wishlist", "to-build", "to-watch", "to-read", "to-listen", "to-try"].includes(k)) return "wishlisted";
    if (["dropped", "dnf", "quit"].includes(k)) return "abandoned";
    if (["rewatch", "saved", "bookmark"].includes(k)) return "bookmarked";
    return "wishlisted";
  }

  function statusesForType(itemType, currentStatus = "") {
    const list = STATUS_ORDER.filter((st) => {
      if (st === "rented") return RENTED_TYPES.has(itemType);
      if (st === "booked") return BOOKED_TYPES.has(itemType);
      return true;
    });
    if (currentStatus && !list.includes(currentStatus) && STATUS_ORDER.includes(currentStatus)) {
      list.push(currentStatus);
    }
    return list;
  }

  function statusLabel(status, itemType = "link", folder = "") {
    const canon = normalizeStatusKey(status);
    const isAppLink = itemType === "app-link";
    if (canon === "bookmarked") return "Bookmarked";
    if (canon === "abandoned") return "Abandoned";
    if (canon === "booked") return itemType === "book" ? "Ordered" : "Booked";
    if (canon === "bought") return "Bought";
    if (canon === "rented") {
      if (isAppLink) return "Subscribed";
      if (itemType === "book" || itemType === "video") return "Borrowed";
      return "Rented";
    }
    if (canon === "complete") {
      if (VIDEO_TYPES.has(itemType)) return "Watched";
      if (BOOK_TYPES.has(itemType)) return "Read";
      if (AUDIO_TYPES.has(itemType)) return "Listened";
      if (itemType === "app") return "Built";
      if (isAppLink) return "Used";
      return "Complete";
    }
    if (canon === "in-progress") {
      if (VIDEO_TYPES.has(itemType)) return "Watching";
      if (BOOK_TYPES.has(itemType)) return "Reading";
      if (AUDIO_TYPES.has(itemType)) return "Listening";
      if (itemType === "app") return "Building";
      if (isAppLink) return "Testing";
      return "In-progress";
    }
    if (VIDEO_TYPES.has(itemType)) return "To Watch";
    if (BOOK_TYPES.has(itemType)) return "To Read";
    if (AUDIO_TYPES.has(itemType)) return "To Listen";
    if (itemType === "app") return "To Build";
    if (isAppLink) return "To Try";
    return "Wishlisted";
  }

  function todayInputDate() {
    const d = new Date();
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, "0");
    const day = String(d.getDate()).padStart(2, "0");
    return `${y}-${m}-${day}`;
  }

  function toInputDate(iso) {
    if (!iso) return todayInputDate();
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return todayInputDate();
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, "0");
    const day = String(d.getDate()).padStart(2, "0");
    return `${y}-${m}-${day}`;
  }

  function formatDate(iso, short = false) {
    if (!iso) return "";
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return "";
    if (short) {
      const sameYear = d.getFullYear() === new Date().getFullYear();
      return d.toLocaleDateString(undefined, sameYear
        ? { month: "short", day: "numeric" }
        : { month: "short", day: "numeric", year: "2-digit" });
    }
    return d.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
  }

  function latestStatusDate(item) {
    if (item.status_updated_at) return item.status_updated_at;
    const hist = item.status_history;
    if (Array.isArray(hist) && hist.length > 0) return hist[hist.length - 1].at;
    return item.added_at || item.updated_at || "";
  }

  function showToast(message, isError = false) {
    const t = h("div", { className: `toast${isError ? " error" : ""}` }, message);
    els.toastStack.appendChild(t);
    setTimeout(() => {
      t.remove();
    }, isError ? 5200 : 3200);
  }

  async function api(path, { method = "GET", body = null } = {}) {
    const opts = {
      method,
      headers: { "X-Bookmarks-Local": "1" },
      cache: "no-store",
    };
    if (body !== null) {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(body);
    }
    const res = await fetch(path, opts);
    const data = await res.json().catch(() => ({ ok: false, error: `HTTP ${res.status}` }));
    if (!res.ok && data.ok === undefined) data.ok = false;
    return { status: res.status, data };
  }

  function browserLabel(browserId) {
    if (!browserId) return "";
    const low = String(browserId).toLowerCase();
    const match = (state.browsers || []).find((b) => String(b.id).toLowerCase() === low);
    return match ? match.label : browserId;
  }

  function itemLinkProps(item, href, extra = {}) {
    const chosen = item && item.browser ? String(item.browser).trim().toLowerCase() : "";
    const props = {
      href,
      target: "_blank",
      rel: "noopener noreferrer",
      ...extra,
    };
    if (chosen) {
      const bLabel = browserLabel(chosen);
      props.title = props.title ? `${props.title} (opens in ${bLabel})` : `${href} (opens in ${bLabel})`;
      if (state.serverOnline) {
        props.onClick = async (e) => {
          e.preventDefault();
          e.stopPropagation();
          const { data } = await api("/api/open-link", {
            method: "POST",
            body: { url: href, browser: chosen },
          });
          if (!data || !data.ok) {
            showToast((data && data.error) || `Could not open link in ${bLabel}`, true);
          }
        };
      }
    }
    return props;
  }

  function isInFolder(itemFolder, prefix) {
    if (!prefix) return true;
    return itemFolder === prefix || itemFolder.startsWith(prefix + "/");
  }

  function folderColor(folderPath) {
    const low = (folderPath || "").toLowerCase();
    if (low.startsWith("anime")) return "#fb7185";
    if (low.startsWith("movies")) return "#f59e0b";
    if (low.startsWith("series")) return "#38bdf8";
    if (low.startsWith("books")) return "#2dd4bf";
    if (low.startsWith("audio")) return "#c084fc";
    if (low.startsWith("apps")) return "#34d399";
    if (low.startsWith("stories")) return "#fb923c";
    if (low.startsWith("videos")) return "#a78bfa";
    if (low.startsWith("links")) return "#818cf8";
    return "#94a3b8";
  }

  function lastUpdatedMs(item) {
    const raw = item.updated_at || item.added_at || "";
    if (!raw) return 0;
    const ms = Date.parse(raw);
    return Number.isFinite(ms) ? ms : 0;
  }

  function sortByRecent(list) {
    return [...list].sort(
      (a, b) => lastUpdatedMs(b) - lastUpdatedMs(a) || (a.title || "").localeCompare(b.title || "")
    );
  }

  function sortItems(list) {
    const sorted = [...list];
    sorted.sort((a, b) => {
      switch (state.sort) {
        case "title":
          return (a.title || "").localeCompare(b.title || "");
        case "year":
          return (b.year || 0) - (a.year || 0) || (a.title || "").localeCompare(b.title || "");
        case "rating":
          return (b.rating ?? -1) - (a.rating ?? -1) || (a.title || "").localeCompare(b.title || "");
        case "folder":
          return (a.folder || "").localeCompare(b.folder || "") || (a.title || "").localeCompare(b.title || "");
        case "status_date":
          return (latestStatusDate(b) || "").localeCompare(latestStatusDate(a) || "") || (a.title || "").localeCompare(b.title || "");
        case "recent":
        default:
          return lastUpdatedMs(b) - lastUpdatedMs(a) || (a.title || "").localeCompare(b.title || "");
      }
    });
    return sorted;
  }

  function getVisibleItems() {
    return state.hidePrivate ? state.items.filter((it) => !it.nsfw) : state.items;
  }

  function getScopeItems() {
    return getVisibleItems().filter((it) => isInFolder(it.folder, state.folder));
  }

  function hasActiveFilter() {
    return Boolean(state.typeFilter || state.statusFilter || state.tag || state.query.trim());
  }

  function getFilteredItems({ ignoreStatus = false } = {}) {
    const statusLabelForItem = (st, it) => statusLabel(st, it.type, it.folder);
    const q = state.query.trim().toLowerCase();
    const list = getScopeItems().filter((it) => {
      if (state.typeFilter && it.type !== state.typeFilter) return false;
      if (!ignoreStatus && state.statusFilter && normalizeStatusKey(it.status) !== state.statusFilter) return false;
      if (state.tag && !(it.tags || []).some((t) => t.toLowerCase() === state.tag.toLowerCase())) return false;
      if (q) {
        const hay = [
          it.title,
          it.folder,
          it.type,
          it.status,
          statusLabelForItem(it.status, it),
          it.meta,
          it.summary,
          it.notes,
          it.domain,
          it.url,
          it.year ? String(it.year) : "",
          ...(it.tags || []),
          ...((it.links || []).map((l) => `${l.label} ${l.url}`)),
        ]
          .join(" ")
          .toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
    return sortItems(list);
  }

  function inferUniformType(items) {
    if (state.typeFilter) return state.typeFilter;
    if (items.length === 0) return null;
    const types = new Set(items.map((it) => it.type));
    if (types.size === 1) return items[0].type;
    // Check if all fall in same verb family
    if (Array.from(types).every((t) => VIDEO_TYPES.has(t))) return "movie";
    if (Array.from(types).every((t) => BOOK_TYPES.has(t))) return "book";
    if (Array.from(types).every((t) => AUDIO_TYPES.has(t))) return "audio";
    return null;
  }

  function getDriveFolders(items, prefix) {
    const scoped = items.filter((it) => isInFolder(it.folder, prefix));
    const depth = prefix ? prefix.split("/").length : 0;
    const buckets = new Map();

    for (const it of scoped) {
      const parts = (it.folder || "").split("/").filter(Boolean);
      if (parts.length <= depth) continue;
      const seg = parts[depth];
      const nextPath = prefix ? `${prefix}/${seg}` : seg;
      if (!buckets.has(nextPath)) {
        buckets.set(nextPath, { name: seg, fullPath: nextPath, items: [] });
      }
      buckets.get(nextPath).items.push(it);
    }

    const result = [];
    for (const entry of buckets.values()) {
      const labelParts = [entry.name];
      let targetPath = entry.fullPath;
      while (prefix !== "") {
        const directCount = entry.items.filter((it) => it.folder === targetPath).length;
        if (directCount > 0) break;
        const d = targetPath.split("/").length;
        const nextSegs = new Set(entry.items.map((it) => it.folder.split("/")[d]).filter(Boolean));
        if (nextSegs.size !== 1) break;
        const only = nextSegs.values().next().value;
        labelParts.push(only);
        targetPath = `${targetPath}/${only}`;
      }
      const td = targetPath.split("/").length;
      const childNames = Array.from(
        new Set(entry.items.map((it) => it.folder.split("/")[td]).filter(Boolean))
      ).sort();
      result.push({
        label: labelParts.join(" / "),
        fullPath: targetPath,
        count: entry.items.length,
        subtitle: childNames.slice(0, 4).join(" · "),
      });
    }

    result.sort((a, b) => {
      if (prefix === "") {
        const oa = FOLDER_ORDER.indexOf(a.label);
        const ob = FOLDER_ORDER.indexOf(b.label);
        if (oa !== -1 || ob !== -1) return (oa === -1 ? 99 : oa) - (ob === -1 ? 99 : ob);
      }
      return a.label.localeCompare(b.label);
    });
    return result;
  }

  function selectFolder(path) {
    state.folder = path;
    state.tag = "";
    state.typeFilter = "";
    state.tagsExpanded = false;
    clearSelection({ silent: true });
    render();
    window.scrollTo({ top: 0, behavior: "instant" });
  }

  function clearSelection({ silent = false } = {}) {
    state.selectedIds.clear();
    state.lastSelectedId = null;
    if (!silent) render();
  }

  function toggleItemSelection(itemId, { range = false } = {}) {
    if (!state.serverOnline) return;
    if (range && state.lastSelectedId) {
      const ids = state.currentFiltered.map((it) => it.id);
      const a = ids.indexOf(state.lastSelectedId);
      const b = ids.indexOf(itemId);
      if (a !== -1 && b !== -1) {
        const [start, end] = a < b ? [a, b] : [b, a];
        for (let i = start; i <= end; i++) state.selectedIds.add(ids[i]);
        state.lastSelectedId = itemId;
        render();
        return;
      }
    }
    if (state.selectedIds.has(itemId)) {
      state.selectedIds.delete(itemId);
    } else {
      state.selectedIds.add(itemId);
    }
    state.lastSelectedId = itemId;
    render();
  }

  function createDragGhost(count) {
    const ghost = h("div", { className: "drag-ghost" }, `${count} item${count === 1 ? "" : "s"}`);
    document.body.appendChild(ghost);
    return ghost;
  }

  function onItemDragStart(e, itemId) {
    if (!state.serverOnline) {
      e.preventDefault();
      return;
    }
    const ids = state.selectedIds.has(itemId) && state.selectedIds.size > 0
      ? Array.from(state.selectedIds)
      : [itemId];
    state.draggingIds = ids;
    e.dataTransfer.effectAllowed = "move";
    try {
      e.dataTransfer.setData("application/x-bookmarks-items", JSON.stringify(ids));
      e.dataTransfer.setData("text/plain", ids.join(","));
    } catch {
      // ignore
    }
    if (ids.length > 1 && e.dataTransfer.setDragImage) {
      const ghost = createDragGhost(ids.length);
      e.dataTransfer.setDragImage(ghost, 20, 16);
      setTimeout(() => ghost.remove(), 0);
    }
    els.statusBar.classList.add("drag-active");
    document.querySelectorAll("[data-item-id]").forEach((el) => {
      if (ids.includes(el.dataset.itemId)) el.classList.add("is-dragging");
    });
  }

  function onItemDragEnd() {
    state.draggingIds = [];
    els.statusBar.classList.remove("drag-active");
    document.querySelectorAll(".drop-target").forEach((el) => el.classList.remove("drop-target"));
    document.querySelectorAll(".is-dragging").forEach((el) => el.classList.remove("is-dragging"));
  }

  async function bulkRemoveItems(ids) {
    if (!state.serverOnline || !Array.isArray(ids) || ids.length === 0) return;
    const { data } = await api("/api/bulk", {
      method: "POST",
      body: { action: "remove", ids },
    });
    if (data.ok) {
      const removed = data.removed || [];
      if (data.undo) state.undo = data.undo;
      clearSelection({ silent: true });
      if (removed.length > 0) {
        const msg = removed.length === 1
          ? `Deleted "${removed[0].title}" · click Undo to restore`
          : `Deleted ${removed.length} items · click Undo to restore`;
        showToast(msg);
      }
      await reloadCatalog();
    } else {
      showToast(data.error || "Could not delete item(s)", true);
    }
  }

  async function bulkSetStatus(ids, statusKey, statusDisplayLabel) {
    if (!state.serverOnline || !Array.isArray(ids) || ids.length === 0) return;
    const { data } = await api("/api/bulk", {
      method: "POST",
      body: { action: "set_status", ids, status: statusKey },
    });
    if (data.ok) {
      const updated = data.updated || [];
      if (data.undo) state.undo = data.undo;
      clearSelection({ silent: true });
      if (updated.length > 0) {
        const msg = updated.length === 1
          ? `Marked "${updated[0].title}" as ${updated[0].status_label}`
          : `Marked ${updated.length} items as ${statusDisplayLabel}`;
        showToast(msg);
      } else {
        showToast(`Already ${statusDisplayLabel}`);
      }
      await reloadCatalog();
    } else {
      showToast(data.error || "Could not update status", true);
    }
  }

  function setView(viewName) {
    state.view = viewName;
    document.querySelectorAll(".seg-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.view === viewName);
    });
    render();
  }

  function parseDraggedIds(e) {
    let ids = [];
    try {
      const raw = e.dataTransfer?.getData("application/x-bookmarks-items");
      if (raw) ids = JSON.parse(raw);
    } catch {
      // ignore
    }
    if (!Array.isArray(ids) || ids.length === 0) ids = [...state.draggingIds];
    return Array.isArray(ids) ? ids.filter(Boolean) : [];
  }

  async function bulkMoveItems(ids, targetFolder) {
    if (!state.serverOnline || !Array.isArray(ids) || ids.length === 0 || !targetFolder) return;
    const { data } = await api("/api/bulk", {
      method: "POST",
      body: { action: "move", ids, folder: targetFolder },
    });
    if (data.ok) {
      const moved = data.moved || [];
      if (data.undo) state.undo = data.undo;
      clearSelection({ silent: true });
      if (moved.length > 0) {
        const msg = moved.length === 1
          ? `Moved "${moved[0].title}" to ${moved[0].to}`
          : `Moved ${moved.length} items to ${targetFolder}`;
        showToast(msg);
      } else {
        showToast(`Already in ${targetFolder}`);
      }
      await reloadCatalog();
    } else {
      showToast(data.error || `Could not move item(s) to ${targetFolder}`, true);
    }
  }

  function attachFolderDropHandlers(el, targetFolder) {
    if (!state.serverOnline || !targetFolder) return;
    el.addEventListener("dragover", (e) => {
      if (state.draggingIds.length === 0 && !e.dataTransfer?.types?.includes("application/x-bookmarks-items")) return;
      e.preventDefault();
      e.dataTransfer.dropEffect = "move";
      el.classList.add("drop-target");
    });
    el.addEventListener("dragleave", (e) => {
      if (e.relatedTarget && el.contains(e.relatedTarget)) return;
      el.classList.remove("drop-target");
    });
    el.addEventListener("drop", async (e) => {
      e.preventDefault();
      el.classList.remove("drop-target");
      const ids = parseDraggedIds(e);
      state.draggingIds = [];
      els.statusBar.classList.remove("drag-active");
      if (ids.length > 0) {
        await bulkMoveItems(ids, targetFolder);
      }
    });
  }

  function renderBreadcrumbs() {
    els.breadcrumbs.innerHTML = "";
    els.breadcrumbs.appendChild(
      h("button", {
        type: "button",
        className: `crumb-btn${state.folder === "" ? " current" : ""}`,
        onClick: () => selectFolder(""),
      }, "All Items")
    );
    if (!state.folder) return;
    const parts = state.folder.split("/").filter(Boolean);
    let acc = "";
    parts.forEach((part, idx) => {
      acc = acc ? `${acc}/${part}` : part;
      const target = acc;
      els.breadcrumbs.appendChild(h("span", { className: "crumb-sep" }, "/"));
      const crumbBtn = h("button", {
        type: "button",
        className: `crumb-btn${idx === parts.length - 1 ? " current" : ""}`,
        onClick: () => selectFolder(target),
      }, part);
      if (idx < parts.length - 1) {
        attachFolderDropHandlers(crumbBtn, target);
      }
      els.breadcrumbs.appendChild(crumbBtn);
    });
  }

  function updateContextChip() {
    if (state.modalItemId) {
      const it = state.items.find((x) => x.id === state.modalItemId);
      if (it) {
        els.aiContextChip.textContent = it.title;
        els.aiContextChip.title = `Context: ${it.title} (single item open)`;
        els.aiInput.placeholder = `Ask about "${it.title}"… ("refresh", "watched yesterday", "add amazon link https://…")`;
        return;
      }
    }
    const parts = [];
    if (state.folder) parts.push(state.folder);
    if (state.statusFilter) parts.push(CANONICAL_STATUS_LABELS[state.statusFilter] || state.statusFilter);
    if (state.typeFilter) parts.push(TYPE_META[state.typeFilter]?.plural || state.typeFilter);
    if (state.tag) parts.push(`#${state.tag}`);
    if (state.query.trim()) parts.push(`"${state.query.trim()}"`);

    const visibleItems = getVisibleItems();
    if (parts.length > 0) {
      els.aiContextChip.textContent = `${state.allMatching.length} ${parts[0]}`;
      els.aiContextChip.title = `Context: ${state.allMatching.length} matching item(s) (${parts.join(", ")})`;
      els.aiInput.placeholder = `Ask Bookmarks… ("remove these", "refresh", "mark watched yesterday")`;
    } else {
      els.aiContextChip.textContent = `All ${visibleItems.length} items`;
      els.aiContextChip.title = `Context: entire visible catalog (${visibleItems.length} items)`;
      els.aiInput.placeholder = `Ask Bookmarks… ("watched Hidden Figures 2 days ago", "add Dune 2021", "reorganize")`;
    }
  }

  function renderHeaderAndPills(filtered) {
    const scopeItems = getScopeItems();

    els.headEyebrow.hidden = !state.folder;
    els.headEyebrow.textContent = state.folder ? state.folder.replaceAll("/", " / ") : "";
    els.headTitle.textContent = state.folder ? state.folder.split("/").pop() : "All Items";

    // Undo button visibility
    els.undoBtn.hidden = !(state.serverOnline && state.undo && state.undo.available);
    if (state.undo?.latest?.label) {
      els.undoBtn.title = `Undo: ${state.undo.latest.label}`;
    }

    // Status quick filters (with contextual type-aware verbs & drag-drop target support!)
    const statusPool = getFilteredItems({ ignoreStatus: true });
    const uniformType = inferUniformType(statusPool);
    const statusCounts = {};
    for (const k of STATUS_ORDER) statusCounts[k] = 0;
    for (const it of statusPool) {
      const k = normalizeStatusKey(it.status);
      statusCounts[k] = (statusCounts[k] || 0) + 1;
    }

    els.statusBar.innerHTML = "";
    for (const key of STATUS_ORDER) {
      const label = uniformType ? statusLabel(key, uniformType) : CANONICAL_STATUS_LABELS[key];
      const count = statusCounts[key] || 0;
      const pill = h("button", {
        type: "button",
        className: `status-pill${state.statusFilter === key ? " active" : ""}`,
        dataset: { status: key },
        title: state.serverOnline ? `Filter or drop items here to mark as ${label}` : `Filter by ${label}`,
        onClick: () => {
          state.statusFilter = state.statusFilter === key ? "" : key;
          render();
        },
        onDragover: (e) => {
          if (!state.serverOnline) return;
          if (state.draggingIds.length === 0 && !e.dataTransfer?.types?.includes("application/x-bookmarks-items")) return;
          e.preventDefault();
          e.dataTransfer.dropEffect = "move";
          pill.classList.add("drop-target");
        },
        onDragleave: () => {
          pill.classList.remove("drop-target");
        },
        onDrop: (e) => {
          e.preventDefault();
          pill.classList.remove("drop-target");
          els.statusBar.classList.remove("drag-active");
          let ids = [];
          try {
            const raw = e.dataTransfer?.getData("application/x-bookmarks-items");
            if (raw) ids = JSON.parse(raw);
          } catch {
            // ignore
          }
          if (!Array.isArray(ids) || ids.length === 0) ids = [...state.draggingIds];
          state.draggingIds = [];
          bulkSetStatus(ids, key, label);
        },
      }, [
        h("span", { className: "dot", style: `background: ${STATUS_COLORS[key]}` }),
        h("span", {}, label),
        h("strong", {}, String(count)),
      ]);
      els.statusBar.appendChild(pill);
    }

    if (state.serverOnline) {
      const selCountNow = state.selectedIds.size;
      const trashPill = h("button", {
        type: "button",
        className: `status-pill trash-pill${selCountNow > 0 ? " has-selection" : ""}`,
        title: selCountNow > 0
          ? `Click or drop here to delete ${selCountNow} selected item(s) (undoable)`
          : "Drag items here to delete (undoable)",
        onClick: () => {
          if (state.selectedIds.size === 0) {
            showToast("Drag items here or select items first to delete");
            return;
          }
          const ids = Array.from(state.selectedIds);
          if (ids.length === 1 || window.confirm(`Delete ${ids.length} selected item(s)? (You can undo immediately after.)`)) {
            bulkRemoveItems(ids);
          }
        },
        onDragover: (e) => {
          if (state.draggingIds.length === 0 && !e.dataTransfer?.types?.includes("application/x-bookmarks-items")) return;
          e.preventDefault();
          e.dataTransfer.dropEffect = "move";
          trashPill.classList.add("drop-target");
        },
        onDragleave: () => {
          trashPill.classList.remove("drop-target");
        },
        onDrop: (e) => {
          e.preventDefault();
          trashPill.classList.remove("drop-target");
          els.statusBar.classList.remove("drag-active");
          let ids = [];
          try {
            const raw = e.dataTransfer?.getData("application/x-bookmarks-items");
            if (raw) ids = JSON.parse(raw);
          } catch {
            // ignore
          }
          if (!Array.isArray(ids) || ids.length === 0) ids = [...state.draggingIds];
          state.draggingIds = [];
          bulkRemoveItems(ids);
        },
      }, [
        svgIcon(["M3 6h18", "M8 6V4h8v2", "M6 6l1 14a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2l1-14", "M10 11v6", "M14 11v6"], 14),
        h("span", {}, "Trash"),
        selCountNow > 0 ? h("strong", {}, String(selCountNow)) : null,
      ]);
      els.statusBar.appendChild(trashPill);

      const shutdownPill = h("button", {
        type: "button",
        className: "status-pill shutdown-pill",
        title: "Stop Bookmarks server",
        "aria-label": "Stop Bookmarks",
        onClick: async () => {
          if (shutdownPill.disabled) return;
          shutdownPill.disabled = true;
          try {
            const { data } = await api("/api/shutdown", { method: "POST", body: {} });
            if (!data.ok) {
              showToast(data.error || "Could not stop Bookmarks", true);
              shutdownPill.disabled = false;
              return;
            }
            const overlay = h("div", { className: "server-stopped-overlay" }, [
              h("div", { className: "server-stopped-card" }, [
                h("h2", {}, "Server Stopped Safely"),
                h("p", {}, "Bookmarks server has shut down. You can close this browser tab now."),
              ]),
            ]);
            document.body.appendChild(overlay);
          } catch (err) {
            showToast(`Could not stop Bookmarks: ${err}`, true);
            shutdownPill.disabled = false;
          }
        },
      }, svgIcon(["M18.36 6.64a9 9 0 1 1-12.72 0", "M12 2v10"], 16));
      els.statusBar.appendChild(shutdownPill);
    }

    // Type pills
    els.countsBar.innerHTML = "";
    els.countsBar.appendChild(
      h("button", {
        type: "button",
        className: `count-pill clickable${!state.typeFilter ? " active" : ""}`,
        onClick: () => {
          state.typeFilter = "";
          render();
        },
      }, [h("strong", {}, String(scopeItems.length)), " total"])
    );

    const typeCounts = new Map();
    for (const it of scopeItems) {
      typeCounts.set(it.type, (typeCounts.get(it.type) || 0) + 1);
    }
    for (const [typeKey, count] of Array.from(typeCounts.entries()).sort((a, b) => b[1] - a[1])) {
      const meta = TYPE_META[typeKey] || { label: typeKey, plural: `${typeKey}s`, color: "#94a3b8" };
      const pill = h("button", {
        type: "button",
        className: `count-pill clickable${state.typeFilter === typeKey ? " active" : ""}`,
        onClick: () => {
          state.typeFilter = state.typeFilter === typeKey ? "" : typeKey;
          if (state.tag) {
            const nextPool = state.typeFilter ? getScopeItems().filter((it) => it.type === state.typeFilter) : getScopeItems();
            const hasTag = nextPool.some((it) => (it.tags || []).some((t) => t.toLowerCase() === state.tag.toLowerCase()));
            if (!hasTag) state.tag = "";
          }
          render();
        },
      }, [
        h("span", { className: "dot", style: `background: ${meta.color}` }),
        h("strong", {}, String(count)),
        ` ${count === 1 ? meta.label : meta.plural}`,
      ]);
      pill.addEventListener("dragover", (e) => {
        if (!state.serverOnline) return;
        e.preventDefault();
        if (e.dataTransfer) e.dataTransfer.dropEffect = "move";
        pill.classList.add("drop-target");
      });
      pill.addEventListener("dragleave", (e) => {
        if (e.relatedTarget && pill.contains(e.relatedTarget)) return;
        pill.classList.remove("drop-target");
      });
      pill.addEventListener("drop", async (e) => {
        if (!state.serverOnline) return;
        e.preventDefault();
        pill.classList.remove("drop-target");
        const ids = parseDraggedIds(e);
        state.draggingIds = [];
        els.statusBar.classList.remove("drag-active");
        if (ids.length === 0) return;
        const results = await Promise.all(
          ids.map((id) => api(`/api/items/${encodeURIComponent(id)}`, { method: "PATCH", body: { type: typeKey } }))
        );
        const okCount = results.filter((r) => r.data && r.data.ok).length;
        clearSelection({ silent: true });
        if (okCount > 0) {
          showToast(
            okCount === 1
              ? `Changed category to ${meta.label}`
              : `Changed ${okCount} items to ${meta.plural}`
          );
          await reloadCatalog();
        } else {
          showToast("Could not change category", true);
        }
      });
      els.countsBar.appendChild(pill);
    }

    // Collapsible hashtags (filtered by selected type)
    const tagPool = state.typeFilter ? scopeItems.filter((it) => it.type === state.typeFilter) : scopeItems;
    const tagCounts = new Map();
    for (const it of tagPool) {
      for (const tag of it.tags || []) {
        tagCounts.set(tag, (tagCounts.get(tag) || 0) + 1);
      }
    }
    const sortedTags = Array.from(tagCounts.entries()).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
    const visibleLimit = 7;
    const shownTags = state.tagsExpanded ? sortedTags : sortedTags.slice(0, visibleLimit);

    els.tagsBar.innerHTML = "";
    if (sortedTags.length > 0) {
      els.tagsBar.hidden = false;
      for (const [tag, count] of shownTags) {
        els.tagsBar.appendChild(
          h("button", {
            type: "button",
            className: `tag-chip${state.tag === tag ? " active" : ""}`,
            onClick: () => {
              state.tag = state.tag === tag ? "" : tag;
              render();
            },
          }, `#${tag} ${count}`)
        );
      }
      if (sortedTags.length > visibleLimit) {
        els.tagsBar.appendChild(
          h("button", {
            type: "button",
            className: "tag-toggle",
            onClick: () => {
              state.tagsExpanded = !state.tagsExpanded;
              render();
            },
          }, state.tagsExpanded ? "Show less" : `+${sortedTags.length - visibleLimit} more`)
        );
      }
    } else {
      els.tagsBar.hidden = true;
    }

    // Active filter & selection chips
    els.activeFilters.innerHTML = "";
    const selCount = state.selectedIds.size;
    if (hasActiveFilter() || selCount > 0) {
      els.activeFilters.hidden = false;
      if (selCount > 0) {
        els.activeFilters.appendChild(
          h("span", { className: "selection-pill" }, [
            h("strong", {}, `${selCount} selected`),
            " · drag onto a folder or status",
            h("button", {
              className: "selection-clear-x",
              type: "button",
              title: "Clear selection",
              "aria-label": "Clear selection",
              onClick: () => clearSelection(),
            }, svgIcon(["M18 6L6 18M6 6l12 12"], 13)),
          ])
        );
      }
      if (hasActiveFilter()) {
        els.activeFilters.appendChild(h("span", {}, `${filtered.length} matching ·`));
      }
      if (state.statusFilter) {
        const sLabel = uniformType ? statusLabel(state.statusFilter, uniformType) : CANONICAL_STATUS_LABELS[state.statusFilter];
        els.activeFilters.appendChild(
          h("button", { className: "clear-btn", type: "button", onClick: () => { state.statusFilter = ""; render(); } }, `${sLabel} ×`)
        );
      }
      if (state.typeFilter) {
        const meta = TYPE_META[state.typeFilter] || { label: state.typeFilter };
        els.activeFilters.appendChild(
          h("button", { className: "clear-btn", type: "button", onClick: () => { state.typeFilter = ""; render(); } }, `${meta.label} ×`)
        );
      }
      if (state.tag) {
        els.activeFilters.appendChild(
          h("button", { className: "clear-btn", type: "button", onClick: () => { state.tag = ""; render(); } }, `#${state.tag} ×`)
        );
      }
      if (state.query.trim()) {
        els.activeFilters.appendChild(
          h("button", { className: "clear-btn", type: "button", onClick: () => { state.query = ""; els.searchInput.value = ""; render(); } }, `"${state.query.trim()}" ×`)
        );
      }
      if (hasActiveFilter()) {
        els.activeFilters.appendChild(
          h("button", {
            className: "clear-btn",
            type: "button",
            onClick: () => {
              state.statusFilter = "";
              state.typeFilter = "";
              state.tag = "";
              state.query = "";
              els.searchInput.value = "";
              render();
            },
          }, "Clear")
        );
      }
    } else {
      els.activeFilters.hidden = true;
    }

    const visibleItems = getVisibleItems();
    const folderCount = new Set(visibleItems.map((it) => it.folder)).size;
    els.footerStats.textContent = `${visibleItems.length} bookmark${visibleItems.length === 1 ? "" : "s"} · ${folderCount} folder${folderCount === 1 ? "" : "s"}`;
    const activeModelMeta = getActiveModelMeta();
    els.footerMode.textContent = state.serverOnline
      ? `Local CRUD · ${activeModelMeta ? activeModelMeta.label : "AI ready"}`
      : "Offline read-only fallback (run main.py for edits & AI)";

    els.addBtn.disabled = !state.serverOnline;
    els.aiInput.disabled = !state.serverOnline;
    if (els.aiModelBtn) els.aiModelBtn.disabled = !state.serverOnline;
    els.aiSendBtn.disabled = !state.serverOnline || state.aiBusy;
    syncAiModelBtn();

    const hasPrivate = state.items.some((it) => Boolean(it.nsfw));
    els.blurToggle.hidden = !hasPrivate;
    els.blurToggle.classList.toggle("is-private-hidden", state.hidePrivate);
    els.blurToggle.classList.toggle("is-private-shown", !state.hidePrivate);
    els.blurToggle.title = state.hidePrivate
      ? "Private items hidden — click to show"
      : "Private items visible — click to hide";
    els.blurToggle.setAttribute(
      "aria-label",
      state.hidePrivate ? "Show private items" : "Hide private items"
    );

    if (els.zoomControl) els.zoomControl.hidden = state.view === "list";

    updateContextChip();
  }

  function isSquareLogoCard(item) {
    return item.aspect === "square" || item.domain === "apps.apple.com";
  }

  function isLandscapeCard(item) {
    if (isSquareLogoCard(item)) return false;
    return item.thumbnail_kind === "diagram" || item.aspect === "landscape";
  }

  function mediaAspectClass(item) {
    if (isSquareLogoCard(item)) return "ratio-square";
    if (item.thumbnail_kind === "diagram") return "ratio-landscape";
    if (item.aspect === "landscape") {
      return item.thumbnail_source === "youtube" || item.thumbnail_source === "vimeo"
        ? "ratio-video"
        : "ratio-landscape";
    }
    return "ratio-portrait";
  }

  function gridClassForItems(items) {
    if (items.length > 0 && items.every((it) => mediaAspectClass(it) === "ratio-portrait")) {
      return "grid-all-portrait";
    }
    return "grid-normalized";
  }

  function applyCardZoom(rawZoom, { persist = true } = {}) {
    const num = Number(rawZoom);
    const clamped = Number.isFinite(num) ? Math.min(1.8, Math.max(0.6, Math.round(num * 20) / 20)) : 1.2;
    state.cardZoom = clamped;
    document.documentElement.style.setProperty("--card-zoom", String(clamped));
    if (els.zoomSlider) els.zoomSlider.value = String(clamped);
    if (els.zoomResetBtn) els.zoomResetBtn.textContent = `${Math.round(clamped * 100)}%`;
    if (persist) {
      try {
        localStorage.setItem("bookmarks-card-zoom", String(clamped));
      } catch {
        // ignore
      }
    }
  }

  function createFolderTile(folder) {
    const color = folderColor(folder.fullPath);
    const tile = h("button", {
      type: "button",
      className: "folder-tile",
      onClick: () => selectFolder(folder.fullPath),
      title: state.serverOnline ? `${folder.fullPath} (drop items here to move)` : folder.fullPath,
    }, [
      h("span", { className: "folder-icon-wrap", style: `color: ${color}` }, [
        svgIcon(["M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"], 18, "currentColor"),
      ]),
      h("span", { className: "folder-text" }, [
        h("span", { className: "folder-name" }, folder.label),
        folder.subtitle ? h("span", { className: "folder-sub" }, folder.subtitle) : null,
      ]),
      h("span", { className: "folder-count" }, String(folder.count)),
    ]);
    attachFolderDropHandlers(tile, folder.fullPath);
    return tile;
  }

  function isArticleSnapshot(item) {
    return item.thumbnail_source === "screenshot" || item.type === "story";
  }

  function createSafariChrome(item, { compact = false } = {}) {
    const label = item.domain || "";
    return h("div", { className: `safari-chrome${compact ? " is-compact" : ""}`, "aria-hidden": "true" }, [
      h("span", { className: "safari-dots" }, [
        h("span", { className: "safari-dot is-red" }),
        h("span", { className: "safari-dot is-yellow" }),
        h("span", { className: "safari-dot is-green" }),
      ]),
      label ? h("span", { className: "safari-url" }, label) : null,
    ]);
  }

  function createCard(item, { allowSpan = false } = {}) {
    const typeMeta = TYPE_META[item.type] || { label: item.type, color: "#94a3b8" };
    const canonStatus = normalizeStatusKey(item.status);
    const stLabel = statusLabel(canonStatus, item.type, item.folder);
    const stDate = formatDate(latestStatusDate(item), true);
    const isDiagram = item.thumbnail_kind === "diagram";
    const isBrowserFrame = isArticleSnapshot(item);
    const isSelected = state.selectedIds.has(item.id);
    const wide = isLandscapeCard(item);
    const thumb = safeThumbPath(item.thumbnail, item.updated_at);

    const subText = isDiagram
      ? `${typeMeta.label}`
      : [typeMeta.label, item.year ? String(item.year) : "", item.thumbnail_source === "youtube" ? (item.meta || "YouTube") : ""]
          .filter(Boolean)
          .join(" · ");

    const aspectCls = mediaAspectClass(item);
    return h("button", {
      type: "button",
      className: `card ${aspectCls}${isSelected ? " is-selected" : ""}`,
      draggable: state.serverOnline ? "true" : "false",
      dataset: { itemId: item.id },
      onDragstart: (e) => onItemDragStart(e, item.id),
      onDragend: onItemDragEnd,
      onClick: (e) => {
        if (e.metaKey || e.ctrlKey) {
          e.preventDefault();
          toggleItemSelection(item.id);
          return;
        }
        if (e.shiftKey) {
          e.preventDefault();
          toggleItemSelection(item.id, { range: true });
          return;
        }
        openModal(item.id);
      },
    }, [
      h("div", { className: `card-media ${aspectCls}${isDiagram ? " is-diagram" : ""}${isBrowserFrame ? " has-browser-frame" : ""}` }, [
        isBrowserFrame ? createSafariChrome(item, { compact: true }) : null,
        thumb ? h("img", { src: thumb, alt: item.title, loading: "lazy", decoding: "async", draggable: "false" }) : null,
        state.serverOnline
          ? h("span", {
              className: `select-check${isSelected ? " checked" : ""}`,
              role: "checkbox",
              "aria-checked": isSelected ? "true" : "false",
              "aria-label": `Select ${item.title}`,
              title: isSelected ? "Deselect" : "Select (⌘+Click or drag to status)",
              onClick: (e) => {
                e.stopPropagation();
                toggleItemSelection(item.id, { range: e.shiftKey });
              },
            }, isSelected ? svgIcon(["M5 13l4 4L19 7"], 12) : null)
          : null,
        item.rating !== null && item.rating !== undefined && !isDiagram
          ? h("span", { className: "card-rating" }, `★ ${Number(item.rating).toFixed(1)}`)
          : null,
      ]),
      h("div", { className: "card-caption" }, [
        h("h3", { className: "card-title" }, item.title),
        h("div", { className: "card-sub" }, [
          h("span", { className: "dot", style: `background: ${typeMeta.color}; width: 6px; height: 6px;` }),
          h("span", {}, subText),
        ]),
        h("div", { className: "card-status-row" }, [
          h("span", { className: `status-badge st-${canonStatus}` }, stLabel),
          stDate ? h("span", { className: "card-status-date" }, stDate) : null,
        ]),
      ]),
    ]);
  }

  function createListView(items) {
    const table = h("div", { className: "list-table" });
    for (const item of items) {
      const typeMeta = TYPE_META[item.type] || { color: "#94a3b8" };
      const canonStatus = normalizeStatusKey(item.status);
      const stLabel = statusLabel(canonStatus, item.type, item.folder);
      const stDate = formatDate(latestStatusDate(item), true);
      const thumb = safeThumbPath(item.thumbnail, item.updated_at);
      const isDiagram = item.thumbnail_kind === "diagram";
      const isSelected = state.selectedIds.has(item.id);

      table.appendChild(
        h("button", {
          type: "button",
          className: `list-row${isSelected ? " is-selected" : ""}`,
          draggable: state.serverOnline ? "true" : "false",
          dataset: { itemId: item.id },
          onDragstart: (e) => onItemDragStart(e, item.id),
          onDragend: onItemDragEnd,
          onClick: (e) => {
            if (e.metaKey || e.ctrlKey) {
              e.preventDefault();
              toggleItemSelection(item.id);
              return;
            }
            if (e.shiftKey) {
              e.preventDefault();
              toggleItemSelection(item.id, { range: true });
              return;
            }
            openModal(item.id);
          },
        }, [
          h("div", { className: `list-thumb${isDiagram ? " is-diagram" : ""}` }, [
            thumb ? h("img", { src: thumb, alt: item.title, loading: "lazy", draggable: "false" }) : null,
            state.serverOnline
              ? h("span", {
                  className: `select-check list-select-check${isSelected ? " checked" : ""}`,
                  role: "checkbox",
                  "aria-checked": isSelected ? "true" : "false",
                  "aria-label": `Select ${item.title}`,
                  onClick: (e) => {
                    e.stopPropagation();
                    toggleItemSelection(item.id, { range: e.shiftKey });
                  },
                }, isSelected ? svgIcon(["M5 13l4 4L19 7"], 11) : null)
              : null,
          ]),
          h("div", { className: "list-title-col" }, [
            h("span", { className: "list-title" }, [
              h("span", { className: "dot", style: `background: ${typeMeta.color}; width: 6px; height: 6px;` }),
              item.title,
            ]),
            h("span", { className: "list-sub" }, item.meta || item.domain || item.summary || ""),
          ]),
          h("span", { className: `status-badge st-${canonStatus}` }, stDate ? `${stLabel} · ${stDate}` : stLabel),
          h("span", { className: "list-folder" }, item.folder),
          h("span", { className: "list-year" }, item.year ? String(item.year) : "—"),
          h("span", { className: "list-rating" }, item.rating != null ? `★ ${Number(item.rating).toFixed(1)}` : "—"),
        ])
      );
    }
    return table;
  }

  function buildBookmarksGroups(items) {
    const groups = new Map();
    const order = [];
    for (const it of items) {
      const parts = (it.folder || "").split("/").filter(Boolean);
      const key = state.folder === "" ? (parts[0] || it.folder) : it.folder;
      const label = state.folder === ""
        ? parts[0]
        : (it.folder === state.folder ? state.folder.split("/").pop() : it.folder.slice(state.folder.length + 1).replaceAll("/", " / "));
      if (!groups.has(key)) {
        groups.set(key, { key, label, targetFolder: key, items: [] });
        order.push(key);
      }
      groups.get(key).items.push(it);
    }
    order.sort((a, b) => {
      if (state.folder === "") {
        const ia = FOLDER_ORDER.indexOf(a);
        const ib = FOLDER_ORDER.indexOf(b);
        if (ia !== -1 || ib !== -1) return (ia === -1 ? 99 : ia) - (ib === -1 ? 99 : ib);
      }
      return a.localeCompare(b);
    });
    return order.map((k) => groups.get(k));
  }

  function renderGrid(items) {
    const cls = gridClassForItems(items);
    const grid = h("div", { className: cls });
    for (const it of items) grid.appendChild(createCard(it));
    return grid;
  }

  function renderDriveView(filtered) {
    const container = els.catalogContainer;
    if (hasActiveFilter()) {
      container.appendChild(renderGrid(filtered));
      return;
    }

    const visibleItems = getVisibleItems();
    const childFolders = getDriveFolders(visibleItems, state.folder);
    const directFiles = sortItems(visibleItems.filter((it) => it.folder === state.folder));

    if (childFolders.length > 0) {
      const fSection = h("section", { className: "section-block" });
      fSection.appendChild(
        h("div", { className: "section-header" }, [
          h("span", { className: "section-title" }, "Folders"),
          h("span", { className: "section-meta" }, `${childFolders.length}`),
        ])
      );
      const fGrid = h("div", { className: "folders-grid" });
      for (const folder of childFolders) fGrid.appendChild(createFolderTile(folder));
      fSection.appendChild(fGrid);
      container.appendChild(fSection);
    }

    if (directFiles.length > 0) {
      const section = h("section", { className: "section-block" });
      if (childFolders.length > 0) {
        section.appendChild(
          h("div", { className: "section-header" }, [
            h("span", { className: "section-title" }, "Items"),
            h("span", { className: "section-meta" }, `${directFiles.length}`),
          ])
        );
      }
      section.appendChild(renderGrid(directFiles));
      container.appendChild(section);
      state.currentFiltered = directFiles;
      return;
    }

    const recentItems = (state.folder === "" ? sortByRecent(filtered) : filtered).slice(0, 8);
    if (recentItems.length > 0) {
      const rSection = h("section", { className: "section-block" });
      rSection.appendChild(
        h("div", { className: "section-header" }, [
          h("span", { className: "section-title" }, state.folder === "" ? "Recent items" : "Items inside"),
          h("button", {
            type: "button",
            className: "section-link-btn",
            onClick: () => setView("shelves"),
          }, `View all ${filtered.length} expanded →`),
        ])
      );
      rSection.appendChild(renderGrid(recentItems));
      container.appendChild(rSection);
      state.currentFiltered = recentItems;
    }
  }

  function renderCatalog(filtered) {
    const container = els.catalogContainer;
    container.innerHTML = "";
    state.currentFiltered = filtered;
    state.allMatching = filtered;

    if (getVisibleItems().length === 0) {
      container.appendChild(
        h("div", { className: "empty-state" }, [
          h("h3", {}, "Nothing saved yet"),
          h("p", {}, "Click + Add or type a request in the Ask Bookmarks bar below."),
        ])
      );
      return;
    }

    if (filtered.length === 0) {
      container.appendChild(
        h("div", { className: "empty-state" }, [
          h("h3", {}, "No matches"),
          h("p", {}, "Try clearing the search query or selecting a different folder, status, type, or hashtag."),
        ])
      );
      return;
    }

    if (state.view === "drive") {
      renderDriveView(filtered);
      return;
    }
    if (state.view === "list") {
      container.appendChild(createListView(filtered));
      return;
    }
    if (state.view === "grid") {
      container.appendChild(renderGrid(filtered));
      return;
    }

    const shelves = buildBookmarksGroups(filtered);
    if (shelves.length === 1 && state.folder) {
      container.appendChild(renderGrid(filtered));
      return;
    }
    for (const bookmarks of shelves) {
      const section = h("section", { className: "section-block" });
      section.appendChild(
        h("div", { className: "section-header" }, [
          h("button", {
            type: "button",
            className: "section-title-btn",
            onClick: () => selectFolder(bookmarks.targetFolder),
          }, [
            h("span", { className: "dot", style: `background: ${folderColor(bookmarks.targetFolder)}; width: 8px; height: 8px;` }),
            bookmarks.label,
          ]),
          h("span", { className: "section-meta" }, `${bookmarks.items.length}`),
        ])
      );
      section.appendChild(renderGrid(bookmarks.items));
      container.appendChild(section);
    }
  }

  function render() {
    const validIds = new Set(getVisibleItems().map((it) => it.id));
    for (const id of Array.from(state.selectedIds)) {
      if (!validIds.has(id)) state.selectedIds.delete(id);
    }
    document.body.classList.toggle("has-selection", state.selectedIds.size > 0);
    renderBreadcrumbs();
    const filtered = getFilteredItems();
    state.allMatching = filtered;
    renderHeaderAndPills(filtered);
    renderCatalog(filtered);
  }

  async function reloadCatalog({ keepModalOpen = true } = {}) {
    if (!isHttp) return;
    try {
      const { status, data } = await api("/api/catalog");
      if (status === 200 && Array.isArray(data.items)) {
        state.serverOnline = true;
        state.items = data.items;
        if (data.undo) state.undo = data.undo;
        if (data.ai) state.aiStatus = data.ai;
        if (Array.isArray(data.browsers)) state.browsers = data.browsers;
        render();
        if (state.modalItemId) {
          const item = state.items.find((it) => it.id === state.modalItemId);
          if (item && keepModalOpen) {
            renderModal(item);
          } else {
            closeModal();
          }
        }
        return;
      }
    } catch {
      // Fallback below
    }
    try {
      const res = await fetch("data/entries.json", { cache: "no-store" });
      if (res.ok) {
        const json = await res.json();
        if (Array.isArray(json.items)) {
          state.items = json.items;
          render();
        }
      }
    } catch {
      // ignore
    }
  }

  function openModal(itemId) {
    const item = state.items.find((it) => it.id === itemId);
    if (!item || (state.hidePrivate && item.nsfw)) return;
    state.modalItemId = itemId;
    state.modalMode = "view";
    state.modalZoomed = false;
    state.showAddHistoryForm = false;
    state.draggingHistoryIdx = null;
    state.editingHistoryIdx = null;
    state.showAddLinkForm = false;
    renderModal(item);
    els.detailModal.hidden = false;
    document.body.style.overflow = "hidden";
    updateContextChip();
    els.modalClose.focus();
  }

  function closeModal() {
    state.modalItemId = null;
    state.modalMode = "view";
    state.modalZoomed = false;
    state.showAddHistoryForm = false;
    state.draggingHistoryIdx = null;
    state.editingHistoryIdx = null;
    state.showAddLinkForm = false;
    els.detailModal.hidden = true;
    els.modalCard.classList.remove("zoomed");
    document.body.style.overflow = "";
    updateContextChip();
  }

  function stepModal(delta) {
    const list = state.currentFiltered.length > 0 ? state.currentFiltered : getVisibleItems();
    if (!state.modalItemId || list.length === 0) return;
    const idx = list.findIndex((it) => it.id === state.modalItemId);
    if (idx === -1) return;
    const next = list[(idx + delta + list.length) % list.length];
    state.modalItemId = next.id;
    state.modalMode = "view";
    state.modalZoomed = false;
    state.editingHistoryIdx = null;
    state.showAddLinkForm = false;
    renderModal(next);
    updateContextChip();
  }

  function buildStatusHistorySection(item) {
    const hist = Array.isArray(item.status_history) && item.status_history.length > 0
      ? item.status_history
      : [{ status: normalizeStatusKey(item.status), at: latestStatusDate(item) }];
    const latest = hist[hist.length - 1];
    const canonCurrent = normalizeStatusKey(latest.status);

    const statusSelect = h("select", { className: "mini-select", "aria-label": "Status" },
      statusesForType(item.type, canonCurrent).map((st) =>
        h("option", { value: st, selected: st === canonCurrent }, statusLabel(st, item.type, item.folder))
      )
    );
    const dateInput = h("input", {
      className: "mini-input",
      type: "date",
      value: todayInputDate(),
      "aria-label": "Status date",
    });
    const noteInput = h("input", {
      className: "mini-input grow",
      type: "text",
      placeholder: "Optional note…",
    });
    const applyBtn = h("button", {
      type: "button",
      className: "mini-btn primary",
      onClick: async () => {
        applyBtn.disabled = true;
        const { data } = await api(`/api/items/${encodeURIComponent(item.id)}/status`, {
          method: "POST",
          body: { status: statusSelect.value, date: dateInput.value, note: noteInput.value.trim() },
        });
        applyBtn.disabled = false;
        if (data.ok) {
          state.showAddHistoryForm = false;
          showToast(`Status updated to ${data.item_status_label || statusSelect.value}`);
          await reloadCatalog();
        } else {
          showToast(data.error || "Could not update status", true);
        }
      },
    }, "Update");
    const section = h("div", { className: "modal-section" }, [
      h("div", { className: "modal-section-head" }, [
        h("span", { className: "modal-section-label" }, "Status"),
        state.serverOnline && !state.showAddHistoryForm
          ? h("button", {
              type: "button",
              className: "modal-section-toggle",
              onClick: () => {
                state.showAddHistoryForm = true;
                state.editingHistoryIdx = null;
                renderModal(item);
              },
            }, "+ Add history")
          : null,
      ]),
      state.serverOnline && state.showAddHistoryForm
        ? h("div", { className: "status-update-row" }, [statusSelect, dateInput, noteInput, applyBtn])
        : null,
    ]);

    const list = h("div", { className: "history-list" });
    // Display newest first (highest index at top), preserving true index for API edits/deletes/reorders
    for (let i = hist.length - 1; i >= 0; i--) {
      const entry = hist[i];
      const eStatus = normalizeStatusKey(entry.status);
      if (state.editingHistoryIdx === i && state.serverOnline) {
        const eSel = h("select", { className: "mini-select" },
          statusesForType(item.type, eStatus).map((st) => h("option", { value: st, selected: st === eStatus }, statusLabel(st, item.type, item.folder)))
        );
        const eDate = h("input", { className: "mini-input", type: "date", value: toInputDate(entry.at) });
        const eNote = h("input", { className: "mini-input grow", type: "text", value: entry.note || "", placeholder: "Note…" });
        list.appendChild(
          h("div", { className: "history-item" }, [
            h("div", { className: "status-update-row", style: "width: 100%;" }, [
              eSel,
              eDate,
              eNote,
              h("button", {
                type: "button",
                className: "mini-btn primary",
                onClick: async () => {
                  const { data } = await api(`/api/items/${encodeURIComponent(item.id)}/history/${i}`, {
                    method: "PATCH",
                    body: { status: eSel.value, date: eDate.value, note: eNote.value },
                  });
                  if (data.ok) {
                    state.editingHistoryIdx = null;
                    showToast("History entry updated");
                    await reloadCatalog();
                  } else {
                    showToast(data.error || "Update failed", true);
                  }
                },
              }, "Save"),
              h("button", {
                type: "button",
                className: "mini-btn",
                onClick: () => { state.editingHistoryIdx = null; renderModal(item); },
              }, "Cancel"),
            ]),
          ])
        );
      } else {
        const canDrag = state.serverOnline && hist.length > 1;
        const rowEl = h("div", {
          className: `history-item${canDrag ? " is-draggable" : ""}`,
          draggable: canDrag ? "true" : "false",
        }, [
          h("div", { className: "history-item-main" }, [
            canDrag ? h("span", { className: "history-drag-handle", "aria-hidden": "true", title: "Drag to reorder" }, "⋮⋮") : null,
            h("span", { className: `status-badge st-${eStatus}` }, statusLabel(eStatus, item.type, item.folder)),
            h("span", { className: "history-date" }, formatDate(entry.at) || entry.at),
            entry.note ? h("span", { className: "history-note" }, entry.note) : null,
          ]),
          state.serverOnline
            ? h("div", { className: "history-actions" }, [
                h("button", {
                  type: "button",
                  className: "icon-xs",
                  title: "Edit date / status",
                  "aria-label": "Edit history entry",
                  onClick: () => { state.editingHistoryIdx = i; renderModal(item); },
                }, svgIcon(["M16.5 3.5a2.12 2.12 0 1 1 3 3L7 19l-4 1 1-4Z"], 11)),
                hist.length > 1
                  ? h("button", {
                      type: "button",
                      className: "icon-xs danger",
                      title: "Delete entry",
                      onClick: async () => {
                        const { data } = await api(`/api/items/${encodeURIComponent(item.id)}/history/${i}`, {
                          method: "DELETE",
                        });
                        if (data.ok) {
                          showToast("History entry removed");
                          await reloadCatalog();
                        } else {
                          showToast(data.error || "Delete failed", true);
                        }
                      },
                    }, svgIcon(["M18 6L6 18M6 6l12 12"], 11))
                  : null,
              ])
            : null,
        ]);
        if (canDrag) {
          rowEl.addEventListener("dragstart", (e) => {
            state.draggingHistoryIdx = i;
            e.dataTransfer.effectAllowed = "move";
            try { e.dataTransfer.setData("text/plain", String(i)); } catch {}
            rowEl.classList.add("is-dragging");
          });
          rowEl.addEventListener("dragend", () => {
            state.draggingHistoryIdx = null;
            rowEl.classList.remove("is-dragging");
            list.querySelectorAll(".drop-target").forEach((el) => el.classList.remove("drop-target"));
          });
          rowEl.addEventListener("dragover", (e) => {
            if (state.draggingHistoryIdx === null || state.draggingHistoryIdx === i) return;
            e.preventDefault();
            e.dataTransfer.dropEffect = "move";
            rowEl.classList.add("drop-target");
          });
          rowEl.addEventListener("dragleave", (e) => {
            if (e.relatedTarget && rowEl.contains(e.relatedTarget)) return;
            rowEl.classList.remove("drop-target");
          });
          rowEl.addEventListener("drop", async (e) => {
            e.preventDefault();
            rowEl.classList.remove("drop-target");
            const fromIdx = state.draggingHistoryIdx;
            state.draggingHistoryIdx = null;
            if (fromIdx === null || fromIdx === i) return;
            const order = hist.map((_, idx) => idx);
            const [moved] = order.splice(fromIdx, 1);
            order.splice(i, 0, moved);
            const { data } = await api(`/api/items/${encodeURIComponent(item.id)}/history/reorder`, {
              method: "POST",
              body: { order },
            });
            if (data.ok) {
              showToast("History order updated");
              await reloadCatalog();
            } else {
              showToast(data.error || "Could not reorder history", true);
            }
          });
        }
        list.appendChild(rowEl);
      }
    }
    section.appendChild(list);

    return section;
  }

  function buildLinksSection(item) {
    const links = Array.isArray(item.links) ? item.links : [];
    const pills = h("div", { className: "links-pills" });
    for (const lnk of links) {
      const href = safeHttpUrl(lnk.url);
      if (!href) continue;
      const lbl = lnk.label || deriveLinkLabel(href);
      const kind = lnk.kind && lnk.kind !== "link" ? lnk.kind : "";
      pills.appendChild(
        h("span", { className: "custom-link-pill", title: href }, [
          h("a", itemLinkProps(item, href), [
            kind ? h("span", { className: "custom-link-kind" }, kind) : null,
            lbl,
            svgIcon(["M7 17L17 7", "M8 7h9v9"], 11),
          ]),
          state.serverOnline
            ? h("button", {
                type: "button",
                className: "custom-link-del",
                title: `Remove ${lbl} link`,
                onClick: async () => {
                  const { data } = await api(`/api/items/${encodeURIComponent(item.id)}/links/${encodeURIComponent(href)}`, {
                    method: "DELETE",
                  });
                  if (data.ok) {
                    showToast(`Removed ${lbl} link`);
                    await reloadCatalog();
                  } else {
                    showToast(data.error || "Could not remove link", true);
                  }
                },
              }, "×")
            : null,
        ])
      );
    }

    if (links.length === 0 && !state.showAddLinkForm) {
      pills.appendChild(h("span", { className: "modal-foot-meta" }, "No purchase or watch links yet."));
    }

    const section = h("div", { className: "modal-section" }, [
      h("div", { className: "modal-section-head" }, [
        h("span", { className: "modal-section-label" }, "Links"),
        state.serverOnline
          ? h("button", {
              type: "button",
              className: "modal-section-toggle",
              onClick: () => {
                state.showAddLinkForm = !state.showAddLinkForm;
                renderModal(item);
              },
            }, state.showAddLinkForm ? "Cancel" : "+ Add link")
          : null,
      ]),
      pills,
    ]);

    if (state.showAddLinkForm && state.serverOnline) {
      const previewTag = h("span", { className: "link-preview-tag", hidden: true }, "");
      const urlIn = h("input", {
        className: "mini-input grow",
        type: "url",
        placeholder: "https://amzn.in/d/… or Netflix/store URL",
        onInput: () => {
          const valid = safeHttpUrl(urlIn.value);
          if (valid) {
            previewTag.textContent = `→ ${deriveLinkLabel(valid)}`;
            previewTag.hidden = false;
          } else {
            previewTag.hidden = true;
          }
        },
      });
      const kindSel = h("select", { className: "mini-select" }, [
        h("option", { value: "buy" }, "Buy"),
        h("option", { value: "watch" }, "Watch"),
        h("option", { value: "read" }, "Read"),
        h("option", { value: "listen" }, "Listen"),
        h("option", { value: "link" }, "Link"),
      ]);
      const customLbl = h("input", {
        className: "mini-input",
        type: "text",
        placeholder: "Label (auto)",
        style: "width: 110px;",
      });
      const saveBtn = h("button", {
        type: "button",
        className: "mini-btn primary",
        onClick: async () => {
          const u = safeHttpUrl(urlIn.value);
          if (!u) {
            showToast("Enter a valid http/https URL", true);
            return;
          }
          const { data } = await api(`/api/items/${encodeURIComponent(item.id)}/links`, {
            method: "POST",
            body: { url: u, label: customLbl.value.trim(), kind: kindSel.value },
          });
          if (data.ok) {
            state.showAddLinkForm = false;
            showToast(`Added ${customLbl.value.trim() || deriveLinkLabel(u)} link`);
            await reloadCatalog();
          } else {
            showToast(data.error || "Could not add link", true);
          }
        },
      }, "Save");
      section.appendChild(
        h("div", { className: "status-update-row" }, [urlIn, kindSel, customLbl, previewTag, saveBtn])
      );
    }

    return section;
  }

  function syncModalTopbar(isEdit) {
    if (els.modalPrev) els.modalPrev.hidden = isEdit;
    if (els.modalNext) els.modalNext.hidden = isEdit;
    if (els.modalClose) els.modalClose.hidden = isEdit;
    if (isEdit) {
      els.modalZoomBtn.hidden = true;
      els.modalRefreshBtn.hidden = true;
      els.modalEditBtn.hidden = true;
    } else {
      els.modalRefreshBtn.hidden = !state.serverOnline;
      els.modalEditBtn.hidden = !state.serverOnline;
    }
    if (els.modalEditLeft) {
      els.modalEditLeft.hidden = !isEdit;
      if (!isEdit) els.modalEditLeft.innerHTML = "";
    }
    if (els.modalEditRight) {
      els.modalEditRight.hidden = !isEdit;
      if (!isEdit) els.modalEditRight.innerHTML = "";
    }
  }

  // ---- Markdown renderer & live-formatted editor (Personal Notes) ----

  function escapeHtmlText(text) {
    return String(text || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
  }

  function trimAutolinkTrailing(rawUrl) {
    let url = rawUrl;
    let trail = "";
    while (url.length > 0) {
      const ch = url[url.length - 1];
      if (".,;:!?".includes(ch)) {
        trail = ch + trail;
        url = url.slice(0, -1);
      } else if (ch === ")") {
        const opens = (url.match(/\(/g) || []).length;
        const closes = (url.match(/\)/g) || []).length;
        if (closes > opens) {
          trail = ch + trail;
          url = url.slice(0, -1);
        } else {
          break;
        }
      } else {
        break;
      }
    }
    return { url, trail };
  }

  function findClosingDelim(text, from, delim) {
    let idx = from;
    while (idx < text.length) {
      if (text[idx] === "\\") {
        idx += 2;
        continue;
      }
      if (text[idx] === "`") {
        let ticks = 0;
        while (idx + ticks < text.length && text[idx + ticks] === "`") ticks++;
        const closeTick = text.indexOf("`".repeat(ticks), idx + ticks);
        if (closeTick !== -1) {
          idx = closeTick + ticks;
          continue;
        }
      }
      if (text.startsWith(delim, idx)) {
        const prev = idx > 0 ? text[idx - 1] : "";
        const next = idx + delim.length < text.length ? text[idx + delim.length] : "";
        if (delim[0] === "_" && /[a-zA-Z0-9]/.test(next)) {
          idx += 1;
          continue;
        }
        if (prev && !/\s/.test(prev)) {
          // For single "*" or "_", avoid matching inside "**" / "__"
          if (delim.length === 1 && (prev === delim || next === delim)) {
            idx += 1;
            continue;
          }
          // For "**bold *italic***", close the inner italic first before "**"
          if (delim.length === 2 && next === delim[0] && text.slice(from, idx).includes(delim[0])) {
            idx += 1;
            continue;
          }
          return idx;
        }
      }
      idx += 1;
    }
    return -1;
  }

  function findMarkdownLinkEnd(text, start) {
    // Expects text[start] === "["
    let depth = 0;
    let i = start;
    while (i < text.length) {
      if (text[i] === "\\") {
        i += 2;
        continue;
      }
      if (text[i] === "[") depth++;
      else if (text[i] === "]") {
        depth--;
        if (depth === 0) break;
      }
      i++;
    }
    if (i >= text.length || text[i + 1] !== "(") return null;
    const labelEnd = i;
    let j = i + 2;
    let parens = 1;
    while (j < text.length && parens > 0) {
      if (text[j] === "\\") {
        j += 2;
        continue;
      }
      if (text[j] === "(") parens++;
      else if (text[j] === ")") parens--;
      j++;
    }
    if (parens !== 0) return null;
    return {
      label: text.slice(start + 1, labelEnd),
      url: text.slice(labelEnd + 2, j - 1),
      end: j,
    };
  }

  function tokenizeMarkdownInline(text, callbacks) {
    const src = String(text || "");
    let i = 0;
    let buf = "";
    const flush = () => {
      if (buf) {
        callbacks.text(buf);
        buf = "";
      }
    };

    while (i < src.length) {
      const ch = src[i];

      // Backslash escape
      if (ch === "\\" && i + 1 < src.length && /[\\*_`#\[\]()~>+\-.!]/.test(src[i + 1])) {
        flush();
        callbacks.escape(src[i + 1]);
        i += 2;
        continue;
      }

      // Inline code span (`...` or ``...``)
      if (ch === "`") {
        let ticks = 0;
        while (i + ticks < src.length && src[i + ticks] === "`") ticks++;
        const fence = "`".repeat(ticks);
        const close = src.indexOf(fence, i + ticks);
        if (close !== -1 && close > i + ticks) {
          flush();
          callbacks.code(fence, src.slice(i + ticks, close));
          i = close + ticks;
          continue;
        }
        buf += fence;
        i += ticks;
        continue;
      }

      // Markdown link [label](url)
      if (ch === "[") {
        const parsed = findMarkdownLinkEnd(src, i);
        if (parsed) {
          flush();
          callbacks.link(parsed.label, parsed.url);
          i = parsed.end;
          continue;
        }
      }

      // Autolink https://... or http://...
      if (ch === "h" && (src.startsWith("https://", i) || src.startsWith("http://", i))) {
        const prev = i > 0 ? src[i - 1] : "";
        if (!prev || /[\s(<>"']/.test(prev)) {
          const rest = src.slice(i);
          const m = rest.match(/^https?:\/\/[^\s<>"']+/);
          if (m) {
            const { url, trail } = trimAutolinkTrailing(m[0]);
            if (url.length > 8) {
              flush();
              callbacks.autolink(url);
              if (trail) buf += trail;
              i += m[0].length;
              continue;
            }
          }
        }
      }

      // Strong + Em (***...*** or ___...___)
      if ((src.startsWith("***", i) || src.startsWith("___", i))) {
        const delim = src.slice(i, i + 3);
        const prev = i > 0 ? src[i - 1] : "";
        const next = src[i + 3] || "";
        const okStart = next && !/\s/.test(next) && (delim[0] !== "_" || !/[a-zA-Z0-9]/.test(prev));
        if (okStart) {
          const close = findClosingDelim(src, i + 3, delim);
          if (close > i + 3) {
            flush();
            callbacks.boldItalic(delim, src.slice(i + 3, close));
            i = close + 3;
            continue;
          }
        }
      }

      // Strong (**...** or __...__)
      if (src.startsWith("**", i) || src.startsWith("__", i)) {
        const delim = src.slice(i, i + 2);
        const prev = i > 0 ? src[i - 1] : "";
        const next = src[i + 2] || "";
        const okStart = next && !/\s/.test(next) && (delim[0] !== "_" || !/[a-zA-Z0-9]/.test(prev));
        if (okStart) {
          const close = findClosingDelim(src, i + 2, delim);
          if (close > i + 2) {
            flush();
            callbacks.bold(delim, src.slice(i + 2, close));
            i = close + 2;
            continue;
          }
        }
      }

      // Strikethrough (~~...~~)
      if (src.startsWith("~~", i)) {
        const next = src[i + 2] || "";
        if (next && !/\s/.test(next)) {
          const close = findClosingDelim(src, i + 2, "~~");
          if (close > i + 2) {
            flush();
            callbacks.strike("~~", src.slice(i + 2, close));
            i = close + 2;
            continue;
          }
        }
      }

      // Emphasis (*...* or _..._)
      if (ch === "*" || ch === "_") {
        const prev = i > 0 ? src[i - 1] : "";
        const next = src[i + 1] || "";
        const okStart = next && !/\s/.test(next) && next !== ch && (ch !== "_" || !/[a-zA-Z0-9]/.test(prev));
        if (okStart) {
          const close = findClosingDelim(src, i + 1, ch);
          if (close > i + 1) {
            flush();
            callbacks.italic(ch, src.slice(i + 1, close));
            i = close + 1;
            continue;
          }
        }
      }

      buf += ch;
      i += 1;
    }

    flush();
  }

  function appendMarkdownInline(parent, text, itemCtx = null) {
    tokenizeMarkdownInline(text, {
      text: (t) => parent.appendChild(document.createTextNode(t)),
      escape: (ch) => parent.appendChild(document.createTextNode(ch)),
      code: (_fence, body) => parent.appendChild(h("code", { className: "md-inline-code" }, body)),
      link: (label, rawUrl) => {
        const safe = safeHttpUrl(rawUrl.trim());
        if (!safe) {
          parent.appendChild(document.createTextNode(`[${label}](${rawUrl})`));
          return;
        }
        const a = h("a", itemLinkProps(itemCtx, safe, { className: "md-link", title: safe }));
        appendMarkdownInline(a, label, itemCtx);
        parent.appendChild(a);
      },
      autolink: (rawUrl) => {
        const safe = safeHttpUrl(rawUrl);
        if (!safe) {
          parent.appendChild(document.createTextNode(rawUrl));
          return;
        }
        parent.appendChild(h("a", itemLinkProps(itemCtx, safe, { className: "md-link", title: safe }), rawUrl));
      },
      boldItalic: (_delim, inner) => {
        const em = h("em");
        appendMarkdownInline(em, inner, itemCtx);
        parent.appendChild(h("strong", {}, [em]));
      },
      bold: (_delim, inner) => {
        const strong = h("strong");
        appendMarkdownInline(strong, inner, itemCtx);
        parent.appendChild(strong);
      },
      italic: (_delim, inner) => {
        const em = h("em");
        appendMarkdownInline(em, inner, itemCtx);
        parent.appendChild(em);
      },
      strike: (_delim, inner) => {
        const del = h("del");
        appendMarkdownInline(del, inner, itemCtx);
        parent.appendChild(del);
      },
    });
  }

  function matchListItem(line) {
    const u = line.match(/^(\s*)([-*+])\s+(.*)$/);
    if (u) {
      const indent = u[1].replace(/\t/g, "  ").length;
      const task = u[3].match(/^\[([ xX\-cC])\]\s+(.*)$/);
      if (task) {
        const marker = task[1].toLowerCase();
        const taskState =
          marker === "x" ? "checked"
            : marker === "-" ? "partial"
              : marker === "c" ? "cancelled"
                : "unchecked";
        return {
          kind: "ul",
          indent,
          isTask: true,
          checked: taskState === "checked",
          taskState,
          content: task[2],
        };
      }
      return { kind: "ul", indent, isTask: false, checked: false, taskState: "", content: u[3] };
    }
    const o = line.match(/^(\s*)(\d+)\.\s+(.*)$/);
    if (o) {
      return {
        kind: "ol",
        indent: o[1].replace(/\t/g, "  ").length,
        isTask: false,
        checked: false,
        content: o[3],
      };
    }
    return null;
  }

  function isMarkdownHr(line) {
    return /^\s{0,3}([-*_])(?:\s*\1){2,}\s*$/.test(line);
  }

  function renderMarkdownBlocks(container, raw, itemCtx = null) {
    const lines = String(raw || "").replace(/\r\n?/g, "\n").split("\n");
    let i = 0;

    while (i < lines.length) {
      const line = lines[i];

      if (!line.trim()) {
        i++;
        continue;
      }

      // Fenced code block
      const fenceMatch = line.match(/^\s*```([\w+-]*)\s*$/);
      if (fenceMatch) {
        const lang = fenceMatch[1] || "";
        const codeLines = [];
        i++;
        while (i < lines.length && !/^\s*```\s*$/.test(lines[i])) {
          codeLines.push(lines[i]);
          i++;
        }
        if (i < lines.length) i++;
        const pre = h("pre", { className: "md-codeblock" }, [
          lang ? h("span", { className: "md-code-lang" }, lang) : null,
          h("code", {}, codeLines.join("\n")),
        ]);
        container.appendChild(pre);
        continue;
      }

      // Horizontal rule
      if (isMarkdownHr(line)) {
        container.appendChild(h("hr", { className: "md-hr" }));
        i++;
        continue;
      }

      // ATX heading
      const headingMatch = line.match(/^(#{1,6})\s+(.+?)(?:\s+#+)?$/);
      if (headingMatch) {
        const level = headingMatch[1].length;
        const el = h(`h${level}`, { className: `md-h md-h${level}` });
        appendMarkdownInline(el, headingMatch[2], itemCtx);
        container.appendChild(el);
        i++;
        continue;
      }

      // Blockquote
      if (/^\s{0,3}>(?:\s?|$)/.test(line)) {
        const quoteLines = [];
        while (i < lines.length && /^\s{0,3}>(?:\s?|$)/.test(lines[i])) {
          quoteLines.push(lines[i].replace(/^\s{0,3}>\s?/, ""));
          i++;
        }
        const bq = h("blockquote", { className: "md-blockquote" });
        renderMarkdownBlocks(bq, quoteLines.join("\n"), itemCtx);
        container.appendChild(bq);
        continue;
      }

      // Lists (ordered, unordered, task checklists with nesting)
      const firstList = matchListItem(line);
      if (firstList) {
        const stack = [];
        const root = h(firstList.kind, { className: firstList.kind === "ol" ? "md-ol" : "md-ul" });
        stack.push({ indent: firstList.indent, el: root, kind: firstList.kind });
        container.appendChild(root);

        while (i < lines.length) {
          const item = matchListItem(lines[i]);
          if (!item) break;

          while (stack.length > 1 && item.indent < stack[stack.length - 1].indent) {
            stack.pop();
          }

          let current = stack[stack.length - 1];
          if (item.indent > current.indent) {
            const parentLi = current.el.lastElementChild;
            if (parentLi) {
              const nested = h(item.kind, { className: item.kind === "ol" ? "md-ol" : "md-ul" });
              parentLi.appendChild(nested);
              current = { indent: item.indent, el: nested, kind: item.kind };
              stack.push(current);
            }
          } else if (item.kind !== current.kind && stack.length === 1) {
            break;
          }

          const stateClass =
            item.taskState === "checked" ? " is-checked"
              : item.taskState === "partial" ? " is-partial"
                : item.taskState === "cancelled" ? " is-cancelled"
                  : "";
          const li = h("li", {
            className: item.isTask ? `md-task-item${stateClass}` : "md-li",
          });
          if (item.isTask) {
            if (item.taskState === "partial") {
              li.appendChild(h("span", {
                className: "md-checkbox md-checkbox-partial",
                role: "img",
                "aria-label": "Partially completed task",
              }, [svgIcon(["M5 12h14"], 9)]));
            } else if (item.taskState === "cancelled") {
              li.appendChild(h("span", {
                className: "md-checkbox md-checkbox-cancelled",
                role: "img",
                "aria-label": "Cancelled task",
              }, [svgIcon(["M6 6l12 12", "M18 6L6 18"], 9)]));
            } else {
              li.appendChild(h("input", {
                type: "checkbox",
                className: "md-checkbox",
                checked: item.checked,
                disabled: true,
                "aria-label": item.checked ? "Completed task" : "Incomplete task",
              }));
            }
            const span = h("span", { className: "md-task-text" });
            appendMarkdownInline(span, item.content, itemCtx);
            li.appendChild(span);
          } else {
            appendMarkdownInline(li, item.content, itemCtx);
          }
          current.el.appendChild(li);
          i++;
        }
        continue;
      }

      // Paragraph (preserve single newlines as <br>)
      const paraLines = [];
      while (i < lines.length) {
        const cur = lines[i];
        if (
          !cur.trim() ||
          /^\s*```/.test(cur) ||
          isMarkdownHr(cur) ||
          /^#{1,6}\s+/.test(cur) ||
          /^\s{0,3}>(?:\s?|$)/.test(cur) ||
          matchListItem(cur)
        ) {
          break;
        }
        paraLines.push(cur);
        i++;
      }
      const p = h("p", { className: "md-p" });
      paraLines.forEach((pl, idx) => {
        if (idx > 0) p.appendChild(document.createElement("br"));
        appendMarkdownInline(p, pl, itemCtx);
      });
      container.appendChild(p);
    }
  }

  function renderMarkdown(raw, itemCtx = null) {
    const frag = document.createDocumentFragment();
    renderMarkdownBlocks(frag, raw, itemCtx);
    return frag;
  }

  function highlightMarkdownInlineHtml(text) {
    let out = "";
    tokenizeMarkdownInline(text, {
      text: (t) => { out += escapeHtmlText(t); },
      escape: (ch) => {
        out += `<span class="md-tok-mark">\\</span><span class="md-tok-esc">${escapeHtmlText(ch)}</span>`;
      },
      code: (fence, body) => {
        const f = escapeHtmlText(fence);
        out += `<span class="md-tok-code"><span class="md-tok-mark">${f}</span>${escapeHtmlText(body)}<span class="md-tok-mark">${f}</span></span>`;
      },
      link: (label, url) => {
        out += `<span class="md-tok-mark">[</span><span class="md-tok-link">${highlightMarkdownInlineHtml(label)}</span><span class="md-tok-mark">](</span><span class="md-tok-url">${escapeHtmlText(url)}</span><span class="md-tok-mark">)</span>`;
      },
      autolink: (url) => {
        out += `<span class="md-tok-url">${escapeHtmlText(url)}</span>`;
      },
      boldItalic: (delim, inner) => {
        const d = escapeHtmlText(delim);
        out += `<span class="md-tok-mark">${d}</span><span class="md-tok-bold md-tok-italic">${highlightMarkdownInlineHtml(inner)}</span><span class="md-tok-mark">${d}</span>`;
      },
      bold: (delim, inner) => {
        const d = escapeHtmlText(delim);
        out += `<span class="md-tok-mark">${d}</span><span class="md-tok-bold">${highlightMarkdownInlineHtml(inner)}</span><span class="md-tok-mark">${d}</span>`;
      },
      italic: (delim, inner) => {
        const d = escapeHtmlText(delim);
        out += `<span class="md-tok-mark">${d}</span><span class="md-tok-italic">${highlightMarkdownInlineHtml(inner)}</span><span class="md-tok-mark">${d}</span>`;
      },
      strike: (delim, inner) => {
        const d = escapeHtmlText(delim);
        out += `<span class="md-tok-mark">${d}</span><span class="md-tok-strike">${highlightMarkdownInlineHtml(inner)}</span><span class="md-tok-mark">${d}</span>`;
      },
    });
    return out;
  }

  function computeEditorLineBlocks(lines) {
    const blocks = [];
    let inFence = false;
    for (let i = 0; i < lines.length; i++) {
      const line = lines[i];
      if (/^\s*```[\w+-]*\s*$/.test(line)) {
        inFence = !inFence;
        blocks.push({
          className: "md-line md-line-code md-line-fence",
          html: `<span class="md-tok-mark">${escapeHtmlText(line)}</span>`,
        });
        continue;
      }
      if (inFence) {
        blocks.push({
          className: "md-line md-line-code",
          html: line ? escapeHtmlText(line) : "<br>",
        });
        continue;
      }
      if (line === "") {
        blocks.push({ className: "md-line", html: "<br>" });
        continue;
      }
      if (isMarkdownHr(line)) {
        blocks.push({
          className: "md-line md-line-hr",
          html: `<span class="md-tok-mark md-tok-hr">${escapeHtmlText(line)}</span>`,
        });
        continue;
      }
      const hm = line.match(/^(#{1,6})(\s+)(.*)$/);
      if (hm) {
        const level = hm[1].length;
        blocks.push({
          className: `md-line md-line-h md-line-h${level}`,
          html: `<span class="md-tok-mark md-tok-hmark">${escapeHtmlText(hm[1] + hm[2])}</span>${highlightMarkdownInlineHtml(hm[3])}`,
        });
        continue;
      }
      const qm = line.match(/^(\s{0,3}>\s?)(.*)$/);
      if (qm) {
        blocks.push({
          className: "md-line md-line-quote",
          html: `<span class="md-tok-mark md-tok-qmark">${escapeHtmlText(qm[1])}</span>${highlightMarkdownInlineHtml(qm[2])}`,
        });
        continue;
      }
      const tm = line.match(/^(\s*)([-*+])(\s+)(\[[ xX\-cC]\])(\s*)(.*)$/);
      if (tm) {
        const marker = tm[4][1].toLowerCase();
        const stateCls =
          marker === "x" ? " is-checked"
            : marker === "-" ? " is-partial"
              : marker === "c" ? " is-cancelled"
                : "";
        blocks.push({
          className: `md-line md-line-list md-line-task${stateCls}`,
          html: `${escapeHtmlText(tm[1])}<span class="md-tok-mark md-tok-bullet">${escapeHtmlText(tm[2])}</span>${escapeHtmlText(tm[3])}<span class="md-tok-check${stateCls}">${escapeHtmlText(tm[4])}</span>${escapeHtmlText(tm[5])}<span class="md-task-live">${highlightMarkdownInlineHtml(tm[6])}</span>`,
        });
        continue;
      }
      const um = line.match(/^(\s*)([-*+])(\s+)(.*)$/);
      if (um) {
        blocks.push({
          className: "md-line md-line-list",
          html: `${escapeHtmlText(um[1])}<span class="md-tok-mark md-tok-bullet">${escapeHtmlText(um[2])}</span>${escapeHtmlText(um[3])}${highlightMarkdownInlineHtml(um[4])}`,
        });
        continue;
      }
      const om = line.match(/^(\s*)(\d+\.)(\s+)(.*)$/);
      if (om) {
        blocks.push({
          className: "md-line md-line-list",
          html: `${escapeHtmlText(om[1])}<span class="md-tok-mark md-tok-bullet">${escapeHtmlText(om[2])}</span>${escapeHtmlText(om[3])}${highlightMarkdownInlineHtml(om[4])}`,
        });
        continue;
      }
      blocks.push({
        className: "md-line",
        html: highlightMarkdownInlineHtml(line),
      });
    }
    return blocks;
  }

  function createMarkdownEditor({ value = "", placeholder = "Write notes in Markdown… (**bold**, _italic_, ## heading, - list, `code`)", label = "Personal Notes" } = {}) {
    const initial = String(value || "").replace(/\r\n?/g, "\n");
    let composing = false;
    let isPreview = false;
    let currentValue = initial;

    // Undo / redo history of { value, start, end }
    const history = [{ value: initial, start: initial.length, end: initial.length }];
    let historyIdx = 0;
    let historyTimer = null;

    const surface = h("div", {
      className: "md-editor-surface",
      contenteditable: "true",
      role: "textbox",
      "aria-multiline": "true",
      "aria-label": label,
      "data-placeholder": placeholder,
      spellcheck: "true",
    });

    const preview = h("div", {
      className: "md-editor-preview modal-notes-body",
      hidden: true,
    });

    const readDomState = () => {
      const sel = window.getSelection();
      const hasSel = sel && sel.rangeCount > 0 && surface.contains(sel.anchorNode) && surface.contains(sel.focusNode);
      const anchorNode = hasSel ? sel.anchorNode : null;
      const anchorOffset = hasSel ? sel.anchorOffset : 0;
      const focusNode = hasSel ? sel.focusNode : null;
      const focusOffset = hasSel ? sel.focusOffset : 0;

      let text = "";
      let aPos = null;
      let fPos = null;

      const checkBoundary = (node, offset) => {
        if (hasSel && node === anchorNode && offset === anchorOffset) aPos = text.length;
        if (hasSel && node === focusNode && offset === focusOffset) fPos = text.length;
      };

      const walkChildren = (el, isTop) => {
        const kids = el.childNodes;
        for (let i = 0; i < kids.length; i++) {
          checkBoundary(el, i);
          const child = kids[i];
          if (child.nodeType === 3) {
            const len = child.nodeValue.length;
            if (hasSel && child === anchorNode) aPos = text.length + Math.min(anchorOffset, len);
            if (hasSel && child === focusNode) fPos = text.length + Math.min(focusOffset, len);
            text += child.nodeValue;
          } else if (child.nodeType === 1) {
            const tag = child.tagName;
            if (tag === "BR") {
              // Ignore trailing placeholder <br> inside an otherwise empty line block
              const isEmptyLineBr = !isTop && el.childNodes.length === 1;
              if (!isEmptyLineBr) text += "\n";
            } else if (isTop && (tag === "DIV" || tag === "P" || tag === "H1" || tag === "H2" || tag === "H3" || tag === "H4" || tag === "H5" || tag === "H6" || tag === "LI" || tag === "BLOCKQUOTE" || tag === "PRE")) {
              if (i > 0) text += "\n";
              walkChildren(child, false);
            } else if (!isTop && (tag === "DIV" || tag === "P")) {
              text += "\n";
              walkChildren(child, false);
            } else {
              walkChildren(child, false);
            }
          }
        }
        checkBoundary(el, kids.length);
      };

      walkChildren(surface, true);

      // Normalize NBSP that browsers sometimes insert inside contenteditable
      text = text.replace(/\u00a0/g, " ");
      const start = aPos !== null && fPos !== null ? Math.min(aPos, fPos) : text.length;
      const end = aPos !== null && fPos !== null ? Math.max(aPos, fPos) : start;
      return { value: text, start, end, hasSel };
    };

    const resolveOffset = (targetOffset) => {
      const children = surface.children;
      if (children.length === 0) return { node: surface, offset: 0 };
      let remaining = Math.max(0, targetOffset);
      for (let i = 0; i < children.length; i++) {
        const lineEl = children[i];
        const lineLen = lineEl.textContent.length;
        if (remaining <= lineLen || i === children.length - 1) {
          if (lineLen === 0) return { node: lineEl, offset: 0 };
          const walker = document.createTreeWalker(lineEl, NodeFilter.SHOW_TEXT);
          let cur;
          while ((cur = walker.nextNode())) {
            if (remaining <= cur.nodeValue.length) {
              return { node: cur, offset: remaining };
            }
            remaining -= cur.nodeValue.length;
          }
          return { node: lineEl, offset: lineEl.childNodes.length };
        }
        remaining -= lineLen + 1; // +1 for newline between line blocks
      }
      const last = children[children.length - 1];
      return { node: last, offset: last.childNodes.length };
    };

    const setSelectionOffsets = (start, end = start) => {
      const sel = window.getSelection();
      if (!sel) return;
      const a = resolveOffset(start);
      const b = resolveOffset(end);
      const range = document.createRange();
      range.setStart(a.node, a.offset);
      range.setEnd(b.node, b.offset);
      sel.removeAllRanges();
      sel.addRange(range);
    };

    const syncSurface = (valueText, restoreRange = null) => {
      const normalized = String(valueText || "").replace(/\r\n?/g, "\n");
      const lines = normalized.split("\n");
      const blocks = computeEditorLineBlocks(lines);
      currentValue = normalized;

      const needsFullRebuild =
        surface.children.length !== blocks.length ||
        Array.from(surface.childNodes).some((n) => n.nodeType !== 1 || n.tagName !== "DIV");

      let changed = false;
      if (needsFullRebuild) {
        surface.innerHTML = "";
        for (const blk of blocks) {
          const div = document.createElement("div");
          div.className = blk.className;
          div.innerHTML = blk.html;
          surface.appendChild(div);
        }
        changed = true;
      } else {
        for (let i = 0; i < blocks.length; i++) {
          const div = surface.children[i];
          const blk = blocks[i];
          if (div.className !== blk.className) {
            div.className = blk.className;
            changed = true;
          }
          if (div.innerHTML !== blk.html) {
            div.innerHTML = blk.html;
            changed = true;
          }
        }
      }

      surface.dataset.empty = normalized === "" ? "true" : "false";
      if (restoreRange && changed) {
        setSelectionOffsets(restoreRange.start, restoreRange.end);
      }
      if (isPreview) {
        preview.innerHTML = "";
        if (normalized.trim()) preview.appendChild(renderMarkdown(normalized));
        else preview.appendChild(h("span", { className: "md-preview-empty" }, "Nothing to preview yet."));
      }
    };

    const pushHistory = (snapshot, immediate = false) => {
      const commit = () => {
        const last = history[historyIdx];
        if (last && last.value === snapshot.value) return;
        history.splice(historyIdx + 1);
        history.push(snapshot);
        if (history.length > 100) history.shift();
        historyIdx = history.length - 1;
      };
      clearTimeout(historyTimer);
      if (immediate) commit();
      else historyTimer = setTimeout(commit, 260);
    };

    const applyEdit = (nextValue, nextStart, nextEnd = nextStart, { immediateHistory = true } = {}) => {
      syncSurface(nextValue, { start: nextStart, end: nextEnd });
      setSelectionOffsets(nextStart, nextEnd);
      surface.focus();
      pushHistory({ value: nextValue, start: nextStart, end: nextEnd }, immediateHistory);
    };

    const wrapSelection = (before, after = before, placeholderText = "") => {
      const st = isPreview ? { value: currentValue, start: currentValue.length, end: currentValue.length } : readDomState();
      if (isPreview) setMode(false);
      const { value: val, start, end } = st;
      const selected = val.slice(start, end);
      // Toggle off if already wrapped right around selection
      if (val.slice(Math.max(0, start - before.length), start) === before && val.slice(end, end + after.length) === after) {
        const next = val.slice(0, start - before.length) + selected + val.slice(end + after.length);
        applyEdit(next, start - before.length, end - before.length);
        return;
      }
      const inner = selected || placeholderText;
      const next = val.slice(0, start) + before + inner + after + val.slice(end);
      applyEdit(next, start + before.length, start + before.length + inner.length);
    };

    const toggleLinePrefix = (prefix, { cycleHeading = false } = {}) => {
      if (isPreview) setMode(false);
      const { value: val, start, end } = readDomState();
      const lineStart = val.lastIndexOf("\n", start - 1) + 1;
      const nextNl = val.indexOf("\n", end);
      const lineEnd = nextNl === -1 ? val.length : nextNl;
      const block = val.slice(lineStart, lineEnd);
      const lines = block.split("\n");
      let deltaFirst = 0;
      let deltaTotal = 0;
      const updated = lines.map((line, idx) => {
        let nextLine;
        if (cycleHeading) {
          const hm = line.match(/^(#{1,3})\s+/);
          if (!hm) nextLine = `## ${line}`;
          else if (hm[1] === "##") nextLine = `### ${line.slice(hm[0].length)}`;
          else if (hm[1] === "###") nextLine = `# ${line.slice(hm[0].length)}`;
          else nextLine = line.slice(hm[0].length);
        } else if (line.startsWith(prefix)) {
          nextLine = line.slice(prefix.length);
        } else {
          nextLine = prefix + line;
        }
        const diff = nextLine.length - line.length;
        if (idx === 0) deltaFirst = diff;
        deltaTotal += diff;
        return nextLine;
      });
      const nextVal = val.slice(0, lineStart) + updated.join("\n") + val.slice(lineEnd);
      const nextStart = Math.max(lineStart, start + deltaFirst);
      const nextEnd = Math.max(nextStart, end + deltaTotal);
      applyEdit(nextVal, nextStart, nextEnd);
    };

    const handleUndoRedo = (redo) => {
      clearTimeout(historyTimer);
      const targetIdx = redo ? historyIdx + 1 : historyIdx - 1;
      if (targetIdx < 0 || targetIdx >= history.length) return;
      historyIdx = targetIdx;
      const snap = history[historyIdx];
      syncSurface(snap.value, { start: snap.start, end: snap.end });
      setSelectionOffsets(snap.start, snap.end);
    };

    surface.addEventListener("compositionstart", () => { composing = true; });
    surface.addEventListener("compositionend", () => {
      composing = false;
      const st = readDomState();
      syncSurface(st.value, st.hasSel ? { start: st.start, end: st.end } : null);
      pushHistory({ value: st.value, start: st.start, end: st.end });
    });

    surface.addEventListener("input", (e) => {
      if (composing || e.isComposing) return;
      const st = readDomState();
      syncSurface(st.value, st.hasSel ? { start: st.start, end: st.end } : null);
      pushHistory({ value: st.value, start: st.start, end: st.end });
    });

    surface.addEventListener("paste", (e) => {
      e.preventDefault();
      const pasted = (e.clipboardData?.getData("text/plain") || "").replace(/\r\n?/g, "\n");
      const st = readDomState();
      const next = st.value.slice(0, st.start) + pasted + st.value.slice(st.end);
      const caret = st.start + pasted.length;
      applyEdit(next, caret, caret);
    });

    surface.addEventListener("keydown", (e) => {
      const mod = e.metaKey || e.ctrlKey;
      const key = e.key.toLowerCase();

      if (mod && key === "z") {
        e.preventDefault();
        handleUndoRedo(e.shiftKey);
        return;
      }
      if (e.ctrlKey && !e.metaKey && key === "y") {
        e.preventDefault();
        handleUndoRedo(true);
        return;
      }
      if (mod && key === "b") {
        e.preventDefault();
        wrapSelection("**", "**", "bold");
        return;
      }
      if (mod && key === "i") {
        e.preventDefault();
        wrapSelection("_", "_", "italic");
        return;
      }
      if (mod && key === "e") {
        e.preventDefault();
        wrapSelection("`", "`", "code");
        return;
      }

      if (e.key === "Tab") {
        e.preventDefault();
        const st = readDomState();
        const lineStart = st.value.lastIndexOf("\n", st.start - 1) + 1;
        const nextNl = st.value.indexOf("\n", st.end);
        const lineEnd = nextNl === -1 ? st.value.length : nextNl;
        const block = st.value.slice(lineStart, lineEnd);
        const lines = block.split("\n");
        let deltaFirst = 0;
        let deltaTotal = 0;
        const nextLines = lines.map((l, idx) => {
          const nl = e.shiftKey ? l.replace(/^ {1,2}/, "") : `  ${l}`;
          const diff = nl.length - l.length;
          if (idx === 0) deltaFirst = diff;
          deltaTotal += diff;
          return nl;
        });
        const nextVal = st.value.slice(0, lineStart) + nextLines.join("\n") + st.value.slice(lineEnd);
        applyEdit(nextVal, Math.max(lineStart, st.start + deltaFirst), Math.max(lineStart, st.end + deltaTotal));
        return;
      }

      if (e.key === "Enter" && !e.isComposing && !composing && !mod && !e.shiftKey) {
        const st = readDomState();
        const lineStart = st.value.lastIndexOf("\n", st.start - 1) + 1;
        const curLineBefore = st.value.slice(lineStart, st.start);
        const lineEndRaw = st.value.indexOf("\n", st.end);
        const lineEnd = lineEndRaw === -1 ? st.value.length : lineEndRaw;
        const curLineFull = st.value.slice(lineStart, lineEnd);

        // Auto-continue task / bullet / ordered / quote lines
        const contMatch =
          curLineBefore.match(/^(\s*)([-*+]\s+\[[ xX\-cC]\]\s+)(.*)$/) ||
          curLineBefore.match(/^(\s*)([-*+]\s+)(.*)$/) ||
          curLineBefore.match(/^(\s*)(\d+\.\s+)(.*)$/) ||
          curLineBefore.match(/^(\s{0,3})(>\s+)(.*)$/);

        e.preventDefault();
        if (contMatch && st.start === st.end) {
          const indent = contMatch[1];
          const marker = contMatch[2];
          const restBefore = contMatch[3];
          // Empty marker line → exit list/quote cleanly
          if (!restBefore.trim() && curLineFull.trim() === marker.trim()) {
            const nextVal = st.value.slice(0, lineStart) + st.value.slice(lineEnd);
            applyEdit(nextVal, lineStart, lineStart);
            return;
          }
          let nextMarker = marker;
          if (/\[[ xX\-cC]\]/.test(marker)) nextMarker = marker.replace(/\[[ xX\-cC]\]/, "[ ]");
          else if (/^\d+\./.test(marker)) nextMarker = `${parseInt(marker, 10) + 1}. `;
          const ins = `\n${indent}${nextMarker}`;
          const nextVal = st.value.slice(0, st.start) + ins + st.value.slice(st.end);
          applyEdit(nextVal, st.start + ins.length, st.start + ins.length);
          return;
        }

        const nextVal = st.value.slice(0, st.start) + "\n" + st.value.slice(st.end);
        applyEdit(nextVal, st.start + 1, st.start + 1);
      }
    });

    const writeTab = h("button", {
      type: "button",
      className: "md-mode-btn active",
      onClick: () => setMode(false),
    }, "Write");
    const previewTab = h("button", {
      type: "button",
      className: "md-mode-btn",
      onClick: () => setMode(true),
    }, "Preview");

    const mkTool = (text, title, onClick, cls = "") =>
      h("button", {
        type: "button",
        className: `md-tool-btn${cls ? ` ${cls}` : ""}`,
        title,
        onMousedown: (e) => e.preventDefault(),
        onClick,
      }, text);

    const toolGroup = h("div", { className: "md-tool-group" }, [
      mkTool("H", "Cycle heading (# / ## / ###)", () => toggleLinePrefix("", { cycleHeading: true }), "is-heading"),
      mkTool("B", "Bold (⌘B)", () => wrapSelection("**", "**", "bold"), "is-bold"),
      mkTool("I", "Italic (⌘I)", () => wrapSelection("_", "_", "italic"), "is-italic"),
      mkTool("</>", "Inline code (⌘E)", () => wrapSelection("`", "`", "code"), "is-mono"),
      mkTool("•", "Bullet list", () => toggleLinePrefix("- "), "is-symbol"),
      mkTool("☐", "Checklist", () => toggleLinePrefix("- [ ] "), "is-symbol"),
      mkTool("❝", "Quote", () => toggleLinePrefix("> "), "is-symbol"),
    ]);

    const setMode = (previewOn) => {
      isPreview = Boolean(previewOn);
      writeTab.classList.toggle("active", !isPreview);
      previewTab.classList.toggle("active", isPreview);
      surface.hidden = isPreview;
      preview.hidden = !isPreview;
      toolGroup.hidden = isPreview;
      if (isPreview) {
        preview.innerHTML = "";
        if (currentValue.trim()) preview.appendChild(renderMarkdown(currentValue));
        else preview.appendChild(h("span", { className: "md-preview-empty" }, "Nothing to preview yet."));
      } else {
        surface.focus();
      }
    };

    const toolbar = h("div", { className: "md-editor-toolbar" }, [
      toolGroup,
      h("div", { className: "md-mode-switch", role: "group", "aria-label": "Editor mode" }, [
        writeTab,
        previewTab,
      ]),
    ]);

    const el = h("div", { className: "md-editor" }, [toolbar, surface, preview]);

    // Initialize formatted DOM
    syncSurface(initial);

    return {
      el,
      getValue: () => currentValue,
      setValue: (v) => {
        const clean = String(v || "").replace(/\r\n?/g, "\n");
        syncSurface(clean);
        history.splice(0, history.length, { value: clean, start: clean.length, end: clean.length });
        historyIdx = 0;
      },
      focus: () => {
        if (isPreview) setMode(false);
        surface.focus();
      },
    };
  }

  function renderModalEditForm(item) {
    els.modalBody.className = "modal-body layout-wide";
    els.modalBody.innerHTML = "";
    syncModalTopbar(true);

    const titleIn = h("input", { type: "text", value: item.title || "", required: true });
    const typeSel = h("select", {},
      Object.entries(TYPE_META).map(([k, v]) => h("option", { value: k, selected: k === item.type }, v.label))
    );
    const folderIn = h("input", { type: "text", value: item.folder || "" });
    const urlIn = h("input", { type: "url", value: item.url || "", placeholder: "Primary source URL (optional)" });
    const yearIn = h("input", { type: "number", value: item.year || "", min: 1880, max: 2100 });
    const ratingIn = h("input", { type: "number", step: "0.1", min: 0, max: 10, value: item.rating ?? "" });
    const addedIn = h("input", { type: "date", value: toInputDate(item.added_at) });
    const metaIn = h("input", { type: "text", value: item.meta || "" });
    const tagsIn = h("input", { type: "text", value: (item.tags || []).join(", "), placeholder: "comma-separated tags" });
    const urlLabelIn = h("input", {
      type: "text",
      value: item.url_label || "",
      placeholder: deriveLinkLabel(urlIn.value) || "Auto label",
    });
    urlIn.addEventListener("input", () => {
      urlLabelIn.placeholder = deriveLinkLabel(urlIn.value) || "Auto label";
    });
    const summaryIn = h("textarea", {}, item.summary || "");
    const notesEditor = createMarkdownEditor({
      value: item.notes || "",
      label: "Personal Notes",
    });

    // Type selector pills (no unselect — always one selected, styled like dashboard filter pills)
    let selectedType = item.type || "link";
    const typePillsWrap = h("div", { className: "form-pills" });
    const typePillBtns = new Map();
    for (const [typeKey, typeMeta] of Object.entries(TYPE_META)) {
      const btn = h("button", {
        type: "button",
        className: `count-pill clickable${selectedType === typeKey ? " active" : ""}`,
        onClick: () => {
          selectedType = typeKey;
          for (const [k, b] of typePillBtns.entries()) {
            b.classList.toggle("active", k === selectedType);
          }
        },
      }, [
        h("span", { className: "dot", style: `background: ${typeMeta.color}` }),
        typeMeta.label,
      ]);
      typePillBtns.set(typeKey, btn);
      typePillsWrap.appendChild(btn);
    }

    const nsfwCheck = h("input", { type: "checkbox", checked: Boolean(item.nsfw) });
    // Browser selector pills (clicking the active pill clears selection)
    let selectedBrowser = String(item.browser || "").trim().toLowerCase();
    const browserList = (state.browsers || []).map((b) => ({
      id: String(b.id).toLowerCase(),
      label: b.label,
    }));
    if (selectedBrowser && !browserList.some((b) => b.id === selectedBrowser)) {
      browserList.push({ id: selectedBrowser, label: `${selectedBrowser} (not detected)` });
    }
    const browserPillsWrap = h("div", { className: "form-privacy-browsers" });
    const browserPillBtns = new Map();
    for (const b of browserList) {
      const btn = h("button", {
        type: "button",
        className: `count-pill clickable${selectedBrowser === b.id ? " active" : ""}`,
        title: selectedBrowser === b.id ? `Click to clear ${b.label}` : `Open links in ${b.label}`,
        onClick: () => {
          selectedBrowser = selectedBrowser === b.id ? "" : b.id;
          for (const [id, el] of browserPillBtns.entries()) {
            const active = selectedBrowser === id;
            el.classList.toggle("active", active);
            el.title = active ? `Click to clear ${b.label}` : `Open links in ${b.label}`;
          }
        },
      }, b.label);
      browserPillBtns.set(b.id, btn);
      browserPillsWrap.appendChild(btn);
    }
    const flowIn = item.type === "app" ? h("input", { type: "text", placeholder: "Input -> Core -> SQLite -> UI" }) : null;
    const stackIn = item.type === "app" ? h("input", { type: "text", placeholder: "Python,SQLite" }) : null;

    // Thumbnail upload / edit controls
    const thumbPreviewImg = h("img", {
      src: safeThumbPath(item.thumbnail, item.updated_at) || "",
      alt: item.title || "Thumbnail preview",
    });
    const thumbStatus = h("div", { className: "thumb-editor-status" },
      item.thumbnail_source ? `Source: ${item.thumbnail_source} · Paste (⌘V) or drop an image` : "Paste (⌘V), drop an image, or upload a file"
    );
    const thumbUrlIn = h("input", {
      type: "url",
      placeholder: "Paste image URL (https://...) to download locally",
    });
    const thumbFileIn = h("input", {
      type: "file",
      accept: "image/png,image/jpeg,image/webp,image/gif,image/svg+xml",
      hidden: true,
    });
    const thumbEditor = h("div", { className: "thumb-editor" });

    async function applyThumbPayload(payload, label) {
      thumbEditor.classList.add("is-busy");
      thumbStatus.textContent = label || "Updating thumbnail…";
      try {
        const { data } = await api(`/api/items/${encodeURIComponent(item.id)}/thumbnail`, {
          method: "POST",
          body: payload,
        });
        if (data && data.ok) {
          const newThumb = data.thumbnail || item.thumbnail;
          const newSrc = data.thumbnail_source || "custom";
          const stamp = String(Date.now());
          item.thumbnail = newThumb;
          item.thumbnail_source = newSrc;
          item.updated_at = new Date().toISOString();
          thumbPreviewImg.src = safeThumbPath(newThumb, stamp);
          thumbStatus.textContent = `Updated · Source: ${newSrc}`;
          thumbUrlIn.value = "";
          // Sync background catalog cards without wiping unsaved edit inputs
          const match = state.items.find((x) => x.id === item.id);
          if (match) {
            match.thumbnail = newThumb;
            match.thumbnail_source = newSrc;
            match.updated_at = item.updated_at;
            renderAll();
          }
          showToast(`Updated thumbnail for "${item.title}"`);
        } else {
          thumbStatus.textContent = (data && data.error) || "Thumbnail update failed";
          showToast((data && data.error) || "Thumbnail update failed", true);
        }
      } finally {
        thumbEditor.classList.remove("is-busy");
      }
    }

    function handleThumbFile(file) {
      if (!file) return;
      if (file.size > 8 * 1024 * 1024) {
        showToast("Image must be 8 MB or smaller.", true);
        return;
      }
      const reader = new FileReader();
      reader.onload = () => {
        applyThumbPayload(
          { data_url: String(reader.result || ""), filename: file.name || "upload.png" },
          `Uploading ${file.name || "image"}…`
        );
      };
      reader.onerror = () => showToast("Could not read image file.", true);
      reader.readAsDataURL(file);
    }

    thumbFileIn.addEventListener("change", () => {
      const f = thumbFileIn.files && thumbFileIn.files[0];
      handleThumbFile(f);
      thumbFileIn.value = "";
    });
    thumbEditor.addEventListener("dragover", (e) => {
      e.preventDefault();
      thumbEditor.classList.add("is-dragover");
    });
    thumbEditor.addEventListener("dragleave", () => {
      thumbEditor.classList.remove("is-dragover");
    });
    thumbEditor.addEventListener("drop", (e) => {
      e.preventDefault();
      thumbEditor.classList.remove("is-dragover");
      const f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
      if (f) handleThumbFile(f);
    });

    // Support macOS Cmd+V (and Ctrl+V) image paste anywhere in the edit modal
    if (window.__bookmarksEditPasteHandler) {
      document.removeEventListener("paste", window.__bookmarksEditPasteHandler);
    }
    window.__bookmarksEditPasteHandler = (e) => {
      if (!els.detailModal || els.detailModal.hidden || state.modalMode !== "edit" || state.modalItemId !== item.id) {
        return;
      }
      const items = e.clipboardData && e.clipboardData.items;
      if (!items) return;
      for (const clip of items) {
        if (clip.kind === "file" && clip.type && clip.type.startsWith("image/")) {
          const file = clip.getAsFile();
          if (file) {
            e.preventDefault();
            handleThumbFile(file);
            return;
          }
        }
      }
    };
    document.addEventListener("paste", window.__bookmarksEditPasteHandler);

    const uploadThumbBtn = h("button", {
      type: "button",
      className: "mini-btn",
      onClick: () => thumbFileIn.click(),
    }, "Upload Image");
    const useUrlThumbBtn = h("button", {
      type: "button",
      className: "mini-btn",
      onClick: () => {
        const u = thumbUrlIn.value.trim();
        if (!u) {
          showToast("Paste an image URL first.", true);
          return;
        }
        applyThumbPayload({ url: u }, "Downloading image…");
      },
    }, "Use URL");
    const refetchThumbBtn = h("button", {
      type: "button",
      className: "mini-btn",
      onClick: () => applyThumbPayload({ refresh: true }, "Re-fetching poster…"),
    }, "Re-fetch");

    thumbEditor.appendChild(h("div", { className: "thumb-editor-preview" }, [thumbPreviewImg]));
    thumbEditor.appendChild(h("div", { className: "thumb-editor-controls" }, [
      h("div", { className: "thumb-editor-actions" }, [uploadThumbBtn, refetchThumbBtn, thumbFileIn]),
      h("div", { className: "thumb-editor-url-row" }, [thumbUrlIn, useUrlThumbBtn]),
      thumbStatus,
    ]));

    const form = h("form", {
      id: "editItemForm",
      className: "crud-form",
      style: "padding: 0;",
      onSubmit: async (e) => {
        e.preventDefault();
        const body = {
          title: titleIn.value.trim(),
          type: selectedType,
          folder: folderIn.value.trim(),
          url: urlIn.value.trim(),
          url_label: urlLabelIn.value.trim(),
          year: yearIn.value ? Number(yearIn.value) : null,
          rating: ratingIn.value !== "" ? Number(ratingIn.value) : null,
          added_at: addedIn.value || undefined,
          meta: metaIn.value.trim(),
          tags: tagsIn.value.split(",").map((s) => s.trim()).filter(Boolean),
          summary: summaryIn.value.trim(),
          notes: notesEditor.getValue().trim(),
          nsfw: nsfwCheck.checked,
          browser: selectedBrowser,
        };
        if (flowIn && flowIn.value.trim()) body.flow = flowIn.value.trim();
        if (stackIn && stackIn.value.trim()) body.stack = stackIn.value.trim();

        const { data } = await api(`/api/items/${encodeURIComponent(item.id)}`, { method: "PATCH", body });
        if (data.ok) {
          state.modalMode = "view";
          showToast(`Saved "${data.title || item.title}"`);
          await reloadCatalog();
        } else {
          showToast(data.error || "Could not save changes", true);
        }
      },
    }, [
      h("div", { className: "form-grid" }, [
        h("div", { className: "form-field full" }, [h("label", {}, "Thumbnail / Poster"), thumbEditor]),
        h("div", { className: "form-field full" }, [h("label", {}, "Type"), typePillsWrap]),
        h("div", { className: "form-row form-row-70-30" }, [
          h("div", { className: "form-field" }, [h("label", {}, "Title"), titleIn]),
          h("div", { className: "form-field" }, [h("label", {}, "Folder"), folderIn]),
        ]),
        h("div", { className: "form-row form-row-20-80" }, [
          h("div", { className: "form-field" }, [h("label", {}, "Label"), urlLabelIn]),
          h("div", { className: "form-field" }, [h("label", {}, "Source URL"), urlIn]),
        ]),
        h("div", { className: "form-row form-row-3col" }, [
          h("div", { className: "form-field" }, [h("label", {}, "Year"), yearIn]),
          h("div", { className: "form-field" }, [h("label", {}, "Rating (0–10)"), ratingIn]),
          h("div", { className: "form-field" }, [h("label", {}, "Added Date"), addedIn]),
        ]),
        h("div", { className: "form-row form-row-40-60" }, [
          h("div", { className: "form-field" }, [h("label", {}, "Subtitle / Author"), metaIn]),
          h("div", { className: "form-field" }, [h("label", {}, "Tags"), tagsIn]),
        ]),
        h("div", { className: "form-field full" }, [h("label", {}, "Description"), summaryIn]),
        h("div", { className: "form-field full" }, [h("label", {}, "Personal Notes"), notesEditor.el]),
        flowIn ? h("div", { className: "form-field" }, [h("label", {}, "Diagram Flow"), flowIn]) : null,
        stackIn ? h("div", { className: "form-field" }, [h("label", {}, "Diagram Stack"), stackIn]) : null,
        h("div", { className: "form-privacy-row" }, [
          h("label", { className: "form-check" }, [nsfwCheck, "Private item (hide when private mode is on)"]),
          browserList.length > 0 ? browserPillsWrap : null,
        ]),
      ]),
    ]);

    if (els.modalEditLeft) {
      els.modalEditLeft.innerHTML = "";
      els.modalEditLeft.appendChild(
        h("button", {
          type: "button",
          className: "danger-btn",
          onClick: async () => {
            if (!window.confirm(`Delete "${item.title}"? (You can undo immediately after.)`)) return;
            const { data } = await api(`/api/items/${encodeURIComponent(item.id)}`, { method: "DELETE" });
            if (data.ok) {
              showToast(`Deleted "${item.title}"`);
              closeModal();
              await reloadCatalog({ keepModalOpen: false });
            } else {
              showToast(data.error || "Delete failed", true);
            }
          },
        }, "Delete")
      );
    }

    if (els.modalEditRight) {
      els.modalEditRight.innerHTML = "";
      els.modalEditRight.appendChild(
        h("button", {
          type: "button",
          className: "mini-btn",
          onClick: () => {
            state.modalMode = "view";
            renderModal(item);
          },
        }, "Cancel")
      );
      els.modalEditRight.appendChild(
        h("button", {
          type: "submit",
          className: "primary-btn",
          form: "editItemForm",
        }, "Save Changes")
      );
    }

    els.modalBody.appendChild(form);
  }

  function renderModal(item) {
    if (state.modalMode === "edit" && state.serverOnline) {
      renderModalEditForm(item);
      return;
    }

    syncModalTopbar(false);
    els.modalEditBtn.textContent = "Edit";
    const typeMeta = TYPE_META[item.type] || { label: item.type, color: "#94a3b8" };
    const canonStatus = normalizeStatusKey(item.status);
    const stLabel = statusLabel(canonStatus, item.type, item.folder);
    const isWide = item.thumbnail_kind === "diagram" || item.aspect === "landscape";
    const isDiagram = item.thumbnail_kind === "diagram";
    const thumb = safeThumbPath(item.thumbnail, item.updated_at);
    const link = safeHttpUrl(item.url);

    // Deduplicated source link label (e.g. Hidden Figures shows ONE clickable "wikipedia ↗" link!)
    const sourceLabel = link ? (item.url_label || deriveLinkLabel(link)) : "";
    const normSrcLabel = sourceLabel.toLowerCase().replace(/[^a-z0-9]/g, "");
    const rawThumbSrc = (item.thumbnail_source || "").toLowerCase();
    const normThumbSrc = rawThumbSrc.replace(/[^a-z0-9]/g, "");
    const showDistinctCoverSource = Boolean(
      rawThumbSrc &&
      rawThumbSrc !== "generated-diagram" &&
      rawThumbSrc !== "og-preview" &&
      (!normSrcLabel || (normThumbSrc !== normSrcLabel && !normSrcLabel.includes(normThumbSrc) && !normThumbSrc.includes(normSrcLabel)))
    );

    els.modalCard.classList.toggle("zoomed", state.modalZoomed);
    els.modalZoomBtn.hidden = !isDiagram;
    els.modalZoomBtn.textContent = state.modalZoomed ? "Reset layout" : "Zoom diagram";
    els.modalBody.className = `modal-body${isWide ? " layout-wide" : ""}`;
    els.modalBody.innerHTML = "";

    const isBrowserFrame = isArticleSnapshot(item);
    const media = h("div", { className: `modal-media ${isWide ? "is-wide" : "is-portrait"}${isDiagram ? " is-diagram" : ""}${isBrowserFrame ? " has-browser-frame" : ""}` }, [
      isBrowserFrame ? createSafariChrome(item) : null,
      thumb ? h("img", { src: thumb, alt: item.title }) : null,
    ]);

    const info = h("div", { className: "modal-info" }, [
      h("div", { className: "modal-eyebrow" }, [
        h("span", { className: "info-chip" }, [
          h("span", { className: "dot", style: `background: ${typeMeta.color}; width: 6px; height: 6px;` }),
          typeMeta.label,
        ]),
        h("span", { className: `info-chip st-${canonStatus}` }, stLabel),
        h("button", {
          type: "button",
          className: "info-chip clickable",
          onClick: () => {
            closeModal();
            selectFolder(item.folder);
          },
        }, item.folder),
        link
          ? h("a", itemLinkProps(item, link, { className: "info-chip source-link-chip", title: link }), [
              sourceLabel,
              svgIcon(["M7 17L17 7", "M8 7h9v9"], 11),
            ])
          : null,
      ]),
      h("h2", { className: "modal-title", id: "modalTitle" }, item.title),
      h("div", { className: "modal-meta-row" }, [
        item.year ? h("span", {}, String(item.year)) : null,
        item.rating != null ? h("span", {}, `★ ${Number(item.rating).toFixed(1)} / 10`) : null,
        item.meta ? h("span", {}, item.meta) : null,
      ]),
      item.summary ? h("p", { className: "modal-summary" }, item.summary) : null,
      item.notes
        ? h("div", { className: "modal-notes" }, [
            h("span", { className: "modal-notes-label" }, "Notes"),
            h("div", { className: "modal-notes-body" }, [renderMarkdown(item.notes, item)]),
          ])
        : null,
      (item.tags || []).length > 0
        ? h("div", { className: "modal-tags" },
            item.tags.map((tag) =>
              h("button", {
                type: "button",
                className: "tag-chip",
                onClick: () => {
                  closeModal();
                  state.tag = tag;
                  render();
                },
              }, `#${tag}`)
            )
          )
        : null,
      buildStatusHistorySection(item),
      buildLinksSection(item),
      h("div", { className: "modal-foot-meta" },
        [
          item.added_at ? `Added ${formatDate(item.added_at)}` : "",
          showDistinctCoverSource ? ` · cover: ${rawThumbSrc}` : "",
        ].filter(Boolean).join("")
      ),
    ]);

    els.modalBody.appendChild(media);
    els.modalBody.appendChild(info);
  }

  function openAddModal() {
    if (!state.serverOnline) {
      showToast("Start main.py to add bookmarks.", true);
      return;
    }
    els.addForm.innerHTML = "";

    let defaultType = "movie";
    let defaultStatus = "wishlisted";
    try {
      const savedType = localStorage.getItem("bookmarks-last-add-type");
      if (savedType && Object.prototype.hasOwnProperty.call(TYPE_META, savedType)) defaultType = savedType;
      const savedStatus = localStorage.getItem("bookmarks-last-add-status");
      if (savedStatus && STATUS_ORDER.includes(savedStatus)) defaultStatus = savedStatus;
    } catch {}

    let selectedType = defaultType;
    let selectedStatus = statusesForType(defaultType).includes(defaultStatus) ? defaultStatus : "wishlisted";
    let selectedBrowser = "";
    let pendingThumb = null; // { type: "data_url", data_url, filename } | { type: "url", url }

    const titleIn = h("input", { type: "text", placeholder: "e.g. Arrival (optional if URL pasted)" });
    const folderIn = h("input", { type: "text", value: state.folder || "", placeholder: "Auto (e.g. Movies, Books, Videos/Tech)" });
    const urlIn = h("input", { type: "url", placeholder: "Primary source URL (optional)" });
    const urlLabelIn = h("input", { type: "text", placeholder: "Auto label" });
    urlIn.addEventListener("input", () => {
      urlLabelIn.placeholder = deriveLinkLabel(urlIn.value) || "Auto label";
    });
    const yearIn = h("input", { type: "number", placeholder: "2024", min: 1880, max: 2100 });
    const ratingIn = h("input", { type: "number", step: "0.1", min: 0, max: 10, placeholder: "e.g. 8.5" });
    const addedIn = h("input", { type: "date", value: todayInputDate() });
    const metaIn = h("input", { type: "text", placeholder: "e.g. 1h 56m · Sci-Fi or Author" });
    const tagsIn = h("input", { type: "text", placeholder: "comma-separated tags" });
    const summaryIn = h("textarea", { placeholder: "Auto-fetched cleanly if left blank" });
    const notesEditor = createMarkdownEditor({
      value: "",
      placeholder: "Why are you saving this? (supports Markdown: **bold**, _italic_, ## heading, - list)",
      label: "Personal Notes",
    });

    const linkPreview = h("span", { className: "link-preview-tag", hidden: true }, "");
    const extraLinkIn = h("input", {
      type: "url",
      placeholder: "Optional buy/watch link (e.g. https://amzn.in/…)",
      onInput: () => {
        const valid = safeHttpUrl(extraLinkIn.value);
        if (valid) {
          linkPreview.textContent = `→ ${deriveLinkLabel(valid)}`;
          linkPreview.hidden = false;
        } else {
          linkPreview.hidden = true;
        }
      },
    });

    const flowIn = h("input", { type: "text", placeholder: "App only: Input -> Core -> SQLite -> UI" });
    const stackIn = h("input", { type: "text", placeholder: "App only: Python,SQLite" });
    const appExtras = h("div", { className: "form-row form-row-40-60", hidden: selectedType !== "app" }, [
      h("div", { className: "form-field" }, [h("label", {}, "Diagram Flow"), flowIn]),
      h("div", { className: "form-field" }, [h("label", {}, "Diagram Stack"), stackIn]),
    ]);

    // Type selector pills (matching Edit Bookmark)
    const typePillsWrap = h("div", { className: "form-pills" });
    const typePillBtns = new Map();

    // Status selector pills (type-aware labels, synced with Type)
    const statusPillsWrap = h("div", { className: "form-pills" });
    const renderStatusPills = () => {
      statusPillsWrap.innerHTML = "";
      const allowed = statusesForType(selectedType);
      if (!allowed.includes(selectedStatus)) selectedStatus = allowed[0] || "wishlisted";
      for (const st of allowed) {
        const btn = h("button", {
          type: "button",
          className: `count-pill clickable${selectedStatus === st ? " active" : ""}`,
          onClick: () => {
            selectedStatus = st;
            renderStatusPills();
          },
        }, statusLabel(st, selectedType));
        statusPillsWrap.appendChild(btn);
      }
    };

    for (const [typeKey, typeMeta] of Object.entries(TYPE_META)) {
      const btn = h("button", {
        type: "button",
        className: `count-pill clickable${selectedType === typeKey ? " active" : ""}`,
        onClick: () => {
          selectedType = typeKey;
          for (const [k, b] of typePillBtns.entries()) {
            b.classList.toggle("active", k === selectedType);
          }
          appExtras.hidden = selectedType !== "app";
          renderStatusPills();
        },
      }, [
        h("span", { className: "dot", style: `background: ${typeMeta.color}` }),
        typeMeta.label,
      ]);
      typePillBtns.set(typeKey, btn);
      typePillsWrap.appendChild(btn);
    }
    renderStatusPills();

    // Privacy & browser selector pills (matching Edit Bookmark)
    const nsfwCheck = h("input", { type: "checkbox", checked: false });
    const browserList = (state.browsers || []).map((b) => ({
      id: String(b.id).toLowerCase(),
      label: b.label,
    }));
    const browserPillsWrap = h("div", { className: "form-privacy-browsers" });
    const browserPillBtns = new Map();
    for (const b of browserList) {
      const btn = h("button", {
        type: "button",
        className: "count-pill clickable",
        title: `Open links in ${b.label}`,
        onClick: () => {
          selectedBrowser = selectedBrowser === b.id ? "" : b.id;
          for (const [id, el] of browserPillBtns.entries()) {
            const active = selectedBrowser === id;
            el.classList.toggle("active", active);
            el.title = active ? `Click to clear ${b.label}` : `Open links in ${b.label}`;
          }
        },
      }, b.label);
      browserPillBtns.set(b.id, btn);
      browserPillsWrap.appendChild(btn);
    }

    // Thumbnail upload / paste / drop / URL controls (matching Edit Bookmark)
    const thumbPreviewImg = h("img", { alt: "Thumbnail preview", hidden: true });
    const thumbPlaceholder = h("span", { className: "thumb-editor-placeholder" }, "Auto");
    const defaultThumbStatus = "Paste (⌘V), drop an image, or upload a file (auto-fetched if empty)";
    const thumbStatus = h("div", { className: "thumb-editor-status" }, defaultThumbStatus);
    const thumbUrlIn = h("input", {
      type: "url",
      placeholder: "Paste image URL (https://...) to download locally",
    });
    const thumbFileIn = h("input", {
      type: "file",
      accept: "image/png,image/jpeg,image/webp,image/gif,image/svg+xml",
      hidden: true,
    });
    const clearThumbBtn = h("button", {
      type: "button",
      className: "mini-btn",
      hidden: true,
      onClick: () => {
        pendingThumb = null;
        thumbPreviewImg.removeAttribute("src");
        thumbPreviewImg.hidden = true;
        thumbPlaceholder.hidden = false;
        clearThumbBtn.hidden = true;
        thumbUrlIn.value = "";
        thumbStatus.textContent = defaultThumbStatus;
      },
    }, "Clear");
    const thumbEditor = h("div", { className: "thumb-editor" });

    function setPendingThumbPreview(nextThumb, src, statusText) {
      pendingThumb = nextThumb;
      thumbPreviewImg.src = src;
      thumbPreviewImg.hidden = false;
      thumbPlaceholder.hidden = true;
      clearThumbBtn.hidden = false;
      thumbStatus.textContent = statusText;
    }

    function handleAddThumbFile(file) {
      if (!file) return;
      if (file.size > 8 * 1024 * 1024) {
        showToast("Image must be 8 MB or smaller.", true);
        return;
      }
      const reader = new FileReader();
      reader.onload = () => {
        const dataUrl = String(reader.result || "");
        setPendingThumbPreview(
          { type: "data_url", data_url: dataUrl, filename: file.name || "upload.png" },
          dataUrl,
          `Ready to upload · ${file.name || "pasted image"}`
        );
      };
      reader.onerror = () => showToast("Could not read image file.", true);
      reader.readAsDataURL(file);
    }

    thumbFileIn.addEventListener("change", () => {
      const f = thumbFileIn.files && thumbFileIn.files[0];
      handleAddThumbFile(f);
      thumbFileIn.value = "";
    });
    thumbEditor.addEventListener("dragover", (e) => {
      e.preventDefault();
      thumbEditor.classList.add("is-dragover");
    });
    thumbEditor.addEventListener("dragleave", () => {
      thumbEditor.classList.remove("is-dragover");
    });
    thumbEditor.addEventListener("drop", (e) => {
      e.preventDefault();
      thumbEditor.classList.remove("is-dragover");
      const f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
      if (f) handleAddThumbFile(f);
    });

    if (window.__bookmarksAddPasteHandler) {
      document.removeEventListener("paste", window.__bookmarksAddPasteHandler);
    }
    window.__bookmarksAddPasteHandler = (e) => {
      if (!els.addModal || els.addModal.hidden) return;
      const items = e.clipboardData && e.clipboardData.items;
      if (!items) return;
      for (const clip of items) {
        if (clip.kind === "file" && clip.type && clip.type.startsWith("image/")) {
          const file = clip.getAsFile();
          if (file) {
            e.preventDefault();
            handleAddThumbFile(file);
            return;
          }
        }
      }
    };
    document.addEventListener("paste", window.__bookmarksAddPasteHandler);

    const uploadThumbBtn = h("button", {
      type: "button",
      className: "mini-btn",
      onClick: () => thumbFileIn.click(),
    }, "Upload Image");
    const useUrlThumbBtn = h("button", {
      type: "button",
      className: "mini-btn",
      onClick: () => {
        const u = safeHttpUrl(thumbUrlIn.value.trim());
        if (!u) {
          showToast("Paste a valid http(s) image URL first.", true);
          return;
        }
        setPendingThumbPreview(
          { type: "url", url: u },
          u,
          "Will download image locally on save"
        );
      },
    }, "Use URL");

    thumbEditor.appendChild(h("div", { className: "thumb-editor-preview" }, [thumbPlaceholder, thumbPreviewImg]));
    thumbEditor.appendChild(h("div", { className: "thumb-editor-controls" }, [
      h("div", { className: "thumb-editor-actions" }, [uploadThumbBtn, clearThumbBtn, thumbFileIn]),
      h("div", { className: "thumb-editor-url-row" }, [thumbUrlIn, useUrlThumbBtn]),
      thumbStatus,
    ]));

    els.addForm.appendChild(
      h("div", { className: "form-grid" }, [
        h("div", { className: "form-field full" }, [h("label", {}, "Thumbnail / Poster"), thumbEditor]),
        h("div", { className: "form-field full" }, [h("label", {}, "Type"), typePillsWrap]),
        h("div", { className: "form-field full" }, [h("label", {}, "Status"), statusPillsWrap]),
        h("div", { className: "form-row form-row-70-30" }, [
          h("div", { className: "form-field" }, [h("label", {}, "Title"), titleIn]),
          h("div", { className: "form-field" }, [h("label", {}, "Folder"), folderIn]),
        ]),
        h("div", { className: "form-row form-row-20-80" }, [
          h("div", { className: "form-field" }, [h("label", {}, "Label"), urlLabelIn]),
          h("div", { className: "form-field" }, [h("label", {}, "Source URL"), urlIn]),
        ]),
        h("div", { className: "form-row form-row-3col" }, [
          h("div", { className: "form-field" }, [h("label", {}, "Year"), yearIn]),
          h("div", { className: "form-field" }, [h("label", {}, "Rating (0–10)"), ratingIn]),
          h("div", { className: "form-field" }, [h("label", {}, "Added Date"), addedIn]),
        ]),
        h("div", { className: "form-row form-row-40-60" }, [
          h("div", { className: "form-field" }, [h("label", {}, "Subtitle / Author"), metaIn]),
          h("div", { className: "form-field" }, [h("label", {}, "Tags"), tagsIn]),
        ]),
        h("div", { className: "form-field full" }, [h("label", {}, "Description"), summaryIn]),
        h("div", { className: "form-field full" }, [h("label", {}, "Personal Notes"), notesEditor.el]),
        h("div", { className: "form-field full" }, [
          h("div", { className: "modal-section-head" }, [h("label", {}, "Purchase / Watch Link (optional)"), linkPreview]),
          extraLinkIn,
        ]),
        appExtras,
        h("div", { className: "form-privacy-row" }, [
          h("label", { className: "form-check" }, [nsfwCheck, "Private item (hide when private mode is on)"]),
          browserList.length > 0 ? browserPillsWrap : null,
        ]),
      ])
    );

    const submitBtn = els.addModalSubmit;
    if (submitBtn) {
      submitBtn.disabled = false;
      submitBtn.textContent = "Add Bookmark";
    }

    els.addForm.onsubmit = async (e) => {
      e.preventDefault();
      if (!titleIn.value.trim() && !urlIn.value.trim()) {
        showToast("Enter a title or URL", true);
        return;
      }
      if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.textContent = "Saving…";
      }
      const body = {
        title: titleIn.value.trim(),
        url: urlIn.value.trim(),
        url_label: urlLabelIn.value.trim() || undefined,
        type: selectedType,
        status: selectedStatus,
        date: addedIn.value || undefined,
        year: yearIn.value ? Number(yearIn.value) : undefined,
        rating: ratingIn.value !== "" ? Number(ratingIn.value) : undefined,
        meta: metaIn.value.trim() || undefined,
        folder: folderIn.value.trim() || undefined,
        tags: tagsIn.value.trim() || undefined,
        summary: summaryIn.value.trim() || undefined,
        notes: notesEditor.getValue().trim() || undefined,
        nsfw: nsfwCheck.checked,
        browser: selectedBrowser || undefined,
        flow: flowIn.value.trim() || undefined,
        stack: stackIn.value.trim() || undefined,
      };
      if (extraLinkIn.value.trim()) {
        body.links = [{ url: extraLinkIn.value.trim() }];
      }
      if (pendingThumb && pendingThumb.type === "url") {
        body.thumbnail = pendingThumb.url;
      }
      const { data } = await api("/api/items", { method: "POST", body });
      if (data.ok) {
        if (pendingThumb && pendingThumb.type === "data_url" && data.id) {
          const thumbRes = await api(`/api/items/${encodeURIComponent(data.id)}/thumbnail`, {
            method: "POST",
            body: { data_url: pendingThumb.data_url, filename: pendingThumb.filename },
          });
          if (!thumbRes.data || !thumbRes.data.ok) {
            showToast((thumbRes.data && thumbRes.data.error) || "Saved bookmark, but thumbnail upload failed", true);
          }
        }
        try {
          localStorage.setItem("bookmarks-last-add-type", selectedType);
          localStorage.setItem("bookmarks-last-add-status", selectedStatus);
        } catch {}
        closeAddModal();
        showToast(data.status === "unchanged" ? `Already saved: ${data.title}` : `Saved "${data.title}"`);
        await reloadCatalog();
      } else {
        if (submitBtn) {
          submitBtn.disabled = false;
          submitBtn.textContent = "Add Bookmark";
        }
        showToast(data.error || "Could not add bookmark", true);
      }
    };

    els.addModal.hidden = false;
    document.body.style.overflow = "hidden";
    titleIn.focus();
  }

  function closeAddModal() {
    if (window.__bookmarksAddPasteHandler) {
      document.removeEventListener("paste", window.__bookmarksAddPasteHandler);
      window.__bookmarksAddPasteHandler = null;
    }
    if (els.addModalSubmit) {
      els.addModalSubmit.disabled = false;
      els.addModalSubmit.textContent = "Add Bookmark";
    }
    els.addModal.hidden = true;
    if (els.detailModal.hidden) document.body.style.overflow = "";
  }

  function clearAiReplyTimer() {
    if (state.aiAutoCloseTimer !== null) {
      clearInterval(state.aiAutoCloseTimer);
      state.aiAutoCloseTimer = null;
    }
  }

  function dismissAiReply() {
    clearAiReplyTimer();
    els.aiReply.hidden = true;
  }

  const AI_MODEL_ORDER = ["apple-on-device", "groq-gpt-oss-120b", "gemini-helium-low", "gemini-helium-medium"];
  const APPLE_LOGO_HTML = `<img class="ai-model-img" src="assets/apple-intelligence.png" alt="Apple Intelligence">`;
  const GROQ_LOGO_SVG = `<svg width="16" height="18" viewBox="0 0 22 28" fill="none" xmlns="http://www.w3.org/2000/svg"><g filter="url(#groq_inner_shadow)"><path d="M14.6579 2.84175L2.93749 15.0764L10.1882 16.9344L6.93985 26.2607L18.6603 14.026L11.4096 12.168L14.6579 2.84175Z" fill="#F55036"></path></g><defs><filter id="groq_inner_shadow" x="2.9375" y="2.8418" width="16.1266" height="23.818" filterUnits="userSpaceOnUse" color-interpolation-filters="sRGB"><feFlood flood-opacity="0" result="BackgroundImageFix"></feFlood><feBlend mode="normal" in="SourceGraphic" in2="BackgroundImageFix" result="shape"></feBlend><feColorMatrix in="SourceAlpha" type="matrix" values="0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 127 0" result="hardAlpha"></feColorMatrix><feOffset dx="0.4" dy="0.4"></feOffset><feGaussianBlur stdDeviation="1"></feGaussianBlur><feComposite in2="hardAlpha" operator="arithmetic" k2="-1" k3="1"></feComposite><feColorMatrix type="matrix" values="0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0.2 0"></feColorMatrix><feBlend mode="normal" in2="shape" result="effect1_innerShadow_groq"></feBlend></filter></defs></svg>`;
  const GEMINI_LOGO_SVG = `<svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2c.6 5.2 4.8 9.4 10 10-5.2.6-9.4 4.8-10 10-.6-5.2-4.8-9.4-10-10 5.2-.6 9.4-4.8 10-10z"/></svg>`;

  function getActiveModelMeta() {
    const models = (state.aiStatus && Array.isArray(state.aiStatus.models)) ? state.aiStatus.models : [];
    return models.find((m) => m.id === state.aiModel) || models[0] || { id: state.aiModel, label: "Apple · On-Device", available: true, reason: "available" };
  }

  function syncAiModelBtn() {
    if (!els.aiModelBtn || !els.aiModelIcon || !els.aiModelSup) return;
    if (!AI_MODEL_ORDER.includes(state.aiModel)) state.aiModel = "apple-on-device";
    const active = getActiveModelMeta();
    const isGroq = state.aiModel.startsWith("groq-");
    const isGemini = state.aiModel.startsWith("gemini-");
    els.aiModelIcon.innerHTML = isGroq ? GROQ_LOGO_SVG : (isGemini ? GEMINI_LOGO_SVG : APPLE_LOGO_HTML);
    if (state.aiModel === "gemini-helium-low") {
      els.aiModelSup.textContent = "L";
      els.aiModelSup.hidden = false;
    } else if (state.aiModel === "gemini-helium-medium") {
      els.aiModelSup.textContent = "M";
      els.aiModelSup.hidden = false;
    } else {
      els.aiModelSup.textContent = "";
      els.aiModelSup.hidden = true;
    }
    els.aiModelBtn.classList.toggle("is-groq", isGroq);
    els.aiModelBtn.classList.toggle("is-gemini", isGemini);
    els.aiModelBtn.classList.toggle("is-unavailable", !active.available);
    const reasonLabel = active.reason === "cli_not_installed"
      ? "CLI not installed"
      : (active.reason === "api_key_missing" ? "API key missing" : active.reason);
    const statusText = active.available ? "ready" : reasonLabel;
    els.aiModelBtn.title = `${active.label} (${statusText}) — click to cycle model`;
    els.aiModelBtn.setAttribute("aria-label", `AI model: ${active.label}. Click to cycle.`);
  }

  function renderAiReply(payload) {
    clearAiReplyTimer();
    state.aiTimerCancelled = false;
    els.aiReply.innerHTML = "";
    els.aiReply.hidden = false;

    const engineNames = {
      "apple-on-device": "Apple Intelligence · On-Device",
      "groq-gpt-oss-120b": "Groq · GPT-OSS 120B",
      "gemini-helium-low": "Gemini · Helium Low",
      "gemini-helium-medium": "Gemini · Helium Medium",
      "apple-intelligence": "Apple Intelligence · On-Device",
      "rule-fallback": "Fallback parser",
    };
    const engineLabel = payload.model || engineNames[payload.engine] || "";

    const shouldAutoClose = payload.status !== "confirm_required" && payload.status !== "ambiguous";
    const closeBtn = h("button", {
      type: "button",
      className: `ai-close-btn${shouldAutoClose ? " is-timer" : " is-close"}`,
      title: shouldAutoClose ? "Hover to cancel auto-close and reveal Close" : "Close",
      onClick: dismissAiReply,
    }, shouldAutoClose ? "10s" : "Close");

    if (shouldAutoClose) {
      state.aiCountdown = 10;
      const cancelAndRevealClose = () => {
        if (state.aiTimerCancelled) return;
        state.aiTimerCancelled = true;
        clearAiReplyTimer();
        closeBtn.textContent = "Close";
        closeBtn.classList.remove("is-timer");
        closeBtn.classList.add("is-close");
        closeBtn.title = "Close reply";
      };
      closeBtn.addEventListener("mouseenter", cancelAndRevealClose);
      closeBtn.addEventListener("focus", cancelAndRevealClose);

      state.aiAutoCloseTimer = setInterval(() => {
        if (state.aiTimerCancelled) {
          clearAiReplyTimer();
          return;
        }
        state.aiCountdown -= 1;
        if (state.aiCountdown <= 0) {
          dismissAiReply();
        } else {
          closeBtn.textContent = `${state.aiCountdown}s`;
        }
      }, 1000);
    }

    const head = h("div", { className: "ai-reply-head" }, [
      h("div", { className: "ai-reply-badges" }, [
        payload.skill ? h("span", { className: "info-chip" }, payload.skill) : null,
        engineLabel ? h("span", { className: "info-chip" }, engineLabel) : null,
      ]),
      closeBtn,
    ]);

    els.aiReply.appendChild(head);
    els.aiReply.appendChild(h("div", { className: "ai-reply-msg" }, payload.message || "Done."));

    if (payload.status === "confirm_required" && Array.isArray(payload.items)) {
      const chips = h("div", { className: "ai-confirm-list" },
        payload.items.slice(0, 24).map((it) => h("span", { className: "info-chip" }, it.title))
      );
      if (payload.items.length > 24) {
        chips.appendChild(h("span", { className: "info-chip" }, `+${payload.items.length - 24} more`));
      }
      els.aiReply.appendChild(chips);
      els.aiReply.appendChild(
        h("div", { className: "ai-reply-actions" }, [
          h("button", {
            type: "button",
            className: "danger-btn",
            onClick: async () => {
              const { data } = await api("/api/assistant", {
                method: "POST",
                body: { confirm_token: payload.confirm_token },
              });
              renderAiReply(data);
              if (data.undo) state.undo = data.undo;
              if (data.close_modal) closeModal();
              if (data.reload) await reloadCatalog();
            },
          }, `Confirm Delete ${payload.count} item(s)`),
          h("button", {
            type: "button",
            className: "mini-btn",
            onClick: dismissAiReply,
          }, "Cancel"),
        ])
      );
    } else if (payload.status === "ambiguous" && Array.isArray(payload.matches)) {
      els.aiReply.appendChild(
        h("div", { className: "ai-reply-actions" },
          payload.matches.map((m) =>
            h("button", {
              type: "button",
              className: "mini-btn",
              onClick: () => {
                dismissAiReply();
                openModal(m.id);
              },
            }, `${m.title}${m.year ? ` (${m.year})` : ""}`)
          )
        )
      );
    } else if (payload.undo?.available && payload.status === "executed" && payload.skill !== "verify") {
      els.aiReply.appendChild(
        h("div", { className: "ai-reply-actions" }, [
          h("button", {
            type: "button",
            className: "mini-btn",
            onClick: handleUndo,
          }, "Undo"),
        ])
      );
    }
  }

  async function handleUndo() {
    const { data } = await api("/api/undo", { method: "POST", body: {} });
    if (data.ok) {
      showToast(`Undone: ${data.label || "last change"}`);
      dismissAiReply();
      await reloadCatalog();
    } else {
      showToast(data.error || "Nothing to undo", true);
    }
  }

  function autoSizeAiInput() {
    if (!els.aiInput.value) {
      els.aiInput.style.height = "";
      return;
    }
    els.aiInput.style.height = "auto";
    els.aiInput.style.height = `${Math.min(160, els.aiInput.scrollHeight)}px`;
  }

  async function runAssistantPrompt(e) {
    e.preventDefault();
    const prompt = els.aiInput.value.trim();
    if (!prompt || state.aiBusy || !state.serverOnline) return;
    state.aiBusy = true;
    if (els.aiModelBtn) els.aiModelBtn.classList.add("busy");
    els.aiSendBtn.disabled = true;

    const context = {
      folder: state.folder,
      type_filter: state.typeFilter,
      status_filter: state.statusFilter,
      tag_filter: state.tag,
      query: state.query,
      visible_ids: state.allMatching.map((it) => it.id),
      modal_item_id: state.modalItemId,
    };

    try {
      const { data } = await api("/api/assistant", {
        method: "POST",
        body: { prompt, context, model: state.aiModel },
      });
      els.aiInput.value = "";
      autoSizeAiInput();
      if (data.undo) state.undo = data.undo;
      renderAiReply(data);

      if (data.status === "filter" && data.filters) {
        const f = data.filters;
        if (f.clear) {
          state.folder = "";
          state.typeFilter = "";
          state.statusFilter = "";
          state.tag = "";
          state.query = "";
          els.searchInput.value = "";
        } else {
          if (f.folder) state.folder = f.folder;
          if (f.type) state.typeFilter = f.type;
          if (f.status) state.statusFilter = normalizeStatusKey(f.status);
          if (f.tag) state.tag = f.tag;
          if (f.query) {
            state.query = f.query;
            els.searchInput.value = f.query;
          }
        }
        render();
      } else if (data.close_modal) {
        closeModal();
        await reloadCatalog({ keepModalOpen: false });
      } else if (data.reload) {
        await reloadCatalog();
      } else {
        renderHeaderAndPills(state.allMatching);
      }
    } catch (err) {
      renderAiReply({ ok: false, status: "error", message: `Request failed: ${err}` });
    } finally {
      state.aiBusy = false;
      if (els.aiModelBtn) els.aiModelBtn.classList.remove("busy");
      els.aiSendBtn.disabled = !state.serverOnline;
    }
  }

  function resolveEffectiveTheme(mode) {
    if (mode === "light" || mode === "dark") return mode;
    return mqlDark && mqlDark.matches ? "dark" : "light";
  }

  function applyThemeMode(mode) {
    const valid = THEME_ORDER.includes(mode) ? mode : "auto";
    state.themeMode = valid;
    const effective = resolveEffectiveTheme(valid);
    document.documentElement.setAttribute("data-theme", effective);

    els.themeIconAuto.hidden = valid !== "auto";
    els.themeIconLight.hidden = valid !== "light";
    els.themeIconDark.hidden = valid !== "dark";
    const label = valid.charAt(0).toUpperCase() + valid.slice(1);
    els.themeLabel.textContent = label;
    els.themeToggle.setAttribute("aria-label", `Theme mode: ${label}`);
    els.themeToggle.title = `Theme: ${label} (click to cycle Auto / Light / Dark)`;
    try {
      localStorage.setItem("bookmarks-theme-mode", valid);
    } catch {
      // ignore
    }
  }

  function bindEvents() {
    els.homeBtn.addEventListener("click", () => selectFolder(""));
    els.addBtn.addEventListener("click", openAddModal);
    els.addModalCancel.addEventListener("click", closeAddModal);
    els.addModal.addEventListener("click", (e) => {
      if (e.target === els.addModal) closeAddModal();
    });
    els.undoBtn.addEventListener("click", handleUndo);

    els.searchInput.addEventListener("input", () => {
      state.query = els.searchInput.value;
      render();
    });

    els.sortSelect.addEventListener("change", () => {
      state.sort = els.sortSelect.value;
      render();
    });

    document.querySelectorAll(".seg-btn").forEach((btn) => {
      btn.addEventListener("click", () => setView(btn.dataset.view));
    });

    els.blurToggle.addEventListener("click", () => {
      state.hidePrivate = !state.hidePrivate;
      if (state.hidePrivate) {
        if (state.modalItemId) {
          const openItem = state.items.find((it) => it.id === state.modalItemId);
          if (openItem && openItem.nsfw) closeModal();
        }
        if (state.folder && !getVisibleItems().some((it) => isInFolder(it.folder, state.folder))) {
          state.folder = "";
        }
      }
      render();
    });
    els.blurToggle.addEventListener("dragover", (e) => {
      if (!state.serverOnline) return;
      if (state.draggingIds.length === 0 && !e.dataTransfer?.types?.includes("application/x-bookmarks-items")) return;
      e.preventDefault();
      e.dataTransfer.dropEffect = "move";
      els.blurToggle.classList.add("drop-target");
    });
    els.blurToggle.addEventListener("dragleave", (e) => {
      if (e.relatedTarget && els.blurToggle.contains(e.relatedTarget)) return;
      els.blurToggle.classList.remove("drop-target");
    });
    els.blurToggle.addEventListener("drop", async (e) => {
      if (!state.serverOnline) return;
      e.preventDefault();
      els.blurToggle.classList.remove("drop-target");
      const ids = parseDraggedIds(e);
      state.draggingIds = [];
      els.statusBar.classList.remove("drag-active");
      if (ids.length === 0) return;
      const makePrivate = state.hidePrivate;
      const results = await Promise.all(
        ids.map((id) => api(`/api/items/${encodeURIComponent(id)}`, { method: "PATCH", body: { nsfw: makePrivate } }))
      );
      const okCount = results.filter((r) => r.data && r.data.ok).length;
      clearSelection({ silent: true });
      if (okCount > 0) {
        const label = makePrivate ? "private" : "non-private";
        showToast(okCount === 1 ? `Marked item as ${label}` : `Marked ${okCount} items as ${label}`);
        await reloadCatalog();
      } else {
        showToast("Could not update privacy setting", true);
      }
    });

    els.themeToggle.addEventListener("click", () => {
      const idx = THEME_ORDER.indexOf(state.themeMode);
      applyThemeMode(THEME_ORDER[(idx + 1) % THEME_ORDER.length]);
    });

    if (els.zoomSlider) {
      els.zoomSlider.addEventListener("input", () => applyCardZoom(els.zoomSlider.value));
    }
    if (els.zoomResetBtn) {
      els.zoomResetBtn.addEventListener("click", () => applyCardZoom(1.2));
    }

    if (mqlDark && mqlDark.addEventListener) {
      mqlDark.addEventListener("change", () => {
        if (state.themeMode === "auto") applyThemeMode("auto");
      });
    }

    els.modalClose.addEventListener("click", closeModal);
    els.modalPrev.addEventListener("click", () => stepModal(-1));
    els.modalNext.addEventListener("click", () => stepModal(1));
    els.modalZoomBtn.addEventListener("click", () => {
      state.modalZoomed = !state.modalZoomed;
      const item = state.items.find((it) => it.id === state.modalItemId);
      if (item) renderModal(item);
    });
    els.modalEditBtn.addEventListener("click", () => {
      const item = state.items.find((it) => it.id === state.modalItemId);
      if (!item) return;
      state.modalMode = state.modalMode === "edit" ? "view" : "edit";
      renderModal(item);
    });
    els.modalRefreshBtn.addEventListener("click", async () => {
      const item = state.items.find((it) => it.id === state.modalItemId);
      if (!item) return;
      els.modalRefreshBtn.disabled = true;
      els.modalRefreshBtn.textContent = "Refreshing…";
      const { data } = await api(`/api/items/${encodeURIComponent(item.id)}/refresh`, { method: "POST", body: {} });
      els.modalRefreshBtn.disabled = false;
      els.modalRefreshBtn.textContent = "Refresh";
      if (data.ok) {
        const changed = (data.updated || []).length > 0;
        showToast(changed ? `Refreshed "${item.title}"` : `"${item.title}" is already up to date`);
        await reloadCatalog();
      } else {
        showToast(data.error || "Refresh failed", true);
      }
    });
    els.detailModal.addEventListener("click", (e) => {
      if (e.target === els.detailModal) closeModal();
    });

    els.aiForm.addEventListener("submit", runAssistantPrompt);
    els.aiInput.addEventListener("input", autoSizeAiInput);
    if (els.aiModelBtn) {
      let modelBtnHovered = false;
      const cycleAiModel = (delta = 1) => {
        const idx = AI_MODEL_ORDER.indexOf(state.aiModel);
        const cur = idx === -1 ? 0 : idx;
        state.aiModel = AI_MODEL_ORDER[(cur + delta + AI_MODEL_ORDER.length) % AI_MODEL_ORDER.length];
        try { localStorage.setItem("bookmarks-ai-model", state.aiModel); } catch {}
        syncAiModelBtn();
        const meta = getActiveModelMeta();
        if (meta) {
          els.footerMode.textContent = `Local CRUD · ${meta.label}`;
          if (!meta.available) {
            const unavailableMsg = meta.reason === "cli_not_installed"
              ? `${meta.label} (CLI not installed — install 'agy' or 'gemini')`
              : (meta.reason === "api_key_missing"
                ? `${meta.label} (GROQ_API_KEY missing in Bookmarks/secrets/.env)`
                : `${meta.label} unavailable (${meta.reason})`);
            showToast(unavailableMsg, true);
          } else {
            showToast(`Model: ${meta.label}`);
          }
        }
      };
      els.aiModelBtn.addEventListener("mouseenter", () => { modelBtnHovered = true; });
      els.aiModelBtn.addEventListener("mouseleave", () => { modelBtnHovered = false; });
      els.aiModelBtn.addEventListener("click", (e) => {
        cycleAiModel(e.shiftKey ? -1 : 1);
      });
      document.addEventListener("keydown", (e) => {
        if (!modelBtnHovered || els.aiModelBtn.disabled) return;
        if (e.key === "ArrowRight") {
          e.preventDefault();
          cycleAiModel(1);
        } else if (e.key === "ArrowLeft") {
          e.preventDefault();
          cycleAiModel(-1);
        }
      });
    }
    els.aiInput.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
        e.preventDefault();
        runAssistantPrompt(e);
      }
    });

    document.addEventListener("keydown", (e) => {
      const active = document.activeElement;
      const tag = (active?.tagName || "").toLowerCase();
      const inField = tag === "input" || tag === "textarea" || tag === "select" || Boolean(active?.isContentEditable);

      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "j") {
        e.preventDefault();
        if (!els.aiInput.disabled) els.aiInput.focus();
        return;
      }
      if (e.key === "Escape") {
        if (!els.addModal.hidden) closeAddModal();
        else if (!els.detailModal.hidden) closeModal();
        else if (!els.aiReply.hidden) dismissAiReply();
        else if (state.selectedIds.size > 0) clearSelection();
        return;
      }
      if (!els.detailModal.hidden && !inField && state.modalMode === "view") {
        if (e.key === "ArrowLeft") stepModal(-1);
        if (e.key === "ArrowRight") stepModal(1);
        return;
      }
      if (!inField && els.detailModal.hidden && els.addModal.hidden) {
        if (e.key === "/") {
          e.preventDefault();
          els.searchInput.focus();
        } else if (e.key.toLowerCase() === "n" && !e.metaKey && !e.ctrlKey && state.serverOnline) {
          e.preventDefault();
          openAddModal();
        }
      }
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        els.searchInput.focus();
      }
    });
  }

  async function loadInitialCatalog() {
    if (isHttp) {
      try {
        const { status, data } = await api("/api/catalog");
        if (status === 200 && Array.isArray(data.items)) {
          state.serverOnline = true;
          state.items = data.items;
          if (data.ai) state.aiStatus = data.ai;
          if (data.undo) state.undo = data.undo;
          if (Array.isArray(data.browsers)) state.browsers = data.browsers;
          return;
        }
      } catch {
        // Fallback below
      }
      try {
        const res = await fetch("data/entries.json", { cache: "no-store" });
        if (res.ok) {
          const json = await res.json();
          if (Array.isArray(json.items)) {
            state.items = json.items;
            return;
          }
        }
      } catch {
        // Fallback below
      }
    }
    const fallback = window.__WISHLIST_CATALOG__;
    state.items = Array.isArray(fallback?.items) ? fallback.items : [];
  }

  async function init() {
    let savedMode = "auto";
    let savedZoom = 1.2;
    try {
      savedMode = localStorage.getItem("bookmarks-theme-mode") || "auto";
      const z = localStorage.getItem("bookmarks-card-zoom");
      if (z !== null) savedZoom = Number(z);
    } catch {
      // ignore
    }
    applyThemeMode(savedMode);
    applyCardZoom(savedZoom, { persist: false });
    bindEvents();
    await loadInitialCatalog();
    render();
  }

  init();
})();
