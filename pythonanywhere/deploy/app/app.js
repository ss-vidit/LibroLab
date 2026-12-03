"use strict";

const $ = selector => document.querySelector(selector);
const $$ = selector => Array.from(document.querySelectorAll(selector));

const KEY = "librolab-v4:";
const tokenKey = KEY + "session";
const apiKey = KEY + "api";
const onboardKey = KEY + "onboard";
const draftKey = KEY + "sell-draft";
const userDraftKey = () => KEY + "sell-draft:" + (user && user.id ? user.id : "guest");
const recentSearchKey = KEY + "recent-searches";
const demoOrdersKey = KEY + "demo-orders";
const demoFavKey = KEY + "demo-favs";
const prefsKey = KEY + "prefs";

const safeGet = key => { try { return localStorage.getItem(key); } catch { return null; } };
const safeSet = (key, value) => { try { localStorage.setItem(key, value); } catch { /* storage disabled */ } };
const safeRemove = key => { try { localStorage.removeItem(key); } catch { /* storage disabled */ } };
const readJson = (key, fallback) => {
  try {
    const value = JSON.parse(safeGet(key) ?? "null");
    return value === null || value === undefined ? fallback : value;
  } catch { return fallback; }
};
const readArray = key => {
  const value = readJson(key, []);
  return Array.isArray(value) ? value : [];
};

const configApi = window.LIBROLAB_API_BASE || "";
const defaultApi = configApi ||
  (location.protocol === "https:" ? `${location.origin}/api` : "http://127.0.0.1:8765/api");
const storedApi = safeGet(apiKey);
const userChoseServer = safeGet(apiKey + ":custom") === "1";
let apiBase = storedApi || defaultApi;
// A rebuilt config (new APK/tunnel) should win over a stale saved address,
// unless the user explicitly configured a different server in the app.
if (configApi && storedApi && storedApi !== configApi && !userChoseServer) {
  apiBase = configApi;
  safeSet(apiKey, apiBase);
}
const API_TIMEOUT_MS = 15000;

const CITIES = ["Pune", "Mathura", "Ranchi", "Bhubaneswar"];
const CITY_COORDS = [["Pune", 18.52, 73.86], ["Mathura", 27.49, 77.67], ["Ranchi", 23.34, 85.31], ["Bhubaneswar", 20.30, 85.82]];
const GENRES = ["All", "Fiction", "Academic", "Non-fiction", "Comics", "Children", "Business", "Design", "Self-help", "Other"];
const CONDITIONS = [
  { name: "Like new", desc: "Crisp pages, no markings, minimal shelf wear." },
  { name: "Good", desc: "Clean cover and spine; light reading wear only." },
  { name: "Fair", desc: "Noticeable creases, highlights, or edge wear; fully readable." },
  { name: "Heavily used", desc: "Heavy annotations or worn spine, priced for value." }
];
const PHOTO_LABELS = ["Front cover", "Back cover", "Spine", "Wear / detail"];

const DEMO_BOOKS = [];
/* Fake demo catalog removed — only real server listings are shown.
const DEMO_BOOKS_OLD = [
  {
    id: "demo-1", demo: true, t: "Design Systems", a: "Alla Kholmatova", p: 420, orig: 950,
    c: "Like new", k: "Design", city: "Pune", ed: "1st Edition", lang: "English", fmt: "Paperback", yr: "2017",
    isbn: "9781916059108", ful: "both", dfee: 40, sel: "Aarav M. (Demo)", sellerRating: "4.9 ★ (24 sales)",
    notes: "Clean pages, no highlights. Kept in a smoke-free study.",
    desc: "Practical guide to creating effective design languages and pattern libraries for digital products.",
    ph: [], pal: ["#5b8fd9", "#33569b"], ago: 1, sold: false
  },
  {
    id: "demo-2", demo: true, t: "Introduction to Algorithms", a: "Cormen, Leiserson, Rivest", p: 680, orig: 1450,
    c: "Good", k: "Academic", city: "Pune", ed: "3rd Edition", lang: "English", fmt: "Hardcover", yr: "2009",
    isbn: "9780262033848", ful: "both", dfee: 60, sel: "Sneha R. (Demo)", sellerRating: "4.8 ★ (18 sales)",
    notes: "Light pencil notes in chapters 2–4; binding is tight.",
    desc: "Comprehensive algorithms textbook covering sorting, graph algorithms, dynamic programming, and NP-completeness.",
    ph: [], pal: ["#5b4aa3", "#8d7bd6"], ago: 2, sold: false
  },
  {
    id: "demo-3", demo: true, t: "The Psychology of Money", a: "Morgan Housel", p: 210, orig: 399,
    c: "Like new", k: "Business", city: "Mathura", ed: "Indian Edition", lang: "English", fmt: "Paperback", yr: "2020",
    isbn: "9789390166268", ful: "both", dfee: 35, sel: "Rohan K. (Demo)", sellerRating: "4.9 ★ (31 sales)",
    notes: "Read once, looks brand new.",
    desc: "Timeless lessons on wealth, greed, and happiness told through 19 short stories.",
    ph: [], pal: ["#e0a458", "#b3702b"], ago: 0, sold: false
  },
  {
    id: "demo-4", demo: true, t: "The Shadow of the Wind", a: "Carlos Ruiz Zafón", p: 260, orig: 550,
    c: "Fair", k: "Fiction", city: "Ranchi", ed: "Reprint", lang: "English", fmt: "Paperback", yr: "2005",
    isbn: "9780143034902", ful: "pickup", dfee: 0, sel: "Meera S. (Demo)", sellerRating: "4.7 ★ (11 sales)",
    notes: "Minor spine crease and corner wear; all pages intact.",
    desc: "A literary mystery set in 1945 Barcelona inside the Cemetery of Forgotten Books.",
    ph: [], pal: ["#a85d77", "#d98fa3"], ago: 3, sold: false
  },
  {
    id: "demo-5", demo: true, t: "Maus: A Survivor's Tale", a: "Art Spiegelman", p: 390, orig: 799,
    c: "Good", k: "Comics", city: "Bhubaneswar", ed: "Complete Edition", lang: "English", fmt: "Paperback", yr: "1996",
    isbn: "9780141014081", ful: "both", dfee: 45, sel: "Kabir D. (Demo)", sellerRating: "5.0 ★ (9 sales)",
    notes: "No torn pages or marks.",
    desc: "Pulitzer Prize-winning graphic novel memoir.",
    ph: [], pal: ["#3d7d66", "#6fb59a"], ago: 4, sold: false
  },
  {
    id: "demo-6", demo: true, t: "The Blue Umbrella", a: "Ruskin Bond", p: 110, orig: 195,
    c: "Heavily used", k: "Children", city: "Pune", ed: "Illustrated", lang: "English", fmt: "Paperback", yr: "2012",
    isbn: "9788171673407", ful: "both", dfee: 25, sel: "Ananya P. (Demo)", sellerRating: "4.8 ★ (15 sales)",
    notes: "Name written inside front cover; well-loved copy.",
    desc: "Beloved children's story set in the hills of Garhwal.",
    ph: [], pal: ["#d9735b", "#a8452e"], ago: 5, sold: false
  }
]; */


const ICONS = {
  home: '<path d="M3 11l9-8 9 8v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/>',
  discover: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
  sell: '<path d="M12 5v14M5 12h14"/>',
  messages: '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
  profile: '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-6 8-6s8 2 8 6"/>',
  back: '<path d="M15 6l-6 6 6 6"/>',
  close: '<path d="M18 6L6 18M6 6l12 12"/>',
  heart: '<path d="M12 20s-7-4.5-7-10a4 4 0 0 1 7-2.5A4 4 0 0 1 19 10c0 5.5-7 10-7 10z"/>',
  share: '<circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="M8.6 13.5l6.8 4M15.4 6.5l-6.8 4"/>',
  pin: '<path d="M20 10c0 5-8 12-8 12S4 15 4 10a8 8 0 1 1 16 0z"/><circle cx="12" cy="10" r="2.5"/>',
  send: '<path d="M4 12l16-8-6 16-3-7z"/>',
  flag: '<path d="M5 21V5m0 0c5-4 9 4 14 0v10c-5 4-9-4-14 0"/>',
  ban: '<circle cx="12" cy="12" r="9"/><path d="M5.6 5.6l12.8 12.8"/>',
  id: '<rect x="3" y="5" width="18" height="14" rx="3"/><circle cx="9" cy="11" r="2"/><path d="M14 10h4M14 14h3"/>',
  star: '<path d="m12 3 2.7 5.5 6.1.9-4.4 4.3 1 6.1-5.4-2.9-5.4 2.9 1-6.1L3.2 9.4l6.1-.9z"/>'
};
const ico = name => `<svg viewBox="0 0 24 24" aria-hidden="true">${ICONS[name] || ""}</svg>`;
const esc = v => String(v ?? "").replace(/[&<>"']/g, ch => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));
const safePal = book => [0, 1].map(i => {
  const value = Array.isArray(book?.pal) ? book.pal[i] : "";
  return /^#[0-9a-f]{6}$/i.test(value || "") ? value : "#8e7a5f";
});

let token = safeGet(tokenKey) || "";
let user = null;
let realBooks = [];
let myListings = [];
let favorites = new Set();
const storedDemoFavs = readJson(demoFavKey, []);
let demoFavs = new Set(Array.isArray(storedDemoFavs) ? storedDemoFavs : []);
let chats = [];
let blocked = [];
let limits = { listingsUsed: 0, listingLimit: 5, newChatsUsed: 0, newChatLimit: 5 };
let currentView = "welcome";
let prevView = "home";
let currentBook = null;
let currentChat = null;
let chatPoll = null;
let lastMessageId = 0;
let chatMessages = [];
let fetchingMessages = false;
let chatStamps = {};
let ratingStars = 0;
let ratingConversationId = "";
let ratingTargetId = "";
let livePoll = null;
let liveBusy = false;
let authModeRegister = true;
let homeGenre = "All";
let discoverQuery = "";
let discoverSort = "relevance";
let filters = { genre: "", condition: "", price: "", lang: "" };
let profileListingTab = "available";
let ordersTab = "buying";
let prefs = readJson(prefsKey, { address: "Hostel / Home meetup", notifications: true, genres: [], intent: "Both" });
if (!prefs || typeof prefs !== "object" || Array.isArray(prefs)) {
  prefs = { address: "Hostel / Home meetup", notifications: true, genres: [], intent: "Both" };
}
if (!Array.isArray(prefs.genres)) prefs.genres = [];

const emptyDraft = () => ({ t: "", k: "Fiction", c: "Good", p: "", ph: [], cover: 0, autoCrop: true });
let sellDraft = emptyDraft();
function loadDraftForUser() {
  const saved = readJson(userDraftKey(), null);
  sellDraft = saved && typeof saved === "object"
    ? {
        t: saved.t || "", k: saved.k || "Fiction", c: saved.c || "Good",
        p: saved.p || "", ph: Array.isArray(saved.ph) ? saved.ph.slice(0, 3) : [],
        cover: Number(saved.cover) || 0, autoCrop: saved.autoCrop !== false
      }
    : emptyDraft();
  if (sellDraft.cover < 0 || sellDraft.cover >= sellDraft.ph.length) sellDraft.cover = 0;
}

function toast(msg) {
  const el = $("#toast");
  el.textContent = msg;
  el.classList.add("on");
  clearTimeout(el._t);
  el._t = setTimeout(() => el.classList.remove("on"), 2600);
}

const apiRoot = () => apiBase.replace(/\/api\/?$/, "");
const photoUrl = p => p.startsWith("data:") ? p : `${apiRoot()}${p}`;

function validApiBase(value) {
  const url = new URL(value.trim());
  if (!["http:", "https:"].includes(url.protocol) || !url.pathname.replace(/\/$/, "").endsWith("/api")) {
    throw new Error("Server URL must use HTTP/HTTPS and end in /api");
  }
  return url.href.replace(/\/$/, "");
}

async function request(path, options = {}) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), API_TIMEOUT_MS);
  const headers = { Accept: "application/json", ...(options.headers || {}) };
  if (options.body !== undefined) headers["Content-Type"] = "application/json";
  if (token) headers.Authorization = `Bearer ${token}`;
  try {
    const res = await fetch(`${apiBase}${path}`, { ...options, headers, signal: controller.signal });
    const text = await res.text();
    const data = text ? JSON.parse(text) : {};
    if (!res.ok) {
      if (res.status === 401 && path !== "/auth/login" && path !== "/auth/register") signOutLocal();
      const error = new Error(data.error || `Request failed (${res.status})`);
      error.status = res.status;
      throw error;
    }
    return data;
  } catch (err) {
    if (err.name === "AbortError") throw new Error(`Server timeout at ${apiBase}`);
    throw err;
  } finally {
    clearTimeout(timer);
  }
}

