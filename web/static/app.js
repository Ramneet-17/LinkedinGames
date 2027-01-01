/* Stateless frontend for Puzzle Desk (LinkedIn Games Solvers).
 * Intentionally uses NO localStorage, NO sessionStorage, NO cookies, and NO IndexedDB.
 */

const GAME_ACCENTS = {
  queens: "#6d4aff",
  zip: "#0066ff",
  "mini-sudoku": "#0b8a5b",
  patches: "#d97706",
  wend: "#dc4a2d",
  sumbreak: "#0284c7",
  tango: "#e07a16",
  pinpoint: "#4f46e5",
  crossclimb: "#0f766e",
};

const REGION_VARS = Array.from({ length: 12 }, (_, i) => `var(--reg-${i})`);

const WEND_PATH_VARS = Array.from({ length: 7 }, (_, i) => `var(--wend-p${i})`);

const GAME_ICONS = {
  queens: `<svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor"><path d="M3 18h18v2H3v-2zm0-3L5 6l4.5 4L12 4l2.5 6L19 6l2 9H3z"/></svg>`,
  zip: `<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><circle cx="6" cy="6" r="2"/><path d="M8 6h6a2 2 0 0 1 2 2v4a2 2 0 0 0 2 2"/><circle cx="18" cy="18" r="2"/><path d="M6 8v8a2 2 0 0 0 2 2h8"/></svg>`,
  "mini-sudoku": `<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="4" width="18" height="16" rx="2"/><line x1="9" y1="4" x2="9" y2="20"/><line x1="15" y1="4" x2="15" y2="20"/><line x1="3" y1="12" x2="21" y2="12"/></svg>`,
  patches: `<svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor"><rect x="3" y="3" width="9" height="9" rx="1.5"/><rect x="14" y="3" width="7" height="5" rx="1.5" opacity=".72"/><rect x="14" y="10" width="7" height="11" rx="1.5" opacity=".9"/><rect x="3" y="14" width="9" height="7" rx="1.5" opacity=".62"/></svg>`,
  wend: `<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7l3 10 3-7 3 7 3-10 4 4"/></svg>`,
  sumbreak: `<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><rect x="3" y="3" width="8" height="8" rx="1.5"/><rect x="13" y="13" width="8" height="8" rx="1.5"/><path d="M7 5.5v3M5.5 7h3M15.5 17h3"/></svg>`,
  tango: `<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="8" cy="8" r="3.2" fill="currentColor"/><path d="M19 14.5A4.2 4.2 0 1 1 13.8 9.8a3.2 3.2 0 0 0 5.2 4.7z" fill="currentColor"/></svg>`,
  pinpoint: `<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="7"/><circle cx="12" cy="12" r="3"/><circle cx="12" cy="12" r="0.8" fill="currentColor"/></svg>`,
  crossclimb: `<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round"><path d="M6 5h12M6 10h12M6 15h12M6 20h12"/><path d="M8 5v15M16 5v15" opacity="0.55"/></svg>`,
};

const TANGO_SUN_SVG = `<svg class="tango-icon tango-sun" viewBox="0 0 24 24" fill="currentColor" aria-label="Sun"><circle cx="12" cy="12" r="5.2"/><g stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 2.2v2.4M12 19.4v2.4M2.2 12h2.4M19.4 12h2.4M5.1 5.1l1.7 1.7M17.2 17.2l1.7 1.7M18.9 5.1l-1.7 1.7M6.8 17.2l-1.7 1.7"/></g></svg>`;
const TANGO_MOON_SVG = `<svg class="tango-icon tango-moon" viewBox="0 0 24 24" fill="currentColor" aria-label="Moon"><path d="M20.2 14.7A8.4 8.4 0 0 1 9.3 3.8a8.5 8.5 0 1 0 10.9 10.9z"/></svg>`;

const CROWN_SVG = `<svg class="queen-svg" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M3.5 18.5h17v2h-17v-2zm-.7-9.6l4.6 3.7L12 5.4l4.6 7.2 4.6-3.7-1.9 8.1H4.7L2.8 8.9z"/><circle cx="12" cy="4.2" r="1.4"/><circle cx="2.7" cy="7.7" r="1.3"/><circle cx="21.3" cy="7.7" r="1.3"/></svg>`;

const PATCH_SHAPE_SVGS = {
  square: `<svg viewBox="0 0 12 12" width="11" height="11" aria-hidden="true"><rect x="1.5" y="1.5" width="9" height="9" rx="1.5" fill="none" stroke="currentColor" stroke-width="1.6"/></svg>`,
  wide: `<svg viewBox="0 0 16 10" width="14" height="9" aria-hidden="true"><rect x="1" y="1.5" width="14" height="7" rx="1.5" fill="none" stroke="currentColor" stroke-width="1.6"/></svg>`,
  tall: `<svg viewBox="0 0 10 16" width="9" height="14" aria-hidden="true"><rect x="1.5" y="1" width="7" height="14" rx="1.5" fill="none" stroke="currentColor" stroke-width="1.6"/></svg>`,
  any: `<svg viewBox="0 0 12 12" width="11" height="11" aria-hidden="true"><rect x="1.5" y="1.5" width="9" height="9" rx="2" fill="none" stroke="currentColor" stroke-width="1.4" stroke-dasharray="2.2 1.8"/></svg>`,
};

const SUN_SVG = `<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>`;
const MOON_SVG = `<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>`;

const state = {
  games: [],
  activeGameId: null,
  cardStatus: {},
  solutions: {}, // Tab RAM only — cleared on reload or close.
  sbTimer: null,
  sbKeyHandler: null,
  inspectorOpen: false,
  theme: "light",
};

function el(tag, attrs = {}, children = []) {
  const node = document.createElement(tag);
  for (const [key, val] of Object.entries(attrs)) {
    if (key === "className") {
      node.className = val;
    } else if (key === "text") {
      node.textContent = val;
    } else if (key === "html") {
      node.innerHTML = val;
    } else if (key.startsWith("on") && typeof val === "function") {
      node.addEventListener(key.slice(2).toLowerCase(), val);
    } else if (typeof val === "boolean") {
      if (val) node.setAttribute(key, "");
    } else {
      node.setAttribute(key, String(val));
    }
  }
  for (const child of children) {
    if (child != null) node.appendChild(child);
  }
  return node;
}

function stopSumbreakTimer() {
  if (state.sbTimer !== null) {
    clearInterval(state.sbTimer);
    state.sbTimer = null;
  }
}

function clearBoardKeyHandler() {
  if (state.sbKeyHandler) {
    document.removeEventListener("keydown", state.sbKeyHandler);
    state.sbKeyHandler = null;
  }
}

function applyTheme(theme) {
  state.theme = theme;
  if (theme === "dark") {
    document.documentElement.setAttribute("data-theme", "dark");
    document.getElementById("theme-icon").innerHTML = SUN_SVG;
  } else {
    document.documentElement.removeAttribute("data-theme");
    document.getElementById("theme-icon").innerHTML = MOON_SVG;
  }
}

function setInspectorOpen(open) {
  state.inspectorOpen = open;
  const body = document.getElementById("stage-body");
  const aside = document.getElementById("inspector");
  const btn = document.getElementById("ws-toggle-input-btn");
  if (open) {
    body.classList.remove("inspector-collapsed");
    aside.classList.remove("hidden");
    btn.setAttribute("aria-expanded", "true");
    btn.textContent = "Hide input";
  } else {
    body.classList.add("inspector-collapsed");
    aside.classList.add("hidden");
    btn.setAttribute("aria-expanded", "false");
    btn.textContent = "Input & OCR";
  }
}

