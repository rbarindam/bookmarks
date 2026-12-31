(() => {
  "use strict";

  const TYPE_META = {
    movie: { label: "Movie", plural: "Movies", color: "#ea580c" },
    series: { label: "Series", plural: "Series", color: "#0284c7" },
    anime: { label: "Anime", plural: "Anime", color: "#e11d48" },
    "anime-movie": { label: "Anime Movie", plural: "Anime Movies", color: "#e11d48" },
    book: { label: "Book", plural: "Books", color: "#0d9488" },
    audio: { label: "Audio", plural: "Audio", color: "#9333ea" },
    podcast: { label: "Podcast", plural: "Podcasts", color: "#c026d3" },
    app: { label: "App Idea", plural: "App Ideas", color: "#10b981" },
    "app-link": { label: "App", plural: "Apps", color: "#059669" },
    story: { label: "Story", plural: "Stories", color: "#f97316" },
    video: { label: "Video", plural: "Videos", color: "#7c3aed" },
    place: { label: "Place", plural: "Places", color: "#d97706" },
    link: { label: "Link", plural: "Links", color: "#4f46e5" },
  };

  const FOLDER_STYLE = {
    Movies: { fg: "#ea580c", bgLight: "#ffedd5", bgDark: "rgba(234,88,12,0.18)" },
    Series: { fg: "#0284c7", bgLight: "#e0f2fe", bgDark: "rgba(2,132,199,0.18)" },
    Anime: { fg: "#e11d48", bgLight: "#ffe4e6", bgDark: "rgba(225,29,72,0.18)" },
    Books: { fg: "#0d9488", bgLight: "#ccfbf1", bgDark: "rgba(13,148,136,0.18)" },
    Audio: { fg: "#9333ea", bgLight: "#f3e8ff", bgDark: "rgba(147,51,234,0.18)" },
    Apps: { fg: "#10b981", bgLight: "#d1fae5", bgDark: "rgba(16,185,129,0.18)" },
    Videos: { fg: "#7c3aed", bgLight: "#ede9fe", bgDark: "rgba(124,58,237,0.18)" },
    Stories: { fg: "#f97316", bgLight: "#ffedd5", bgDark: "rgba(249,115,22,0.18)" },
    Places: { fg: "#d97706", bgLight: "#fef3c7", bgDark: "rgba(217,119,6,0.18)" },
    Links: { fg: "#4f46e5", bgLight: "#e0e7ff", bgDark: "rgba(79,70,229,0.18)" },
  };

  const HERO_THEMES = {
    "": {
      label: "Home",
      desc: "Your curated collection, beautifully organised.",
      skyLight: ["#edf1fb", "#e9e8fb", "#f9eadf", "#dbe4fb"],
      skyDark: ["#1c2235", "#2c2a50", "#1a2234", "#121826"],
      sunLight: "#fed7aa", sunDark: "#f59e0b",
      hillsLight: ["#9ca8d6", "#6b7ba8", "#415278"],
      hillsDark: ["#31395f", "#1e2740", "#101626"],
    },
    __highlight__: {
      label: "Highlight",
      desc: "Top-rated picks (80% and above).",
      skyLight: ["#fff8eb", "#fef0cc", "#fde6cf", "#f8efe4"],
      skyDark: ["#281f12", "#3a2914", "#211c1f", "#141216"],
      sunLight: "#fcd34d", sunDark: "#f59e0b",
      hillsLight: ["#d4a66a", "#a37444", "#664628"],
      hillsDark: ["#5b401f", "#3a2917", "#1e160d"],
    },
    __recent__: {
      label: "Recently Added",
      desc: "Latest additions to your library.",
      skyLight: ["#eef6ff", "#ddeafe", "#e7e8fb", "#f2effc"],
      skyDark: ["#141f33", "#1e2849", "#171d32", "#101424"],
      sunLight: "#c4b5fd", sunDark: "#818cf8",
      hillsLight: ["#8fa3d4", "#5c70a8", "#384675"],
      hillsDark: ["#2b3863", "#1b2442", "#0f1529"],
    },
    __trash__: {
      label: "Trash",
      desc: "Deleted items are kept here for 30 days before auto-deletion.",
      skyLight: ["#fcf1f2", "#f9e3e5", "#f6e7e9", "#f0e8ec"],
      skyDark: ["#26161a", "#351b21", "#20151b", "#141015"],
      sunLight: "#fecaca", sunDark: "#e11d48",
      hillsLight: ["#d19aa1", "#a36871", "#633c44"],
      hillsDark: ["#542932", "#381c23", "#1c1014"],
    },
    __private__: {
      label: "Private",
      desc: "Private bookmarks · auto-locks when the timer ends or your device locks.",
      skyLight: ["#f2effd", "#e4ddfb", "#eee4f8", "#e8eafb"],
      skyDark: ["#171526", "#231c3d", "#181629", "#0f0e1c"],
      sunLight: "#c4b5fd", sunDark: "#a78bfa",
      hillsLight: ["#9488bf", "#665996", "#3d3563"],
      hillsDark: ["#332959", "#221b3d", "#131024"],
    },
    Movies: {
      desc: "Films to watch, rewatch, and remember.",
      skyLight: ["#fff3e6", "#fde2c4", "#f9d5c0", "#f6e7dc"],
      skyDark: ["#2a1a16", "#3d2218", "#1e1620", "#141016"],
      sunLight: "#fdba74", sunDark: "#fb923c",
      hillsLight: ["#d4956a", "#a3634a", "#5c342e"],
      hillsDark: ["#5b3428", "#3a211d", "#1d1213"],
    },
    Series: {
      desc: "Shows in rotation and long-form binges.",
      skyLight: ["#e6f3ff", "#cfe7fb", "#dde9fb", "#e8f2fc"],
      skyDark: ["#112034", "#182d49", "#122238", "#0c1626"],
      sunLight: "#bae6fd", sunDark: "#38bdf8",
      hillsLight: ["#73a8d4", "#4478ab", "#264e7a"],
      hillsDark: ["#1e456e", "#152f4d", "#0c1c30"],
    },
    Anime: {
      desc: "Sakura arcs, comfort rewatches & new seasons.",
      skyLight: ["#fff0f4", "#fde0e8", "#f7dce9", "#eef0fb"],
      skyDark: ["#2b1622", "#3a1d31", "#201729", "#15101d"],
      sunLight: "#fecdd3", sunDark: "#fb7185",
      hillsLight: ["#d88ca8", "#a4587e", "#613554"],
      hillsDark: ["#5c2946", "#3c1c32", "#1e101c"],
    },
    Books: {
      desc: "Reading shelf, highlights & takeaways.",
      skyLight: ["#eafaf5", "#d3f3e8", "#e2f5f0", "#edf7f2"],
      skyDark: ["#102420", "#15332d", "#112523", "#0b1817"],
      sunLight: "#99f6e4", sunDark: "#2dd4bf",
      hillsLight: ["#6fb3a2", "#3d8576", "#23544c"],
      hillsDark: ["#1d4d44", "#143530", "#0b201d"],
    },
    Audio: {
      desc: "Albums, podcasts & deep listens.",
      skyLight: ["#f6efff", "#e9ddfc", "#efe6fb", "#eceaf9"],
      skyDark: ["#211635", "#311e52", "#1d162f", "#130f22"],
      sunLight: "#d8b4fe", sunDark: "#c084fc",
      hillsLight: ["#a685d4", "#7250a8", "#452f72"],
      hillsDark: ["#3f2768", "#291a47", "#160f29"],
    },
    Apps: {
      desc: "Tools, utilities & product ideas worth building.",
      skyLight: ["#ebf3ff", "#dce8fd", "#e6eefc", "#f1f4fc"],
      skyDark: ["#141c30", "#1e2a47", "#151d32", "#0e1424"],
      sunLight: "#a5b4fc", sunDark: "#818cf8",
      hillsLight: ["#7f97cc", "#4e679e", "#2b3e6b"],
      hillsDark: ["#24365e", "#182542", "#0e1629"],
    },
    Videos: {
      desc: "Talks, essays & deep dives saved for later.",
      skyLight: ["#f3efff", "#e5ddfc", "#efe6fb", "#e8eafc"],
      skyDark: ["#1f1733", "#2e1f4d", "#1b162f", "#120f22"],
      sunLight: "#ddd6fe", sunDark: "#a78bfa",
      hillsLight: ["#9e88d4", "#6e55a8", "#433172"],
      hillsDark: ["#3b2968", "#271c47", "#161029"],
    },
    Stories: {
      desc: "Essays, fiction & memorable reads.",
      skyLight: ["#fff3eb", "#fde2cf", "#f9dfd0", "#f6ebe3"],
      skyDark: ["#2a1a12", "#3d2417", "#20171d", "#141015"],
      sunLight: "#fed7aa", sunDark: "#fb923c",
      hillsLight: ["#d49a73", "#a36844", "#5c3926"],
      hillsDark: ["#5b3622", "#3a2217", "#1d120d"],
    },
    Places: {
      desc: "Cafes, spots & destinations worth visiting.",
      skyLight: ["#fef8ec", "#fde9c4", "#e7f3e8", "#f3f6ec"],
      skyDark: ["#241e12", "#342816", "#18241d", "#101614"],
      sunLight: "#fde68a", sunDark: "#f59e0b",
      hillsLight: ["#9eb89a", "#6e8f6d", "#455d47"],
      hillsDark: ["#334a36", "#233326", "#141d17"],
    },
    Links: {
      desc: "References, tools & corners of the web.",
      skyLight: ["#eef1fd", "#dfe5fb", "#eaeafa", "#f2f4fc"],
      skyDark: ["#161b30", "#22294a", "#171c31", "#0f1323"],
      sunLight: "#c7d2fe", sunDark: "#818cf8",
      hillsLight: ["#8c98cc", "#5765a0", "#313b6e"],
      hillsDark: ["#2a3461", "#1a2242", "#0f1428"],
    },
  };

  const STATUS_ORDER = ["wishlisted", "in-progress", "complete", "abandoned", "bookmarked", "booked", "bought", "rented"];
  const STATUS_HEX = {
    wishlisted: "#d97706",
    "in-progress": "#0284c7",
    complete: "#059669",
    abandoned: "#6b7280",
    bookmarked: "#FA003F",
    booked: "#0ea5e9",
    bought: "#0d9488",
    rented: "#ea580c",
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
  const TIME_PROGRESS_TYPES = new Set(["movie", "anime-movie", "video", "audio", "podcast"]);
  const EPISODE_PROGRESS_TYPES = new Set(["series", "anime"]);
  const RENTED_TYPES = new Set(["movie", "anime-movie", "series", "anime", "app-link", "book", "video"]);
  const BOOKED_TYPES = new Set(["movie", "anime-movie", "book", "place"]);
  const BOUGHT_EXCLUDED_TYPES = new Set(["place"]);

  const FOLDER_ORDER = ["Movies", "Series", "Anime", "Books", "Audio", "Apps", "Videos", "Stories", "Places", "Links"];

  const LINK_LABEL_EXACT = {
    "amzn.in": "amazon", "amzn.to": "amazon", "amzn.eu": "amazon", "a.co": "amazon",
    "fkrt.it": "flipkart", "youtu.be": "youtube", "spoti.fi": "spotify", "redd.it": "reddit",
    "podcasts.apple.com": "apple podcasts", "apps.apple.com": "app store",
    "books.apple.com": "apple books", "music.apple.com": "apple music", "tv.apple.com": "apple tv",
    "play.google.com": "google play", "books.google.com": "google books", "books.google.co.in": "google books",
    "primevideo.com": "prime video", "myanimelist.net": "mal", "anilist.co": "anilist",
    "openlibrary.org": "open library", "thestorygraph.com": "storygraph", "disneyplus.com": "disney+",
    "jiohotstar.com": "hotstar", "hotstar.com": "hotstar", "jiocinema.com": "jiocinema",
    "sonyliv.com": "sonyliv", "zee5.com": "zee5", "crunchyroll.com": "crunchyroll",
    "letterboxd.com": "letterboxd", "goodreads.com": "goodreads", "tvmaze.com": "tvmaze",
    "imdb.com": "imdb", "netflix.com": "netflix", "youtube.com": "youtube", "vimeo.com": "vimeo",
    "spotify.com": "spotify", "github.com": "github", "reddit.com": "reddit", "medium.com": "medium",
    "substack.com": "substack", "mubi.com": "mubi", "kobo.com": "kobo", "flipkart.com": "flipkart",
    "maps.app.goo.gl": "google maps", "maps.google.com": "google maps",
    "maps.apple.com": "apple maps", "maps.apple": "apple maps",
  };
  const LINK_PREFIX_MATCH = [
    ["amazon.", "amazon"], ["audible.", "audible"], ["kindle.", "kindle"], ["books.google.", "google books"],
  ];
  const TWO_PART_TLDS = new Set([
    "co.in", "co.uk", "co.jp", "co.nz", "co.za", "com.au", "com.br", "com.sg",
    "org.uk", "net.in", "gov.in", "ac.in", "ac.uk",
  ]);

  const SORT_OPTIONS = [
    { value: "recent", label: "Recent" },
    { value: "status_date", label: "Status Date" },
    { value: "title", label: "Title A–Z" },
    { value: "year", label: "Year" },
    { value: "rating", label: "Rating" },
    { value: "folder", label: "Folder" },
  ];
  const TRASH_SORT_OPTION = { value: "deleted", label: "Recently deleted" };
  const TRASH_RETENTION_DAYS = 30;
  const TRASH_CLEANUP_DAYS = 5;
  const PRIVATE_TIMER_DEFAULT_MS = 100 * 60 * 1000;
  const PRIVATE_TIMER_EXTEND_MS = 30 * 60 * 1000;

  const THEME_ORDER = ["auto", "light", "dark"];
  const mqlDark = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;
  const isHttp = window.location.protocol === "http:" || window.location.protocol === "https:";
  const RECENT_LIMIT = 12;
  const HIGHLIGHT_MIN_RATING = 8.0;

  const state = {
    items: [],
    folderMeta: {},
    browsers: [],
    serverOnline: false,
    undo: { available: false, count: 0, latest: null, redo: { available: false, count: 0, latest: null } },
    folder: "",
    smart: "all", // "all" | "highlight" | "recent" | "private" | "trash"
    statusFilter: "",
    tag: "",
    query: "",
    sort: "recent",
    view: "drive",
    tagsExpanded: false,
    themeMode: "auto",
    columnCount: null,
    hidePrivate: true,
    privateLockDeadlineMs: 0,
    privateLockTotalMs: PRIVATE_TIMER_DEFAULT_MS,
    privateTimerHovered: false,
    optionHeld: false,
    shiftHeld: false,
    privateUnlockEpoch: null,
    scrolledSlim: false,
    editingHeroDesc: false,
    modalItemId: null,
    modalMode: "view",
    modalZoomed: false,
    showAddHistoryForm: false,
    draggingHistoryIdx: null,
    editingHistoryIdx: null,
    showSeasonsEditor: false,
    showPagesEditor: false,
    showTimeEditor: false,
    currentFiltered: [],
    allMatching: [],
    selectableOrder: [],
    selectedIds: new Set(),
    selectedFolders: new Set(),
    lastSelected: null,
    draggingIds: [],
    draggingFolders: [],
    authBusy: false,
  };

  const els = {
    homeBtn: document.getElementById("homeBtn"),
    sbSmart: document.getElementById("sbSmart"),
    sbFolders: document.getElementById("sbFolders"),
    sbFolderCount: document.getElementById("sbFolderCount"),
    sbTagsSection: document.getElementById("sbTagsSection"),
    sbTagCount: document.getElementById("sbTagCount"),
    sbTags: document.getElementById("sbTags"),
    mainScroll: document.getElementById("mainScroll"),
    heroSticky: document.getElementById("heroSticky"),
    hero: document.getElementById("hero"),
    heroSvg: document.getElementById("heroSvg"),
    breadcrumbs: document.getElementById("breadcrumbs"),
    heroDescRow: document.getElementById("heroDescRow"),
    heroDesc: document.getElementById("heroDesc"),
    heroEditBtn: document.getElementById("heroEditBtn"),
    heroDescForm: document.getElementById("heroDescForm"),
    heroDescInput: document.getElementById("heroDescInput"),
    heroDescCancel: document.getElementById("heroDescCancel"),
    statNum: document.getElementById("statNum"),
    statLbl: document.getElementById("statLbl"),
    searchInput: document.getElementById("searchInput"),
    sortWrap: document.getElementById("sortWrap"),
    sortBtn: document.getElementById("sortBtn"),
    sortLbl: document.getElementById("sortLbl"),
    sortMenu: document.getElementById("sortMenu"),
    undoPair: document.getElementById("undoPair"),
    undoBtn: document.getElementById("undoBtn"),
    redoBtn: document.getElementById("redoBtn"),
    trashActions: document.getElementById("trashActions"),
    cleanupTrashBtn: document.getElementById("cleanupTrashBtn"),
    cleanupTrashLbl: document.getElementById("cleanupTrashLbl"),
    emptyTrashBtn: document.getElementById("emptyTrashBtn"),
    heroStat: document.getElementById("heroStat"),
    heroStatBookmarkSvg: document.getElementById("heroStatBookmarkSvg"),
    heroStatTrashSvg: document.getElementById("heroStatTrashSvg"),
    fabDock: document.getElementById("fabDock"),
    privTimerBtn: document.getElementById("privTimerBtn"),
    privTimerArc: document.getElementById("privTimerArc"),
    privTimerTime: document.getElementById("privTimerTime"),
    privTimerMins: document.getElementById("privTimerMins"),
    privTimerSecs: document.getElementById("privTimerSecs"),
    themeToggle: document.getElementById("themeToggle"),
    themeIconAuto: document.getElementById("themeIconAuto"),
    themeIconLight: document.getElementById("themeIconLight"),
    themeIconDark: document.getElementById("themeIconDark"),
    shutdownBtn: document.getElementById("shutdownBtn"),
    colControl: document.getElementById("colControl"),
    colZoomOutBtn: document.getElementById("colZoomOutBtn"),
    colZoomInBtn: document.getElementById("colZoomInBtn"),
    addBtn: document.getElementById("addBtn"),
    statusBar: document.getElementById("statusBar"),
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
    toastStack: document.getElementById("toastStack"),
  };

  function h(tag, attrs = {}, children = []) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === null || v === undefined || v === false) continue;
      if (k === "className") node.className = v;
      else if (k === "dataset") {
        for (const [dk, dv] of Object.entries(v)) node.dataset[dk] = dv;
      } else if (k.startsWith("on") && typeof v === "function") {
        node.addEventListener(k.slice(2).toLowerCase(), v);
      } else if (v === true) node.setAttribute(k, "");
      else node.setAttribute(k, String(v));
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

  function formatLikesIndian(rawCount) {
    const n = Number(rawCount);
    if (!Number.isFinite(n) || n <= 0) return "";
    const trimZero = (val) => val.replace(/\.0$/, "");
    if (n >= 10000000) return `${trimZero((n / 10000000).toFixed(1))}Cr`;
    if (n >= 100000) return `${trimZero((n / 100000).toFixed(1))}L`;
    if (n >= 1000) return `${trimZero((n / 1000).toFixed(1))}T`;
    return String(Math.round(n));
  }

  function thumbsUpIcon(size = 11) {
    return svgIcon(
      [
        "M7 10v12",
        "M15 5.88 14 10h5.83a2 2 0 0 1 1.92 2.56l-2.33 8A2 2 0 0 1 17.5 22H4a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2h2.76a2 2 0 0 0 1.79-1.11L12 2a3.13 3.13 0 0 1 3 3.88Z",
      ],
      size,
      "none",
      2.1
    );
  }

  function svgIcon(paths, size = 14, fill = "none", strokeWidth = 1.95) {
    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(ns, "svg");
    svg.setAttribute("width", String(size));
    svg.setAttribute("height", String(size));
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("fill", fill);
    svg.setAttribute("stroke", "currentColor");
    svg.setAttribute("stroke-width", String(strokeWidth));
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

  function isGoogleMapsUrlParts(host, path) {
    if (host === "maps.app.goo.gl") return true;
    if (host === "goo.gl" && path.startsWith("/maps")) return true;
    if (host.startsWith("maps.google.")) return true;
    if (/^(?:maps\.)?google\.(?:com|[a-z]{2}|co\.[a-z]{2}|com\.[a-z]{2})$/.test(host) && (path === "/maps" || path.startsWith("/maps/"))) return true;
    return false;
  }

  function isAppleMapsUrlParts(host) {
    return host === "maps.apple.com" || host === "maps.apple" || host.endsWith(".maps.apple.com");
  }

  function deriveLinkLabel(url) {
    if (!url) return "link";
    try {
      const parsed = new URL(url.trim());
      let host = parsed.hostname.toLowerCase().replace(/\.$/, "");
      for (const pfx of ["www.", "m.", "en.", "mobile."]) {
        if (host.startsWith(pfx)) host = host.slice(pfx.length);
      }
      const path = (parsed.pathname || "").toLowerCase();
      if (isGoogleMapsUrlParts(host, path)) return "google maps";
      if (isAppleMapsUrlParts(host)) return "apple maps";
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

  // ---- Roman numeral & Duration & Progress helpers ----

  function intToRoman(num) {
    const n = Math.floor(Number(num));
    if (!Number.isFinite(n) || n <= 0 || n > 3999) return String(num || "");
    const table = [
      [1000, "m"], [900, "cm"], [500, "d"], [400, "cd"],
      [100, "c"], [90, "xc"], [50, "l"], [40, "xl"],
      [10, "x"], [9, "ix"], [5, "v"], [4, "iv"], [1, "i"],
    ];
    let rem = n;
    let out = "";
    for (const [val, sym] of table) {
      while (rem >= val) {
        out += sym;
        rem -= val;
      }
    }
    return out;
  }

  function parseRomanOrInt(raw, { allowZero = true } = {}) {
    if (raw === null || raw === undefined) return null;
    const s = String(raw).trim().toLowerCase();
    if (!s) return null;
    if (/^\d+$/.test(s)) {
      const n = parseInt(s, 10);
      if (n < 0 || (!allowZero && n === 0)) return NaN;
      return n;
    }
    if (!/^m{0,3}(cm|cd|d?c{0,3})(xc|xl|l?x{0,3})(ix|iv|v?i{0,3})$/.test(s)) return NaN;
    const vals = { i: 1, v: 5, x: 10, l: 50, c: 100, d: 500, m: 1000 };
    let total = 0;
    let prev = 0;
    for (let i = s.length - 1; i >= 0; i--) {
      const v = vals[s[i]];
      if (v < prev) total -= v;
      else { total += v; prev = v; }
    }
    return total > 0 && total <= 3999 ? total : NaN;
  }

  function formatSecondsClock(secs, { forceHours = false } = {}) {
    const s = Math.max(0, Math.round(Number(secs) || 0));
    const hrs = Math.floor(s / 3600);
    const mins = Math.floor((s % 3600) / 60);
    const rem = s % 60;
    if (hrs > 0 || forceHours) {
      return `${hrs}:${String(mins).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
    }
    return `${mins}:${String(rem).padStart(2, "0")}`;
  }

  function parseDurationInput(raw) {
    const s = String(raw ?? "").trim();
    if (!s) return null;
    if (/^\d+$/.test(s)) return parseInt(s, 10);
    const mClock = s.match(/^(\d{1,3}):(\d{1,2})(?::(\d{1,2}))?$/);
    if (mClock) {
      const a = parseInt(mClock[1], 10);
      const b = parseInt(mClock[2], 10);
      const c = mClock[3] !== undefined ? parseInt(mClock[3], 10) : null;
      return c !== null ? a * 3600 + b * 60 + c : a * 60 + b;
    }
    const low = s.toLowerCase();
    const hm = low.match(/(\d+)\s*(?:h|hr|hrs|hour|hours)\b/);
    const mm = low.match(/(\d+)\s*(?:m|min|mins|minute|minutes)\b/);
    const sm = low.match(/(\d+)\s*(?:s|sec|secs|second|seconds)\b/);
    if (hm || mm || sm) {
      return (hm ? parseInt(hm[1], 10) * 3600 : 0) +
        (mm ? parseInt(mm[1], 10) * 60 : 0) +
        (sm ? parseInt(sm[1], 10) : 0);
    }
    return NaN;
  }

  function progressKindForType(itemType) {
    if (TIME_PROGRESS_TYPES.has(itemType)) return "time";
    if (EPISODE_PROGRESS_TYPES.has(itemType)) return "episodes";
    if (itemType === "book") return "pages";
    return null;
  }

  function isCompleteStatus(item) {
    const st = normalizeStatusKey(item && item.status);
    return st === "complete" || st === "bookmarked";
  }

  function getSeasonProgress(s, curS, curE, isComplete = false) {
    const total = s && s.episodes ? Number(s.episodes) : null;
    const isCur = s && curS !== null && curS !== undefined && Number(s.season) === Number(curS);
    if (isComplete) {
      const watched = total && total > 0 ? total : Math.max(0, Number(s && s.watched_episodes) || 0);
      return { watched, total, done: true, partial: false };
    }
    let watched = 0;
    if (s && s.watched_episodes !== null && s.watched_episodes !== undefined) {
      watched = Math.max(0, Number(s.watched_episodes) || 0);
    } else if (s && s.completed && total) {
      watched = total;
    } else if (isCur && curE !== null && curE !== undefined) {
      watched = Math.max(0, Number(curE) || 0);
    }
    if (total && watched > total) watched = total;
    const done = Boolean(s && s.completed) || Boolean(total && total > 0 && watched >= total);
    const partial = !done && watched > 0;
    return { watched, total, done, partial };
  }

  function getProgressDisplay(item) {
    const p = item && item.progress;
    const isComplete = isCompleteStatus(item);
    if (!p || typeof p !== "object") {
      if (isComplete && progressKindForType(item && item.type)) {
        return { kind: progressKindForType(item.type), label: "Completed", pct: 100, hasTotal: true };
      }
      return null;
    }
    const kind = p.kind || progressKindForType(item.type);

    if (kind === "time") {
      const cur = p.current_seconds;
      const tot = p.total_seconds;
      if (isComplete) {
        if (tot && tot > 0) {
          const forceH = tot >= 3600;
          const t = formatSecondsClock(tot, { forceHours: forceH });
          return { kind: "time", label: `${t} / ${t}`, pct: 100, hasTotal: true };
        }
        return { kind: "time", label: "Completed", pct: 100, hasTotal: true };
      }
      if (cur === null || cur === undefined || cur <= 0) return null;
      const forceH = (tot && tot >= 3600) || cur >= 3600;
      const label = tot && tot > 0
        ? `${formatSecondsClock(cur, { forceHours: forceH })} / ${formatSecondsClock(tot, { forceHours: forceH })}`
        : formatSecondsClock(cur, { forceHours: forceH });
      const pct = tot && tot > 0 ? Math.min(100, Math.max(0, (cur / tot) * 100)) : 0;
      return { kind: "time", label, pct, hasTotal: Boolean(tot && tot > 0) };
    }

    if (kind === "episodes") {
      const seasons = Array.isArray(p.seasons) ? [...p.seasons].sort((a, b) => a.season - b.season) : [];
      const curS = p.current_season || (seasons[0]?.season || 1);
      const curE = p.current_episode;
      const stats = seasons.map((s) => ({ s, ...getSeasonProgress(s, curS, curE, isComplete) }));
      const totalAcrossAll = stats.reduce((acc, x) => acc + (x.total || 0), 0);
      const watchedTotal = stats.reduce((acc, x) => acc + x.watched, 0);
      const completedSeasons = stats.filter((x) => x.done).length;
      if (isComplete) {
        if (seasons.length > 1) {
          const label = totalAcrossAll > 0
            ? `${completedSeasons}/${seasons.length} seasons · ${watchedTotal} / ${totalAcrossAll} ✓`
            : `${completedSeasons}/${seasons.length} seasons ✓`;
          return { kind: "episodes", label, pct: 100, hasTotal: true };
        }
        if (seasons.length === 1 && totalAcrossAll > 0) {
          return { kind: "episodes", label: `S${seasons[0].season} · ${watchedTotal} / ${totalAcrossAll} ✓`, pct: 100, hasTotal: true };
        }
        return { kind: "episodes", label: "Completed", pct: 100, hasTotal: true };
      }
      const anyProgress = watchedTotal > 0 || completedSeasons > 0 || (curE !== null && curE !== undefined && curE > 0);
      if (!anyProgress && (curE === null || curE === undefined || curE <= 0) && curS <= 1) return null;

      const activeStat = stats.find((x) => Number(x.s.season) === Number(curS));
      const epVal = activeStat ? activeStat.watched : Math.max(0, Number(curE) || 0);
      const total = activeStat ? activeStat.total : null;
      const activeDone = activeStat ? activeStat.done : false;

      let label;
      let pct = 0;
      let hasTotal = false;
      if (seasons.length > 1 && epVal === 0 && !activeDone && (watchedTotal > 0 || completedSeasons > 0)) {
        label = totalAcrossAll > 0
          ? `${completedSeasons}/${seasons.length} seasons · ${watchedTotal} / ${totalAcrossAll} eps`
          : `${completedSeasons}/${seasons.length} seasons watched`;
        pct = totalAcrossAll > 0
          ? Math.min(100, Math.max(0, (watchedTotal / totalAcrossAll) * 100))
          : (completedSeasons / seasons.length) * 100;
        hasTotal = true;
      } else if (total && total > 0) {
        label = activeDone
          ? `S${curS} · ${epVal} / ${total} ✓`
          : `S${curS} · ${epVal} / ${total} episodes`;
        pct = Math.min(100, Math.max(0, (epVal / total) * 100));
        hasTotal = true;
      } else if (activeDone) {
        label = `S${curS} · Watched ✓`;
        pct = 100;
        hasTotal = true;
      } else {
        label = `S${curS} · ${epVal} ep${epVal === 1 ? "" : "s"}`;
      }
      return { kind: "episodes", label, pct, hasTotal };
    }

    if (kind === "pages") {
      const curPref = p.current_preface;
      const totPref = p.total_preface;
      const curPage = p.current_page;
      const totPage = p.total_pages;
      if (isComplete) {
        const label = totPage && totPage > 0 ? `p. ${totPage} / ${totPage}` : "Completed";
        return { kind: "pages", label, pct: 100, hasTotal: true };
      }
      const hasPrefLogged = curPref !== null && curPref !== undefined && curPref > 0;
      const hasPageLogged = curPage !== null && curPage !== undefined && curPage > 0;
      if (!hasPrefLogged && !hasPageLogged) return null;

      const prefStr = hasPrefLogged
        ? (totPref ? `${intToRoman(curPref)} / ${intToRoman(totPref)}` : intToRoman(curPref))
        : "";
      const pageStr = hasPageLogged
        ? (totPage ? `p. ${curPage} / ${totPage}` : `p. ${curPage}`)
        : "";

      const combinedTot = (Number(totPref) || 0) + (Number(totPage) || 0);
      let combinedCur = 0;
      if (hasPageLogged) {
        const effPref = hasPrefLogged ? Number(curPref) : (Number(totPref) || 0);
        combinedCur = effPref + Number(curPage);
      } else if (hasPrefLogged) {
        combinedCur = Number(curPref);
      }

      let label = "";
      if (hasPrefLogged && !hasPageLogged) {
        label = totPage ? `preface ${prefStr}` : `preface ${prefStr}`;
      } else if (hasPrefLogged && hasPageLogged && totPref && curPref < totPref) {
        label = `${intToRoman(curPref)}/${intToRoman(totPref)} · ${pageStr}`;
      } else {
        label = pageStr || prefStr;
      }

      const pct = combinedTot > 0 ? Math.min(100, Math.max(0, (combinedCur / combinedTot) * 100)) : 0;
      return { kind: "pages", label, pct, hasTotal: combinedTot > 0 };
    }

    return null;
  }

  function normalizeStatusKey(raw) {
    const k = String(raw || "").toLowerCase();
    if (STATUS_ORDER.includes(k)) return k;
    if (["watched", "read", "listened", "used", "built", "done", "visited"].includes(k)) return "complete";
    if (["watching", "reading", "listening", "testing", "building", "visiting"].includes(k)) return "in-progress";
    if (["wishlist", "to-build", "to-watch", "to-read", "to-listen", "to-try", "to-visit"].includes(k)) return "wishlisted";
    if (["dropped", "dnf", "quit"].includes(k)) return "abandoned";
    if (["rewatch", "saved", "bookmark"].includes(k)) return "bookmarked";
    return "wishlisted";
  }

  function statusesForType(itemType, currentStatus = "") {
    const list = STATUS_ORDER.filter((st) => {
      if (st === "rented") return RENTED_TYPES.has(itemType);
      if (st === "booked") return BOOKED_TYPES.has(itemType);
      if (st === "bought") return !BOUGHT_EXCLUDED_TYPES.has(itemType);
      return true;
    });
    if (currentStatus && !list.includes(currentStatus) && STATUS_ORDER.includes(currentStatus)) {
      if (!(itemType === "place" && currentStatus === "rented")) {
        list.push(currentStatus);
      }
    }
    return list;
  }

  function statusLabel(status, itemType = "link") {
    const canon = normalizeStatusKey(status);
    const isAppLink = itemType === "app-link";
    if (canon === "bookmarked") return "Bookmarked";
    if (canon === "abandoned") return "Abandoned";
    if (canon === "booked") return itemType === "book" ? "Ordered" : "Booked";
    if (canon === "bought") return "Bought";
    if (canon === "rented") {
      if (itemType === "place") return "Booked";
      if (isAppLink) return "Subscribed";
      if (itemType === "book" || itemType === "video") return "Borrowed";
      return "Rented";
    }
    if (canon === "complete") {
      if (itemType === "place") return "Visited";
      if (VIDEO_TYPES.has(itemType)) return "Watched";
      if (BOOK_TYPES.has(itemType)) return "Read";
      if (AUDIO_TYPES.has(itemType)) return "Listened";
      if (itemType === "app") return "Built";
      if (isAppLink) return "Used";
      return "Complete";
    }
    if (canon === "in-progress") {
      if (itemType === "place") return "Visiting";
      if (VIDEO_TYPES.has(itemType)) return "Watching";
      if (BOOK_TYPES.has(itemType)) return "Reading";
      if (AUDIO_TYPES.has(itemType)) return "Listening";
      if (itemType === "app") return "Building";
      if (isAppLink) return "Testing";
      return "In-progress";
    }
    if (itemType === "place") return "To Visit";
    if (VIDEO_TYPES.has(itemType)) return "To Watch";
    if (BOOK_TYPES.has(itemType)) return "To Read";
    if (AUDIO_TYPES.has(itemType)) return "To Listen";
    if (itemType === "app") return "To Build";
    if (isAppLink) return "To Try";
    return "Wishlisted";
  }

  function todayInputDate() {
    const d = new Date();
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  }

  function toInputDate(iso) {
    if (!iso) return todayInputDate();
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return todayInputDate();
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  }

  function formatDate(iso, short = false) {
    if (!iso) return "";
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return "";
    if (short) {
      return d.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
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
    setTimeout(() => t.remove(), isError ? 5200 : 3200);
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
    const origClick = extra.onClick;
    props.onClick = async (e) => {
      e.stopPropagation();
      if (origClick) origClick(e);
      if (chosen && state.serverOnline) {
        e.preventDefault();
        const bLabel = browserLabel(chosen);
        const { data } = await api("/api/open-link", {
          method: "POST",
          body: { url: href, browser: chosen },
        });
        if (!data || !data.ok) {
          showToast((data && data.error) || `Could not open link in ${bLabel}`, true);
        }
      }
    };
    if (chosen) {
      const bLabel = browserLabel(chosen);
      props.title = props.title ? `${props.title} (opens in ${bLabel})` : `${href} (opens in ${bLabel})`;
    }
    return props;
  }

  function isInFolder(itemFolder, prefix) {
    if (!prefix) return true;
    return itemFolder === prefix || itemFolder.startsWith(prefix + "/");
  }

  function rootFolderOf(folderPath) {
    return (folderPath || "").split("/").filter(Boolean)[0] || "";
  }

  function folderStyleFor(folderPath) {
    const root = rootFolderOf(folderPath);
    const dark = document.documentElement.getAttribute("data-theme") === "dark";
    const s = FOLDER_STYLE[root] || { fg: "#64748b", bgLight: "#e2e8f0", bgDark: "rgba(100,116,139,0.22)" };
    return { fg: s.fg, bg: dark ? s.bgDark : s.bgLight };
  }

  function folderColor(folderPath) {
    return folderStyleFor(folderPath).fg;
  }

  function addedMs(item) {
    const raw = item.added_at || item.updated_at || "";
    const ms = raw ? Date.parse(raw) : 0;
    return Number.isFinite(ms) ? ms : 0;
  }

  function lastUpdatedMs(item) {
    const raw = item.updated_at || item.added_at || "";
    const ms = raw ? Date.parse(raw) : 0;
    return Number.isFinite(ms) ? ms : 0;
  }

  function isTrashed(item) {
    return Boolean(item && String(item.trashed_at || "").trim());
  }

  function inTrashView() {
    return state.smart === "trash";
  }

  function inPrivateView() {
    return state.smart === "private" && !state.hidePrivate;
  }

  function deletedMs(item) {
    const raw = item?.trashed_at || "";
    const ms = raw ? Date.parse(raw) : 0;
    return Number.isFinite(ms) ? ms : 0;
  }

  function trashDaysRemaining(item) {
    const ms = deletedMs(item);
    if (!ms) return TRASH_RETENTION_DAYS;
    const elapsedDays = (Date.now() - ms) / 86400000;
    return Math.max(0, Math.ceil(TRASH_RETENTION_DAYS - elapsedDays));
  }

  function getSortOptions() {
    return inTrashView() ? [TRASH_SORT_OPTION, ...SORT_OPTIONS] : SORT_OPTIONS;
  }

  function sortItems(list) {
    const sorted = [...list];
    sorted.sort((a, b) => {
      switch (state.sort) {
        case "deleted":
          return deletedMs(b) - deletedMs(a) || (a.title || "").localeCompare(b.title || "");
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

  function getActiveItems() {
    return state.items.filter((it) => !isTrashed(it) && (!state.hidePrivate || !it.nsfw));
  }

  function getActivePrivateItems() {
    return state.items.filter((it) => !isTrashed(it) && Boolean(it.nsfw));
  }

  function getTrashItems() {
    return state.items.filter((it) => isTrashed(it) && (!state.hidePrivate || !it.nsfw));
  }

  function getVisibleItems() {
    if (inTrashView()) return getTrashItems();
    if (inPrivateView()) return getActivePrivateItems();
    return getActiveItems();
  }

  function getHighlightItems(pool) {
    return pool.filter((it) => it.rating !== null && it.rating !== undefined && Number(it.rating) >= HIGHLIGHT_MIN_RATING);
  }

  function getRecentIds(pool) {
    return new Set(
      [...pool]
        .sort((a, b) => addedMs(b) - addedMs(a) || (a.title || "").localeCompare(b.title || ""))
        .slice(0, RECENT_LIMIT)
        .map((it) => it.id)
    );
  }

  function getScopeItems() {
    const base = getVisibleItems();
    if (inTrashView() || inPrivateView()) {
      return state.folder ? base.filter((it) => isInFolder(it.folder, state.folder)) : base;
    }
    if (state.folder) return base.filter((it) => isInFolder(it.folder, state.folder));
    if (state.smart === "highlight") return getHighlightItems(base);
    if (state.smart === "recent") {
      const recentIds = getRecentIds(base);
      return base.filter((it) => recentIds.has(it.id));
    }
    return base;
  }

  function hasActiveFilter() {
    return Boolean(state.statusFilter || state.tag || state.query.trim());
  }

  function matchesFilters(it, { ignoreStatus = false, ignoreTag = false } = {}) {
    if (!ignoreStatus && state.statusFilter && normalizeStatusKey(it.status) !== state.statusFilter) return false;
    if (!ignoreTag && state.tag && !(it.tags || []).some((t) => t.toLowerCase() === state.tag.toLowerCase())) return false;
    const q = state.query.trim().toLowerCase();
    if (q) {
      const hay = [
        it.title, it.folder, it.type, it.status, statusLabel(it.status, it.type),
        it.meta, it.summary, it.notes, it.domain, it.url,
        it.year ? String(it.year) : "",
        ...(it.tags || []),
      ].join(" ").toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  }

  function getFilteredItems({ ignoreStatus = false, ignoreTag = false } = {}) {
    const list = getScopeItems().filter((it) => matchesFilters(it, { ignoreStatus, ignoreTag }));
    return sortItems(list);
  }

  function inferUniformType(items) {
    if (items.length === 0) return null;
    const types = new Set(items.map((it) => it.type));
    if (types.size === 1) return items[0].type;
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
      result.push({
        label: labelParts.join(" / "),
        fullPath: targetPath,
        count: entry.items.length,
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

  function selectFolder(path, { keepFilters = true, stayInTrash = false, stayInPrivate = false } = {}) {
    const wasTrash = inTrashView();
    state.folder = path;
    state.smart = stayInTrash ? "trash" : (stayInPrivate && !state.hidePrivate ? "private" : "all");
    if (wasTrash && !stayInTrash && state.sort === "deleted") {
      state.sort = "recent";
    }
    state.editingHeroDesc = false;
    if (!keepFilters) {
      state.statusFilter = "";
      state.tag = "";
      state.query = "";
      if (els.searchInput) els.searchInput.value = "";
    }
    state.tagsExpanded = false;
    clearSelection({ silent: true });
    render();
    if (els.mainScroll) els.mainScroll.scrollTo({ top: 0, behavior: "instant" });
    if (document.activeElement && document.activeElement !== document.body && typeof document.activeElement.blur === "function") {
      document.activeElement.blur();
    }
  }

  function selectSmart(smartKey) {
    if (smartKey === "private" && state.hidePrivate) {
      handlePrivateFolderClick();
      return;
    }
    const wasTrash = inTrashView();
    state.folder = "";
    state.smart = smartKey;
    if (smartKey === "trash") {
      state.sort = "deleted";
    } else if (wasTrash && state.sort === "deleted") {
      state.sort = "recent";
    }
    state.editingHeroDesc = false;
    state.tagsExpanded = false;
    clearSelection({ silent: true });
    render();
    if (els.mainScroll) els.mainScroll.scrollTo({ top: 0, behavior: "instant" });
  }

  function buildSelectionPill() {
    const isTrash = inTrashView();
    return h("span", { className: "selection-pill" }, [
      h("strong", {}, `${formatSelectionLabel(state.selectedIds.size, state.selectedFolders.size)} selected`),
      isTrash ? " · drag onto Home or a folder to restore" : " · drag onto a folder, status, or trash",
      h("button", {
        className: "selection-clear-x",
        type: "button",
        title: "Clear selection",
        "aria-label": "Clear selection",
        onClick: () => clearSelection(),
      }, svgIcon(["M18 6L6 18M6 6l12 12"], 12)),
    ]);
  }

  function syncSelectionUI() {
    const selCount = state.selectedIds.size + state.selectedFolders.size;
    document.body.classList.toggle("has-selection", selCount > 0);

    document.querySelectorAll("[data-item-id]").forEach((el) => {
      el.classList.toggle("is-selected", state.selectedIds.has(el.dataset.itemId));
    });
    const inTrash = inTrashView();
    document.querySelectorAll("[data-folder-path]").forEach((el) => {
      const fp = el.dataset.folderPath;
      const inSidebar = els.sbFolders && els.sbFolders.contains(el);
      const selected = inSidebar && inTrash ? false : state.selectedFolders.has(fp);
      el.classList.toggle("is-selected", selected);
    });

    if (els.activeFilters) {
      const existing = els.activeFilters.querySelector(".selection-pill");
      if (selCount > 0) {
        const pill = buildSelectionPill();
        if (existing) existing.replaceWith(pill);
        else els.activeFilters.prepend(pill);
      } else if (existing) {
        existing.remove();
      }
      els.activeFilters.hidden = !(hasActiveFilter() || selCount > 0);
    }
  }

  function clearSelection({ silent = false } = {}) {
    state.selectedIds.clear();
    state.selectedFolders.clear();
    state.lastSelected = null;
    if (!silent) syncSelectionUI();
  }

  function getSelectableEntries(scopeEl) {
    if (scopeEl === els.sbFolders && els.sbFolders) {
      const entries = [];
      els.sbFolders.querySelectorAll("[data-folder-path]").forEach((el) => {
        if (el.dataset.folderPath) entries.push({ kind: "folder", key: el.dataset.folderPath });
      });
      return entries;
    }
    return state.selectableOrder || [];
  }

  function addEntryToSelection(entry) {
    if (entry.kind === "folder") state.selectedFolders.add(entry.key);
    else state.selectedIds.add(entry.key);
  }

  function toggleSelection(kind, key, { range = false, scopeEl = null } = {}) {
    if (!state.serverOnline || !key) return;
    if (range && state.lastSelected) {
      const entries = getSelectableEntries(scopeEl);
      const a = entries.findIndex((it) => it.kind === state.lastSelected.kind && it.key === state.lastSelected.key);
      const b = entries.findIndex((it) => it.kind === kind && it.key === key);
      if (a !== -1 && b !== -1) {
        const [start, end] = a < b ? [a, b] : [b, a];
        for (let i = start; i <= end; i++) addEntryToSelection(entries[i]);
        state.lastSelected = { kind, key };
        syncSelectionUI();
        return;
      }
    }
    const set = kind === "folder" ? state.selectedFolders : state.selectedIds;
    if (set.has(key)) set.delete(key);
    else set.add(key);
    state.lastSelected = { kind, key };
    syncSelectionUI();
  }

  function toggleItemSelection(itemId, opts = {}) {
    toggleSelection("item", itemId, opts);
  }

  function toggleFolderSelection(folderPath, opts = {}) {
    toggleSelection("folder", folderPath, opts);
  }

  function formatSelectionLabel(itemCount, folderCount) {
    const parts = [];
    if (folderCount > 0) parts.push(`${folderCount} folder${folderCount === 1 ? "" : "s"}`);
    if (itemCount > 0) parts.push(`${itemCount} item${itemCount === 1 ? "" : "s"}`);
    return parts.join(", ");
  }

  function hasDraggedPayload(e) {
    return (
      state.draggingIds.length > 0 ||
      state.draggingFolders.length > 0 ||
      Boolean(e.dataTransfer?.types?.includes("application/x-bookmarks-items")) ||
      Boolean(e.dataTransfer?.types?.includes("application/x-bookmarks-folders"))
    );
  }

  function createDragGhost(label) {
    const text = typeof label === "number" ? `${label} item${label === 1 ? "" : "s"}` : String(label);
    const ghost = h("div", { className: "drag-ghost" }, text);
    document.body.appendChild(ghost);
    return ghost;
  }

  function onItemDragStart(e, itemId) {
    if (!state.serverOnline) {
      e.preventDefault();
      return;
    }
    const isSelected = state.selectedIds.has(itemId) && state.selectedIds.size > 0;
    const ids = isSelected ? Array.from(state.selectedIds) : [itemId];
    const folders = isSelected ? Array.from(state.selectedFolders) : [];
    state.draggingIds = ids;
    state.draggingFolders = folders;
    e.dataTransfer.effectAllowed = "move";
    try {
      e.dataTransfer.setData("application/x-bookmarks-items", JSON.stringify(ids));
      if (folders.length > 0) {
        e.dataTransfer.setData("application/x-bookmarks-folders", JSON.stringify(folders));
      }
      e.dataTransfer.setData("text/plain", [...folders, ...ids].join(","));
    } catch {}
    if (ids.length + folders.length > 1 && e.dataTransfer.setDragImage) {
      const ghost = createDragGhost(formatSelectionLabel(ids.length, folders.length));
      e.dataTransfer.setDragImage(ghost, 20, 16);
      setTimeout(() => ghost.remove(), 0);
    }
    els.statusBar.classList.add("drag-active");
    document.body.classList.add("has-dragging");
    document.querySelectorAll("[data-item-id]").forEach((el) => {
      if (ids.includes(el.dataset.itemId)) el.classList.add("is-dragging");
    });
    document.querySelectorAll("[data-folder-path]").forEach((el) => {
      if (folders.includes(el.dataset.folderPath)) el.classList.add("is-dragging");
    });
  }

  function onFolderDragStart(e, folderPath) {
    if (!state.serverOnline || !folderPath) {
      e.preventDefault();
      return;
    }
    const isSelected = state.selectedFolders.has(folderPath) && state.selectedFolders.size > 0;
    const folders = isSelected ? Array.from(state.selectedFolders) : [folderPath];
    const ids = isSelected ? Array.from(state.selectedIds) : [];
    state.draggingFolders = folders;
    state.draggingIds = ids;
    e.dataTransfer.effectAllowed = "move";
    try {
      e.dataTransfer.setData("application/x-bookmarks-folders", JSON.stringify(folders));
      if (ids.length > 0) {
        e.dataTransfer.setData("application/x-bookmarks-items", JSON.stringify(ids));
      }
      e.dataTransfer.setData("text/plain", [...folders, ...ids].join(","));
    } catch {}
    if (folders.length + ids.length > 1 && e.dataTransfer.setDragImage) {
      const ghost = createDragGhost(formatSelectionLabel(ids.length, folders.length));
      e.dataTransfer.setDragImage(ghost, 20, 16);
      setTimeout(() => ghost.remove(), 0);
    } else if (e.dataTransfer.setDragImage) {
      const ghost = createDragGhost(folderPath.split("/").pop() || folderPath);
      e.dataTransfer.setDragImage(ghost, 20, 16);
      setTimeout(() => ghost.remove(), 0);
    }
    els.statusBar.classList.add("drag-active");
    document.body.classList.add("has-dragging");
    document.querySelectorAll("[data-folder-path]").forEach((el) => {
      if (folders.includes(el.dataset.folderPath)) el.classList.add("is-dragging");
    });
    document.querySelectorAll("[data-item-id]").forEach((el) => {
      if (ids.includes(el.dataset.itemId)) el.classList.add("is-dragging");
    });
  }

  function onItemDragEnd() {
    state.draggingIds = [];
    state.draggingFolders = [];
    els.statusBar.classList.remove("drag-active");
    document.body.classList.remove("has-dragging");
    document.querySelectorAll(".drop-target").forEach((el) => el.classList.remove("drop-target"));
    document.querySelectorAll(".is-dragging").forEach((el) => el.classList.remove("is-dragging"));
  }

  function parseDraggedPayload(e) {
    let ids = [];
    let folders = [];
    try {
      const rawItems = e.dataTransfer?.getData("application/x-bookmarks-items");
      if (rawItems) ids = JSON.parse(rawItems);
    } catch {}
    try {
      const rawFolders = e.dataTransfer?.getData("application/x-bookmarks-folders");
      if (rawFolders) folders = JSON.parse(rawFolders);
    } catch {}
    if ((!Array.isArray(ids) || ids.length === 0) && state.draggingIds.length > 0) ids = [...state.draggingIds];
    if ((!Array.isArray(folders) || folders.length === 0) && state.draggingFolders.length > 0) folders = [...state.draggingFolders];
    return {
      ids: Array.isArray(ids) ? ids.filter(Boolean) : [],
      folders: Array.isArray(folders) ? folders.filter(Boolean) : [],
    };
  }

  function parseDraggedIds(e) {
    return parseDraggedPayload(e).ids;
  }

  async function bulkRemoveItems(ids, folders = []) {
    if (!state.serverOnline) return;
    const itemIds = Array.isArray(ids) ? ids.filter(Boolean) : [];
    const folderPaths = Array.isArray(folders) ? folders.filter(Boolean) : [];
    if (itemIds.length === 0 && folderPaths.length === 0) return;
    const { data } = await api("/api/bulk", { method: "POST", body: { action: "remove", ids: itemIds, folders: folderPaths } });
    if (data.ok) {
      const removed = data.removed || [];
      if (data.undo) state.undo = data.undo;
      clearSelection({ silent: true });
      if (removed.length > 0) {
        showToast(
          removed.length === 1
            ? `Permanently deleted "${removed[0].title}" · Undo to restore`
            : `Permanently deleted ${removed.length} items · Undo to restore`
        );
      }
      await reloadCatalog();
    } else {
      showToast(data.error || "Could not delete item(s)", true);
    }
  }

  async function bulkTrashItems(ids, folders = []) {
    if (!state.serverOnline) return;
    const itemIds = Array.isArray(ids) ? ids.filter(Boolean) : [];
    const folderPaths = Array.isArray(folders) ? folders.filter(Boolean) : [];
    if (itemIds.length === 0 && folderPaths.length === 0) return;
    const { data } = await api("/api/bulk", { method: "POST", body: { action: "trash", ids: itemIds, folders: folderPaths } });
    if (data.ok) {
      const trashed = data.trashed || [];
      if (data.undo) state.undo = data.undo;
      clearSelection({ silent: true });
      if (trashed.length > 0) {
        showToast(
          trashed.length === 1
            ? `Moved "${trashed[0].title}" to Trash · Undo to restore`
            : `Moved ${trashed.length} items to Trash · Undo to restore`
        );
      }
      await reloadCatalog();
    } else {
      showToast(data.error || "Could not move item(s) to Trash", true);
    }
  }

  async function bulkRestoreItems(ids, folders = [], toFolder = null) {
    if (!state.serverOnline) return;
    const itemIds = Array.isArray(ids) ? ids.filter(Boolean) : [];
    const folderPaths = Array.isArray(folders) ? folders.filter(Boolean) : [];
    if (itemIds.length === 0 && folderPaths.length === 0) return;
    const body = { action: "restore", ids: itemIds, folders: folderPaths };
    if (toFolder) body.folder = toFolder;
    const { data } = await api("/api/bulk", { method: "POST", body });
    if (data.ok) {
      const restored = data.restored || [];
      if (data.undo) state.undo = data.undo;
      clearSelection({ silent: true });
      if (restored.length > 0) {
        const destText = toFolder ? ` to ${toFolder}` : "";
        showToast(
          restored.length === 1
            ? `Restored "${restored[0].title}"${destText}`
            : `Restored ${restored.length} items${destText}`
        );
      }
      await reloadCatalog();
    } else {
      showToast(data.error || "Could not restore item(s)", true);
    }
  }

  async function handleCleanupTrash() {
    if (!state.serverOnline) return;
    const selIds = Array.from(state.selectedIds);
    const selFolders = Array.from(state.selectedFolders);
    const hasSel = selIds.length > 0 || selFolders.length > 0;
    if (hasSel) {
      const label = formatSelectionLabel(selIds.length, selFolders.length);
      if (!window.confirm(`Permanently delete ${label} from Trash? (You can undo immediately after.)`)) return;
    } else {
      const cutoffMs = Date.now() - TRASH_CLEANUP_DAYS * 86400000;
      const oldCount = getTrashItems().filter((it) => {
        const ms = deletedMs(it);
        return ms > 0 && ms <= cutoffMs;
      }).length;
      if (oldCount === 0) {
        showToast(`No items older than ${TRASH_CLEANUP_DAYS} days to clean up`);
        return;
      }
      if (!window.confirm(`Permanently delete ${oldCount} item${oldCount === 1 ? "" : "s"} older than ${TRASH_CLEANUP_DAYS} days? (You can undo immediately after.)`)) return;
    }
    const body = hasSel ? { ids: selIds, folders: selFolders } : { days: TRASH_CLEANUP_DAYS };
    const { data } = await api("/api/trash/cleanup", { method: "POST", body });
    if (data && data.ok) {
      const removed = data.removed || [];
      if (data.undo) state.undo = data.undo;
      clearSelection({ silent: true });
      if (removed.length === 0) {
        showToast(`No items older than ${TRASH_CLEANUP_DAYS} days to clean up`);
      } else {
        showToast(
          removed.length === 1
            ? `Permanently deleted "${removed[0].title}" · Undo to restore`
            : `Cleaned up ${removed.length} items · Undo to restore`
        );
      }
      await reloadCatalog();
    } else {
      showToast((data && data.error) || "Could not clean up trash", true);
    }
  }

  async function handleEmptyTrash() {
    if (!state.serverOnline) return;
    const total = state.items.filter((it) => isTrashed(it)).length;
    if (total === 0) {
      showToast("Trash is already empty");
      return;
    }
    if (!window.confirm(`Empty Trash and permanently delete all ${total} item${total === 1 ? "" : "s"}? (You can undo immediately after.)`)) return;
    const { data } = await api("/api/trash/empty", { method: "POST", body: {} });
    if (data && data.ok) {
      const removed = data.removed || [];
      if (data.undo) state.undo = data.undo;
      clearSelection({ silent: true });
      state.folder = "";
      showToast(
        removed.length === 1
          ? `Emptied Trash (1 item) · Undo to restore`
          : `Emptied Trash (${removed.length} items) · Undo to restore`
      );
      await reloadCatalog();
    } else {
      showToast((data && data.error) || "Could not empty trash", true);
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
      showToast(
        updated.length === 0
          ? `Already ${statusDisplayLabel}`
          : updated.length === 1
            ? `Marked "${updated[0].title}" as ${updated[0].status_label}`
            : `Marked ${updated.length} items as ${statusDisplayLabel}`
      );
      await reloadCatalog();
    } else {
      showToast(data.error || "Could not update status", true);
    }
  }

  async function bulkMoveItems(ids, targetFolder, { allowNewRoot = false, folders = [] } = {}) {
    if (!state.serverOnline || !targetFolder) return;
    const itemIds = Array.isArray(ids) ? ids.filter(Boolean) : [];
    const folderPaths = Array.isArray(folders) ? folders.filter(Boolean) : [];
    if (itemIds.length === 0 && folderPaths.length === 0) return;
    const body = { action: "move", ids: itemIds, folders: folderPaths, folder: targetFolder };
    if (allowNewRoot) body.allow_new_root = true;
    const { data } = await api("/api/bulk", {
      method: "POST",
      body,
    });
    if (data.ok) {
      const moved = data.moved || [];
      if (data.undo) state.undo = data.undo;
      clearSelection({ silent: true });
      if (data.warnings && data.warnings.length > 0 && moved.length === 0) {
        showToast(data.warnings[0], true);
      } else {
        showToast(
          moved.length === 0
            ? `Already in ${targetFolder}`
            : moved.length === 1
              ? `Moved "${moved[0].title}" to ${moved[0].to || moved[0].folder || targetFolder}`
              : `Moved ${moved.length} items to ${targetFolder}`
        );
      }
      await reloadCatalog();
    } else {
      showToast(data.error || `Could not move item(s) to ${targetFolder}`, true);
    }
  }

  function openNewFolderMoveModal(ids, folders = []) {
    const itemIds = Array.isArray(ids) ? ids.filter(Boolean) : [];
    const folderPaths = Array.isArray(folders) ? folders.filter(Boolean) : [];
    if (!state.serverOnline || (itemIds.length === 0 && folderPaths.length === 0)) return;
    const parentFolder = state.folder || "";
    const countLabel = formatSelectionLabel(itemIds.length, folderPaths.length);
    const locationText = parentFolder
      ? `inside "${parentFolder}"`
      : "at the top level";

    const nameIn = h("input", {
      type: "text",
      placeholder: parentFolder ? "e.g. Favorites" : "e.g. Recipes",
      autocomplete: "off",
    });
    const folderCounter = createFolderCounter(nameIn);
    const submitBtn = h("button", { type: "submit", className: "primary-btn" }, "Create & Move");
    const cancelBtn = h("button", { type: "button", className: "mini-btn pill-btn" }, "Cancel");

    const close = () => {
      document.removeEventListener("keydown", onKeyDown, true);
      overlay.remove();
    };
    const onKeyDown = (e) => {
      if (e.key === "Escape") {
        e.preventDefault();
        e.stopPropagation();
        close();
      }
    };

    const form = h("form", { className: "new-folder-modal-body" }, [
      h("p", { className: "new-folder-modal-sub" }, `Move ${countLabel} into a new folder ${locationText}.`),
      h("div", { className: "form-field" }, [
        h("label", {}, "Folder name"),
        nameIn,
        folderCounter,
      ]),
      h("div", { className: "new-folder-modal-actions" }, [cancelBtn, submitBtn]),
    ]);

    const overlay = h("div", {
      className: "modal-overlay",
      role: "dialog",
      "aria-modal": "true",
      "aria-label": "Create new folder",
    }, [
      h("div", { className: "modal-card new-folder-modal" }, [
        h("div", { className: "modal-topbar" }, [
          h("h2", { className: "modal-dialog-title" }, "New folder"),
          h("button", {
            type: "button",
            className: "icon-btn",
            "aria-label": "Close",
            onClick: close,
          }, svgIcon(["M18 6L6 18", "M6 6l12 12"], 16)),
        ]),
        form,
      ]),
    ]);

    cancelBtn.addEventListener("click", close);
    overlay.addEventListener("click", (e) => {
      if (e.target === overlay) close();
    });
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const raw = nameIn.value.trim().replaceAll("\\", "/");
      const parts = raw.split("/").map((p) => p.trim()).filter((p) => p && p !== ".");
      if (parts.length === 0) {
        nameIn.classList.add("is-invalid");
        nameIn.focus();
        showToast("Enter a folder name", true);
        return;
      }
      if (parts.includes("..")) {
        nameIn.classList.add("is-invalid");
        nameIn.focus();
        showToast("Folder name cannot contain '..'", true);
        return;
      }
      const cleaned = parts.join("/");
      const overlong = findOverlongFolderSegment(cleaned);
      if (overlong) {
        nameIn.classList.add("is-invalid");
        nameIn.focus();
        showToast(`Folder name "${overlong}" exceeds ${FOLDER_SEGMENT_MAX} characters (${overlong.length}/${FOLDER_SEGMENT_MAX})`, true);
        return;
      }
      const targetFolder = parentFolder ? `${parentFolder}/${cleaned}` : cleaned;
      submitBtn.disabled = true;
      submitBtn.textContent = "Moving…";
      close();
      await bulkMoveItems(itemIds, targetFolder, { allowNewRoot: !parentFolder, folders: folderPaths });
    });

    document.addEventListener("keydown", onKeyDown, true);
    document.body.appendChild(overlay);
    requestAnimationFrame(() => nameIn.focus());
  }

  function hasExternalDropText(e) {
    const types = Array.from(e.dataTransfer?.types || []);
    return types.includes("text/uri-list") || types.includes("text/plain");
  }

  function extractExternalDropText(e) {
    const uriList = e.dataTransfer?.getData("text/uri-list") || "";
    if (uriList) {
      const firstUri = uriList.split(/\r?\n/).map((l) => l.trim()).find((l) => l && !l.startsWith("#"));
      if (firstUri) return firstUri;
    }
    return (e.dataTransfer?.getData("text/plain") || "").trim();
  }

  async function quickAddFromText(rawText, targetFolder) {
    if (!state.serverOnline) {
      showToast("Start main.py to add bookmarks.", true);
      return;
    }
    const text = String(rawText || "").trim();
    const folder = String(targetFolder || "").trim();
    if (!text || !folder) return;

    const url = safeHttpUrl(text);
    let itemType = inferTypeFromFolder(folder);
    let status = "wishlisted";
    try {
      if (!itemType) {
        const savedType = localStorage.getItem("bookmarks-last-add-type");
        if (savedType && Object.prototype.hasOwnProperty.call(TYPE_META, savedType)) itemType = savedType;
      }
      const savedStatus = localStorage.getItem("bookmarks-last-add-status");
      if (savedStatus && STATUS_ORDER.includes(savedStatus)) status = savedStatus;
    } catch {}
    if (!itemType || !Object.prototype.hasOwnProperty.call(TYPE_META, itemType)) itemType = "link";
    if (!statusesForType(itemType).includes(status)) status = "wishlisted";

    showToast(`Saving to ${folder}…`);
    const body = {
      title: url ? "" : text,
      url: url || "",
      type: itemType,
      status,
      folder,
    };
    const { data } = await api("/api/items", { method: "POST", body });
    if (data && data.ok) {
      showToast(data.status === "unchanged" ? `Already saved: ${data.title}` : `Saved "${data.title}" to ${folder}`);
      await reloadCatalog();
    } else {
      showToast((data && data.error) || "Could not add bookmark", true);
    }
  }

  function attachFolderDropHandlers(el, targetFolder) {
    if (!state.serverOnline || !targetFolder) return;
    el.addEventListener("dragover", (e) => {
      if (hasDraggedPayload(e)) {
        e.preventDefault();
        e.dataTransfer.dropEffect = "move";
        el.classList.add("drop-target");
      } else if (hasExternalDropText(e)) {
        e.preventDefault();
        e.dataTransfer.dropEffect = "copy";
        el.classList.add("drop-target");
      }
    });
    el.addEventListener("dragleave", (e) => {
      if (e.relatedTarget && el.contains(e.relatedTarget)) return;
      el.classList.remove("drop-target");
    });
    el.addEventListener("drop", async (e) => {
      e.preventDefault();
      el.classList.remove("drop-target");
      const { ids, folders } = parseDraggedPayload(e);
      onItemDragEnd();
      if (ids.length > 0 || folders.length > 0) {
        const hasTrashed = ids.some((id) => isTrashed(state.items.find((it) => it.id === id)))
          || (inTrashView() && folders.length > 0);
        if (hasTrashed) await bulkRestoreItems(ids, folders, targetFolder);
        else await bulkMoveItems(ids, targetFolder, { folders });
      } else if (hasExternalDropText(e)) {
        const text = extractExternalDropText(e);
        if (text) await quickAddFromText(text, targetFolder);
      }
    });
  }

  if (window.__bookmarksFolderPasteHandler) window.removeEventListener("paste", window.__bookmarksFolderPasteHandler, true);
  window.__bookmarksFolderPasteHandler = (e) => {
    if (!state.serverOnline || inTrashView()) return;
    if ((els.addModal && !els.addModal.hidden) || (els.detailModal && !els.detailModal.hidden)) return;
    const t = e.target;
    const ae = document.activeElement;
    const isEditable = (el) => el && (el.tagName === "INPUT" || el.tagName === "TEXTAREA" || el.tagName === "SELECT" || el.isContentEditable);
    if (isEditable(t) || isEditable(ae)) return;
    const text = (e.clipboardData?.getData("text") || "").trim();
    if (!text) return;
    e.preventDefault();
    if (state.folder) {
      openAddModal({ folder: state.folder, text, autoSubmit: true });
    } else {
      openAddModal({ folder: "", text, autoSubmit: false });
    }
  };
  window.addEventListener("paste", window.__bookmarksFolderPasteHandler, true);

  function setView(viewName) {
    state.view = viewName;
    document.querySelectorAll("#viewSeg .hv-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.view === viewName);
    });
    const filtered = getFilteredItems();
    renderStatusAndControls(filtered);
    renderCatalog(filtered);
    requestAnimationFrame(() => evaluateSlimHero());
  }

  // ---- Hero & Sidebar Rendering ----

  function currentHeroConfig() {
    if (inTrashView()) {
      const baseCfg = HERO_THEMES.__trash__;
      if (state.folder) {
        return {
          ...baseCfg,
          label: state.folder.split("/").pop() || state.folder,
          desc: `Deleted folder inside Trash · drag out to Home or a folder to restore.`,
        };
      }
      return baseCfg;
    }
    if (inPrivateView()) {
      const baseCfg = HERO_THEMES.__private__;
      if (state.folder) {
        return {
          ...baseCfg,
          label: state.folder.split("/").pop() || state.folder,
          desc: `Private items inside ${state.folder} · auto-locks when the timer ends or your device locks.`,
        };
      }
      return baseCfg;
    }
    if (state.folder) {
      const root = rootFolderOf(state.folder);
      const baseCfg = HERO_THEMES[root] || HERO_THEMES[""];
      const customDesc = state.folderMeta?.[state.folder]?.description;
      return {
        ...baseCfg,
        label: state.folder.split("/").pop() || state.folder,
        desc: customDesc || baseCfg.desc,
      };
    }
    if (state.smart === "highlight") return HERO_THEMES.__highlight__;
    if (state.smart === "recent") return HERO_THEMES.__recent__;
    return HERO_THEMES[""];
  }

  function drawHero() {
    const cfg = currentHeroConfig();
    const dark = document.documentElement.getAttribute("data-theme") === "dark";
    const sky = dark ? cfg.skyDark : cfg.skyLight;
    const sun = dark ? cfg.sunDark : cfg.sunLight;
    const hills = dark ? cfg.hillsDark : cfg.hillsLight;
    const fade = dark ? "#141822" : sky[0];

    els.heroSvg.innerHTML = `
      <defs>
        <linearGradient id="hsky" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="${sky[0]}"/>
          <stop offset="48%" stop-color="${sky[1]}"/>
          <stop offset="80%" stop-color="${sky[2]}"/>
          <stop offset="100%" stop-color="${sky[3]}"/>
        </linearGradient>
        <linearGradient id="hfade" x1="0" y1="0" x2="1" y2="0">
          <stop offset="0%" stop-color="${fade}" stop-opacity="${dark ? "0.86" : "0.95"}"/>
          <stop offset="52%" stop-color="${fade}" stop-opacity="${dark ? "0.52" : "0.68"}"/>
          <stop offset="84%" stop-color="${fade}" stop-opacity="0"/>
        </linearGradient>
      </defs>
      <rect width="920" height="180" fill="url(#hsky)"/>
      <circle cx="660" cy="68" r="78" fill="${sun}" opacity="${dark ? "0.24" : "0.6"}"/>
      <circle cx="660" cy="68" r="24" fill="${dark ? sun : "#fff7ed"}" opacity="${dark ? "0.62" : "0.92"}"/>
      <path d="M400 180 L560 54 L668 112 L768 42 L920 120 L920 180 Z" fill="${hills[0]}" opacity="0.62"/>
      <path d="M320 180 L492 92 L620 142 L738 80 L920 148 L920 180 Z" fill="${hills[1]}" opacity="0.72"/>
      <path d="M440 180 L590 124 L722 150 L856 112 L920 136 L920 180 Z" fill="${hills[2]}" opacity="0.78"/>
      <rect width="580" height="180" fill="url(#hfade)"/>
    `;

    // Breadcrumbs / Title
    els.breadcrumbs.innerHTML = "";
    if (inTrashView()) {
      if (!state.folder) {
        els.breadcrumbs.appendChild(h("h1", { className: "hero-title", id: "heroTitle" }, "Trash"));
      } else {
        els.breadcrumbs.appendChild(
          h("button", {
            type: "button",
            className: "hero-crumb",
            title: "Back to Trash",
            onClick: () => selectSmart("trash"),
          }, "Trash")
        );
        const parts = state.folder.split("/").filter(Boolean);
        let acc = "";
        parts.forEach((part, idx) => {
          acc = acc ? `${acc}/${part}` : part;
          const target = acc;
          els.breadcrumbs.appendChild(h("span", { className: "hero-crumb-sep", "aria-hidden": "true" }, "/"));
          if (idx === parts.length - 1) {
            els.breadcrumbs.appendChild(h("h1", { className: "hero-title", id: "heroTitle" }, part));
          } else {
            els.breadcrumbs.appendChild(
              h("button", {
                type: "button",
                className: "hero-crumb",
                title: `Go to ${target} in Trash`,
                onClick: () => selectFolder(target, { stayInTrash: true }),
              }, part)
            );
          }
        });
      }
    } else if (inPrivateView()) {
      if (!state.folder) {
        els.breadcrumbs.appendChild(h("h1", { className: "hero-title", id: "heroTitle" }, "Private"));
      } else {
        els.breadcrumbs.appendChild(
          h("button", {
            type: "button",
            className: "hero-crumb",
            title: "Back to Private",
            onClick: () => selectSmart("private"),
          }, "Private")
        );
        const parts = state.folder.split("/").filter(Boolean);
        let acc = "";
        parts.forEach((part, idx) => {
          acc = acc ? `${acc}/${part}` : part;
          const target = acc;
          els.breadcrumbs.appendChild(h("span", { className: "hero-crumb-sep", "aria-hidden": "true" }, "/"));
          if (idx === parts.length - 1) {
            els.breadcrumbs.appendChild(h("h1", { className: "hero-title", id: "heroTitle" }, part));
          } else {
            els.breadcrumbs.appendChild(
              h("button", {
                type: "button",
                className: "hero-crumb",
                title: `Go to ${target} in Private`,
                onClick: () => selectFolder(target, { stayInPrivate: true }),
              }, part)
            );
          }
        });
      }
    } else if (!state.folder) {
      els.breadcrumbs.appendChild(h("h1", { className: "hero-title", id: "heroTitle" }, cfg.label));
    } else {
      els.breadcrumbs.appendChild(
        h("button", {
          type: "button",
          className: "hero-crumb",
          title: "Back to Home",
          onClick: () => selectSmart("all"),
        }, "Home")
      );
      const parts = state.folder.split("/").filter(Boolean);
      let acc = "";
      parts.forEach((part, idx) => {
        acc = acc ? `${acc}/${part}` : part;
        const target = acc;
        els.breadcrumbs.appendChild(h("span", { className: "hero-crumb-sep", "aria-hidden": "true" }, "/"));
        if (idx === parts.length - 1) {
          els.breadcrumbs.appendChild(h("h1", { className: "hero-title", id: "heroTitle" }, part));
        } else {
          const crumb = h("button", {
            type: "button",
            className: "hero-crumb",
            title: `Go to ${target} (or drop items here to move)`,
            onClick: () => selectFolder(target),
          }, part);
          attachFolderDropHandlers(crumb, target);
          els.breadcrumbs.appendChild(crumb);
        }
      });
    }

    // Description row + borderless edit button (NEVER shown for Home / smart views / Trash / Private)
    const canEditDesc = Boolean(!inTrashView() && !inPrivateView() && state.folder && state.serverOnline);
    if (state.editingHeroDesc && canEditDesc) {
      els.heroDesc.hidden = true;
      els.heroEditBtn.hidden = true;
      els.heroDescForm.hidden = false;
    } else {
      els.heroDescForm.hidden = true;
      els.heroDesc.hidden = false;
      els.heroDesc.textContent = cfg.desc;
      els.heroEditBtn.hidden = !canEditDesc;
    }
  }

  function smartIconSvg(kind) {
    if (kind === "all") return svgIcon(["M3 10.5L12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"], 14);
    if (kind === "highlight") return svgIcon(["M12 2l3.1 6.3 6.9 1-5 4.8 1.2 6.9-6.2-3.3L5.8 21 7 14.1 2 9.3l6.9-1L12 2z"], 14);
    if (kind === "recent") return svgIcon(["M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z", "M12 7v5l3 2"], 14);
    if (kind === "trash") return svgIcon(["M3 6h18", "M8 6V4h8v2", "M6 6l1 14a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2l1-14", "M10 11v6", "M14 11v6"], 14);
    if (kind === "priv-shown") return svgIcon(["M2 12s3.8-7 10-7 10 7 10 7-3.8 7-10 7-10-7-10-7Z", "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z"], 14);
    return svgIcon(["M10.7 5.1A10.4 10.4 0 0 1 12 5c6.2 0 10 7 10 7a13 13 0 0 1-1.7 2.7", "M6.6 6.6A13.5 13.5 0 0 0 2 12s3.8 7 10 7a9.7 9.7 0 0 0 5.4-1.6", "M2 2l20 20"], 14);
  }

  function renderSidebar() {
    const base = getActiveItems();
    const privateItems = getActivePrivateItems();
    const trashItems = getTrashItems();
    const highlightCnt = getHighlightItems(base).length;
    const recentCnt = Math.min(RECENT_LIMIT, base.length);
    const hasPrivate = state.items.some((it) => Boolean(it.nsfw));

    els.sbSmart.innerHTML = "";
    const smartRows = [
      { id: "all", label: "Home", cnt: base.length },
      { id: "highlight", label: "Highlight", cnt: highlightCnt },
      { id: "recent", label: "Recently Added", cnt: recentCnt },
    ];
    for (const r of smartRows) {
      const row = h("button", {
        type: "button",
        className: `sb-row${!state.folder && state.smart === r.id ? " active" : ""}`,
        title: r.id === "all" && inTrashView() ? "Home · drop trashed items here to restore" : undefined,
        onClick: () => selectSmart(r.id),
      }, [
        h("span", { className: "sb-ico" }, smartIconSvg(r.id)),
        h("span", { className: "sb-lbl" }, r.label),
        h("span", { className: "sb-cnt" }, String(r.cnt)),
      ]);
      if (r.id === "all" && state.serverOnline) {
        row.addEventListener("dragover", (e) => {
          if (!inTrashView() || !hasDraggedPayload(e)) return;
          e.preventDefault();
          e.dataTransfer.dropEffect = "move";
          row.classList.add("drop-target");
        });
        row.addEventListener("dragleave", (e) => {
          if (e.relatedTarget && row.contains(e.relatedTarget)) return;
          row.classList.remove("drop-target");
        });
        row.addEventListener("drop", async (e) => {
          if (!inTrashView()) return;
          e.preventDefault();
          row.classList.remove("drop-target");
          const { ids, folders } = parseDraggedPayload(e);
          onItemDragEnd();
          if (ids.length > 0 || folders.length > 0) await bulkRestoreItems(ids, folders, null);
        });
      }
      els.sbSmart.appendChild(row);
    }

    if (hasPrivate || state.serverOnline) {
      const privActive = inPrivateView();
      const privRow = h("button", {
        type: "button",
        className: `sb-row is-private${privActive ? " active" : ""}${!state.hidePrivate && !privActive ? " is-private-shown" : ""}${state.authBusy ? " is-authenticating" : ""}`,
        title: state.hidePrivate
          ? "Click to authenticate and open Private · drop items here to make private"
          : "Private items · drop items here to make private",
        onClick: handlePrivateFolderClick,
      }, [
        h("span", { className: "sb-ico" }, smartIconSvg(state.hidePrivate ? "priv-hidden" : "priv-shown")),
        h("span", { className: "sb-lbl" }, "Private"),
        h("span", { className: "sb-cnt" }, state.hidePrivate ? "Hidden" : String(privateItems.length)),
      ]);
      privRow.addEventListener("dragover", (e) => {
        if (!state.serverOnline || inTrashView()) return;
        if (state.draggingIds.length === 0 && !e.dataTransfer?.types?.includes("application/x-bookmarks-items")) return;
        e.preventDefault();
        e.dataTransfer.dropEffect = "move";
        privRow.classList.add("drop-target");
      });
      privRow.addEventListener("dragleave", (e) => {
        if (e.relatedTarget && privRow.contains(e.relatedTarget)) return;
        privRow.classList.remove("drop-target");
      });
      privRow.addEventListener("drop", async (e) => {
        if (!state.serverOnline || inTrashView()) return;
        e.preventDefault();
        privRow.classList.remove("drop-target");
        const ids = parseDraggedIds(e);
        onItemDragEnd();
        if (ids.length === 0) return;
        const toMark = ids.filter((id) => {
          const it = state.items.find((x) => x.id === id);
          return it && !it.nsfw;
        });
        clearSelection({ silent: true });
        if (toMark.length === 0) {
          showToast("Already in Private");
          return;
        }
        const results = await Promise.all(
          toMark.map((id) => api(`/api/items/${encodeURIComponent(id)}`, { method: "PATCH", body: { nsfw: true } }))
        );
        const okCount = results.filter((r) => r.data && r.data.ok).length;
        if (okCount > 0) {
          showToast(okCount === 1 ? "Moved item to Private" : `Moved ${okCount} items to Private`);
          await reloadCatalog();
        } else {
          showToast("Could not update privacy setting", true);
        }
      });
      els.sbSmart.appendChild(privRow);
    }

    // Trash special folder right under Private
    const trashRow = h("button", {
      type: "button",
      className: `sb-row is-trash${inTrashView() ? " active" : ""}`,
      title: state.serverOnline
        ? "Trash · drop items or folders here to trash them (kept for 30 days)"
        : "Trash (items kept for 30 days)",
      onClick: () => selectSmart("trash"),
    }, [
      h("span", { className: "sb-ico" }, smartIconSvg("trash")),
      h("span", { className: "sb-lbl" }, "Trash"),
      h("span", { className: "sb-cnt" }, String(trashItems.length)),
    ]);
    if (state.serverOnline) {
      trashRow.addEventListener("dragover", (e) => {
        if (inTrashView() || !hasDraggedPayload(e)) return;
        e.preventDefault();
        e.dataTransfer.dropEffect = "move";
        trashRow.classList.add("drop-target");
      });
      trashRow.addEventListener("dragleave", (e) => {
        if (e.relatedTarget && trashRow.contains(e.relatedTarget)) return;
        trashRow.classList.remove("drop-target");
      });
      trashRow.addEventListener("drop", async (e) => {
        if (inTrashView()) return;
        e.preventDefault();
        trashRow.classList.remove("drop-target");
        const { ids, folders } = parseDraggedPayload(e);
        onItemDragEnd();
        if (ids.length > 0 || folders.length > 0) await bulkTrashItems(ids, folders);
      });
    }
    els.sbSmart.appendChild(trashRow);

    // Folders list (comfortable spacing + aligned right-edge numbers)
    const rootBuckets = new Map();
    for (const it of base) {
      const root = rootFolderOf(it.folder);
      if (!root) continue;
      rootBuckets.set(root, (rootBuckets.get(root) || 0) + 1);
    }
    const rootNames = Array.from(rootBuckets.keys()).sort((a, b) => {
      const oa = FOLDER_ORDER.indexOf(a);
      const ob = FOLDER_ORDER.indexOf(b);
      if (oa !== -1 || ob !== -1) return (oa === -1 ? 99 : oa) - (ob === -1 ? 99 : ob);
      return a.localeCompare(b);
    });

    els.sbFolderCount.textContent = String(rootNames.length);
    els.sbFolders.innerHTML = "";
    const activeRoot = (inTrashView() || inPrivateView()) ? "" : rootFolderOf(state.folder);

    for (const root of rootNames) {
      const st = folderStyleFor(root);
      const isRootActive = !inTrashView() && !inPrivateView() && state.folder === root;
      const row = h("button", {
        type: "button",
        className: `sb-row has-chip${isRootActive ? " active" : ""}${!inTrashView() && !inPrivateView() && state.selectedFolders.has(root) ? " is-selected" : ""}`,
        draggable: state.serverOnline ? "true" : "false",
        dataset: { folderPath: root },
        title: state.serverOnline ? `${root} (drag to move, ⌘+Click to select, or drop items/folders here)` : root,
        onDragstart: (e) => onFolderDragStart(e, root),
        onDragend: onItemDragEnd,
        onClick: (e) => {
          if (e.metaKey || e.ctrlKey) {
            e.preventDefault();
            toggleFolderSelection(root, { range: e.shiftKey, scopeEl: els.sbFolders });
            return;
          }
          isRootActive ? selectSmart("all") : selectFolder(root);
        },
      }, [
        h("span", { className: "f-ico", style: `background:${st.bg};color:${st.fg}` }, [
          svgIcon(["M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"], 12.5, "currentColor", 0),
        ]),
        h("span", { className: "sb-lbl" }, root),
        h("span", { className: "sb-cnt" }, String(rootBuckets.get(root))),
      ]);
      attachFolderDropHandlers(row, root);
      els.sbFolders.appendChild(row);

      // Show direct child subfolders nested with a tree guide under this root
      if (activeRoot === root) {
        const subMap = new Map();
        for (const it of base) {
          if (!it.folder.startsWith(root + "/")) continue;
          const rest = it.folder.slice(root.length + 1);
          const childSeg = rest.split("/")[0];
          const childPath = `${root}/${childSeg}`;
          subMap.set(childPath, (subMap.get(childPath) || 0) + 1);
        }
        const subPaths = Array.from(subMap.keys()).sort();
        if (subPaths.length > 0) {
          const childrenWrap = h("div", { className: "sb-children" }, []);
          for (const sp of subPaths) {
            const childName = sp.split("/").pop();
            const subRow = h("button", {
              type: "button",
              className: `sb-row is-child${state.folder === sp ? " active" : ""}${state.selectedFolders.has(sp) ? " is-selected" : ""}`,
              draggable: state.serverOnline ? "true" : "false",
              dataset: { folderPath: sp },
              onDragstart: (e) => onFolderDragStart(e, sp),
              onDragend: onItemDragEnd,
              onClick: (e) => {
                if (e.metaKey || e.ctrlKey) {
                  e.preventDefault();
                  toggleFolderSelection(sp, { range: e.shiftKey, scopeEl: els.sbFolders });
                  return;
                }
                selectFolder(sp);
              },
            }, [
              h("span", { className: "sb-sub-ico" }, [
                svgIcon(["M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"], 12, "none", 1.75),
              ]),
              h("span", { className: "sb-lbl" }, childName),
              h("span", { className: "sb-cnt" }, String(subMap.get(sp))),
            ]);
            attachFolderDropHandlers(subRow, sp);
            childrenWrap.appendChild(subRow);
          }
          els.sbFolders.appendChild(childrenWrap);
        }
      }
    }

    renderSidebarTags();
  }

  function renderSidebarTags() {
    // Sidebar tags (ghost hashtags with comfortable top/bottom margin + matching item count)
    const tagPool = getFilteredItems({ ignoreTag: true });
    const tagCounts = new Map();
    for (const it of tagPool) {
      for (const tag of it.tags || []) {
        tagCounts.set(tag, (tagCounts.get(tag) || 0) + 1);
      }
    }
    const sortedTags = Array.from(tagCounts.entries()).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
    els.sbTagCount.textContent = String(sortedTags.length);
    els.sbTags.innerHTML = "";
    if (sortedTags.length === 0) {
      els.sbTagsSection.hidden = true;
    } else {
      els.sbTagsSection.hidden = false;
      const limit = 8;
      const shown = state.tagsExpanded ? sortedTags : sortedTags.slice(0, limit);
      for (const [tag, cnt] of shown) {
        els.sbTags.appendChild(
          h("button", {
            type: "button",
            className: `sb-tag${state.tag === tag ? " active" : ""}`,
            title: `${cnt} matching item${cnt === 1 ? "" : "s"}`,
            onClick: () => {
              state.tag = state.tag === tag ? "" : tag;
              renderFiltered();
            },
          }, [
            `#${tag}`,
            h("span", { className: "sb-tag-cnt" }, String(cnt)),
          ])
        );
      }
      if (sortedTags.length > limit) {
        els.sbTags.appendChild(
          h("button", {
            type: "button",
            className: "sb-tag-more",
            onClick: () => {
              state.tagsExpanded = !state.tagsExpanded;
              renderSidebarTags();
            },
          }, state.tagsExpanded ? "less" : `+${sortedTags.length - limit} more`)
        );
      }
    }
  }

  function renderSortMenu() {
    const opts = getSortOptions();
    if (!opts.some((o) => o.value === state.sort)) {
      state.sort = inTrashView() ? "deleted" : "recent";
    }
    const activeOpt = opts.find((o) => o.value === state.sort) || opts[0];
    if (els.sortLbl) els.sortLbl.textContent = activeOpt.label;
    if (els.sortBtn) {
      els.sortBtn.title = `Sort: ${activeOpt.label}`;
      els.sortBtn.setAttribute("aria-label", `Sort entries (current: ${activeOpt.label})`);
    }
    els.sortMenu.innerHTML = "";
    for (const opt of opts) {
      const isActive = state.sort === opt.value;
      els.sortMenu.appendChild(
        h("button", {
          type: "button",
          role: "menuitemradio",
          "aria-checked": isActive ? "true" : "false",
          className: `sort-option${isActive ? " active" : ""}`,
          onClick: () => {
            state.sort = opt.value;
            closeSortMenu();
            render();
          },
        }, [
          h("span", {}, opt.label),
          h("span", { className: "sort-option-check", "aria-hidden": "true" }, svgIcon(["M20 6L9 17l-5-5"], 13)),
        ])
      );
    }
  }

  function closeSortMenu() {
    if (!els.sortMenu || !els.sortBtn) return;
    els.sortMenu.hidden = true;
    els.sortBtn.setAttribute("aria-expanded", "false");
  }

  function toggleSortMenu() {
    if (!els.sortMenu || !els.sortBtn) return;
    if (els.sortMenu.hidden) {
      renderSortMenu();
      els.sortMenu.hidden = false;
      els.sortBtn.setAttribute("aria-expanded", "true");
    } else {
      closeSortMenu();
    }
  }

  function syncUndoRedoBtns() {
    const canUndo = Boolean(state.serverOnline && state.undo && state.undo.available);
    const redoInfo = state.undo && state.undo.redo;
    const canRedo = Boolean(state.serverOnline && redoInfo && redoInfo.available);
    els.undoBtn.disabled = !canUndo;
    els.undoBtn.title = canUndo
      ? `Undo: ${state.undo.latest?.label || "last change"} (⌘Z)`
      : "Nothing to undo (⌘Z)";
    els.redoBtn.disabled = !canRedo;
    els.redoBtn.title = canRedo
      ? `Redo: ${redoInfo.latest?.label || "undone change"} (⌘⇧Z)`
      : "Nothing to redo (⌘⇧Z)";
  }

  function renderStatusAndControls(filtered) {
    renderSortMenu();
    syncUndoRedoBtns();

    const isTrash = inTrashView();
    const base = getVisibleItems();
    const scopePool = getScopeItems();
    const statNum = els.statNum;
    const statLbl = els.statLbl;
    els.heroStat.classList.toggle("is-trash", isTrash);
    els.heroStatBookmarkSvg.toggleAttribute("hidden", isTrash);
    els.heroStatTrashSvg.toggleAttribute("hidden", !isTrash);
    els.searchInput.placeholder = isTrash ? "Search trash..." : "Search bookmarks...";

    // Swap Undo/Redo pair for Cleanup & Empty trash inside Trash view
    els.undoPair.hidden = isTrash;
    els.trashActions.hidden = !isTrash;
    if (isTrash) {
      const selCount = state.selectedIds.size + state.selectedFolders.size;
      const totalTrash = state.items.filter((it) => isTrashed(it)).length;
      const visTrash = base.length;
      statNum.textContent = String(visTrash);
      statLbl.textContent = "In Trash";
      els.cleanupTrashBtn.disabled = !state.serverOnline || visTrash === 0;
      els.emptyTrashBtn.disabled = !state.serverOnline || totalTrash === 0;
      els.cleanupTrashLbl.textContent = selCount > 0 ? `Cleanup (${selCount})` : "Cleanup";
      els.cleanupTrashBtn.title = selCount > 0
        ? `Permanently delete ${formatSelectionLabel(state.selectedIds.size, state.selectedFolders.size)}`
        : `Delete items older than ${TRASH_CLEANUP_DAYS} days`;
    } else if (filtered.length < scopePool.length || (state.folder || state.smart !== "all")) {
      statNum.innerHTML = "";
      statNum.appendChild(document.createTextNode(String(filtered.length)));
      if (filtered.length < scopePool.length) {
        statNum.appendChild(h("span", { className: "hero-stat-denom" }, `/${scopePool.length}`));
      }
      statLbl.textContent = filtered.length < scopePool.length ? "Items Shown" : (state.folder ? "In Folder" : "In View");
    } else {
      statNum.textContent = String(base.length);
      statLbl.textContent = "Total Items";
    }

    // Status strip (includes "All" pill + all statuses with contextual verbs)
    const statusPool = getFilteredItems({ ignoreStatus: true });
    const uniformType = inferUniformType(statusPool);
    const statusCounts = {};
    for (const k of STATUS_ORDER) statusCounts[k] = 0;
    for (const it of statusPool) {
      const k = normalizeStatusKey(it.status);
      statusCounts[k] = (statusCounts[k] || 0) + 1;
    }

    els.statusBar.innerHTML = "";
    const allPill = h("button", {
      type: "button",
      className: `st-btn${!state.statusFilter ? " active" : ""}`,
      style: "--c: #e97124",
      onClick: () => {
        state.statusFilter = "";
        render();
      },
    }, [
      h("span", { className: "dot" }),
      h("span", {}, "All"),
      h("b", {}, String(statusPool.length)),
    ]);
    els.statusBar.appendChild(allPill);

    const statusKeys = uniformType === "place"
      ? STATUS_ORDER.filter((k) => statusesForType("place", state.statusFilter).includes(k) || (statusCounts[k] || 0) > 0)
      : STATUS_ORDER;
    for (const key of statusKeys) {
      const label = uniformType ? statusLabel(key, uniformType) : CANONICAL_STATUS_LABELS[key];
      const count = statusCounts[key] || 0;
      const pill = h("button", {
        type: "button",
        className: `st-btn${state.statusFilter === key ? " active" : ""}`,
        style: `--c: ${STATUS_HEX[key]}`,
        dataset: { status: key },
        title: isTrash ? `Filter by ${label}` : (state.serverOnline ? `Filter or drop items here to mark as ${label}` : `Filter by ${label}`),
        onClick: () => {
          state.statusFilter = state.statusFilter === key ? "" : key;
          renderFiltered();
        },
        onDragover: (e) => {
          if (!state.serverOnline || isTrash) return;
          if (state.draggingIds.length === 0 && !e.dataTransfer?.types?.includes("application/x-bookmarks-items")) return;
          e.preventDefault();
          e.dataTransfer.dropEffect = "move";
          pill.classList.add("drop-target");
        },
        onDragleave: () => pill.classList.remove("drop-target"),
        onDrop: (e) => {
          if (isTrash) return;
          e.preventDefault();
          const ids = parseDraggedIds(e);
          onItemDragEnd();
          bulkSetStatus(ids, key, label);
        },
      }, [
        h("span", { className: "dot" }),
        h("span", {}, label),
        h("b", {}, String(count)),
      ]);
      els.statusBar.appendChild(pill);
    }

    // Active filter / multi-select chips
    els.activeFilters.innerHTML = "";
    const selCount = state.selectedIds.size + state.selectedFolders.size;
    if (hasActiveFilter() || selCount > 0) {
      els.activeFilters.hidden = false;
      if (selCount > 0) {
        els.activeFilters.appendChild(buildSelectionPill());
      }
      if (state.statusFilter) {
        const sLabel = uniformType ? statusLabel(state.statusFilter, uniformType) : CANONICAL_STATUS_LABELS[state.statusFilter];
        els.activeFilters.appendChild(
          h("button", { className: "clear-btn", type: "button", onClick: () => { state.statusFilter = ""; renderFiltered(); } }, `${sLabel} ×`)
        );
      }
      if (state.tag) {
        els.activeFilters.appendChild(
          h("button", { className: "clear-btn", type: "button", onClick: () => { state.tag = ""; renderFiltered(); } }, `#${state.tag} ×`)
        );
      }
      if (state.query.trim()) {
        els.activeFilters.appendChild(
          h("button", { className: "clear-btn", type: "button", onClick: () => { state.query = ""; els.searchInput.value = ""; renderFiltered(); } }, `"${state.query.trim()}" ×`)
        );
      }
      if (hasActiveFilter()) {
        els.activeFilters.appendChild(
          h("button", {
            className: "clear-btn",
            type: "button",
            onClick: () => {
              state.statusFilter = "";
              state.tag = "";
              state.query = "";
              els.searchInput.value = "";
              renderFiltered();
            },
          }, "Clear all")
        );
      }
    } else {
      els.activeFilters.hidden = true;
    }

    // Power / Add / Private timer / Column count states
    els.shutdownBtn.hidden = !state.serverOnline;
    els.addBtn.disabled = !state.serverOnline;
    els.addBtn.hidden = isTrash;
    els.fabDock.hidden = isTrash && state.hidePrivate;
    syncPrivateTimerUi();
    els.colControl.classList.toggle("is-disabled", state.view === "list");
    syncColumnControls();

    const folderCount = new Set(base.map((it) => it.folder)).size;
    els.footerStats.textContent = isTrash
      ? `${base.length} in trash`
      : inPrivateView()
        ? `${base.length} private item${base.length === 1 ? "" : "s"}`
        : `${base.length} bookmark${base.length === 1 ? "" : "s"} · ${folderCount} folder${folderCount === 1 ? "" : "s"}`;
    els.footerMode.textContent = state.serverOnline ? "Local catalog" : "Offline read-only fallback (run main.py for edits)";
  }

  // ---- Card & View Rendering ----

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

  function isArticleSnapshot(item) {
    return item.thumbnail_source === "screenshot" || item.type === "story";
  }

  function isWideCard(item) {
    const thumb = safeThumbPath(item.thumbnail);
    if (!thumb) return false;
    return item.aspect === "landscape" || item.thumbnail_kind === "splash" || item.thumbnail_kind === "diagram";
  }

  function cardAspectKind(item) {
    if (isWideCard(item)) return "wide";
    if (item && item.aspect === "square") return "square";
    return "tall";
  }

  function formatShortCardDate(iso) {
    if (!iso) return "";
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return "";
    const sameYear = d.getFullYear() === new Date().getFullYear();
    if (sameYear) {
      return d.toLocaleDateString("en-GB", { day: "numeric", month: "short" });
    }
    const day = d.toLocaleDateString("en-GB", { day: "numeric" });
    const mon = d.toLocaleDateString("en-GB", { month: "short" });
    const yr = String(d.getFullYear()).slice(-2);
    return `${day} ${mon} '${yr}`;
  }

  function buildCardSubtitle(item) {
    const bits = [];
    if (item.meta) bits.push(String(item.meta).trim());
    if (item.year) bits.push(String(item.year).trim());
    if (bits.length > 0) return bits.join(" · ");
    if (item.domain && item.domain !== "wikipedia.org") return item.domain;
    return "";
  }

  function buildCardLinkChips(item) {
    const chips = [];
    const primaryUrl = safeHttpUrl(item.url);
    if (primaryUrl) {
      const pLbl = item.url_label || deriveLinkLabel(primaryUrl);
      chips.push(
        h("span", { className: "i-pill i-pill--link is-primary", title: primaryUrl }, [
          h("a", itemLinkProps(item, primaryUrl), [
            pLbl,
            svgIcon(["M7 17L17 7", "M8 7h9v9"], 10),
          ]),
        ])
      );
    }
    return chips;
  }

  function buildProgressBar(prog) {
    return h("div", { className: "i-prog-float" }, [
      h("span", { className: "i-prog-label", title: prog.label }, prog.label),
      prog.hasTotal
        ? h("div", { className: "i-prog-track" }, [
            h("div", { className: "i-prog-bar", style: `width: ${prog.pct.toFixed(1)}%` }),
          ])
        : null,
    ]);
  }

  function createCard(item) {
    const typeMeta = TYPE_META[item.type] || { label: item.type, color: "#64748b" };
    const canonStatus = normalizeStatusKey(item.status);
    const stLabel = statusLabel(canonStatus, item.type);
    const daysLeft = isTrashed(item) ? trashDaysRemaining(item) : 0;
    const stDate = isTrashed(item)
      ? `${daysLeft} day${daysLeft === 1 ? "" : "s"} remaining`
      : formatShortCardDate(latestStatusDate(item));
    const fullStDate = isTrashed(item)
      ? `Deleted ${formatDate(item.trashed_at, true)} · auto-deletes in ${daysLeft} day${daysLeft === 1 ? "" : "s"}`
      : formatDate(latestStatusDate(item), true);
    const isDiagram = item.thumbnail_kind === "diagram";
    const isBrowserFrame = isArticleSnapshot(item);
    const aspectKind = cardAspectKind(item);
    const wide = aspectKind === "wide";
    const thumb = safeThumbPath(item.thumbnail, item.updated_at);
    const isSelected = state.selectedIds.has(item.id);
    const showProgress = canonStatus === "in-progress" ? getProgressDisplay(item) : null;
    const subtitle = buildCardSubtitle(item);
    const linkChips = buildCardLinkChips(item);

    const frameChildren = [];
    if (thumb) {
      if (isBrowserFrame && wide) frameChildren.push(createSafariChrome(item, { compact: true }));
      frameChildren.push(h("img", { src: thumb, alt: item.title, loading: "lazy", decoding: "async", draggable: "false" }));
    } else {
      const glyph = (item.title || "?").trim().charAt(0).toUpperCase();
      frameChildren.push(
        h("div", { className: "i-media-empty", style: `--c: ${typeMeta.color}` }, [
          h("span", { className: "i-media-empty-glyph" }, glyph),
          h("span", { className: "i-media-empty-lbl" }, typeMeta.label),
        ])
      );
    }

    if (item.rating !== null && item.rating !== undefined) {
      frameChildren.push(
        h("span", { className: "i-rating", title: `Rated ${Number(item.rating).toFixed(1)} / 10` }, [
          `★ ${Number(item.rating).toFixed(1)}`,
        ])
      );
    } else if (Number(item.likes) > 0) {
      const likesText = formatLikesIndian(item.likes);
      frameChildren.push(
        h("span", { className: "i-rating i-likes", title: `${Number(item.likes).toLocaleString("en-IN")} likes` }, [
          thumbsUpIcon(11),
          likesText,
        ])
      );
    }

    frameChildren.push(
      h("div", { className: "i-overlay" }, [
        h("span", { className: `i-status-tag st-${canonStatus}` }, [
          h("span", { className: "i-status-dot" }),
          stLabel,
        ]),
        showProgress ? buildProgressBar(showProgress) : null,
      ])
    );

    const frameEl = h("div", {
      className: `i-frame i-frame--${aspectKind}${isDiagram ? " is-diagram" : ""}${isBrowserFrame && wide ? " has-browser-frame" : ""}`,
    }, frameChildren);

    const headEl = h("div", { className: "i-head" }, [
      h("h3", { className: "i-title", title: item.title }, item.title),
      subtitle ? h("div", { className: "i-subtitle", title: subtitle }, subtitle) : null,
    ]);

    const metaLeftChildren = [
      h("span", { className: "i-pill i-pill--type", style: `--c: ${typeMeta.color}` }, [
        h("span", { className: "dot" }),
        typeMeta.label,
      ]),
    ];
    if (linkChips.length > 0) {
      for (const chip of linkChips) metaLeftChildren.push(chip);
    }

    const metaEl = h("div", { className: "i-meta" }, [
      h("div", { className: "i-meta-left" }, metaLeftChildren),
      stDate ? h("span", { className: isTrashed(item) ? "i-date trash-date-chip" : "i-date", title: fullStDate }, stDate) : null,
    ]);

    const card = h("article", {
      className: `i-card i-card--${aspectKind}${isSelected ? " is-selected" : ""}${showProgress ? " has-progress" : ""}`,
      role: "button",
      tabindex: "0",
      draggable: state.serverOnline ? "true" : "false",
      dataset: { itemId: item.id, aspect: aspectKind },
      onDragstart: (e) => onItemDragStart(e, item.id),
      onDragend: onItemDragEnd,
      onKeydown: (e) => {
        if (e.target === card && (e.key === "Enter" || e.key === " ")) {
          e.preventDefault();
          openModal(item.id);
        }
      },
      onClick: (e) => {
        if (e.target.closest("a")) return;
        if (e.metaKey || e.ctrlKey) {
          e.preventDefault();
          toggleItemSelection(item.id, { range: e.shiftKey, scopeEl: els.catalogContainer });
          return;
        }
        openModal(item.id);
      },
    }, [frameEl, headEl, metaEl]);
    return card;
  }

  function createFolderTile(folder) {
    const isTrash = inTrashView();
    const st = folderStyleFor(folder.fullPath);
    const isSelected = state.selectedFolders.has(folder.fullPath);
    const tile = h("button", {
      type: "button",
      className: `f-card${isSelected ? " is-selected" : ""}`,
      draggable: state.serverOnline ? "true" : "false",
      dataset: { folderPath: folder.fullPath },
      title: isTrash
        ? `${folder.fullPath} (drag out to Home or a folder to restore)`
        : (state.serverOnline ? `${folder.fullPath} (drag to move, ⌘+Click to select, or drop items/folders here)` : folder.fullPath),
      onDragstart: (e) => onFolderDragStart(e, folder.fullPath),
      onDragend: onItemDragEnd,
      onClick: (e) => {
        if (e.metaKey || e.ctrlKey) {
          e.preventDefault();
          toggleFolderSelection(folder.fullPath, { range: e.shiftKey, scopeEl: els.catalogContainer });
          return;
        }
        selectFolder(folder.fullPath, { stayInTrash: isTrash, stayInPrivate: inPrivateView() });
      },
    }, [
      h("span", { className: "f-card-ico", style: `background:${st.bg};color:${st.fg}` }, [
        svgIcon(["M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"], 15.5, "currentColor", 0),
      ]),
      h("span", { className: "f-card-name" }, folder.label),
      h("span", { className: "f-card-cnt" }, String(folder.count)),
      h("span", { className: "f-card-chev", "aria-hidden": "true" }, "›"),
    ]);
    if (!isTrash) attachFolderDropHandlers(tile, folder.fullPath);
    return tile;
  }

  function createNewFolderGhostTile() {
    const tile = h("div", {
      className: "f-card f-card--ghost",
      role: "button",
      "aria-label": "Drop items or folders here to create a new folder",
      title: "Drop items or folders here to create a new folder",
    }, "+ new folder");
    tile.addEventListener("dragover", (e) => {
      if (!hasDraggedPayload(e)) return;
      e.preventDefault();
      e.dataTransfer.dropEffect = "move";
      tile.classList.add("drop-target");
    });
    tile.addEventListener("dragleave", (e) => {
      if (e.relatedTarget && tile.contains(e.relatedTarget)) return;
      tile.classList.remove("drop-target");
    });
    tile.addEventListener("drop", (e) => {
      e.preventDefault();
      tile.classList.remove("drop-target");
      const { ids, folders } = parseDraggedPayload(e);
      onItemDragEnd();
      if (ids.length > 0 || folders.length > 0) openNewFolderMoveModal(ids, folders);
    });
    return tile;
  }

  function createListRow(item) {
    const typeMeta = TYPE_META[item.type] || { label: item.type, color: "#64748b" };
    const canonStatus = normalizeStatusKey(item.status);
    const stLabel = statusLabel(canonStatus, item.type);
    const thumb = safeThumbPath(item.thumbnail, item.updated_at);
    const isDiagram = item.thumbnail_kind === "diagram";
    const isSelected = state.selectedIds.has(item.id);
    const prog = canonStatus === "in-progress" ? getProgressDisplay(item) : null;

    return h("button", {
      type: "button",
      className: `l-row${isSelected ? " is-selected" : ""}`,
      draggable: state.serverOnline ? "true" : "false",
      dataset: { itemId: item.id },
      onDragstart: (e) => onItemDragStart(e, item.id),
      onDragend: onItemDragEnd,
      onClick: (e) => {
        if (e.metaKey || e.ctrlKey) {
          e.preventDefault();
          toggleItemSelection(item.id, { range: e.shiftKey, scopeEl: els.catalogContainer });
          return;
        }
        openModal(item.id);
      },
    }, [
      h("div", { className: `l-thumb${isDiagram ? " is-diagram" : ""}` }, [
        thumb ? h("img", { src: thumb, alt: item.title, loading: "lazy", draggable: "false" }) : null,
      ]),
      h("div", { className: "l-title-col" }, [
        h("span", { className: "l-title" }, [
          h("span", { className: "dot", style: `background: ${typeMeta.color}; width: 6px; height: 6px;` }),
          item.title,
          prog ? h("span", { className: "l-prog-chip" }, prog.label) : null,
        ]),
        h("span", { className: "l-sub" }, [item.year || "", item.meta || item.domain || item.summary || ""].filter(Boolean).join(" · ")),
      ]),
      h("span", { className: `status-badge st-${canonStatus}` }, stLabel),
      h("span", { className: isTrashed(item) ? "l-folder trash-date-chip" : "l-folder" }, isTrashed(item) ? `${trashDaysRemaining(item)} day${trashDaysRemaining(item) === 1 ? "" : "s"} remaining` : item.folder),
      h(
        "span",
        {
          className: item.rating !== null && item.rating !== undefined ? "l-rating" : Number(item.likes) > 0 ? "l-rating l-likes" : "l-rating",
          title: item.rating === null || item.rating === undefined ? (Number(item.likes) > 0 ? `${Number(item.likes).toLocaleString("en-IN")} likes` : "") : "",
        },
        item.rating !== null && item.rating !== undefined
          ? `★ ${Number(item.rating).toFixed(1)}`
          : Number(item.likes) > 0
            ? [thumbsUpIcon(11), formatLikesIndian(item.likes)]
            : "—"
      ),
    ]);
  }

  function createListView(items) {
    const wrap = h("div", { className: "list-wrap" });
    for (const item of items) wrap.appendChild(createListRow(item));
    return wrap;
  }

  function canPatchItemInPlace(prevItem, nextItem) {
    if (!prevItem || !nextItem) return false;
    if (prevItem.folder !== nextItem.folder) return false;
    if (Boolean(prevItem.nsfw) !== Boolean(nextItem.nsfw)) return false;
    if (isTrashed(prevItem) !== isTrashed(nextItem)) return false;
    if (prevItem.type !== nextItem.type) return false;
    if (JSON.stringify(prevItem.tags || []) !== JSON.stringify(nextItem.tags || [])) return false;
    if (!matchesFilters(nextItem)) return false;
    return true;
  }

  function patchItemInDOM(prevItem, nextItem) {
    const idxF = state.currentFiltered.findIndex((it) => it.id === nextItem.id);
    if (idxF !== -1) state.currentFiltered[idxF] = nextItem;
    const idxA = state.allMatching.findIndex((it) => it.id === nextItem.id);
    if (idxA !== -1) state.allMatching[idxA] = nextItem;

    if (els.catalogContainer) {
      const existing = els.catalogContainer.querySelector(`[data-item-id="${CSS.escape(nextItem.id)}"]`);
      if (existing) {
        const replacement = existing.classList.contains("l-row") ? createListRow(nextItem) : createCard(nextItem);
        const grid = existing.closest(".cards-cols");
        if (grid && Array.isArray(grid._cards)) {
          const cardIdx = grid._cards.indexOf(existing);
          if (cardIdx !== -1) grid._cards[cardIdx] = replacement;
        }
        existing.replaceWith(replacement);
      }
    }

    if (normalizeStatusKey(prevItem.status) !== normalizeStatusKey(nextItem.status)) {
      renderStatusAndControls(state.currentFiltered);
    }
  }

  // 3cm in CSS pixels (96px per inch / 2.54cm per inch ≈ 113.4px)
  const MIN_COL_WIDTH_PX = (3 * 96) / 2.54;

  function getGridMetrics(containerEl) {
    const measured =
      (containerEl && containerEl.clientWidth) ||
      (els.catalogContainer && els.catalogContainer.clientWidth) ||
      (els.mainScroll && els.mainScroll.clientWidth - 48) ||
      window.innerWidth - 300;
    const width = Math.max(240, measured);
    const gap = width < 560 ? 14 : 24;
    const maxCols = Math.max(1, Math.floor((width + gap) / (MIN_COL_WIDTH_PX + gap)));
    return { width, gap, maxCols };
  }

  function getDefaultColumnCount(metrics) {
    const { width, gap, maxCols } = metrics;
    let cols = Math.floor((width + gap) / (248 + gap));
    if (width >= 460 && cols < 2) cols = 2;
    return Math.max(1, Math.min(maxCols, cols));
  }

  function computeColumnCount(containerEl) {
    const metrics = getGridMetrics(containerEl);
    const desired = Number.isInteger(state.columnCount) && state.columnCount >= 1
      ? state.columnCount
      : getDefaultColumnCount(metrics);
    return Math.max(1, Math.min(metrics.maxCols, desired));
  }

  function syncColumnControls(containerEl) {
    const metrics = getGridMetrics(containerEl);
    const effectiveCols = computeColumnCount(containerEl);
    if (els.colControl) {
      els.colControl.title = `Grid zoom — ${effectiveCols} column${effectiveCols === 1 ? "" : "s"} (max ${metrics.maxCols})`;
    }
    if (els.colZoomOutBtn) {
      els.colZoomOutBtn.disabled = effectiveCols >= metrics.maxCols;
    }
    if (els.colZoomInBtn) {
      els.colZoomInBtn.disabled = effectiveCols <= 1;
    }
  }

  function layoutMasonryGrid(grid, force = false) {
    const cards = grid._cards;
    if (!Array.isArray(cards) || cards.length === 0) return;
    const colCount = computeColumnCount(grid);
    if (!force && grid._colCount === colCount) return;
    grid._colCount = colCount;
    grid.innerHTML = "";

    const cols = [];
    const heights = [];
    for (let i = 0; i < colCount; i++) {
      const col = h("div", { className: "cards-col" });
      cols.push(col);
      heights.push(0);
      grid.appendChild(col);
    }

    for (const card of cards) {
      const aspect = card.dataset.aspect || "tall";
      const weight = aspect === "wide" ? 0.625 : aspect === "square" ? 1.0 : 1.5;
      let shortestIdx = 0;
      for (let i = 1; i < colCount; i++) {
        if (heights[i] < heights[shortestIdx]) shortestIdx = i;
      }
      cols[shortestIdx].appendChild(card);
      heights[shortestIdx] += weight + 0.36;
    }
  }

  function relayoutAllGrids(force = false) {
    if (!els.catalogContainer) return;
    const grids = els.catalogContainer.querySelectorAll(".cards-cols");
    for (const g of grids) layoutMasonryGrid(g, force);
    syncColumnControls(grids[0] || els.catalogContainer);
  }

  function renderGrid(items) {
    const grid = h("div", { className: "cards-cols" });
    const cards = items.map((it) => createCard(it));
    grid._cards = cards;
    layoutMasonryGrid(grid, true);
    return grid;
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

  function renderDriveView(filtered) {
    const container = els.catalogContainer;
    const isTrash = inTrashView();
    // Keep folder view structure even when Status / tag / query filters are active!
    const childFolders = getDriveFolders(filtered, state.folder);
    const directFiles = filtered.filter((it) => it.folder === state.folder);

    if (childFolders.length > 0) {
      const fSection = h("section", { className: "sec-block" }, [
        h("div", { className: "sec-head" }, [
          h("span", { className: "sec-title" }, "Folders"),
          h("span", { className: "sec-cnt" }, String(childFolders.length)),
        ]),
      ]);
      const fFlow = h("div", { className: "f-flow" });
      for (const f of childFolders) {
        fFlow.appendChild(createFolderTile(f));
        state.selectableOrder.push({ kind: "folder", key: f.fullPath });
      }
      if (state.serverOnline && !isTrash) fFlow.appendChild(createNewFolderGhostTile());
      fSection.appendChild(fFlow);
      container.appendChild(fSection);
    } else if (state.serverOnline && !isTrash && filtered.length > 0) {
      const fSection = h("section", { className: "sec-block sec-block--ghost-only" }, [
        h("div", { className: "sec-head" }, [
          h("span", { className: "sec-title" }, "Folders"),
        ]),
        h("div", { className: "f-flow" }, [createNewFolderGhostTile()]),
      ]);
      container.appendChild(fSection);
    }

    if (directFiles.length > 0) {
      const section = h("section", { className: "sec-block" });
      if (childFolders.length > 0) {
        section.appendChild(
          h("div", { className: "sec-head" }, [
            h("span", { className: "sec-title" }, "Items"),
            h("span", { className: "sec-cnt" }, String(directFiles.length)),
          ])
        );
      }
      section.appendChild(renderGrid(directFiles));
      container.appendChild(section);
      for (const it of directFiles) state.selectableOrder.push({ kind: "item", key: it.id });
      state.currentFiltered = directFiles;
      return;
    }

    if (filtered.length > 0) {
      const showRecentHead = !hasActiveFilter() && !state.folder && state.smart === "all";
      const shownItems = showRecentHead ? filtered.slice(0, 12) : filtered;
      const rSection = h("section", { className: "sec-block" }, [
        h("div", { className: "sec-head" }, [
          h("span", { className: "sec-title" }, showRecentHead ? "Recent items" : (state.folder ? "Matching items inside" : "Items")),
          showRecentHead && filtered.length > shownItems.length
            ? h("button", {
                type: "button",
                className: "sec-link",
                onClick: () => setView("shelves"),
              }, `View all ${filtered.length} expanded →`)
            : h("span", { className: "sec-cnt" }, String(shownItems.length)),
        ]),
      ]);
      rSection.appendChild(renderGrid(shownItems));
      container.appendChild(rSection);
      for (const it of shownItems) state.selectableOrder.push({ kind: "item", key: it.id });
      state.currentFiltered = shownItems;
    }
  }

  function renderCatalog(filtered) {
    const container = els.catalogContainer;
    container.innerHTML = "";
    state.currentFiltered = filtered;
    state.allMatching = filtered;
    state.selectableOrder = [];

    if (getVisibleItems().length === 0) {
      if (inTrashView()) {
        container.appendChild(
          h("div", { className: "empty-state" }, [
            h("h3", {}, "Trash is empty"),
            h("p", {}, "Items you delete stay here for 30 days before auto-deletion."),
          ])
        );
      } else if (inPrivateView()) {
        container.appendChild(
          h("div", { className: "empty-state" }, [
            h("h3", {}, "No private items yet"),
            h("p", {}, "Drag items onto Private or check Private item when adding."),
          ])
        );
      } else {
        container.appendChild(
          h("div", { className: "empty-state" }, [
            h("h3", {}, "Nothing saved yet"),
            h("p", {}, "Click + Add to save your first bookmark."),
          ])
        );
      }
      return;
    }
    if (filtered.length === 0) {
      container.appendChild(
        h("div", { className: "empty-state" }, [
          h("h3", {}, "No matching items"),
          h("p", {}, "Try clearing a status, tag, or search filter."),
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
      state.selectableOrder = filtered.map((it) => ({ kind: "item", key: it.id }));
      return;
    }
    if (state.view === "grid") {
      container.appendChild(renderGrid(filtered));
      state.selectableOrder = filtered.map((it) => ({ kind: "item", key: it.id }));
      return;
    }

    const shelves = buildBookmarksGroups(filtered);
    if (shelves.length === 1 && state.folder) {
      container.appendChild(renderGrid(filtered));
      state.selectableOrder = filtered.map((it) => ({ kind: "item", key: it.id }));
      return;
    }
    for (const grp of shelves) {
      for (const it of grp.items) state.selectableOrder.push({ kind: "item", key: it.id });
      const section = h("section", { className: "sec-block" }, [
        h("div", { className: "sec-head" }, [
          h("button", {
            type: "button",
            className: "sec-title clickable",
            onClick: () => selectFolder(grp.targetFolder, { stayInTrash: inTrashView(), stayInPrivate: inPrivateView() }),
          }, [
            h("span", { className: "dot", style: `background: ${folderColor(grp.targetFolder)}; width: 8px; height: 8px;` }),
            grp.label,
          ]),
          h("span", { className: "sec-cnt" }, String(grp.items.length)),
        ]),
        renderGrid(grp.items),
      ]);
      container.appendChild(section);
    }
  }

  function renderFiltered() {
    renderSidebarTags();
    const filtered = getFilteredItems();
    renderStatusAndControls(filtered);
    renderCatalog(filtered);
    requestAnimationFrame(() => evaluateSlimHero());
  }

  function render() {
    const scroller = els.mainScroll;
    const prevScrollTop = scroller ? scroller.scrollTop : 0;
    const validIds = new Set(getVisibleItems().map((it) => it.id));
    for (const id of Array.from(state.selectedIds)) {
      if (!validIds.has(id)) state.selectedIds.delete(id);
    }
    document.body.classList.toggle("has-selection", state.selectedIds.size > 0 || state.selectedFolders.size > 0);
    document.querySelectorAll("#viewSeg .hv-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.view === state.view);
    });
    renderSidebar();
    drawHero();
    const filtered = getFilteredItems();
    renderStatusAndControls(filtered);
    renderCatalog(filtered);
    if (scroller && prevScrollTop > 0 && scroller.scrollTop !== prevScrollTop) {
      scroller.scrollTop = prevScrollTop;
    }
    requestAnimationFrame(() => evaluateSlimHero());
  }

  function applyColumnCount(rawCount, { persist = true } = {}) {
    if (rawCount === null || rawCount === undefined) {
      state.columnCount = null;
      relayoutAllGrids();
      return;
    }
    const num = Number(rawCount);
    const metrics = getGridMetrics();
    const next = Number.isFinite(num)
      ? Math.max(1, Math.min(metrics.maxCols, Math.round(num)))
      : getDefaultColumnCount(metrics);
    state.columnCount = next;
    relayoutAllGrids();
    if (persist) {
      try { localStorage.setItem("bookmarks-column-count-v1", String(next)); } catch {}
    }
  }

  function stepColumnCount(delta) {
    const current = computeColumnCount();
    applyColumnCount(current + delta, { persist: true });
  }

  async function reloadCatalog({ keepModalOpen = true, patchItemId = null, refreshModal = true } = {}) {
    if (!isHttp) return;
    try {
      const { status, data } = await api("/api/catalog");
      if (status === 200 && Array.isArray(data.items)) {
        const prevItem = patchItemId ? state.items.find((it) => it.id === patchItemId) : null;
        const nextItem = patchItemId ? data.items.find((it) => it.id === patchItemId) : null;
        state.serverOnline = true;
        state.items = data.items;
        if (data.folder_meta && typeof data.folder_meta === "object") state.folderMeta = data.folder_meta;
        if (data.undo) state.undo = data.undo;
        if (Array.isArray(data.browsers)) state.browsers = data.browsers;
        if (patchItemId && canPatchItemInPlace(prevItem, nextItem)) {
          patchItemInDOM(prevItem, nextItem);
        } else {
          render();
        }
        if (state.modalItemId) {
          const item = state.items.find((it) => it.id === state.modalItemId);
          if (item && keepModalOpen) {
            if (refreshModal) {
              const prevModalScroll = els.modalBody ? els.modalBody.scrollTop : 0;
              renderModal(item);
              if (els.modalBody && prevModalScroll > 0) els.modalBody.scrollTop = prevModalScroll;
            }
          } else {
            closeModal();
          }
        }
        return;
      }
    } catch {}
    try {
      const res = await fetch("data/entries.json", { cache: "no-store" });
      if (res.ok) {
        const json = await res.json();
        if (Array.isArray(json.items)) {
          state.items = json.items;
          if (json.folder_meta && typeof json.folder_meta === "object") state.folderMeta = json.folder_meta;
          render();
        }
      }
    } catch {}
  }

  // ---- Detail Modal & Progress Tracker ----

  function openModal(itemId) {
    const item = state.items.find((it) => it.id === itemId);
    if (!item || (state.hidePrivate && item.nsfw)) return;
    state.modalItemId = itemId;
    state.modalMode = "view";
    state.modalZoomed = false;
    state.showAddHistoryForm = false;
    state.draggingHistoryIdx = null;
    state.editingHistoryIdx = null;
    state.showSeasonsEditor = false;
    state.showPagesEditor = false;
    state.showTimeEditor = false;
    renderModal(item);
    els.detailModal.hidden = false;
    document.body.style.overflow = "hidden";
    els.modalClose.focus();
  }

  function closeModal() {
    if (window.__bookmarksEditPasteHandler) {
      document.removeEventListener("paste", window.__bookmarksEditPasteHandler);
      window.__bookmarksEditPasteHandler = null;
    }
    state.modalItemId = null;
    state.modalMode = "view";
    state.modalZoomed = false;
    state.showAddHistoryForm = false;
    state.draggingHistoryIdx = null;
    state.editingHistoryIdx = null;
    state.showSeasonsEditor = false;
    state.showPagesEditor = false;
    state.showTimeEditor = false;
    els.detailModal.hidden = true;
    els.modalCard.classList.remove("zoomed");
    document.body.style.overflow = "";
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
    state.showSeasonsEditor = false;
    state.showPagesEditor = false;
    state.showTimeEditor = false;
    renderModal(next);
  }

  async function saveProgress(item, payload, toastMsg = "Progress saved") {
    const { data } = await api(`/api/items/${encodeURIComponent(item.id)}/progress`, {
      method: "PATCH",
      body: payload,
    });
    if (data && data.ok) {
      if (data.undo) state.undo = data.undo;
      showToast(toastMsg);
      await reloadCatalog({ patchItemId: item.id });
    } else {
      showToast((data && data.error) || "Could not save progress", true);
    }
  }

  function buildProgressSection(item) {
    const kind = progressKindForType(item.type);
    if (!kind) return null;
    const canEdit = state.serverOnline && !isTrashed(item);
    const p = item.progress && typeof item.progress === "object" ? item.progress : {};
    const isComplete = isCompleteStatus(item);
    const disp = getProgressDisplay(item);

    let headerPct = null;
    if (kind === "episodes") {
      const seasonsTmp = Array.isArray(p.seasons) ? [...p.seasons].sort((a, b) => a.season - b.season) : [];
      const curSTmp = p.current_season || (seasonsTmp[0]?.season || 1);
      const rawCurETmp = p.current_episode !== null && p.current_episode !== undefined ? Number(p.current_episode) : 0;
      const statsTmp = seasonsTmp.map((s) => ({ s, ...getSeasonProgress(s, curSTmp, rawCurETmp, isComplete) }));
      const totalAllTmp = statsTmp.reduce((acc, x) => acc + (x.total || 0), 0);
      const watchedAllTmp = statsTmp.reduce((acc, x) => acc + x.watched, 0);
      const activeTmp = statsTmp.find((x) => Number(x.s.season) === Number(curSTmp));
      if (seasonsTmp.length > 1 && totalAllTmp > 0) {
        headerPct = Math.min(100, Math.max(0, (watchedAllTmp / totalAllTmp) * 100));
      } else if (activeTmp && activeTmp.total && activeTmp.total > 0) {
        headerPct = Math.min(100, Math.max(0, (activeTmp.watched / activeTmp.total) * 100));
      } else if ((activeTmp && activeTmp.done) || isComplete) {
        headerPct = 100;
      }
    } else if (disp && disp.hasTotal) {
      headerPct = disp.pct;
    }

    const section = h("div", { className: "modal-section" });
    const head = h("div", { className: "modal-section-head" }, [
      h("span", { className: "modal-section-label" }, headerPct !== null ? `Progress • ${Number(headerPct.toFixed(1))}%` : "Progress"),
      canEdit && (item.progress)
        ? h("button", {
            type: "button",
            className: "modal-section-toggle",
            onClick: () => saveProgress(item, { clear: true }, "Progress cleared"),
          }, "Clear")
        : null,
    ]);
    section.appendChild(head);

    if (kind === "time") {
      const curS = p.current_seconds;
      const totS = p.total_seconds;
      const forceH = Boolean((totS && totS >= 3600) || (curS && curS >= 3600));
      if (canEdit) {
        const isFull = isComplete || (headerPct !== null && headerPct >= 100);
        const displayCurS =
          curS !== null && curS !== undefined
            ? formatSecondsClock(curS, { forceHours: forceH })
            : isFull && totS
              ? formatSecondsClock(totS, { forceHours: forceH })
              : "";
        const timePlaceholder = totS && totS > 1
          ? formatSecondsClock(Math.max(1, Math.floor(totS / 2)), { forceHours: forceH })
          : "12:45";
        const curIn = h("input", {
          className: "mini-input time-num-input",
          type: "text",
          placeholder: timePlaceholder,
          "aria-label": "Current time",
          value: displayCurS,
        });
        const saveCurrentTime = async () => {
          const c = parseDurationInput(curIn.value);
          if (Number.isNaN(c)) { showToast("Use time like 3:45, 1:12:00, or 45m", true); return; }
          await saveProgress(item, { current_seconds: c });
        };
        curIn.addEventListener("keydown", (e) => {
          if (e.key === "Enter") { e.preventDefault(); saveCurrentTime(); }
        });
        section.appendChild(
          h("div", { className: "prog-controls-row prog-compact-row" }, [
            h("span", { className: "prog-inline-label" }, "Time"),
            curIn,
            totS ? h("span", { className: "prog-panel-sub" }, `/ ${formatSecondsClock(totS, { forceHours: totS >= 3600 })}`) : null,
            h("button", {
              type: "button",
              className: "circle-action-btn is-confirm",
              title: "Save progress",
              "aria-label": "Save progress",
              onClick: saveCurrentTime,
            }, [svgIcon(["M20 6L9 17l-5-5"], 14)]),
            h("button", {
              type: "button",
              className: "modal-section-toggle",
              style: "margin-left: auto;",
              onClick: () => {
                state.showTimeEditor = !state.showTimeEditor;
                renderModal(item);
              },
            }, state.showTimeEditor ? "Done" : "Edit duration"),
          ])
        );

        if (state.showTimeEditor) {
          const totIn = h("input", {
            className: "mini-input time-num-input",
            type: "text",
            placeholder: "2:07:00",
            "aria-label": "Total duration",
            value: totS ? formatSecondsClock(totS, { forceHours: totS >= 3600 }) : "",
          });
          const saveTotalTime = async () => {
            const t = parseDurationInput(totIn.value);
            if (Number.isNaN(t)) { showToast("Use duration like 12:45, 2:07:00, or 127m", true); return; }
            state.showTimeEditor = false;
            await saveProgress(item, { total_seconds: t }, "Duration updated");
          };
          totIn.addEventListener("keydown", (e) => {
            if (e.key === "Enter") { e.preventDefault(); saveTotalTime(); }
          });
          section.appendChild(
            h("div", { className: "seasons-editor" }, [
              h("div", { className: "prog-controls-row prog-compact-row" }, [
                h("span", { className: "prog-inline-label" }, "Total duration"),
                totIn,
                h("button", {
                  type: "button",
                  className: "circle-action-btn is-confirm",
                  title: "Save total duration",
                  "aria-label": "Save total duration",
                  onClick: saveTotalTime,
                }, [svgIcon(["M20 6L9 17l-5-5"], 14)]),
              ]),
            ])
          );
        }
      } else if (curS !== null && curS !== undefined || totS) {
        const curText = curS !== null && curS !== undefined ? formatSecondsClock(curS, { forceHours: forceH }) : (isComplete && totS ? formatSecondsClock(totS, { forceHours: forceH }) : "0:00");
        const totText = totS ? ` / ${formatSecondsClock(totS, { forceHours: forceH })}` : "";
        section.appendChild(h("div", { className: "prog-controls-row prog-compact-row" }, [
          h("span", { className: "prog-inline-label" }, `${curText}${totText}`),
        ]));
      } else {
        return null;
      }
      return section;
    }

    if (kind === "episodes") {
      const seasons = Array.isArray(p.seasons) ? [...p.seasons].sort((a, b) => a.season - b.season) : [];
      const curS = p.current_season || (seasons[0]?.season || 1);
      const rawCurE = p.current_episode !== null && p.current_episode !== undefined ? Number(p.current_episode) : 0;
      const seasonStats = seasons.map((s) => ({ s, ...getSeasonProgress(s, curS, rawCurE, isComplete) }));
      const activeStat = seasonStats.find((x) => Number(x.s.season) === Number(curS));
      const activeSeasonObj = activeStat ? activeStat.s : null;
      const curE = activeStat ? activeStat.watched : rawCurE;
      const seasonEps = activeStat ? activeStat.total : null;
      const activeDone = activeStat ? activeStat.done : false;

      const totalAcrossAll = seasonStats.reduce((acc, x) => acc + (x.total || 0), 0);
      const watchedAcrossAll = seasonStats.reduce((acc, x) => acc + x.watched, 0);
      const completedSeasons = seasonStats.filter((x) => x.done).length;

      if (seasons.length > 0) {
        const pills = h("div", { className: "prog-seasons-pills" });
        for (const st of seasonStats) {
          const s = st.s;
          const isActive = Number(s.season) === Number(curS);
          const pillClasses = ["season-pill"];
          if (isActive) pillClasses.push("active");
          if (st.done) pillClasses.push("done");
          else if (st.partial) pillClasses.push("partial");

          let pillText;
          if (st.done) {
            pillText = st.total ? `S${s.season} ✓ ${st.watched}/${st.total}` : `S${s.season} ✓`;
          } else if (st.partial) {
            pillText = st.total ? `S${s.season} · ${st.watched}/${st.total}` : `S${s.season} · ${st.watched}`;
          } else {
            pillText = st.total ? `S${s.season} · 0/${st.total}` : `S${s.season}`;
          }
          const titleParts = [s.title || `Season ${s.season}`];
          if (st.done) titleParts.push("Watched");
          else if (st.partial) titleParts.push(`${st.watched}${st.total ? ` / ${st.total}` : ""} watched`);
          else titleParts.push("Unwatched");

          pills.appendChild(
            h("button", {
              type: "button",
              className: pillClasses.join(" "),
              title: titleParts.join(" — "),
              disabled: !canEdit,
              onClick: () => {
                if (!canEdit) return;
                saveProgress(item, { current_season: s.season }, `Viewing Season ${s.season}`);
              },
            }, pillText)
          );
        }
        section.appendChild(pills);
      }

      if (canEdit) {
        const isFullEp = isComplete || activeDone;
        const epVal =
          isFullEp && seasonEps && (p.current_episode === null || p.current_episode === undefined)
            ? String(seasonEps)
            : String(curE);
        const epPlaceholder = seasonEps && seasonEps > 1 ? String(Math.max(1, Math.floor(seasonEps / 2))) : "0";
        const epInput = h("input", {
          type: "number",
          className: "mini-input no-spin ep-num-input",
          min: 0,
          max: seasonEps || 9999,
          value: epVal,
          placeholder: epPlaceholder,
          "aria-label": "Episodes watched",
          onKeydown: (e) => {
            if (e.key === "Enter") {
              e.preventDefault();
              commitEp(parseInt(epInput.value, 10) || 0);
            }
          },
        });
        const commitEp = async (nextEp) => {
          const clamped = seasonEps ? Math.min(seasonEps, Math.max(0, nextEp)) : Math.max(0, nextEp);
          await saveProgress(item, { current_season: curS, current_episode: clamped }, `S${curS} · Ep ${clamped} saved`);
        };
        section.appendChild(
          h("div", { className: "prog-controls-row prog-compact-row" }, [
            epInput,
            h("span", { className: "prog-panel-sub" }, seasonEps ? `of ${seasonEps} in S${curS}` : `in S${curS}`),
            h("button", {
              type: "button",
              className: "circle-action-btn is-confirm",
              title: "Save episode progress",
              "aria-label": "Save episode progress",
              onClick: () => commitEp(parseInt(epInput.value, 10) || 0),
            }, [svgIcon(["M20 6L9 17l-5-5"], 14)]),
            activeDone
              ? h("button", {
                  type: "button",
                  className: "circle-action-btn is-neutral",
                  title: `Reset S${curS}`,
                  "aria-label": `Reset S${curS}`,
                  onClick: () => saveProgress(item, { current_season: curS, completed: false, reset_episodes: true }, `S${curS} reset`),
                }, [svgIcon(["M3 7v6h6", "M21 17a9 9 0 0 0-9-9 9 9 0 0 0-6 2.3L3 13"], 13)])
              : h("button", {
                  type: "button",
                  className: "circle-action-btn is-confirm",
                  title: `Mark Season ${curS} watched`,
                  "aria-label": `Mark Season ${curS} watched`,
                  onClick: () => saveProgress(item, { current_season: curS, completed: true }, `S${curS} marked watched`),
                }, [svgIcon(["M2 13 6.5 17.5 15.5 7", "M11.5 16 13 17.5 22 7"], 15)]),
            h("button", {
              type: "button",
              className: "modal-section-toggle",
              style: "margin-left: auto;",
              onClick: () => {
                state.showSeasonsEditor = !state.showSeasonsEditor;
                renderModal(item);
              },
            }, state.showSeasonsEditor ? "Done" : "Edit seasons"),
          ])
        );

        if (state.showSeasonsEditor) {
          const draftSeasons = seasons.length > 0 ? seasons.map((s) => ({ ...s })) : [{ season: 1, episodes: seasonEps || null }];
          const edWrap = h("div", { className: "seasons-editor" });
          const renderEdRows = () => {
            edWrap.innerHTML = "";
            draftSeasons.forEach((s, idx) => {
              const sNumIn = h("input", { className: "mini-input", type: "number", min: 1, style: "width: 68px;", value: String(s.season) });
              const sEpIn = h("input", { className: "mini-input", type: "number", min: 1, style: "width: 84px;", placeholder: "Episodes", value: s.episodes ?? "" });
              const sTitleIn = h("input", { className: "mini-input grow", type: "text", placeholder: "Title (optional)", value: s.title || "" });
              sNumIn.addEventListener("input", () => { s.season = parseInt(sNumIn.value, 10) || idx + 1; });
              sEpIn.addEventListener("input", () => { s.episodes = sEpIn.value ? parseInt(sEpIn.value, 10) : null; });
              sTitleIn.addEventListener("input", () => { s.title = sTitleIn.value.trim(); });
              edWrap.appendChild(
                h("div", { className: "season-edit-row" }, [
                  h("span", { className: "prog-panel-sub" }, "S"),
                  sNumIn,
                  sEpIn,
                  sTitleIn,
                  h("button", {
                    type: "button",
                    className: "icon-xs danger",
                    title: "Remove season",
                    onClick: () => { draftSeasons.splice(idx, 1); renderEdRows(); },
                  }, "×"),
                ])
              );
            });
            edWrap.appendChild(
              h("div", { className: "prog-controls-row" }, [
                h("button", {
                  type: "button",
                  className: "mini-btn",
                  onClick: () => {
                    const nextNum = draftSeasons.reduce((m, x) => Math.max(m, Number(x.season) || 0), 0) + 1;
                    draftSeasons.push({ season: nextNum, episodes: null, manual: true });
                    renderEdRows();
                  },
                }, "+ Add season"),
                h("button", {
                  type: "button",
                  className: "mini-btn primary",
                  onClick: async () => {
                    const cleaned = draftSeasons
                      .filter((x) => Number(x.season) >= 1)
                      .map((x) => {
                        const out = { season: Number(x.season), episodes: x.episodes ? Number(x.episodes) : null, title: x.title || undefined, manual: true };
                        if (x.watched_episodes !== undefined && x.watched_episodes !== null) out.watched_episodes = Number(x.watched_episodes);
                        if (x.completed === true) out.completed = true;
                        return out;
                      });
                    state.showSeasonsEditor = false;
                    await saveProgress(item, { seasons: cleaned, current_season: curS }, "Seasons updated");
                  },
                }, "Save seasons"),
              ])
            );
          };
          renderEdRows();
          section.appendChild(edWrap);
        }
      } else if (seasons.length === 0) {
        return null;
      }
      return section;
    }

    if (kind === "pages") {
      const curPref = p.current_preface;
      const totPref = p.total_preface;
      const curPage = p.current_page;
      const totPage = p.total_pages;

      if (canEdit) {
        const isFullPages = isComplete || (headerPct !== null && headerPct >= 100);
        const prefVal =
          curPref !== null && curPref !== undefined && curPref > 0
            ? intToRoman(curPref)
            : curPref === 0
              ? "0"
              : isFullPages && totPref
                ? intToRoman(totPref)
                : "";
        const pageVal =
          curPage !== null && curPage !== undefined
            ? String(curPage)
            : isFullPages && totPage
              ? String(totPage)
              : "";
        const prefPlaceholder = totPref && totPref > 1 ? intToRoman(Math.max(1, Math.floor(totPref / 2))) : "xii";
        const pagePlaceholder = totPage && totPage > 1 ? String(Math.max(1, Math.floor(totPage / 2))) : "42";
        const prefCurIn = h("input", {
          className: "mini-input page-num-input",
          type: "text",
          placeholder: prefPlaceholder,
          "aria-label": "Preface pages read (Roman)",
          value: prefVal,
        });
        const pageCurIn = h("input", {
          className: "mini-input no-spin page-num-input",
          type: "number",
          min: 0,
          placeholder: pagePlaceholder,
          "aria-label": "Main pages read",
          value: pageVal,
        });
        const saveCurrentPages = async () => {
          const cp = parseRomanOrInt(prefCurIn.value, { allowZero: true });
          if (Number.isNaN(cp)) { showToast("Preface read must be a Roman numeral (xii) or number", true); return; }
          const mp = pageCurIn.value !== "" ? parseInt(pageCurIn.value, 10) : null;
          await saveProgress(item, { current_preface: cp, current_page: mp });
        };
        for (const inp of [prefCurIn, pageCurIn]) {
          inp.addEventListener("keydown", (e) => {
            if (e.key === "Enter") { e.preventDefault(); saveCurrentPages(); }
          });
        }

        section.appendChild(
          h("div", { className: "prog-controls-row prog-compact-row" }, [
            h("span", { className: "prog-inline-label" }, "Preface"),
            prefCurIn,
            totPref ? h("span", { className: "prog-panel-sub" }, `/ ${intToRoman(totPref)}`) : null,
            h("span", { className: "prog-inline-label", style: "margin-left: 6px;" }, "Page"),
            pageCurIn,
            totPage ? h("span", { className: "prog-panel-sub" }, `/ ${totPage}`) : null,
            h("button", {
              type: "button",
              className: "circle-action-btn is-confirm",
              title: "Save reading progress",
              "aria-label": "Save reading progress",
              onClick: saveCurrentPages,
            }, [svgIcon(["M20 6L9 17l-5-5"], 14)]),
            h("button", {
              type: "button",
              className: "modal-section-toggle",
              style: "margin-left: auto;",
              onClick: () => {
                state.showPagesEditor = !state.showPagesEditor;
                renderModal(item);
              },
            }, state.showPagesEditor ? "Done" : "Edit pages"),
          ])
        );

        if (state.showPagesEditor) {
          const prefTotIn = h("input", {
            className: "mini-input page-num-input",
            type: "text",
            placeholder: "xxiv",
            "aria-label": "Total preface pages (Roman)",
            value: totPref ? intToRoman(totPref) : "",
          });
          const pageTotIn = h("input", {
            className: "mini-input no-spin page-num-input",
            type: "number",
            min: 1,
            placeholder: "440",
            "aria-label": "Total main pages",
            value: totPage ?? "",
          });
          const saveTotals = async () => {
            const tp = parseRomanOrInt(prefTotIn.value, { allowZero: false });
            if (Number.isNaN(tp)) { showToast("Preface total must be a Roman numeral (xxiv) or number", true); return; }
            const mt = pageTotIn.value !== "" ? parseInt(pageTotIn.value, 10) : null;
            state.showPagesEditor = false;
    state.showTimeEditor = false;
            await saveProgress(item, { total_preface: tp, total_pages: mt }, "Page totals updated");
          };
          for (const inp of [prefTotIn, pageTotIn]) {
            inp.addEventListener("keydown", (e) => {
              if (e.key === "Enter") { e.preventDefault(); saveTotals(); }
            });
          }
          section.appendChild(
            h("div", { className: "seasons-editor" }, [
              h("div", { className: "prog-controls-row prog-compact-row" }, [
                h("span", { className: "prog-inline-label" }, "Total preface"),
                prefTotIn,
                h("span", { className: "prog-inline-label", style: "margin-left: 6px;" }, "Total pages"),
                pageTotIn,
                h("button", {
                  type: "button",
                  className: "circle-action-btn is-confirm",
                  title: "Save page totals",
                  "aria-label": "Save page totals",
                  onClick: saveTotals,
                }, [svgIcon(["M20 6L9 17l-5-5"], 14)]),
              ]),
            ])
          );
        }
      } else if ((curPref !== null && curPref !== undefined) || totPref || (curPage !== null && curPage !== undefined) || totPage) {
        const parts = [];
        if ((curPref !== null && curPref !== undefined) || totPref) {
          parts.push(`Preface ${curPref !== null && curPref !== undefined ? intToRoman(curPref) : "0"}${totPref ? ` / ${intToRoman(totPref)}` : ""}`);
        }
        if ((curPage !== null && curPage !== undefined) || totPage) {
          parts.push(`Page ${curPage !== null && curPage !== undefined ? curPage : "0"}${totPage ? ` / ${totPage}` : ""}`);
        }
        section.appendChild(h("div", { className: "prog-controls-row prog-compact-row" }, [
          h("span", { className: "prog-inline-label" }, parts.join(" · ")),
        ]));
      } else {
        return null;
      }
      return section;
    }

    return null;
  }

  function buildStatusHistorySection(item) {
    const canEdit = state.serverOnline && !isTrashed(item);
    const hist = Array.isArray(item.status_history) && item.status_history.length > 0
      ? item.status_history
      : [{ status: normalizeStatusKey(item.status), at: latestStatusDate(item) }];
    const latest = hist[hist.length - 1];
    const canonCurrent = normalizeStatusKey(latest.status);

    const statusSelect = h("select", { className: "mini-select", "aria-label": "Status" },
      statusesForType(item.type, canonCurrent).map((st) =>
        h("option", { value: st, selected: st === canonCurrent }, statusLabel(st, item.type))
      )
    );
    const dateInput = h("input", { className: "mini-input", type: "date", value: todayInputDate(), "aria-label": "Status date" });
    const noteInput = h("input", { className: "mini-input grow", type: "text", placeholder: "Optional note…" });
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
          await reloadCatalog({ patchItemId: item.id });
        } else {
          showToast(data.error || "Could not update status", true);
        }
      },
    }, "Update");

    const section = h("div", { className: "modal-section" }, [
      h("div", { className: "modal-section-head" }, [
        h("span", { className: "modal-section-label" }, "Status"),
        canEdit && !state.showAddHistoryForm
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
      canEdit && state.showAddHistoryForm
        ? h("div", { className: "status-update-row" }, [statusSelect, dateInput, noteInput, applyBtn])
        : null,
    ]);

    const list = h("div", { className: "history-list" });
    for (let i = hist.length - 1; i >= 0; i--) {
      const entry = hist[i];
      const eStatus = normalizeStatusKey(entry.status);
      if (state.editingHistoryIdx === i && canEdit) {
        const eSel = h("select", { className: "mini-select" },
          statusesForType(item.type, eStatus).map((st) => h("option", { value: st, selected: st === eStatus }, statusLabel(st, item.type)))
        );
        const eDate = h("input", { className: "mini-input", type: "date", value: toInputDate(entry.at) });
        const eNote = h("input", { className: "mini-input grow", type: "text", value: entry.note || "", placeholder: "Note…" });
        list.appendChild(
          h("div", { className: "history-item" }, [
            h("div", { className: "status-update-row", style: "width: 100%;" }, [
              eSel, eDate, eNote,
              h("button", {
                type: "button",
                className: "circle-action-btn is-confirm",
                title: "Save",
                "aria-label": "Save",
                onClick: async () => {
                  const { data } = await api(`/api/items/${encodeURIComponent(item.id)}/history/${i}`, {
                    method: "PATCH",
                    body: { status: eSel.value, date: eDate.value, note: eNote.value },
                  });
                  if (data.ok) {
                    state.editingHistoryIdx = null;
                    showToast("History entry updated");
                    await reloadCatalog({ patchItemId: item.id });
                  } else {
                    showToast(data.error || "Update failed", true);
                  }
                },
              }, [svgIcon(["M20 6L9 17l-5-5"], 14)]),
              h("button", {
                type: "button",
                className: "circle-action-btn is-cancel",
                title: "Cancel",
                "aria-label": "Cancel",
                onClick: () => { state.editingHistoryIdx = null; renderModal(item); },
              }, [svgIcon(["M18 6L6 18", "M6 6l12 12"], 14)]),
            ]),
          ])
        );
      } else {
        const canDrag = canEdit && hist.length > 1;
        const rowEl = h("div", {
          className: `history-item${canDrag ? " is-draggable" : ""}`,
          draggable: canDrag ? "true" : "false",
        }, [
          h("div", { className: "history-item-main" }, [
            canDrag ? h("span", { className: "history-drag-handle", "aria-hidden": "true", title: "Drag to reorder" }, "⋮⋮") : null,
            h("span", { className: `status-badge st-${eStatus}` }, statusLabel(eStatus, item.type)),
            h("span", { className: "history-date" }, formatDate(entry.at) || entry.at),
            entry.note ? h("span", { className: "history-note" }, entry.note) : null,
          ]),
          canEdit
            ? h("div", { className: "history-actions" }, [
                h("button", {
                  type: "button",
                  className: "icon-xs",
                  title: "Edit date / status",
                  onClick: () => { state.editingHistoryIdx = i; renderModal(item); },
                }, svgIcon(["M16.5 3.5a2.12 2.12 0 1 1 3 3L7 19l-4 1 1-4Z"], 11)),
                hist.length > 1
                  ? h("button", {
                      type: "button",
                      className: "icon-xs danger",
                      title: "Delete entry",
                      onClick: async () => {
                        const { data } = await api(`/api/items/${encodeURIComponent(item.id)}/history/${i}`, { method: "DELETE" });
                        if (data.ok) {
                          showToast("History entry removed");
                          await reloadCatalog({ patchItemId: item.id });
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
              await reloadCatalog({ patchItemId: item.id });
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

  function syncModalTopbar(isEdit, isTrashedItem = false) {
    els.modalPrev.hidden = isEdit;
    els.modalNext.hidden = isEdit;
    els.modalClose.hidden = isEdit;
    if (isEdit) {
      els.modalZoomBtn.hidden = true;
      els.modalRefreshBtn.hidden = true;
      els.modalEditBtn.hidden = true;
    } else {
      els.modalRefreshBtn.hidden = !state.serverOnline || isTrashedItem;
      els.modalEditBtn.hidden = !state.serverOnline || isTrashedItem;
    }
    els.modalEditLeft.hidden = !isEdit;
    els.modalEditRight.hidden = !isEdit;
    if (!isEdit) {
      els.modalEditLeft.innerHTML = "";
      els.modalEditRight.innerHTML = "";
    }
  }

  // ---- Markdown Renderer & Live-Formatted Editor (Personal Notes) ----

  function escapeHtmlText(text) {
    return String(text || "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  function trimAutolinkTrailing(rawUrl) {
    let url = rawUrl;
    let trail = "";
    while (url.length > 0) {
      const ch = url[url.length - 1];
      if (".,;:!?".includes(ch)) { trail = ch + trail; url = url.slice(0, -1); }
      else if (ch === ")" && (url.match(/\)/g) || []).length > (url.match(/\(/g) || []).length) {
        trail = ch + trail; url = url.slice(0, -1);
      } else break;
    }
    return { url, trail };
  }

  function findClosingDelim(text, from, delim) {
    let idx = from;
    while (idx < text.length) {
      if (text[idx] === "\\") { idx += 2; continue; }
      if (text[idx] === "`") {
        let ticks = 0;
        while (idx + ticks < text.length && text[idx + ticks] === "`") ticks++;
        const closeTick = text.indexOf("`".repeat(ticks), idx + ticks);
        if (closeTick !== -1) { idx = closeTick + ticks; continue; }
      }
      if (text.startsWith(delim, idx)) {
        const prev = idx > 0 ? text[idx - 1] : "";
        const next = idx + delim.length < text.length ? text[idx + delim.length] : "";
        if (delim[0] === "_" && /[a-zA-Z0-9]/.test(next)) { idx += 1; continue; }
        if (prev && !/\s/.test(prev)) {
          if (delim.length === 1 && (prev === delim || next === delim)) { idx += 1; continue; }
          if (delim.length === 2 && next === delim[0] && text.slice(from, idx).includes(delim[0])) { idx += 1; continue; }
          return idx;
        }
      }
      idx += 1;
    }
    return -1;
  }

  function findMarkdownLinkEnd(text, start) {
    let depth = 0;
    let i = start;
    while (i < text.length) {
      if (text[i] === "\\") { i += 2; continue; }
      if (text[i] === "[") depth++;
      else if (text[i] === "]") { depth--; if (depth === 0) break; }
      i++;
    }
    if (i >= text.length || text[i + 1] !== "(") return null;
    const labelEnd = i;
    let j = i + 2;
    let parens = 1;
    while (j < text.length && parens > 0) {
      if (text[j] === "\\") { j += 2; continue; }
      if (text[j] === "(") parens++;
      else if (text[j] === ")") parens--;
      j++;
    }
    if (parens !== 0) return null;
    return { label: text.slice(start + 1, labelEnd), url: text.slice(labelEnd + 2, j - 1), end: j };
  }

  function tokenizeMarkdownInline(text, callbacks) {
    const src = String(text || "");
    let i = 0;
    let buf = "";
    const flush = () => { if (buf) { callbacks.text(buf); buf = ""; } };
    while (i < src.length) {
      const ch = src[i];
      if (ch === "\\" && i + 1 < src.length && /[\\*_`#\[\]()~>+\-.!]/.test(src[i + 1])) {
        flush(); callbacks.escape(src[i + 1]); i += 2; continue;
      }
      if (ch === "`") {
        let ticks = 0;
        while (i + ticks < src.length && src[i + ticks] === "`") ticks++;
        const fence = "`".repeat(ticks);
        const close = src.indexOf(fence, i + ticks);
        if (close !== -1 && close > i + ticks) {
          flush(); callbacks.code(fence, src.slice(i + ticks, close)); i = close + ticks; continue;
        }
        buf += fence; i += ticks; continue;
      }
      if (ch === "[") {
        const parsed = findMarkdownLinkEnd(src, i);
        if (parsed) { flush(); callbacks.link(parsed.label, parsed.url); i = parsed.end; continue; }
      }
      if (ch === "h" && (src.startsWith("https://", i) || src.startsWith("http://", i))) {
        const prev = i > 0 ? src[i - 1] : "";
        if (!prev || /[\s(<>"']/.test(prev)) {
          const m = src.slice(i).match(/^https?:\/\/[^\s<>"']+/);
          if (m) {
            const { url, trail } = trimAutolinkTrailing(m[0]);
            if (url.length > 8) { flush(); callbacks.autolink(url); if (trail) buf += trail; i += m[0].length; continue; }
          }
        }
      }
      let matched = false;
      for (const [delim, fnName] of [["***", "boldItalic"], ["___", "boldItalic"], ["**", "bold"], ["__", "bold"], ["~~", "strike"], ["*", "italic"], ["_", "italic"]]) {
        if (src.startsWith(delim, i)) {
          const prev = i > 0 ? src[i - 1] : "";
          const next = src[i + delim.length] || "";
          const okSingle = delim.length !== 1 || next !== ch;
          const okUnderscore = delim[0] !== "_" || !/[a-zA-Z0-9]/.test(prev);
          if (next && !/\s/.test(next) && okSingle && okUnderscore) {
            const close = findClosingDelim(src, i + delim.length, delim);
            if (close > i + delim.length) {
              flush();
              callbacks[fnName](delim, src.slice(i + delim.length, close));
              i = close + delim.length;
              matched = true;
              break;
            }
          }
        }
      }
      if (matched) continue;
      buf += ch; i += 1;
    }
    flush();
  }

  function appendMarkdownInline(parent, text, itemCtx = null) {
    tokenizeMarkdownInline(text, {
      text: (t) => parent.appendChild(document.createTextNode(t)),
      escape: (ch) => parent.appendChild(document.createTextNode(ch)),
      code: (_f, body) => parent.appendChild(h("code", { className: "md-inline-code" }, body)),
      link: (label, rawUrl) => {
        const safe = safeHttpUrl(rawUrl.trim());
        if (!safe) { parent.appendChild(document.createTextNode(`[${label}](${rawUrl})`)); return; }
        const a = h("a", itemLinkProps(itemCtx, safe, { className: "md-link", title: safe }));
        appendMarkdownInline(a, label, itemCtx);
        parent.appendChild(a);
      },
      autolink: (rawUrl) => {
        const safe = safeHttpUrl(rawUrl);
        if (!safe) { parent.appendChild(document.createTextNode(rawUrl)); return; }
        parent.appendChild(h("a", itemLinkProps(itemCtx, safe, { className: "md-link", title: safe }), rawUrl));
      },
      boldItalic: (_d, inner) => { const em = h("em"); appendMarkdownInline(em, inner, itemCtx); parent.appendChild(h("strong", {}, [em])); },
      bold: (_d, inner) => { const s = h("strong"); appendMarkdownInline(s, inner, itemCtx); parent.appendChild(s); },
      italic: (_d, inner) => { const e = h("em"); appendMarkdownInline(e, inner, itemCtx); parent.appendChild(e); },
      strike: (_d, inner) => { const d = h("del"); appendMarkdownInline(d, inner, itemCtx); parent.appendChild(d); },
    });
  }

  function matchListItem(line) {
    const u = line.match(/^(\s*)([-*+])\s+(.*)$/);
    if (u) {
      const indent = u[1].replace(/\t/g, "  ").length;
      const task = u[3].match(/^\[([ xX\-cC])\]\s+(.*)$/);
      if (task) {
        const marker = task[1].toLowerCase();
        const taskState = marker === "x" ? "checked" : marker === "-" ? "partial" : marker === "c" ? "cancelled" : "unchecked";
        return { kind: "ul", indent, isTask: true, checked: taskState === "checked", taskState, content: task[2] };
      }
      return { kind: "ul", indent, isTask: false, checked: false, taskState: "", content: u[3] };
    }
    const o = line.match(/^(\s*)(\d+)\.\s+(.*)$/);
    if (o) return { kind: "ol", indent: o[1].replace(/\t/g, "  ").length, isTask: false, checked: false, content: o[3] };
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
      if (!line.trim()) { i++; continue; }
      const fenceMatch = line.match(/^\s*```([\w+-]*)\s*$/);
      if (fenceMatch) {
        const lang = fenceMatch[1] || "";
        const codeLines = [];
        i++;
        while (i < lines.length && !/^\s*```\s*$/.test(lines[i])) { codeLines.push(lines[i]); i++; }
        if (i < lines.length) i++;
        container.appendChild(h("pre", { className: "md-codeblock" }, [lang ? h("span", { className: "md-code-lang" }, lang) : null, h("code", {}, codeLines.join("\n"))]));
        continue;
      }
      if (isMarkdownHr(line)) { container.appendChild(h("hr", { className: "md-hr" })); i++; continue; }
      const hm = line.match(/^(#{1,6})\s+(.+?)(?:\s+#+)?$/);
      if (hm) { const el = h(`h${hm[1].length}`, { className: `md-h md-h${hm[1].length}` }); appendMarkdownInline(el, hm[2], itemCtx); container.appendChild(el); i++; continue; }
      if (/^\s{0,3}>(?:\s?|$)/.test(line)) {
        const qLines = [];
        while (i < lines.length && /^\s{0,3}>(?:\s?|$)/.test(lines[i])) { qLines.push(lines[i].replace(/^\s{0,3}>\s?/, "")); i++; }
        const bq = h("blockquote", { className: "md-blockquote" });
        renderMarkdownBlocks(bq, qLines.join("\n"), itemCtx);
        container.appendChild(bq);
        continue;
      }
      const firstList = matchListItem(line);
      if (firstList) {
        const root = h(firstList.kind, { className: firstList.kind === "ol" ? "md-ol" : "md-ul" });
        const stack = [{ indent: firstList.indent, el: root, kind: firstList.kind }];
        container.appendChild(root);
        while (i < lines.length) {
          const item = matchListItem(lines[i]);
          if (!item) break;
          while (stack.length > 1 && item.indent < stack[stack.length - 1].indent) stack.pop();
          let current = stack[stack.length - 1];
          if (item.indent > current.indent) {
            const parentLi = current.el.lastElementChild;
            if (parentLi) {
              const nested = h(item.kind, { className: item.kind === "ol" ? "md-ol" : "md-ul" });
              parentLi.appendChild(nested);
              current = { indent: item.indent, el: nested, kind: item.kind };
              stack.push(current);
            }
          } else if (item.kind !== current.kind && stack.length === 1) break;
          const sc = item.taskState === "checked" ? " is-checked" : item.taskState === "partial" ? " is-partial" : item.taskState === "cancelled" ? " is-cancelled" : "";
          const li = h("li", { className: item.isTask ? `md-task-item${sc}` : "md-li" });
          if (item.isTask) {
            if (item.taskState === "partial") li.appendChild(h("span", { className: "md-checkbox md-checkbox-partial" }, [svgIcon(["M5 12h14"], 9)]));
            else if (item.taskState === "cancelled") li.appendChild(h("span", { className: "md-checkbox md-checkbox-cancelled" }, [svgIcon(["M6 6l12 12", "M18 6L6 18"], 9)]));
            else li.appendChild(h("input", { type: "checkbox", className: "md-checkbox", checked: item.checked, disabled: true }));
            const span = h("span", { className: "md-task-text" });
            appendMarkdownInline(span, item.content, itemCtx);
            li.appendChild(span);
          } else appendMarkdownInline(li, item.content, itemCtx);
          current.el.appendChild(li);
          i++;
        }
        continue;
      }
      const pLines = [];
      while (i < lines.length) {
        const cur = lines[i];
        if (!cur.trim() || /^\s*```/.test(cur) || isMarkdownHr(cur) || /^#{1,6}\s+/.test(cur) || /^\s{0,3}>(?:\s?|$)/.test(cur) || matchListItem(cur)) break;
        pLines.push(cur); i++;
      }
      const p = h("p", { className: "md-p" });
      pLines.forEach((pl, idx) => { if (idx > 0) p.appendChild(document.createElement("br")); appendMarkdownInline(p, pl, itemCtx); });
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
      escape: (ch) => { out += `<span class="md-tok-mark">\\</span>${escapeHtmlText(ch)}`; },
      code: (f, body) => { const ef = escapeHtmlText(f); out += `<span class="md-tok-code"><span class="md-tok-mark">${ef}</span>${escapeHtmlText(body)}<span class="md-tok-mark">${ef}</span></span>`; },
      link: (label, url) => { out += `<span class="md-tok-mark">[</span><span class="md-tok-link">${highlightMarkdownInlineHtml(label)}</span><span class="md-tok-mark">](</span><span class="md-tok-url">${escapeHtmlText(url)}</span><span class="md-tok-mark">)</span>`; },
      autolink: (url) => { out += `<span class="md-tok-url">${escapeHtmlText(url)}</span>`; },
      boldItalic: (d, inner) => { const ed = escapeHtmlText(d); out += `<span class="md-tok-mark">${ed}</span><span class="md-tok-bold md-tok-italic">${highlightMarkdownInlineHtml(inner)}</span><span class="md-tok-mark">${ed}</span>`; },
      bold: (d, inner) => { const ed = escapeHtmlText(d); out += `<span class="md-tok-mark">${ed}</span><span class="md-tok-bold">${highlightMarkdownInlineHtml(inner)}</span><span class="md-tok-mark">${ed}</span>`; },
      italic: (d, inner) => { const ed = escapeHtmlText(d); out += `<span class="md-tok-mark">${ed}</span><span class="md-tok-italic">${highlightMarkdownInlineHtml(inner)}</span><span class="md-tok-mark">${ed}</span>`; },
      strike: (d, inner) => { const ed = escapeHtmlText(d); out += `<span class="md-tok-mark">${ed}</span><span class="md-tok-strike">${highlightMarkdownInlineHtml(inner)}</span><span class="md-tok-mark">${ed}</span>`; },
    });
    return out;
  }

  function computeEditorLineBlocks(lines) {
    const blocks = [];
    let inFence = false;
    for (const line of lines) {
      if (/^\s*```[\w+-]*\s*$/.test(line)) { inFence = !inFence; blocks.push({ className: "md-line md-line-code", html: `<span class="md-tok-mark">${escapeHtmlText(line)}</span>` }); continue; }
      if (inFence) { blocks.push({ className: "md-line md-line-code", html: line ? escapeHtmlText(line) : "<br>" }); continue; }
      if (line === "") { blocks.push({ className: "md-line", html: "<br>" }); continue; }
      if (isMarkdownHr(line)) { blocks.push({ className: "md-line md-line-hr", html: `<span class="md-tok-mark">${escapeHtmlText(line)}</span>` }); continue; }
      const hm = line.match(/^(#{1,6})(\s+)(.*)$/);
      if (hm) { blocks.push({ className: `md-line md-line-h md-line-h${hm[1].length}`, html: `<span class="md-tok-mark md-tok-hmark">${escapeHtmlText(hm[1] + hm[2])}</span>${highlightMarkdownInlineHtml(hm[3])}` }); continue; }
      const qm = line.match(/^(\s{0,3}>\s?)(.*)$/);
      if (qm) { blocks.push({ className: "md-line md-line-quote", html: `<span class="md-tok-mark">${escapeHtmlText(qm[1])}</span>${highlightMarkdownInlineHtml(qm[2])}` }); continue; }
      const tm = line.match(/^(\s*)([-*+])(\s+)(\[[ xX\-cC]\])(\s*)(.*)$/);
      if (tm) {
        const m = tm[4][1].toLowerCase();
        const sc = m === "x" ? " is-checked" : m === "-" ? " is-partial" : m === "c" ? " is-cancelled" : "";
        blocks.push({ className: `md-line md-line-task${sc}`, html: `${escapeHtmlText(tm[1])}<span class="md-tok-mark md-tok-bullet">${escapeHtmlText(tm[2])}</span>${escapeHtmlText(tm[3])}<span class="md-tok-check${sc}">${escapeHtmlText(tm[4])}</span>${escapeHtmlText(tm[5])}<span class="md-task-live">${highlightMarkdownInlineHtml(tm[6])}</span>` });
        continue;
      }
      const um = line.match(/^(\s*)([-*+])(\s+)(.*)$/) || line.match(/^(\s*)(\d+\.)(\s+)(.*)$/);
      if (um) { blocks.push({ className: "md-line", html: `${escapeHtmlText(um[1])}<span class="md-tok-mark md-tok-bullet">${escapeHtmlText(um[2])}</span>${escapeHtmlText(um[3])}${highlightMarkdownInlineHtml(um[4])}` }); continue; }
      blocks.push({ className: "md-line", html: highlightMarkdownInlineHtml(line) });
    }
    return blocks;
  }

  function createMarkdownEditor({ value = "", placeholder = "Write notes in Markdown…", label = "Personal Notes" } = {}) {
    const initial = String(value || "").replace(/\r\n?/g, "\n");
    let composing = false;
    let isPreview = false;
    let currentValue = initial;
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
    const preview = h("div", { className: "md-editor-preview modal-notes-body", hidden: true });

    const readDomState = () => {
      const sel = window.getSelection();
      const hasSel = sel && sel.rangeCount > 0 && surface.contains(sel.anchorNode) && surface.contains(sel.focusNode);
      const aNode = hasSel ? sel.anchorNode : null;
      const aOff = hasSel ? sel.anchorOffset : 0;
      const fNode = hasSel ? sel.focusNode : null;
      const fOff = hasSel ? sel.focusOffset : 0;
      let text = "", aPos = null, fPos = null;
      const chk = (n, o) => { if (hasSel && n === aNode && o === aOff) aPos = text.length; if (hasSel && n === fNode && o === fOff) fPos = text.length; };
      const walk = (el, isTop) => {
        for (let i = 0; i < el.childNodes.length; i++) {
          chk(el, i);
          const c = el.childNodes[i];
          if (c.nodeType === 3) {
            if (hasSel && c === aNode) aPos = text.length + Math.min(aOff, c.nodeValue.length);
            if (hasSel && c === fNode) fPos = text.length + Math.min(fOff, c.nodeValue.length);
            text += c.nodeValue;
          } else if (c.nodeType === 1) {
            if (c.tagName === "BR") { if (!(!isTop && el.childNodes.length === 1)) text += "\n"; }
            else if (isTop && /^(DIV|P|H[1-6]|LI|BLOCKQUOTE|PRE)$/.test(c.tagName)) { if (i > 0) text += "\n"; walk(c, false); }
            else if (!isTop && (c.tagName === "DIV" || c.tagName === "P")) { text += "\n"; walk(c, false); }
            else walk(c, false);
          }
        }
        chk(el, el.childNodes.length);
      };
      walk(surface, true);
      text = text.replace(/\u00a0/g, " ");
      const start = aPos !== null && fPos !== null ? Math.min(aPos, fPos) : text.length;
      const end = aPos !== null && fPos !== null ? Math.max(aPos, fPos) : start;
      return { value: text, start, end, hasSel };
    };

    const resolveOffset = (target) => {
      const ch = surface.children;
      if (ch.length === 0) return { node: surface, offset: 0 };
      let rem = Math.max(0, target);
      for (let i = 0; i < ch.length; i++) {
        const lineEl = ch[i];
        const len = lineEl.textContent.length;
        if (rem <= len || i === ch.length - 1) {
          if (len === 0) return { node: lineEl, offset: 0 };
          const w = document.createTreeWalker(lineEl, NodeFilter.SHOW_TEXT);
          let cur;
          while ((cur = w.nextNode())) {
            if (rem <= cur.nodeValue.length) return { node: cur, offset: rem };
            rem -= cur.nodeValue.length;
          }
          return { node: lineEl, offset: lineEl.childNodes.length };
        }
        rem -= len + 1;
      }
      const last = ch[ch.length - 1];
      return { node: last, offset: last.childNodes.length };
    };

    const setSel = (start, end = start) => {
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

    const syncSurface = (val, restore = null) => {
      const norm = String(val || "").replace(/\r\n?/g, "\n");
      const blocks = computeEditorLineBlocks(norm.split("\n"));
      currentValue = norm;
      const rebuild = surface.children.length !== blocks.length || Array.from(surface.childNodes).some((n) => n.nodeType !== 1 || n.tagName !== "DIV");
      let changed = false;
      if (rebuild) {
        surface.innerHTML = "";
        for (const blk of blocks) {
          const d = document.createElement("div"); d.className = blk.className; d.innerHTML = blk.html; surface.appendChild(d);
        }
        changed = true;
      } else {
        for (let i = 0; i < blocks.length; i++) {
          const d = surface.children[i], blk = blocks[i];
          if (d.className !== blk.className) { d.className = blk.className; changed = true; }
          if (d.innerHTML !== blk.html) { d.innerHTML = blk.html; changed = true; }
        }
      }
      surface.dataset.empty = norm === "" ? "true" : "false";
      if (restore && changed) setSel(restore.start, restore.end);
      if (isPreview) {
        preview.innerHTML = "";
        if (norm.trim()) preview.appendChild(renderMarkdown(norm));
        else preview.appendChild(h("span", { className: "md-preview-empty" }, "Nothing to preview yet."));
      }
    };

    const pushHist = (snap, immediate = false) => {
      const commit = () => {
        if (history[historyIdx]?.value === snap.value) return;
        history.splice(historyIdx + 1);
        history.push(snap);
        if (history.length > 100) history.shift();
        historyIdx = history.length - 1;
      };
      clearTimeout(historyTimer);
      if (immediate) commit(); else historyTimer = setTimeout(commit, 260);
    };

    const applyEdit = (nextVal, s, e = s) => { syncSurface(nextVal, { start: s, end: e }); setSel(s, e); surface.focus(); pushHist({ value: nextVal, start: s, end: e }, true); };

    const wrapSelection = (before, after = before, ph = "") => {
      const st = isPreview ? { value: currentValue, start: currentValue.length, end: currentValue.length } : readDomState();
      if (isPreview) setMode(false);
      const sel = st.value.slice(st.start, st.end);
      if (st.value.slice(Math.max(0, st.start - before.length), st.start) === before && st.value.slice(st.end, st.end + after.length) === after) {
        applyEdit(st.value.slice(0, st.start - before.length) + sel + st.value.slice(st.end + after.length), st.start - before.length, st.end - before.length);
        return;
      }
      const inner = sel || ph;
      applyEdit(st.value.slice(0, st.start) + before + inner + after + st.value.slice(st.end), st.start + before.length, st.start + before.length + inner.length);
    };

    const toggleLinePrefix = (prefix, { cycleHeading = false } = {}) => {
      if (isPreview) setMode(false);
      const st = readDomState();
      const ls = st.value.lastIndexOf("\n", st.start - 1) + 1;
      const nl = st.value.indexOf("\n", st.end);
      const le = nl === -1 ? st.value.length : nl;
      let df = 0, dt = 0;
      const out = st.value.slice(ls, le).split("\n").map((line, idx) => {
        let next;
        if (cycleHeading) {
          const hm = line.match(/^(#{1,3})\s+/);
          next = !hm ? `## ${line}` : hm[1] === "##" ? `### ${line.slice(hm[0].length)}` : hm[1] === "###" ? `# ${line.slice(hm[0].length)}` : line.slice(hm[0].length);
        } else next = line.startsWith(prefix) ? line.slice(prefix.length) : prefix + line;
        const d = next.length - line.length;
        if (idx === 0) df = d;
        dt += d;
        return next;
      });
      applyEdit(st.value.slice(0, ls) + out.join("\n") + st.value.slice(le), Math.max(ls, st.start + df), Math.max(ls, st.end + dt));
    };

    surface.addEventListener("compositionstart", () => { composing = true; });
    surface.addEventListener("compositionend", () => { composing = false; const st = readDomState(); syncSurface(st.value, st.hasSel ? st : null); pushHist(st); });
    surface.addEventListener("input", (e) => { if (composing || e.isComposing) return; const st = readDomState(); syncSurface(st.value, st.hasSel ? st : null); pushHist(st); });
    surface.addEventListener("paste", (e) => { e.preventDefault(); const p = (e.clipboardData?.getData("text/plain") || "").replace(/\r\n?/g, "\n"); const st = readDomState(); applyEdit(st.value.slice(0, st.start) + p + st.value.slice(st.end), st.start + p.length); });
    surface.addEventListener("keydown", (e) => {
      const mod = e.metaKey || e.ctrlKey;
      const key = e.key.toLowerCase();
      if (mod && key === "z") {
        e.preventDefault();
        clearTimeout(historyTimer);
        const target = e.shiftKey ? historyIdx + 1 : historyIdx - 1;
        if (target >= 0 && target < history.length) { historyIdx = target; const sn = history[historyIdx]; syncSurface(sn.value, sn); setSel(sn.start, sn.end); }
        return;
      }
      if (mod && key === "b") { e.preventDefault(); wrapSelection("**", "**", "bold"); return; }
      if (mod && key === "i") { e.preventDefault(); wrapSelection("_", "_", "italic"); return; }
      if (mod && key === "e") { e.preventDefault(); wrapSelection("`", "`", "code"); return; }
      if (mod && key === "k") { e.preventDefault(); openLinkBar(); return; }
      if (e.key === "Enter" && !e.isComposing && !composing && !mod && !e.shiftKey) {
        e.preventDefault();
        const st = readDomState();
        applyEdit(st.value.slice(0, st.start) + "\n" + st.value.slice(st.end), st.start + 1);
      }
    });

    let savedSel = null;
    const linkTextIn = h("input", { type: "text", className: "md-link-input", placeholder: "Label (optional)", "aria-label": "Link label" });
    const linkUrlIn = h("input", { type: "url", className: "md-link-input is-url", placeholder: "https://…", "aria-label": "Link URL" });
    const linkErr = h("span", { className: "md-link-err", hidden: true });
    const linkBar = h("div", { className: "md-link-bar", hidden: true });

    const closeLinkBar = ({ refocus = false } = {}) => {
      linkBar.hidden = true;
      linkErr.hidden = true;
      linkErr.textContent = "";
      if (refocus && !isPreview) {
        surface.focus();
        if (savedSel) setSel(savedSel.start, savedSel.end);
      }
      savedSel = null;
    };

    const insertLinkFromBar = () => {
      const rawUrl = linkUrlIn.value.trim();
      const candidate = rawUrl && !/^[a-zA-Z][a-zA-Z0-9+.-]*:/.test(rawUrl) && rawUrl.includes(".") ? `https://${rawUrl}` : rawUrl;
      const safe = safeHttpUrl(candidate);
      if (!safe) {
        linkErr.textContent = "Enter a valid http(s) URL";
        linkErr.hidden = false;
        linkUrlIn.focus();
        return;
      }
      const lbl = linkTextIn.value.trim() || deriveLinkLabel(safe);
      const st = savedSel || { value: currentValue, start: currentValue.length, end: currentValue.length };
      const md = `[${lbl}](${safe})`;
      const next = st.value.slice(0, st.start) + md + st.value.slice(st.end);
      const caret = st.start + md.length;
      linkBar.hidden = true;
      linkErr.hidden = true;
      savedSel = null;
      applyEdit(next, caret, caret);
    };

    const openLinkBar = () => {
      if (!linkBar.hidden) { closeLinkBar({ refocus: true }); return; }
      if (isPreview) setMode(false);
      savedSel = readDomState();
      const selected = savedSel.value.slice(savedSel.start, savedSel.end).trim();
      const selUrl = safeHttpUrl(selected);
      linkErr.hidden = true;
      linkErr.textContent = "";
      if (selUrl) {
        linkTextIn.value = "";
        linkUrlIn.value = selUrl;
        linkBar.hidden = false;
        linkTextIn.focus();
      } else {
        linkTextIn.value = selected;
        linkUrlIn.value = "";
        linkBar.hidden = false;
        linkUrlIn.focus();
      }
    };

    for (const inp of [linkTextIn, linkUrlIn]) {
      inp.addEventListener("input", () => { if (!linkErr.hidden) { linkErr.hidden = true; linkErr.textContent = ""; } });
      inp.addEventListener("keydown", (e) => {
        if (e.key === "Enter") { e.preventDefault(); e.stopPropagation(); insertLinkFromBar(); }
        else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); closeLinkBar({ refocus: true }); }
      });
    }
    linkBar.appendChild(linkTextIn);
    linkBar.appendChild(linkUrlIn);
    linkBar.appendChild(h("button", { type: "button", className: "md-link-btn is-insert", onClick: insertLinkFromBar }, "Insert"));
    linkBar.appendChild(h("button", { type: "button", className: "md-link-btn pill-btn", onClick: () => closeLinkBar({ refocus: true }) }, "Cancel"));
    linkBar.appendChild(linkErr);

    const writeTab = h("button", { type: "button", className: "md-mode-btn active", onClick: () => setMode(false) }, "Write");
    const previewTab = h("button", { type: "button", className: "md-mode-btn", onClick: () => setMode(true) }, "Preview");
    const mkTool = (text, title, onClick, cls = "") =>
      h("button", { type: "button", className: `md-tool-btn${cls ? ` ${cls}` : ""}`, title, onMousedown: (e) => e.preventDefault(), onClick }, text);
    const toolGroup = h("div", { className: "md-tool-group" }, [
      mkTool("H", "Cycle heading", () => toggleLinePrefix("", { cycleHeading: true }), "is-heading"),
      mkTool("B", "Bold (⌘B)", () => wrapSelection("**", "**", "bold"), "is-bold"),
      mkTool("I", "Italic (⌘I)", () => wrapSelection("_", "_", "italic"), "is-italic"),
      mkTool("</>", "Code (⌘E)", () => wrapSelection("`", "`", "code"), "is-mono"),
      mkTool(svgIcon(["M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71", "M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"], 13), "Insert link (⌘K)", openLinkBar, "is-link"),
      mkTool("•", "Bullet list", () => toggleLinePrefix("- ")),
      mkTool("☐", "Checklist", () => toggleLinePrefix("- [ ] ")),
      mkTool("❝", "Quote", () => toggleLinePrefix("> ")),
    ]);

    const setMode = (pv) => {
      isPreview = Boolean(pv);
      writeTab.classList.toggle("active", !isPreview);
      previewTab.classList.toggle("active", isPreview);
      surface.hidden = isPreview;
      preview.hidden = !isPreview;
      toolGroup.hidden = isPreview;
      if (isPreview) closeLinkBar();
      if (isPreview) {
        preview.innerHTML = "";
        if (currentValue.trim()) preview.appendChild(renderMarkdown(currentValue));
        else preview.appendChild(h("span", { className: "md-preview-empty" }, "Nothing to preview yet."));
      } else surface.focus();
    };

    const el = h("div", { className: "md-editor" }, [
      h("div", { className: "md-editor-toolbar" }, [toolGroup, h("div", { className: "md-mode-switch" }, [writeTab, previewTab])]),
      linkBar,
      surface,
      preview,
    ]);
    syncSurface(initial);
    return { el, getValue: () => currentValue };
  }

  const FOLDER_SEGMENT_MAX = 30;

  function getFolderSegmentAtCursor(value, cursorPos) {
    const str = String(value || "");
    const pos = Math.max(0, Math.min(str.length, typeof cursorPos === "number" ? cursorPos : str.length));
    const segStart = str.lastIndexOf("/", pos - 1) + 1;
    const nextSlash = str.indexOf("/", pos);
    const segEnd = nextSlash === -1 ? str.length : nextSlash;
    const segment = str.slice(segStart, segEnd).trim();
    return { segment, length: segment.length };
  }

  function findOverlongFolderSegment(value, allowedExisting = null) {
    const parts = String(value || "").split("/").map((p) => p.trim()).filter(Boolean);
    for (const part of parts) {
      if (part.length > FOLDER_SEGMENT_MAX && !(allowedExisting && allowedExisting.has(part))) {
        return part;
      }
    }
    return null;
  }

  let _beepAudioCtx = null;
  function playLimitBeep() {
    try {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return;
      if (!_beepAudioCtx) _beepAudioCtx = new AudioCtx();
      if (_beepAudioCtx.state === "suspended") _beepAudioCtx.resume().catch(() => {});
      const now = _beepAudioCtx.currentTime;
      for (let i = 0; i < 2; i++) {
        const osc = _beepAudioCtx.createOscillator();
        const gain = _beepAudioCtx.createGain();
        const start = now + i * 0.085;
        osc.type = "sine";
        osc.frequency.setValueAtTime(i === 0 ? 540 : 420, start);
        gain.gain.setValueAtTime(0.0001, start);
        gain.gain.exponentialRampToValueAtTime(0.07, start + 0.01);
        gain.gain.exponentialRampToValueAtTime(0.0001, start + 0.075);
        osc.connect(gain);
        gain.connect(_beepAudioCtx.destination);
        osc.start(start);
        osc.stop(start + 0.08);
      }
    } catch {}
  }

  function createFolderCounter(input, allowedExisting = null) {
    const counterEl = h("div", { className: "folder-char-count", "aria-live": "polite" }, `0 / ${FOLDER_SEGMENT_MAX}`);
    const update = () => {
      const { length } = getFolderSegmentAtCursor(input.value, input.selectionStart);
      counterEl.textContent = `${length} / ${FOLDER_SEGMENT_MAX}`;
      counterEl.classList.toggle("is-over", length > FOLDER_SEGMENT_MAX);
      if (input.classList.contains("is-invalid") && !findOverlongFolderSegment(input.value, allowedExisting)) {
        input.classList.remove("is-invalid");
      }
    };
    const triggerLimitFeedback = () => {
      playLimitBeep();
      counterEl.classList.remove("is-blink");
      void counterEl.offsetWidth;
      counterEl.classList.add("is-blink");
    };
    counterEl.addEventListener("animationend", () => counterEl.classList.remove("is-blink"));
    input.addEventListener("beforeinput", (e) => {
      if (e.inputType !== "insertText" && e.inputType !== "insertCompositionText") return;
      const inserted = e.data || "";
      if (!inserted || inserted === "/") return;
      const start = input.selectionStart ?? input.value.length;
      const end = input.selectionEnd ?? start;
      const next = input.value.slice(0, start) + inserted + input.value.slice(end);
      if (findOverlongFolderSegment(next, allowedExisting)) {
        e.preventDefault();
        triggerLimitFeedback();
      }
    });
    input.addEventListener("paste", (e) => {
      const text = e.clipboardData?.getData("text") || "";
      if (!text) return;
      const start = input.selectionStart ?? input.value.length;
      const end = input.selectionEnd ?? start;
      const next = input.value.slice(0, start) + text + input.value.slice(end);
      const overlong = findOverlongFolderSegment(next, allowedExisting);
      if (overlong) {
        e.preventDefault();
        triggerLimitFeedback();
        showToast(`Folder name "${overlong}" exceeds ${FOLDER_SEGMENT_MAX} characters (${overlong.length}/${FOLDER_SEGMENT_MAX})`, true);
      }
    });
    for (const evt of ["input", "keyup", "click", "mouseup", "select", "focus"]) {
      input.addEventListener(evt, update);
    }
    update();
    return counterEl;
  }

  function bindUrlPasteRedirect(titleIn, urlIn) {
    titleIn.addEventListener("paste", (e) => {
      const pasted = (e.clipboardData?.getData("text") || "").trim();
      if (!pasted) return;
      const url = safeHttpUrl(pasted);
      if (!url) return;
      e.preventDefault();
      urlIn.value = url;
      urlIn.dispatchEvent(new Event("input", { bubbles: true }));
      urlIn.focus();
      try { urlIn.setSelectionRange(url.length, url.length); } catch {}
    });
  }

  function renderModalEditForm(item) {
    els.modalCard.classList.remove("is-wide-view");
    els.modalBody.className = "modal-body layout-wide";
    els.modalBody.innerHTML = "";
    syncModalTopbar(true);

    const titleIn = h("input", { type: "text", value: item.title || "", required: true });
    const folderIn = h("input", { type: "text", value: item.folder || "" });
    const origFolderSegments = new Set(String(item.folder || "").split("/").map((p) => p.trim()).filter(Boolean));
    const folderCounter = createFolderCounter(folderIn, origFolderSegments);
    const urlIn = h("input", { type: "url", value: item.url || "", placeholder: "Primary source URL (optional)" });
    const yearIn = h("input", { type: "number", value: item.year || "", min: 1880, max: 2100 });
    const ratingIn = h("input", { type: "number", step: "0.1", min: 0, max: 10, value: item.rating ?? "" });
    const addedIn = h("input", { type: "date", value: toInputDate(item.added_at) });
    const metaIn = h("input", { type: "text", value: item.meta || "" });
    const tagsIn = h("input", { type: "text", value: (item.tags || []).join(", "), placeholder: "comma-separated tags" });
    const urlLabelIn = h("input", { type: "text", value: item.url_label || "", placeholder: deriveLinkLabel(urlIn.value) || "Auto label" });
    urlIn.addEventListener("input", () => { urlLabelIn.placeholder = deriveLinkLabel(urlIn.value) || "Auto label"; });
    bindUrlPasteRedirect(titleIn, urlIn);
    const summaryIn = h("textarea", {}, item.summary || "");
    const notesEditor = createMarkdownEditor({ value: item.notes || "", label: "Personal Notes" });

    let selectedType = item.type || "link";
    const typePillsWrap = h("div", { className: "form-pills" });
    const typePillBtns = new Map();
    for (const [typeKey, typeMeta] of Object.entries(TYPE_META)) {
      const btn = h("button", {
        type: "button",
        className: `count-pill${selectedType === typeKey ? " active" : ""}`,
        onClick: () => {
          selectedType = typeKey;
          for (const [k, b] of typePillBtns.entries()) b.classList.toggle("active", k === selectedType);
        },
      }, [h("span", { className: "dot", style: `background: ${typeMeta.color}` }), typeMeta.label]);
      typePillBtns.set(typeKey, btn);
      typePillsWrap.appendChild(btn);
    }

    const nsfwCheck = h("input", { type: "checkbox", checked: Boolean(item.nsfw) });
    let selectedBrowser = String(item.browser || "").trim().toLowerCase();
    const browserList = (state.browsers || []).map((b) => ({ id: String(b.id).toLowerCase(), label: b.label }));
    if (selectedBrowser && !browserList.some((b) => b.id === selectedBrowser)) {
      browserList.push({ id: selectedBrowser, label: `${selectedBrowser} (not detected)` });
    }
    const browserPillsWrap = h("div", { className: "form-privacy-browsers" });
    const browserPillBtns = new Map();
    for (const b of browserList) {
      const btn = h("button", {
        type: "button",
        className: `count-pill${selectedBrowser === b.id ? " active" : ""}`,
        onClick: () => {
          selectedBrowser = selectedBrowser === b.id ? "" : b.id;
          for (const [id, el] of browserPillBtns.entries()) el.classList.toggle("active", selectedBrowser === id);
        },
      }, b.label);
      browserPillBtns.set(b.id, btn);
      browserPillsWrap.appendChild(btn);
    }

    const thumbPreviewImg = h("img", { src: safeThumbPath(item.thumbnail, item.updated_at) || "", alt: item.title || "Thumbnail preview" });
    const thumbStatus = h("div", { className: "thumb-editor-status" }, item.thumbnail_source ? `Source: ${item.thumbnail_source} · Paste (⌘V) or drop an image` : "Paste (⌘V), drop, or upload an image");
    const thumbUrlIn = h("input", { type: "url", placeholder: "Paste image URL (https://...) to download locally" });
    const thumbFileIn = h("input", { type: "file", accept: "image/png,image/jpeg,image/webp,image/gif,image/svg+xml", hidden: true });
    const thumbEditor = h("div", { className: "thumb-editor" });

    async function applyThumbPayload(payload, label) {
      thumbEditor.classList.add("is-busy");
      thumbStatus.textContent = label || "Updating thumbnail…";
      try {
        const { data } = await api(`/api/items/${encodeURIComponent(item.id)}/thumbnail`, { method: "POST", body: payload });
        if (data && data.ok) {
          const newThumb = data.thumbnail || item.thumbnail;
          item.thumbnail = newThumb;
          item.thumbnail_source = data.thumbnail_source || "custom";
          item.updated_at = new Date().toISOString();
          thumbPreviewImg.src = safeThumbPath(newThumb, String(Date.now()));
          thumbStatus.textContent = `Updated · Source: ${item.thumbnail_source}`;
          thumbUrlIn.value = "";
          const match = state.items.find((x) => x.id === item.id);
          if (match) { match.thumbnail = newThumb; match.thumbnail_source = item.thumbnail_source; match.updated_at = item.updated_at; render(); }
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
      if (file.size > 8 * 1024 * 1024) { showToast("Image must be 8 MB or smaller.", true); return; }
      const reader = new FileReader();
      reader.onload = () => applyThumbPayload({ data_url: String(reader.result || ""), filename: file.name || "upload.png" }, `Uploading ${file.name || "image"}…`);
      reader.readAsDataURL(file);
    }

    thumbFileIn.addEventListener("change", () => { handleThumbFile(thumbFileIn.files?.[0]); thumbFileIn.value = ""; });
    thumbEditor.addEventListener("dragover", (e) => { e.preventDefault(); thumbEditor.classList.add("is-dragover"); });
    thumbEditor.addEventListener("dragleave", () => thumbEditor.classList.remove("is-dragover"));
    thumbEditor.addEventListener("drop", (e) => { e.preventDefault(); thumbEditor.classList.remove("is-dragover"); handleThumbFile(e.dataTransfer?.files?.[0]); });

    if (window.__bookmarksEditPasteHandler) document.removeEventListener("paste", window.__bookmarksEditPasteHandler);
    window.__bookmarksEditPasteHandler = (e) => {
      if (els.detailModal.hidden || state.modalMode !== "edit" || state.modalItemId !== item.id) return;
      for (const clip of e.clipboardData?.items || []) {
        if (clip.kind === "file" && clip.type?.startsWith("image/")) {
          const file = clip.getAsFile();
          if (file) { e.preventDefault(); handleThumbFile(file); return; }
        }
      }
    };
    document.addEventListener("paste", window.__bookmarksEditPasteHandler);

    thumbEditor.appendChild(h("div", { className: "thumb-editor-preview" }, [thumbPreviewImg]));
    thumbEditor.appendChild(h("div", { className: "thumb-editor-controls" }, [
      h("div", { className: "thumb-editor-actions" }, [
        h("button", { type: "button", className: "mini-btn", onClick: () => thumbFileIn.click() }, "Upload Image"),
        h("button", { type: "button", className: "mini-btn", onClick: () => applyThumbPayload({ refresh: true }, "Re-fetching poster…") }, "Re-fetch"),
        thumbFileIn,
      ]),
      h("div", { className: "thumb-editor-url-row" }, [
        thumbUrlIn,
        h("button", { type: "button", className: "mini-btn", onClick: () => { if (!thumbUrlIn.value.trim()) { showToast("Paste an image URL first.", true); return; } applyThumbPayload({ url: thumbUrlIn.value.trim() }, "Downloading image…"); } }, "Use URL"),
      ]),
      thumbStatus,
    ]));

    const form = h("form", {
      id: "editItemForm",
      className: "crud-form",
      onSubmit: async (e) => {
        e.preventDefault();
        const overlong = findOverlongFolderSegment(folderIn.value, origFolderSegments);
        if (overlong) {
          folderIn.classList.add("is-invalid");
          folderIn.focus();
          showToast(`Folder name "${overlong}" exceeds ${FOLDER_SEGMENT_MAX} characters (${overlong.length}/${FOLDER_SEGMENT_MAX})`, true);
          return;
        }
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

        const { data } = await api(`/api/items/${encodeURIComponent(item.id)}`, { method: "PATCH", body });
        if (data.ok) {
          state.modalMode = "view";
          showToast(`Saved "${data.title || item.title}"`);
          await reloadCatalog({ patchItemId: item.id });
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
          h("div", { className: "form-field" }, [h("label", {}, "Folder"), folderIn, folderCounter]),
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
        h("div", { className: "form-privacy-row" }, [
          h("label", { className: "form-check" }, [nsfwCheck, "Private item (hide when private mode is on)"]),
          browserList.length > 0 ? browserPillsWrap : null,
        ]),
      ]),
    ]);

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
          } else showToast(data.error || "Delete failed", true);
        },
      }, [svgIcon(["M3 6h18", "M8 6V4h8v2", "M6 6l1 14a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2l1-14", "M10 11v6", "M14 11v6"], 14), h("span", {}, "Delete")])
    );

    els.modalEditRight.innerHTML = "";
    els.modalEditRight.appendChild(h("button", { type: "button", className: "mini-btn pill-btn", onClick: () => { state.modalMode = "view"; renderModal(item); } }, "Cancel"));
    els.modalEditRight.appendChild(h("button", { type: "submit", className: "primary-btn", form: "editItemForm" }, "Save"));

    els.modalBody.appendChild(form);
  }

  function renderSummaryContent(summary) {
    const lines = String(summary || "").split("\n");
    const children = [];
    for (let i = 0; i < lines.length; i++) {
      if (i > 0) children.push(document.createTextNode("\n"));
      const line = lines[i];
      const mWeb = /^(Website:\s*)(https?:\/\/\S+)(.*)$/i.exec(line);
      if (mWeb) {
        const href = safeHttpUrl(mWeb[2]);
        if (href) {
          children.push(document.createTextNode(mWeb[1]));
          children.push(h("a", { href, target: "_blank", rel: "noopener noreferrer" }, mWeb[2]));
          if (mWeb[3]) children.push(document.createTextNode(mWeb[3]));
          continue;
        }
      }
      const mEmail = /^(Email:\s*)([A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,})(.*)$/i.exec(line);
      if (mEmail) {
        children.push(document.createTextNode(mEmail[1]));
        children.push(h("a", { href: `mailto:${mEmail[2]}` }, mEmail[2]));
        if (mEmail[3]) children.push(document.createTextNode(mEmail[3]));
        continue;
      }
      const mPhone = /^(Phone:\s*)(\+?[\d][\d\s\-()]{5,})(.*)$/i.exec(line);
      if (mPhone) {
        const telHref = mPhone[2].replace(/[^\d+]/g, "");
        children.push(document.createTextNode(mPhone[1]));
        children.push(h("a", { href: `tel:${telHref}` }, mPhone[2]));
        if (mPhone[3]) children.push(document.createTextNode(mPhone[3]));
        continue;
      }
      children.push(document.createTextNode(line));
    }
    return children;
  }

  function renderModal(item) {
    if (state.modalMode === "edit" && state.serverOnline && !isTrashed(item)) {
      renderModalEditForm(item);
      return;
    }

    syncModalTopbar(false, isTrashed(item));
    const typeMeta = TYPE_META[item.type] || { label: item.type, color: "#64748b" };
    const canonStatus = normalizeStatusKey(item.status);
    const stLabel = statusLabel(canonStatus, item.type);
    const isWide = isWideCard(item);
    const isDiagram = item.thumbnail_kind === "diagram";
    const thumb = safeThumbPath(item.thumbnail, item.updated_at);
    const link = safeHttpUrl(item.url);
    const sourceLabel = link ? (item.url_label || deriveLinkLabel(link)) : "";
    const isBrowserFrame = isArticleSnapshot(item);

    els.modalCard.classList.toggle("zoomed", state.modalZoomed);
    els.modalCard.classList.toggle("is-wide-view", isWide && !state.modalZoomed);
    els.modalZoomBtn.hidden = !isDiagram;
    els.modalZoomBtn.textContent = state.modalZoomed ? "Reset layout" : "Zoom diagram";
    els.modalBody.className = `modal-body${isWide ? " layout-wide" : ""}`;
    els.modalBody.innerHTML = "";

    const useBackdrop = Boolean(thumb && isWide && !isDiagram && !isBrowserFrame);
    const media = h("div", { className: `modal-media ${isWide ? "is-wide" : "is-portrait"}${isDiagram ? " is-diagram" : ""}${isBrowserFrame ? " has-browser-frame" : ""}` }, [
      useBackdrop ? h("img", { src: thumb, alt: "", className: "modal-media-backdrop", "aria-hidden": "true" }) : null,
      isBrowserFrame ? createSafariChrome(item) : null,
      thumb ? h("img", { src: thumb, alt: item.title }) : null,
    ]);

    const progressSection = buildProgressSection(item);
    const trashedBanner = isTrashed(item)
      ? h("div", { className: "modal-trash-banner" }, [
          h("span", {}, `Deleted ${formatDate(item.trashed_at, true)} · auto-deletes in ${trashDaysRemaining(item)} day${trashDaysRemaining(item) === 1 ? "" : "s"}`),
          state.serverOnline
            ? h("div", { className: "modal-trash-banner-actions" }, [
                h("button", {
                  type: "button",
                  className: "mini-btn pill-btn",
                  onClick: async () => {
                    closeModal();
                    await bulkRestoreItems([item.id], [], null);
                  },
                }, "Restore"),
                h("button", {
                  type: "button",
                  className: "mini-btn pill-btn",
                  onClick: async () => {
                    if (!window.confirm(`Permanently delete "${item.title}"? (You can undo immediately after.)`)) return;
                    closeModal();
                    await bulkRemoveItems([item.id], []);
                  },
                }, "Delete forever"),
              ])
            : null,
        ])
      : null;

    const info = h("div", { className: "modal-info" }, [
      trashedBanner,
      h("div", { className: "modal-eyebrow" }, [
        h("span", { className: "info-chip" }, [h("span", { className: "dot", style: `background: ${typeMeta.color}; width: 6px; height: 6px;` }), typeMeta.label]),
        h("span", { className: `info-chip st-${canonStatus}` }, stLabel),
        h("button", { type: "button", className: "info-chip clickable", onClick: () => { closeModal(); selectFolder(item.folder, { stayInTrash: isTrashed(item) }); } }, item.folder),
        link ? h("a", itemLinkProps(item, link, { className: "info-chip source-link-chip", title: link }), [sourceLabel, svgIcon(["M7 17L17 7", "M8 7h9v9"], 11)]) : null,
      ]),
      h("h2", { className: "modal-title", id: "modalTitle" }, item.title),
      h("div", { className: "modal-meta-row" }, [
        item.year ? h("span", {}, String(item.year)) : null,
        item.rating !== null && item.rating !== undefined
          ? h("span", {}, `★ ${Number(item.rating).toFixed(1)} / 10`)
          : Number(item.likes) > 0
            ? h("span", { className: "modal-likes", title: `${Number(item.likes).toLocaleString("en-IN")} likes` }, [
                thumbsUpIcon(13),
                `${formatLikesIndian(item.likes)} likes`,
              ])
            : null,
        item.meta ? h("span", {}, item.meta) : null,
      ]),
      item.summary ? h("p", { className: "modal-summary" }, renderSummaryContent(item.summary)) : null,
      item.notes ? h("div", { className: "modal-notes" }, [h("span", { className: "modal-notes-label" }, "Notes"), h("div", { className: "modal-notes-body" }, [renderMarkdown(item.notes, item)])]) : null,
      (item.tags || []).length > 0
        ? h("div", { className: "modal-tags" }, item.tags.map((tag) => h("button", { type: "button", className: "tag-chip", onClick: () => { closeModal(); state.tag = tag; renderFiltered(); } }, `#${tag}`)))
        : null,
      progressSection,
      buildStatusHistorySection(item),
      h("div", { className: "modal-foot-meta" }, [item.added_at ? `Added ${formatDate(item.added_at)}` : "", item.thumbnail_source ? ` · cover: ${item.thumbnail_source}` : ""].filter(Boolean).join("")),
    ]);

    els.modalBody.appendChild(media);
    els.modalBody.appendChild(info);
  }

  function inferTypeFromFolder(folder) {
    const parts = String(folder || "").split("/").map((p) => p.trim().toLowerCase()).filter(Boolean);
    if (!parts.length) return "";
    const top = parts[0];
    if (top === "movies" || top === "movie") return "movie";
    if (top === "series") return "series";
    if (top === "anime") {
      if (parts[1] === "movie" || parts[1] === "movies") return "anime-movie";
      return "anime";
    }
    if (top === "books" || top === "book") return "book";
    if (top === "audio" || top === "podcasts" || top === "podcast") return top.startsWith("podcast") ? "podcast" : "audio";
    if (top === "apps" || top === "app") return "app";
    if (top === "videos" || top === "video") return "video";
    if (top === "stories" || top === "story") return "story";
    if (top === "places" || top === "place") return "place";
    if (top === "links" || top === "link") return "link";
    return "";
  }

  function extractNormalizedHost(rawUrl) {
    try {
      return new URL(rawUrl).hostname.toLowerCase().replace(/^www\./, "").replace(/^m\./, "");
    } catch {
      return "";
    }
  }

  function inferTypeFromContent(rawText) {
    const text = String(rawText || "").trim();
    if (!text) return "";
    const url = safeHttpUrl(text);
    if (url) {
      const host = extractNormalizedHost(url);
      const lower = url.toLowerCase();
      // 1. Check previous entries matching the same host (exact or subdomain)
      if (host && Array.isArray(state.items) && state.items.length > 0) {
        const counts = new Map();
        for (const it of state.items) {
          if (!it || isTrashed(it) || !it.type || !Object.prototype.hasOwnProperty.call(TYPE_META, it.type)) continue;
          const urls = [];
          if (it.url) urls.push(it.url);
          if (Array.isArray(it.links)) {
            for (const lk of it.links) {
              if (lk && lk.url) urls.push(lk.url);
            }
          }
          for (const u of urls) {
            const h = extractNormalizedHost(u);
            if (!h) continue;
            if (h === host || h.endsWith(`.${host}`) || host.endsWith(`.${h}`)) {
              counts.set(it.type, (counts.get(it.type) || 0) + 1);
              break;
            }
          }
        }
        if (counts.size > 0) {
          // Prefer a path-specific hint if present and seen in history
          let bestType = "";
          let bestCount = 0;
          for (const [typeKey, cnt] of counts.entries()) {
            if (cnt > bestCount) { bestType = typeKey; bestCount = cnt; }
          }
          if (bestType) return bestType;
        }
      }
      // 2. Known URL domain/path rules (mirrors manage.py _infer_type_from_url + media sites)
      if (host === "youtu.be" || host === "youtube.com" || host.endsWith(".youtube.com")) {
        return host === "music.youtube.com" ? "audio" : "video";
      }
      if (host === "vimeo.com" || host === "dailymotion.com" || host === "dai.ly" || host === "tiktok.com"
        || host.endsWith(".vimeo.com") || host.endsWith(".dailymotion.com") || host.endsWith(".tiktok.com")) {
        return "video";
      }
      if (host === "podcasts.apple.com" || ((host === "open.spotify.com" || host === "spotify.com" || host === "spoti.fi") && /\/(show|episode)\b/.test(lower))) {
        return "podcast";
      }
      if (host === "music.apple.com" || host === "open.spotify.com" || host === "spotify.com" || host === "spoti.fi"
        || host === "soundcloud.com" || host === "deezer.com"
        || host.endsWith(".bandcamp.com") || host.endsWith(".soundcloud.com") || host.endsWith(".deezer.com")) {
        return "audio";
      }
      if (host === "apps.apple.com" || (host === "play.google.com" && lower.includes("/store/apps"))) {
        return "app-link";
      }
      try {
        const pPath = new URL(url).pathname.toLowerCase();
        if (isGoogleMapsUrlParts(host, pPath) || isAppleMapsUrlParts(host)) {
          return "place";
        }
      } catch {}
      if (host === "myanimelist.net" || host === "anilist.co" || host === "kitsu.io" || host === "kitsu.app" || host === "crunchyroll.com") {
        if (lower.includes("/manga/")) return "book";
        if (lower.includes("/movie/")) return "anime-movie";
        return "anime";
      }
      if (host === "goodreads.com" || host === "openlibrary.org" || host === "thestorygraph.com"
        || host === "books.apple.com" || host.startsWith("books.google.")) {
        return "book";
      }
      if (host === "themoviedb.org") {
        if (lower.includes("/tv/")) return "series";
        if (lower.includes("/movie/")) return "movie";
      }
      if (host === "rottentomatoes.com") {
        if (lower.includes("/tv/")) return "series";
        if (lower.includes("/m/")) return "movie";
      }
      if (host === "imdb.com" || host === "letterboxd.com") {
        return "movie";
      }
      return "";
    }

    // Plain text: check obvious keyword hints or exact title match in existing entries
    const lower = text.toLowerCase();
    if (Array.isArray(state.items)) {
      const exact = state.items.find((it) => it && !isTrashed(it) && String(it.title || "").trim().toLowerCase() === lower);
      if (exact && exact.type && Object.prototype.hasOwnProperty.call(TYPE_META, exact.type)) return exact.type;
    }
    if (/\b(anime movie|anime film)\b/.test(lower)) return "anime-movie";
    if (/\b(anime)\b/.test(lower)) return "anime";
    if (/\b(podcast|episode\s+\d+)\b/.test(lower)) return "podcast";
    if (/\b(season\s+\d+|s\d{1,2}e\d{1,2}|series|tv show)\b/.test(lower)) return "series";
    if (/\b(isbn|audiobook|hardcover|paperback|kindle|novel|book)\b/.test(lower)) return "book";
    if (/\b(movie|film)\b/.test(lower)) return "movie";
    return "";
  }

  function openAddModal(opts = {}) {
    if (!state.serverOnline) {
      showToast("Start main.py to add bookmarks.", true);
      return;
    }
    els.addForm.innerHTML = "";

    const prefillFolder = typeof opts.folder === "string" ? opts.folder : (state.folder || "");
    const prefillText = typeof opts.text === "string" ? opts.text.trim() : "";
    const autoSubmit = Boolean(opts.autoSubmit);
    const inHome = !prefillFolder;

    let defaultType = "";
    let defaultStatus = "wishlisted";
    try {
      const savedStatus = localStorage.getItem("bookmarks-last-add-status");
      if (savedStatus && STATUS_ORDER.includes(savedStatus)) defaultStatus = savedStatus;
    } catch {}
    if (!inHome) {
      const folderType = inferTypeFromFolder(prefillFolder);
      if (folderType && Object.prototype.hasOwnProperty.call(TYPE_META, folderType)) {
        defaultType = folderType;
      }
    } else if (prefillText) {
      const guessed = inferTypeFromContent(prefillText);
      if (guessed && Object.prototype.hasOwnProperty.call(TYPE_META, guessed)) {
        defaultType = guessed;
      }
    }

    let selectedType = defaultType;
    let selectedStatus = selectedType
      ? (statusesForType(selectedType).includes(defaultStatus) ? defaultStatus : "wishlisted")
      : "";
    let selectedBrowser = "";
    let pendingThumb = null;

    const prefillUrl = prefillText ? safeHttpUrl(prefillText) : "";
    const titleIn = h("input", { type: "text", value: prefillUrl ? "" : prefillText, placeholder: "e.g. Arrival (optional if URL pasted)" });
    const folderIn = h("input", { type: "text", value: prefillFolder, placeholder: "Auto (e.g. Movies, Books, Videos)" });
    const folderCounter = createFolderCounter(folderIn);
    const urlIn = h("input", { type: "url", value: prefillUrl || "", placeholder: "Primary source URL (optional)" });
    const urlLabelIn = h("input", { type: "text", placeholder: prefillUrl ? (deriveLinkLabel(prefillUrl) || "Auto label") : "Auto label" });
    urlIn.addEventListener("input", () => { urlLabelIn.placeholder = deriveLinkLabel(urlIn.value) || "Auto label"; });
    bindUrlPasteRedirect(titleIn, urlIn);
    const yearIn = h("input", { type: "number", placeholder: "2024", min: 1880, max: 2100 });
    const ratingIn = h("input", { type: "number", step: "0.1", min: 0, max: 10, placeholder: "e.g. 8.5" });
    const addedIn = h("input", { type: "date", value: todayInputDate() });
    const metaIn = h("input", { type: "text", placeholder: "Subtitle / Author / Channel" });
    const tagsIn = h("input", { type: "text", placeholder: "comma-separated tags" });
    const summaryIn = h("textarea", { placeholder: "Auto-fetched cleanly if left blank" });
    const notesEditor = createMarkdownEditor({ value: "", placeholder: "Why are you saving this? (supports Markdown)", label: "Personal Notes" });

    const typePillsWrap = h("div", { className: "form-pills" });
    const typePillBtns = new Map();
    const statusPillsWrap = h("div", { className: "form-pills" });
    const syncAddSubmitState = () => {
      const saving = els.addModalSubmit.textContent === "Saving…";
      if (!saving) els.addModalSubmit.disabled = !selectedType;
    };
    const renderStatusPills = () => {
      statusPillsWrap.innerHTML = "";
      if (!selectedType) {
        statusPillsWrap.appendChild(h("span", { className: "thumb-editor-status" }, "Select a type first"));
        syncAddSubmitState();
        return;
      }
      const allowed = statusesForType(selectedType);
      if (!allowed.includes(selectedStatus)) {
        selectedStatus = allowed.includes(defaultStatus) ? defaultStatus : (allowed[0] || "wishlisted");
      }
      for (const st of allowed) {
        statusPillsWrap.appendChild(
          h("button", {
            type: "button",
            className: `count-pill${selectedStatus === st ? " active" : ""}`,
            onClick: () => { selectedStatus = st; renderStatusPills(); },
          }, statusLabel(st, selectedType))
        );
      }
      syncAddSubmitState();
    };
    for (const [typeKey, typeMeta] of Object.entries(TYPE_META)) {
      const btn = h("button", {
        type: "button",
        className: `count-pill${selectedType === typeKey ? " active" : ""}`,
        onClick: () => {
          selectedType = typeKey;
          for (const [k, b] of typePillBtns.entries()) b.classList.toggle("active", k === selectedType);
          renderStatusPills();
        },
      }, [h("span", { className: "dot", style: `background: ${typeMeta.color}` }), typeMeta.label]);
      typePillBtns.set(typeKey, btn);
      typePillsWrap.appendChild(btn);
    }
    renderStatusPills();

    const nsfwCheck = h("input", { type: "checkbox", checked: inPrivateView() });
    const browserList = (state.browsers || []).map((b) => ({ id: String(b.id).toLowerCase(), label: b.label }));
    const browserPillsWrap = h("div", { className: "form-privacy-browsers" });
    const browserPillBtns = new Map();
    for (const b of browserList) {
      const btn = h("button", {
        type: "button",
        className: "count-pill",
        onClick: () => {
          selectedBrowser = selectedBrowser === b.id ? "" : b.id;
          for (const [id, el] of browserPillBtns.entries()) el.classList.toggle("active", selectedBrowser === id);
        },
      }, b.label);
      browserPillBtns.set(b.id, btn);
      browserPillsWrap.appendChild(btn);
    }

    const thumbPreviewImg = h("img", { alt: "Thumbnail preview", hidden: true });
    const thumbPlaceholder = h("span", { className: "thumb-editor-placeholder" }, "Auto");
    const defaultThumbStatus = "Paste (⌘V), drop, or upload an image (auto-fetched if empty)";
    const thumbStatus = h("div", { className: "thumb-editor-status" }, defaultThumbStatus);
    const thumbUrlIn = h("input", { type: "url", placeholder: "Paste image URL (https://...)" });
    const thumbFileIn = h("input", { type: "file", accept: "image/png,image/jpeg,image/webp,image/gif,image/svg+xml", hidden: true });
    const clearThumbBtn = h("button", {
      type: "button", className: "mini-btn", hidden: true,
      onClick: () => { pendingThumb = null; thumbPreviewImg.removeAttribute("src"); thumbPreviewImg.hidden = true; thumbPlaceholder.hidden = false; clearThumbBtn.hidden = true; thumbUrlIn.value = ""; thumbStatus.textContent = defaultThumbStatus; },
    }, "Clear");
    const thumbEditor = h("div", { className: "thumb-editor" });

    function setPending(next, src, txt) { pendingThumb = next; thumbPreviewImg.src = src; thumbPreviewImg.hidden = false; thumbPlaceholder.hidden = true; clearThumbBtn.hidden = false; thumbStatus.textContent = txt; }
    function handleFile(file) {
      if (!file) return;
      if (file.size > 8 * 1024 * 1024) { showToast("Image must be 8 MB or smaller.", true); return; }
      const r = new FileReader();
      r.onload = () => setPending({ type: "data_url", data_url: String(r.result || ""), filename: file.name || "upload.png" }, String(r.result || ""), `Ready · ${file.name || "pasted image"}`);
      r.readAsDataURL(file);
    }
    thumbFileIn.addEventListener("change", () => { handleFile(thumbFileIn.files?.[0]); thumbFileIn.value = ""; });
    thumbEditor.addEventListener("dragover", (e) => { e.preventDefault(); thumbEditor.classList.add("is-dragover"); });
    thumbEditor.addEventListener("dragleave", () => thumbEditor.classList.remove("is-dragover"));
    thumbEditor.addEventListener("drop", (e) => { e.preventDefault(); thumbEditor.classList.remove("is-dragover"); handleFile(e.dataTransfer?.files?.[0]); });

    if (window.__bookmarksAddPasteHandler) document.removeEventListener("paste", window.__bookmarksAddPasteHandler);
    window.__bookmarksAddPasteHandler = (e) => {
      if (els.addModal.hidden) return;
      for (const clip of e.clipboardData?.items || []) {
        if (clip.kind === "file" && clip.type?.startsWith("image/")) {
          const f = clip.getAsFile();
          if (f) { e.preventDefault(); handleFile(f); return; }
        }
      }
    };
    document.addEventListener("paste", window.__bookmarksAddPasteHandler);

    thumbEditor.appendChild(h("div", { className: "thumb-editor-preview" }, [thumbPlaceholder, thumbPreviewImg]));
    thumbEditor.appendChild(h("div", { className: "thumb-editor-controls" }, [
      h("div", { className: "thumb-editor-actions" }, [h("button", { type: "button", className: "mini-btn", onClick: () => thumbFileIn.click() }, "Upload Image"), clearThumbBtn, thumbFileIn]),
      h("div", { className: "thumb-editor-url-row" }, [thumbUrlIn, h("button", { type: "button", className: "mini-btn", onClick: () => { const u = safeHttpUrl(thumbUrlIn.value.trim()); if (!u) { showToast("Paste a valid http(s) image URL first.", true); return; } setPending({ type: "url", url: u }, u, "Will download locally on save"); } }, "Use URL")]),
      thumbStatus,
    ]));

    els.addForm.appendChild(
      h("div", { className: "form-grid" }, [
        h("div", { className: "form-field full" }, [h("label", {}, "Thumbnail / Poster"), thumbEditor]),
        h("div", { className: "form-field full" }, [h("label", {}, "Type"), typePillsWrap]),
        h("div", { className: "form-field full" }, [h("label", {}, "Status"), statusPillsWrap]),
        h("div", { className: "form-row form-row-70-30" }, [
          h("div", { className: "form-field" }, [h("label", {}, "Title"), titleIn]),
          h("div", { className: "form-field" }, [h("label", {}, "Folder"), folderIn, folderCounter]),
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
        h("div", { className: "form-privacy-row" }, [
          h("label", { className: "form-check" }, [nsfwCheck, "Private item (hide when private mode is on)"]),
          browserList.length > 0 ? browserPillsWrap : null,
        ]),
      ])
    );

    els.addModalSubmit.disabled = !selectedType;
    els.addModalSubmit.textContent = "Add Bookmark";

    els.addForm.onsubmit = async (e) => {
      e.preventDefault();
      if (!selectedType) { showToast("Select a type first", true); return; }
      if (!titleIn.value.trim() && !urlIn.value.trim()) { showToast("Enter a title or URL", true); return; }
      const overlong = findOverlongFolderSegment(folderIn.value);
      if (overlong) {
        folderIn.classList.add("is-invalid");
        folderIn.focus();
        showToast(`Folder name "${overlong}" exceeds ${FOLDER_SEGMENT_MAX} characters (${overlong.length}/${FOLDER_SEGMENT_MAX})`, true);
        return;
      }
      els.addModalSubmit.disabled = true;
      els.addModalSubmit.textContent = "Saving…";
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
      };
      if (pendingThumb && pendingThumb.type === "url") body.thumbnail = pendingThumb.url;

      const { data } = await api("/api/items", { method: "POST", body });
      if (data.ok) {
        if (pendingThumb && pendingThumb.type === "data_url" && data.id) {
          await api(`/api/items/${encodeURIComponent(data.id)}/thumbnail`, {
            method: "POST",
            body: { data_url: pendingThumb.data_url, filename: pendingThumb.filename },
          });
        }
        try {
          localStorage.setItem("bookmarks-last-add-type", selectedType);
          localStorage.setItem("bookmarks-last-add-status", selectedStatus);
        } catch {}
        closeAddModal();
        showToast(data.status === "unchanged" ? `Already saved: ${data.title}` : `Saved "${data.title}"`);
        await reloadCatalog();
      } else {
        els.addModalSubmit.disabled = false;
        els.addModalSubmit.textContent = "Add Bookmark";
        showToast(data.error || "Could not add bookmark", true);
      }
    };

    els.addModal.hidden = false;
    document.body.style.overflow = "hidden";
    if (prefillText) {
      const targetIn = prefillUrl ? urlIn : titleIn;
      targetIn.focus();
      try { targetIn.setSelectionRange(targetIn.value.length, targetIn.value.length); } catch {}
      if (autoSubmit) requestAnimationFrame(() => els.addModalSubmit.click());
    } else {
      titleIn.focus();
    }
  }

  function closeAddModal() {
    if (window.__bookmarksAddPasteHandler) {
      document.removeEventListener("paste", window.__bookmarksAddPasteHandler);
      window.__bookmarksAddPasteHandler = null;
    }
    els.addModalSubmit.disabled = false;
    els.addModalSubmit.textContent = "Add Bookmark";
    els.addModal.hidden = true;
    if (els.detailModal.hidden) document.body.style.overflow = "";
  }

  let privateTimerInterval = null;
  let privateTimerPulseTimeout = null;
  let authEventSource = null;

  function buildPrivateTimerRing() {
    const arc = els.privTimerArc;
    if (!arc) return;
    arc.style.strokeDasharray = "100 100";
    arc.style.strokeDashoffset = "0";
  }

  function formatCountdownMMSS(ms) {
    const totalSec = Math.max(0, Math.ceil(ms / 1000));
    const mins = Math.floor(totalSec / 60);
    const secs = totalSec % 60;
    return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
  }

  function syncPrivateTimerUi() {
    const btn = els.privTimerBtn;
    if (!btn) return;
    if (state.hidePrivate) {
      btn.hidden = true;
      btn.classList.remove("is-hovered", "is-option", "is-option-shift", "is-low", "is-long");
      return;
    }
    buildPrivateTimerRing();
    btn.hidden = false;
    const remainingMs = Math.max(0, state.privateLockDeadlineMs - Date.now());
    const totalMs = Math.max(1, state.privateLockTotalMs || PRIVATE_TIMER_DEFAULT_MS);
    const ratio = Math.max(0, Math.min(1, remainingMs / totalMs));
    const isReduce = Boolean(state.optionHeld && state.shiftHeld);
    const isExtend = Boolean(state.optionHeld && !state.shiftHeld);

    const timeText = formatCountdownMMSS(remainingMs);
    if (els.privTimerMins && els.privTimerSecs) {
      const [mm, ss] = timeText.split(":");
      els.privTimerMins.textContent = mm;
      els.privTimerSecs.textContent = `/${ss}`;
    } else if (els.privTimerTime) {
      els.privTimerTime.textContent = timeText;
    }
    btn.classList.toggle("is-long", remainingMs >= 100 * 60 * 1000);
    btn.classList.toggle("is-low", remainingMs > 0 && remainingMs <= 60 * 1000);
    btn.classList.toggle("is-hovered", Boolean(state.privateTimerHovered));
    btn.classList.toggle("is-option", isExtend);
    btn.classList.toggle("is-option-shift", isReduce);

    if (els.privTimerArc) {
      els.privTimerArc.style.strokeDashoffset = (100 * (1 - ratio)).toFixed(2);
    }

    if (isReduce) {
      btn.title = "Click to subtract 30 minutes from private timer";
      btn.setAttribute("aria-label", `Subtract 30 minutes from private auto-lock timer (${timeText} remaining)`);
    } else if (isExtend) {
      btn.title = "Click to add 30 minutes to private timer";
      btn.setAttribute("aria-label", `Extend private auto-lock timer by 30 minutes (${timeText} remaining)`);
    } else {
      btn.title = `Lock private items now (${timeText} remaining · Option: +30m · Shift+Option: -30m)`;
      btn.setAttribute("aria-label", `Lock private items now (${timeText} remaining)`);
    }
  }

  function startPrivateTimer() {
    stopPrivateTimer();
    state.privateLockTotalMs = PRIVATE_TIMER_DEFAULT_MS;
    state.privateLockDeadlineMs = Date.now() + PRIVATE_TIMER_DEFAULT_MS;
    syncPrivateTimerUi();
    privateTimerInterval = window.setInterval(() => {
      if (state.hidePrivate) {
        stopPrivateTimer();
        return;
      }
      if (Date.now() >= state.privateLockDeadlineMs) {
        lockPrivateItems({ reason: "timer" });
        return;
      }
      syncPrivateTimerUi();
    }, 250);
  }

  function pulsePrivateTimer(cls = "is-extended") {
    if (!els.privTimerBtn) return;
    els.privTimerBtn.classList.remove("is-extended", "is-reduced");
    void els.privTimerBtn.offsetWidth;
    els.privTimerBtn.classList.add(cls);
    if (privateTimerPulseTimeout) clearTimeout(privateTimerPulseTimeout);
    privateTimerPulseTimeout = setTimeout(() => {
      if (els.privTimerBtn) els.privTimerBtn.classList.remove("is-extended", "is-reduced");
    }, 420);
  }

  function extendPrivateTimer() {
    if (state.hidePrivate) return;
    const now = Date.now();
    const currentRem = Math.max(0, state.privateLockDeadlineMs - now);
    const nextRem = currentRem + PRIVATE_TIMER_EXTEND_MS;
    state.privateLockDeadlineMs = now + nextRem;
    state.privateLockTotalMs = Math.max(nextRem, (state.privateLockTotalMs || PRIVATE_TIMER_DEFAULT_MS) + PRIVATE_TIMER_EXTEND_MS);
    syncPrivateTimerUi();
    pulsePrivateTimer("is-extended");
    showToast(`Extended private timer by 30m (${formatCountdownMMSS(nextRem)})`);
  }

  function reducePrivateTimer() {
    if (state.hidePrivate) return;
    const now = Date.now();
    const currentRem = Math.max(0, state.privateLockDeadlineMs - now);
    const nextRem = currentRem - PRIVATE_TIMER_EXTEND_MS;
    if (nextRem <= 0) {
      lockPrivateItems({ reason: "timer" });
      return;
    }
    state.privateLockDeadlineMs = now + nextRem;
    state.privateLockTotalMs = Math.max(nextRem, (state.privateLockTotalMs || PRIVATE_TIMER_DEFAULT_MS) - PRIVATE_TIMER_EXTEND_MS);
    syncPrivateTimerUi();
    pulsePrivateTimer("is-reduced");
    showToast(`Reduced private timer by 30m (${formatCountdownMMSS(nextRem)})`);
  }

  function stopPrivateTimer() {
    if (privateTimerInterval !== null) {
      clearInterval(privateTimerInterval);
      privateTimerInterval = null;
    }
    if (privateTimerPulseTimeout !== null) {
      clearTimeout(privateTimerPulseTimeout);
      privateTimerPulseTimeout = null;
    }
    state.privateLockDeadlineMs = 0;
    state.privateLockTotalMs = PRIVATE_TIMER_DEFAULT_MS;
    state.privateTimerHovered = false;
    syncPrivateTimerUi();
  }

  function disconnectAuthEvents() {
    if (authEventSource) {
      try { authEventSource.close(); } catch {}
      authEventSource = null;
    }
  }

  function handleLockPayload(payload) {
    if (state.hidePrivate || !payload || typeof payload !== "object") return;
    if (payload.screen_locked === true) {
      lockPrivateItems({ reason: "device-lock" });
      return;
    }
    if (
      state.privateUnlockEpoch !== null
      && typeof payload.lock_epoch === "number"
      && payload.lock_epoch > state.privateUnlockEpoch
    ) {
      lockPrivateItems({ reason: "device-lock" });
    }
  }

  function connectAuthEvents() {
    disconnectAuthEvents();
    if (!state.serverOnline || typeof EventSource === "undefined") return;
    try {
      const es = new EventSource("/api/auth/events");
      es.addEventListener("ready", (evt) => {
        try {
          handleLockPayload(JSON.parse(evt.data));
        } catch {}
      });
      es.addEventListener("locked", (evt) => {
        try {
          const data = JSON.parse(evt.data);
          handleLockPayload(data);
        } catch {
          lockPrivateItems({ reason: "device-lock" });
        }
      });
      authEventSource = es;
    } catch {}
  }

  async function verifyAuthStatus() {
    if (state.hidePrivate || !state.serverOnline) return;
    if (Date.now() >= state.privateLockDeadlineMs) {
      lockPrivateItems({ reason: "timer" });
      return;
    }
    try {
      const { status, data } = await api("/api/auth/status");
      if (status === 200 && data && data.ok) handleLockPayload(data);
    } catch {}
  }

  function lockPrivateItems({ reason = "manual" } = {}) {
    if (state.hidePrivate) return;
    state.hidePrivate = true;
    state.privateUnlockEpoch = null;
    stopPrivateTimer();
    disconnectAuthEvents();
    if (state.modalItemId) {
      const openItem = state.items.find((it) => it.id === state.modalItemId);
      if (openItem && openItem.nsfw) closeModal();
    }
    if (state.smart === "private") {
      state.smart = "all";
      state.folder = "";
    } else if (state.folder && !getVisibleItems().some((it) => isInFolder(it.folder, state.folder))) {
      state.folder = "";
    }
    clearSelection({ silent: true });
    render();
    if (els.mainScroll && state.smart === "all" && !state.folder) {
      els.mainScroll.scrollTo({ top: 0, behavior: "instant" });
    }
    if (reason === "timer") showToast("Private items auto-locked");
    else if (reason === "device-lock") showToast("Private items locked (device locked)");
  }

  async function handlePrivateFolderClick() {
    if (!state.hidePrivate) {
      selectSmart("private");
      return;
    }
    if (state.authBusy) return;
    if (!state.serverOnline) { showToast("Start Bookmarks server to authenticate and view private items", true); return; }
    state.authBusy = true;
    renderSidebar();
    let unlocked = false;
    try {
      const { data } = await api("/api/auth/private", { method: "POST", body: {} });
      if (data && data.ok && data.authenticated) {
        const wasTrash = inTrashView();
        state.hidePrivate = false;
        state.privateUnlockEpoch = typeof data.lock_epoch === "number" ? data.lock_epoch : null;
        state.smart = "private";
        state.folder = "";
        if (wasTrash && state.sort === "deleted") state.sort = "recent";
        state.editingHeroDesc = false;
        state.tagsExpanded = false;
        clearSelection({ silent: true });
        startPrivateTimer();
        connectAuthEvents();
        unlocked = true;
      } else {
        showToast((data && data.error) || "Authentication cancelled", true);
      }
    } catch (err) {
      showToast(`Authentication failed: ${err}`, true);
    } finally {
      state.authBusy = false;
      if (unlocked) {
        render();
        if (els.mainScroll) els.mainScroll.scrollTo({ top: 0, behavior: "instant" });
      } else {
        renderSidebar();
      }
    }
  }

  async function handleUndo() {
    if (!state.serverOnline) return;
    const { data } = await api("/api/undo", { method: "POST", body: {} });
    if (data.ok) { if (data.undo) state.undo = data.undo; showToast(`Undone: ${data.label || "last change"}`); await reloadCatalog(); }
    else showToast(data.error || "Nothing to undo", true);
  }

  async function handleRedo() {
    if (!state.serverOnline) return;
    const { data } = await api("/api/redo", { method: "POST", body: {} });
    if (data.ok) { if (data.undo) state.undo = data.undo; showToast(`Redone: ${data.label || "undone change"}`); await reloadCatalog(); }
    else showToast(data.error || "Nothing to redo", true);
  }

  function deleteSelectedWithConfirm({ permanent = false } = {}) {
    if (!state.serverOnline || (state.selectedIds.size === 0 && state.selectedFolders.size === 0)) return;
    const ids = Array.from(state.selectedIds);
    const folders = Array.from(state.selectedFolders);
    const label = formatSelectionLabel(ids.length, folders.length);
    if (inTrashView()) {
      if (permanent) {
        if (folders.length === 0 && ids.length === 1) {
          bulkRemoveItems(ids, folders);
        } else if (window.confirm(`Permanently delete ${label} from Trash? (You can undo immediately after.)`)) {
          bulkRemoveItems(ids, folders);
        }
      } else {
        bulkRestoreItems(ids, folders, null);
      }
      return;
    }
    if (permanent) {
      if (folders.length === 0 && ids.length === 1) {
        bulkRemoveItems(ids, folders);
      } else if (window.confirm(`Permanently delete ${label} (including all items inside selected folders)? (You can undo immediately after.)`)) {
        bulkRemoveItems(ids, folders);
      }
      return;
    }
    bulkTrashItems(ids, folders);
  }

  function resolveEffectiveTheme(mode) {
    if (mode === "light" || mode === "dark") return mode;
    return mqlDark && mqlDark.matches ? "dark" : "light";
  }

  function applyThemeMode(mode) {
    const valid = THEME_ORDER.includes(mode) ? mode : "auto";
    state.themeMode = valid;
    document.documentElement.setAttribute("data-theme", resolveEffectiveTheme(valid));
    els.themeIconAuto.toggleAttribute("hidden", valid !== "auto");
    els.themeIconLight.toggleAttribute("hidden", valid !== "light");
    els.themeIconDark.toggleAttribute("hidden", valid !== "dark");
    const label = valid.charAt(0).toUpperCase() + valid.slice(1);
    els.themeToggle.setAttribute("aria-label", `Theme mode: ${label}`);
    els.themeToggle.title = `Theme: ${label} (click to switch Auto / Light / Dark)`;
    try { localStorage.setItem("bookmarks-theme-mode", valid); } catch {}
    if (state.items.length > 0) {
      drawHero();
      renderSidebar();
    }
  }

  let slimLockUntil = 0;

  function setSlimHero(nextSlim) {
    if (nextSlim === state.scrolledSlim) return;
    state.scrolledSlim = nextSlim;
    slimLockUntil = performance.now() + 240;
    els.heroSticky.classList.toggle("is-slim", nextSlim);
    els.hero.classList.toggle("is-slim", nextSlim);
  }

  function evaluateSlimHero({ fromScroll = false } = {}) {
    if (fromScroll && performance.now() < slimLockUntil) return;
    const scroller = els.mainScroll;
    if (!scroller) return;
    const top = scroller.scrollTop;
    const overflow = scroller.scrollHeight - scroller.clientHeight;
    if (!state.scrolledSlim) {
      if (top > 56 && overflow > 150) {
        setSlimHero(true);
      }
    } else if (overflow < 60) {
      setSlimHero(false);
      if (top > 0) scroller.scrollTop = 0;
    } else if (top < 12) {
      setSlimHero(false);
    }
  }

  function bindEvents() {
    els.homeBtn.addEventListener("click", () => selectFolder("", { keepFilters: false }));
    els.addBtn.addEventListener("click", openAddModal);
    if (els.privTimerBtn) {
      buildPrivateTimerRing();
      els.privTimerBtn.addEventListener("mouseenter", (e) => {
        state.privateTimerHovered = true;
        state.optionHeld = Boolean(e.altKey);
        state.shiftHeld = Boolean(e.shiftKey);
        syncPrivateTimerUi();
      });
      els.privTimerBtn.addEventListener("mousemove", (e) => {
        const nextOpt = Boolean(e.altKey);
        const nextShift = Boolean(e.shiftKey);
        if (nextOpt !== state.optionHeld || nextShift !== state.shiftHeld) {
          state.optionHeld = nextOpt;
          state.shiftHeld = nextShift;
          syncPrivateTimerUi();
        }
      });
      els.privTimerBtn.addEventListener("mouseleave", () => {
        state.privateTimerHovered = false;
        syncPrivateTimerUi();
      });
      els.privTimerBtn.addEventListener("click", (e) => {
        e.preventDefault();
        e.stopPropagation();
        if (e.altKey && e.shiftKey) reducePrivateTimer();
        else if (e.altKey) extendPrivateTimer();
        else lockPrivateItems({ reason: "manual" });
      });
    }
    window.addEventListener("keydown", (e) => {
      if (e.key === "Alt" || e.key === "Shift" || Boolean(e.altKey) !== state.optionHeld || Boolean(e.shiftKey) !== state.shiftHeld) {
        state.optionHeld = Boolean(e.altKey);
        state.shiftHeld = Boolean(e.shiftKey);
        syncPrivateTimerUi();
      }
    }, true);
    window.addEventListener("keyup", (e) => {
      if (e.key === "Alt" || e.key === "Shift" || Boolean(e.altKey) !== state.optionHeld || Boolean(e.shiftKey) !== state.shiftHeld) {
        state.optionHeld = Boolean(e.altKey);
        state.shiftHeld = Boolean(e.shiftKey);
        syncPrivateTimerUi();
      }
    }, true);
    window.addEventListener("blur", () => {
      if (state.optionHeld || state.shiftHeld) {
        state.optionHeld = false;
        state.shiftHeld = false;
        syncPrivateTimerUi();
      }
    });
    window.addEventListener("focus", () => {
      if (!state.hidePrivate) {
        syncPrivateTimerUi();
        verifyAuthStatus();
      }
    });
    document.addEventListener("visibilitychange", () => {
      if (!document.hidden && !state.hidePrivate) {
        syncPrivateTimerUi();
        verifyAuthStatus();
      }
    });
    window.addEventListener("pagehide", () => {
      disconnectAuthEvents();
    });
    els.addModalCancel.addEventListener("click", closeAddModal);
    els.addModal.addEventListener("click", (e) => { if (e.target === els.addModal) closeAddModal(); });
    els.undoBtn.addEventListener("click", handleUndo);
    els.redoBtn.addEventListener("click", handleRedo);

    // Inline folder description edit in hero (never visible on Home)
    els.heroEditBtn.addEventListener("click", () => {
      if (!state.folder || !state.serverOnline) return;
      state.editingHeroDesc = true;
      const root = rootFolderOf(state.folder);
      const currentDesc = state.folderMeta?.[state.folder]?.description || (HERO_THEMES[root]?.desc || "");
      els.heroDescInput.value = currentDesc;
      drawHero();
      els.heroDescInput.focus();
      els.heroDescInput.select();
    });
    els.heroDescCancel.addEventListener("click", () => {
      state.editingHeroDesc = false;
      drawHero();
    });
    els.heroDescForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      if (!state.folder || !state.serverOnline) return;
      const desc = els.heroDescInput.value.trim();
      const { data } = await api("/api/folders/meta", {
        method: "POST",
        body: { folder: state.folder, description: desc },
      });
      if (data && data.ok) {
        state.folderMeta = data.folder_meta || state.folderMeta;
        state.editingHeroDesc = false;
        showToast("Folder description updated");
        drawHero();
      } else {
        showToast((data && data.error) || "Could not save description", true);
      }
    });

    // Server shutdown
    els.shutdownBtn.addEventListener("click", async () => {
      if (els.shutdownBtn.disabled) return;
      els.shutdownBtn.disabled = true;
      try {
        const { data } = await api("/api/shutdown", { method: "POST", body: {} });
        if (!data.ok) { showToast(data.error || "Could not stop Bookmarks", true); els.shutdownBtn.disabled = false; return; }
        document.body.appendChild(
          h("div", { className: "server-stopped-overlay" }, [
            h("div", { className: "server-stopped-card" }, [
              h("h2", {}, "Server Stopped Safely"),
              h("p", {}, "Bookmarks server has shut down. You can close this browser tab now."),
            ]),
          ])
        );
      } catch (err) {
        showToast(`Could not stop Bookmarks: ${err}`, true);
        els.shutdownBtn.disabled = false;
      }
    });

    // Trash action buttons (Cleanup & Empty trash)
    els.cleanupTrashBtn.addEventListener("click", handleCleanupTrash);
    els.emptyTrashBtn.addEventListener("click", handleEmptyTrash);

    els.searchInput.addEventListener("input", () => {
      state.query = els.searchInput.value;
      renderFiltered();
      const overflow = els.mainScroll.scrollHeight - els.mainScroll.clientHeight;
      if (state.scrolledSlim && overflow < 150) {
        setSlimHero(false);
        els.mainScroll.scrollTop = 0;
      } else {
        evaluateSlimHero();
      }
    });
    els.sortBtn.addEventListener("click", (e) => { e.stopPropagation(); toggleSortMenu(); });
    document.addEventListener("click", (e) => {
      if (!els.sortMenu.hidden && !els.sortWrap.contains(e.target)) closeSortMenu();
    });

    document.querySelectorAll("#viewSeg .hv-btn").forEach((btn) => {
      btn.addEventListener("click", () => setView(btn.dataset.view));
    });

    els.themeToggle.addEventListener("click", () => {
      const idx = THEME_ORDER.indexOf(state.themeMode);
      applyThemeMode(THEME_ORDER[(idx + 1) % THEME_ORDER.length]);
    });
    if (mqlDark && mqlDark.addEventListener) {
      mqlDark.addEventListener("change", () => { if (state.themeMode === "auto") applyThemeMode("auto"); });
    }

    els.colZoomOutBtn.addEventListener("click", () => stepColumnCount(1));
    els.colZoomInBtn.addEventListener("click", () => stepColumnCount(-1));

    let wheelColAccum = 0;
    window.addEventListener("wheel", (e) => {
      if (!e.altKey || e.ctrlKey || e.metaKey) return;
      if (!els.detailModal.hidden || !els.addModal.hidden || state.view === "list") return;
      if (!e.deltaY) return;
      e.preventDefault();
      wheelColAccum += e.deltaY;
      if (Math.abs(wheelColAccum) >= 40) {
        stepColumnCount(wheelColAccum > 0 ? 1 : -1);
        wheelColAccum = 0;
      }
    }, { passive: false });

    // Sticky full-span hero collapse on scroll (with hysteresis & short-content guard)
    els.mainScroll.addEventListener("scroll", () => {
      evaluateSlimHero({ fromScroll: true });
    });
    window.addEventListener("resize", () => {
      evaluateSlimHero();
      relayoutAllGrids();
    });

    // Detail modal buttons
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
      if (!item || isTrashed(item)) return;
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
        const warnings = Array.isArray(data.warnings) ? data.warnings.filter(Boolean) : [];
        if (warnings.length > 0 && !changed) {
          showToast(`Refresh failed: ${warnings[0]}`, true);
        } else if (warnings.length > 0) {
          showToast(`Refreshed "${item.title}" (${warnings[0]})`);
        } else {
          showToast(changed ? `Refreshed "${item.title}"` : `"${item.title}" is already up to date`);
        }
        await reloadCatalog();
      } else {
        showToast(data.error || "Refresh failed", true);
      }
    });
    els.detailModal.addEventListener("click", (e) => { if (e.target === els.detailModal) closeModal(); });

    // Keyboard shortcuts
    document.addEventListener("keydown", (e) => {
      const active = document.activeElement;
      const tag = (active?.tagName || "").toLowerCase();
      const inField = tag === "input" || tag === "textarea" || tag === "select" || Boolean(active?.isContentEditable);

      if (e.ctrlKey && !e.metaKey && !e.altKey && e.key.toLowerCase() === "n" && state.serverOnline && els.addModal.hidden) {
        e.preventDefault(); openAddModal(); return;
      }
      if (e.key === "Escape") {
        if (state.editingHeroDesc) { state.editingHeroDesc = false; drawHero(); }
        else if (!els.sortMenu.hidden) closeSortMenu();
        else if (!els.addModal.hidden) closeAddModal();
        else if (!els.detailModal.hidden) closeModal();
        else if (state.selectedIds.size > 0 || state.selectedFolders.size > 0) clearSelection();
        return;
      }
      if (!els.detailModal.hidden && !inField && state.modalMode === "view") {
        if (e.key === "ArrowLeft") stepModal(-1);
        if (e.key === "ArrowRight") stepModal(1);
        return;
      }
      if (!inField && els.detailModal.hidden && els.addModal.hidden) {
        if (e.metaKey && (e.key === "Backspace" || e.key === "Delete") && (state.selectedIds.size > 0 || state.selectedFolders.size > 0) && state.serverOnline) {
          e.preventDefault(); deleteSelectedWithConfirm({ permanent: e.altKey }); return;
        }
        if (e.key === "/") { e.preventDefault(); els.searchInput.focus(); return; }
        if (e.key.toLowerCase() === "n" && !e.metaKey && !e.ctrlKey && !e.altKey && state.serverOnline && !inTrashView()) {
          e.preventDefault(); openAddModal(); return;
        }
      }
      if (!inField && (e.metaKey || e.ctrlKey) && !e.altKey && e.key.toLowerCase() === "z" && state.serverOnline) {
        e.preventDefault();
        if (e.shiftKey) handleRedo(); else handleUndo();
        return;
      }
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault(); els.searchInput.focus();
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
          if (data.folder_meta && typeof data.folder_meta === "object") state.folderMeta = data.folder_meta;
          if (data.undo) state.undo = data.undo;
          if (Array.isArray(data.browsers)) state.browsers = data.browsers;
          return;
        }
      } catch {}
      try {
        const res = await fetch("data/entries.json", { cache: "no-store" });
        if (res.ok) {
          const json = await res.json();
          if (Array.isArray(json.items)) {
            state.items = json.items;
            if (json.folder_meta && typeof json.folder_meta === "object") state.folderMeta = json.folder_meta;
            return;
          }
        }
      } catch {}
    }
    const fallback = window.__WISHLIST_CATALOG__;
    state.items = Array.isArray(fallback?.items) ? fallback.items : [];
    state.folderMeta = fallback?.folder_meta && typeof fallback.folder_meta === "object" ? fallback.folder_meta : {};
  }

  async function init() {
    let savedMode = "auto";
    let savedCols = null;
    try {
      savedMode = localStorage.getItem("bookmarks-theme-mode") || "auto";
      const c = localStorage.getItem("bookmarks-column-count-v1");
      if (c !== null) {
        const parsed = parseInt(c, 10);
        if (Number.isInteger(parsed) && parsed >= 1) savedCols = parsed;
      }
    } catch {}
    applyThemeMode(savedMode);
    applyColumnCount(savedCols, { persist: false });
    bindEvents();
    await loadInitialCatalog();
    render();
  }

  init();
})();