function allBooks() {
  const city = user?.city || "Pune";
  const realIds = new Set(realBooks.map(b => b.id));
  const demos = DEMO_BOOKS.filter(b => !realIds.has(b.id)).map(b => ({ ...b, inCity: b.city === city }));
  return [...realBooks, ...demos];
}

function isSaved(id) {
  return favorites.has(id) || demoFavs.has(id);
}

async function toggleSave(book) {
  if (book.demo) {
    if (demoFavs.has(book.id)) demoFavs.delete(book.id); else demoFavs.add(book.id);
    safeSet(demoFavKey, JSON.stringify([...demoFavs]));
    toast(demoFavs.has(book.id) ? "Saved to your collection" : "Removed from saved");
  } else if (user) {
    const next = !favorites.has(book.id);
    await request(`/favorites/${book.id}`, { method: next ? "PUT" : "DELETE" });
    if (next) favorites.add(book.id); else favorites.delete(book.id);
    toast(next ? "Saved to your collection" : "Removed from saved");
  }
  renderActiveScreen();
}

function go(view, pushPrev = true) {
  // Admin accounts are admin-only: no marketplace, selling, or buying screens.
  if (user?.role === "admin" && !["admin", "welcome"].includes(view)) view = "admin";
  if (currentView === "chat" && view !== "chat") stopChatPolling();
  if (pushPrev && ["home", "discover", "sell", "messages", "profile", "saved", "orders"].includes(currentView)) {
    prevView = currentView;
  }
  currentView = view;
  $$(".scr").forEach(s => s.classList.toggle("on", s.id === view));
  const hideNav = ["welcome", "onboarding", "detail", "chat", "checkout", "orderConfirm", "admin"].includes(view);
  $("#nav").hidden = hideNav || user?.role === "admin";
  $$("#nav .nv").forEach(btn => btn.classList.toggle("on", btn.dataset.nav === view));
  $("#nav").classList.toggle("admin-nav", user?.role === "admin");
  renderActiveScreen();
  if (window.LibroLab3D) {
    if (view === "detail") window.LibroLab3D.show("detailMainCover");
    else if (view === "sell") {
      const preview = $("#scanPreview");
      if (preview && !preview.hidden) window.LibroLab3D.show("scanPreview");
      else window.LibroLab3D.hide();
    }
    else window.LibroLab3D.hide();
  }
}

function renderActiveScreen() {
  if (currentView === "home") renderHome();
  else if (currentView === "discover") renderDiscover();
  else if (currentView === "detail" && currentBook) renderDetail(currentBook);
  else if (currentView === "sell") renderSell();
  else if (currentView === "saved") renderSaved();
  else if (currentView === "messages") renderInbox();
  else if (currentView === "checkout" && currentBook) renderCheckout(currentBook);
  else if (currentView === "orders") renderOrders();
  else if (currentView === "profile") renderProfile();
}

function bookCardHtml(book) {
  const saved = isSaved(book.id);
  const cover = book.ph?.length
    ? `<img src="${esc(photoUrl(book.ph[0]))}" alt="${esc(book.t)}">`
    : `<div class="bcover-art"><small>${esc(book.k)}</small><b>${esc(book.t)}</b></div>`;
  return `
    <article class="bcard ${book.sold ? "is-sold" : ""}">
      <button class="save-btn ${saved ? "saved" : ""}" data-save-id="${esc(book.id)}" type="button" aria-label="Save ${esc(book.t)}">${ico("heart")}</button>
      <button data-open-id="${esc(book.id)}" type="button" style="text-align:left">
        <div class="bcover" style="--c1:${safePal(book)[0]};--c2:${safePal(book)[1]}">${cover}</div>
        <div class="bcard-body">
          <div class="bcard-title">${esc(book.t)}</div>
          <div class="bcard-author">${esc(book.a)}</div>
          <div class="bcard-meta">
            <span class="bcard-price">₹${book.p}</span>
            <span class="bcard-cond">${book.sold ? "Sold" : esc(book.c)}</span>
          </div>
        </div>
      </button>
    </article>`;
}

function bindBookCards(root) {
  root.querySelectorAll("[data-open-id]").forEach(btn => {
    btn.addEventListener("click", () => {
      const book = [...allBooks(), ...myListings].find(b => b.id === btn.dataset.openId);
      if (book) { currentBook = book; go("detail"); }
    });
  });
  root.querySelectorAll("[data-save-id]").forEach(btn => {
    btn.addEventListener("click", e => {
      e.stopPropagation();
      const book = [...allBooks(), ...myListings].find(b => b.id === btn.dataset.saveId);
      if (book) toggleSave(book).catch(err => toast(err.message));
    });
  });
}

/* HOME */
function renderHome() {
  const hr = new Date().getHours();
  $("#homeGreeting").textContent = hr < 12 ? "GOOD MORNING" : hr < 18 ? "GOOD AFTERNOON" : "GOOD EVENING";
  $("#homeUserName").textContent = user?.name || "Reader";
  $("#homeAvatarBtn").textContent = (user?.name || "R").slice(0, 1).toUpperCase();
  $("#homeLocationBtn").innerHTML = `${esc((user?.city || "Pune").toUpperCase())} &rarr;`;

  $("#homeGenreChips").innerHTML = GENRES.slice(0, 7).map(g =>
    `<button class="chip ${homeGenre === g ? "on" : ""}" data-hgenre="${esc(g)}" type="button">${esc(g)}</button>`
  ).join("");
  $$("#homeGenreChips [data-hgenre]").forEach(b => b.addEventListener("click", () => { homeGenre = b.dataset.hgenre; renderHome(); }));

  const pool = allBooks().filter(b => !b.sold && (homeGenre === "All" || b.k === homeGenre));
  const preferred = prefs.genres?.length ? pool.filter(b => prefs.genres.includes(b.k)) : [];
  const recommended = (preferred.length ? preferred : pool).slice(0, 8);
  const recent = [...pool].sort((a, b) => (a.ago ?? 9) - (b.ago ?? 9)).slice(0, 8);
  const near = pool.filter(b => b.city === (user?.city || "Pune"));

  const cfBooks = (recommended.length ? recommended : pool).slice(0, 8);
  const cfEl = $("#homeCoverflow");
  const cfMeta = $("#homeCoverflowMeta");
  if (cfBooks.length) {
    cfEl.innerHTML = cfBooks.map((b, i) => {
      const art = b.ph?.length
        ? `<img src="${esc(photoUrl(b.ph[0]))}" alt="${esc(b.t)}">`
        : `<small class="mono">${esc(b.k)}</small><b style="font-size:18px;line-height:1.15">${esc(b.t)}</b><span class="mono" style="font-size:10px;opacity:.75">${esc(b.a)}</span>`;
      return `<div class="cf-item ${i === 0 ? "active" : ""}" data-cf-idx="${i}"><div class="cf-cover" style="--c1:${safePal(b)[0]};--c2:${safePal(b)[1]}">${art}</div></div>`;
    }).join("");

    const setCfActive = idx => {
      const b = cfBooks[idx];
      if (!b) return;
      $$("#homeCoverflow .cf-item").forEach((el, i) => el.classList.toggle("active", i === idx));
      const pad = n => String(n).padStart(2, "0");
      cfMeta.innerHTML = `
        <div class="row">
          <span class="cf-idx">${pad(idx + 1)} / ${pad(cfBooks.length)}</span>
          <span class="pill-badge gold">₹${b.p} · ${esc(b.c)}</span>
        </div>
        <div class="cf-title">${esc(b.t)}</div>
        <div class="cf-sub">${esc(b.a)} &nbsp;·&nbsp; ${esc(b.yr || "2024")} — ${esc(b.k)}</div>`;
    };
    setCfActive(0);

    $$("#homeCoverflow .cf-item").forEach(el => {
      el.addEventListener("click", () => {
        const idx = Number(el.dataset.cfIdx);
        if (el.classList.contains("active")) {
          currentBook = cfBooks[idx];
          go("detail");
        } else {
          el.scrollIntoView({ behavior: "smooth", inline: "center", block: "nearest" });
          setCfActive(idx);
        }
      });
    });

    cfEl.onscroll = () => {
      const center = cfEl.scrollLeft + cfEl.clientWidth / 2;
      let bestIdx = 0, bestDist = Infinity;
      $$("#homeCoverflow .cf-item").forEach((el, i) => {
        const d = Math.abs((el.offsetLeft + el.offsetWidth / 2) - center);
        if (d < bestDist) { bestDist = d; bestIdx = i; }
      });
      setCfActive(bestIdx);
    };
  } else {
    cfEl.innerHTML = "";
    cfMeta.innerHTML = `<p class="sm mut">No books in ${esc(user?.city || "your city")} for this genre. Tap your city above to switch.</p>`;
  }

  $("#homeRecommended").innerHTML = recommended.map(bookCardHtml).join("") || `<p class="sm mut">No books in ${esc(user?.city || "your city")} for this genre. Tap your city above to change it.</p>`;
  $("#homeRecent").innerHTML = recent.map(bookCardHtml).join("");
  $("#homeRecentNote").textContent = realBooks.length ? `${realBooks.length} live` : "Demo catalog";
  $("#homeNearHeading").textContent = `Books near you (${esc(user?.city || "Pune")})`;
  $("#homeNearCount").textContent = `${near.length} available`;
  $("#homeNearGrid").innerHTML = (near.length ? near : pool.slice(0, 4)).map(bookCardHtml).join("");
  bindBookCards($("#home"));
}