async function apiJson(url, options = {}) {
  const res = await fetch(url, {
    cache: "no-store",
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const data = await res.json();
  return { status: res.status, data };
}

function getGame(gameId) {
  return state.games.find((g) => g.id === gameId);
}

function accentFor(gameId) {
  return GAME_ACCENTS[gameId] || "#101828";
}

function formatBytes(bytes) {
  const n = Number(bytes) || 0;
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / (1024 * 1024)).toFixed(2)} MB`;
}

function updateRamUsage(bytes) {
  const label = document.getElementById("ram-usage-label");
  if (!label) return;
  if (typeof bytes === "number" && Number.isFinite(bytes)) {
    label.textContent = `RAM only (${formatBytes(bytes)})`;
  }
}

function playableGames() {
  return state.games.filter((g) => !g.coming_soon);
}

function updateProgress() {
  const playable = playableGames();
  const total = playable.length || 7;
  const solvedCount = playable.filter((g) => Boolean(state.solutions[g.id])).length;
  document.getElementById("progress-label").textContent = `${solvedCount} of ${total} solved`;
  document.getElementById("progress-fill").style.width = `${Math.round(
    (solvedCount / total) * 100
  )}%`;
}

function setCardStatus(gameId, kind, text, loading = false) {
  state.cardStatus[gameId] = { kind, text, loading };
  updateProgress();
  renderGamesGrid();
  renderStageTabs();
}

function renderStageTabs() {
  const tabs = document.getElementById("stage-tabs");
  if (!tabs) return;
  tabs.innerHTML = "";
  for (const game of playableGames()) {
    const active = state.activeGameId === game.id;
    const solved = Boolean(state.solutions[game.id]);
    tabs.appendChild(
      el(
        "button",
        {
          className: `stage-tab${active ? " active" : ""}`,
          type: "button",
          role: "tab",
          "aria-selected": active ? "true" : "false",
          onClick: () => openStage(game.id, { showCached: true }),
        },
        [
          el("span", { className: `tab-dot${solved ? " solved" : ""}`, "aria-hidden": "true" }),
          el("span", { text: game.name }),
        ]
      )
    );
  }
}

function renderGamesGrid() {
  const grid = document.getElementById("games-grid");
  grid.innerHTML = "";
  for (const game of state.games) {
    const accent = accentFor(game.id);
    if (game.coming_soon) {
      const soonCard = el(
        "article",
        {
          className: "game-card coming-soon",
          style: `--card-accent:${accent}`,
        },
        [
          el("div", { className: "card-top" }, [
            el("div", {
              className: "game-icon",
              style: `background:${accent};opacity:0.7`,
              html: GAME_ICONS[game.id] || "",
            }),
            el("div", { className: "card-meta" }, [
              el("h3", { text: game.name }),
              el("p", { text: game.tagline }),
            ]),
          ]),
          el("div", { className: "card-foot" }, [
            el("span", { className: "coming-soon-pill", text: "Coming soon" }),
            el("a", {
              className: "link-btn",
              href: game.url,
              target: "_blank",
              rel: "noopener noreferrer",
              text: "Play on LinkedIn",
            }),
          ]),
        ]
      );
      grid.appendChild(soonCard);
      continue;
    }

    const isActive = state.activeGameId === game.id;
    const cached = state.solutions[game.id];
    const status = state.cardStatus[game.id];

    const statusKind = status ? status.kind : cached ? "ok" : "";
    const statusText = status
      ? status.text
      : cached
      ? `Solved in ${cached.result.elapsed_ms} ms`
      : "Ready to fetch";
    const isLoading = Boolean(status && status.loading);

    const statusIndicator = isLoading
      ? el("span", { className: "spinner", "aria-hidden": "true" })
      : el("span", { className: "status-dot", "aria-hidden": "true" });

    const card = el(
      "article",
      {
        className: `game-card${isActive ? " active" : ""}${cached ? " solved" : ""}`,
        style: `--card-accent:${accent}`,
        role: "button",
        tabindex: "0",
        "aria-label": cached ? `Open solution for ${game.name}` : `Open ${game.name}`,
        onClick: () => openStage(game.id, { showCached: true }),
        onKeydown: (e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            openStage(game.id, { showCached: true });
          }
        },
      },
      [
        el("div", { className: "card-top" }, [
          el("div", {
            className: "game-icon",
            style: `background:${accent}`,
            html: GAME_ICONS[game.id] || "",
          }),
          el("div", { className: "card-meta" }, [
            el("h3", { text: game.name }),
            el("p", { text: game.tagline }),
          ]),
        ]),
        el("div", { className: `card-status ${statusKind}` }, [
          statusIndicator,
          el("span", { text: statusText }),
        ]),
        el("div", { className: "card-foot" }, [
          el("button", {
            className: `btn btn-sm ${cached ? "btn-quiet" : "btn-primary"}`,
            type: "button",
            disabled: isLoading,
            text: isLoading ? "Fetching..." : cached ? "View solution" : "Fetch live",
            onClick: (e) => {
              e.stopPropagation();
              if (cached) {
                openStage(game.id, { showCached: true });
              } else {
                openAndFetch(game.id);
              }
            },
          }),
          el("div", { className: "card-quiet-links" }, [
            el("button", {
              className: "link-btn",
              type: "button",
              text: "Sample",
              onClick: (e) => {
                e.stopPropagation();
                openAndSolveSample(game.id);
              },
            }),
            el("button", {
              className: "link-btn",
              type: "button",
              text: "Edit",
              onClick: (e) => {
                e.stopPropagation();
                openStage(game.id, { focusInput: true, showCached: true });
              },
            }),
          ]),
        ]),
      ]
    );
    grid.appendChild(card);
  }
}

function showNotice(kind, message) {
  const node = document.getElementById("ws-notice");
  if (!message) {
    node.className = "notice hidden";
    node.textContent = "";
    return;
  }
  node.className = `notice ${kind}`;
  node.textContent = message;
}

function setBadges({ source, verified, unique } = {}) {
  const srcEl = document.getElementById("ws-source-badge");
  const verEl = document.getElementById("ws-verified-badge");
  const uniqEl = document.getElementById("ws-unique-badge");

  if (source) {
    const labelMap = {
      sample: "Sample",
      custom: "Custom input",
      screenshot: "Screenshot OCR",
      linkedin_live: "Live fetch",
    };
    srcEl.textContent = labelMap[source] || source;
    srcEl.className = "badge";
  } else {
    srcEl.className = "badge hidden";
  }

  if (verified === true) {
    verEl.textContent = "Verified";
    verEl.className = "badge badge-ok";
  } else if (verified === false) {
    verEl.textContent = "Unverified";
    verEl.className = "badge badge-warn";
  } else {
    verEl.className = "badge hidden";
  }

  if (unique === true) {
    uniqEl.textContent = "Unique";
    uniqEl.className = "badge badge-ok";
  } else if (unique === false) {
    uniqEl.textContent = "Multiple solutions";
    uniqEl.className = "badge badge-warn";
  } else {
    uniqEl.className = "badge hidden";
  }
}

function formatAnswerForCopy(result) {
  if (!result) return "";
  if (result.game === "queens") {
    return result.queens.map(([r, c]) => `(${r + 1}, ${c + 1})`).join(", ");
  }
  if (result.game === "zip") {
    return result.path.map(([r, c]) => `(${r + 1},${c + 1})`).join(" -> ");
  }
  if (result.game === "mini-sudoku") {
    return result.solution.map((row) => row.join(" ")).join("\n");
  }
  if (result.game === "patches") {
    const code = { square: "S", wide: "W", tall: "T", any: "A" };
    return result.rects
      .map(
        (r) =>
          `${r.area == null ? "?" : r.area}${code[r.shape] || ""}: r${r.r0 + 1}..${r.r1 + 1}, c${
            r.c0 + 1
          }..${r.c1 + 1}`
      )
      .join("\n");
  }
  if (result.game === "wend") {
    return result.words
      .map((w) => `${w.word}: ${w.path.map(([r, c]) => `(${r + 1},${c + 1})`).join(" -> ")}`)
      .join("\n");
  }
  if (result.game === "sumbreak") {
    return result.steps
      .filter((s) => s.move)
      .map(
        (s) =>
          `${s.step}. ${s.move.src_label} (${s.move.from[0] + 1},${s.move.from[1] + 1}) -> ${
            s.move.tgt_label
          } (${s.move.to[0] + 1},${s.move.to[1] + 1}) = ${s.move.result}`
      )
      .join("\n");
  }
  if (result.game === "tango") {
    return result.solution
      .map((row) => row.map((ch) => (ch === "S" ? "☀" : "☾")).join(" "))
      .join("\n");
  }
  return result.summary || "";
}

function openStage(gameId, { focusInput = false, showCached = true } = {}) {
  stopSumbreakTimer();
  clearBoardKeyHandler();
  const game = getGame(gameId);
  if (!game) return;
  const changed = state.activeGameId !== gameId;
  state.activeGameId = gameId;

  document.getElementById("stage-welcome").classList.add("hidden");
  document.getElementById("stage-content").classList.remove("hidden");
  document.getElementById("stage-dot").style.background = accentFor(gameId);
  document.getElementById("ws-title").textContent = game.name;
  document.getElementById("ws-hint").textContent = game.input_hint;
  document.getElementById("ws-linkedin-link").href = game.url;

  const cached = state.solutions[gameId];
  if (showCached && cached) {
    document.getElementById("ws-input").value = cached.inputText || "";
    showNotice(null, "");
    renderSolution(cached.source, cached.result);
    if (!focusInput) setInspectorOpen(false);
  } else {
    document.getElementById("ws-copy-btn").classList.add("hidden");
    if (changed) {
      document.getElementById("ws-input").value = "";
      document.getElementById("ws-summary").textContent = "";
      document.getElementById("ws-timing").textContent = "";
      showNotice(null, "");
      setBadges({});
      document.getElementById("solution-visual").innerHTML =
        '<p class="empty-state">Choose Fetch live, try a sample board, or open Input & OCR to view a solution.</p>';
    }
  }

  if (focusInput) {
    setInspectorOpen(true);
  }

  renderGamesGrid();
  renderStageTabs();
  if (window.innerWidth <= 960) {
    document.getElementById("stage").scrollIntoView({ behavior: "smooth", block: "nearest" });
  }
  if (focusInput) {
    document.getElementById("ws-input").focus();
  }
}

function stepStageGame(delta) {
  const list = playableGames();
  if (!list.length) return;
  const idx = list.findIndex((g) => g.id === state.activeGameId);
  const nextIdx = idx === -1 ? 0 : (idx + delta + list.length) % list.length;
  openStage(list[nextIdx].id, { showCached: true });
}

async function openAndFetch(gameId, { force = false } = {}) {
  const cached = state.solutions[gameId];
  if (!force && cached && cached.source === "linkedin_live") {
    openStage(gameId, { showCached: true });
    return;
  }

  openStage(gameId, { showCached: false });
  setInspectorOpen(false);
  setCardStatus(gameId, "", "Fetching from LinkedIn", true);
  showNotice("ok", "Opening anonymous incognito session to read the public puzzle board.");

  const endpoint = force
    ? `/api/fetch-and-solve/${gameId}?force=true`
    : `/api/fetch-and-solve/${gameId}`;
  const { data } = await apiJson(endpoint, {
    method: "POST",
    body: JSON.stringify({}),
  });

  if (data.ok && data.result) {
    const source = data.source || "linkedin_live";
    const puzzleText = data.puzzle_text || "";
    state.solutions[gameId] = { source, result: data.result, inputText: puzzleText };
    if (puzzleText && state.activeGameId === gameId) {
      document.getElementById("ws-input").value = puzzleText;
    }
    if (typeof data.cache_bytes === "number") updateRamUsage(data.cache_bytes);
    setCardStatus(gameId, "ok", `Solved live in ${data.result.elapsed_ms} ms`);
    showNotice(null, "");
    if (state.activeGameId === gameId) {
      renderSolution(source, data.result);
    }
    return;
  }

  const msg = data.message || "Could not read a puzzle board from LinkedIn.";
  setCardStatus(gameId, "warn", "Needs screenshot or paste");
  showNotice("warn", msg);
  setBadges({});
  setInspectorOpen(true);
}

async function openAndSolveSample(gameId) {
  openStage(gameId, { showCached: false });
  const sampleRes = await apiJson(`/api/sample/${gameId}`);
  const sampleText = sampleRes.data.ok ? sampleRes.data.input : "";
  if (sampleText) {
    document.getElementById("ws-input").value = sampleText;
  }
  const { status, data } = await apiJson(`/api/solve/${gameId}`, {
    method: "POST",
    body: JSON.stringify({ sample: true }),
  });
  if (status >= 400 || !data.ok) {
    showNotice("error", data.error || "Could not solve the sample puzzle.");
    return;
  }
  state.solutions[gameId] = {
    source: data.source,
    result: data.result,
    inputText: sampleText,
  };
  if (typeof data.cache_bytes === "number") updateRamUsage(data.cache_bytes);
  showNotice(null, "");
  setInspectorOpen(false);
  setCardStatus(gameId, "ok", `Sample solved in ${data.result.elapsed_ms} ms`);
  renderSolution(data.source, data.result);
}

async function solveCurrentInput() {
  const gameId = state.activeGameId;
  if (!gameId) return;
  const text = document.getElementById("ws-input").value;
  const btn = document.getElementById("ws-solve-btn");
  btn.disabled = true;
  try {
    const { status, data } = await apiJson(`/api/solve/${gameId}`, {
      method: "POST",
      body: JSON.stringify({ input: text }),
    });
    if (status >= 400 || !data.ok) {
      showNotice("error", data.error || "Invalid puzzle input.");
      return;
    }
    state.solutions[gameId] = {
      source: data.source,
      result: data.result,
      inputText: text,
    };
    if (typeof data.cache_bytes === "number") updateRamUsage(data.cache_bytes);
    showNotice(null, "");
    setCardStatus(gameId, "ok", `Solved in ${data.result.elapsed_ms} ms`);
    renderSolution(data.source, data.result);
  } finally {
    btn.disabled = false;
  }
}

function readFileAsDataUrl(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result || ""));
    reader.onerror = () => reject(new Error("Could not read image file."));
    reader.readAsDataURL(file);
  });
}

async function handleScreenshotFile(file) {
  const gameId = state.activeGameId;
  if (!gameId || !file) return;
  if (!file.type || !file.type.startsWith("image/")) {
    showNotice("error", "Choose a PNG, JPG, or WEBP screenshot.");
    return;
  }

  const dropzone = document.getElementById("shot-dropzone");
  dropzone.classList.add("busy");
  showNotice("ok", "Reading screenshot locally with macOS Vision OCR.");
  try {
    const dataUrl = await readFileAsDataUrl(file);
    const { status, data } = await apiJson(`/api/ocr/${gameId}`, {
      method: "POST",
      body: JSON.stringify({ image: dataUrl }),
    });
    if (status >= 400 || !data.ok) {
      showNotice("error", data.error || "Could not read text from that screenshot.");
      return;
    }
    document.getElementById("ws-input").value = data.extracted_text || "";
    if (data.auto_solved && data.result) {
      state.solutions[gameId] = {
        source: "screenshot",
        result: data.result,
        inputText: data.extracted_text || "",
      };
      if (typeof data.cache_bytes === "number") updateRamUsage(data.cache_bytes);
      setCardStatus(gameId, "ok", `Screenshot solved in ${data.result.elapsed_ms} ms`);
      showNotice("ok", data.hint || "Screenshot read and solved in memory.");
      renderSolution("screenshot", data.result);
    } else {
      const detail = data.solve_error ? ` (${data.solve_error})` : "";
      showNotice(
        "warn",
        `${data.hint || "Check the extracted grid, then click Solve input."}${detail}`
      );
      setCardStatus(gameId, "", "Review extracted text");
      setInspectorOpen(true);
    }
  } catch (err) {
    showNotice("error", err.message || "Could not process screenshot.");
  } finally {
    dropzone.classList.remove("busy");
  }
}

function renderSolution(source, result) {
  stopSumbreakTimer();
  clearBoardKeyHandler();
  document.getElementById("ws-summary").textContent = result.summary || "";
  document.getElementById("ws-timing").textContent = `${result.elapsed_ms} ms`;
  document.getElementById("ws-copy-btn").classList.remove("hidden");
  setBadges({ source, verified: result.verified, unique: result.unique });

  const container = document.getElementById("solution-visual");
  container.innerHTML = "";

  if (result.game === "queens") renderQueens(container, result);
  else if (result.game === "zip") renderZip(container, result);
  else if (result.game === "mini-sudoku") renderMiniSudoku(container, result);
  else if (result.game === "patches") renderPatches(container, result);
  else if (result.game === "wend") renderWend(container, result);
  else if (result.game === "sumbreak") renderSumbreak(container, result);
  else if (result.game === "tango") renderTango(container, result);
}

/* --- Tango (Sun & Moon + = / × edges + logical hint flow) --- */

function renderTango(container, data) {
  const n = data.size;
  const cellSize = window.innerWidth <= 600 ? 44 : Math.min(62, Math.floor(460 / n));
  const steps = Array.isArray(data.steps) ? data.steps : [];
  const maxStep = steps.length;
  let currentStep = maxStep;

  const frame = el("div", { className: "board-frame" });
  const wrap = el("div", { className: "svg-board-wrap" });
  const board = el("div", {
    className: "board-grid",
    style: `grid-template-columns: repeat(${n}, ${cellSize}px);`,
  });
  const cells = [];

  for (let r = 0; r < n; r++) {
    for (let c = 0; c < n; c++) {
      const isClue = data.puzzle[r][c] !== ".";
      const node = el("div", {
        className: `board-cell tango-cell${isClue ? " clue" : ""}`,
        style: `width:${cellSize}px;height:${cellSize}px;`,
      });
      cells.push({ r, c, node });
      board.appendChild(node);
    }
  }

  // Render '=' and '×' edge constraint badges cleanly on cell boundaries
  const svgNS = "http://www.w3.org/2000/svg";
  const wPx = n * cellSize;
  const hPx = n * cellSize;
  const svg = document.createElementNS(svgNS, "svg");
  svg.setAttribute("class", "svg-overlay");
  svg.style.zIndex = "5";
  svg.setAttribute("width", String(wPx));
  svg.setAttribute("height", String(hPx));
  svg.setAttribute("viewBox", `0 0 ${wPx} ${hPx}`);

  for (const edge of data.edges || []) {
    const [r1, c1] = edge.a;
    const [r2, c2] = edge.b;
    const mx = ((c1 + c2 + 1) * cellSize) / 2;
    const my = ((r1 + r2 + 1) * cellSize) / 2;
    const rect = document.createElementNS(svgNS, "rect");
    rect.setAttribute("x", String(mx - 10));
    rect.setAttribute("y", String(my - 10));
    rect.setAttribute("width", "20");
    rect.setAttribute("height", "20");
    rect.setAttribute("rx", "5");
    rect.setAttribute("class", "tango-edge-badge");
    svg.appendChild(rect);

    const txt = document.createElementNS(svgNS, "text");
    txt.setAttribute("x", String(mx));
    txt.setAttribute("y", String(my + 0.5));
    txt.setAttribute("class", "tango-edge-text");
    txt.textContent = edge.kind === "=" ? "=" : "×";
    svg.appendChild(txt);
  }

  const hintCard = el("div", { className: "sudoku-hint-card" });
  const scrubber = el("input", {
    className: "sb-scrubber",
    type: "range",
    min: "0",
    max: String(maxStep),
    value: String(currentStep),
    "aria-label": "Tango hint step scrubber",
  });
  const prevBtn = el("button", { className: "btn btn-sm btn-quiet", type: "button", text: "Prev" });
  const playBtn = el("button", { className: "btn btn-sm btn-primary", type: "button", text: "Play steps" });
  const nextBtn = el("button", { className: "btn btn-sm btn-quiet", type: "button", text: "Next hint" });
  const allBtn = el("button", { className: "btn btn-sm btn-quiet", type: "button", text: "Full grid" });
  const counter = el("span", { className: "timing" });

  function syncView() {
    const boardState = data.puzzle.map((row) => row.slice());
    for (let i = 0; i < currentStep && i < steps.length; i++) {
      const s = steps[i];
      boardState[s.row][s.col] = s.value;
    }
    const lastStep = currentStep > 0 && currentStep <= steps.length ? steps[currentStep - 1] : null;
    const isStepping = currentStep < maxStep;

    for (const item of cells) {
      const val = boardState[item.r][item.c];
      item.node.innerHTML =
        val === "S" ? TANGO_SUN_SVG : val === "M" ? TANGO_MOON_SVG : "";
      item.node.classList.remove("hint-target", "hint-unit");
      if (lastStep && isStepping) {
        if (lastStep.row === item.r && lastStep.col === item.c) {
          item.node.classList.add("hint-target");
        } else if (lastStep.scope === "row" && lastStep.scope_index === item.r) {
          item.node.classList.add("hint-unit");
        } else if (lastStep.scope === "col" && lastStep.scope_index === item.c) {
          item.node.classList.add("hint-unit");
        }
      }
    }

    scrubber.value = String(currentStep);
    counter.textContent = `${currentStep} / ${maxStep}`;
    prevBtn.disabled = currentStep === 0;
    nextBtn.disabled = currentStep === maxStep;

    if (currentStep === 0) {
      hintCard.textContent = "Starting clues. Click Next hint or Play steps to follow the logical order.";
    } else if (lastStep) {
      const kindMap = {
        edge: "Edge rule",
        no_three: "No 3 in a row",
        quota: "Row / Col balance",
        deduction: "Deduction",
      };
      hintCard.innerHTML = "";
      hintCard.appendChild(
        el("span", { className: "sudoku-hint-tag", text: kindMap[lastStep.kind] || "Step" })
      );
      hintCard.appendChild(document.createTextNode(lastStep.reason));
    }
  }

  function stopPlay() {
    stopSumbreakTimer();
    playBtn.textContent = currentStep >= maxStep ? "Replay steps" : "Play steps";
  }

  scrubber.addEventListener("input", () => {
    stopPlay();
    currentStep = Number(scrubber.value);
    syncView();
  });
  prevBtn.addEventListener("click", () => {
    stopPlay();
    if (currentStep > 0) currentStep--;
    syncView();
  });
  nextBtn.addEventListener("click", () => {
    stopPlay();
    if (currentStep < maxStep) currentStep++;
    syncView();
  });
  allBtn.addEventListener("click", () => {
    stopPlay();
    currentStep = maxStep;
    syncView();
  });
  playBtn.addEventListener("click", () => {
    if (state.sbTimer !== null) {
      stopPlay();
      return;
    }
    if (currentStep >= maxStep) currentStep = 0;
    playBtn.textContent = "Pause";
    syncView();
    state.sbTimer = setInterval(() => {
      if (currentStep < maxStep) {
        currentStep++;
        syncView();
      } else {
        stopPlay();
      }
    }, 820);
  });

  wrap.appendChild(board);
  wrap.appendChild(svg);
  frame.appendChild(wrap);
  container.appendChild(frame);
  if (maxStep > 0) {
    container.appendChild(hintCard);
    container.appendChild(scrubber);
    container.appendChild(
      el("div", { className: "board-toolbar" }, [prevBtn, playBtn, nextBtn, allBtn, counter])
    );
  }
  syncView();
}

/* --- Queens (with logical placement order flow) --- */

function renderQueens(container, data) {
  const n = data.size;
  const steps = Array.isArray(data.steps) && data.steps.length
    ? data.steps
    : data.queens.map(([r, c], i) => ({
        step: i + 1,
        row: r,
        col: c,
        region: data.grid[r][c],
        kind: "deduction",
        scope: "region",
        scope_label: data.grid[r][c],
        reason: `Place queen at Row ${r + 1}, Col ${c + 1}.`,
        eliminated: [],
      }));
  const maxStep = steps.length;
  let currentStep = maxStep;

  const regionColors = {};
  let idx = 0;
  for (const row of data.grid) {
    for (const label of row) {
      if (!(label in regionColors)) {
        regionColors[label] = REGION_VARS[idx % REGION_VARS.length];
        idx++;
      }
    }
  }
  let selectedQueen = null;
  let showX = false;

  const frame = el("div", { className: "board-frame" });
  const board = el("div", {
    className: "board-grid",
    style: `grid-template-columns: repeat(${n}, auto);`,
  });
  const cells = [];

  for (let r = 0; r < n; r++) {
    for (let c = 0; c < n; c++) {
      const label = data.grid[r][c];
      const borders = [];
      if (r > 0 && data.grid[r - 1][c] !== label)
        borders.push("border-top:2.5px solid var(--board-region-line)");
      if (c > 0 && data.grid[r][c - 1] !== label)
        borders.push("border-left:2.5px solid var(--board-region-line)");
      const cell = el("div", {
        className: "board-cell queen-cell",
        style: `background:${regionColors[label]};${borders.join(";")}`,
        title: `Row ${r + 1}, Column ${c + 1}`,
      });
      cell.addEventListener("mouseenter", () => {
        if (cell.classList.contains("is-queen")) {
          selectedQueen = [r, c];
          syncView();
        }
      });
      cell.addEventListener("mouseleave", () => {
        if (selectedQueen && selectedQueen[0] === r && selectedQueen[1] === c) {
          selectedQueen = null;
          syncView();
        }
      });
      cells.push({ r, c, label, node: cell });
      board.appendChild(cell);
    }
  }

  const hintCard = el("div", { className: "sudoku-hint-card" });
  const scrubber = el("input", {
    className: "sb-scrubber",
    type: "range",
    min: "0",
    max: String(maxStep),
    value: String(currentStep),
    "aria-label": "Queens placement step scrubber",
  });
  const prevBtn = el("button", { className: "btn btn-sm btn-quiet", type: "button", text: "Prev" });
  const playBtn = el("button", { className: "btn btn-sm btn-primary", type: "button", text: "Play steps" });
  const nextBtn = el("button", { className: "btn btn-sm btn-quiet", type: "button", text: "Next queen" });
  const allBtn = el("button", { className: "btn btn-sm btn-quiet", type: "button", text: "Full board" });
  const counter = el("span", { className: "timing" });
  const toggleBtn = el("button", {
    className: "btn btn-sm btn-quiet",
    type: "button",
    text: "Show × marks",
    onClick: () => {
      showX = !showX;
      toggleBtn.textContent = showX ? "Hide × marks" : "Show × marks";
      syncView();
    },
  });

  const coordChips = steps.map((s, i) => {
    const chip = el("button", {
      className: "chip interactive",
      type: "button",
      text: `${i + 1}. R${s.row + 1} C${s.col + 1}`,
      onClick: () => {
        stopPlay();
        currentStep = i + 1;
        syncView();
      },
      onMouseenter: () => {
        if (i < currentStep) {
          selectedQueen = [s.row, s.col];
          syncView();
        }
      },
      onMouseleave: () => {
        selectedQueen = null;
        syncView();
      },
    });
    return chip;
  });

  function syncView() {
    const placed = new Set();
    const elimSet = new Set();
    for (let i = 0; i < currentStep; i++) {
      const s = steps[i];
      placed.add(`${s.row},${s.col}`);
      for (const [er, ec] of s.eliminated || []) elimSet.add(`${er},${ec}`);
    }
    const lastStep = currentStep > 0 ? steps[currentStep - 1] : null;
    const isStepping = currentStep < maxStep;

    for (const item of cells) {
      const key = `${item.r},${item.c}`;
      const isQueen = placed.has(key);
      const isLast = lastStep && lastStep.row === item.r && lastStep.col === item.c;
      item.node.innerHTML = "";
      item.node.classList.remove("is-queen", "attacked", "selected", "hint-target");

      if (isQueen) {
        item.node.classList.add("is-queen");
        if (isLast && isStepping) item.node.classList.add("hint-target");
        item.node.appendChild(el("span", { className: "queen-halo", "aria-hidden": "true" }));
        item.node.insertAdjacentHTML("beforeend", CROWN_SVG);
      } else if (showX || (isStepping && elimSet.has(key))) {
        item.node.appendChild(el("span", { className: "queen-x", text: "×" }));
      }

      if (selectedQueen) {
        const [qr, qc] = selectedQueen;
        if (item.r === qr && item.c === qc) {
          item.node.classList.add("selected");
        } else if (
          item.r === qr ||
          item.c === qc ||
          item.label === data.grid[qr][qc] ||
          (Math.abs(item.r - qr) <= 1 && Math.abs(item.c - qc) <= 1)
        ) {
          item.node.classList.add("attacked");
        }
      }
    }

    coordChips.forEach((chip, i) => {
      chip.classList.toggle("active", i + 1 === currentStep);
      chip.style.opacity = i + 1 <= currentStep ? "1" : "0.45";
    });

    scrubber.value = String(currentStep);
    counter.textContent = `${currentStep} / ${maxStep}`;
    prevBtn.disabled = currentStep === 0;
    nextBtn.disabled = currentStep === maxStep;

    if (currentStep === 0) {
      hintCard.textContent = "Empty board. Click Next queen or Play steps to follow the logical placement order.";
    } else if (lastStep) {
      const kindMap = {
        region_single: "Region single",
        row_single: "Row single",
        col_single: "Column single",
        deduction: "Deduction",
      };
      hintCard.innerHTML = "";
      hintCard.appendChild(
        el("span", { className: "sudoku-hint-tag", text: kindMap[lastStep.kind] || "Step" })
      );
      hintCard.appendChild(document.createTextNode(lastStep.reason));
    }
  }

  function stopPlay() {
    stopSumbreakTimer();
    playBtn.textContent = currentStep >= maxStep ? "Replay steps" : "Play steps";
  }

  scrubber.addEventListener("input", () => {
    stopPlay();
    selectedQueen = null;
    currentStep = Number(scrubber.value);
    syncView();
  });
  prevBtn.addEventListener("click", () => {
    stopPlay();
    selectedQueen = null;
    if (currentStep > 0) currentStep--;
    syncView();
  });
  nextBtn.addEventListener("click", () => {
    stopPlay();
    selectedQueen = null;
    if (currentStep < maxStep) currentStep++;
    syncView();
  });
  allBtn.addEventListener("click", () => {
    stopPlay();
    selectedQueen = null;
    currentStep = maxStep;
    syncView();
  });
  playBtn.addEventListener("click", () => {
    if (state.sbTimer !== null) {
      stopPlay();
      return;
    }
    selectedQueen = null;
    if (currentStep >= maxStep) currentStep = 0;
    playBtn.textContent = "Pause";
    syncView();
    state.sbTimer = setInterval(() => {
      if (currentStep < maxStep) {
        currentStep++;
        syncView();
      } else {
        stopPlay();
      }
    }, 950);
  });

  frame.appendChild(board);
  container.appendChild(frame);
  container.appendChild(hintCard);
  container.appendChild(scrubber);
  container.appendChild(
    el("div", { className: "board-toolbar" }, [prevBtn, playBtn, nextBtn, allBtn, toggleBtn, counter])
  );
  container.appendChild(el("div", { className: "chip-list" }, coordChips));
  syncView();
}

/* --- Zip --- */

function renderZip(container, data) {
  const { rows, cols, numbers, walls, path } = data;
  const maxBoard = state.inspectorOpen ? 50 : 62;
  const cellSize = window.innerWidth <= 600 ? 38 : Math.min(maxBoard, Math.floor(500 / Math.max(rows, cols)));
  const waypointMap = {};
  const maxWaypoint = Math.max(...Object.keys(numbers).map(Number));
  for (const [num, [r, c]] of Object.entries(numbers)) {
    waypointMap[`${r},${c}`] = Number(num);
  }
  const stepMap = {};
  path.forEach(([r, c], i) => {
    stepMap[`${r},${c}`] = i + 1;
  });

  const frame = el("div", { className: "board-frame" });
  const wrap = el("div", { className: "svg-board-wrap" });
  const board = el("div", {
    className: "board-grid",
    style: `grid-template-columns: repeat(${cols}, ${cellSize}px);`,
  });

  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const key = `${r},${c}`;
      const cell = el("div", {
        className: "board-cell",
        style: `width:${cellSize}px;height:${cellSize}px;`,
        title: `Step ${stepMap[key]} — Row ${r + 1}, Column ${c + 1}`,
      });
      if (key in waypointMap) {
        const wp = waypointMap[key];
        const cls = wp === 1 ? "zip-badge start" : wp === maxWaypoint ? "zip-badge end" : "zip-badge";
        cell.appendChild(el("span", { className: cls, text: String(wp) }));
      } else {
        cell.appendChild(el("span", { className: "zip-step", text: String(stepMap[key]) }));
      }
      board.appendChild(cell);
    }
  }

  const svgNS = "http://www.w3.org/2000/svg";
  const wPx = cols * cellSize;
  const hPx = rows * cellSize;
  const svg = document.createElementNS(svgNS, "svg");
  svg.setAttribute("class", "svg-overlay");
  svg.setAttribute("width", String(wPx));
  svg.setAttribute("height", String(hPx));
  svg.setAttribute("viewBox", `0 0 ${wPx} ${hPx}`);

  const defs = document.createElementNS(svgNS, "defs");
  const grad = document.createElementNS(svgNS, "linearGradient");
  grad.setAttribute("id", "zip-ribbon-grad");
  grad.setAttribute("x1", "0%");
  grad.setAttribute("y1", "0%");
  grad.setAttribute("x2", "100%");
  grad.setAttribute("y2", "100%");
  const s1 = document.createElementNS(svgNS, "stop");
  s1.setAttribute("offset", "0%");
  s1.setAttribute("stop-color", "#0066ff");
  const s2 = document.createElementNS(svgNS, "stop");
  s2.setAttribute("offset", "100%");
  s2.setAttribute("stop-color", "#0ea5e9");
  grad.append(s1, s2);
  defs.appendChild(grad);
  svg.appendChild(defs);

  const points = path
    .map(([r, c]) => `${c * cellSize + cellSize / 2},${r * cellSize + cellSize / 2}`)
    .join(" ");
  const totalLen = Math.max(100, (path.length - 1) * cellSize);

  const ribbon = document.createElementNS(svgNS, "polyline");
  ribbon.setAttribute("points", points);
  ribbon.setAttribute("fill", "none");
  ribbon.setAttribute("stroke", "url(#zip-ribbon-grad)");
  ribbon.setAttribute("stroke-opacity", "0.52");
  ribbon.setAttribute("stroke-width", String(Math.max(10, cellSize * 0.34)));
  ribbon.setAttribute("stroke-linecap", "round");
  ribbon.setAttribute("stroke-linejoin", "round");
  ribbon.setAttribute("class", "zip-path-draw");
  ribbon.style.strokeDasharray = String(totalLen);
  ribbon.style.setProperty("--path-len", String(totalLen));
  svg.appendChild(ribbon);

  // Render crisp rounded walls on blocked edges
  for (const [[r1, c1], [r2, c2]] of walls) {
    const line = document.createElementNS(svgNS, "line");
    if (r1 === r2) {
      const x = (Math.max(c1, c2)) * cellSize;
      line.setAttribute("x1", String(x));
      line.setAttribute("x2", String(x));
      line.setAttribute("y1", String(r1 * cellSize + 3));
      line.setAttribute("y2", String((r1 + 1) * cellSize - 3));
    } else {
      const y = (Math.max(r1, r2)) * cellSize;
      line.setAttribute("x1", String(c1 * cellSize + 3));
      line.setAttribute("x2", String((c1 + 1) * cellSize - 3));
      line.setAttribute("y1", String(y));
      line.setAttribute("y2", String(y));
    }
    line.setAttribute("stroke", "var(--board-zip-wall)");
    line.setAttribute("stroke-width", "6");
    line.setAttribute("stroke-linecap", "round");
    svg.appendChild(line);
  }

  wrap.appendChild(board);
  wrap.appendChild(svg);
  frame.appendChild(wrap);

  const replayBtn = el("button", {
    className: "btn btn-sm btn-quiet",
    type: "button",
    text: "Replay path",
    onClick: () => {
      ribbon.classList.remove("zip-path-draw");
      void ribbon.getBoundingClientRect();
      ribbon.classList.add("zip-path-draw");
    },
  });

  container.appendChild(frame);
  container.appendChild(el("div", { className: "board-toolbar" }, [replayBtn]));
}

/* --- Mini Sudoku (with LinkedIn-style step-by-step hints) --- */

function renderMiniSudoku(container, data) {
  const steps = Array.isArray(data.steps) ? data.steps : [];
  const maxStep = steps.length;
  let currentStep = maxStep; // Default to solved view, or scrub/play step-by-step!
  let activeDigit = null;
  let activeCell = null;

  const frame = el("div", { className: "board-frame" });
  const board = el("div", {
    className: "board-grid",
    style: "grid-template-columns: repeat(6, auto);",
  });
  const cells = [];

  for (let r = 0; r < 6; r++) {
    for (let c = 0; c < 6; c++) {
      const isClue = data.puzzle[r][c] !== 0;
      const classes = [
        "board-cell",
        "sudoku-cell",
        isClue ? "clue" : "",
        c === 2 ? "box-right" : "",
        r === 1 || r === 3 ? "box-bottom" : "",
      ]
        .filter(Boolean)
        .join(" ");
      const node = el("div", { className: classes });
      node.addEventListener("click", () => {
        const shownVal = currentStep === maxStep ? data.solution[r][c] : Number(node.textContent || 0);
        if (!shownVal) return;
        if (activeDigit === shownVal && activeCell && activeCell[0] === r && activeCell[1] === c) {
          activeDigit = null;
          activeCell = null;
        } else {
          activeDigit = shownVal;
          activeCell = [r, c];
        }
        syncView();
      });
      cells.push({ r, c, isClue, node });
      board.appendChild(node);
    }
  }

  const hintCard = el("div", { className: "sudoku-hint-card" });
  const scrubber = el("input", {
    className: "sb-scrubber",
    type: "range",
    min: "0",
    max: String(maxStep),
    value: String(currentStep),
    "aria-label": "Sudoku hint step scrubber",
  });
  const prevBtn = el("button", { className: "btn btn-sm btn-quiet", type: "button", text: "Prev" });
  const playBtn = el("button", { className: "btn btn-sm btn-primary", type: "button", text: "Play steps" });
  const nextBtn = el("button", { className: "btn btn-sm btn-quiet", type: "button", text: "Next hint" });
  const allBtn = el("button", { className: "btn btn-sm btn-quiet", type: "button", text: "Full grid" });
  const counter = el("span", { className: "timing" });

  const digitButtons = [];
  const digitBar = el("div", { className: "digit-bar", role: "group", "aria-label": "Highlight digit" });
  for (let d = 1; d <= 6; d++) {
    const btn = el("button", {
      className: "digit-btn",
      type: "button",
      text: String(d),
      onClick: () => {
        activeCell = null;
        activeDigit = activeDigit === d ? null : d;
        syncView();
      },
    });
    digitButtons.push({ d, btn });
    digitBar.appendChild(btn);
  }

  function syncView() {
    const boardState = data.puzzle.map((row) => row.slice());
    for (let i = 0; i < currentStep && i < steps.length; i++) {
      const s = steps[i];
      boardState[s.row][s.col] = s.value;
    }
    const lastStep = currentStep > 0 && currentStep <= steps.length ? steps[currentStep - 1] : null;

    for (const item of cells) {
      const val = boardState[item.r][item.c];
      item.node.textContent = val ? String(val) : "";
      item.node.classList.remove("match", "peer", "hint-unit", "hint-target");

      if (lastStep && currentStep < maxStep + 1 && !activeDigit && !activeCell) {
        if (lastStep.row === item.r && lastStep.col === item.c) {
          item.node.classList.add("hint-target");
        } else if (lastStep.scope === "row" && lastStep.scope_index === item.r) {
          item.node.classList.add("hint-unit");
        } else if (lastStep.scope === "col" && lastStep.scope_index === item.c) {
          item.node.classList.add("hint-unit");
        } else if (lastStep.scope === "box") {
          const bIdx = Math.floor(item.r / 2) * 2 + Math.floor(item.c / 3);
          if (bIdx === lastStep.scope_index) item.node.classList.add("hint-unit");
        }
      }

      if (activeCell) {
        const [ar, ac] = activeCell;
        const sameBox =
          Math.floor(item.r / 2) === Math.floor(ar / 2) &&
          Math.floor(item.c / 3) === Math.floor(ac / 3);
        if (item.r === ar || item.c === ac || sameBox) item.node.classList.add("peer");
      }
      if (activeDigit !== null && val === activeDigit) {
        item.node.classList.add("match");
      }
    }

    for (const item of digitButtons) {
      item.btn.classList.toggle("active", activeDigit === item.d);
    }

    scrubber.value = String(currentStep);
    counter.textContent = `${currentStep} / ${maxStep}`;
    prevBtn.disabled = currentStep === 0;
    nextBtn.disabled = currentStep === maxStep;

    if (maxStep === 0) {
      hintCard.textContent = "Puzzle solved.";
    } else if (currentStep === 0) {
      hintCard.textContent = "Starting clues. Click Next hint or Play steps to watch the logical deduction flow.";
    } else if (lastStep) {
      const kindLabel =
        lastStep.kind === "hidden_single"
          ? "Hidden single"
          : lastStep.kind === "naked_single"
          ? "Naked single"
          : "Deduction";
      hintCard.innerHTML = "";
      hintCard.appendChild(el("span", { className: "sudoku-hint-tag", text: kindLabel }));
      hintCard.appendChild(document.createTextNode(lastStep.reason));
    }
  }

  function stopPlay() {
    stopSumbreakTimer();
    playBtn.textContent = currentStep >= maxStep ? "Replay steps" : "Play steps";
  }

  scrubber.addEventListener("input", () => {
    stopPlay();
    activeDigit = null;
    activeCell = null;
    currentStep = Number(scrubber.value);
    syncView();
  });
  prevBtn.addEventListener("click", () => {
    stopPlay();
    activeDigit = null;
    activeCell = null;
    if (currentStep > 0) currentStep--;
    syncView();
  });
  nextBtn.addEventListener("click", () => {
    stopPlay();
    activeDigit = null;
    activeCell = null;
    if (currentStep < maxStep) currentStep++;
    syncView();
  });
  allBtn.addEventListener("click", () => {
    stopPlay();
    activeDigit = null;
    activeCell = null;
    currentStep = maxStep;
    syncView();
  });
  playBtn.addEventListener("click", () => {
    if (state.sbTimer !== null) {
      stopPlay();
      return;
    }
    activeDigit = null;
    activeCell = null;
    if (currentStep >= maxStep) currentStep = 0;
    playBtn.textContent = "Pause";
    syncView();
    state.sbTimer = setInterval(() => {
      if (currentStep < maxStep) {
        currentStep++;
        syncView();
      } else {
        stopPlay();
      }
    }, 850);
  });

  frame.appendChild(board);
  container.appendChild(frame);
  if (maxStep > 0) {
    container.appendChild(hintCard);
    container.appendChild(scrubber);
    container.appendChild(
      el("div", { className: "sb-controls" }, [prevBtn, playBtn, nextBtn, allBtn, counter])
    );
  }
  container.appendChild(digitBar);
  syncView();
}

/* --- Patches (Island Rectangles) --- */

function renderPatches(container, data) {
  const { rows, cols, rects } = data;
  const maxDim = Math.max(rows, cols);
  const cellSize = window.innerWidth <= 600 ? 38 : Math.min(62, Math.floor(480 / maxDim));
  const gap = 3;
  let activeIdx = null;

  const canvas = el("div", { className: "patches-canvas" });
  const inner = el("div", {
    className: "patches-inner",
    style: `width:${cols * cellSize + gap}px;height:${rows * cellSize + gap}px;`,
  });

  const islands = [];
  const chips = [];

  rects.forEach((rect, idx) => {
    const color = REGION_VARS[idx % REGION_VARS.length];
    const left = rect.c0 * cellSize + gap;
    const top = rect.r0 * cellSize + gap;
    const width = rect.width * cellSize - gap;
    const height = rect.height * cellSize - gap;

    // Position the clue badge inside its exact original source cell (not centered in the patch).
    const relRow = rect.clue_row - rect.r0;
    const relCol = rect.clue_col - rect.c0;
    const badgeLeft = relCol * cellSize + cellSize / 2 - gap / 2;
    const badgeTop = relRow * cellSize + cellSize / 2 - gap / 2;

    const badge = el("span", {
      className: "patch-badge pinned",
      style: `left:${badgeLeft}px;top:${badgeTop}px;`,
      title: `Clue at Row ${rect.clue_row + 1}, Col ${rect.clue_col + 1}`,
      html: `${PATCH_SHAPE_SVGS[rect.shape] || ""}${
        rect.area == null ? "" : `<span>${rect.area}</span>`
      }`,
    });

    const subgrid =
      rect.height > 1 || rect.width > 1
        ? el("div", {
            className: "patch-subgrid",
            style: `background-size:${cellSize}px ${cellSize}px;`,
            "aria-hidden": "true",
          })
        : null;

    const island = el(
      "div",
      {
        className: "patch-island",
        style: `left:${left}px;top:${top}px;width:${width}px;height:${height}px;background:${color};`,
        title: `${rect.height}×${rect.width} patch (${rect.shape}${
          rect.area == null ? "" : `, ${rect.area}`
        })`,
        onMouseenter: () => setFocus(idx),
        onMouseleave: () => setFocus(null),
      },
      [subgrid, badge]
    );
    islands.push(island);
    inner.appendChild(island);

    const shapeLabel = { square: "Square", wide: "Wide", tall: "Tall", any: "Any" }[rect.shape] || rect.shape;
    const chip = el("span", {
      className: "chip interactive",
      style: `background:${color};color:var(--board-ink);border-color:var(--patch-island-border)`,
      text: `${rect.area == null ? "?" : rect.area} ${shapeLabel} (${rect.height}×${rect.width})`,
      onMouseenter: () => setFocus(idx),
      onMouseleave: () => setFocus(null),
    });
    chips.push(chip);
  });

  function setFocus(idx) {
    activeIdx = idx;
    islands.forEach((node, i) => {
      node.classList.toggle("active", activeIdx === i);
      node.classList.toggle("dimmed", activeIdx !== null && activeIdx !== i);
    });
    chips.forEach((node, i) => {
      node.classList.toggle("active", activeIdx === i);
    });
  }

  canvas.appendChild(inner);
  container.appendChild(canvas);
  container.appendChild(el("div", { className: "chip-list" }, chips));
}

/* --- Wend --- */

function renderWend(container, data) {
  const { rows, cols, grid, words } = data;
  const maxDim = Math.max(rows, cols);
  const cellSize = window.innerWidth <= 600 ? 38 : Math.min(62, Math.floor(480 / maxDim));
  const owner = Array.from({ length: rows }, () => Array(cols).fill(-1));
  words.forEach((w, idx) => {
    for (const [r, c] of w.path) owner[r][c] = idx;
  });
  let focusIdx = null;

  const frame = el("div", { className: "board-frame" });
  const wrap = el("div", { className: "svg-board-wrap" });
  const board = el("div", {
    className: "board-grid",
    style: `grid-template-columns: repeat(${cols}, ${cellSize}px);`,
  });

  const cellNodes = [];
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const ch = grid[r][c];
      const idx = owner[r][c];
      const isWall = !ch || ch === "#" || ch === "." || ch === "_";
      const bg = isWall ? "" : REGION_VARS[idx % REGION_VARS.length];
      const cell = el("div", {
        className: `board-cell wend-cell${isWall ? " wend-wall" : ""}`,
        style: `width:${cellSize}px;height:${cellSize}px;${bg ? `background:${bg};` : ""}`,
      });
      let letter = null;
      if (!isWall) {
        letter = el("span", { className: "wend-letter", text: ch });
        cell.appendChild(letter);
        cell.addEventListener("mouseenter", () => setFocus(idx));
        cell.addEventListener("mouseleave", () => setFocus(null));
      }
      cellNodes.push({ idx, isWall, letter });
      board.appendChild(cell);
    }
  }

  const svgNS = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(svgNS, "svg");
  svg.setAttribute("class", "svg-overlay");
  svg.setAttribute("width", String(cols * cellSize));
  svg.setAttribute("height", String(rows * cellSize));
  svg.setAttribute("viewBox", `0 0 ${cols * cellSize} ${rows * cellSize}`);

  const pathGroups = [];
  words.forEach((w, idx) => {
    const color = WEND_PATH_VARS[idx % WEND_PATH_VARS.length];
    const g = document.createElementNS(svgNS, "g");
    const pts = w.path
      .map(([r, c]) => `${c * cellSize + cellSize / 2},${r * cellSize + cellSize / 2}`)
      .join(" ");
    const poly = document.createElementNS(svgNS, "polyline");
    const len = Math.max(80, (w.path.length - 1) * cellSize);
    poly.setAttribute("points", pts);
    poly.setAttribute("fill", "none");
    poly.setAttribute("stroke", color);
    poly.setAttribute("stroke-opacity", "0.42");
    poly.setAttribute("stroke-width", String(Math.max(12, cellSize * 0.36)));
    poly.setAttribute("stroke-linecap", "round");
    poly.setAttribute("stroke-linejoin", "round");
    poly.setAttribute("class", "path-draw");
    poly.style.strokeDasharray = String(len);
    poly.style.setProperty("--path-len", String(len));
    g.appendChild(poly);

    // Subtle start-letter marker dot
    const [sr, sc] = w.path[0];
    const startDot = document.createElementNS(svgNS, "circle");
    startDot.setAttribute("cx", String(sc * cellSize + cellSize / 2));
    startDot.setAttribute("cy", String(sr * cellSize + cellSize / 2));
    startDot.setAttribute("r", String(Math.max(12, cellSize * 0.3)));
    startDot.setAttribute("fill", "none");
    startDot.setAttribute("stroke", color);
    startDot.setAttribute("stroke-width", "2.6");
    g.appendChild(startDot);

    svg.appendChild(g);
    pathGroups.push(g);
  });

  const pills = words.map((w, idx) =>
    el("button", {
      className: "wend-word-pill",
      type: "button",
      style: `background:${REGION_VARS[idx % REGION_VARS.length]};border-color:${
        WEND_PATH_VARS[idx % WEND_PATH_VARS.length]
      }`,
      text: `${w.word} (${w.length})`,
      onClick: () => setFocus(focusIdx === idx ? null : idx),
      onMouseenter: () => setFocus(idx),
      onMouseleave: () => setFocus(null),
    })
  );

  function setFocus(idx) {
    focusIdx = idx;
    cellNodes.forEach(({ idx: ownerIdx, letter }) => {
      if (letter) {
        letter.classList.toggle("wend-dim", focusIdx !== null && ownerIdx !== focusIdx);
      }
    });
    pathGroups.forEach((g, i) => {
      g.style.opacity = focusIdx === null || focusIdx === i ? "1" : "0.14";
    });
    pills.forEach((p, i) => {
      p.classList.toggle("active", focusIdx === i);
      p.classList.toggle("dimmed", focusIdx !== null && focusIdx !== i);
    });
  }

  wrap.appendChild(board);
  wrap.appendChild(svg);
  frame.appendChild(wrap);
  container.appendChild(frame);
  container.appendChild(el("div", { className: "chip-list" }, pills));
}

/* --- Sumbreak (Circular Bubble Tiles + Arrow Overlay) --- */

function bubbleStyleFor(cellData) {
  if (cellData.kind === "op") return "background:var(--sb-op-bg);color:var(--sb-op-ink);";
  const v = Math.abs(cellData.value || 0);
  if (v <= 1) return "background:var(--sb-1-bg);color:var(--sb-1-ink);";
  if (v === 2) return "background:var(--sb-2-bg);color:var(--sb-2-ink);";
  if (v === 4) return "background:var(--sb-4-bg);color:var(--sb-4-ink);";
  if (v === 8) return "background:var(--sb-8-bg);color:var(--sb-8-ink);";
  if (v === 16) return "background:var(--sb-16-bg);color:var(--sb-16-ink);";
  if (v === 32) return "background:var(--sb-32-bg);color:var(--sb-32-ink);";
  return "background:var(--sb-hi-bg);color:var(--sb-hi-ink);";
}

function renderSumbreak(container, data) {
  let current = 0;
  let animating = false;
  let popCoord = null;
  const maxStep = data.steps.length - 1;
  const slotSize = window.innerWidth <= 600 ? 46 : 64;
  const gap = 12;

  const finalBanner = el("div", {
    className: "sb-final-pill",
    text: `Best result: ${data.final_value} at row ${data.final_pos[0] + 1}, col ${
      data.final_pos[1] + 1
    }`,
  });
  const boardHost = el("div");
  const moveLabel = el("div", { className: "sb-move-readout" });
  const scrubber = el("input", {
    className: "sb-scrubber",
    type: "range",
    min: "0",
    max: String(maxStep),
    value: "0",
    "aria-label": "Step scrubber",
  });
  const prevBtn = el("button", { className: "btn btn-sm btn-quiet", type: "button", text: "Prev" });
  const playBtn = el("button", { className: "btn btn-sm btn-primary", type: "button", text: "Play" });
  const nextBtn = el("button", { className: "btn btn-sm btn-quiet", type: "button", text: "Next" });
  const stepCounter = el("span", { className: "timing" });
  const history = el("div", { className: "sb-history" });

  let activeBubbleMap = {};

  const stepChips = [];
  for (let i = 1; i <= maxStep; i++) {
    const mv = data.steps[i].move;
    const chip = el("button", {
      className: "sb-step-chip",
      type: "button",
      text: `${i}: ${mv.src_label}→${mv.result}`,
      onClick: () => {
        stopSumbreakTimer();
        playBtn.textContent = "Play";
        animating = false;
        popCoord = null;
        current = i;
        draw();
      },
    });
    stepChips.push(chip);
    history.appendChild(chip);
  }

  function advanceWithMergeAnimation() {
    if (animating || current >= maxStep) return;
    const mv = data.steps[current + 1].move;
    const srcBubble = activeBubbleMap[`${mv.from[0]},${mv.from[1]}`];
    if (!srcBubble) {
      current++;
      draw();
      return;
    }
    animating = true;
    const dx = (mv.to[1] - mv.from[1]) * (slotSize + gap);
    const dy = (mv.to[0] - mv.from[0]) * (slotSize + gap);
    srcBubble.classList.add("merging");
    srcBubble.style.transform = `translate(${dx}px, ${dy}px) scale(0.72)`;
    setTimeout(() => {
      current++;
      popCoord = [mv.to[0], mv.to[1]];
      animating = false;
      draw();
      popCoord = null;
    }, 260);
  }

  function draw() {
    const snap = data.steps[current];
    const nextMove = current < maxStep ? data.steps[current + 1].move : null;
    activeBubbleMap = {};

    const boardWrap = el("div", { className: "sb-board-wrap" });
    const inner = el("div", { className: "svg-board-wrap" });
    const grid = el("div", {
      className: "sb-grid",
      style: `grid-template-columns: repeat(${data.cols}, ${slotSize}px);gap:${gap}px;`,
    });

    for (let r = 0; r < data.rows; r++) {
      for (let c = 0; c < data.cols; c++) {
        const cellData = snap.board[r][c];
        const slot = el("div", {
          className: "sb-slot",
          style: `width:${slotSize}px;height:${slotSize}px;`,
        });
        if (cellData.kind !== "empty") {
          const isSrc = nextMove && nextMove.from[0] === r && nextMove.from[1] === c;
          const isTgt = nextMove && nextMove.to[0] === r && nextMove.to[1] === c;
          const isPop = popCoord && popCoord[0] === r && popCoord[1] === c;
          const bubble = el("div", {
            className: `sb-bubble${isSrc ? " src" : ""}${isTgt ? " tgt" : ""}${isPop ? " pop" : ""}`,
            style: bubbleStyleFor(cellData),
            text: cellData.label,
          });
          activeBubbleMap[`${r},${c}`] = bubble;
          slot.appendChild(bubble);
        }
        grid.appendChild(slot);
      }
    }

    inner.appendChild(grid);

    if (nextMove) {
      const svgNS = "http://www.w3.org/2000/svg";
      const wPx = data.cols * slotSize + (data.cols - 1) * gap;
      const hPx = data.rows * slotSize + (data.rows - 1) * gap;
      const svg = document.createElementNS(svgNS, "svg");
      svg.setAttribute("class", "svg-overlay sb-arrow-overlay");
      svg.setAttribute("width", String(wPx));
      svg.setAttribute("height", String(hPx));
      svg.setAttribute("viewBox", `0 0 ${wPx} ${hPx}`);

      const x1 = nextMove.from[1] * (slotSize + gap) + slotSize / 2;
      const y1 = nextMove.from[0] * (slotSize + gap) + slotSize / 2;
      const x2 = nextMove.to[1] * (slotSize + gap) + slotSize / 2;
      const y2 = nextMove.to[0] * (slotSize + gap) + slotSize / 2;
      const mx = (x1 + x2) / 2;
      const my = (y1 + y2) / 2;
      const angle = (Math.atan2(y2 - y1, x2 - x1) * 180) / Math.PI;

      // Crisp centered chevron badge sitting neatly in the gap between bubbles.
      const g = document.createElementNS(svgNS, "g");
      g.setAttribute("class", "sb-chevron-badge");
      g.setAttribute("transform", `translate(${mx}, ${my}) rotate(${angle})`);

      const pill = document.createElementNS(svgNS, "circle");
      pill.setAttribute("cx", "0");
      pill.setAttribute("cy", "0");
      pill.setAttribute("r", "12");
      pill.setAttribute("class", "sb-chevron-bg");
      g.appendChild(pill);

      const chevron = document.createElementNS(svgNS, "path");
      chevron.setAttribute("d", "M-3.5,-4.5 L2,0 L-3.5,4.5");
      chevron.setAttribute("fill", "none");
      chevron.setAttribute("stroke-width", "2.4");
      chevron.setAttribute("stroke-linecap", "round");
      chevron.setAttribute("stroke-linejoin", "round");
      chevron.setAttribute("class", "sb-chevron-stroke");
      g.appendChild(chevron);

      svg.appendChild(g);
      inner.appendChild(svg);
      moveLabel.textContent = `Drag ${nextMove.src_label} (${nextMove.from[0] + 1}, ${
        nextMove.from[1] + 1
      }) onto ${nextMove.tgt_label} (${nextMove.to[0] + 1}, ${nextMove.to[1] + 1}) = ${
        nextMove.result
      }`;
    } else {
      moveLabel.textContent = `Done! Single tile remaining: ${data.final_value}`;
    }

    boardWrap.appendChild(inner);
    boardHost.innerHTML = "";
    boardHost.appendChild(boardWrap);
    scrubber.value = String(current);
    stepCounter.textContent = `${current} / ${maxStep}`;
    prevBtn.disabled = current === 0;
    nextBtn.disabled = current === maxStep;
    stepChips.forEach((chip, i) => {
      const stepNum = i + 1;
      chip.classList.toggle("active", stepNum === current);
      chip.classList.toggle("done", stepNum < current);
    });
  }

  function togglePlay() {
    if (state.sbTimer !== null) {
      stopSumbreakTimer();
      playBtn.textContent = "Play";
      return;
    }
    if (current >= maxStep) {
      current = 0;
      draw();
    }
    playBtn.textContent = "Pause";
    advanceWithMergeAnimation();
    state.sbTimer = setInterval(() => {
      if (current < maxStep) {
        advanceWithMergeAnimation();
      } else {
        stopSumbreakTimer();
        playBtn.textContent = "Play";
      }
    }, 880);
  }

  scrubber.addEventListener("input", () => {
    stopSumbreakTimer();
    playBtn.textContent = "Play";
    animating = false;
    popCoord = null;
    current = Number(scrubber.value);
    draw();
  });
  prevBtn.addEventListener("click", () => {
    stopSumbreakTimer();
    playBtn.textContent = "Play";
    animating = false;
    popCoord = null;
    if (current > 0) {
      current--;
      draw();
    }
  });
  nextBtn.addEventListener("click", () => {
    stopSumbreakTimer();
    playBtn.textContent = "Play";
    advanceWithMergeAnimation();
  });
  playBtn.addEventListener("click", togglePlay);

  state.sbKeyHandler = (e) => {
    const tag = (e.target && e.target.tagName) || "";
    if (tag === "TEXTAREA" || tag === "INPUT") return;
    if (e.key === "ArrowLeft" && current > 0) {
      stopSumbreakTimer();
      playBtn.textContent = "Play";
      animating = false;
      current--;
      draw();
    } else if (e.key === "ArrowRight" && current < maxStep) {
      stopSumbreakTimer();
      playBtn.textContent = "Play";
      advanceWithMergeAnimation();
    } else if (e.key === " ") {
      e.preventDefault();
      togglePlay();
    }
  };
  document.addEventListener("keydown", state.sbKeyHandler);

  container.appendChild(finalBanner);
  container.appendChild(boardHost);
  container.appendChild(moveLabel);
  container.appendChild(scrubber);
  container.appendChild(
    el("div", { className: "sb-controls" }, [prevBtn, playBtn, nextBtn, stepCounter])
  );
  container.appendChild(history);
  draw();
}

async function fetchAllSix() {
  const btn = document.getElementById("fetch-all-btn");
  btn.disabled = true;
  btn.textContent = "Fetching...";
  const playable = playableGames();
  try {
    playable.forEach((g) => {
      const cached = state.solutions[g.id];
      if (!cached || cached.source !== "linkedin_live") {
        setCardStatus(g.id, "", "Fetching from LinkedIn", true);
      }
    });
    await Promise.all(
      playable.map(async (g) => {
        const cached = state.solutions[g.id];
        if (cached && cached.source === "linkedin_live") {
          setCardStatus(g.id, "ok", `Solved live in ${cached.result.elapsed_ms} ms`);
          return;
        }
        const { data } = await apiJson(`/api/fetch-and-solve/${g.id}`, {
          method: "POST",
          body: JSON.stringify({}),
        });
        if (data.ok && data.result) {
          const source = data.source || "linkedin_live";
          const puzzleText = data.puzzle_text || "";
          state.solutions[g.id] = { source, result: data.result, inputText: puzzleText };
          if (typeof data.cache_bytes === "number") updateRamUsage(data.cache_bytes);
          setCardStatus(g.id, "ok", `Solved live in ${data.result.elapsed_ms} ms`);
          if (state.activeGameId === g.id) {
            if (puzzleText) document.getElementById("ws-input").value = puzzleText;
            showNotice(null, "");
            renderSolution(source, data.result);
          }
        } else {
          setCardStatus(g.id, "warn", "Needs screenshot or paste");
        }
      })
    );
  } finally {
    btn.disabled = false;
    btn.textContent = "Fetch all live";
  }
}

function closeStage() {
  stopSumbreakTimer();
  clearBoardKeyHandler();
  state.activeGameId = null;
  document.getElementById("stage-content").classList.add("hidden");
  document.getElementById("stage-welcome").classList.remove("hidden");
  renderGamesGrid();
  renderStageTabs();
}

async function clearServerCache() {
  const { data } = await apiJson("/api/cache", { method: "DELETE" });
  updateRamUsage(data && typeof data.cache_bytes === "number" ? data.cache_bytes : 0);
  state.solutions = {};
  state.cardStatus = {};
  if (state.activeGameId) {
    closeStage();
  } else {
    updateProgress();
    renderGamesGrid();
    renderStageTabs();
  }
}

async function init() {
  const prefersDark =
    window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
  applyTheme(prefersDark ? "dark" : "light");

  const [gamesRes, cacheRes] = await Promise.all([
    apiJson("/api/games"),
    apiJson("/api/cache"),
  ]);
  state.games = gamesRes.data.games || [];
  updateRamUsage(cacheRes.data && typeof cacheRes.data.cache_bytes === "number" ? cacheRes.data.cache_bytes : 0);
  const entries = (cacheRes.data && cacheRes.data.entries) || {};
  for (const [gid, entry] of Object.entries(entries)) {
    if (entry && entry.result) {
      state.solutions[gid] = entry;
      const srcLabel =
        entry.source === "linkedin_live"
          ? "Solved live"
          : entry.source === "sample"
          ? "Sample solved"
          : entry.source === "screenshot"
          ? "Screenshot solved"
          : "Solved";
      state.cardStatus[gid] = {
        kind: "ok",
        text: `${srcLabel} in ${entry.result.elapsed_ms} ms (cached)`,
        loading: false,
      };
    }
  }
  updateProgress();
  renderGamesGrid();
  renderStageTabs();

  document.getElementById("theme-toggle").addEventListener("click", () => {
    applyTheme(state.theme === "dark" ? "light" : "dark");
  });
  document.getElementById("clear-cache-btn").addEventListener("click", clearServerCache);
  document.getElementById("fetch-all-btn").addEventListener("click", fetchAllSix);
  document.getElementById("welcome-fetch-all").addEventListener("click", fetchAllSix);
  document.getElementById("ws-close-btn").addEventListener("click", closeStage);
  document.getElementById("stage-prev-btn").addEventListener("click", () => stepStageGame(-1));
  document.getElementById("stage-next-btn").addEventListener("click", () => stepStageGame(1));
  document.getElementById("ws-toggle-input-btn").addEventListener("click", () => {
    setInspectorOpen(!state.inspectorOpen);
  });
  document.getElementById("ws-copy-btn").addEventListener("click", async () => {
    const cached = state.activeGameId && state.solutions[state.activeGameId];
    if (!cached) return;
    const text = formatAnswerForCopy(cached.result);
    const btn = document.getElementById("ws-copy-btn");
    try {
      await navigator.clipboard.writeText(text);
      btn.textContent = "Copied!";
      setTimeout(() => {
        btn.textContent = "Copy answer";
      }, 1400);
    } catch {
      showNotice("warn", "Could not access clipboard. Copy from the input box instead.");
    }
  });
  document.getElementById("ws-fetch-btn").addEventListener("click", () => {
    if (state.activeGameId) openAndFetch(state.activeGameId, { force: true });
  });
  document.getElementById("ws-sample-btn").addEventListener("click", () => {
    if (state.activeGameId) openAndSolveSample(state.activeGameId);
  });
  document.getElementById("ws-clear-btn").addEventListener("click", () => {
    document.getElementById("ws-input").value = "";
    showNotice(null, "");
  });
  document.getElementById("ws-solve-btn").addEventListener("click", solveCurrentInput);

  document.addEventListener("keydown", (e) => {
    const tag = (e.target && e.target.tagName) || "";
    // Flush server RAM cache when the user triggers a hard refresh (Cmd/Ctrl+Shift+R or Ctrl+F5).
    const isHardReload =
      ((e.metaKey || e.ctrlKey) && e.shiftKey && e.key.toLowerCase() === "r") ||
      (e.ctrlKey && e.key === "F5");
    if (isHardReload && navigator.sendBeacon) {
      navigator.sendBeacon("/api/cache/clear");
      return;
    }
    if (e.key === "Escape" && state.activeGameId) {
      closeStage();
    } else if (tag !== "TEXTAREA" && tag !== "INPUT" && state.activeGameId) {
      if (e.key === "[") stepStageGame(-1);
      else if (e.key === "]") stepStageGame(1);
    }
  });

  const dropzone = document.getElementById("shot-dropzone");
  const fileInput = document.getElementById("shot-file-input");
  dropzone.addEventListener("click", () => fileInput.click());
  dropzone.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      fileInput.click();
    }
  });
  fileInput.addEventListener("change", () => {
    if (fileInput.files && fileInput.files[0]) {
      handleScreenshotFile(fileInput.files[0]);
      fileInput.value = "";
    }
  });
  ["dragenter", "dragover"].forEach((evt) => {
    dropzone.addEventListener(evt, (e) => {
      e.preventDefault();
      dropzone.classList.add("dragover");
    });
  });
  ["dragleave", "drop"].forEach((evt) => {
    dropzone.addEventListener(evt, (e) => {
      e.preventDefault();
      dropzone.classList.remove("dragover");
    });
  });
  dropzone.addEventListener("drop", (e) => {
    const file = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
    if (file) handleScreenshotFile(file);
  });
  document.addEventListener("paste", (e) => {
    if (!state.activeGameId || !e.clipboardData) return;
    const items = Array.from(e.clipboardData.items || []);
    const imgItem = items.find((item) => item.type && item.type.startsWith("image/"));
    if (imgItem) {
      e.preventDefault();
      const file = imgItem.getAsFile();
      if (file) handleScreenshotFile(file);
    }
  });
}

init();