/* DISCOVER & SEARCH */
function renderDiscover() {
  const recent = readArray(recentSearchKey);
  const hasQuery = Boolean(discoverQuery.trim() || Object.values(filters).some(Boolean));
  $("#discoverIdle").hidden = hasQuery;
  $("#discoverResultsWrap").hidden = !hasQuery;
  $("#discoverClearSearchBtn").hidden = !discoverQuery;

  if (!hasQuery) {
    $("#recentSearchesWrap").hidden = !recent.length;
    $("#recentSearchesChips").innerHTML = recent.map(q => `<button class="chip" data-rq="${esc(q)}" type="button">${esc(q)}</button>`).join("");
    $$("#recentSearchesChips [data-rq]").forEach(b => b.addEventListener("click", () => { discoverQuery = b.dataset.rq; $("#discoverSearchInput").value = discoverQuery; renderDiscover(); }));
    $("#discoverGenreChips").innerHTML = GENRES.filter(g => g !== "All").map(g => `<button class="chip" data-dg="${esc(g)}" type="button">${esc(g)}</button>`).join("");
    $$("#discoverGenreChips [data-dg]").forEach(b => b.addEventListener("click", () => { filters.genre = b.dataset.dg; renderDiscover(); }));
    $("#discoverSuggestedGrid").innerHTML = allBooks().filter(b => !b.sold).slice(0, 6).map(bookCardHtml).join("");
    bindBookCards($("#discoverSuggestedGrid"));
    return;
  }

  let res = allBooks().filter(b => !b.sold);
  const q = discoverQuery.trim().toLowerCase();
  if (q) res = res.filter(b => b.t.toLowerCase().includes(q) || b.a.toLowerCase().includes(q) || (b.isbn || "").toLowerCase().includes(q));
  if (filters.genre) res = res.filter(b => b.k === filters.genre);
  if (filters.condition) res = res.filter(b => b.c === filters.condition);
  if (filters.lang) res = res.filter(b => (b.lang || "English") === filters.lang);
  if (filters.price) {
    const [min, max] = filters.price.split("-").map(Number);
    res = res.filter(b => b.p >= min && b.p <= max);
  }
  if (discoverSort === "newest") res.sort((a, b) => (a.ago ?? 9) - (b.ago ?? 9));
  else if (discoverSort === "price_asc") res.sort((a, b) => a.p - b.p);
  else if (discoverSort === "price_desc") res.sort((a, b) => b.p - a.p);

  $("#discoverCount").textContent = `${res.length} result${res.length === 1 ? "" : "s"}`;
  const activeChips = Object.entries(filters).filter(([, v]) => v).map(([k, v]) =>
    `<button class="chip on" data-clear-f="${k}" type="button">${esc(v)} ✕</button>`
  );
  if (activeChips.length) activeChips.push(`<button class="chip" id="inlineResetF" type="button">Reset all</button>`);
  $("#activeFilterChips").innerHTML = activeChips.join("");
  $$("#activeFilterChips [data-clear-f]").forEach(b => b.addEventListener("click", () => { filters[b.dataset.clearF] = ""; renderDiscover(); }));
  $("#inlineResetF")?.addEventListener("click", resetFilters);

  $("#discoverResultsGrid").innerHTML = res.map(bookCardHtml).join("");
  $("#discoverEmpty").hidden = res.length > 0;
  bindBookCards($("#discoverResultsGrid"));
}

function resetFilters() {
  filters = { genre: "", condition: "", price: "", lang: "" };
  discoverQuery = "";
  $("#discoverSearchInput").value = "";
  renderDiscover();
}

/* BOOK DETAILS */
function renderDetail(book) {
  const photos = book.ph || [];
  let activeIdx = 0;
  const setMain = idx => {
    activeIdx = idx;
    const src = photos[idx];
    $("#detailMainCover").innerHTML = src
      ? `<img src="${esc(photoUrl(src))}" alt="${esc(book.t)} photo ${idx + 1}">`
      : `<div class="bcover" style="height:100%;--c1:${safePal(book)[0]};--c2:${safePal(book)[1]}"><div class="bcover-art"><small>${esc(book.k)} · Artwork</small><b>${esc(book.t)}</b><span>${esc(book.a)}</span></div></div>`;
    $$("#detailThumbs .thumb-btn").forEach((t, i) => t.classList.toggle("on", i === idx));
    if (window.LibroLab3D) {
      const cover = src ? (src.startsWith("data:") || src.startsWith("cover-") ? src : photoUrl(src)) : "cover-wild.jpg";
      window.LibroLab3D.setCover(cover);
    }
  };
  $("#detailThumbs").innerHTML = photos.length
    ? photos.map((p, i) => `<button class="thumb-btn ${i === 0 ? "on" : ""}" data-tidx="${i}" type="button"><img src="${esc(photoUrl(p))}" alt=""><span class="thumb-cap">${PHOTO_LABELS[i] || `Photo ${i + 1}`}</span></button>`).join("")
    : `<span class="xs mut">${book.sold ? "This book has been sold — seller photos were removed." : "No photos added — showing generated cover artwork."}</span>`;
  $$("#detailThumbs [data-tidx]").forEach(b => b.addEventListener("click", () => setMain(Number(b.dataset.tidx))));
  setMain(0);

  const saved = isSaved(book.id);
  $("#detailSaveBtn").innerHTML = ico("heart");
  $("#detailSaveBtn").style.color = saved ? "var(--gold)" : "var(--ink)";
  $("#detailSaveBtn").setAttribute("aria-label", saved ? "Remove saved book" : "Save book");
  const total = book.p;

  $("#detailMeta").innerHTML = `
    <div class="row">
      <span class="pill-badge ${book.demo ? "amber" : "green"}">${book.demo ? "Sample listing (Demo)" : "Verified live listing"}</span>
      <span class="pill-badge">${esc(book.c)}</span>
    </div>
    <div>
      <h1 class="h1">${esc(book.t)}</h1>
      <p class="mut">${esc(book.a)}</p>
    </div>
    <div class="row">
      <div>
        <span style="font-size:28px;font-weight:800">₹${book.p}</span>
        ${book.orig ? `<span class="mut sm" style="text-decoration:line-through;margin-left:8px">₹${book.orig}</span>` : ""}
      </div>
      <span class="xs mut">Local meetup · no delivery</span>
    </div>
    <div class="card stack">
      <div class="h3">Condition</div>
      <p class="sm">${esc(book.notes || "No wear notes added by the seller.")}</p>
    </div>
    <div class="card">
      <div class="h3">Book details</div>
      <div class="grid-2 mt-2 sm">
        <div><span class="mut">Category:</span> ${esc(book.k)}</div>
        <div><span class="mut">City:</span> ${esc(book.city)}</div>
      </div>
    </div>
    <div class="card row">
      <div>
        <div class="h3">${esc(book.sel || "Seller")}</div>
        <div class="xs mut">${esc(book.sellerRating || `Member in ${book.city}`)}</div>
      </div>
      <span class="pill-badge">${esc(book.city)}</span>
    </div>
  `;

  $("#detailTotalLabel").textContent = "Price";
  $("#detailTotalPrice").textContent = `₹${total}`;
  const isMine = book.sel === "You" || Boolean(user && book.sellerId === user.id);
  const adminViewing = user?.role === "admin";
  $("#detailBuyBtn").disabled = book.sold || isMine || adminViewing;
  $("#detailBuyBtn").hidden = adminViewing;
  $("#detailBuyBtn").textContent = book.sold ? "Sold" : isMine ? "Your listing" : "Message seller";
}

/* Keep the full photo, scaled down for upload, when auto-crop is turned off. */
async function resizeFullPhoto(file) {
  const url = URL.createObjectURL(file);
  try {
    const img = new Image();
    img.src = url;
    await new Promise((res, rej) => { img.onload = res; img.onerror = rej; });
    const scale = Math.min(1, 1000 / Math.max(img.width, img.height));
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(img.width * scale);
    canvas.height = Math.round(img.height * scale);
    canvas.getContext("2d").drawImage(img, 0, 0, canvas.width, canvas.height);
    return canvas.toDataURL("image/jpeg", 0.82);
  } finally {
    URL.revokeObjectURL(url);
  }
}

/* Find the book-shaped region in a photo and crop it for the listing cover. */
async function cropBookCover(file) {
  const url = URL.createObjectURL(file);
  try {
    const img = new Image();
    img.src = url;
    await new Promise((res, rej) => { img.onload = res; img.onerror = rej; });
    const maxSide = 1000;
    const scale = Math.min(1, maxSide / Math.max(img.width, img.height));
    const w = Math.max(1, Math.round(img.width * scale));
    const h = Math.max(1, Math.round(img.height * scale));
    const source = document.createElement("canvas");
    source.width = w; source.height = h;
    const sctx = source.getContext("2d");
    sctx.drawImage(img, 0, 0, w, h);

    // Analyse a small grayscale grid so the search stays fast on phones.
    const gw = 40;
    const gh = Math.max(20, Math.round(gw * h / w));
    const pixels = sctx.getImageData(0, 0, w, h).data;
    const gray = new Float32Array(gw * gh);
    for (let y = 0; y < gh; y++) {
      for (let x = 0; x < gw; x++) {
        const sx = Math.min(w - 1, Math.floor((x + 0.5) * w / gw));
        const sy = Math.min(h - 1, Math.floor((y + 0.5) * h / gh));
        const i = (sy * w + sx) * 4;
        gray[y * gw + x] = (pixels[i] * 0.299 + pixels[i + 1] * 0.587 + pixels[i + 2] * 0.114) / 255;
      }
    }
    const edge = (x, y) => {
      if (x < 1 || y < 1 || x >= gw - 1 || y >= gh - 1) return 0;
      const gx = gray[y * gw + x + 1] - gray[y * gw + x - 1];
      const gy = gray[(y + 1) * gw + x] - gray[(y - 1) * gw + x];
      return Math.hypot(gx, gy);
    };

    let best = null;
    for (const ratio of [0.68, 0.75, 0.82]) {
      for (const fraction of [0.5, 0.6, 0.7, 0.8, 0.9]) {
        const cw = Math.max(8, Math.round(fraction * gw));
        const ch = Math.min(gh, Math.round(cw / ratio));
        if (ch < 10) continue;
        for (let x = 0; x + cw < gw; x += 4) {
          for (let y = 0; y + ch < gh; y += 4) {
            let border = 0, borderN = 0, inside = 0, insideN = 0;
            for (let i = 0; i < cw; i++) {
              border += edge(x + i, y) + edge(x + i, y + ch - 1); borderN += 2;
            }
            for (let j = 0; j < ch; j++) {
              border += edge(x, y + j) + edge(x + cw - 1, y + j); borderN += 2;
            }
            for (let j = 3; j < ch - 3; j += 3) {
              for (let i = 3; i < cw - 3; i += 3) { inside += edge(x + i, y + j); insideN++; }
            }
            const score = border / Math.max(1, borderN)
              - 0.35 * (inside / Math.max(1, insideN))
              + 0.05 * (cw * ch) / (gw * gh);
            if (!best || score > best.score) best = { score, x, y, cw, ch };
          }
        }
      }
    }

    let sx = 0, sy = 0, sw = w, sh = h;
    if (best && best.score > 0.05) {
      sx = Math.floor(best.x * w / gw);
      sy = Math.floor(best.y * h / gh);
      sw = Math.ceil(best.cw * w / gw);
      sh = Math.ceil(best.ch * h / gh);
      const pad = Math.round(Math.min(sw, sh) * 0.03);
      sx = Math.max(0, sx - pad); sy = Math.max(0, sy - pad);
      sw = Math.min(w - sx, sw + pad * 2);
      sh = Math.min(h - sy, sh + pad * 2);
    }
    const out = document.createElement("canvas");
    out.width = sw; out.height = sh;
    out.getContext("2d").drawImage(source, sx, sy, sw, sh, 0, 0, sw, sh);
    return out.toDataURL("image/jpeg", 0.82);
  } finally {
    URL.revokeObjectURL(url);
  }
}

/* SIMPLE SELL FORM — name, category, condition, price, up to 3 photos */
function renderSell() {
  $("#sellQuotaLabel").textContent = `${limits.listingsUsed}/${limits.listingLimit} listings · ${limits.newChatsUsed || 0}/${limits.newChatLimit || 5} chats today`;
  const body = $("#sellBody");
  body.innerHTML = `
    <div class="card stack">
      <div class="field"><label for="sName">Book name</label>
        <input class="input" id="sName" value="${esc(sellDraft.t)}" placeholder="e.g. Design Systems" maxlength="120"></div>
      <div class="field"><label for="sCategory">Category</label>
        <select class="select" id="sCategory">${GENRES.filter(g => g !== "All").map(g => `<option ${sellDraft.k === g ? "selected" : ""}>${g}</option>`).join("")}</select></div>
      <div class="field"><label for="sCondition">Condition</label>
        <select class="select" id="sCondition">${CONDITIONS.map(c => `<option ${sellDraft.c === c.name ? "selected" : ""}>${c.name}</option>`).join("")}</select></div>
      <div class="field"><label for="sPrice">Price (₹)</label>
        <input class="input" id="sPrice" type="number" inputmode="numeric" enterkeyhint="done" min="1" max="100000" value="${esc(sellDraft.p)}" placeholder="250"></div>
    </div>
    <div class="card stack">
      <div>
        <h2 class="h3">Book photos</h2>
        <p class="xs mut mt-1">Tap a slot to add up to 3 photos. Auto-crop finds the front cover for you.</p>
      </div>
      <label class="row" style="font-size:12px;color:var(--mut)">
        <span>Auto-crop front cover</span>
        <input id="sAutoCrop" type="checkbox" ${sellDraft.autoCrop ? "checked" : ""}>
      </label>
      <input id="sPhotoFile" class="sr-file" type="file" accept="image/*" multiple>
      <div class="photo-slots" id="sPhotoGrid"></div>
    </div>
    <p class="xs mut">Buyers message you to arrange a local meetup and payment — no delivery or platform checkout is involved.</p>`;

  const drawPhotos = () => {
    $("#sPhotoGrid").innerHTML = [0, 1, 2].map(i => {
      const photo = sellDraft.ph[i];
      if (!photo) {
        return `<label class="photo-slot add" for="sPhotoFile" aria-label="Add photo ${i + 1}"><span>+</span></label>`;
      }
      return `
        <div class="photo-slot ${i === sellDraft.cover ? "cover" : ""}" data-slot="${i}" role="button" tabindex="0" aria-label="Use photo ${i + 1} as cover">
          <img src="${esc(photo)}" alt="Book photo ${i + 1}">
          ${i === sellDraft.cover ? `<span class="cover-tag">Cover</span>` : ""}
          <button class="photo-remove" data-rmph="${i}" type="button" aria-label="Remove photo ${i + 1}">&times;</button>
        </div>`;
    }).join("");

    $$("#sPhotoGrid [data-rmph]").forEach(btn => btn.addEventListener("click", e => {
      e.stopPropagation();
      sellDraft.ph.splice(Number(btn.dataset.rmph), 1);
      if (sellDraft.cover >= sellDraft.ph.length) sellDraft.cover = 0;
      drawPhotos();
    }));
    $$("#sPhotoGrid [data-slot]").forEach(slot => slot.addEventListener("click", () => {
      sellDraft.cover = Number(slot.dataset.slot);
      drawPhotos();
      if (sellDraft.ph[sellDraft.cover] && window.LibroLab3D) {
        window.LibroLab3D.show("scanPreview");
        window.LibroLab3D.setCover(sellDraft.ph[sellDraft.cover]);
      }
    }));
    const preview = $("#scanPreview");
    if (preview) {
      preview.hidden = !sellDraft.ph.some(Boolean);
      if (preview.hidden && currentView === "sell" && window.LibroLab3D) window.LibroLab3D.hide();
    }
  };
  drawPhotos();

  $("#sName").addEventListener("input", e => sellDraft.t = e.target.value);
  $("#sCategory").addEventListener("change", e => sellDraft.k = e.target.value);
  $("#sCondition").addEventListener("change", e => sellDraft.c = e.target.value);
  $("#sPrice").addEventListener("input", e => sellDraft.p = e.target.value);
  $("#sAutoCrop").addEventListener("change", e => { sellDraft.autoCrop = e.target.checked; });
  $("#sPhotoFile").addEventListener("change", async e => {
    let slot = 0;
    for (const file of Array.from(e.target.files || [])) {
      while (slot < 3 && sellDraft.ph[slot]) slot++;
      if (slot >= 3) break;
      try {
        sellDraft.ph[slot] = await (sellDraft.autoCrop ? cropBookCover(file) : resizeFullPhoto(file));
      } catch {
        try {
          sellDraft.ph[slot] = await resizeFullPhoto(file);
          toast("Photo added without auto-crop");
        } catch {
          toast("A photo could not be read");
          continue;
        }
      }
      slot++;
    }
    e.target.value = "";
    drawPhotos();
    const preview = $("#scanPreview");
    if (preview) preview.hidden = !sellDraft.ph.some(Boolean);
    if (sellDraft.ph[0] && window.LibroLab3D) {
      window.LibroLab3D.show("scanPreview");
      window.LibroLab3D.setCover(sellDraft.ph[0]);
      toast("Your cover is floating above");
    } else if (window.LibroLab3D) {
      window.LibroLab3D.hide();
    }
  });
}

async function publishListing() {
  if (!user) return openAuthSheet(true);
  if (!sellDraft.t.trim()) return toast("Book name is required");
  if (!sellDraft.p) return toast("Price is required");
  const list = sellDraft.ph.filter(Boolean);
  const cover = list[sellDraft.cover] || list[0];
  const photos = cover ? [cover, ...list.filter(photo => photo !== cover)] : [];
  const res = await request("/books", {
    method: "POST",
    body: JSON.stringify({
      t: sellDraft.t.trim(), a: "—", p: Number(sellDraft.p),
      c: sellDraft.c, k: sellDraft.k, ph: photos
    })
  });
  safeRemove(userDraftKey());
  sellDraft = emptyDraft();
  await refreshAll();
  currentBook = res.book;
  toast("Listing published!");
  go("detail");
}

/* SAVED BOOKS */
function renderSaved() {
  const savedList = allBooks().filter(b => isSaved(b.id));
  $("#savedGrid").innerHTML = savedList.map(bookCardHtml).join("");
  $("#savedEmpty").hidden = savedList.length > 0;
  bindBookCards($("#savedGrid"));
}

/* MESSAGES */
function renderInbox() {
  const list = $("#chatInboxList");
  if (!chats.length) {
    list.innerHTML = `<div class="card" style="text-align:center"><h3 class="h3">No messages yet</h3><p class="sm mut mt-1">Message a seller from any live book listing to ask about condition or pickup.</p></div>`;
    return;
  }
  list.innerHTML = chats.map(c => `
    <button class="card row" data-chat-id="${esc(c.id)}" type="button" style="text-align:left">
      <div style="flex:1;min-width:0">
        <div class="h3">${esc(c.peer?.name || "Reader")}</div>
        <div class="xs mut">${esc(c.book?.t || "Book")} · ₹${c.book?.p ?? ""}</div>
      </div>
      <span class="pill-badge">Open</span>
    </button>`).join("");
  $$("[data-chat-id]").forEach(b => b.addEventListener("click", () => {
    const chat = chats.find(x => x.id === b.dataset.chatId);
    if (chat) openChatObject(chat);
  }));
}

async function openChatForBook(book) {
  if (!user) return openAuthSheet(false);
  if (book.demo) {
    toast("Sample listing — create or open a live listing to chat with a real seller");
    return;
  }
  const res = await request("/chats", { method: "POST", body: JSON.stringify({ listingId: book.id }) });
  await refreshChats();
  const fresh = (res.chat && res.chat.otherUser) ? { ...res.chat, peer: res.chat.otherUser } : res.chat;
  openChatObject(fresh);
}

function openChatObject(chat) {
  currentChat = (chat && chat.otherUser && !chat.peer) ? { ...chat, peer: chat.otherUser } : chat;
  lastMessageId = 0;
  chatMessages = [];
  renderMessages();
  $("#chatPeerName").textContent = chat.peer?.name || "Seller";
  $("#chatPeerSub").textContent = chat.peer?.city ? `In ${chat.peer.city}` : "LibroLab member";
  ratingConversationId = chat.id || "";
  ratingTargetId = chat.peer?.id || "";
  if (chat.peer?.id) {
    request(`/users/${chat.peer.id}/ratings`).then(summary => {
      if (currentChat?.id !== chat.id || !summary.count) return;
      $("#chatPeerSub").textContent += ` · ★ ${summary.average}`;
    }).catch(() => {});
  }
  $("#chatBookPreview").innerHTML = `
    <div style="flex:1;min-width:0"><div class="sm" style="font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(chat.book?.t)}</div><div class="xs mut">₹${chat.book?.p} · ${esc(chat.book?.c || "")}</div></div>
    <span class="pill-badge">Listing</span>`;
  $("#chatQuickReplies").innerHTML = [
    "Is this still available?",
    "Any pen or pencil markings?",
    "Can we do local pickup?",
    "What edition is this?"
  ].map(txt => `<button class="chip" data-qr="${esc(txt)}" type="button">${esc(txt)}</button>`).join("");
  $$("#chatQuickReplies [data-qr]").forEach(b => b.addEventListener("click", () => { $("#chatInput").value = b.dataset.qr; $("#chatInput").focus(); }));
  go("chat");
  fetchMessages();
  stopChatPolling();
  chatPoll = setInterval(fetchMessages, 3500);
}

function renderMessages() {
  const el = $("#chatMessages");
  if (!el) return;
  const nearBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 60;
  el.dataset.chatId = currentChat?.id || "";
  el.innerHTML = `
    <div class="msg-bubble system">Keep payments safe: meet in public places for pickup or verify condition photos before paying.</div>
    ${chatMessages.map(m => {
      if (m.share) {
        return `<div class="msg-bubble system">Contact shared: ${esc(m.share.name)} · ${esc(m.share.phone || "No phone")} · ${esc(m.share.address || m.share.city || "No address")}</div>`;
      }
      return `<div class="msg-bubble ${m.mine ? "me" : "them"}">${esc(m.body)}<time>${new Date(m.at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}</time></div>`;
    }).join("")}`;
  if (nearBottom) el.scrollTop = el.scrollHeight;
}

async function fetchMessages() {
  if (!currentChat || fetchingMessages) return;
  fetchingMessages = true;
  try {
    const res = await request(`/chats/${currentChat.id}/messages?after=${lastMessageId}`);
    const messages = (res.messages || []).map(m => ({
      id: m.id,
      mine: m.senderId === user?.id,
      body: m.body,
      share: m.shareDetails && m.contact ? m.contact : null,
      at: m.createdAt
    }));
    if (messages.length) {
      chatMessages = chatMessages.concat(messages);
      lastMessageId = messages[messages.length - 1].id;
      renderMessages();
    }
  } catch (error) {
    if (error?.status === 404 && currentChat) {
      stopChatPolling();
      const wasSelling = user?.id && myListings.some(b => b.id === currentChat.listingId);
      go("messages", false);
      toast(wasSelling ? "Listing sold — chat closed" : "This listing is no longer available — chat closed");
    }
  }
  finally { fetchingMessages = false; }
}

function stopChatPolling() { clearInterval(chatPoll); chatPoll = null; }

/* CHECKOUT & ORDERS (DEMO) */
function renderCheckout(book) {
  const total = book.p;
  $("#checkoutTotal").textContent = `₹${total}`;
  $("#checkoutBody").innerHTML = `
    <div class="card stack">
      <div class="h3">Order summary</div>
      <div class="row"><span class="sm">${esc(book.t)}</span><b>₹${book.p}</b></div>
      <hr style="border:0;border-top:1px solid var(--border)">
      <div class="row"><b>Total</b><b>₹${total}</b></div>
      <p class="xs mut">No delivery or platform fees. Arrange payment and handover directly with the seller.</p>
    </div>
    <div class="card stack">
      <div class="h3">Meetup details</div>
      <div class="field"><label>Meetup spot</label><input class="input" id="coAddr" value="${esc(prefs.address)}"></div>
      <div class="field"><label>Arrangement</label>
        <select class="select" id="coFul">
          <option value="pickup">Local meetup (${esc(book.city)})</option>
        </select>
      </div>
      <div class="field"><label>Payment</label>
        <select class="select" id="coPay">
          <option>Arrange with seller</option>
        </select>
      </div>
      <p class="xs mut">This is a demo record only — no money is collected in the app.</p>
    </div>`;
}

function placeDemoOrder() {
  const book = currentBook;
  if (!book) return;
  const total = book.p;
  const order = {
    id: "ORD-" + Math.random().toString(36).slice(2, 7).toUpperCase(),
    bookTitle: book.t, bookAuthor: book.a, price: total,
    status: "Meetup arranged",
    role: "buying", method: $("#coPay").value, addr: $("#coAddr").value,
    at: new Date().toLocaleDateString()
  };
  const orders = readArray(demoOrdersKey);
  orders.unshift(order);
  safeSet(demoOrdersKey, JSON.stringify(orders));
  $("#orderConfirmDetails").innerHTML = `
    <div class="row sm"><span class="mut">Order ID</span><b>${order.id}</b></div>
    <div class="row sm"><span class="mut">Book</span><b>${esc(order.bookTitle)}</b></div>
    <div class="row sm"><span class="mut">Status</span><span class="pill-badge blue">${order.status}</span></div>
    <div class="row sm"><span class="mut">Total (Demo)</span><b>₹${order.price}</b></div>`;
  go("orderConfirm");
}

function renderOrders() {
  const orders = readArray(demoOrdersKey);
  const filtered = orders.filter(o => o.role === ordersTab);
  $("#ordersBuyingTab").classList.toggle("on", ordersTab === "buying");
  $("#ordersSellingTab").classList.toggle("on", ordersTab === "selling");
  $("#ordersList").innerHTML = filtered.length ? filtered.map(o => `
    <div class="card stack">
      <div class="row"><b>${esc(o.bookTitle)}</b><span class="pill-badge blue">${esc(o.status)}</span></div>
      <div class="xs mut">${o.id} · ${o.at} · ₹${o.price}</div>
      ${o.status !== "Completed" ? `<button class="btn ghost sm-btn" data-confirm-ord="${o.id}" type="button">Confirm receipt &amp; mark completed</button>` : `<span class="xs" style="color:var(--green)">Completed</span>`}
    </div>`).join("") : `<div class="card" style="text-align:center"><p class="sm mut">No ${ordersTab} demo orders yet.</p></div>`;
  $$("[data-confirm-ord]").forEach(b => b.addEventListener("click", () => {
    const all = readArray(demoOrdersKey);
    const target = all.find(x => x.id === b.dataset.confirmOrd);
    if (target) target.status = "Completed";
    safeSet(demoOrdersKey, JSON.stringify(all));
    toast("Order marked completed");
    renderOrders();
  }));
}

/* PROFILE */
function renderProfile() {
  const mine = myListings.filter(b => profileListingTab === "available" ? b.status === "available" : b.status === "sold");
  const draftExists = Boolean(sellDraft.t || sellDraft.p);
  $("#profileContent").innerHTML = `
    <div class="card row">
      <div>
        <div class="h2">${esc(user?.name || "Guest Reader")}</div>
        <div class="xs mut">${esc(user?.email || "Not signed in")} · ${esc(user?.city || "Pune")}</div>
      </div>
      <span class="pill-badge gold">${user?.role === "admin" ? "Admin" : "Member"}</span>
    </div>
    <div class="grid-2">
      <button class="card" id="profSavedBtn" type="button" style="text-align:left"><div class="h3">Saved books</div><div class="xs mut mt-1">${favorites.size + demoFavs.size} saved</div></button>
      ${user?.role === "admin" ? "" : `<button class="card" id="profOrdersBtn" type="button" style="text-align:left"><div class="h3">Orders &amp; activity</div><div class="xs mut mt-1">Buying &amp; selling</div></button>`}
    </div>
    <div class="card stack">
      <div class="row"><h3 class="h3">My listings</h3></div>
      <div class="chips">
        <button class="chip ${profileListingTab === "available" ? "on" : ""}" data-plt="available" type="button">Active</button>
        <button class="chip ${profileListingTab === "draft" ? "on" : ""}" data-plt="draft" type="button">Draft (${draftExists ? 1 : 0})</button>
        <button class="chip ${profileListingTab === "sold" ? "on" : ""}" data-plt="sold" type="button">Sold</button>
      </div>
      <div class="stack">
        ${profileListingTab === "draft"
          ? (draftExists ? `<button class="btn ghost sm-btn" id="resumeDraftBtn" type="button">Resume draft: ${esc(sellDraft.t || "Untitled")}</button>` : `<p class="xs mut">No saved draft.</p>`)
          : (mine.length ? mine.map(b => `
              <div class="row" style="background:var(--card2);padding:10px;border-radius:14px">
                <div style="flex:1;min-width:0"><div class="sm" style="font-weight:700">${esc(b.t)}</div><div class="xs mut">₹${b.p} · ${esc(b.c)}</div></div>
                ${b.status === "available" ? `<button class="btn ghost sm-btn" data-mark-sold="${b.id}" type="button">Mark sold</button>` : ""}
              </div>`).join("") : `<p class="xs mut">No listings in this tab.</p>`)}
      </div>
    </div>
    <div class="card stack">
      <div><span class="eyebrow">Shared only by you</span><h3 class="h3">Contact card</h3>
        <p class="xs mut mt-1">These details are sent to the other person only when you tap the contact button in a chat.</p>
      </div>
      <div class="field"><label for="profPhone">Phone number</label>
        <input class="input" id="profPhone" type="tel" inputmode="tel" autocomplete="tel" value="${esc(user?.phone || "")}" placeholder="e.g. 9876543210"></div>
      <div class="field"><label for="profAddress">Address / meetup spot</label>
        <input class="input" id="profAddress" enterkeyhint="done" value="${esc(user?.address || "")}" placeholder="e.g. near the main gate, Pune"></div>
      <button class="btn outline sm-btn" id="profContactSave" type="button">Save contact card</button>
    </div>
    <div class="card stack">
      <h3 class="h3">City &amp; preferences</h3>
      <div class="field"><label>City</label>
        <select class="select" id="profCity">${CITIES.map(c => `<option ${user?.city === c ? "selected" : ""}>${c}</option>`).join("")}</select>
      </div>
      <div class="row"><span class="sm">Order &amp; message alerts</span><input type="checkbox" id="profNotif" ${prefs.notifications ? "checked" : ""}></div>

      ${user?.role === "admin" ? `<button class="btn blue sm-btn" id="profAdminBtn" type="button">Open Admin Console</button>` : ""}
    </div>`;

  $("#profSavedBtn").addEventListener("click", () => go("saved"));
  $("#profOrdersBtn")?.addEventListener("click", () => go("orders"));
  $$("[data-plt]").forEach(b => b.addEventListener("click", () => { profileListingTab = b.dataset.plt; renderProfile(); }));
  $("#resumeDraftBtn")?.addEventListener("click", () => go("sell"));
  $$("[data-mark-sold]").forEach(b => b.addEventListener("click", async () => {
    if (!window.confirm("Mark as sold? The listing photos and its chat will be permanently deleted. Save any contact details first.")) return;
    try {
      await request(`/books/${b.dataset.markSold}`, { method: "PATCH", body: JSON.stringify({ status: "sold" }) });
      await refreshAll();
      if (currentChat?.listingId === b.dataset.markSold && currentView === "chat") {
        stopChatPolling();
        go("messages", false);
        toast("Listing sold — chat closed");
      } else {
        toast("Marked as sold");
      }
    } catch (err) { toast(err.message); }
  }));
  $("#profCity").addEventListener("change", async e => {
    if (!user) return;
    const res = await request("/me", { method: "PATCH", body: JSON.stringify({ city: e.target.value }) });
    user = res.user;
    await refreshAll();
    toast(`City updated to ${user.city}`);
  });
  $("#profContactSave")?.addEventListener("click", async () => {
    try {
      const res = await request("/me", {
        method: "PATCH",
        body: JSON.stringify({
          phone: $("#profPhone").value.trim(),
          address: $("#profAddress").value.trim()
        })
      });
      user = res.user;
      toast("Contact card saved");
    } catch (err) { toast(err.message); }
  });
  $("#profNotif").addEventListener("change", e => { prefs.notifications = e.target.checked; safeSet(prefsKey, JSON.stringify(prefs)); });
  $("#profAdminBtn")?.addEventListener("click", () => { go("admin"); loadAdmin(); });
}

/* ADMIN */
let adminTab = "dashboard";

function adminBars(rows, valueKey, formatValue) {
  const max = Math.max(1, ...rows.map(r => r[valueKey]));
  return rows.map(row => {
    const width = Math.round((row[valueKey] / max) * 100);
    return `<div class="chart-row mt-1">
      <span class="chart-label">${esc(row.city)}</span>
      <span class="chart-track"><span class="chart-fill" style="width:${width}%"></span></span>
      <span class="chart-value">${esc(formatValue(row[valueKey]))}</span>
    </div>`;
  }).join("");
}

async function loadAdmin() {
  const [stats, reports, usersRes, listingsRes] = await Promise.all([
    request("/admin/stats"),
    request("/admin/reports?status=all"),
    request("/admin/users"),
    request("/admin/listings")
  ]);
  const users = usersRes.users || [];
  const listings = listingsRes.listings || [];
  const groupByCity = items => items.reduce((acc, item) => {
    (acc[item.city] = acc[item.city] || []).push(item);
    return acc;
  }, {});
  const userGroups = groupByCity(users);
  const listingGroups = groupByCity(listings);
  const renderGroups = (groups, renderer) => Object.keys(groups).sort().map(city => `
    <div class="mt-2">
      <div class="mono" style="color:var(--accent)">${esc(city)} · ${groups[city].length}</div>
      <div class="stack mt-1">${groups[city].map(renderer).join("")}</div>
    </div>`).join("") || `<p class="xs mut">Nothing here yet.</p>`;

  const tabs = `
    <div class="admin-tabs mt-1">
      <button class="chip ${adminTab === "dashboard" ? "on" : ""}" data-admin-tab="dashboard" type="button">Dashboard</button>
      <button class="chip ${adminTab === "users" ? "on" : ""}" data-admin-tab="users" type="button">Users</button>
      <button class="chip ${adminTab === "listings" ? "on" : ""}" data-admin-tab="listings" type="button">Listings</button>
      <button class="chip ${adminTab === "reports" ? "on" : ""}" data-admin-tab="reports" type="button">Reports</button>
    </div>`;

  let body = "";
  if (adminTab === "dashboard") {
    body = `
      <div class="stat-grid mt-2">
        <div class="stat-box"><b>${stats.totalUsers}</b><span>Users</span></div>
        <div class="stat-box"><b>${stats.totalSold}</b><span>Books sold</span></div>
        <div class="stat-box"><b>₹${stats.totalRevenue}</b><span>Sales value</span></div>
      </div>
      <div class="card stack mt-2">
        <div><span class="eyebrow">Growth</span><h3 class="h3">Users by city</h3></div>
        ${adminBars(stats.usersByCity || [], "count", v => String(v))}
      </div>
      <div class="card stack mt-2">
        <div><span class="eyebrow">Finance</span><h3 class="h3">Books sold by city</h3></div>
        ${adminBars(stats.soldByCity || [], "count", v => String(v))}
        <hr class="rule mt-2">
        <div class="mono mut xs">Sales value by city</div>
        ${adminBars(stats.revenueByCity || [], "total", v => "₹" + v)}
      </div>`;
  } else if (adminTab === "users") {
    body = `
      <div class="card stack"><h3 class="h3">Users by city (${users.length})</h3>
        ${renderGroups(userGroups, u => `
          <div class="row" style="border-bottom:1px solid var(--line);padding:6px 0">
            <div style="flex:1;min-width:0">
              <div class="sm">${esc(u.name)} ${u.role === "admin" ? `<span class="pill-badge gold">Admin</span>` : ""}</div>
              <div class="xs mut">${esc(u.email)}</div>
            </div>
            <div class="row" style="gap:6px">
              <button class="btn outline sm-btn" data-reset-user="${esc(u.id)}">Reset</button>
              <button class="btn danger sm-btn" data-del-user="${esc(u.id)}" ${u.id === user?.id ? "disabled" : ""}>Delete</button>
            </div>
          </div>`)}
      </div>`;
  } else if (adminTab === "listings") {
    body = `
      <div class="card stack"><h3 class="h3">Listings by city (${listings.length})</h3>
        ${renderGroups(listingGroups, l => `
          <div class="row" style="border-bottom:1px solid var(--line);padding:6px 0">
            <div style="flex:1;min-width:0">
              <div class="sm">${esc(l.title)} ${l.pinned ? `<span class="pill-badge gold">Pinned</span>` : ""}</div>
              <div class="xs mut">by ${esc(l.sellerName)}</div>
            </div>
            <button class="btn outline sm-btn" data-pin="${esc(l.id)}">Pin 1h</button>
          </div>`)}
      </div>`;
  } else {
    body = `
      <div class="card stack"><h3 class="h3">Reports (${reports.reports.length})</h3>
        ${reports.reports.map(r => `<div class="sm">${esc(r.listingTitle)} — ${esc(r.reason)} (${esc(r.status)})</div>`).join("") || `<p class="xs mut">No reports.</p>`}
      </div>`;
  }

  $("#adminBody").innerHTML = tabs + body;
  $$("#adminBody [data-admin-tab]").forEach(btn => btn.addEventListener("click", () => {
    adminTab = btn.dataset.adminTab;
    loadAdmin().catch(err => toast(err.message));
  }));
  $$("#adminBody [data-reset-user]").forEach(btn => btn.addEventListener("click", async () => {
    const next = window.prompt("New temporary password (12+ characters). Send it to the user privately; their old session will be signed out.");
    if (!next) return;
    if (next.length < 12) return toast("Password must be at least 12 characters");
    try {
      await request(`/admin/users/${btn.dataset.resetUser}/password`, {
        method: "PATCH", body: JSON.stringify({ password: next })
      });
      toast("Password reset — old sessions signed out");
    } catch (err) { toast(err.message); }
  }));
  $$("#adminBody [data-del-user]").forEach(btn => btn.addEventListener("click", async () => {
    if (!window.confirm("Permanently delete this user, their listings, and their photos?")) return;
    try {
      await request(`/admin/users/${btn.dataset.delUser}`, { method: "DELETE" });
      toast("User deleted permanently");
      loadAdmin();
    } catch (err) { toast(err.message); }
  }));
  $$("#adminBody [data-pin]").forEach(btn => btn.addEventListener("click", async () => {
    try {
      await request(`/admin/books/${btn.dataset.pin}/pin`, { method: "PATCH" });
      toast("Pinned for one hour");
      loadAdmin();
    } catch (err) { toast(err.message); }
  }));
}

/* AUTH & DATA */
function openAuthSheet(register) {
  authModeRegister = register;
  $("#authSheetTitle").textContent = register ? "Create account" : "Log in";
  $("#authNameField").hidden = !register;
  $("#authCityField").hidden = !register;
  $("#authSubmitBtn").textContent = register ? "Create account" : "Log in";
  $("#authToggleBtn").textContent = register ? "Already have an account? Log in" : "New to LibroLab? Create account";
  $("#authErr").textContent = "";
  $("#authSheet").classList.add("on");
}

function signOutLocal() {
  stopLiveUpdates();
  safeRemove(userDraftKey());
  token = ""; user = null; realBooks = []; myListings = []; chats = [];
  favorites = new Set(); demoFavs = new Set(); sellDraft = emptyDraft();
  safeRemove(tokenKey);
  safeRemove(demoFavKey);
  safeRemove(demoOrdersKey);
  safeRemove(recentSearchKey);
  go("welcome", false);
}

function renderRatingStars() {
  const box = $("#ratingStars");
  if (!box) return;
  box.innerHTML = [1, 2, 3, 4, 5].map(n =>
    `<button type="button" data-star="${n}" style="font-size:32px;line-height:1;color:${n <= ratingStars ? "var(--accent)" : "var(--line-strong)"}" aria-label="${n} star${n > 1 ? "s" : ""}">★</button>`
  ).join("");
  $$("#ratingStars [data-star]").forEach(btn => btn.addEventListener("click", () => {
    ratingStars = Number(btn.dataset.star);
    renderRatingStars();
  }));
}

function showLocalNotification(title, body) {
  if (!("Notification" in window) || Notification.permission !== "granted") return;
  try { new Notification(title, { body }); } catch { /* unsupported in this WebView */ }
}

async function refreshChats() {
  if (!user) return;
  const res = await request("/chats");
  chats = (res.chats || []).map(c => ({ ...c, peer: c.peer || c.otherUser || {} }));
  const stamps = {};
  chats.forEach(chat => {
    const stamp = chat.lastMessage?.createdAt || "";
    stamps[chat.id] = stamp;
    if (chatStamps[chat.id] && stamp && stamp !== chatStamps[chat.id] &&
        (document.hidden || currentView !== "chat")) {
      showLocalNotification("LibroLab", `New message from ${chat.peer?.name || "a reader"}: ${chat.lastMessage?.body || ""}`);
    }
  });
  chatStamps = stamps;
  $("#msgBadge").hidden = chats.length === 0;
  $("#msgBadge").textContent = String(chats.length);
}

async function refreshAll() {
  if (!user) return;
  const [bRes, mRes, fRes, lRes] = await Promise.all([
    request(`/books?city=${encodeURIComponent(user.city)}`),
    request("/me/listings"),
    request("/favorites"),
    request("/me/limits")
  ]);
  realBooks = bRes.books || [];
  myListings = mRes.books || [];
  favorites = new Set((fRes.books || []).map(b => b.id));
  limits = lRes;
  await refreshChats();
  renderActiveScreen();
}

/* Near-real-time updates: refresh listings/inbox while the user is browsing. */
async function maybeLiveRefresh() {
  if (liveBusy || !token || !user || document.visibilityState !== "visible") return;
  if ($$(".sheet-backdrop.on").length) return;
  // Never rebuild the screen while the user is typing — it kills focus and input.
  const active = document.activeElement;
  if (active && ["INPUT", "TEXTAREA", "SELECT"].includes(active.tagName)) return;
  if (["sell", "detail", "chat", "checkout", "orderConfirm", "admin", "onboarding", "welcome", "profile"].includes(currentView)) return;
  liveBusy = true;
  try { await refreshAll(); } catch { /* transient network errors are ignored */ }
  finally { liveBusy = false; }
}

function startLiveUpdates() {
  stopLiveUpdates();
  if ("Notification" in window && Notification.permission === "default") {
    Notification.requestPermission().catch(() => {});
  }
  livePoll = setInterval(maybeLiveRefresh, 12000);
}

function stopLiveUpdates() {
  if (livePoll) clearInterval(livePoll);
  livePoll = null;
}

function wireStaticIconsAndEvents() {
  const navIcons = { home: "home", discover: "discover", sell: "sell", messages: "messages", profile: "profile" };
  $$("#nav .nv").forEach(btn => {
    btn.querySelector(".nv-ico").innerHTML = ico(navIcons[btn.dataset.nav]);
    btn.addEventListener("click", () => go(btn.dataset.nav));
  });
  $("#homeSearchIcon").innerHTML = ico("discover");
  $("#discoverSearchIcon").innerHTML = ico("discover");
  $("#detailBackBtn").innerHTML = ico("back");
  $("#detailShareBtn").innerHTML = ico("share");
  $("#savedBackBtn").innerHTML = ico("back");
  $("#chatBackBtn").innerHTML = ico("back");
  $("#chatReportBtn").innerHTML = ico("flag");
  $("#chatBlockBtn").innerHTML = ico("ban");
  $("#chatShareContactBtn").innerHTML = ico("id");
  $("#chatRateBtn").innerHTML = ico("star");
  $("#chatSendBtn").innerHTML = ico("send");
  $("#checkoutBackBtn").innerHTML = ico("back");
  $("#ordersBackBtn").innerHTML = ico("back");
  ["authCloseBtn", "filterCloseBtn", "apiCloseBtn", "reportCloseBtn", "ratingCloseBtn"].forEach(id => { $(`#${id}`).innerHTML = ico("close"); });

  // Sheets: backdrop click / Escape close, focus first control on open, restore on close.
  $$(".sheet-backdrop").forEach(backdrop => {
    backdrop.addEventListener("click", event => {
      if (event.target === backdrop) backdrop.classList.remove("on");
    });
  });
  document.addEventListener("keydown", event => {
    if (event.key !== "Escape") return;
    const open = $$(".sheet-backdrop.on").pop();
    if (open) { open.classList.remove("on"); event.preventDefault(); }
  });
  const sheetObserver = new MutationObserver(changes => {
    changes.forEach(change => {
      const sheet = change.target;
      if (sheet.classList.contains("on")) {
        const first = sheet.querySelector("input, select, textarea, button.btn");
        if (first) setTimeout(() => first.focus(), 0);
      }
    });
  });
  $$(".sheet-backdrop").forEach(sheet => sheetObserver.observe(sheet, { attributes: true, attributeFilter: ["class"] }));

  $("#welcomeStartBtn").addEventListener("click", () => openAuthSheet(true));
  $("#welcomeLoginBtn").addEventListener("click", () => openAuthSheet(false));

  $("#onboardGenres").innerHTML = GENRES.filter(g => g !== "All").map(g => `<button class="chip ${prefs.genres.includes(g) ? "on" : ""}" data-og="${g}" type="button">${g}</button>`).join("");
  $$("#onboardGenres [data-og]").forEach(b => b.addEventListener("click", () => {
    const g = b.dataset.og;
    prefs.genres = prefs.genres.includes(g) ? prefs.genres.filter(x => x !== g) : [...prefs.genres, g];
    b.classList.toggle("on");
  }));
  $("#onboardIntent").innerHTML = ["Buying", "Selling", "Both"].map(i => `<button class="chip ${prefs.intent === i ? "on" : ""}" data-oi="${i}" type="button">${i}</button>`).join("");
  $$("#onboardIntent [data-oi]").forEach(b => b.addEventListener("click", () => {
    prefs.intent = b.dataset.oi;
    $$("#onboardIntent [data-oi]").forEach(x => x.classList.toggle("on", x.dataset.oi === prefs.intent));
  }));
  const finishOnboard = () => { safeSet(onboardKey, "1"); safeSet(prefsKey, JSON.stringify(prefs)); go("home", false); };
  $("#onboardSkipBtn").addEventListener("click", finishOnboard);
  $("#onboardContinueBtn").addEventListener("click", finishOnboard);

  $("#authCloseBtn").addEventListener("click", () => $("#authSheet").classList.remove("on"));
  $("#authToggleBtn").addEventListener("click", () => openAuthSheet(!authModeRegister));
  $("#authAdminBtn").addEventListener("click", () => openAuthSheet(false));
  $("#authForgotBtn").addEventListener("click", () => {
    toast("Email librolab.support@gmail.com with your account email to request a password reset");
  });
  $("#authGpsBtn").addEventListener("click", () => {
    navigator.geolocation?.getCurrentPosition(pos => {
      const best = CITY_COORDS.reduce((a, b) => Math.hypot(pos.coords.latitude - b[1], pos.coords.longitude - b[2]) < Math.hypot(pos.coords.latitude - a[1], pos.coords.longitude - a[2]) ? b : a);
      $("#authCity").value = best[0];
      toast(`Nearest city: ${best[0]}`);
    }, () => toast("Location unavailable; choose city manually"));
  });
  $("#authSubmitBtn").addEventListener("click", async () => {
    try {
      const payload = { email: $("#authEmail").value.trim(), password: $("#authPass").value };
      if (authModeRegister) {
        payload.name = $("#authName").value.trim();
        payload.city = $("#authCity").value;
      }
      const res = await request(authModeRegister ? "/auth/register" : "/auth/login", { method: "POST", body: JSON.stringify(payload) });
      token = res.token; user = res.user;
      loadDraftForUser();
      if (!authModeRegister) safeSet(onboardKey, "1");
      safeSet(tokenKey, token);
      $("#authSheet").classList.remove("on");
      await refreshAll();
      if (user.role === "admin") {
        go("admin", false);
        loadAdmin().catch(err => toast(err.message));
      } else {
        go(safeGet(onboardKey) ? "home" : "onboarding", false);
        startLiveUpdates();
      }
    } catch (err) { $("#authErr").textContent = err.message; }
  });

  $("#homeAvatarBtn").addEventListener("click", () => go("profile"));
  $("#homeLocationBtn").addEventListener("click", () => go("profile"));
  $("#homeSeeDiscoverBtn").addEventListener("click", () => go("discover"));
  $("#homeSellPromptBtn").addEventListener("click", () => go("sell"));
  $("#homeSearchForm").addEventListener("submit", e => {
    e.preventDefault();
    discoverQuery = $("#homeSearchInput").value.trim();
    $("#discoverSearchInput").value = discoverQuery;
    go("discover");
  });

  $("#discoverSearchForm").addEventListener("submit", e => {
    e.preventDefault();
    discoverQuery = $("#discoverSearchInput").value.trim();
    if (discoverQuery) {
      const recent = [discoverQuery, ...readArray(recentSearchKey).filter(x => x !== discoverQuery)].slice(0, 6);
      safeSet(recentSearchKey, JSON.stringify(recent));
    }
    renderDiscover();
  });
  $("#discoverClearSearchBtn").addEventListener("click", () => { discoverQuery = ""; $("#discoverSearchInput").value = ""; renderDiscover(); });
  $("#clearRecentSearchesBtn").addEventListener("click", () => { safeRemove(recentSearchKey); renderDiscover(); });
  $("#discoverSort").addEventListener("change", e => { discoverSort = e.target.value; renderDiscover(); });
  $("#discoverResetBtn").addEventListener("click", resetFilters);

  $("#fGenre").innerHTML = `<option value="">Any genre</option>` + GENRES.filter(g => g !== "All").map(g => `<option>${g}</option>`).join("");
  $("#fCondition").innerHTML = `<option value="">Any condition</option>` + CONDITIONS.map(c => `<option>${c.name}</option>`).join("");
  $("#openFiltersBtn").addEventListener("click", () => {
    $("#fGenre").value = filters.genre; $("#fCondition").value = filters.condition;
    $("#fPrice").value = filters.price; $("#fLang").value = filters.lang;
    $("#filterSheet").classList.add("on");
  });
  $("#filterCloseBtn").addEventListener("click", () => $("#filterSheet").classList.remove("on"));
  $("#filterResetBtn").addEventListener("click", () => { resetFilters(); $("#filterSheet").classList.remove("on"); });
  $("#filterApplyBtn").addEventListener("click", () => {
    filters = { genre: $("#fGenre").value, condition: $("#fCondition").value, price: $("#fPrice").value, lang: $("#fLang").value };
    $("#filterSheet").classList.remove("on");
    renderDiscover();
  });

  $("#detailBackBtn").addEventListener("click", () => go(prevView || "home", false));
  $("#detailSaveBtn").addEventListener("click", () => currentBook && toggleSave(currentBook));
  $("#detailShareBtn").addEventListener("click", () => toast("Listing link copied (demo)"));
  $("#detailBuyBtn").addEventListener("click", () => currentBook && openChatForBook(currentBook).catch(e => toast(e.message)));

  $("#sellNextBtn").addEventListener("click", () => publishListing().catch(e => toast(e.message)));
  $("#sellSaveDraftBtn").addEventListener("click", () => { safeSet(userDraftKey(), JSON.stringify(sellDraft)); toast("Draft saved"); });

  $("#savedBackBtn").addEventListener("click", () => go("profile", false));
  $("#savedDiscoverBtn").addEventListener("click", () => go("discover"));

  $("#chatBackBtn").addEventListener("click", () => go("messages", false));
  $("#chatSendForm").addEventListener("submit", async e => {
    e.preventDefault();
    const body = $("#chatInput").value.trim();
    if (!body || !currentChat) return;
    $("#chatInput").value = "";
    await request(`/chats/${currentChat.id}/messages`, { method: "POST", body: JSON.stringify({ body }) });
    fetchMessages();
  });
  $("#chatShareContactBtn").addEventListener("click", async () => {
    if (!currentChat) return;
    await request(`/chats/${currentChat.id}/messages`, { method: "POST", body: JSON.stringify({ shareDetails: true }) });
    fetchMessages();
  });
  $("#chatRateBtn").addEventListener("click", () => {
    if (!ratingConversationId) return toast("Open a conversation to rate someone");
    ratingStars = 0;
    $("#ratingComment").value = "";
    renderRatingStars();
    $("#ratingSheet").classList.add("on");
  });
  $("#ratingCloseBtn").addEventListener("click", () => $("#ratingSheet").classList.remove("on"));
  $("#ratingSubmitBtn").addEventListener("click", async () => {
    if (!ratingStars) return toast("Choose a star rating first");
    try {
      await request("/ratings", {
        method: "POST",
        body: JSON.stringify({
          conversationId: ratingConversationId,
          stars: ratingStars,
          comment: $("#ratingComment").value.trim()
        })
      });
      $("#ratingSheet").classList.remove("on");
      toast("Thanks for rating");
      if (ratingTargetId) {
        const summary = await request(`/users/${ratingTargetId}/ratings`);
        if (summary.count) $("#chatPeerSub").textContent = `In ${user?.city || "your city"} · ★ ${summary.average}`;
      }
    } catch (err) { toast(err.message); }
  });
  $("#chatReportBtn").addEventListener("click", () => $("#reportSheet").classList.add("on"));
  $("#chatBlockBtn").addEventListener("click", async () => {
    if (!currentChat?.peer?.id) return;
    await request(`/blocks/${currentChat.peer.id}`, { method: "PUT" });
    toast("User blocked");
    await refreshAll();
    go("messages", false);
  });

  $("#reportCloseBtn").addEventListener("click", () => $("#reportSheet").classList.remove("on"));
  $("#reportSubmitBtn").addEventListener("click", async () => {
    const lid = currentChat?.book?.id || currentBook?.id;
    if (!lid || String(lid).startsWith("demo-")) return toast("Only live listings can be reported");
    await request(`/books/${lid}/report`, { method: "POST", body: JSON.stringify({ reason: $("#reportReason").value.trim() || "Inappropriate listing" }) });
    $("#reportSheet").classList.remove("on");
    toast("Report submitted");
  });

  $("#checkoutBackBtn").addEventListener("click", () => go("detail", false));
  $("#placeOrderBtn").addEventListener("click", placeDemoOrder);
  $("#viewOrdersAfterConfirmBtn").addEventListener("click", () => go("orders"));
  $("#backHomeAfterConfirmBtn").addEventListener("click", () => go("home", false));
  $("#ordersBackBtn").addEventListener("click", () => go("profile", false));
  $("#ordersBuyingTab").addEventListener("click", () => { ordersTab = "buying"; renderOrders(); });
  $("#ordersSellingTab").addEventListener("click", () => { ordersTab = "selling"; renderOrders(); });

  $("#logoutBtn").addEventListener("click", async () => {
    try { if (token) await request("/auth/logout", { method: "POST" }); } catch {}
    signOutLocal();
  });
  $("#adminRefreshBtn").addEventListener("click", loadAdmin);
  $("#adminLogoutBtn").addEventListener("click", async () => {
    try { if (token) await request("/auth/logout", { method: "POST" }); } catch { /* ignore */ }
    signOutLocal();
  });

  $("#apiCloseBtn").addEventListener("click", () => $("#apiSheet").classList.remove("on"));
  $("#apiSaveBtn").addEventListener("click", async () => {
    try {
      const next = validApiBase($("#apiInput").value);
      const res = await fetch(`${next}/health`).then(r => r.json());
      if (res.service !== "librolab-api") throw new Error("Not a LibroLab server");
      apiBase = next; safeSet(apiKey, apiBase);
      safeSet(apiKey + ":custom", "1");
      $("#apiSheet").classList.remove("on");
      toast("Connected to LibroLab");
    } catch (err) { $("#apiErr").textContent = err.message; }
  });
}

window.librolabHandleBack = function () {
  const openSheet = $$(".sheet-backdrop.on").pop();
  if (openSheet) { openSheet.classList.remove("on"); return true; }
  // Admin is the only screen for an admin session; let Android exit instead of
  // trapping the back key on a screen that has nowhere to go back to.
  if (currentView === "admin") return false;
  if (["detail", "chat", "checkout", "orderConfirm", "saved", "orders"].includes(currentView)) {
    go(prevView || "home", false);
    return true;
  }
  return false;
};

function showSplash() {
  return new Promise(resolve => {
    const el = $("#splash");
    if (!el) { resolve(); return; }
    const reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const finish = () => { if (el.parentNode) el.remove(); resolve(); };
    if (reduce) {
      setTimeout(finish, 450);
    } else {
      setTimeout(() => {
        el.classList.add("hiding");
        setTimeout(finish, 400);
      }, 1500);
    }
  });
}

async function restoreAndGo() {
  if (token) {
    try {
      const res = await request("/me");
      user = res.user;
      loadDraftForUser();
      safeSet(onboardKey, "1");
      await refreshAll();
      if (user.role === "admin") {
        go("admin", false);
        loadAdmin().catch(err => toast(err.message));
      } else {
        go("home", false);
        startLiveUpdates();
      }
      return;
    } catch (err) {
      // Only an explicit 401 should destroy a stored session.
      if (err && err.status === 401) signOutLocal();
    }
  }
  go("welcome", false);
}

async function init() {
  wireStaticIconsAndEvents();
  await Promise.all([showSplash(), restoreAndGo()]);
}

if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});
init();
